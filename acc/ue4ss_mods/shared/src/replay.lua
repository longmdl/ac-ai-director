-- ACC replay driver, in place of the AC app's src/replay.lua (the only file in src/ that is not a copy).
-- `backend` is supplied by the mod: { time() , length(), seek(seconds), pause(bool), coarse }.
-- coarse = jumps reach whole seconds only (ACC, see accdir/fine_clock): live runs start at a whole second and
-- frame-locked runs are refused.
-- ACC's seek is unproven, so every jump is checked against the replay clock; one that does not land is an error,
-- never a silently wrong frame.
local M = { backend = nil }

local TOLERANCE = 0.002      -- s; 10 cm for a car at 180 km/h
local WAIT = 120             -- rendered frames a jump may take
local st = nil               -- running drive
local last = nil             -- clock on the previous frame while idle

local function try(fn, ...)
  local ok, r = pcall(fn, ...)
  if not ok then return nil, tostring(r) end
  return r == nil and true or r
end

function M.available() return M.backend ~= nil end
function M.isDriving() return st ~= nil end
function M.isLive() return st ~= nil and st.live end
function M.currentTime() return M.backend and M.backend.time() or 0 end
function M.time() return st and st.T or M.currentTime() end
function M.length() return M.backend and M.backend.length() or 0 end
function M.phase() return st and st.phase or 'idle' end
function M.frameIndex() return st and st.k or 0 end

local function finish(err)
  local s = st
  st, last = nil, nil
  s.onDone(err, { seek_worst_ms = s.worst * 1000 })
end

function M.stop(reason)
  if st then try(M.backend.pause, true); finish(reason or 'stopped') end
end

---Ends a drive without calling the game.
function M.abandon(reason) if st then finish(reason) end end

local function jump(T, nextPhase)
  st.T, st.waited, st.phase, st.after = T, 0, 'seek', nextPhase
  local ok, err = try(M.backend.seek, T)
  if not ok then finish('seek failed: ' .. err) return false end
  return true
end

---@param p {t0, t1, fps, hold, settle, live, preroll}
---Frame-locked: output frame k is at t0 + k / fps, held for `hold` rendered frames; `settle` frames at t0 come first.
---Live: ACC plays at 1x from t0 - preroll and its own clock is followed, so its sound is right.
function M.start(p, onDone)
  local fps = p.fps or 60
  local coarse = M.backend.coarse
  if coarse and not p.live then return onDone('ACC can only jump to whole seconds: use live = true', { seek_worst_ms = 0 }) end
  st = { fps = fps, t0 = p.t0, t1 = p.t1, live = p.live == true, hold = math.max(1, p.hold or 2), worst = 0, onDone = onDone,
    settle = p.settle or (p.live and 30 or 90), first = p.live and math.max(0, p.t0 - (p.preroll or 1.5)) or p.t0 }
  if coarse then st.first = math.floor(st.first + 1e-6) end
  st.k, st.sub = -st.settle, 0
  local ok, err = try(M.backend.pause, true)
  if not ok then finish('pause failed: ' .. err) return end
  -- one frame earlier first: the difference gives the cars a velocity
  st.prime = coarse and st.first or math.max(0, st.first - 1 / fps)
  jump(st.prime, 'prime')
end

---Once per rendered frame, before the cars are read. Returns
---  shotDt: seconds for the shot, carDt: replay seconds the cars moved, newFrame: run the shot, readCars: refresh the cars
function M.update()
  if not st then
    if not M.backend then return 0, 0, true, true end
    local t = M.backend.time()
    local dt = last and math.max(0, t - last) or 0
    last = t
    return dt, dt, true, true
  end
  if st.phase == 'seek' then
    st.waited = st.waited + 1
    local err = math.abs(M.backend.time() - st.T)
    if err > TOLERANCE then
      if st.waited >= WAIT then
        finish(string.format('seek to %.3f s did not land: the clock says %.3f s', st.T, M.backend.time()))
      end
      return 0, 0, false, false
    end
    st.worst = math.max(st.worst, err)
    st.phase = st.after
    if st.phase == 'prime' then
      st.carDt = st.first - st.prime
      return 0, 0, false, true, jump(st.first, st.live and 'settle' or 'run')
    end
  end
  local carDt = st.carDt or 0
  st.carDt = nil

  if not st.live then
    local new = st.sub == 0
    local dt = new and 1 / st.fps or 0
    st.sub = st.sub + 1
    if st.sub >= st.hold then st.advance = true end
    return dt, carDt, new, new
  end

  if st.phase == 'settle' then
    st.k = -1
    st.sub = st.sub + 1
    if st.sub > st.settle then
      st.phase, st.waited = 'unpause', 0
      local ok, err = try(M.backend.pause, false)
      if not ok then finish('unpause failed: ' .. err) return 0, 0, false, false end
    end
    return 1 / st.fps, carDt, true, true
  end
  local t = M.backend.time()
  local dt = math.max(0, t - st.T)
  if st.phase == 'unpause' then
    if dt <= 0 then
      st.waited = st.waited + 1
      if st.waited >= WAIT then finish('the replay did not start playing') end
      return 0, 0, false, false
    end
    st.phase = 'run'
  end
  -- the fine clock stops within a second when ACC's own clock does: end the run instead of waiting forever
  st.waited = dt > 0 and 0 or st.waited + 1
  if st.waited >= WAIT then finish('the replay stopped playing') return 0, 0, false, false end
  st.T = t
  st.k = math.floor((t - st.t0) * st.fps + 0.5)
  if t >= st.t1 then st.ending = true end
  return dt, dt, true, true
end

---Once per rendered frame, after the shot has run: moves on to the next output frame, or ends.
function M.advance()
  if not st then return end
  if st.ending then
    local ok, err = try(M.backend.pause, true)
    return finish(not ok and 'pause failed: ' .. err or nil)
  end
  if not st.advance then return end
  st.advance, st.sub, st.k = nil, 0, st.k + 1
  if st.k <= 0 then return end                     -- still settling at t0
  local T = st.t0 + st.k / st.fps
  if T > st.t1 + 1e-9 then return finish() end
  st.carDt = 1 / st.fps
  jump(T, 'run')
end

return M
