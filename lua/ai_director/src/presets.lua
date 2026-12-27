-- Camera presets: a name for a shot type with its parameters. The built-in ones are ours; your own are saved as JSON next to the
-- takes and can be used in set_camera_shot and shot_run as {preset = "name"}, with single parameters changed on top.

local M = {}

M.BUILTIN = {
  chase_classic = { shot = 'dynamic_chase', doc = 'calm chase, a little further back with speed', params = {} },
  chase_low = { shot = 'dynamic_chase', doc = 'low and close, strong sense of speed', params = { distance = 3.6, height = 0.55, aimHeight = 0.35, fov = 55, maxFov = 72, speedBack = 0.9, groundClearance = 0.3 } },
  chase_swing = { shot = 'dynamic_chase', doc = 'trails far behind the turn-in, so the side of the car shows in corners', params = { distance = 5.5, height = 1.3, headingLag = 0.8, gSide = 0, rollPerG = 1.4 } },
  chase_drift = { shot = 'dynamic_chase', doc = 'stays on the direction of travel, so the slide shows', params = { distance = 6, height = 1.4, slideFollow = 1, slideStart = 4, slideFull = 16, headingLag = 0.45 } },
  chase_lesson = { shot = 'dynamic_chase', doc = 'high and steady, no G reaction: the road ahead stays readable', params = { distance = 13, height = 7, aimAhead = 9, fov = 50, maxFov = 50, speedBack = 0, gSide = 0, gFront = 0, rollPerG = 0, headingLag = 0.5, bounce = 0 } },
  parked_orbit = { shot = 'dynamic_chase', doc = 'chase that turns into a slow orbit when the car has stopped', params = { idleAfter = 3, focus = 'subject' } },
  hero_orbit = { shot = 'orbit', doc = 'slow orbit, car in focus', params = { radius = 6.5, height = 0.9, rate = 12, fov = 38, focus = 'subject' } },
  driver_eyes = { shot = 'driver_head', doc = 'in the helmet, natural head movement', params = {} },
  driver_eyes_still = { shot = 'driver_head', doc = 'in the helmet, fixed to the car', params = { lookIntoCorner = 0, leanPerG = 0, divePerG = 0, nodPerG = 0, tiltPerG = 0, horizon = 0 } },
  look_around = { shot = 'drone_follow', doc = 'camera over the car that turns all the way round (24 s)', params = { offset = { 0, 1.6, 0 }, aim = 'locked', panRate = 15, moveEase = 1.5, headingLag = 0.4, positionSmoothing = 0, fov = 70, groundClearance = 0.8, avoidOcclusion = false } },
  push_in = { shot = 'drone_follow', doc = 'slow move towards the car', params = { offset = { 3, 1.2, -9 }, dollyRate = 0.8, moveEase = 1.5, minDistance = 4, fov = 40, focus = 'subject' } },
  pull_out = { shot = 'drone_follow', doc = 'away from the car, the field comes into view', params = { offset = { 1.5, 1.4, -5 }, dollyRate = -1.5, pedestalRate = 0.6, moveEase = 1.5, fov = 45 } },
  crane_up = { shot = 'drone_follow', doc = 'rises behind the car until the corner is visible', params = { offset = { 0, 1.2, -8 }, pedestalRate = 3, moveEase = 1.5, aimOffset = { 0, 0, 6 }, fov = 50 } },
  slide_past = { shot = 'drone_follow', doc = 'sideways move along the car', params = { offset = { 4, 0.8, -4 }, aim = 'locked', pan = -90, heading = 'yaw', dollyRate = 0, truckRate = 1.2, moveEase = 1, fov = 40 } },
  wheel_focus = { shot = 'drone_follow', doc = 'close on the front wheel, background soft', params = { target = 'wheel_fl', offset = { -2.2, 0.25, 0.9 }, aimOffset = { 0, 0, 0 }, heading = 'rigid', headingLag = 0, positionSmoothing = 0, groundClearance = 0.15, fov = 28, focus = 'subject' } },
}

local function folder()
  local ok, root = pcall(function () return ac.getFolder(ac.FolderID.ExtCfgState) end)
  if not ok or not root then error('no settings folder') end
  return root .. '\\lua\\app\\ai_director\\presets\\'
end

local function validName(n) return type(n) == 'string' and #n <= 64 and n:match('^[%w_%-]+$') ~= nil end

local function readUser(name)
  local f = io.open(folder() .. name .. '.json', 'r')
  if not f then return nil end
  local text = f:read('*a')
  f:close()
  local ok, p = pcall(JSON.parse, text)
  if not ok or type(p) ~= 'table' or type(p.shot) ~= 'string' or type(p.params) ~= 'table' then error('preset ' .. name .. ' is damaged') end
  return p
end

function M.get(name)
  if not validName(name) then error('preset name must be 1-64 chars of letters, digits, _ or -') end
  local p = M.BUILTIN[name] or readUser(name)
  if not p then error('unknown preset: ' .. name .. ' (list_presets shows them all)') end
  return p
end

---{shot_type, params, preset} -> shot type and params. Parameters given next to a preset win over the ones in it.
---shot_type = "preset" with params.preset = "<name>" is the same thing, for callers that only pass a type and params.
function M.resolve(q)
  if q.shot_type == 'preset' then
    local rest, name = {}, nil
    for k, v in pairs(q.params or {}) do if k == 'preset' then name = v else rest[k] = v end end
    return M.resolve({ preset = name or '', params = rest })
  end
  if q.preset == nil then return q.shot_type, q.params end
  local p = M.get(q.preset)
  if q.shot_type ~= nil and q.shot_type ~= p.shot then error('preset ' .. q.preset .. ' is a ' .. p.shot .. ' shot, not ' .. tostring(q.shot_type)) end
  local out = {}
  for k, v in pairs(p.params) do out[k] = v end
  for k, v in pairs(q.params or {}) do out[k] = v end
  return p.shot, out
end

function M.save(name, shot, params, overwrite)
  if not validName(name) then error('preset name must be 1-64 chars of letters, digits, _ or -') end
  if M.BUILTIN[name] then error(name .. ' is a built-in preset: pick another name') end
  local dir = folder()
  local path = dir .. name .. '.json'
  local f = io.open(path, 'r')
  if f then f:close(); if not overwrite then error('preset ' .. name .. ' exists already (overwrite = true replaces it)') end end
  local keep = {}
  for k, v in pairs(params) do if k ~= 'car' then keep[k] = v end end -- a preset fits any car
  pcall(function () if not io.dirExists(dir) then io.createDir(dir) end end)
  f = io.open(path, 'w')
  if not f then error('could not write ' .. path) end
  f:write(JSON.stringify({ shot = shot, params = keep }))
  f:close()
  return { saved = name, shot_type = shot }
end

function M.list()
  local out = {}
  for k, p in pairs(M.BUILTIN) do out[#out + 1] = { name = k, shot_type = p.shot, doc = p.doc, builtin = true } end
  pcall(function ()
    io.scanDir(folder(), '*.json', function (file)
      local name = file:sub(1, -6)
      local ok, p = pcall(readUser, name)
      if ok and p then out[#out + 1] = { name = name, shot_type = p.shot, builtin = false } end
    end)
  end)
  table.sort(out, function (a, b) return a.name < b.name end)
  return { presets = out }
end

return M
