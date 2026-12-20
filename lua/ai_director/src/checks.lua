-- QC gates computed in game, per frame, while a shot runs (racing-academy-blender docs/qc_gates.md, AC edition).
--   CLIPCHECK  two cars' footprints (1.95 m x 5.3 m oriented boxes) overlap near the subject
--   CAMCHECK   track geometry between the camera and the subject car (ray every 2nd frame)
--   EYECHECK   camera below the track surface
--   FLYCHECK   camera path passes through geometry, or skims within 0.6 m of it (sideways/upward rays)
--   GROUNDCHECK / FLOATCHECK  subject tyres sunk into / floating above the physics surface (cm)
-- physics.raycastTrack only sees the track's physics mesh: visual-only objects (trees, banners, crowd) are not
-- tested; mid-shot stills cover those.

local ground = require('src/ground')

local M = {}

local hit = vec3()
local DIRS = {}
do
  for i = 0, 7 do
    local a = i * math.pi / 4
    DIRS[#DIRS + 1] = vec3(math.cos(a), 0, math.sin(a))
    DIRS[#DIRS + 1] = vec3(math.cos(a) * 0.7, 0.7, math.sin(a) * 0.7)
  end
  DIRS[#DIRS + 1] = vec3(0, 1, 0)
end

local R = nil

function M.reset(subject)
  R = {
    subject = subject, frames = 0, n2 = 0,
    cam_blocked = {}, eye_bad = {}, fly_bad = {}, clip = 0, clip_t = {},
    sink_max = 0, gap_max = 0, sink_t = 0, gap_t = 0,
    prevCam = nil, wheel_ok = true,
  }
end

local function obbOverlap(a, b)
  -- 2D SAT on the xz plane using each car's own bounding box (aabbSize / aabbCenter, mirrors included).
  -- Returns overlap (bool) and penetration depth in metres (smallest separating-axis overlap).
  local function frame(c)
    local f = vec2(c.look.x, c.look.z):normalize()
    local s = vec2(-f.y, f.x)
    local sz = c.aabbSize or vec3(1.95, 1.2, 5.3)
    local cc = c.aabbCenter or vec3()
    local p = vec2(c.position.x, c.position.z) + f * cc.z + s * cc.x
    return f, s, p, sz.z * 0.5, sz.x * 0.5
  end
  local fa, sa, pa, la, wa = frame(a); local fb, sb, pb, lb, wb = frame(b)
  local d = pb - pa
  local depth = 1e9
  for _, ax in ipairs({ fa, sa, fb, sb }) do
    local ra = la * math.abs(fa:dot(ax)) + wa * math.abs(sa:dot(ax))
    local rb = lb * math.abs(fb:dot(ax)) + wb * math.abs(sb:dot(ax))
    local o = ra + rb - math.abs(d:dot(ax))
    if o < 0 then return false, 0 end
    depth = math.min(depth, o)
  end
  return true, depth
end

---@param t number replay time
---@param camPos vec3
function M.frame(t, camPos, subjectIndex, mounted)
  if R == nil then return end
  R.frames = R.frames + 1
  local car = ac.getCar(subjectIndex)
  if car == nil then return end
  local every2 = (R.frames % 2) == 0
  local tr = math.floor(t * 1000 + 0.5) / 1000

  -- EYECHECK
  local gy = ground.groundHeight(camPos)
  if gy ~= nil and camPos.y < gy + 0.05 then R.eye_bad[#R.eye_bad + 1] = tr end

  if not mounted then
    -- CAMCHECK (every 2nd frame)
    if every2 then
      R.n2 = R.n2 + 1
      local tgt = car.position + vec3(0, 0.8, 0)
      local d = tgt - camPos
      local L = d:length()
      if L > 1.0 then
        local h = physics.raycastTrack(camPos, d / L, L - 1.0, hit)
        if h ~= nil and h >= 0 then R.cam_blocked[#R.cam_blocked + 1] = tr end
      end
    end
    -- FLYCHECK: skim (0.6 m) + pass-through since the previous frame
    local bad = false
    for _, dir in ipairs(DIRS) do
      local h = physics.raycastTrack(camPos, dir, 0.6, hit)
      if h ~= nil and h >= 0 then bad = true break end
    end
    if R.prevCam ~= nil then
      local m = camPos - R.prevCam
      local L = m:length()
      if L > 0.01 and L < 30 then
        local h = physics.raycastTrack(R.prevCam, m / L, L, hit)
        if h ~= nil and h >= 0 then bad = true end
      end
    end
    if bad then R.fly_bad[#R.fly_bad + 1] = tr end
    R.prevCam = camPos:clone()
  end

  -- CLIPCHECK (every pair of cars within 40 m of the subject, so pile-ups around it count too)
  local sim = ac.getSim()
  if every2 then
    local near = {}
    for i = 0, sim.carsCount - 1 do
      local o = ac.getCar(i)
      if o and o.isConnected ~= false and o.position:distance(car.position) < 40 then near[#near + 1] = { i, o } end
    end
    local frameHit = false
    for x = 1, #near do
      for y = x + 1, #near do
        local A, B = near[x][2], near[y][2]
        if A.position:distance(B.position) < 8 then
          local hit, dep = obbOverlap(A, B)
          if hit then
            frameHit = true
            R.clip_depth = math.max(R.clip_depth or 0, dep)
            if #R.clip_t < 400 then R.clip_t[#R.clip_t + 1] = { tr, near[x][1], near[y][1] } end
          end
        end
      end
    end
    if frameHit then R.clip = R.clip + 1 end
  end

  -- GROUNDCHECK / FLOATCHECK on the subject's four tyres
  for w = 0, 3 do
    local wh = car.wheels[w]
    if wh and wh.tyreRadius and wh.tyreRadius > 0.1 then
      local wy = ground.groundHeight(wh.position)
      if wy ~= nil then
        local bottom = wh.position.y - wh.tyreRadius
        local sink = wy - bottom
        if sink > R.sink_max then R.sink_max, R.sink_t = sink, tr end
        if -sink > R.gap_max then R.gap_max, R.gap_t = -sink, tr end
      end
    else
      R.wheel_ok = false
    end
  end
end

local function spans(list, gap)
  local out = {}
  for _, t in ipairs(list) do
    local last = out[#out]
    if last and t - last[2] <= gap then last[2] = t else out[#out + 1] = { t, t } end
  end
  return out
end

function M.report()
  if R == nil then return nil end
  local cam = spans(R.cam_blocked, 0.12)
  local res = {
    frames = R.frames,
    CLIPCHECK = R.clip == 0 and 'PASS' or string.format('FAIL %d frames', R.clip),
    clip_t = R.clip_t,
    clip_depth_cm = math.floor((R.clip_depth or 0) * 1000 + 0.5) / 10,
    CAMCHECK = #R.cam_blocked == 0 and 'PASS' or string.format('FAIL %d of %d tested frames', #R.cam_blocked, R.n2),
    cam_spans = cam,
    EYECHECK = #R.eye_bad == 0 and 'PASS' or string.format('FAIL %d frames', #R.eye_bad),
    eye_spans = spans(R.eye_bad, 0.12),
    FLYCHECK = #R.fly_bad == 0 and 'PASS' or string.format('FAIL %d frames', #R.fly_bad),
    fly_spans = spans(R.fly_bad, 0.12),
    GROUNDCHECK_cm = math.floor(R.sink_max * 1000 + 0.5) / 10, ground_t = R.sink_t,
    FLOATCHECK_cm = math.floor(R.gap_max * 1000 + 0.5) / 10, float_t = R.gap_t,
    wheel_data = R.wheel_ok,
  }
  return res
end

return M
