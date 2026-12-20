-- tripod: a camera planted beside the track that pans to follow the car (DroneCamPro's
-- "track" mode, unlocked from the car). Options that make it more than a trackside cam:
--   zoom = lock   : FOV follows distance so the car stays the same size in frame
--                   (`frameHeight` m of world visible at the car), like a broadcast operator.
--   dollyRate     : move the tripod along its initial lens axis. With zoom = lock this is the
--                   "vertigo" dolly-zoom: background warps while the car stays the same size.
--   truckRate     : slide sideways on a rail (slider shot).
--   leapfrog      : when the car has passed and is far away, re-plant ahead of it (a cut).
-- Placement: `place = auto` puts it `lead` m ahead of the car along its heading, `side` m to the
-- right (negative = left), `height` m above the ground there; `place = world` uses `position`.

local spring = require('src/spring')
local rm = require('src/rig_math')
local base = require('src/shot_base')
local ground = require('src/ground')
local params = require('src/params')
local focusLib = require('src/focus')

local SCHEMA = base.commonSchema({
  place = { default = 'auto', enum = { 'auto', 'world' } },
  position = { default = { 0, 0, 0 }, vec = 3, min = -100000, max = 100000, doc = 'world xyz for place=world' },
  lead = { default = 45, min = -500, max = 2000, doc = 'm ahead of the car (place=auto)' },
  side = { default = 7, min = -500, max = 500, doc = 'm right (+) / left (-) of the car path' },
  height = { default = 1.1, min = 0.1, max = 500, doc = 'm above ground' },
  lookSmoothing = { default = 0.12, min = 0, max = 5, doc = 's operator lag on the pan' },
  pan = { default = 0, min = -90, max = 90 },
  tilt = { default = 0, min = -89, max = 89 },
  roll = { default = 0, min = -90, max = 90 },
  zoom = { default = 'fixed', enum = { 'fixed', 'lock' } },
  frameHeight = { default = 4, min = 0.3, max = 200, doc = 'm visible vertically at the car (zoom=lock)' },
  minFov = { default = 4, min = 1, max = 120 },
  maxFov = { default = 80, min = 1, max = 120 },
  zoomSmoothing = { default = 0.2, min = 0, max = 5 },
  dollyRate = { default = 0, min = -50, max = 50, doc = 'm/s along the initial lens axis' },
  truckRate = { default = 0, min = -50, max = 50, doc = 'm/s sideways' },
  leapfrog = { default = false },
  leapDistance = { default = 60, min = 5, max = 2000, doc = 'm past the camera before re-planting' },
  fov = { default = 35, min = 2, max = 120 },
  avoidOcclusion = { default = false },
})

local M = params.shotModule('tripod', SCHEMA)

function M.new(p, startPosition)
  local self = { params = p, aimS = spring.Spring3(), fovS = spring.Spring1(), focus = focusLib.new(),
    anchor = nil, axisLook = nil, axisRight = nil, travel = 0, slide = 0, plants = 0 }
  self.settleTime = base.settleWindow(p.lookSmoothing, p.zoomSmoothing)

  local function plant(car)
    local q = self.params
    local pos
    if q.place == 'world' then
      pos = params.vec(q.position)
    else
      local fwd = rm.flat(car.velocity and car.velocity:lengthSquared() > 4 and car.velocity or car.look) or vec3(0, 0, 1)
      local right = fwd:clone():cross(rm.UP):normalize() * -1
      pos = car.position + fwd * q.lead + right * q.side
      local gy = ground.groundHeight(pos) or car.position.y
      pos.y = gy + q.height
    end
    self.anchor = pos
    local toCar = rm.flat(car.position - pos) or vec3(0, 0, 1)
    self.axisLook = toCar
    self.axisRight = toCar:clone():cross(rm.UP):normalize() * -1
    self.travel, self.slide = 0, 0
    self.aimS.initialized = false
    self.fovS.initialized = false
    self.plants = self.plants + 1
  end

  function self.setParams(np)
    local old = self.params
    self.params = np
    if old.place ~= np.place or old.lead ~= np.lead or old.side ~= np.side or old.height ~= np.height or
        old.position[1] ~= np.position[1] or old.position[2] ~= np.position[2] or old.position[3] ~= np.position[3] then
      self.anchor = nil
    end
    self.settleTime = base.settleWindow(np.lookSmoothing, np.zoomSmoothing)
  end

  function self.update(simDt, realDt)
    local p = self.params
    local car, idx = base.resolveCar(p.car)
    if car == nil then return nil, 'car ' .. tostring(idx) .. ' not found' end
    if self.lastCarIndex ~= idx then self.anchor = nil; self.lastCarIndex = idx end
    local dt = base.step(self, simDt, realDt)
    if dt == nil then
      if self.lastPoseCache then return self.lastPoseCache end
      dt = 1e-3
    end
    if self.anchor == nil then plant(car) end
    local subject = rm.subjectPoint(car, p.target, p.targetOffset)

    if p.leapfrog then
      local rel = subject - self.anchor
      local vel = car.velocity or vec3()
      local passed = rel:dot(rm.flat(vel) or rm.flat(car.look) or vec3(0, 0, 1)) > 0
      if passed and rel:length() > p.leapDistance then plant(car) end
    end

    self.travel = self.travel + p.dollyRate * dt
    self.slide = self.slide + p.truckRate * dt
    local desired = self.anchor + self.axisLook * self.travel + self.axisRight * self.slide
    local gy = ground.groundHeight(desired)
    if gy and p.place == 'auto' then desired.y = gy + p.height end
    local camPos, occluded, clamped = base.safety(desired, subject, p, nil)
    self.occluded, self.clamped = occluded, clamped

    -- Operator lag: smooth the lens direction (angular), not the aim point, so the pan trails
    -- most when the car crosses close and fast, like a real camera operator.
    local lookDir = (subject - camPos):normalize()
    if p.lookSmoothing > 0 and self.aimS.initialized then
      lookDir = self.aimS:update(lookDir, p.lookSmoothing, dt):clone()
    else
      self.aimS:reset(lookDir)
    end
    if p.pan ~= 0 or p.tilt ~= 0 then lookDir = rm.yawPitch(rm.frame(lookDir, rm.UP), p.pan, p.tilt) end

    local fov = p.fov
    if p.zoom == 'lock' then
      local dist = math.max(0.5, camPos:distance(subject))
      local target = math.deg(2 * math.atan(p.frameHeight * 0.5 / dist))
      target = math.clamp(target, p.minFov, math.max(p.minFov, p.maxFov))
      if p.zoomSmoothing > 0 and self.fovS.initialized then
        fov = self.fovS:update(target, p.zoomSmoothing, dt)
      else
        self.fovS:reset(target)
        fov = target
      end
    end
    local dof = self.focus:update(p.focus, camPos, lookDir, subject, p.focusSmoothing, p.focusDistance, dt)
    self.lastPoseCache = base.pose(camPos, lookDir, p.roll, fov, dof)
    return self.lastPoseCache
  end

  function self.status()
    return { shot_type = M.name, car = self.lastCarIndex, occluded = self.occluded, ground_clamped = self.clamped,
      anchor = self.anchor and { self.anchor.x, self.anchor.y, self.anchor.z } or nil, plants = self.plants,
      fov = self.lastPoseCache and self.lastPoseCache.fov or nil, params = self.params }
  end
  return self
end

return M
