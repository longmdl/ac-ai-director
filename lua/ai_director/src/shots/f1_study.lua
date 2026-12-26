-- f1_study: named shots taken from studying F1 (2025), the Daytona opening and the Silverstone test
-- (docs/F1_STUDY.md has the film reference, timing and use of each one).
--   set_camera_shot { shot_type = 'f1_study', params = { preset = 'daytona_banking_lead', car = 3 } }
-- A preset is a set of values for one of the library cameras (`engine`). Any param of that camera can
-- be passed next to `preset` to override it. `mirror` flips the whole shot left/right (write overrides
-- as if it were not mirrored). `format = vertical` re-aims presets whose subject sits near the frame
-- edge, for footage that will be cropped to 9:16.

local paramsLib = require('src/params')

local ENGINES = {
  swish_pan = require('src/shots/swish_pan'),
  pass_cam = require('src/shots/pass_cam'),
  drone_follow = require('src/shots/drone_follow'),
}

-- hold = suggested length on screen, seconds {from, to}
local PRESETS = {
  { name = 'daytona_banking_lead', engine = 'drone_follow', hold = { 3, 5 },
    doc = 'Low in front of the car, looking back. The camera slowly pulls away and opens the frame to the car behind. Level horizon, so banking reads.',
    params = { heading = 'travel', headingLag = 0.25, offset = { 2.4, -0.2, 5.6 }, aimOffset = { 0, -0.05, 0 },
      dollyRate = -1.1, moveEase = 1.0, fov = 40, positionSmoothing = 0.25, lookSmoothing = 0.08, groundClearance = 0.3 } },
  { name = 'daytona_banking_chase', engine = 'drone_follow', hold = { 2, 3 },
    doc = 'Low behind the car, a little to one side, level horizon.',
    params = { heading = 'travel', headingLag = 0.3, offset = { 1.4, 0, -6.2 }, aimOffset = { 0, 0.1, 1.5 },
      fov = 44, positionSmoothing = 0.25, lookSmoothing = 0.08, groundClearance = 0.35 } },
  { name = 'daytona_release', engine = 'drone_follow', hold = { 3, 4.5 },
    doc = 'Starts close above the car, then lets it go: the camera falls back and up, and the track and sky open.',
    params = { heading = 'travel', headingLag = 0.5, offset = { 1.0, 3.4, -5.5 }, aimOffset = { 0, 0, 3 },
      dollyRate = -11, pedestalRate = 1.4, tiltRate = 2.4, moveEase = 1.2, fov = 48, positionSmoothing = 0.3 } },
  { name = 'daytona_grandstand_whip', engine = 'pass_cam', hold = { 2, 3 },
    doc = 'High beside the track, locked on the road. The car passes below and the camera whips round after it.',
    params = { lead = 150, side = 12, from = 'edge', height = 11, approach = 'lock', aimBack = 80, pass = 'whip',
      whipTime = 0.9, whipLead = 0.3, fov = 42 } },
  { name = 'daytona_road_split', engine = 'pass_cam', hold = { 1.5, 2.5 },
    doc = 'On the road surface as cars go by either side, then a very fast whip to see them leave. Best with two or more cars.',
    params = { lead = 140, side = 1.9, from = 'line', height = 0.14, approach = 'lock', aimBack = 70, pass = 'whip',
      whipTime = 0.35, whipLead = 0.05, fov = 58, tilt = 6 } },
  { name = 'daytona_flank', engine = 'swish_pan', hold = { 1.5, 2 },
    doc = 'Bolted low on the side of the car, looking forward past the front wheel at the car ahead.',
    params = { mount = { 1.12, 0.36, -0.1 }, clearBody = false, panFrom = 2, panTime = 0, tilt = 0, fov = 56 },
    vertical = { panFrom = -7 } },
  { name = 'daytona_hood_back', engine = 'swish_pan', hold = { 1, 2 },
    doc = 'On the nose, looking back at the windscreen and the lights behind.',
    params = { mount = { 0, 0.72, 0.7 }, panFrom = 180, panTime = 0, tilt = 2, fov = 52 } },

  { name = 'test_launch', engine = 'pass_cam', hold = { 2, 3 },
    doc = 'Low right behind a standing car, camera still while it drives off. Start it on a stationary car.',
    params = { lead = -4.2, side = 0, from = 'line', height = 0.7, approach = 'lock', aimBack = -12, pass = 'hold', fov = 46 } },
  { name = 'test_wheel_to_driver', engine = 'swish_pan', hold = { 3.5, 5 },
    doc = 'The signature move: hold on the road ahead past the front wheel, whip outwards round to the driver, hold.',
    params = { mount = { -0.58, 0.82, 0.42 }, panFrom = -20, panTo = -203, holdBefore = 1.4, panTime = 1.0, tilt = -3, fov = 64 },
    vertical = { panFrom = -14, panTo = -190 } },
  { name = 'test_driver_hold', engine = 'swish_pan', hold = { 5, 8 },
    doc = 'Same mount, locked on the driver. Held long, so the corners play out behind the helmet.',
    params = { mount = { -0.58, 0.82, 0.42 }, panFrom = -203, panTime = 0, tilt = -3, fov = 60 },
    vertical = { panFrom = -190 } },
  { name = 'test_overhead', engine = 'swish_pan', hold = { 4, 6 },
    doc = 'Centred above the roof (or airbox) looking forward. Symmetrical, held long.',
    params = { mount = { 0, 1.14, -0.25 }, panFrom = 0, panTime = 0, tilt = -9, fov = 64 } },
  { name = 'test_shoulder', engine = 'swish_pan', hold = { 1, 2 },
    doc = 'High on one side looking forward along the car to the apex kerb.',
    params = { mount = { 0.85, 1.02, -0.5 }, panFrom = -3, panTime = 0, tilt = -7, fov = 60 },
    vertical = { panFrom = -9 } },
  { name = 'test_rear_wheel', engine = 'swish_pan', hold = { 1, 2 },
    doc = 'Bolted to the flank looking back past the rear wheel. For slides, smoke and a car closing in.',
    params = { mount = { 1.14, 0.5, 0.1 }, clearBody = false, panFrom = 172, panTime = 0, tilt = -2, fov = 56 },
    vertical = { panFrom = 188 } },
  { name = 'test_rear_deck', engine = 'swish_pan', hold = { 1, 1.5 },
    doc = 'Above the engine cover looking back over the rear wing.',
    params = { mount = { 0, 1.1, -0.3 }, panFrom = 180, panTime = 0, tilt = -12, fov = 60 } },
  { name = 'test_kerb', engine = 'pass_cam', hold = { 1, 1.5 },
    doc = 'On the ground at the edge of the track, never moves. The car is a blur across the frame.',
    params = { lead = 90, side = 0.7, from = 'edge', height = 0.16, approach = 'lock', aimBack = 14, pass = 'hold', fov = 46, tilt = 3 } },
  { name = 'test_road_whip', engine = 'pass_cam', hold = { 3, 4 },
    doc = 'Standing height at the edge of an empty track. The car arrives small, a snap whip, then it shrinks to nothing.',
    params = { lead = 170, side = 1.0, from = 'edge', height = 0.9, approach = 'track', lookSmoothing = 0.2, pass = 'whip',
      whipTime = 0.4, whipLead = 0.2, fov = 44 } },
  { name = 'test_head_on', engine = 'pass_cam', hold = { 2, 3 },
    doc = 'On the racing line, low. The car grows from a dot to filling the frame. Cut about 0.2 s before it reaches the camera.',
    params = { lead = 190, side = 0.4, from = 'line', height = 0.4, approach = 'track', pass = 'track', lookSmoothing = 0.1, fov = 34 } },
  { name = 'test_helicopter', engine = 'pass_cam', hold = { 4, 6 },
    doc = 'High and to the side, flying against the traffic. The car is tiny and the track becomes a shape; no sky.',
    params = { lead = 170, side = 70, from = 'edge', height = 55, approach = 'track', pass = 'track', lookSmoothing = 0.45,
      moveRate = 18, fov = 27 } },
  { name = 'test_long_lens', engine = 'pass_cam', hold = { 0.8, 1.5 },
    doc = 'Long lens pan from outside the track. The background turns to streaks.',
    params = { lead = 95, side = 16, from = 'edge', height = 1.5, approach = 'track', pass = 'track', lookSmoothing = 0.14, fov = 13 } },
}

local BY_NAME, NAMES = {}, {}
for _, pr in ipairs(PRESETS) do BY_NAME[pr.name] = pr; NAMES[#NAMES + 1] = pr.name end

local M = { name = 'f1_study', names = NAMES }
M.defaults = { preset = NAMES[1], mirror = false, format = 'wide', car = -1, over = {} }

local MIRROR_VEC = { mount = true, offset = true, aimOffset = true, targetOffset = true }
local MIRROR_NUM = { pan = true, panFrom = true, panTo = true, roll = true, side = true,
  truckRate = true, panRate = true, rollRate = true }
local MIRROR_TARGET = { wheel_fl = 'wheel_fr', wheel_fr = 'wheel_fl', wheel_rl = 'wheel_rr', wheel_rr = 'wheel_rl' }

local function build(st)
  local pr = BY_NAME[st.preset]
  local engine = ENGINES[pr.engine]
  local inner, err = engine.mergeParams(engine.defaults, pr.params)
  if inner and st.format == 'vertical' and pr.vertical then inner, err = engine.mergeParams(inner, pr.vertical) end
  if inner then inner, err = engine.mergeParams(inner, st.over) end
  if not inner then return nil, err end
  if st.mirror then
    for k in pairs(inner) do
      if MIRROR_VEC[k] then inner[k][1] = -inner[k][1] elseif MIRROR_NUM[k] then inner[k] = -inner[k] end
    end
    inner.target = MIRROR_TARGET[inner.target] or inner.target
  end
  inner.car = st.car
  return inner
end

function M.mergeParams(old, params)
  if params ~= nil and type(params) ~= 'table' then return nil, 'params must be an object' end
  params = params or {}
  local st = { preset = old.preset, mirror = old.mirror, format = old.format, car = old.car, over = {} }
  if params.preset ~= nil then
    if BY_NAME[params.preset] == nil then
      return nil, 'unknown f1_study preset: ' .. tostring(params.preset) .. ' (available: ' .. table.concat(NAMES, ', ') .. ')'
    end
    st.preset = params.preset
  end
  -- Overrides belong to one preset: switching preset starts clean.
  if st.preset == old.preset then for k, v in pairs(old.over) do st.over[k] = v end end
  for k, v in pairs(params) do
    if k == 'mirror' then
      if type(v) ~= 'boolean' then return nil, 'param mirror must be a boolean' end
      st.mirror = v
    elseif k == 'format' then
      if v ~= 'wide' and v ~= 'vertical' then return nil, 'param format must be one of: wide, vertical' end
      st.format = v
    elseif k == 'car' then
      if type(v) ~= 'number' then return nil, 'param car must be a number' end
      st.car = math.floor(v)
    elseif k ~= 'preset' then
      st.over[k] = v
    end
  end
  local inner, err = build(st)
  if not inner then return nil, err end
  st.inner = inner
  return st
end

function M.new(p, startPosition)
  local self = { params = p, clock = nil }

  local function start(np, from)
    local pr = BY_NAME[np.preset]
    self.inner = ENGINES[pr.engine].new(np.inner, from)
    self.mounted = ENGINES[pr.engine].mounted == true
    if self.clock then self.setClock(self.clock) end
  end

  function self.setClock(fn)
    self.clock = fn
    if self.inner.setClock then self.inner.setClock(fn) end
    self.inner.holdMoves = function () return fn() <= 0 end
  end

  function self.setParams(np)
    local changed = np.preset ~= self.params.preset
    self.params = np
    if changed then start(np, nil) else self.inner.setParams(np.inner) end
  end

  function self.update(simDt, realDt) return self.inner.update(simDt, realDt) end

  function self.status()
    local s = self.inner.status()
    s.engine, s.shot_type = s.shot_type, M.name
    s.preset, s.mirror, s.format = self.params.preset, self.params.mirror, self.params.format
    return s
  end

  start(p, startPosition)
  return self
end

---get_shot_defaults: the preset list, or one preset's camera with all its params when `preset` is given.
function M.describe(params)
  local list = {}
  for i, pr in ipairs(PRESETS) do
    list[i] = { preset = pr.name, engine = pr.engine, hold_s = pr.hold, doc = pr.doc }
  end
  local out = { shot_type = M.name, presets = list,
    defaults = { preset = M.defaults.preset, mirror = false, format = 'wide', car = -1 } }
  local pr = params and params.preset and BY_NAME[params.preset]
  if params and params.preset and not pr then error('unknown f1_study preset: ' .. tostring(params.preset)) end
  if pr then
    out.preset, out.engine = pr.name, pr.engine
    out.defaults = M.mergeParams(M.defaults, { preset = pr.name }).inner
    out.schema = paramsLib.describe(ENGINES[pr.engine].schema)
  end
  return out
end

return M
