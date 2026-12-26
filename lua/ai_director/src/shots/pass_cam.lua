-- pass_cam: a planted camera for the moment a car goes past. From studying F1 (2025), docs/F1_STUDY.md:
--   pass = whip  : hold still on the empty road, let the car come, then whip round with it as it
--                  passes and settle on it driving away (the film: about 180 deg in under a second).
--   pass = hold  : never move. The car blurs through the frame (kerb cam).
--   pass = track : follow it the whole way, like a normal operator.
-- `approach = lock` keeps the lens on the road before the car arrives, `track` follows the car in.
-- Placement follows the track's AI line (`place = track`), so it works in corners: `lead` m ahead of
-- the car, `side` m from the racing line or (`from = edge`) beyond the edge of the asphalt.

local spring = require('src/spring')
local rm = require('src/rig_math')
local base = require('src/shot_base')
local params = require('src/params')
local focusLib = require('src/focus')
local trackPlace = require('src/track_place')

local SCHEMA = base.commonSchema({
  place = { default = 'track', enum = { 'track', 'world' } },
  position = { default = { 0, 0, 0 }, vec = 3, min = -100000, max = 100000, doc = 'world xyz for place=world' },
  lead = { default = 110, min = -500, max = 3000, doc = 'm ahead of the car along the track' },
  side = { default = 1.5, min = -300, max = 300, doc = 'm, + right / - left' },
  from = { default = 'edge', enum = { 'line', 'edge' }, doc = 'measure side from the racing line or the track edge' },
  height = { default = 0.5, min = 0.08, max = 300, doc = 'm above ground' },
  approach = { default = 'lock', enum = { 'lock', 'track' }, doc = 'before the car arrives: locked on the road, or following it' },
  aimBack = { default = 45, min = -1000, max = 1000, doc = 'm up the road the locked lens points at (negative = down the road)' },
  moveRate = { default = 0, min = -80, max = 80, doc = 'm/s the camera travels against the traffic (helicopter counter-move)' },
  pass = { default = 'whip', enum = { 'whip', 'hold', 'track' } },
  whipTime = { default = 0.9, min = 0.1, max = 10, doc = 's' },
  whipLead = { default = 0.35, min = 0, max = 5, doc = 's before the closest point that the whip starts' },
  lookSmoothing = { default = 0.12, min = 0.01, max = 5, doc = 's operator lag when following' },
  tilt = { default = 0, min = -80, max = 80, doc = 'deg, framing offset, + = more sky' },
  roll = { default = 0, min = -90, max = 90 },
  fov = { default = 40, min = 2, max = 120 },
  groundClearance = { default = 0.08, min = 0.05, max = 50 },
  avoidOcclusion = { default = false },
})

local M = params.shotModule('pass_cam', SCHEMA)

local function yawOf(d) return math.deg(math.atan2(d.x, d.z)) end
local function pitchOf(d) return math.deg(math.atan2(d.y, math.sqrt(d.x * d.x + d.z * d.z))) end
local function wrap(a) return (a + 180) % 360 - 180 end
local function dirOf(yaw, pitch)
  local y, p = math.rad(yaw), math.rad(pitch)
  return vec3(math.sin(y) * math.cos(p), math.sin(p), math.cos(y) * math.cos(p))
end
local function smooth(u) u = math.clamp(u, 0, 1); return u * u * (3 - 2 * u) end

function M.new(p, startPosition)
  local self = { params = p, focus = focusLib.new(), phase = 'approach', closest = math.huge }
  self.settleTime = 0

  local function plant(car)
    local q = self.params
    local fwd
    if q.place == 'world' then
      self.anchor = params.vec(q.position)
      fwd = rm.flat(self.anchor - car.position) or rm.flat(car.look) or vec3(0, 0, 1)
      self.placedBy = 'world'
      self.aim = self.anchor - fwd * q.aimBack
    else
      self.anchor, fwd, self.placedBy = trackPlace.ahead(car, q.lead, q.side, q.from)
      trackPlace.onGround(self.anchor, q.height, car.position.y)
      self.aim = trackPlace.ahead(car, q.lead - q.aimBack, 0, 'line')
    end
    trackPlace.onGround(self.aim, 0.6, car.position.y)
    self.fwd, self.moved = fwd, 0
    self.phase, self.whipAge, self.closest = 'approach', 0, math.huge
    self.yaw, self.carYaw = nil, nil
    self.yawV, self.pitchV = 0, 0
  end

  function self.setClock(fn) self.shotClock = fn end

  function self.setParams(np)
    local o = self.params
    self.params = np
    for _, k in ipairs({ 'place', 'lead', 'side', 'from', 'height', 'aimBack' }) do
      if o[k] ~= np[k] then self.anchor = nil end
    end
    for i = 1, 3 do if o.position[i] ~= np.position[i] then self.anchor = nil end end
  end

  function self.update(simDt, realDt)
    local p = self.params
    local car, idx = base.resolveCar(p.car)
    if car == nil then return nil, 'car ' .. tostring(idx) .. ' not found' end
    if self.lastCarIndex ~= idx then self.anchor = nil; self.lastCarIndex = idx end
    -- Inside shot_run the spot is fixed at t0, so the QC pass and the recording use the same place.
    if self.anchor == nil or (self.shotClock and self.shotClock() <= 0) then plant(car) end
    local dt = math.clamp(simDt, 0, 0.1)

    local subject = rm.subjectPoint(car, p.target, p.targetOffset)
    if not (self.shotClock and self.shotClock() <= 0) then self.moved = self.moved + p.moveRate * dt end
    local pos = base.safety(self.anchor - self.fwd * self.moved, subject, p, nil)
    local toCar = subject - pos
    local dist = toCar:length()
    self.closest = math.min(self.closest, dist)

    -- Bearing of the car, unwrapped so the whip always turns the way the car went.
    local bearing, pitch = yawOf(toCar), pitchOf(toCar)
    if self.carYaw == nil then self.carYaw = bearing else self.carYaw = self.carYaw + wrap(bearing - self.carYaw) end
    if self.yaw == nil then
      if p.approach == 'lock' or p.pass == 'hold' then
        local a = self.aim - pos
        self.yaw = self.carYaw + wrap(yawOf(a) - self.carYaw)
        self.pitch = pitchOf(a)
      else
        self.yaw, self.pitch = self.carYaw, pitch
      end
    end

    -- Seconds until the car is level with the camera.
    local vel = car.velocity or vec3()
    local v2 = vel.x * vel.x + vel.z * vel.z
    local eta = v2 > 1 and (toCar.x * vel.x + toCar.z * vel.z) / -v2 or math.huge
    self.eta = eta

    if p.pass == 'whip' and self.phase == 'approach' and eta < p.whipLead and dist < math.max(60, p.lead * 0.6) then
      self.phase, self.whipAge = 'whip', 0
      self.fromYaw, self.fromPitch = self.yaw, self.pitch
    end
    if self.phase == 'whip' then
      self.whipAge = self.whipAge + dt
      local e = smooth(self.whipAge / p.whipTime)
      self.yaw = self.fromYaw + (self.carYaw - self.fromYaw) * e
      self.pitch = self.fromPitch + (pitch - self.fromPitch) * e
      if self.whipAge >= p.whipTime then self.phase, self.yawV, self.pitchV = 'depart', 0, 0 end
    elseif p.pass ~= 'hold' and (self.phase == 'depart' or p.approach == 'track' or p.pass == 'track') and dt > 0 then
      self.yaw, self.yawV = spring.damp(self.yaw, self.carYaw, self.yawV, p.lookSmoothing, dt)
      self.pitch, self.pitchV = spring.damp(self.pitch, pitch, self.pitchV, p.lookSmoothing, dt)
    end

    local look = dirOf(self.yaw, math.clamp(self.pitch + p.tilt, -89, 89))
    local dof = self.focus:update(p.focus, pos, look, subject, p.focusSmoothing, p.focusDistance, dt)
    self.lastPoseCache = base.pose(pos, look, p.roll, p.fov, dof)
    return self.lastPoseCache
  end

  function self.status()
    local a = self.anchor
    return { shot_type = M.name, car = self.lastCarIndex, phase = self.phase, placed_by = self.placedBy,
      anchor = a and { a.x, a.y, a.z } or nil, closest_m = self.closest < 1e6 and self.closest or nil,
      eta_s = self.eta and math.abs(self.eta) < 1e6 and self.eta or nil, params = self.params }
  end
  return self
end

return M
