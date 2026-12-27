-- Tests for the reacting cameras, camera hold and presets.  Usage (from repo root): luajit tests/lua/test_toolkit.lua
package.path = './tests/lua/?.lua;./lua/ai_director/?.lua;' .. package.path
local MOCK = require('mock_csp')
local car, sim = MOCK.car, MOCK.sim
car.up = vec3(0, 1, 0)
local WIN = package.config:sub(1, 1) == '\\'
local ROOT = (WIN and os.getenv('TEMP') or '/tmp') .. '/ai_director_test_presets'
function ac.getFolder() return ROOT end
ac.FolderID = { ExtCfgState = 1 }
function ac.focusCar(i) sim.focusedCar = i end
function ac.setAppsHidden() end
function ac.setCurrentDesktop() end
function ac.trySimKeyPressCommand() end
function ac.tryToPause() return true end
function ac.setReplayPosition(f) sim.replayCurrentFrame = f end
io.dirExists = function () return false end
io.createDir = function (d) os.execute(WIN and ('mkdir "' .. d:gsub('/', '\\') .. '" 2>nul') or ('mkdir -p "' .. d .. '"')) end
function vec2(x, y) return { x = x, y = y } end
dofile('./lua/ai_director/ai_director.lua')
MOCK.socketCb('{"type":"hello_ack"}')

local failures, n = 0, 0
local function check(cond, msg) if cond then print('  ok   ' .. msg) else failures = failures + 1; print('  FAIL ' .. msg) end end
local function cmd(c, p) n = n + 1; return MOCK.command({ id = 't' .. n, cmd = c, params = p }) end
local function shot(p) p.blend_in = 0; return cmd('set_camera_shot', p) end
local DT = 1 / 60
local function cam() return MOCK.camera.transform end

-- a car on a straight / curve under our control
local pos, vel, yaw, yawRate, acc, slip, bump = vec3(), 0, 0, 0, 0, 0, 0
local function place()
  local nose, dir = vec3(math.sin(yaw + slip), 0, math.cos(yaw + slip)), vec3(math.sin(yaw), 0, math.cos(yaw))
  car.position, car.look, car.velocity, car.speedKmh = pos + vec3(0, 0.3 + bump, 0), nose, dir * vel, vel * 3.6
  car.side = nose:clone():cross(vec3(0, 1, 0)):normalize()
end
MOCK.stepCar = function (dt) yaw = yaw + yawRate * dt; vel = math.max(0, vel + acc * dt); pos = pos + vec3(math.sin(yaw), 0, math.cos(yaw)) * (vel * dt); place() end
local function reset(v) pos, vel, yaw, yawRate, acc, slip, bump = vec3(), v or 0, 0, 0, 0, 0, 0; place() end
local function run(s, fn) for i = 1, math.floor(s / DT + 0.5) do MOCK.advance(DT); if fn then fn(i) end end end
local function rel() local d = cam().position - car.position; local r = car.look:clone():cross(vec3(0, 1, 0)):normalize() * -1; return vec3(d:dot(r), d.y, d:dot(car.look)) end
-- largest change of the camera's own movement from one frame to the next (a jump or wobble shows here), in mm and degrees
local function smooth(s, fn)
  local a, b, la, lb, mm, deg = nil, nil, nil, nil, 0, 0
  run(s, function (i)
    if fn then fn(i) end
    local p, l = cam().position - car.position, cam().look:clone():normalize()
    if b then mm = math.max(mm, (p - a * 2 + b):length() * 1000); deg = math.max(deg, math.deg((l - la * 2 + lb):length())) end
    b, a, lb, la = a, p:clone(), la, l
    if b == nil then b, a, lb, la = nil, p:clone(), nil, l end
  end)
  return mm, deg
end
local base = { avoidOcclusion = false, target = 'origin' }
local function P(t) local o = {}; for k, v in pairs(base) do o[k] = v end; for k, v in pairs(t or {}) do o[k] = v end; return o end

print('dynamic_chase')
reset(0)
local r = shot({ shot_type = 'dynamic_chase', params = P() })
check(r.ok, 'starts: ' .. tostring(r.error)); run(3)
local l0, f0 = rel(), MOCK.camera.fov
check(math.abs(l0.z + 5) < 0.05 and math.abs(l0.y - 1.5) < 0.05 and math.abs(l0.x) < 0.02, string.format('standing: behind the car (%.2f %.2f %.2f)', l0.x, l0.y, l0.z))
reset(78); run(4); local l1, f1 = rel(), MOCK.camera.fov
check(l1.z < l0.z - 1.3 and f1 > f0 + 10, string.format('at 280 km/h further back (%.2f m) and wider (%.0f -> %.0f deg)', l1.z, f0, f1))
acc = -30; run(1); local l2 = rel()
check(l2.z > l1.z + 0.5, string.format('closes in under braking (%.2f -> %.2f)', l1.z, l2.z))
reset(40); yawRate = 0.5; run(4); local l3 = rel() -- turns right with 2 G
check(l3.x > 0.3, string.format('trails the turn: the side of the car shows (%.2f m)', l3.x))
local function lean() local l = cam().look:clone():normalize(); return cam().up:dot(l:cross(vec3(0, 1, 0)):normalize() * -1) end
check(lean() > 0.01, string.format('leans into the corner (%.3f)', lean()))
shot({ shot_type = 'dynamic_chase', params = P({ gSide = 0.6 }) }); reset(40); yawRate = 0.5; run(4)
check(rel().x < l3.x - 0.6, string.format('gSide pushes it to the outside (%.2f m)', rel().x))
shot({ shot_type = 'dynamic_chase', params = P({ gSide = 0, rollPerG = 0, headingLag = 0 }) }); reset(40); yawRate = 0.5; run(3)
check(math.abs(rel().x) < 0.02 and math.abs(lean()) < 1e-6, 'G reaction and lean switch off')
shot({ shot_type = 'dynamic_chase', params = P({ slideFollow = 1, slideStart = 5, slideFull = 15, headingLag = 0, gSide = 0 }) }); reset(30); slip = math.rad(35); run(3)
local d = cam().position - car.position
check(math.abs(d.x) < 0.05 and d.z < -4, 'in a slide it lines up with the direction of travel')
r = shot({ shot_type = 'dynamic_chase', params = { slideStart = 20, slideFull = 10 } }); check(not r.ok, 'rejects slideFull below slideStart')

print('dynamic_chase is smooth')
shot({ shot_type = 'dynamic_chase', params = P() }); reset(70); run(3)
-- pedals and steering move over 0.3 s, like a real lap
local mm, deg = smooth(6, function (i) local a, y = i < 100 and -25 or (i < 220 and 0 or 8), (i > 60 and i < 260) and 0.6 or 0; acc = acc + math.clamp(a - acc, -1.4, 1.4); yawRate = yawRate + math.clamp(y - yawRate, -0.033, 0.033) end)
check(mm < 10 and deg < 0.08, string.format('braking, turning, accelerating: %.2f mm, %.4f deg per frame', mm, deg))
reset(60); run(3); mm = smooth(3, function (i) bump = 0.03 * math.sin(i * 1.3) end)
local worldY = 0; local yb, ya
run(2, function (i) bump = 0.03 * math.sin(i * 1.3); local y = cam().position.y; if yb then worldY = math.max(worldY, math.abs(y - 2 * ya + yb)) end; yb, ya = ya, y end)
check(worldY * 1000 < 12, string.format('kerbs of 30 mm: the camera height moves %.1f mm per frame', worldY * 1000))
bump = 0

print('idle orbit')
shot({ shot_type = 'dynamic_chase', params = P({ idleAfter = 1, idleRate = 40, idleBlend = 2 }) }); reset(0); run(1); mm, deg = smooth(8)
local swing = math.deg(math.atan2(rel().x, -rel().z))
check(math.abs(swing) > 60 and MOCK.camera.fov < 42, string.format('circles the parked car (%.0f deg), lens %.0f deg', swing, MOCK.camera.fov))
check(mm < 6, string.format('eases in: %.2f mm', mm))
mm, deg = smooth(7, function () acc = 4 end); acc = 0
check(math.abs(rel().x) < 0.3 and mm < 25, string.format('drives off: back behind the car, no jump (%.1f mm, x %.2f)', mm, rel().x))
reset(0); run(1.6); vel = 5; mm = smooth(1); check(mm < 20, string.format('leaves while still easing in: no jump (%.1f mm)', mm))

print('driver_head')
reset(0); r = shot({ shot_type = 'driver_head' }); check(r.ok, 'starts: ' .. tostring(r.error)); run(1)
check(not cmd('get_state').data.shot.eyes_found, 'says when the car gives no eye position')
car.bodyTransform = { transformPoint = function (_, p) local rr = car.look:clone():cross(vec3(0, 1, 0)):normalize(); return car.position + rr * p.x + vec3(0, p.y, 0) + car.look * p.z end }
car.driverEyesPosition = vec3(0.35, 0.8, -0.1); run(0.1); local e0 = rel()
check(math.abs(e0.x + 0.35) < 0.01 and math.abs(e0.y - 0.8) < 0.01, string.format('sits at the driver\'s eyes (%.2f %.2f %.2f)', e0.x, e0.y, e0.z))
reset(50); yawRate = 0.5; run(3)
local look = cam().look:clone():normalize(); local r2 = car.look:clone():cross(vec3(0, 1, 0)):normalize() * -1
local turn = math.deg(math.asin(look:dot(r2)))
check(turn > 8 and turn < 16.5, string.format('looks into the corner (%.1f deg)', turn))
check(rel().x < e0.x - 0.03 and rel().x > e0.x - 0.08, string.format('head leans to the outside, limited (%.3f m)', rel().x - e0.x))
shot({ preset = 'driver_eyes_still' }); reset(50); yawRate = 0.5; run(2)
check(math.abs(rel().x - e0.x) < 0.005 and math.abs(cam().look:clone():normalize():dot(car.look:clone():cross(vec3(0, 1, 0)):normalize())) < 0.001, 'the still version is fixed to the car')

print('hold')
reset(30); shot({ shot_type = 'dynamic_chase', params = P() }); run(3)
local p0 = cam().position:clone(); r = cmd('hold_camera', { hold = true }); check(r.ok and r.data.hold == 'world', 'holds: ' .. tostring(r.error)); run(2)
check((cam().position - p0):length() < 0.6, 'the camera stands still in the world while the car drives on')
check((car.position - cam().position):length() > 40, 'and the car leaves')
mm = 0; cmd('hold_camera', { hold = false, blend = 1.5 }); run(3); check((cam().position - car.position):length() < 8, 'eases back to the car')
cmd('hold_camera', { hold = true, mode = 'car' }); local h0 = rel(); yawRate = 0.4; run(3); check((rel() - h0):length() < 0.05, 'car mode keeps its place on the car')
check(not cmd('hold_camera', { hold = true, mode = 'moon' }).ok, 'rejects an unknown mode')
shot({ shot_type = 'dynamic_chase', params = P() }); check(cmd('get_state').data.camera_hold == nil, 'a new shot ends the hold')

print('presets')
os.remove(ROOT .. '\\lua\\app\\ai_director\\presets\\mine.json')
for _, p in ipairs(cmd('list_presets').data.presets) do
  reset(30); local a = shot({ preset = p.name }); run(0.5); local s = cmd('get_state').data
  check(a.ok and s.shot and s.shot.shot_type == p.shot_type and (s.shot_error == nil), p.name .. ' runs: ' .. tostring(a.error or s.shot_error or 'yes'))
end
r = shot({ preset = 'chase_low', params = { fov = 33 } }); check(r.ok and r.data.params.fov == 33 and r.data.params.distance == 3.6, 'a parameter on top of a preset wins')
check(not shot({ preset = 'chase_low', shot_type = 'orbit' }).ok and not shot({ preset = 'nope' }).ok and not shot({ preset = '..\\x' }).ok, 'rejects a wrong type, an unknown name and a path')
r = shot({ shot_type = 'preset', params = { preset = 'hero_orbit', radius = 9 } }); check(r.ok and r.data.shot_type == 'orbit' and r.data.params.radius == 9, 'shot_type = preset works too')
check(not shot({ shot_type = 'preset', params = {} }).ok, 'and needs a name')
sim.isReplayActive, sim.replayFrameMs, sim.replayFrames, sim.replayCurrentFrame = true, 30, 20000, 300
r = cmd('shot_run', { id = 'x', shot_type = 'preset', params = { preset = 'driver_eyes' }, car = 0, t0 = 10, t1 = 11 }); check(r.ok, 'shot_run takes a preset: ' .. tostring(r.error)); cmd('replay_stop')
r = cmd('save_preset', { name = 'mine', shot_type = 'dynamic_chase', params = { distance = 9, car = 3 } }); check(r.ok, 'saves: ' .. tostring(r.error))
r = shot({ preset = 'mine' }); check(r.ok and r.data.params.distance == 9 and r.data.params.car == -1, 'loads it again, without the car number')
check(not cmd('save_preset', { name = 'mine', shot_type = 'orbit', params = {} }).ok, 'never replaces one silently')
check(not cmd('save_preset', { name = 'chase_low', shot_type = 'orbit' }).ok and not cmd('save_preset', { name = 'bad', shot_type = 'orbit', params = { zzz = 1 } }).ok, 'keeps the built-in ones, checks parameters')

print(failures == 0 and 'ALL OK' or (failures .. ' FAILED'))
os.exit(failures == 0 and 0 or 1)
