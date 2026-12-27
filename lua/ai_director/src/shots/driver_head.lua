-- driver_head: the driver's own eyes. The camera sits where the car puts the driver's head and moves like a head: it turns into the
-- corner, leans against side G, dips under braking, and keeps the horizon steadier than the car does.

local spring = require('src/spring')
local rm = require('src/rig_math')
local base = require('src/shot_base')
local params = require('src/params')
local focusLib = require('src/focus')

local SCHEMA = {
  car = { default = -1, int = true, min = -1, max = 1000, doc = 'car index, -1 = focused car' },
  offset = { default = { 0, 0, 0 }, vec = 3, min = -3, max = 3, doc = '[right, up, forward] m added to the driver\'s eyes' },
  pan = { default = 0, min = -180, max = 180, doc = 'deg, + right (180 = look back)' },
  tilt = { default = -2, min = -60, max = 60, doc = 'deg, + up' },
  fov = { default = 58, min = 10, max = 110 },
  lookIntoCorner = { default = 7, min = 0, max = 40, doc = 'deg the head turns per side G' },
  maxLook = { default = 16, min = 0, max = 60, doc = 'deg, limit of that turn' },
  leanPerG = { default = 0.02, min = -0.2, max = 0.2, doc = 'm the head moves to the outside per side G' },
  divePerG = { default = 0.02, min = -0.2, max = 0.2, doc = 'm the head moves forward per G of braking' },
  nodPerG = { default = 1.0, min = -10, max = 10, doc = 'deg the view drops per G of braking' },
  tiltPerG = { default = 1.0, min = -10, max = 10, doc = 'deg the head leans into the corner per side G' },
  maxMove = { default = 0.07, min = 0, max = 0.3, doc = 'm, limit of the head movement' },
  horizon = { default = 0.6, min = 0, max = 1, doc = '0 = fixed to the car, 1 = level horizon' },
  smoothing = { default = 0.35, min = 0.1, max = 3, doc = 's' },
  focus = { default = 'off', enum = { 'off', 'raycast', 'fixed' }, doc = 'DOF mode (needs YEBIS)' },
  focusDistance = { default = 20, min = 0.1, max = 1000 },
  focusSmoothing = { default = 0.3, min = 0, max = 5 },
}

local M = params.shotModule('driver_head', SCHEMA)
M.mounted = true

function M.new(p)
  local self = { params = p, vel = spring.Spring3(), focus = focusLib.new(), settleTime = base.settleWindow(p.smoothing) }
  function self.setParams(np) self.params = np; self.settleTime = base.settleWindow(np.smoothing) end

  function self.update(simDt, realDt)
    local p = self.params
    local car, idx = base.resolveCar(p.car)
    if car == nil then return nil, 'car ' .. tostring(idx) .. ' not found' end
    if self.lastCarIndex ~= idx or (self.lastPos and car.position:distance(self.lastPos) > 25) then self.vel = spring.Spring3() end
    self.lastCarIndex, self.lastPos = idx, car.position:clone()
    local dt = base.step(self, simDt, realDt) or 0
    self.vel:update(car.velocity or vec3(), p.smoothing, dt)
    local fr = rm.carFrame(car)
    local g = self.vel.velocity * (1 / 9.81)
    local gRight, gFwd = math.clamp(g:dot(fr.right), -4, 4), math.clamp(g:dot(fr.fwd), -4, 4)

    local eyes
    if car.driverEyesPosition and car.bodyTransform then
      local ok, w = pcall(function () return car.bodyTransform:transformPoint(car.driverEyesPosition) end)
      if ok and rm.finite(w) and w:distance(car.position) < 5 then eyes = w end
    end
    self.eyesFound = eyes ~= nil
    if not eyes then eyes = car.position + fr.up * 0.95 end
    local lim = p.maxMove
    local pos = eyes + fr.right * (p.offset[1] + math.clamp(-p.leanPerG * gRight, -lim, lim)) + fr.up * p.offset[2]
      + fr.fwd * (p.offset[3] + math.clamp(-p.divePerG * gFwd, -lim, lim))

    -- the head keeps the horizon steadier than the car: mix the car's frame with a level one
    local nose = rm.flat(car.look) or fr.fwd
    local head = rm.frame(fr.fwd:clone():lerp(nose, p.horizon), fr.up:clone():lerp(rm.UP, p.horizon))
    local look = rm.yawPitch(head, p.pan + math.clamp(p.lookIntoCorner * gRight, -p.maxLook, p.maxLook), p.tilt + p.nodPerG * math.min(0, gFwd))
    local dof = self.focus:update(p.focus, pos, look, nil, p.focusSmoothing, p.focusDistance, dt)
    self.lastPoseCache = base.pose(pos, look, -p.tiltPerG * gRight, p.fov, dof, head.up)
    return self.lastPoseCache
  end

  function self.status()
    return { shot_type = M.name, car = self.lastCarIndex, eyes_found = self.eyesFound, params = self.params }
  end
  return self
end

return M
