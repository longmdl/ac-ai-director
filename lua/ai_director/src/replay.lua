-- Replay driver (Phase 2 piece): the app owns replay time instead of AC's own playback.
-- AC's replay is paused; every frame we place it at an exact time with ac.setReplayPosition(frame, fraction).
-- Playback rate follows a keyed curve in REPLAY time, so slow motion can ease in exactly after an apex and
-- braking zones stay at 1x. The replay-time delta of each frame is what shots use as their dt.

local M = {}
local liveUpdate   -- defined below (forward declaration)

local st = {
  driving = false,
  t = 0,            -- current replay time, seconds
  t1 = 0,           -- end time
  keys = nil,       -- {{t, rate}, ...} sorted by t (replay seconds)
  holdStart = 0,    -- wall seconds to hold the first frame frozen
  holdEnd = 0,      -- wall seconds to hold the last frame frozen
  dt = 0,           -- replay-time delta applied this frame
  finished = false,
  onDone = nil,
  phase = 'idle',   -- idle | hold_start | play | hold_end
}

local function frameMs()
  local ms = ac.getSim().replayFrameMs
  if ms == nil or ms <= 0 then ms = 30 end
  return ms
end

function M.length()
  local sim = ac.getSim()
  return (sim.replayFrames or 0) * frameMs() / 1000
end

function M.currentTime()
  local sim = ac.getSim()
  return (sim.replayCurrentFrame or 0) * frameMs() / 1000
end

---Places the replay at replay time `t` seconds. Exact while AC's replay is paused: the second argument of
---ac.setReplayPosition is the time inside the frame in MILLISECONDS (verified in game), applied next frame.
function M.place(t)
  local fms = frameMs()
  local f = t * 1000 / fms
  local fi = math.floor(f)
  local maxF = (ac.getSim().replayFrames or 1) - 2
  if fi > maxF then fi, f = maxF, maxF end
  if fi < 0 then fi, f = 0, 0 end
  ac.setReplayPosition(fi, (f - fi) * fms)
end

---AC's own replay must be paused (rate 0) for exact placement; "Pause Replay" is a toggle.
function M.ensurePaused()
  if (ac.getSim().replayPlaybackRate or 1) > 0 then ac.trySimKeyPressCommand('Pause Replay') end
end

function M.rateAt(t)
  local k = st.keys
  if k == nil or #k == 0 then return 1 end
  if t <= k[1][1] then return k[1][2] end
  for i = 2, #k do
    if t <= k[i][1] then
      local a, b = k[i - 1], k[i]
      local u = (t - a[1]) / math.max(1e-6, b[1] - a[1])
      u = u * u * (3 - 2 * u) -- smoothstep between keys (cosine-like ease)
      return a[2] + (b[2] - a[2]) * u
    end
  end
  return k[#k][2]
end

---Frame-locked drive. Output frame k sits at replay time T_k (T_0 = t0, T_k+1 = T_k + rate(T_k) / fps).
---Each output frame is held for `hold` rendered frames so a capture at any frame rate gets it at least once.
---The pipeline: on the first render frame of output k the cars are already at T_k (placed one frame earlier),
---the shot reads them and sets the camera, and the next placement is requested.
---@param p {t0:number, t1:number, keys:table|nil, fps:number|nil, hold:integer|nil, settle:integer|nil}
function M.drive(p, onDone)
  st.keys = p.keys
  st.fps = p.fps or 60
  st.hold = p.hold or 2
  st.settle = p.settle or 0      -- output frames rendered at t0 with dt=1/fps before motion (springs settle)
  st.k = -st.settle
  st.T = p.t0
  st.t1 = p.t1
  st.sub = 0
  st.driving = true
  st.onDone = onDone
  st.phase = 'prime'
  st.dt = 0
  M.ensurePaused()
  M.place(st.T)
end

function M.stop()
  st.live = false
  st.driving = false
  st.phase = 'idle'
  st.dt = 0
end

function M.isDriving() return st.driving end
function M.phase() return st.phase end
function M.time() return st.T or 0 end
function M.dt() return st.dt end
function M.frameIndex() return st.k end
---true on the render frame where a new output frame begins (shot should update + checks run)
function M.isNewFrame() return st.newFrame end

---Call once per rendered frame. Returns dt (replay seconds) for the shot on new output frames, 0 otherwise.
function M.update(realDt)
  st.dt = 0
  st.newFrame = false
  if not st.driving then return 0 end
  if st.live then return liveUpdate() end
  if st.phase == 'prime' then
    st.phase = 'run'          -- placement of T_0 lands this frame
    return 0
  end
  if st.sub == 0 then
    -- cars are at T for output frame k now
    st.newFrame = true
    if st.k <= 0 then st.dt = 1 / st.fps else st.dt = st.lastStep or 0 end
  end
  st.sub = st.sub + 1
  if st.sub >= st.hold then
    st.sub = 0
    local step = 0
    if st.k >= 0 then step = M.rateAt(st.T) / st.fps end
    if st.k >= 0 and st.T + step > st.t1 + 1e-9 then
      st.driving = false
      st.phase = 'idle'
      local cb = st.onDone; st.onDone = nil
      if cb then cb() end
      return st.dt
    end
    st.T = st.T + step
    st.lastStep = step
    st.k = st.k + 1
    M.place(st.T)
  end
  return st.dt
end

---Live drive: AC plays the replay itself at 1x (so AC's own sound plays); the app only follows its clock.
---Placed (paused) at t0 - preroll, held `settle` frames, then unpaused. T advances by sim.dt each frame.
---Output frame index k = round((T - t0) * fps); negative during the preroll. Ends (and pauses) at t1.
function M.live(p, onDone)
  st.fps = p.fps or 60
  st.t0 = p.t0
  st.t1 = p.t1
  st.T = p.t0 - (p.preroll or 1.5)
  st.settle = p.settle or 30
  st.sub = 0
  st.k = -1
  st.live = true
  st.driving = true
  st.onDone = onDone
  st.phase = 'prime'
  st.dt = 0
  M.ensurePaused()
  M.place(st.T)
end

function M.isLive() return st.live == true end

liveUpdate = function ()
  local sim = ac.getSim()
  st.newFrame = true
  if st.phase == 'prime' then
    st.sub = st.sub + 1
    st.dt = 1 / st.fps
    if st.sub >= st.settle then
      st.phase = 'run'
      ac.trySimKeyPressCommand('Pause Replay')   -- unpause: AC plays from here
      st.started = false
    end
    st.k = -1
    return st.dt
  end
  if not st.started then
    -- first frame after unpausing: AC has not advanced yet
    if (sim.replayPlaybackRate or 0) <= 0 then st.dt = 0; return 0 end
    st.started = true
  end
  st.dt = sim.dt or 0
  st.T = st.T + st.dt
  st.k = math.floor((st.T - st.t0) * st.fps + 0.5)
  if st.T >= st.t1 then
    M.ensurePaused()
    st.driving = false
    st.live = false
    st.phase = 'idle'
    local cb = st.onDone; st.onDone = nil
    if cb then cb() end
  end
  return st.dt
end

return M
