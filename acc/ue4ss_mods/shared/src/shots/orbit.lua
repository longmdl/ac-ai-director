-- orbit: circles the car while it drives (hero orbit, reveal, spiral in/out).
-- Angle 0 = behind the car, 90 = right side, 180 = in front. Runs in a car-riding frame
-- (`heading`), so an orbit at 30 deg/s around a car doing 250 km/h still reads as an orbit.

local spring = require('src/spring')
local rm = require('src/rig_math')
local base = require('src/shot_base')
local params = require('src/params')
local focusLib = require('src/focus')

local SCHEMA = base.commonSchema({
  heading = { default = 'yaw', enum = rm.HEADINGS },
  headingLag = { default = 0.2, min = 0, max = 5 },
  radius = { default = 7, min = 1, max = 300, doc = 'm' },
  height = { default = 1.2, min = -5, max = 200, doc = 'm above the target' },
  angle = { default = 0, min = -3600, max = 3600, doc = 'deg start angle, 0 behind, 90 right, 180 front' },
  rate = { default = 25, min = -360, max = 360, doc = 'deg/s, + = clockwise seen from above' },
  radiusRate = { default = 0, min = -50, max = 50, doc = 'm/s, spiral out (+) / in (-)' },
  heightRate = { default = 0, min = -50, max = 50, doc = 'm/s, crane up (+) / down (-)' },
  minRadius = { default = 2, min = 0.5, max = 100 },
  maxSweep = { default = 0, min = 0, max = 3600, doc = 'deg; stop orbiting after this much (0 = endless)' },
  pan = { default = 0, min = -90, max = 90, doc = 'deg framing offset' },
  tilt = { default = 0, min = -89, max = 89 },
  roll = { default = 0, min = -90, max = 90 },
  positionSmoothing = { default = 0.15, min = 0, max = 5 },
  lookSmoothing = { default = 0.08, min = 0, max = 5 },
  fov = { default = 50, min = 2, max = 120 },
})

local M = params.shotModule('orbit', SCHEMA)

function M.new(p, startPosition)
  local self = {
    params = p, heading = rm.heading(p.heading, p.headingLag), posS = spring.Spring3(), aimS = spring.Spring3(),
    focus = focusLib.new(), startPosition = startPosition and startPosition:clone() or nil,
    swept = 0, dr = 0, dh = 0,
  }
  self.settleTime = base.settleWindow(p.positionSmoothing, p.lookSmoothing, p.headingLag)

  function self.setParams(np)
    local old = self.params
    if old.angle ~= np.angle then self.swept = 0 end
    if old.radius ~= np.radius then self.dr = 0 end
    if old.height ~= np.height then self.dh = 0 end
    self.params = np
    self.heading:setMode(np.heading, np.headingLag)
    self.settleTime = base.settleWindow(np.positionSmoothing, np.lookSmoothing, np.headingLag)
  end

  function self.update(simDt, realDt)
    local p = self.params
    local car, idx = base.resolveCar(p.car)
    if car == nil then return nil, 'car ' .. tostring(idx) .. ' not found' end
    self.lastCarIndex = idx
    local dt = base.step(self, simDt, realDt)
    if dt == nil then
      if self.lastPoseCache then return self.lastPoseCache end
      dt = 1e-3
    end
    local subject = rm.subjectPoint(car, p.target, p.targetOffset)
    local fr = self.heading:update(car, dt)

    if p.maxSweep <= 0 or math.abs(self.swept) < p.maxSweep then
      self.swept = self.swept + p.rate * dt
      if p.maxSweep > 0 then self.swept = math.clamp(self.swept, -p.maxSweep, p.maxSweep) end
    end
    self.dr = self.dr + p.radiusRate * dt
    self.dh = self.dh + p.heightRate * dt
    local r = math.clamp(p.radius + self.dr, p.minRadius, 300)
    local h = math.clamp(p.height + self.dh, -5, 300)
    local a = math.rad(p.angle + self.swept)
    local desiredL = vec3(math.sin(a) * r, h, -math.cos(a) * r)

    if self.startPosition then
      self.posS:reset(rm.toLocal(fr, subject, self.startPosition))
      self.startPosition = nil
    end
    local offL = desiredL
    if p.positionSmoothing > 0 then offL = self.posS:update(desiredL, p.positionSmoothing, dt) else self.posS:reset(desiredL) end
    local camPos, occluded, clamped = base.safety(rm.toWorld(fr, subject, offL), subject, p, car.position.y - 0.5)
    self.occluded, self.clamped = occluded, clamped

    local aimLocal = p.lookSmoothing > 0 and self.aimS:update(vec3(), p.lookSmoothing, dt) or vec3()
    local lookDir = rm.toWorld(fr, subject, aimLocal) - camPos
    local refUp = p.heading == 'rigid' and fr.up or rm.UP
    if p.pan ~= 0 or p.tilt ~= 0 then lookDir = rm.yawPitch(rm.frame(lookDir, refUp), p.pan, p.tilt) end
    local dof = self.focus:update(p.focus, camPos, lookDir, subject, p.focusSmoothing, p.focusDistance, dt)
    self.lastPoseCache = base.pose(camPos, lookDir, p.roll, p.fov, dof, refUp)
    return self.lastPoseCache
  end

  function self.status()
    return { shot_type = M.name, car = self.lastCarIndex, occluded = self.occluded, ground_clamped = self.clamped,
      swept_deg = self.swept, params = self.params }
  end
  return self
end

return M
