-- Takes: record any camera move relative to a car, save it, and replay it on any car later.
--
-- Port of DroneCamPro's AutoMove idea. Each sample stores the camera pose AND the car's pose at
-- that instant, both in world space. On playback the camera is re-expressed relative to the
-- recorded car and re-attached to the current car in the chosen frame (rigid / yaw /
-- translate), so a move flown once by hand (with DroneCamPro, AC's free cam, or one of our own
-- shots) becomes a reusable "move preset" for any car, corner or lap.
--
-- Also imports DroneCamPro's own AutoMove slots (<ExtCfgState>\lua\app\DroneCamPro\N.dat,
-- format version 6), so moves recorded there with a gamepad can be replayed by the director.

local rm = require('src/rig_math')

local M = {}

local takes = {}          -- name -> take
local rec = nil           -- active recording
local MAX_SAMPLES = 60 * 600

local function folder()
  local ok, root = pcall(function () return ac.getFolder(ac.FolderID.ExtCfgState) end)
  if not ok or not root then return nil end
  return root .. '\\lua\\app\\ai_director\\takes\\'
end

local function dcpFolder()
  local ok, root = pcall(function () return ac.getFolder(ac.FolderID.ExtCfgState) end)
  if not ok or not root then return nil end
  return root .. '\\lua\\app\\DroneCamPro\\'
end

local function validName(name)
  return type(name) == 'string' and #name > 0 and #name <= 64 and name:match('^[%w_%-]+$') ~= nil
end

local function packVec(v) return { v.x, v.y, v.z } end

-- ---------------------------------------------------------------- recording

function M.isRecording() return rec ~= nil end

---@param name string
---@param carIdx number @-1 = focused car (resolved at start and kept)
---@param target string
function M.startRecording(name, carIdx, target, maxSeconds)
  if not validName(name) then error('take name must be 1-64 chars of letters, digits, _ or -') end
  if rec then error('already recording take ' .. rec.name) end
  local sim = ac.getSim()
  if carIdx == nil or carIdx < 0 then carIdx = sim.focusedCar end
  if not ac.getCar(carIdx) then error('car ' .. tostring(carIdx) .. ' not found') end
  rec = {
    name = name, car = carIdx, target = target or 'body', t = 0,
    maxSeconds = math.clamp(maxSeconds or 120, 1, 600),
    replayStartMs = sim.isReplayActive and (sim.replayCurrentFrame or 0) * (sim.replayFrameMs or 0) or -1,
    frames = {},
  }
  return { recording = name, car = carIdx }
end

---Called every frame by the director with sim dt; samples only while sim time advances.
function M.update(simDt)
  if not rec or simDt <= 0 then return end
  local sim = ac.getSim()
  local car = ac.getCar(rec.car)
  if not car or not sim.cameraPosition then return end
  local subject = rm.subjectPoint(car, rec.target, nil)
  rec.frames[#rec.frames + 1] = {
    t = rec.t,
    cam = packVec(sim.cameraPosition), look = packVec(sim.cameraLook), up = packVec(sim.cameraUp or rm.UP),
    fov = sim.cameraFOV or 56,
    car = packVec(subject), carLook = packVec(car.look), carUp = packVec(car.up or rm.UP),
  }
  rec.t = rec.t + simDt
  if rec.t >= rec.maxSeconds or #rec.frames >= MAX_SAMPLES then M.stopRecording() end
end

local function save(take)
  local dir = folder()
  if not dir then return nil end
  pcall(function () if not io.dirExists(dir) then io.createDir(dir) end end)
  local path = dir .. take.name .. '.json'
  local f = io.open(path, 'w')
  if not f then return nil end
  f:write(JSON.stringify(take))
  f:close()
  return path
end

function M.stopRecording()
  if not rec then error('not recording') end
  local r = rec
  rec = nil
  if #r.frames < 2 then error('take ' .. r.name .. ' has no samples (was the replay paused?)') end
  local take = { name = r.name, version = 1, source = 'ai_director', target = r.target,
    replayStartMs = r.replayStartMs, duration = r.frames[#r.frames].t, frames = r.frames }
  takes[r.name] = take
  local path = save(take)
  return { name = r.name, samples = #r.frames, duration = take.duration, saved = path }
end

-- ---------------------------------------------------------------- DroneCamPro import

-- Little-endian decoders (pure Lua, no ffi), matching DroneCamPro's struct.pack defaults.
local function u8(s, i) return s:byte(i) end
local function i16(s, i)
  local v = s:byte(i) + s:byte(i + 1) * 256
  return v >= 32768 and v - 65536 or v
end
local function i32(s, i)
  local b1, b2, b3, b4 = s:byte(i, i + 3)
  local v = b1 + b2 * 256 + b3 * 65536 + b4 * 16777216
  return v >= 2147483648 and v - 4294967296 or v
end
local function f64(s, i)
  local b = { s:byte(i, i + 7) }
  local sign = b[8] >= 128 and -1 or 1
  local exp = (b[8] % 128) * 16 + math.floor(b[7] / 16)
  local mant = b[7] % 16
  for j = 6, 1, -1 do mant = mant * 256 + b[j] end
  if exp == 0 then
    if mant == 0 then return 0 * sign end
    return sign * math.ldexp(mant, -1074)
  elseif exp == 2047 then
    return mant == 0 and sign * math.huge or 0 / 0
  end
  return sign * math.ldexp(mant + 4503599627370496, exp - 1075)
end
M._f64 = f64

local FRAME_BYTES = 8 + 8 + 128 + 16 + 1 + 24 + 1 + 1 + 1 + 8 * 10 + 1 + 72

---Rows of DroneCamPro's mat4x4 -> position/look/up. Uses CSP's own mat4x4 when present so the
---row layout always matches what DroneCamPro wrote.
local function decodeTransform(r)
  if mat4x4 and vec4 then
    local m = mat4x4(vec4(r[1], r[2], r[3], r[4]), vec4(r[5], r[6], r[7], r[8]),
      vec4(r[9], r[10], r[11], r[12]), vec4(r[13], r[14], r[15], r[16]))
    return m.position:clone(), m.look:clone(), m.up:clone()
  end
  return vec3(r[13], r[14], r[15]), vec3(r[9], r[10], r[11]), vec3(r[5], r[6], r[7])
end

---Parses a DroneCamPro .dat (version 6) into a take. Exposed for tests.
function M.parseDcp(data, name)
  if #data < 13 then error('file too short') end
  local version, count = u8(data, 1), i32(data, 2)
  if version ~= 6 then error('unsupported DroneCamPro record version ' .. tostring(version) .. ' (expected 6)') end
  if count < 2 then error('record is empty') end
  if #data < 13 + count * FRAME_BYTES then error('record is truncated') end
  local replayTime = f64(data, 6)
  local frames, pos = {}, 14
  for _ = 1, count do
    local t = f64(data, pos)
    local rows = {}
    for j = 0, 15 do rows[j + 1] = f64(data, pos + 16 + j * 8) end
    local camPos, look, up = decodeTransform(rows)
    local q = pos + 16 + 128 + 16                  -- skip time, dt, transform, 8 x int16 input
    local follow = u8(data, q) == 1
    local carPos = vec3(f64(data, q + 1), f64(data, q + 9), f64(data, q + 17))
    q = q + 25 + 3                                   -- altitudeLock, headingLock, headingMode
    local fov = f64(data, q + 8 * 8)                 -- after compass, 6 axes, offsetY
    q = q + 8 * 10 + 1                               -- 10 doubles + followTarget
    local carLook = vec3(f64(data, q), f64(data, q + 8), f64(data, q + 16))
    local carUp = vec3(f64(data, q + 24), f64(data, q + 32), f64(data, q + 40))
    frames[#frames + 1] = {
      t = t, cam = packVec(camPos), look = packVec(look), up = packVec(up), fov = fov,
      car = packVec(carPos), carLook = packVec(carLook), carUp = packVec(carUp), follow = follow,
    }
    pos = pos + FRAME_BYTES
  end
  local base = frames[1].t
  for _, f in ipairs(frames) do f.t = f.t - base end
  return { name = name, version = 1, source = 'dronecampro', target = 'body', replayStartMs = replayTime,
    duration = frames[#frames].t, frames = frames, follow = frames[1].follow }
end

function M.importDcp(slot)
  if type(slot) ~= 'number' or slot < 0 or slot > 9 or slot % 1 ~= 0 then error('slot must be 0-9') end
  local dir = dcpFolder()
  if not dir then error('cannot locate the CSP state folder') end
  local path = dir .. slot .. '.dat'
  local f = io.open(path, 'rb')
  if not f then error('no DroneCamPro AutoMove record in slot ' .. slot .. ' (' .. path .. ')') end
  local data = f:read('*a')
  f:close()
  local name = 'dcp_' .. slot
  local take = M.parseDcp(data, name)
  takes[name] = take
  return { name = name, samples = #take.frames, duration = take.duration, follow = take.follow,
    replayStartMs = take.replayStartMs }
end

-- ---------------------------------------------------------------- lookup

function M.get(name)
  if takes[name] then return takes[name] end
  if not validName(name) then return nil end
  local dir = folder()
  if not dir then return nil end
  local f = io.open(dir .. name .. '.json', 'r')
  if not f then return nil end
  local ok, take = pcall(JSON.parse, f:read('*a'))
  f:close()
  if ok and type(take) == 'table' and type(take.frames) == 'table' and #take.frames >= 2 then
    takes[name] = take
    return take
  end
  return nil
end

function M.list()
  local out = {}
  for name, t in pairs(takes) do
    out[#out + 1] = { name = name, source = t.source, duration = t.duration, samples = #t.frames }
  end
  table.sort(out, function (a, b) return a.name < b.name end)
  return { takes = out, recording = rec and rec.name or nil, folder = folder() }
end

---Adds a take directly (tests, or future bridge upload).
function M.put(take) takes[take.name] = take end

return M
