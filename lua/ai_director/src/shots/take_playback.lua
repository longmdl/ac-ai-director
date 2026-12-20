-- take_playback: replays a recorded take (see src/takes.lua) on any car.
--   attach = rigid     : camera rides the car's full orientation, exactly as recorded
--   attach = yaw       : only the car's heading is matched (horizon stays level)
--   attach = translate : only the car's position is matched; orientation as recorded
--   attach = world     : absolute replay at the recorded world position (static sweeps)
-- `mirror` flips the move left/right, so a move flown on a right-hander works on a left-hander.
-- `sync = wait` holds the first frame until the replay reaches the recorded start time
-- (DroneCamPro's replay hook); `sync = seek` jumps the replay there first.

local spring = require('src/spring')
local rm = require('src/rig_math')
local base = require('src/shot_base')
local params = require('src/params')
local focusLib = require('src/focus')
local takes = require('src/takes')

local SCHEMA = base.commonSchema({
  take = { default = '', doc = 'take name, e.g. my_move or dcp_3' },
  attach = { default = 'yaw', enum = { 'rigid', 'yaw', 'translate', 'world' } },
  speed = { default = 1, min = 0.05, max = 8 },
  loop = { default = false },
  mirror = { default = false },
  offset = { default = { 0, 0, 0 }, vec = 3, min = -100, max = 100, doc = '[right, up, forward] m added to the move' },
  fovScale = { default = 1, min = 0.1, max = 4 },
  sync = { default = 'off', enum = { 'off', 'wait', 'seek' } },
  positionSmoothing = { default = 0, min = 0, max = 5 },
  fov = { default = 0, min = 0, max = 120, doc = 'override FOV (0 = as recorded)' },
  avoidOcclusion = { default = false },
})

local M = params.shotModule('take_playback', SCHEMA)
M.replay = nil -- set by director to src/replay (needs .place(t)) for sync = seek

local function v(a) return vec3(a[1], a[2], a[3]) end

local function frameFor(attach, look, up)
  if attach == 'rigid' then return rm.frame(look, up) end
  return rm.frame(rm.flat(look) or vec3(0, 0, 1), rm.UP)
end

local function sample(take, t)
  local fr = take.frames
  local n = #fr
  if t <= 0 then return fr[1], fr[1], 0 end
  if t >= fr[n].t then return fr[n], fr[n], 0 end
  local lo, hi = 1, n
  while hi - lo > 1 do
    local mid = math.floor((lo + hi) / 2)
    if fr[mid].t <= t then lo = mid else hi = mid end
  end
  local a, b = fr[lo], fr[hi]
  return a, b, (t - a.t) / math.max(1e-6, b.t - a.t)
end

local function lerpV(a, b, u) local x, y = v(a), v(b); return x + (y - x) * u end

function M.new(p)
  local take = takes.get(p.take)
  if not take then error('unknown take: ' .. tostring(p.take) .. ' (record_take or import_dronecampro first)') end
  local self = { params = p, take = take, time = 0, posS = spring.Spring3(), focus = focusLib.new(),
    waiting = p.sync == 'wait', finished = false }
  self.settleTime = base.settleWindow(p.positionSmoothing)

  if p.sync == 'seek' and take.replayStartMs and take.replayStartMs >= 0 and M.replay then
    pcall(M.replay.place, take.replayStartMs / 1000)
  end

  function self.setParams(np)
    if np.take ~= self.params.take then
      local t = takes.get(np.take)
      if not t then error('unknown take: ' .. tostring(np.take)) end
      self.take, self.time, self.finished = t, 0, false
    end
    self.params = np
    self.settleTime = base.settleWindow(np.positionSmoothing)
  end

  function self.update(simDt, realDt)
    local q = self.params
    local car, idx = base.resolveCar(q.car)
    if car == nil then return nil, 'car ' .. tostring(idx) .. ' not found' end
    self.lastCarIndex = idx
    local dt = base.step(self, simDt, realDt)
    if dt == nil then
      if self.lastPoseCache then return self.lastPoseCache end
      dt = 0
    end

    if self.waiting then
      local sim = ac.getSim()
      local now = (sim.replayCurrentFrame or 0) * (sim.replayFrameMs or 0)
      local start = self.take.replayStartMs or -1
      if not sim.isReplayActive or start < 0 or now >= start or start - now > 5000 then self.waiting = false end
    end
    if not self.waiting then
      self.time = self.time + simDt * q.speed
      if self.time > self.take.duration then
        if q.loop then self.time = self.time % math.max(self.take.duration, 1e-3)
        else self.time = self.take.duration; self.finished = true end
      end
    end

    local a, b, u = sample(self.take, self.time)
    local camR = lerpV(a.cam, b.cam, u)
    local lookR = lerpV(a.look, b.look, u)
    local upR = lerpV(a.up, b.up, u)
    local fovR = (a.fov or 56) + ((b.fov or 56) - (a.fov or 56)) * u

    local subject = rm.subjectPoint(car, q.target, q.targetOffset)
    local camPos, lookDir, upDir
    if q.attach == 'world' or self.take.follow == false then
      camPos, lookDir, upDir = camR, lookR, upR
    else
      local carR = lerpV(a.car, b.car, u)
      local frR = frameFor(q.attach, lerpV(a.carLook, b.carLook, u), lerpV(a.carUp, b.carUp, u))
      local frC = frameFor(q.attach, car.look, car.up or rm.UP)
      if q.attach == 'translate' then
        frR = rm.frame(vec3(0, 0, 1), rm.UP); frC = frR
      end
      local lp = rm.toLocal(frR, carR, camR)
      local ll = rm.dirToLocal(frR, lookR)
      local lu = rm.dirToLocal(frR, upR)
      if q.mirror then lp.x, ll.x, lu.x = -lp.x, -ll.x, -lu.x end
      lp = lp + params.vec(q.offset)
      camPos = rm.toWorld(frC, subject, lp)
      lookDir = rm.dirToWorld(frC, ll)
      upDir = rm.dirToWorld(frC, lu)
    end
    if q.positionSmoothing > 0 and self.posS.initialized and dt > 0 then
      camPos = self.posS:update(camPos, q.positionSmoothing, dt):clone()
    else
      self.posS:reset(camPos)
    end
    local pos, occluded, clamped = base.safety(camPos, subject, q, car.position.y - 0.5)
    self.occluded, self.clamped = occluded, clamped
    local fov = q.fov > 0 and q.fov or math.clamp(fovR * q.fovScale, 2, 120)
    local dof = self.focus:update(q.focus, pos, lookDir, subject, q.focusSmoothing, q.focusDistance, dt)
    self.lastPoseCache = { position = pos, look = lookDir, up = upDir, fov = fov, dofDistance = dof }
    return self.lastPoseCache
  end

  function self.status()
    return { shot_type = M.name, car = self.lastCarIndex, take = self.params.take, time = self.time,
      duration = self.take.duration, waiting = self.waiting, finished = self.finished, params = self.params }
  end
  return self
end

return M
