-- Two Unreal library calls the shots need: a fine timer and a line trace. Both are looked up by path and used only if
-- their parameters are the expected ones (a wrong argument list can crash the game).
local R = require('accdir.reflect')
local M = {}

local function default(path)
  local ok, o = pcall(StaticFindObject, path)
  return ok and R.valid(o) and o or nil
end
local function has(obj, name, list)
  local fn = obj and R.findFunction(obj, name)
  if not fn then return false, name .. ' not found' end
  local got = table.concat(R.params(fn), ',')
  return got == list, got
end

---Seconds with microsecond steps, or nil. os.clock only has 1 ms steps: 7 cm for a car at 250 km/h.
function M.timer(world)
  local lib = default('/Script/Engine.Default__GameplayStatics')
  local ok, why = has(lib, 'GetAccurateRealTime', 'WorldContextObject,Seconds,PartialSeconds')
  if not ok then return nil, why end
  local function read()
    local a, b = {}, {}
    lib:GetAccurateRealTime(world(), a, b)
    return (a.Seconds or a[1]) + (b.PartialSeconds or b[1])
  end
  local fine, v = pcall(read)
  if not fine or type(v) ~= 'number' then return nil, tostring(v) end
  return read
end

---Unreal's own length of the frame before this one, or nil.
function M.lastDelta(world)
  local lib = default('/Script/Engine.Default__GameplayStatics')
  if not has(lib, 'GetWorldDeltaSeconds', 'WorldContextObject') then return nil end
  return function () return lib:GetWorldDeltaSeconds(world()) end
end

---trace(fromCm, toCm, ignoredActors) -> distance in cm or nil. Camera channel (1): in ACC the Visibility channel (0) misses the ground.
function M.tracer(world)
  local lib = default('/Script/Engine.Default__KismetSystemLibrary')
  local ok, why = has(lib, 'LineTraceSingle', 'WorldContextObject,Start,End,TraceChannel,bTraceComplex,ActorsToIgnore,DrawDebugType,OutHit,bIgnoreSelf,TraceColor,TraceHitColor,DrawTime')
  if not ok then return nil, why end
  local none = { R = 0, G = 0, B = 0, A = 0 }
  return function (a, b, ignore, channel)
    local hit = {}
    if not lib:LineTraceSingle(world(), a, b, channel or 1, true, ignore or {}, 0, hit, true, none, none, 0) then return nil end
    local h = hit.OutHit or hit
    local p = h.ImpactPoint or h.Location
    return math.sqrt((p.X - a.X) ^ 2 + (p.Y - a.Y) ^ 2 + (p.Z - a.Z) ^ 2), h
  end
end

return M
