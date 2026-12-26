-- swish_pan: a small camera bolted to the car that holds one view, whips round to a second one,
-- and holds again. From studying F1 (2025), docs/F1_STUDY.md: the film's on-car heads could only PAN
-- (tilt was locked before the run), so the car stays rock solid in frame while the world blurs past.
-- With panTime = 0 it is a plain locked-off mount looking along `panFrom`.
--
-- `mount` is where the camera sits. With units = 'car' it scales with the car, so one preset fits a
-- GT3 and a formula car: [right, up, forward], where right 1 = the edge of the body (mirrors
-- included), up 1 = roof height above the floor, forward 1 = the nose, -1 = the tail.
-- `panFrom` / `panTo`: 0 = ahead, 90 = right, 180 = behind, -90 = left. The head turns the way the
-- numbers run, so -20 -> -170 goes round the left side and -20 -> 190 goes round the right.

local rm = require('src/rig_math')
local base = require('src/shot_base')
local params = require('src/params')
local focusLib = require('src/focus')

local SCHEMA = base.commonSchema({
  units = { default = 'car', enum = { 'car', 'm' }, doc = "'car' = mount scales with the car body, 'm' = metres from its bounding-box centre / floor" },
  mount = { default = { -0.62, 0.8, 0.45 }, vec = 3, min = -20, max = 20, doc = '[right, up, forward], see units' },
  clearBody = { default = true, doc = 'lift the camera if the mount would sit inside the bodywork' },
  bodyGap = { default = 0.12, min = 0.02, max = 1, doc = 'm above the bodywork (clearBody)' },
  panFrom = { default = -14, min = -720, max = 720, doc = 'deg, first view. 0 ahead, 90 right, 180 behind' },
  panTo = { default = -190, min = -720, max = 720, doc = 'deg, second view' },
  holdBefore = { default = 1.4, min = 0, max = 60, doc = 's on the first view' },
  panTime = { default = 1.0, min = 0, max = 10, doc = 's for the whip (0 = never pans)' },
  panBack = { default = 0, min = 0, max = 60, doc = 's on the second view before whipping back (0 = stay)' },
  tilt = { default = -4, min = -60, max = 60, doc = 'deg, locked for the whole shot' },
  roll = { default = 0, min = -90, max = 90 },
  rollFollow = { default = 1, min = 0, max = 1, doc = '1 = horizon tilts with the car, 0 = level horizon' },
  vibration = { default = 0.05, min = 0, max = 2, doc = 'deg of mount buzz at 250 km/h' },
  fov = { default = 64, min = 5, max = 120, doc = 'vertical FOV, deg (the film: 10-15 mm full frame)' },
})

local M = params.shotModule('swish_pan', SCHEMA)
M.mounted = true

local function carBox(car)
  local s, c = car.aabbSize, car.aabbCenter
  if s and c and rm.finite(s) and rm.finite(c) and s.x > 0.5 and s.y > 0.3 and s.z > 1 then return s, c end
  return vec3(1.95, 1.2, 4.6), vec3(0, 0.6, 0)
end

---Mount position in the car frame {right, up, forward}, metres from car.position.
local function mountLocal(car, p)
  local s, c = carBox(car)
  local floor = c.y - s.y * 0.5
  -- aabbCenter.x is close to 0 on every car, so its sign convention does not matter here.
  if p.units == 'car' then
    return vec3(p.mount[1] * s.x * 0.5, floor + p.mount[2] * s.y, c.z + p.mount[3] * s.z * 0.5)
  end
  return vec3(p.mount[1], floor + p.mount[2], c.z + p.mount[3])
end

---How far to raise the mount so it clears the bodywork: a ray straight down the car's own up axis
---from above the roof. Returns 0 when nothing is hit or the scene API is unavailable.
local function bodyLift(car, idx, l, gap)
  local lift = 0
  pcall(function ()
    if not (render and render.createRay and ac.findNodes) then return end
    local fr = rm.carFrame(car)
    local s, c = carBox(car)
    local top = c.y + s.y * 0.5 + 0.5
    local from = rm.toWorld(fr, car.position, vec3(l.x, top, l.z))
    local nodes = ac.findNodes('carRoot:' .. idx)
    local d = nodes and nodes:raycast(render.createRay(from, fr.up * -1, top + 1))
    if type(d) == 'number' and d >= 0 then lift = math.clamp(top - d + gap - l.y, 0, 0.6) end
  end)
  return lift
end

local function smoother(u)
  u = math.clamp(u, 0, 1)
  return u * u * u * (u * (u * 6 - 15) + 10)
end

---Pan angle at shot time t.
function M.panAt(p, t)
  if p.panTime <= 0 then return p.panFrom, 'hold' end
  local d = p.panTo - p.panFrom
  local t1 = p.holdBefore + p.panTime
  if t < p.holdBefore then return p.panFrom, 'before' end
  if t < t1 then return p.panFrom + d * smoother((t - p.holdBefore) / p.panTime), 'whip' end
  if p.panBack <= 0 or t < t1 + p.panBack then return p.panTo, 'after' end
  local u = (t - t1 - p.panBack) / p.panTime
  return p.panTo - d * smoother(u), u < 1 and 'whip_back' or 'back'
end

function M.new(p, startPosition)
  local self = { params = p, focus = focusLib.new(), age = 0, buzz = 0, lift = nil, phase = 'before' }
  -- No springs: the mount is rigid, so a blend from the old view is all the settling needed.
  self.settleTime = 0

  function self.setClock(fn) self.shotClock = fn end

  function self.setParams(np)
    local o, a, b = self.params, self.params.mount, np.mount
    if a[1] ~= b[1] or a[2] ~= b[2] or a[3] ~= b[3] or o.units ~= np.units or o.bodyGap ~= np.bodyGap then self.lift = nil end
    if o.panFrom ~= np.panFrom or o.panTo ~= np.panTo or o.panTime ~= np.panTime or o.holdBefore ~= np.holdBefore then self.age = 0 end
    self.params = np
  end

  function self.update(simDt, realDt)
    local p = self.params
    local car, idx = base.resolveCar(p.car)
    if car == nil then return nil, 'car ' .. tostring(idx) .. ' not found' end
    if self.lastCarIndex ~= idx then self.lift = nil; self.lastCarIndex = idx end
    self.age = self.age + math.clamp(simDt, 0, 0.1)
    self.buzz = self.buzz + math.clamp(simDt, 0, 0.1)
    -- Inside shot_run the whip is timed from t0, so settle frames and the preroll don't count.
    if self.shotClock then self.age = math.max(0, self.shotClock()) end

    local l = mountLocal(car, p)
    if not p.clearBody then self.lift = 0 end
    if self.lift == nil then self.lift = bodyLift(car, idx, l, p.bodyGap) end
    l.y = l.y + self.lift

    local fr = rm.carFrame(car)
    local pos = rm.toWorld(fr, car.position, l)
    local pan, phase = M.panAt(p, self.age)
    self.pan, self.phase = pan, phase

    -- Mount buzz: grows with speed, on shot time so a paused frame stays still.
    local tilt, yaw = p.tilt, pan
    if p.vibration > 0 then
      local k = p.vibration * math.clamp((car.speedKmh or 0) / 250, 0, 1.4)
      local t = self.buzz * math.pi * 2
      tilt = tilt + k * (math.sin(t * 17.3) * 0.6 + math.sin(t * 23.9 + 1.3) * 0.4)
      yaw = yaw + k * 0.5 * math.sin(t * 13.7 + 0.7)
    end
    local look = rm.yawPitch(fr, yaw, tilt)
    local up = (fr.up * p.rollFollow + rm.UP * (1 - p.rollFollow)):normalize()
    local dof = self.focus:update(p.focus, pos, look, rm.subjectPoint(car, p.target, p.targetOffset),
      p.focusSmoothing, p.focusDistance, simDt)
    self.lastPoseCache = base.pose(pos, look, p.roll, p.fov, dof, up)
    return self.lastPoseCache
  end

  function self.status()
    return { shot_type = M.name, car = self.lastCarIndex, phase = self.phase, pan = self.pan,
      body_lift_m = self.lift, params = self.params }
  end
  return self
end

return M
