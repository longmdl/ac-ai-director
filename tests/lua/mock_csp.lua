-- Minimal stand-in for the CSP Lua runtime so the app's logic can be exercised outside the game
-- with plain LuaJIT. Only covers what ai_director uses. Not a faithful CSP emulation.

local cjson = require('cjson')

-- ---------------------------------------------------------------- vec3
local vec3mt = {}
vec3mt.__index = vec3mt
function vec3(x, y, z) return setmetatable({ x = x or 0, y = y or 0, z = z or 0 }, vec3mt) end
local function isv(v) return getmetatable(v) == vec3mt end
vec3mt.__add = function (a, b) return vec3(a.x + b.x, a.y + b.y, a.z + b.z) end
vec3mt.__sub = function (a, b) return vec3(a.x - b.x, a.y - b.y, a.z - b.z) end
vec3mt.__unm = function (a) return vec3(-a.x, -a.y, -a.z) end
vec3mt.__mul = function (a, b)
  if type(a) == 'number' then a, b = b, a end
  if type(b) == 'number' then return vec3(a.x * b, a.y * b, a.z * b) end
  return vec3(a.x * b.x, a.y * b.y, a.z * b.z)
end
vec3mt.__div = function (a, b)
  if type(b) == 'number' then return vec3(a.x / b, a.y / b, a.z / b) end
  return vec3(a.x / b.x, a.y / b.y, a.z / b.z)
end
function vec3mt:clone() return vec3(self.x, self.y, self.z) end
function vec3mt:set(x, y, z)
  if isv(x) then self.x, self.y, self.z = x.x, x.y, x.z else self.x, self.y, self.z = x, y, z end
  return self
end
function vec3mt:lengthSquared() return self.x * self.x + self.y * self.y + self.z * self.z end
function vec3mt:length() return math.sqrt(self:lengthSquared()) end
function vec3mt:distance(u) return (self - u):length() end
function vec3mt:dot(u) return self.x * u.x + self.y * u.y + self.z * u.z end
function vec3mt:scale(s, out) out = out or self; out.x, out.y, out.z = self.x * s, self.y * s, self.z * s; return out end
function vec3mt:normalize(out) local l = self:length(); if l == 0 then return self end; return self:scale(1 / l, out) end
function vec3mt:cross(u, out)
  out = out or self
  local a, b, c = self.x, self.y, self.z
  out.x, out.y, out.z = b * u.z - c * u.y, c * u.x - a * u.z, a * u.y - b * u.x
  return out
end
function vec3mt:lerp(u, t, out)
  out = out or self
  out.x, out.y, out.z = self.x + (u.x - self.x) * t, self.y + (u.y - self.y) * t, self.z + (u.z - self.z) * t
  return out
end
function rgbm() return {} end

function math.clamp(v, a, b) return math.min(math.max(v, a), b) end

-- ---------------------------------------------------------------- JSON / os
JSON = { parse = cjson.decode, stringify = cjson.encode }
local clock = 0
os.preciseClock = function () return clock end

-- ---------------------------------------------------------------- world
-- Flat ground at y = 0, plus a tall wall on the plane x = WALL_X (for occlusion tests).
MOCK = { wallX = nil, groundY = 0, logs = {}, sent = {}, socketCb = nil, cameraMode = 0 }

local function rayPlaneY(origin, dir, length, planeY)
  if math.abs(dir.y) < 1e-9 then return -1 end
  local t = (planeY - origin.y) / dir.y
  if t < 0 or t > length then return -1 end
  return t
end
local function rayPlaneX(origin, dir, length, planeX)
  if math.abs(dir.x) < 1e-9 then return -1 end
  local t = (planeX - origin.x) / dir.x
  if t < 0 or t > length then return -1 end
  return t
end

physics = {}
function physics.raycastTrack(origin, dir, length, outPos)
  local best = rayPlaneY(origin, dir, length, MOCK.groundY)
  if MOCK.wallX then
    local w = rayPlaneX(origin, dir, length, MOCK.wallX)
    if w >= 0 and (best < 0 or w < best) then best = w end
  end
  if best >= 0 and outPos then outPos:set(origin + dir * best) end
  return best
end

-- One car driving a circle (left-hander) at constant speed.
local car = { position = vec3(), velocity = vec3(), look = vec3(0, 0, 1), up = vec3(0, 1, 0), side = vec3(1, 0, 0), speedKmh = 0 }
MOCK.car = car
MOCK.radius, MOCK.speed, MOCK.angle = 50, 30, 0
function MOCK.stepCar(dt)
  MOCK.angle = MOCK.angle + MOCK.speed / MOCK.radius * dt
  local a = MOCK.angle
  car.position = vec3(MOCK.radius * math.cos(a), 0.3, MOCK.radius * math.sin(a))
  local dir = vec3(-math.sin(a), 0, math.cos(a))
  car.velocity = dir * MOCK.speed
  car.look = dir
  car.side = dir:clone():cross(vec3(0, 1, 0)):normalize() -- AC: cross(look, up) = left
  car.speedKmh = MOCK.speed * 3.6
end
MOCK.stepCar(0)

local sim = { isReplayActive = true, isPaused = false, focusedCar = 0, carsCount = 1, cameraMode = 0,
  replayPlaybackRate = 1, dt = 0, cameraPosition = vec3(0, 20, 0), cameraLook = vec3(0, 0, 1) }
MOCK.sim = sim

ac = {}
function ac.getSim() return sim end
function ac.getCar(i) if i == 0 then return car end return nil end
function ac.getDriverName() return 'Test Driver' end
function ac.getCarName() return 'test_car' end
function ac.log(s) MOCK.logs[#MOCK.logs + 1] = s end
function ac.setMessage() end
function ac.onRelease(fn) MOCK.onRelease = fn end

local cam = nil
function ac.grabCamera()
  if MOCK.grabFails then return nil, 'held by other_script' end
  cam = {
    transform = { position = vec3(), look = vec3(0, 0, 1), up = vec3(0, 1, 0) },
    transformOriginal = { position = sim.cameraPosition:clone(), look = vec3(0, 0, 1) },
    fov = 56, dofFactor = 0, dofDistance = 0, ownShare = 1, _active = true,
  }
  function cam:active() return self._active end
  function cam:dispose() self._active = false end
  function cam:normalize() end
  MOCK.camera = cam
  return cam
end

web = {}
function web.socket(url, cb, params)
  MOCK.socketUrl = url
  MOCK.socketCb = cb
  return setmetatable({ close = function () end }, { __call = function (_, data) MOCK.sent[#MOCK.sent + 1] = cjson.decode(data) end })
end

script = {}

function MOCK.advance(dt)
  clock = clock + dt
  sim.dt = sim.isPaused and 0 or dt
  if not sim.isPaused then MOCK.stepCar(dt) end
  script.update(dt)
end

function MOCK.command(tbl)
  MOCK.socketCb(cjson.encode(tbl))
  for i = #MOCK.sent, 1, -1 do
    local m = MOCK.sent[i]
    if m.type == 'result' and m.id == tbl.id then return m end
  end
end

return MOCK
