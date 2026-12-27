-- Tests for the DroneCamPro-derived shot library, takes, fx and transitions.
-- Usage (from repo root):  luajit tests/lua/test_shots.lua

package.path = './tests/lua/?.lua;./lua/ai_director/?.lua;' .. package.path
local MOCK = require('mock_csp')

-- ---- extra mock surface used by the new modules
local car = MOCK.car
local sim = MOCK.sim
car.up = vec3(0, 1, 0)
local setPos = {}
sim.replayFrameMs, sim.replayFrames, sim.replayCurrentFrame = 1000 / 30, 30 * 600, 300
-- live replay.place passes the time inside the frame in milliseconds
function ac.setReplayPosition(frame, ms) setPos[#setPos + 1] = frame + ms / sim.replayFrameMs; sim.replayCurrentFrame = frame end
local focused = {}
function ac.focusCar(i) focused[#focused + 1] = i; sim.focusedCar = i end
-- Windows has no /tmp: use its temp folder and really make the takes folder there
local WIN = package.config:sub(1, 1) == '\\'
function ac.getFolder() return (WIN and os.getenv('TEMP') or '/tmp') .. '/ai_director_test_state' end
ac.FolderID = { ExtCfgState = 1 }
io.dirExists = function () return not WIN end
io.createDir = function (d) if WIN then os.execute('mkdir "' .. d:gsub('/', '\\') .. '" 2>nul') end end
function vec2(x, y) return { x = x, y = y } end

dofile('./lua/ai_director/ai_director.lua')
MOCK.socketCb('{"type":"hello_ack"}')

local failures = 0
local function check(cond, msg)
  if cond then print('  ok   ' .. msg) else failures = failures + 1; print('  FAIL ' .. msg) end
end
local DT = 1 / 60
local function run(seconds, fn)
  for _ = 1, math.floor(seconds / DT + 0.5) do MOCK.advance(DT); if fn then fn() end end
end
local n = 0
local function cmd(c, p)
  n = n + 1
  return MOCK.command({ id = 'c' .. n, cmd = c, params = p })
end
local function shot(t, p, extra)
  local q = { shot_type = t, params = p, blend_in = 0 }
  for k, v in pairs(extra or {}) do q[k] = v end
  return cmd('set_camera_shot', q)
end
local function finite(v) return v.x == v.x and v.y == v.y and v.z == v.z end
local function carRight() return car.look:clone():cross(vec3(0, 1, 0)):normalize() * -1 end
local function rel()
  local d = MOCK.camera.transform.position - car.position
  return vec3(d:dot(carRight()), d.y, d:dot(car.look))
end
local function looksAtCar(minCos)
  local cam = MOCK.camera.transform
  local to = (car.position - cam.position):normalize()
  return cam.look:clone():normalize():dot(to) > (minCos or 0.95)
end

print('drone_follow')
local r = shot('drone_follow', { offset = { 0, 2, -7 }, aimOffset = { 0, 0, 0 }, target = 'origin', avoidOcclusion = false, headingLag = 0 })
check(r and r.ok, 'starts: ' .. tostring(r and r.error))
run(4)
local l = rel()
check(math.abs(l.z + 7) < 1.0 and math.abs(l.x) < 1.0 and math.abs(l.y - 2) < 0.3,
  string.format('holds offset behind car (r=%.2f u=%.2f f=%.2f)', l.x, l.y, l.z))
check(looksAtCar(0.99), 'aims at car')
r = cmd('update_shot_params', { params = { truckRate = 2, moveEase = 0 } })
run(2)
l = rel()
check(l.x > 2.5, string.format('truckRate slides the camera right (r=%.2f)', l.x))
r = cmd('update_shot_params', { params = { truckRate = 0, dollyRate = 20, minDistance = 3 } })
run(3)
local dist = (MOCK.camera.transform.position - car.position):length()
check(dist > 2.5 and dist < 4.5, string.format('dolly-in stops at minDistance (%.2f m)', dist))
check(r.data.live_offset ~= nil, 'status reports live offset')

print('drone_follow heading = world (helicopter / parallel tracking)')
shot('drone_follow', { heading = 'world', offset = { 0, 30, 0 }, aimOffset = { 0, 0, 0 }, target = 'origin', positionSmoothing = 0 })
run(0.5)
local d0 = MOCK.camera.transform.position - car.position
run(3) -- car turns ~100 deg around the circle
local d1 = MOCK.camera.transform.position - car.position
check(d0:distance(d1) < 0.5, string.format('offset stays fixed in world while car turns (drift %.2f m)', d0:distance(d1)))
check(looksAtCar(0.99), 'looks down at car')

print('drone_follow aim = locked + rigid')
shot('drone_follow', { heading = 'rigid', aim = 'locked', offset = { 1.0, 0.6, 1.5 }, tilt = -10, positionSmoothing = 0, headingLag = 0, target = 'origin', groundClearance = 0.1 })
run(1)
local cam = MOCK.camera.transform
local lookCar = cam.look:clone():normalize():dot(car.look)
check(lookCar > 0.95, string.format('bumper cam faces down the car nose (cos %.3f)', lookCar))

print('orbit')
r = shot('orbit', { radius = 8, height = 1, angle = 0, rate = 45, target = 'origin', positionSmoothing = 0, headingLag = 0, avoidOcclusion = false })
check(r and r.ok, 'starts')
run(0.1)
local function angleAround()
  local v = rel()
  return math.deg(math.atan2(v.x, -v.z))
end
local a0 = angleAround()
run(2)
local a1 = angleAround()
local swept = (a1 - a0 + 540) % 360 - 180
check(math.abs(swept - 90) < 8, string.format('orbits ~90 deg in 2 s at 45 deg/s (%.1f)', swept))
check(looksAtCar(0.99), 'keeps the car centred')
cmd('update_shot_params', { params = { maxSweep = 30, angle = 90 } })
run(2)
local st = cmd('get_state').data.shot
check(math.abs(st.swept_deg) <= 30.001, 'maxSweep stops the orbit (' .. st.swept_deg .. ')')

print('tripod')
r = shot('tripod', { lead = 40, side = 8, zoom = 'lock', frameHeight = 4, zoomSmoothing = 0, lookSmoothing = 0 })
check(r and r.ok, 'starts')
run(0.2)
local p0 = MOCK.camera.transform.position:clone()
local fovs = {}
run(4, function () fovs[#fovs + 1] = MOCK.camera.fov end)
local p1 = MOCK.camera.transform.position
check(p0:distance(p1) < 1e-6, 'camera stays planted')
check(looksAtCar(0.99), 'pans to follow')
local minF, maxF = math.huge, 0
for _, f in ipairs(fovs) do minF = math.min(minF, f); maxF = math.max(maxF, f) end
check(maxF - minF > 5, string.format('zoom lock changes FOV with distance (%.1f..%.1f)', minF, maxF))
local distNow = (car.position - p1):length()
local expect = math.deg(2 * math.atan(2 / distNow))
check(math.abs(MOCK.camera.fov - math.max(4, math.min(80, expect))) < 0.5, 'FOV matches frameHeight at current distance')
r = shot('tripod', { lead = 40, side = 8, leapfrog = true, leapDistance = 30 })
run(10)
st = cmd('get_state').data.shot
check(st.plants >= 2, 'leapfrog re-plants ahead (' .. st.plants .. ' plants)')

print('keyframe_path')
r = shot('keyframe_path', { keys = { { t = 0, pos = { 0, 1, -5 } }, { t = 1, pos = { 3, 1, 0 } } } })
check(r and r.ok, 'starts')
r = shot('keyframe_path', { keys = { { t = 1, pos = { 0, 1, -5 } }, { t = 1, pos = { 3, 1, 0 } } } })
check(r and not r.ok and r.error:find('increasing'), 'rejects non-increasing t')
r = shot('keyframe_path', { keys = { { t = 0, pos = { 0, 1 } }, { t = 1, pos = { 3, 1, 0 } } } })
check(r and not r.ok and r.error:find('pos'), 'rejects bad pos')
r = shot('keyframe_path', { headingLag = 0, target = 'origin', avoidOcclusion = false, keys = {
  { t = 0, pos = { -4, 1, -6 }, fov = 70 },
  { t = 1, pos = { -6, 2, 0 } },
  { t = 2, pos = { 0, 1.5, 8 }, fov = 30, roll = 10, ease = 'out' },
} })
check(r and r.ok, 'starts 3-key path')
local fovMid
run(1.0, function () fovMid = MOCK.camera.fov end)
check(math.abs(fovMid - 70) < 1, 'fov inherits until changed (' .. fovMid .. ')')
run(1.5)
l = rel()
check(math.abs(l.x) < 0.3 and math.abs(l.y - 1.5) < 0.3 and math.abs(l.z - 8) < 0.5,
  string.format('ends on the last key (r=%.2f u=%.2f f=%.2f)', l.x, l.y, l.z))
check(math.abs(MOCK.camera.fov - 30) < 0.01, 'fov keyed to 30')
st = cmd('get_state').data.shot
check(st.finished, 'reports finished')

print('keyframe_path: a path with many keys is steady')
-- camera and aim run over the same points 0.3 s apart, bending like a corner: speed must not pulse at the keys and the picture must not twist
local steady = {}
for k = 0, 20 do
  local x, z = 60 * k * 0.3 - 3 * (k * 0.3) ^ 2, -3 * (k * 0.3) ^ 2
  steady[#steady + 1] = { t = k * 0.3, pos = { x, 95, z + 2.5 }, look = { x, 0, z } }
end
r = shot('keyframe_path', { space = 'world', avoidOcclusion = false, keys = steady })
check(r and r.ok, 'starts')
local last, vmin, vmax, twist, frames = nil, 1e9, 0, 0, 0
run(5.5, function ()
  frames = frames + 1
  local t = MOCK.camera.transform
  if last and frames > 30 then
    local v = math.sqrt((t.position.x - last.x) ^ 2 + (t.position.z - last.z) ^ 2) / DT
    vmin, vmax = math.min(vmin, v), math.max(vmax, v)
    twist = math.max(twist, math.abs(math.deg(math.atan2(t.look.x, -t.look.z))))
  end
  last = t.position:clone()
end)
check(vmin > 30 and vmax < 65, string.format('no stop at each key (%.1f to %.1f m/s)', vmin, vmax))
check(twist < 0.05, string.format('no twist between keys (%.3f deg)', twist))

print('takes: record + playback')
-- Simulate a hand-flown camera 6 m behind and 3 m to the right of the car.
cmd('release_camera', { blend_out = 0 })
local function fakeCam()
  sim.cameraPosition = car.position - car.look * 6 + carRight() * 3 + vec3(0, 1.5, 0)
  sim.cameraLook = (car.position - sim.cameraPosition):normalize()
  sim.cameraUp = vec3(0, 1, 0)
  sim.cameraFOV = 48
end
-- Move the fake camera with the car inside the sim step, so it is in place before the app samples it.
local stepCar = MOCK.stepCar
MOCK.stepCar = function (dt) stepCar(dt); fakeCam() end
fakeCam()
r = cmd('record_take', { name = 'right_chase', target = 'origin' })
check(r and r.ok, 'record_take starts: ' .. tostring(r and r.error))
r = cmd('record_take', { name = 'bad name!' })
check(r and not r.ok, 'rejects unsafe take names')
run(2)
r = cmd('stop_take')
MOCK.stepCar = stepCar
check(r and r.ok and r.data.samples > 100, 'stop_take saves samples (' .. tostring(r and r.data and r.data.samples) .. ')')
check(r.data.saved ~= nil, 'take written to disk')
r = cmd('list_takes')
check(r.ok and #r.data.takes == 1, 'list_takes shows it')
r = shot('take_playback', { take = 'right_chase', target = 'origin', attach = 'yaw' })
check(r and r.ok, 'playback starts')
run(1)
l = rel()
check(math.abs(l.x - 3) < 0.3 and math.abs(l.z + 6) < 0.3, string.format('replays the move on the car (r=%.2f f=%.2f)', l.x, l.z))
check(math.abs(MOCK.camera.fov - 48) < 0.01, 'recorded FOV')
cmd('update_shot_params', { params = { mirror = true } })
run(0.2)
l = rel()
check(math.abs(l.x + 3) < 0.3, string.format('mirror flips it to the left (r=%.2f)', l.x))
r = shot('take_playback', { take = 'nope' })
check(r and not r.ok and r.error:find('unknown take'), 'unknown take rejected')

print('DroneCamPro AutoMove import')
local takesMod = require('src/takes')
local f = io.open('./tests/lua/fixtures/dcp_v6.dat', 'rb')
local data = f:read('*a'); f:close()
local take = takesMod.parseDcp(data, 'dcp_fixture')
check(#take.frames == 4 and math.abs(take.duration - 1.5) < 1e-9, 'parses 4 frames, 1.5 s')
check(math.abs(take.replayStartMs - 12345) < 1e-9, 'reads replay start time')
local fr = take.frames[2]
check(math.abs(fr.cam[1] + 2) < 1e-9 and math.abs(fr.cam[3] - 5) < 1e-9 and math.abs(fr.car[3] - 10) < 1e-9, 'camera + car positions decoded')
check(math.abs(fr.fov - 43) < 1e-9 and fr.look[3] == 1, 'fov + look decoded')
check(pcall(takesMod.parseDcp, data:sub(1, 100), 'x') == false, 'truncated file rejected')
takesMod.put(take)
r = shot('take_playback', { take = 'dcp_fixture', target = 'origin', attach = 'rigid' })
check(r and r.ok, 'DroneCamPro move plays on our car')
run(0.5)
l = rel()
check(math.abs(l.x + 2) < 0.3 and math.abs(l.z + 5) < 0.3, string.format('keeps its car-relative framing (r=%.2f f=%.2f)', l.x, l.z))

print('take sync = seek')
setPos = {}
r = shot('take_playback', { take = 'dcp_fixture', sync = 'seek' })
check(r and r.ok and #setPos == 1, 'seeks the replay to the recorded start')
check(math.abs(setPos[1] * sim.replayFrameMs / 1000 - 12.345) < 0.05, string.format('at 12.345 s (%.3f)', setPos[1] * sim.replayFrameMs / 1000))

print('fx + transitions')
shot('orbit', { rate = 0, positionSmoothing = 0, lookSmoothing = 0 })
run(0.5)
local look0 = MOCK.camera.transform.look:clone():normalize()
r = cmd('set_camera_fx', { shake = 2 })
check(r and r.ok, 'fx accepted')
local maxDev = 0
run(1, function () maxDev = math.max(maxDev, 1 - MOCK.camera.transform.look:clone():normalize():dot(look0)) end)
check(maxDev > 1e-5, 'shake moves the lens')
cmd('set_camera_fx', { shake = 0, punch = 15 })
MOCK.advance(DT)
local punched = MOCK.camera.fov
run(1.5)
check(punched > 60 and math.abs(MOCK.camera.fov - 50) < 0.5, string.format('FOV punch kicks then decays (%.1f -> %.1f)', punched, MOCK.camera.fov))
r = cmd('set_camera_fx', { wobble = 1 })
check(r and not r.ok, 'unknown fx rejected')
r = shot('drone_follow', {}, { transition = 'dip_black', transition_time = 0.4 })
check(r and r.ok and r.data.pending, 'dip transition pending')
check(cmd('get_state').data.shot.shot_type == 'orbit', 'old shot holds until black')
run(0.3)
check(cmd('get_state').data.shot.shot_type == 'drone_follow', 'new shot cut in on black')
r = shot('drone_follow', {}, { transition = 'wipe' })
check(r and not r.ok, 'unknown transition rejected')
r = cmd('focus', { car = 0, transition = 'dip_black', transition_time = 0.2 })
check(r and r.ok and r.data.pending, 'focus with dip is pending')
run(0.15)
check(focused[#focused] == 0, 'focus switches car on black')

print('no NaN anywhere')
local ok = true
for _, t in ipairs({ 'drone_follow', 'orbit', 'tripod', 'keyframe_path' }) do
  shot(t, {})
  run(1, function () ok = ok and finite(MOCK.camera.transform.position) and finite(MOCK.camera.transform.look) end)
end
check(ok, 'all shots produce finite poses with defaults')
local s = cmd('get_shot_defaults', { shot_type = 'drone_follow' })
check(s.ok and s.data.schema and s.data.schema.heading.enum, 'get_shot_defaults returns the schema')

print(failures == 0 and '\nALL PASSED' or ('\n' .. failures .. ' FAILED'))
os.exit(failures == 0 and 0 or 1)
