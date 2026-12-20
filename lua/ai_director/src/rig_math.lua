-- Reference frames for car-relative camera work.
--
-- Learned from DroneCamPro's heading-lock system: a camera "attached" to a car is just a pose
-- expressed in some frame that rides with the car. Which frame you pick is the whole look of
-- the shot:
--   world  : frame frozen at shot start. The camera translates with the car but never turns,
--            so the car rotates under it (helicopter / parallel tracking shot).
--   yaw    : car heading, horizon kept level (classic chase / orbit).
--   travel : direction of travel, so drifts read as the car sliding sideways in frame.
--   rigid  : full car orientation incl. pitch and roll (hard-mounted, like a bumper cam).
-- Each frame can lag behind the car with a spring (DroneCamPro's heading_lag).
--
-- Local coordinates are always {right, up, forward} in metres.
-- AC convention: cross(forward, up) points LEFT, so right = -cross(forward, up).

local spring = require('src/spring')

local M = {}
local UP = vec3(0, 1, 0)
M.UP = UP
M.HEADINGS = { 'world', 'yaw', 'travel', 'rigid' }
M.TARGETS = { 'body', 'origin', 'wheel_fl', 'wheel_fr', 'wheel_rl', 'wheel_rr' }

local function finite(v)
  return v ~= nil and v.x == v.x and v.y == v.y and v.z == v.z and
      math.abs(v.x) < 1e9 and math.abs(v.y) < 1e9 and math.abs(v.z) < 1e9
end
M.finite = finite

local function flat(v)
  local f = vec3(v.x, 0, v.z)
  if f:lengthSquared() < 1e-8 then return nil end
  return f:normalize()
end
M.flat = flat

---Orthonormal frame from a forward and an approximate up. Returns {fwd, up, right}.
function M.frame(fwd, up)
  local f = (finite(fwd) and fwd:lengthSquared() > 1e-10) and fwd:clone():normalize() or vec3(0, 0, 1)
  local u = (finite(up) and up:lengthSquared() > 1e-10) and up:clone() or UP:clone()
  u = u - f * u:dot(f)
  if u:lengthSquared() < 1e-8 then
    u = math.abs(f.y) < 0.9 and UP:clone() or vec3(0, 0, 1)
    u = u - f * u:dot(f)
  end
  u:normalize()
  local right = f:clone():cross(u):normalize() * -1
  return { fwd = f, up = u, right = right }
end

function M.toWorld(fr, origin, l)
  return origin + fr.right * l.x + fr.up * l.y + fr.fwd * l.z
end

function M.dirToWorld(fr, l)
  return fr.right * l.x + fr.up * l.y + fr.fwd * l.z
end

function M.toLocal(fr, origin, p)
  local d = p - origin
  return vec3(d:dot(fr.right), d:dot(fr.up), d:dot(fr.fwd))
end

function M.dirToLocal(fr, d)
  return vec3(d:dot(fr.right), d:dot(fr.up), d:dot(fr.fwd))
end

---The car's own rigid frame (nose, roof, right side).
function M.carFrame(car)
  return M.frame(car.look, car.up or UP)
end

---Where on the car to point at / anchor to (DroneCamPro follow targets + a free local offset).
---@param target string @body | origin | wheel_fl | wheel_fr | wheel_rl | wheel_rr
---@param offset table|nil @{right, up, forward} in the car's rigid frame
function M.subjectPoint(car, target, offset)
  local p
  if target == 'origin' then
    p = car.position:clone()
  elseif target and target:sub(1, 6) == 'wheel_' then
    local idx = ({ wheel_fl = 0, wheel_fr = 1, wheel_rl = 2, wheel_rr = 3 })[target]
    local w = car.wheels and car.wheels[idx]
    p = (w and w.position and finite(w.position)) and w.position:clone() or nil
  end
  if p == nil then
    -- Body centre: bounding-box centre in world space (DroneCamPro's default target), which sits
    -- in the middle of the car instead of at its floor-level origin.
    if car.bodyTransform and car.aabbCenter then
      local ok, c = pcall(function () return car.bodyTransform:transformPoint(car.aabbCenter) end)
      if ok and finite(c) then p = c end
    end
    p = p or car.position:clone()
  end
  if offset and (offset[1] ~= 0 or offset[2] ~= 0 or offset[3] ~= 0) then
    local fr = M.carFrame(car)
    p = p + fr.right * offset[1] + fr.up * offset[2] + fr.fwd * offset[3]
  end
  return p
end

-- ---------------------------------------------------------------- heading tracker

local Heading = {}
Heading.__index = Heading

---@param mode string @world | yaw | travel | rigid
---@param lag number @seconds of spring lag on the frame (0 = locked)
function M.heading(mode, lag)
  return setmetatable({ mode = mode, lag = lag or 0, fwd = spring.Spring3(), up = spring.Spring3(), frozen = nil }, Heading)
end

function Heading:targetVectors(car)
  local mode = self.mode
  if mode == 'rigid' then
    return car.look:clone(), (car.up or UP):clone()
  end
  local nose = flat(car.look) or vec3(0, 0, 1)
  if mode == 'travel' then
    local vel = car.velocity
    local tf = vel and flat(vel)
    local speed = vel and math.sqrt(vel.x * vel.x + vel.z * vel.z) or 0
    -- Below ~10 km/h or when reversing, travel direction is noise: fall back to the nose.
    if tf and speed > 2.8 and tf:dot(nose) > -0.2 then return tf, UP:clone() end
  end
  return nose, UP:clone()
end

---Advances the frame. `dt` may be 0 (frozen).
function Heading:update(car, dt)
  if self.mode == 'world' then
    if self.frozen == nil then
      self.frozen = M.frame(flat(car.look) or vec3(0, 0, 1), UP)
    end
    return self.frozen
  end
  local f, u = self:targetVectors(car)
  if self.lag <= 0 or not self.fwd.initialized then
    self.fwd:reset(f)
    self.up:reset(u)
  elseif dt > 0 then
    self.fwd:update(f, self.lag, dt)
    self.up:update(u, self.lag, dt)
  end
  return M.frame(self.fwd.value, self.up.value)
end

function Heading:setMode(mode, lag)
  if mode ~= self.mode then self.frozen = nil end
  self.mode, self.lag = mode, lag or self.lag
end

-- ---------------------------------------------------------------- easing / splines

M.EASINGS = { 'linear', 'in', 'out', 'in_out', 'smooth' }

function M.ease(kind, t)
  if kind == 'in' then return t * t * t end
  if kind == 'out' then local u = 1 - t; return 1 - u * u * u end
  if kind == 'in_out' then
    if t < 0.5 then return 4 * t * t * t end
    local u = -2 * t + 2
    return 1 - u * u * u / 2
  end
  if kind == 'smooth' then return t * t * (3 - 2 * t) end
  return t
end

---Centripetal-ish uniform Catmull-Rom between p1 and p2 (works on numbers or vec3).
function M.catmull(p0, p1, p2, p3, t)
  local t2, t3 = t * t, t * t * t
  return (p1 * 2 + (p2 - p0) * t + (p0 * 2 - p1 * 5 + p2 * 4 - p3) * t2 + (p1 * 3 - p0 - p2 * 3 + p3) * t3) * 0.5
end

---Builds a camera up vector with `rollDeg` of dutch / bank around the look direction.
---Positive roll banks left (up tilts toward camera-left), matching fpv_chase.
function M.rolledUp(lookDir, rollDeg, refUp)
  local ln = lookDir:clone():normalize()
  local camLeft = ln:clone():cross(refUp or UP)
  if camLeft:lengthSquared() < 1e-6 then camLeft = ln:clone():cross(vec3(0, 0, 1)) end
  camLeft:normalize()
  local levelUp = camLeft:clone():cross(ln):normalize()
  if levelUp:dot(refUp or UP) < 0 then levelUp = levelUp * -1 end
  if rollDeg == 0 then return levelUp end
  local r = math.rad(rollDeg)
  return levelUp * math.cos(r) + camLeft * math.sin(r)
end

---Rotates `look` by yaw (around `up`) then pitch (around the resulting right axis), degrees.
function M.yawPitch(fr, yawDeg, pitchDeg)
  local y, p = math.rad(yawDeg), math.rad(pitchDeg)
  -- yaw > 0 turns right, pitch > 0 looks up
  local dir = fr.fwd * (math.cos(y) * math.cos(p)) + fr.right * (math.sin(y) * math.cos(p)) + fr.up * math.sin(p)
  return dir
end

return M
