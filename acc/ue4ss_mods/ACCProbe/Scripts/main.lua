-- ACCProbe: reads and logs, never writes to the game. Offline replays only.
-- It waits for the file acc/ipc/probe.go, which holds a step name or "all", then deletes it and runs.
-- Log: acc/logs/probe_*.jsonl
local config = require('accdir.config')
local R = require('accdir.reflect')
local log = require('accdir.log')('probe')

local GO = config.IPC .. '/probe.go'
local SECONDS = 10            -- length of the per-frame sample

-- Names found in AC2-Win64-Shipping.exe (build 21257365). The probe finds out which classes own them.
local GETTERS = { 'GetCurrentReplayCurrentTimeInSeconds', 'GetCurrentReplayTotalTimeInSeconds', 'GetStartReplayTimeInSeconds',
  'GetReplayManager', 'isInReplay', 'isInReplayHUD', 'isCurrentF7Camera', 'GetFreeCamera', 'GetFocusedCar',
  'GetCurrentCameraType', 'GetCurrentCameraFOV', 'GetCurrentCameraFOVH', 'GetMainCameraMode', 'GetTVCameraSets' }
-- Only located and described, never called here.
local SETTERS = { 'SetCurrentReplayTimeToSeconds', 'SetCurrentReplayPausedState', 'SetTimeMultiplier', 'SetFreeCamera',
  'ToggleFreeCameraLock', 'SetHUDVisibility', 'acc_ReplaySetCurrentTime', 'acc_focusCar', 'SetViewTargetWithBlend',
  'K2_SetActorLocationAndRotation', 'SetFieldOfView', 'FOV' }

local owners                  -- filled by the 'functions' step
local cache = {}

local function controller()
  if not R.valid(cache.pc) then
    cache.pc = nil
    for _, pc in ipairs(R.all('PlayerController')) do
      if R.valid(pc.PlayerCameraManager) then cache.pc = pc; break end
    end
  end
  return assert(cache.pc, 'no PlayerController with a camera manager')
end

local function camera()
  local pc = controller()
  local pcm = pc.PlayerCameraManager
  return { loc = R.vec(pcm:GetCameraLocation()), rot = R.rot(pcm:GetCameraRotation()), fov = pcm:GetFOVAngle() }
end

---Calls one of GETTERS on the first class that owns it. Returns ok, raw value, where.
local function game(name)
  for _, cls in ipairs((owners or {})[name] or {}) do
    local obj, kind = R.instance(cls)
    if obj then
      local ok, v = R.get(obj, name, controller():GetWorld())
      return ok, v, (R.name(cls) or '?') .. ' (' .. kind .. ')'
    end
  end
  return false, 'owner not found', nil
end

local function cars(limit)
  local out = {}
  for _, c in ipairs(R.all('CarAvatar')) do
    if #out >= limit then break end
    out[#out + 1] = { name = R.fullName(c), loc = R.vec(c:K2_GetActorLocation()), rot = R.rot(c:K2_GetActorRotation()),
      vel = R.vec(c:GetVelocity()) }
  end
  return out
end

local STEPS = {
  { 'engine', function ()
    return { unreal = UnrealVersion.GetMajor() .. '.' .. UnrealVersion.GetMinor(), ue4ss = { UE4SS.GetVersion() }, lua = _VERSION,
      engine_tick = EngineTickAvailable, process_event = ProcessEventAvailable }
  end },
  { 'classes', function ()
    local out = {}
    local pc = controller()
    for key, obj in pairs({ controller = pc, camera_manager = pc.PlayerCameraManager }) do
      local list = {}
      for _, c in ipairs(R.chain(obj:GetClass())) do
        local n = R.fullName(c) or ''
        list[#list + 1] = n
        if not n:find('/Script/Engine', 1, true) and not n:find('/Script/CoreUObject', 1, true) then
          log.write('classes', 'CLASS', R.describe(c))
        end
      end
      out[key] = { object = R.fullName(obj), chain = list }
    end
    return out
  end },
  { 'camera', function ()
    local pc = controller()
    local out = camera()
    out.view_target = R.plain(pc:GetViewTarget())
    return out
  end },
  { 'functions', function ()
    local names = {}
    for _, n in ipairs(GETTERS) do names[#names + 1] = n end
    for _, n in ipairs(SETTERS) do names[#names + 1] = n end
    owners = R.owners(names)
    local out = {}
    for n, list in pairs(owners) do
      out[n] = {}
      for i, c in ipairs(list) do
        out[n][i] = R.fullName(c)
        c:ForEachFunction(function (f)
          if R.name(f) == n then out[n][i] = out[n][i] .. ' (' .. table.concat(R.params(f), ', ') .. ')'; return true end
        end)
      end
    end
    return out
  end },
  { 'freecam', function ()
    local out = {}
    for _, n in ipairs({ 'GetFreeCamera', 'isCurrentF7Camera', 'GetMainCameraMode', 'GetCurrentCameraType', 'GetCurrentCameraFOV',
      'GetCurrentCameraFOVH', 'GetFocusedCar' }) do
      local ok, v, where = game(n)
      out[n] = { ok = ok, value = R.plain(v), owner = where }
      if n == 'GetFreeCamera' and ok and R.valid(v) then
        local a = v:GetOwner()
        for _, c in ipairs(R.chain(a:GetClass())) do
          local n = R.fullName(c) or ''
          if not n:find('/Script/CoreUObject', 1, true) and not n:find('/Script/Engine', 1, true) then log.write('freecam', 'CLASS', R.describe(c)) end
        end
        out.actor = R.fullName(a)
        out.location = R.vec(a:K2_GetActorLocation())
        out.rotation = R.rot(a:K2_GetActorRotation())
        out.component_location = R.vec(v:K2_GetComponentLocation())
      end
    end
    return out
  end },
  { 'cars', function ()
    local list = R.all('CarAvatar')
    if list[1] then
      for _, c in ipairs(R.chain(list[1]:GetClass())) do
        local n = R.fullName(c) or ''
        if not n:find('/Script/Engine', 1, true) and not n:find('/Script/CoreUObject', 1, true) then
          log.write('cars', 'CLASS', R.describe(c))
        end
      end
    end
    return { count = #list, cars = cars(100) }
  end },
  { 'replay', function ()
    local out = {}
    for _, n in ipairs({ 'isInReplay', 'isInReplayHUD', 'GetReplayManager', 'GetCurrentReplayCurrentTimeInSeconds',
      'GetCurrentReplayTotalTimeInSeconds', 'GetStartReplayTimeInSeconds' }) do
      local ok, v, where = game(n)
      out[n] = { ok = ok, value = R.plain(v), owner = where }
      if n == 'GetReplayManager' and ok and R.valid(v) then log.write('replay', 'CLASS', R.describe(v:GetClass())) end
    end
    return out
  end },
}

-- ---- per-frame sample: camera, one car and replay time, kept in memory and written at the end
local sample
local function startSample()
  local list = R.all('CarAvatar')
  sample = { t0 = os.clock(), rows = {}, car = list[1] }
  -- resolve the replay clock once: looking it up every frame would be slow
  for _, cls in ipairs((owners or {}).GetCurrentReplayCurrentTimeInSeconds or {}) do
    local obj = R.instance(cls)
    local world = controller():GetWorld()
    local ok = obj and R.get(obj, 'GetCurrentReplayCurrentTimeInSeconds', world)
    if ok then
      local arg = #R.params(R.findFunction(obj, 'GetCurrentReplayCurrentTimeInSeconds')) == 1 and world or nil
      sample.clock = function ()
        if arg then return obj:GetCurrentReplayCurrentTimeInSeconds(arg) end
        return obj:GetCurrentReplayCurrentTimeInSeconds()
      end
      break
    end
  end
  log.write('frames', 'BEGIN', { seconds = SECONDS, replay_clock = sample.clock ~= nil, car = R.plain(sample.car) })
end

local function tickSample()
  local ok, err = pcall(function ()
    local c = camera()
    local row = { t = os.clock() - sample.t0, loc = c.loc, rot = c.rot, fov = c.fov }
    if R.valid(sample.car) then row.car = R.vec(sample.car:K2_GetActorLocation()) end
    if sample.clock then row.replay = sample.clock() end
    sample.rows[#sample.rows + 1] = row
  end)
  if ok and os.clock() - sample.t0 < SECONDS then return end
  for _, row in ipairs(sample.rows) do log.write('frames', 'ROW', row) end
  log.write('frames', ok and 'OK' or 'ERROR', ok and { rows = #sample.rows } or tostring(err))
  sample = nil
end

-- ---- loop: one step per frame, so a hitch or crash belongs to one step
local queue, frame = {}, 0
local function tick()
  if sample then return tickSample() end
  local step = table.remove(queue, 1)
  if step then
    if step[1] == 'frames' then log.step('frames setup', startSample) else log.step(step[1], step[2]) end
    return
  end
  frame = frame + 1
  if frame % 30 ~= 0 then return end
  local f = io.open(GO, 'r')
  if not f then return end
  local want = (f:read('*a') or ''):match('[%w_]+') or 'all'
  f:close()
  os.remove(GO)
  for _, s in ipairs(STEPS) do
    -- 'frames' needs the function owners, so 'functions' always comes with it
    if want == 'all' or want == s[1] or (s[1] == 'functions' and (want == 'frames' or want == 'replay' or want == 'freecam')) then
      queue[#queue + 1] = s
    end
  end
  if want == 'all' or want == 'frames' then queue[#queue + 1] = { 'frames' } end
  log.write('trigger', 'OK', { want = want, steps = #queue })
end

log.write('load', 'OK', { version = config.VERSION, trigger = GO })
if EngineTickAvailable then LoopInGameThreadAfterFrames(1, tick)
else
  log.write('load', 'WARN', 'no EngineTick hook: running on a 16 ms timer, not once per frame')
  LoopInGameThreadWithDelay(16, tick)
end
