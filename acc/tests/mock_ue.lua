-- A tiny stand-in for UE4SS + ACC: enough to run the mods' logic. It says nothing about how the real game behaves.
MOCK = { frames = {}, all = {}, moved = 0 }
local function fname(n) return { ToString = function () return n end } end
local Obj = {}
Obj.__index = function (o, k)
  local v = Obj[k]
  if v ~= nil then return v end
  local c = rawget(o, '_class')
  while c do
    local f = rawget(c, '_funcs')[k]
    if f then return rawget(f, '_impl') end
    c = rawget(c, '_super')
  end
end
function Obj:IsValid() return true end
function Obj:GetFName() return fname(rawget(self, '_name')) end
function Obj:GetFullName() return (rawget(self, '_class') and rawget(self, '_class')._name or 'Class') .. ' ' .. (rawget(self, '_path') or '/Game/') .. self._name end
function Obj:GetClass() return rawget(self, '_class') end
function Obj:GetSuperStruct() return rawget(self, '_super') end
function Obj:GetOwner() return rawget(self, '_owner') end
function Obj:GetOuter() return rawget(self, '_outer') end
function Obj:GetWorld() return MOCK.world end
function Obj:GetCDO() return rawget(self, '_cdo') end
function Obj:ForEachFunction(cb) for _, f in pairs(rawget(self, '_funcs') or {}) do if cb(f) then return end end end
function Obj:ForEachProperty(cb)
  for _, p in ipairs(rawget(self, '_props') or {}) do
    if cb({ GetFName = function () return fname(p) end, GetClass = function () return { GetFName = function () return fname('FloatProperty') end } end }) then return end
  end
end
local function add(class, o) MOCK.all[class] = MOCK.all[class] or {}; table.insert(MOCK.all[class], o); return o end
local function class(name, path, super, funcs)
  local c = setmetatable({ _name = name, _path = path, _super = super, _funcs = {} }, Obj)
  for n, def in pairs(funcs) do
    c._funcs[n] = add('Function', setmetatable({ _name = n, _outer = c, _props = def[1], _impl = def[2] }, Obj))
  end
  return c
end
---adds functions to an object's class: impl = {name = function}, bad = {name = {parameter names}}
function MOCK.addGetters(o, impl, bad)
  local c = rawget(o, '_class')
  for n, f in pairs(impl) do c._funcs[n] = add('Function', setmetatable({ _name = n, _outer = c, _props = { 'ReturnValue' }, _impl = f }, Obj)) end
  for n, ps in pairs(bad or {}) do c._funcs[n] = add('Function', setmetatable({ _name = n, _outer = c, _props = ps, _impl = function () MOCK.wrote = 'called a getter that needs arguments' end }, Obj)) end
end
local function new(c, name, t)
  t = t or {}
  t._class, t._name = c, name
  setmetatable(t, Obj)
  local s = c
  while s do add(s._name, t); s = s._super end
  return t
end
local E, A = '/Script/Engine.', '/Script/AC2.'
local actor = class('Actor', E, nil, {
  K2_GetActorLocation = { { 'ReturnValue' }, function (o) return o.L end },
  K2_GetActorRotation = { { 'ReturnValue' }, function (o) return o.R end },
  GetVelocity = { { 'ReturnValue' }, function () return { X = 5000, Y = 0, Z = 0 } end },
  K2_SetActorLocationAndRotation = { { 'NewLocation', 'NewRotation', 'bSweep', 'SweepHitResult', 'bTeleport', 'ReturnValue' },
    function (o, l, r) o.L, o.R = l, r; MOCK.moved = MOCK.moved + 1 end } })
local function xyz(x, y, z) return { X = x, Y = y, Z = z } end
local function rot(p, y, r) return { Pitch = p, Yaw = y, Roll = r } end
local free
-- as in the game: the camera hangs on an actor that ACC moves AFTER the mods ran, unless the camera was set to absolute
local comp = new(class('CameraComponent', E, nil, { SetAbsolute = { { 'bNewAbsoluteLocation', 'bNewAbsoluteRotation', 'bNewAbsoluteScale' }, function (_, l) MOCK.absolute = l end },
  SetFieldOfView = { { 'InFieldOfView' }, function (o, f) o.FieldOfView = f end },
  K2_GetComponentLocation = { { 'ReturnValue' }, function () return free.L end },
  K2_GetComponentRotation = { { 'ReturnValue' }, function () return free.R end },
  K2_SetWorldLocationAndRotation = { { 'NewLocation', 'NewRotation', 'bSweep', 'SweepHitResult', 'bTeleport' },
    function (_, l, r) free.L, free.R = l, r; MOCK.moved = MOCK.moved + 1 end } }), 'Comp', { FieldOfView = 60 })
free = new(class('AcFreeCam', A, actor, {}), 'Free0', { L = xyz(100, 200, 300), R = rot(-10, 170, 0), CameraComponent = comp })
new(class('CarAvatar', A, actor, {}), 'Car0', { L = xyz(1000, 0, 0), R = rot(0, 0, 0) })      -- nose along the actor's +Y, as in ACC
rawset(comp, '_owner', free)
MOCK.free, MOCK.comp, MOCK.total = free, comp, 120
MOCK.world = new(class('World', E, nil, {}), 'World0')
local pcm = new(class('PlayerCameraManager', E, actor, {
  GetCameraLocation = { { 'ReturnValue' }, function () return MOCK.view and MOCK.view(free.L) or free.L end },
  GetCameraRotation = { { 'ReturnValue' }, function () return free.R end },
  GetFOVAngle = { { 'ReturnValue' }, function () return comp.FieldOfView end } }), 'Pcm0')
local pcBase = class('PlayerController', E, actor, { GetViewTarget = { { 'ReturnValue' }, function () return free end } })
new(class('AcRaceController', A, pcBase, {
  GetFreeCamera = { { 'ReturnValue' }, function () return comp end },
  isCurrentF7Camera = { { 'ReturnValue' }, function () return MOCK.f7 ~= false end },
  SetFreeCamera = { { 'On' }, function () MOCK.wrote = 'SetFreeCamera' end } }), 'Pc0', { PlayerCameraManager = pcm })
local lib = class('AcLib', A, nil, {
  GetCurrentReplayCurrentTimeInSeconds = { { 'WorldContextObject', 'ReturnValue' }, function (_, w) assert(w == MOCK.world); return math.floor(MOCK.rt + 1e-6) end },
  GetCurrentReplayTotalTimeInSeconds = { { 'WorldContextObject', 'ReturnValue' }, function () return MOCK.total end },
  GetTVCameraSets = { { 'Car', 'ReturnValue' }, function () MOCK.wrote = 'called a getter that needs arguments' end },
  SetCurrentReplayTimeToSeconds = { { 'WorldContextObject', 'Time' }, function (_, w, t) assert(w == MOCK.world); MOCK.wrote = 'seek'; MOCK.seekTo, MOCK.seekIn = t + (MOCK.seekError or 0), 2 end },
  SetCurrentReplayPausedState = { { 'WorldContextObject', 'bPaused' }, function (_, w, p) assert(w == MOCK.world); MOCK.paused = p end } })
lib._cdo = setmetatable({ _class = lib, _name = 'Default__AcLib' }, Obj)

function FindAllOf(c) return MOCK.all[c] end
UnrealVersion = { GetMajor = function () return 4 end, GetMinor = function () return 26 end }
UE4SS = { GetVersion = function () return 4, 0, 0 end }
EngineTickAvailable, ProcessEventAvailable = true, true
function LoopInGameThreadAfterFrames(_, f) table.insert(MOCK.frames, f); return 1 end
local clock, real = 0, os.clock
os.clock = function () return clock end        -- 60 frames per second of mock time
MOCK.rt, MOCK.paused, MOCK.speed = 0, false, 0
local function world()
  if not MOCK.paused and not MOCK.stuck then MOCK.rt = MOCK.rt + 1 / 60 end
  if MOCK.seekIn then MOCK.seekIn = MOCK.seekIn - 1; if MOCK.seekIn == 0 then MOCK.rt, MOCK.seekIn = MOCK.seekTo, nil end end
  if MOCK.drag and not MOCK.absolute then local l = free.L; free.L = xyz(l.X + MOCK.drag, l.Y, l.Z) end
  MOCK.all.CarAvatar[1].L = xyz(1000, MOCK.speed * MOCK.rt, 0)     -- drives along +Y
end
function MOCK.run(n) for _ = 1, n do clock = clock + 1 / 60; for _, f in ipairs(MOCK.frames) do f() end; world() end end      -- as in the game: mods first, then the cars move
print = function () end
function StaticFindObject() return nil end      -- no library objects here: the mods must cope without timer and traces
