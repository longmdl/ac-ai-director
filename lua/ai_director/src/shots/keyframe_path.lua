-- keyframe_path: Blender-style keyframed camera move.
--
-- Keys live either in a frame riding with the car (`space = car`, with `heading` choosing which
-- frame, like DroneCamPro's AutoMove) or in world coordinates (`space = world`). Position is a
-- Catmull-Rom spline through the keys; every other channel (aim, pan/tilt/roll, fov, focus) is
-- interpolated with per-key easing. A key without `look` aims at the car.
-- Aim points follow the same spline as the position: a straight-line aim under a curved position
-- twists the picture between keys. Easing defaults to `auto`: one move (2 keys) starts and stops
-- softly, a path of 3+ keys runs through its keys without stopping at each one.
-- `clock = replay`: key times are replay seconds, so the camera is at the same place on every run.
--
-- keys: [{ t = 0, pos = [right, up, fwd] (or world xyz),
--          look = [..] optional aim point in the same space,
--          pan, tilt, roll, fov, focusDistance, ease = 'linear|in|out|in_out|smooth' }, ...]
-- Missing channels inherit from the previous key (or the shot params for the first key).

local spring = require('src/spring')
local rm = require('src/rig_math')
local base = require('src/shot_base')
local params = require('src/params')
local focusLib = require('src/focus')
local replay = require('src/replay')

local MAX_KEYS = 64

local function isNum(x) return type(x) == 'number' and x == x end
local function vecOk(v) return type(v) == 'table' and #v == 3 and isNum(v[1]) and isNum(v[2]) and isNum(v[3]) end

local function validateKeys(keys)
  if #keys < 2 then return nil, 'keys needs at least 2 entries' end
  if #keys > MAX_KEYS then return nil, 'keys allows at most ' .. MAX_KEYS .. ' entries' end
  local out, lastT = {}, -1
  for i, k in ipairs(keys) do
    if type(k) ~= 'table' then return nil, 'keys[' .. i .. '] must be an object' end
    for name in pairs(k) do
      if not ({ t = 1, pos = 1, look = 1, pan = 1, tilt = 1, roll = 1, fov = 1, focusDistance = 1, ease = 1 })[name] then
        return nil, 'keys[' .. i .. ']: unknown field ' .. tostring(name)
      end
    end
    if not isNum(k.t) or k.t < 0 or k.t > 3600 then return nil, 'keys[' .. i .. '].t must be a number of seconds' end
    if k.t <= lastT then return nil, 'keys must have increasing t' end
    lastT = k.t
    if not vecOk(k.pos) then return nil, 'keys[' .. i .. '].pos must be [x, y, z]' end
    if k.look ~= nil and not vecOk(k.look) then return nil, 'keys[' .. i .. '].look must be [x, y, z]' end
    for _, ch in ipairs({ 'pan', 'tilt', 'roll', 'fov', 'focusDistance' }) do
      if k[ch] ~= nil and not isNum(k[ch]) then return nil, 'keys[' .. i .. '].' .. ch .. ' must be a number' end
    end
    if k.ease ~= nil then
      local ok = false
      for _, e in ipairs(rm.EASINGS) do if e == k.ease then ok = true end end
      if not ok then return nil, 'keys[' .. i .. '].ease must be one of ' .. table.concat(rm.EASINGS, ', ') end
    end
    out[i] = params.copy(k)
    if k.fov then out[i].fov = math.clamp(k.fov, 2, 120) end
    if k.tilt then out[i].tilt = math.clamp(k.tilt, -89, 89) end
  end
  return out
end

local SCHEMA = base.commonSchema({
  space = { default = 'car', enum = { 'car', 'world' } },
  heading = { default = 'yaw', enum = rm.HEADINGS },
  headingLag = { default = 0.2, min = 0, max = 5 },
  keys = { default = {
    { t = 0, pos = { -4, 1.0, -7 } },
    { t = 3, pos = { -6, 2.0, 2 } },
    { t = 6, pos = { 0, 1.2, 9 }, ease = 'out' },
  }, list = validateKeys },
  interp = { default = 'spline', enum = { 'spline', 'linear' } },
  ease = { default = 'auto', enum = { 'auto', 'linear', 'in', 'out', 'in_out', 'smooth' }, doc = 'default easing between keys; auto = smooth for 2 keys, linear (no stop at each key) for 3+' },
  speed = { default = 1, min = 0.05, max = 10, doc = 'playback speed of the key timeline' },
  loop = { default = false },
  clock = { default = 'sim', enum = { 'sim', 'real', 'replay' }, doc = 'sim follows replay speed/pause; real ignores it; replay = key times are replay seconds (inside shot_run)' },
  positionSmoothing = { default = 0, min = 0, max = 5 },
  pan = { default = 0, min = -180, max = 180 },
  tilt = { default = 0, min = -89, max = 89 },
  roll = { default = 0, min = -90, max = 90 },
})

local M = params.shotModule('keyframe_path', SCHEMA)

local function lerp(a, b, t) return a + (b - a) * t end

function M.new(p, startPosition)
  local self = { params = p, heading = rm.heading(p.heading, p.headingLag), posS = spring.Spring3(),
    focus = focusLib.new(), time = 0, finished = false }
  self.settleTime = base.settleWindow(p.positionSmoothing, p.headingLag)

  -- Fill inherited channels once so evaluation is simple.
  local function prepare(q)
    local prev = { pan = q.pan, tilt = q.tilt, roll = q.roll, fov = q.fov, focusDistance = q.focusDistance }
    local out = params.copy(q.keys)
    for _, k in ipairs(out) do
      for ch, v in pairs(prev) do
        if k[ch] == nil then k[ch] = v end
        prev[ch] = k[ch]
      end
    end
    return out
  end
  self.keys = prepare(p)

  function self.setParams(np)
    if not params.equal(np.keys, self.params.keys) then self.time = 0; self.finished = false end
    self.keys = prepare(np)
    self.params = np
    self.heading:setMode(np.heading, np.headingLag)
    self.settleTime = base.settleWindow(np.positionSmoothing, np.headingLag)
  end

  local function evaluate(q, t, subjectL)
    local keys = self.keys
    local n = #keys
    if t <= keys[1].t then t = keys[1].t end
    local i = n - 1
    for j = 1, n - 1 do if t < keys[j + 1].t then i = j; break end end
    local a, b = keys[i], keys[i + 1]
    local u = math.clamp((t - a.t) / math.max(1e-6, b.t - a.t), 0, 1)
    local kind = b.ease or q.ease
    if kind == 'auto' then kind = n > 2 and 'linear' or 'smooth' end
    local e = rm.ease(kind, u)
    local pa, pb = params.vec(a.pos), params.vec(b.pos)
    local pos
    if q.interp == 'spline' then
      local p0 = keys[i - 1] and params.vec(keys[i - 1].pos) or pa * 2 - pb
      local p3 = keys[i + 2] and params.vec(keys[i + 2].pos) or pb * 2 - pa
      pos = rm.catmull(p0, pa, pb, p3, e)
    else
      pos = pa + (pb - pa) * e
    end
    local la = a.look and params.vec(a.look) or subjectL
    local lb = b.look and params.vec(b.look) or subjectL
    local look
    if q.interp == 'spline' and a.look and b.look then
      local l0 = keys[i - 1] and keys[i - 1].look and params.vec(keys[i - 1].look) or la * 2 - lb
      local l3 = keys[i + 2] and keys[i + 2].look and params.vec(keys[i + 2].look) or lb * 2 - la
      look = rm.catmull(l0, la, lb, l3, e)
    else
      look = la + (lb - la) * e
    end
    return {
      pos = pos, look = look,
      pan = lerp(a.pan, b.pan, e), tilt = lerp(a.tilt, b.tilt, e), roll = lerp(a.roll, b.roll, e),
      fov = lerp(a.fov, b.fov, e), focusDistance = lerp(a.focusDistance, b.focusDistance, e),
    }
  end

  function self.update(simDt, realDt)
    local q = self.params
    local car, idx = base.resolveCar(q.car)
    if car == nil then return nil, 'car ' .. tostring(idx) .. ' not found' end
    self.lastCarIndex = idx
    local dt = base.step(self, simDt, realDt)
    local frozen = dt == nil
    if frozen and q.clock == 'sim' then
      if self.lastPoseCache then return self.lastPoseCache end
      dt = 1e-3
    end
    local clockDt = q.clock == 'real' and realDt or (dt or 0)
    local duration = q.keys[#q.keys].t
    if q.clock == 'replay' then
      -- the replay is paused at the end of a driven shot: keep the last time, so a still shows the last frame
      if replay.isDriving() then self.time = replay.time(); self.driven = true
      elseif not self.driven then self.time = replay.currentTime() end
    else
      self.time = self.time + clockDt * q.speed
    end
    if self.time > duration then
      if q.loop then self.time = self.time % math.max(duration, 1e-3) else self.time = duration; self.finished = true end
    end

    local subject = rm.subjectPoint(car, q.target, q.targetOffset)
    local fr, subjectL, toWorld
    if q.space == 'car' then
      fr = self.heading:update(car, dt or 0)
      subjectL = vec3()
      toWorld = function (l) return rm.toWorld(fr, subject, l) end
    else
      subjectL = subject
      toWorld = function (l) return l end
    end
    local s = evaluate(q, self.time, subjectL)

    local desired = toWorld(s.pos)
    if q.positionSmoothing > 0 and self.posS.initialized then
      desired = self.posS:update(desired, q.positionSmoothing, dt or 1e-3):clone()
    else
      self.posS:reset(desired)
    end
    local camPos, occluded, clamped = base.safety(desired, subject, q, car.position.y - 0.5)
    self.occluded, self.clamped = occluded, clamped
    local lookDir = toWorld(s.look) - camPos
    local refUp = (q.space == 'car' and q.heading == 'rigid') and fr.up or rm.UP
    if s.pan ~= 0 or s.tilt ~= 0 then lookDir = rm.yawPitch(rm.frame(lookDir, refUp), s.pan, s.tilt) end
    local dof = self.focus:update(q.focus, camPos, lookDir, subject, q.focusSmoothing, s.focusDistance, dt or 0)
    self.lastPoseCache = base.pose(camPos, lookDir, s.roll, s.fov, dof, refUp)
    return self.lastPoseCache
  end

  function self.status()
    return { shot_type = M.name, car = self.lastCarIndex, time = self.time, finished = self.finished,
      duration = self.params.keys[#self.params.keys].t, occluded = self.occluded, ground_clamped = self.clamped,
      params = self.params }
  end
  return self
end

return M
