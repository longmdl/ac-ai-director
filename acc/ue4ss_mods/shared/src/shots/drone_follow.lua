-- drone_follow: DroneCamPro-style follow camera driven by intent instead of a gamepad.
--
-- The camera holds an offset from a point on the car, expressed in a reference frame chosen by
-- `heading` (world / yaw / travel / rigid, see rig_math). On top of that it can run a live move,
-- the six classic camera axes as constant rates with an ease-in, so one command gives you
-- "chase from the left while slowly pushing in and craning up":
--   truck (left/right), pedestal (up/down), dolly (in/out along the lens),
--   pan, tilt, roll (dutch), plus zoom (fovRate).
-- `aim = subject` keeps the car framed (pan/tilt then offset the framing, e.g. rule of thirds);
-- `aim = locked` keeps the lens fixed relative to the frame, so the car moves through the shot.

local spring = require('src/spring')
local rm = require('src/rig_math')
local base = require('src/shot_base')
local params = require('src/params')
local focusLib = require('src/focus')

local SCHEMA = base.commonSchema({
  heading = { default = 'yaw', enum = rm.HEADINGS, doc = 'frame the offset rides in' },
  headingLag = { default = 0.25, min = 0, max = 5, doc = 's, frame lag behind the car' },
  offset = { default = { 0, 2.0, -7.0 }, vec = 3, min = -500, max = 500, doc = '[right, up, forward] m from the target' },
  aim = { default = 'subject', enum = { 'subject', 'locked' }, doc = 'look at the car, or lock the lens to the frame' },
  aimOffset = { default = { 0, 0, 2.0 }, vec = 3, min = -50, max = 50, doc = '[right, up, forward] m, look-at point offset (aim=subject)' },
  pan = { default = 0, min = -180, max = 180, doc = 'deg, + right. Framing offset (subject) or lens yaw (locked)' },
  tilt = { default = 0, min = -89, max = 89, doc = 'deg, + up' },
  roll = { default = 0, min = -90, max = 90, doc = 'deg dutch angle, + banks left' },
  truckRate = { default = 0, min = -50, max = 50, doc = 'm/s, + right' },
  pedestalRate = { default = 0, min = -50, max = 50, doc = 'm/s, + up' },
  dollyRate = { default = 0, min = -50, max = 50, doc = 'm/s along the lens, + in' },
  panRate = { default = 0, min = -180, max = 180, doc = 'deg/s' },
  tiltRate = { default = 0, min = -90, max = 90, doc = 'deg/s' },
  rollRate = { default = 0, min = -180, max = 180, doc = 'deg/s' },
  fovRate = { default = 0, min = -60, max = 60, doc = 'deg/s zoom, - = zoom in' },
  moveEase = { default = 0.6, min = 0, max = 10, doc = 's to ramp the rates in (DroneCamPro axis lag)' },
  altitudeLock = { default = true, doc = 'moves stay level with the horizon' },
  positionSmoothing = { default = 0.3, min = 0, max = 5, doc = 's spring on the offset' },
  lookSmoothing = { default = 0.1, min = 0, max = 5, doc = 's spring on the aim point' },
  minDistance = { default = 1.0, min = 0.2, max = 50, doc = 'm, dolly-in stops here' },
})

local M = params.shotModule('drone_follow', SCHEMA)

local function sameVec(a, b) return a[1] == b[1] and a[2] == b[2] and a[3] == b[3] end

function M.new(p, startPosition)
  local self = {
    params = p,
    heading = rm.heading(p.heading, p.headingLag),
    posS = spring.Spring3(),
    aimS = spring.Spring3(),
    focus = focusLib.new(),
    startPosition = startPosition and startPosition:clone() or nil,
    move = vec3(),           -- accumulated truck/pedestal/dolly, local
    ang = { pan = 0, tilt = 0, roll = 0, fov = 0 },
    rateScale = 0,           -- eased 0..1
    moveTime = 0,
    lastLook = nil,
    lastCarIndex = nil,
  }
  self.settleTime = base.settleWindow(p.positionSmoothing, p.lookSmoothing, p.headingLag)

  function self.setParams(np)
    local old = self.params
    if not sameVec(old.offset, np.offset) then self.move = vec3() end
    for _, k in ipairs({ 'pan', 'tilt', 'roll', 'fov' }) do
      if old[k] ~= np[k] then self.ang[k] = 0 end
    end
    if old.truckRate ~= np.truckRate or old.pedestalRate ~= np.pedestalRate or old.dollyRate ~= np.dollyRate or
        old.panRate ~= np.panRate or old.tiltRate ~= np.tiltRate or old.rollRate ~= np.rollRate or old.fovRate ~= np.fovRate then
      self.moveTime = 0
    end
    self.params = np
    self.heading:setMode(np.heading, np.headingLag)
    self.settleTime = base.settleWindow(np.positionSmoothing, np.lookSmoothing, np.headingLag)
  end

  function self.update(simDt, realDt)
    local p = self.params
    local car, idx = base.resolveCar(p.car)
    if car == nil then return nil, 'car ' .. tostring(idx) .. ' not found' end
    if self.lastCarIndex ~= idx then
      if self.lastCarIndex ~= nil then self.heading = rm.heading(p.heading, p.headingLag) end
      self.lastCarIndex = idx
    end
    local dt = base.step(self, simDt, realDt)
    if dt == nil then
      if self.lastPoseCache then return self.lastPoseCache end
      dt = 1e-3
    end

    local subject = rm.subjectPoint(car, p.target, p.targetOffset)
    local fr = self.heading:update(car, dt)

    -- Live move: rates eased in like DroneCamPro's per-axis lag.
    -- holdMoves (f1_study inside shot_run): stay on the first frame until the shot really starts.
    local held = self.holdMoves and self.holdMoves()
    self.moveTime = held and 0 or self.moveTime + dt
    local ease = p.moveEase > 0 and math.min(1, self.moveTime / p.moveEase) or 1
    ease = ease * ease * (3 - 2 * ease)
    local k = held and 0 or ease * dt
    local look = self.lastLook or fr.fwd
    local lookL = rm.dirToLocal(fr, look)
    if p.altitudeLock then lookL.y = 0 end
    if lookL:lengthSquared() < 1e-8 then lookL = vec3(0, 0, 1) end
    lookL:normalize()
    local rightL = vec3(lookL.z, 0, -lookL.x) -- horizontal right of the lens, local
    if rightL:lengthSquared() < 1e-8 then rightL = vec3(1, 0, 0) end
    rightL:normalize()
    local desiredL = params.vec(p.offset) + self.move
    local newMove = self.move + rightL * (p.truckRate * k) + vec3(0, p.pedestalRate * k, 0)
    if p.dollyRate ~= 0 then
      -- Dolly along the lens, but never through the subject.
      local dist = desiredL:length()
      local step = p.dollyRate * k
      if step > 0 then step = math.min(step, math.max(0, dist - p.minDistance)) end
      newMove = newMove + lookL * step
    end
    if (params.vec(p.offset) + newMove):length() < 500 then self.move = newMove end
    self.ang.pan = self.ang.pan + p.panRate * k
    self.ang.tilt = math.clamp(self.ang.tilt + p.tiltRate * k, -89 - p.tilt, 89 - p.tilt)
    self.ang.roll = self.ang.roll + p.rollRate * k
    self.ang.fov = math.clamp(self.ang.fov + p.fovRate * k, 2 - p.fov, 120 - p.fov)

    desiredL = params.vec(p.offset) + self.move
    if self.startPosition then
      self.posS:reset(rm.toLocal(fr, subject, self.startPosition))
      self.startPosition = nil
    end
    local offL = p.positionSmoothing > 0 and self.posS:update(desiredL, p.positionSmoothing, dt) or desiredL
    if p.positionSmoothing <= 0 then self.posS:reset(desiredL) end
    local desired = rm.toWorld(fr, subject, offL)
    local camPos, occluded, clamped = base.safety(desired, subject, p, car.position.y - 0.5)
    self.occluded, self.clamped = occluded, clamped

    local refUp = p.heading == 'rigid' and fr.up or rm.UP
    local lookDir
    local pan, tilt = p.pan + self.ang.pan, p.tilt + self.ang.tilt
    if p.aim == 'locked' then
      lookDir = rm.yawPitch(fr, pan, tilt)
    else
      local aimL = params.vec(p.aimOffset)
      local aimLocal = p.lookSmoothing > 0 and self.aimS:update(aimL, p.lookSmoothing, dt) or aimL
      local aim = rm.toWorld(fr, subject, aimLocal)
      lookDir = aim - camPos
      if lookDir:lengthSquared() < 1e-6 then lookDir = fr.fwd:clone() end
      if pan ~= 0 or tilt ~= 0 then
        lookDir = rm.yawPitch(rm.frame(lookDir, refUp), pan, tilt)
      end
    end
    self.lastLook = lookDir:clone():normalize()

    local fov = p.fov + self.ang.fov
    local dof = self.focus:update(p.focus, camPos, lookDir, subject, p.focusSmoothing, p.focusDistance, dt)
    self.lastPoseCache = base.pose(camPos, lookDir, p.roll + self.ang.roll, fov, dof, refUp)
    return self.lastPoseCache
  end

  function self.status()
    return {
      shot_type = M.name, car = self.lastCarIndex, occluded = self.occluded, ground_clamped = self.clamped,
      live_offset = { self.params.offset[1] + self.move.x, self.params.offset[2] + self.move.y, self.params.offset[3] + self.move.z },
      params = self.params,
    }
  end

  return self
end

return M
