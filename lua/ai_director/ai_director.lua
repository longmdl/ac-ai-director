-- AI Director: CSP Lua app entry point.
-- Install to: <AC root>\apps\lua\ai_director\
-- Camera grab, shot library (docs/SHOTS.md), replay driver, local JSON bridge (127.0.0.1 only).

local director = require('src/director')

local lastClock = os.preciseClock()

director.init()

function script.update(dt)
  -- Wall-clock delta, independent of replay speed/pause, used for blends and the bridge.
  local t = os.preciseClock()
  local realDt = math.min(t - lastClock, 0.25)
  lastClock = t
  director.update(realDt)
end

-- Frame marker for capture sync: 14 black/white blocks across the top 2.5 % of the frame (outside the 16:9
-- crop of a 16:10 render), encoding (k + 1) of the output frame being shown. Block 0 is always white (sync bit).
function script.Draw3D()
  local k = director.marker
  if k == nil then return end
  local cam = ac.getSim()
  local pose = director.markerPose
  if not pose then return end
  local pos = pose.position
  local look = pose.look:clone():normalize()
  local up = pose.up:clone()
  up = (up - look * up:dot(look)):normalize()
  local fov = math.rad(pose.fov or 60)
  local d = 20.0 -- far past any near clip plane (trackside/heli cameras use a large near plane)
  local hh = d * math.tan(fov / 2)
  local aspect = cam.windowWidth / cam.windowHeight
  local hw = hh * aspect
  local side = look:clone():cross(up):normalize() -- camera left in AC convention
  local right = side * -1
  local centre = pos + look * d
  local y0, y1 = hh * 0.955, hh * 1.0
  render.setDepthMode(render.DepthMode.Off)
  render.setBlendMode(render.BlendMode.Opaque)
  local n = 14
  local v = k + 1
  for i = 0, n - 1 do
    local bit = (i == 0) and 1 or (math.floor(v / 2 ^ (i - 1)) % 2)
    local x0 = -hw + 2 * hw * i / n
    local x1 = -hw + 2 * hw * (i + 1) / n
    local c = bit == 1 and rgbm(30, 30, 30, 1) or rgbm(0, 0, 0, 1)
    local p1 = centre + right * x0 + up * y1
    local p2 = centre + right * x1 + up * y1
    local p3 = centre + right * x1 + up * y0
    local p4 = centre + right * x0 + up * y0
    render.quad(p1, p2, p3, p4, c)
  end
end

-- Fullscreen overlay: dip-to-black / white transitions.
function script.fullscreenUI()
  director.drawOverlay()
end

ac.onRelease(function ()
  director.shutdown()
end)

-- ---------------------------------------------------------------- UI (manual test panel)

local testDistance = 6.0
local testHeight = 1.8
local f1Index = 1
local f1Mirror = false

local function boolText(b) return b and 'yes' or 'no' end

function script.windowMain(dt)
  local b = director.bridgeStatus()
  local s = director.state()

  ui.text('Bridge')
  if b.connected then
    ui.textColored(string.format('connected (%s)', b.transport), rgbm(0.3, 1, 0.4, 1))
  else
    ui.textColored(string.format('waiting for %s', b.url), rgbm(1, 0.7, 0.3, 1))
  end
  if b.lastError then ui.textWrapped('last error: ' .. tostring(b.lastError)) end
  ui.text(string.format('msgs in %d / out %d', b.received, b.sent))

  ui.separator()
  ui.text('Camera')
  ui.text(string.format('held: %s   blend: %.2f', boolText(s.camera_held), s.camera_share or 0))
  if s.shot then
    ui.text(string.format('shot: %s  car: %s', s.shot.shot_type, tostring(s.shot.car)))
    ui.text(string.format('ground clamp: %s  occluded: %s', boolText(s.shot.ground_clamped), boolText(s.shot.occluded)))
  else
    ui.text('shot: none')
  end
  if s.camera_error then ui.textWrapped('camera error: ' .. tostring(s.camera_error)) end
  if s.shot_error then ui.textWrapped('shot error: ' .. tostring(s.shot_error)) end

  ui.separator()
  ui.text('Manual test (no bridge needed)')
  testDistance = ui.slider('##dist', testDistance, 1, 30, 'Distance: %.1f m')
  testHeight = ui.slider('##height', testHeight, -1, 15, 'Height: %.1f m')
  if ui.button('Start FPV chase') then
    local ok, err = pcall(director.startShot, 'fpv_chase', { distance = testDistance, height = testHeight }, 0.8)
    if not ok then ac.setMessage('AI Director', tostring(err)) end
  end
  ui.sameLine()
  if ui.button('Release camera') then
    director.releaseCamera(0.8)
  end

  local function try(shot, p)
    local ok, err = pcall(director.startShot, shot, p, 0.8)
    if not ok then ac.setMessage('AI Director', tostring(err)) end
  end
  if ui.button('Orbit') then try('orbit', { radius = testDistance, height = testHeight }) end
  ui.sameLine()
  if ui.button('Tripod (zoom lock)') then try('tripod', { zoom = 'lock' }) end
  ui.sameLine()
  if ui.button('Heli (world)') then try('drone_follow', { heading = 'world', offset = { 0, 25, -10 } }) end

  ui.separator()
  ui.text('F1 (2025) study shots')
  local names = director.f1Presets
  ui.combo('##f1', names[f1Index], function ()
    for i, name in ipairs(names) do
      if ui.selectable(name, i == f1Index) then f1Index = i end
    end
  end)
  if ui.button('Start study shot') then
    try('f1_study', { preset = names[f1Index], mirror = f1Mirror })
  end
  ui.sameLine()
  if ui.checkbox('Other side', f1Mirror) then f1Mirror = not f1Mirror end
end
