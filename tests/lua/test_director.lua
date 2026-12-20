-- Runs the real ai_director app code against mock_csp.lua.
-- Usage (from repo root):  luajit tests/lua/test_director.lua

package.path = './tests/lua/?.lua;./lua/ai_director/?.lua;' .. package.path
local MOCK = require('mock_csp')
dofile('./lua/ai_director/ai_director.lua')

local failures = 0
local function check(cond, msg)
  if cond then print('  ok   ' .. msg) else failures = failures + 1; print('  FAIL ' .. msg) end
end
local function isnum(x) return type(x) == 'number' and x == x and x ~= math.huge and x ~= -math.huge end
local function finitev(v) return isnum(v.x) and isnum(v.y) and isnum(v.z) end

local DT = 1 / 60
local function run(seconds, fn)
  for _ = 1, math.floor(seconds / DT) do
    MOCK.advance(DT)
    if fn then fn() end
  end
end

print('bridge')
check(MOCK.socketUrl == 'ws://127.0.0.1:9787/game', 'dials loopback websocket only: ' .. tostring(MOCK.socketUrl))
check(MOCK.sent[1] and MOCK.sent[1].type == 'hello', 'sends hello on connect')
MOCK.socketCb('{"type":"hello_ack"}')
local r = MOCK.command({ id = 'p1', cmd = 'ping' })
check(r and r.ok and r.data.pong, 'ping -> pong')
r = MOCK.command({ id = 'x1', cmd = 'nope' })
check(r and not r.ok and r.error:find('unknown command'), 'unknown command rejected')
MOCK.socketCb('not json')
check(true, 'garbage input does not crash')

print('set_camera_shot validation')
r = MOCK.command({ id = 'v1', cmd = 'set_camera_shot', params = { shot_type = 'fpv_chase', params = { bogus = 1 } } })
check(r and not r.ok and r.error:find('unknown fpv_chase param'), 'unknown param rejected')
r = MOCK.command({ id = 'v2', cmd = 'set_camera_shot', params = { shot_type = 'fpv_chase', params = { distance = 'far' } } })
check(r and not r.ok and r.error:find('must be a number'), 'wrong type rejected')
r = MOCK.command({ id = 'v3', cmd = 'set_camera_shot', params = { shot_type = 'orbit_hero' } })
check(r and not r.ok and r.error:find('unknown shot_type'), 'unimplemented shot rejected')

print('fpv_chase steady state')
r = MOCK.command({ id = 's1', cmd = 'set_camera_shot', params = { shot_type = 'fpv_chase', params = { distance = 6, height = 1.8, dof = true }, blend_in = 0.5 } })
check(r and r.ok, 'shot starts: ' .. tostring(r and r.error))
local cam = MOCK.camera
local minClear, allFinite = math.huge, true
run(6, function ()
  local p = cam.transform.position
  allFinite = allFinite and finitev(p) and finitev(cam.transform.look) and finitev(cam.transform.up)
  minClear = math.min(minClear, p.y - MOCK.groundY)
end)
check(allFinite, 'no NaN/inf in camera transform')
check(math.abs(cam.ownShare - 1) < 1e-6, 'blended fully in (ownShare=1)')
check(minClear >= 0.6 - 1e-6, string.format('never below ground clearance (min %.3f m)', minClear))
local car = MOCK.car
local toCam = cam.transform.position - car.position
local behind = -toCam:dot(car.look)
check(behind > 3 and behind < 9, string.format('camera is behind car (%.2f m)', behind))
local toCar = (car.position - cam.transform.position):normalize()
local lookN = cam.transform.look:clone():normalize()
check(lookN:dot(toCar) > 0.9, string.format('camera looks at car (cos %.3f)', lookN:dot(toCar)))
check(cam.dofFactor == 1 and cam.dofDistance > 2, 'DOF tracks car distance')

-- Left-hander: drone should bank left, i.e. up vector tilts toward camera-left.
local camLeft = cam.transform.look:clone():cross(vec3(0, 1, 0)):normalize()
local tilt = cam.transform.up:dot(camLeft)
check(tilt > 0.05, string.format('banks into the left-hand turn (up . left = %.3f)', tilt))

print('ground safety')
r = MOCK.command({ id = 'g1', cmd = 'update_shot_params', params = { params = { height = -2, positionSmoothing = 0.05 } } })
check(r and r.ok, 'live tweak accepted')
minClear = math.huge
run(3, function () minClear = math.min(minClear, cam.transform.position.y - MOCK.groundY) end)
check(minClear >= 0.6 - 1e-6, string.format('negative height still clamped above track (min %.3f m)', minClear))
MOCK.groundY = 5 -- terrain rises sharply under the drone
minClear = math.huge
run(1, function () minClear = math.min(minClear, cam.transform.position.y - MOCK.groundY) end)
check(minClear >= 0.6 - 1e-6, string.format('clamps on sudden terrain rise (min %.3f m)', minClear))
MOCK.groundY = 0
MOCK.command({ id = 'g2', cmd = 'update_shot_params', params = { params = { height = 1.8, positionSmoothing = 0.35 } } })

print('occlusion')
run(1)
-- Put a wall right between car and drone.
local mid = (car.position + cam.transform.position) * 0.5
local camSide = cam.transform.position.x > car.position.x
MOCK.wallX = mid.x
run(1)
local stillSameSide = (cam.transform.position.x > MOCK.wallX) == (car.position.x > MOCK.wallX)
local shot = MOCK.command({ id = 'o1', cmd = 'get_state' }).data.shot
check(shot.occluded or stillSameSide, 'drone pulls in front of a wall (occluded flag or same side as car)')
MOCK.wallX = nil
run(3) -- let the drone return to its normal offset

print('pause + release')
run(3) -- let the settle window from the last param change expire
MOCK.sim.isPaused = true
local before = cam.transform.position:clone()
run(1)
local moved = cam.transform.position:distance(before); print(string.format("    (moved %.3f m while paused)", moved)); check(moved < 1e-6, "paused replay = frozen frame (deterministic preview)")
MOCK.command({ id = 'pz', cmd = 'update_shot_params', params = { params = { distance = 12 } } })
run(3)
local d = cam.transform.position:distance(MOCK.car.position)
check(d > 10, string.format("new framing still settles while paused (dist %.2f m)", d))
MOCK.sim.isPaused = false
r = MOCK.command({ id = 'r1', cmd = 'release_camera', params = { blend_out = 0.3 } })
check(r and r.ok, 'release accepted')
run(0.5)
check(not cam._active, 'camera disposed after blend out')

print('grab conflict')
MOCK.grabFails = true
r = MOCK.command({ id = 'c1', cmd = 'set_camera_shot', params = { shot_type = 'fpv_chase' } })
check(r and not r.ok and r.error:find('could not grab camera'), 'reports camera conflict: ' .. tostring(r and r.error))
MOCK.grabFails = false

print('state heartbeat')
local states = 0
for _, m in ipairs(MOCK.sent) do if m.type == 'state' then states = states + 1 end end
check(states > 10, 'state heartbeats sent (' .. states .. ')')

print(failures == 0 and '\nALL PASSED' or ('\n' .. failures .. ' FAILED'))
os.exit(failures == 0 and 0 or 1)
