-- ACCDirector: runs our shots in ACC. OFF by default (mods.txt). Offline replays only, camera only.
-- Needs a loaded replay and ACC's free camera (press F7). It moves the free camera's CineCameraComponent: ACC puts the
-- actor that holds it back on the car every frame, but leaves the component where we set it (measured 2026-12-27).
local config = require('accdir.config')
local R = require('accdir.reflect')
local compat = require('accdir.ac_compat')
local director = require('accdir.director')
local replay = require('src/replay')
local fineClock = require('accdir.fine_clock')
local engine = require('accdir.engine')
local telemetry = require('accdir.telemetry')
local json = require('accdir.json')
local U = require('accdir.ue_math')
local log = require('accdir.log')('director')

local ASPECT = 2560 / 1600
local found, owners, pc, cam, clock, original, timer, worldDelta, stepDt
local lead, engineNow, late = 0, nil, nil
local loose = nil                      -- camera taken off its parent's movement
local fixed = nil                      -- frame_rate
local trace, asked = nil, nil          -- per-frame record of a shot_run, for the follow check
local actors = {}

local function getter(name)
  for _, cls in ipairs(owners[name]) do
    local obj = R.instance(cls)
    local ok, v = R.get(obj, name, pc:GetWorld())
    if ok then return function () local _, x = R.get(obj, name, pc:GetWorld()); return x end, v end
  end
end

---A setter with one value (and maybe a world context), else nil: a wrong argument list can crash the game.
local function setter(name)
  for _, cls in ipairs(owners[name]) do
    local obj = R.instance(cls)
    local fn = obj and R.findFunction(obj, name)
    if fn then
      local at, values, p = nil, 0, R.params(fn)
      for i, n in ipairs(p) do if n:lower():find('worldcontext', 1, true) then at = i else values = values + 1 end end
      log.write('setter', values == 1 and 'OK' or 'REFUSED', { name = name, params = table.concat(p, ', ') })
      if values == 1 then
        return function (v)
          if at == 1 then obj[name](obj, pc:GetWorld(), v)
          elseif at == 2 then obj[name](obj, v, pc:GetWorld())
          else obj[name](obj, v) end
        end
      end
    end
  end
end

---Moving the free camera shows nothing unless ACC is looking through it.
local function usable() return R.valid(pc) and R.valid(cam) and pc:isCurrentF7Camera() == true end

local function connect()
  if R.valid(pc) and R.valid(cam) then return true end
  pc = nil
  for _, c in ipairs(R.all('PlayerController')) do if R.valid(c.PlayerCameraManager) then pc = c; break end end
  if not pc then return false end
  -- looked up again until it worked: at the main menu the replay functions have no owner yet
  owners = found and owners or R.owners({ 'GetFreeCamera', 'GetCurrentReplayCurrentTimeInSeconds', 'GetCurrentReplayTotalTimeInSeconds',
    'SetCurrentReplayTimeToSeconds', 'SetCurrentReplayPausedState' })
  local _, total = getter('GetCurrentReplayTotalTimeInSeconds')
  if type(total) ~= 'number' or total <= 0 then return false end        -- only with a replay loaded
  local free
  _, free = getter('GetFreeCamera')
  if not R.valid(free) then return false end
  found = true
  cam, clock, loose = free, nil, nil
  local read = getter('GetCurrentReplayCurrentTimeInSeconds')
  local seek, pause = setter('SetCurrentReplayTimeToSeconds'), setter('SetCurrentReplayPausedState')
  clock = read and seek and pause and fineClock.new({ read = read, seek = seek, pause = pause }, total) or nil
  replay.backend = clock
  -- Stable numbering: by full name. Not ACC's own car index until the probe shows where that is.
  actors = R.all('CarAvatar')
  table.sort(actors, function (a, b) return R.fullName(a) < R.fullName(b) end)
  compat.cars = {}
  local world = function () return pc:GetWorld() end
  local why, trace_
  timer, why = engine.timer(world)
  log.write('timer', timer and 'OK' or 'REFUSED', why)
  worldDelta = engine.lastDelta(world)
  trace_, why = engine.tracer(world)
  log.write('tracer', trace_ and 'OK' or 'REFUSED', why)
  -- metres in director space; cars never count as a wall
  compat.raycast = trace_ and function (from, dir, len)
    local d = trace_(U.posToUE(from), U.posToUE(from + dir * len), actors)
    return d and d / 100 or -1
  end or nil
  log.write('connect', 'OK', { cars = #actors, clock = clock ~= nil, replay_control = replay.backend ~= nil, seconds = total })
  return true
end

local D, box
D = director.new({
  event = function (kind, data) box:send({ type = 'event', kind = kind, data = data }) end,
  cars = function (dt)
    for i, a in ipairs(actors) do
      if R.valid(a) then compat.updateCar(i - 1, a:K2_GetActorLocation(), a:K2_GetActorRotation(), dt, dt > 0 and lead or 0, stepDt)
      else compat.cars[i - 1] = nil end
    end
  end,
  aspect = ASPECT,
  pose = function ()
    local m = pc.PlayerCameraManager
    return m:GetCameraLocation(), m:GetCameraRotation(), m:GetFOVAngle()
  end,
  apply = function (loc, rot, hfov)
    if not original then
      local l, r = R.vec(cam:K2_GetComponentLocation()), R.rot(cam:K2_GetComponentRotation())
      original = { { X = l[1], Y = l[2], Z = l[3] }, { Pitch = r[1], Yaw = r[2], Roll = r[3] }, cam.FieldOfView }
    end
    -- ACC keeps moving the actor this camera hangs on, AFTER we have placed the camera: up to 2 m of jumps in the picture
    -- (measured 27 Dec 2026). Absolute = the camera no longer takes part in its parent's movement.
    if not loose then cam:SetAbsolute(true, true, true); loose = true end
    cam:K2_SetWorldLocationAndRotation(loc, rot, false, {}, true)
    cam:SetFieldOfView(hfov)
    asked = loc
  end,
  release = function ()
    if original and R.valid(cam) then
      cam:K2_SetWorldLocationAndRotation(original[1], original[2], false, {}, true)
      cam:SetFieldOfView(original[3])
    end
    if loose and R.valid(cam) then cam:SetAbsolute(false, false, false) end
    original, asked, loose = nil, nil, nil
  end,
  names = function ()
    local out = {}
    for i, a in ipairs(actors) do out[i - 1] = R.name(a) end
    return out
  end,
})

-- Even frame lengths: Unreal then moves everything by exactly 1/fps per frame, so camera and cars can't drift apart after a
-- hiccup. The replay still plays at 1x. frame_rate {fps = 60} on, frame_rate {} off (the old values come back).
local oldRate
function D.handlers.frame_rate(p)
  local e = R.all('GameEngine')[1]
  if not e then error('engine object not found', 0) end
  if not oldRate then oldRate = { e.bUseFixedFrameRate, e.FixedFrameRate, e.bSmoothFrameRate } end
  if p.fps then
    e.FixedFrameRate = p.fps; e.bUseFixedFrameRate = true; e.bSmoothFrameRate = false; fixed = p.fps
  else e.bUseFixedFrameRate, e.FixedFrameRate, e.bSmoothFrameRate = oldRate[1], oldRate[2], oldRate[3]; fixed = nil end
  return { fixed = e.bUseFixedFrameRate, fps = e.FixedFrameRate, was = tostring(oldRate[1]) .. ' ' .. tostring(oldRate[2]) }
end

-- Race scan: every car's place on every frame, one line per frame, to find where the replay itself runs cleanly.
-- speed > 1 plays faster (scan only, never for filming). scan {name, speed} starts, scan {} stops.
local scan
function D.handlers.scan(p)
  local lib = StaticFindObject('/Script/Engine.Default__GameplayStatics')
  if scan then scan.f:close(); local n = scan.n; scan = nil; lib:SetGlobalTimeDilation(pc:GetWorld(), 1.0); return { rows = n } end
  if not (p.name and tostring(p.name):match('^[%w_%-]+$')) then error('scan needs a name', 0) end
  scan = { f = assert(io.open(config.LOGS .. '/' .. p.name .. '.txt', 'w')), n = 0, T = 0 }
  lib:SetGlobalTimeDilation(pc:GetWorld(), p.speed or 1.0)
  return { file = p.name }
end
local function scanFrame()
  local o = { string.format('%d %.6f', clock.whole(), stepDt or 0) }
  for i, a in ipairs(actors) do local l = a:K2_GetActorLocation(); o[i + 1] = string.format('%.1f %.1f', l.X, l.Y) end
  scan.f:write(table.concat(o, ' '), '\n'); scan.n = scan.n + 1
end

-- Telemetry of all cars while the replay plays: telemetry_start {name}, play, telemetry_stop. Files go to logs/.
local tele
function D.handlers.telemetry_start(p)
  if tele then error('telemetry is already running', 0) end
  if not (clock and actors and actors[1]) then error('no replay loaded', 0) end
  local name = tostring(p.name or 'telemetry')
  if not name:match('^[%w_%-]+$') then error('name: letters, digits, _ and - only', 0) end
  local ids = json.array()
  for i, a in ipairs(actors) do ids[i] = { car = i - 1, actor = R.name(a) } end
  tele = telemetry.new(actors, config.LOGS .. '/' .. name .. '.csv')
  tele.cars, tele.ticks = ids, clock.ticks
  return { file = tele.path, cars = #actors, refused = tele.refused }
end
function D.handlers.telemetry_stop()
  if not tele then error('telemetry is not running', 0) end
  local t = tele
  tele = nil
  local out = t.stop()
  out.cars = t.cars
  local f = assert(io.open(out.file:gsub('%.csv$', '.json'), 'w'))
  f:write(json.encode(out))
  f:close()
  return { file = out.file, rows = out.rows, refused = out.refused, failed = out.failed }
end

box = require('accdir.mailbox').open(config.IPC, 'ai_director_acc', config.VERSION, config.PROTOCOL)
local dispatch = box:dispatcher(D.handlers)
local lastReal, stateAt, tryAt, fineNow = os.clock(), 0, 0, nil

---What the last drawn frame showed: camera asked and shown, and where the followed car really was.
local function record(dt)
  local i = D.runningCar()
  if i and replay.isLive() and replay.phase() == 'run' and asked and R.valid(actors[i + 1]) then
    trace = trace or {}
    local s, a, y = pc.PlayerCameraManager:GetCameraLocation(), actors[i + 1]:K2_GetActorLocation(), actors[i + 1]:K2_GetActorRotation()
    local near = json.array()
    for k, c in ipairs(actors) do
      if R.valid(c) then
        local p = c:K2_GetActorLocation()
        if (p.X - s.X) ^ 2 + (p.Y - s.Y) ^ 2 < 2.5e8 then
          local w = c:K2_GetActorRotation(); near[#near + 1] = { k - 1, p.X, p.Y, p.Z, w.Pitch, w.Yaw, w.Roll }
        end
      end
    end
    local sr = pc.PlayerCameraManager:GetCameraRotation()
    trace[#trace + 1] = { near = near, rot = R.rot(sr), n = #trace, t = clock.time(), dt = dt, wdt = stepDt, lead = lead, cam = { asked.X, asked.Y, asked.Z }, shown = R.vec(s), car = R.vec(a), yaw = y.Yaw }
  elseif trace and not i then
    local f = io.open(config.LOGS .. '/frames_last.jsonl', 'w')      -- one line per drawn frame; tools/film_glide.py keeps it with the take
    if f then for _, r in ipairs(trace) do f:write(json.encode(r), '\n') end; f:close() end
    log.write('trace', 'OK', { frames = #trace, worst_tick_error_ms = clock and clock.worst_tick_error * 1000, ticks = clock and clock.ticks })
    trace = nil
  end
end

local function tick()
  local now = os.clock()
  if timer and R.valid(pc) then
    now = timer()
    if not fineNow then lastReal, stateAt, tryAt, fineNow = now, 0, 0, true end      -- another zero point
  elseif fineNow then lastReal, stateAt, tryAt, fineNow, timer = now, 0, 0, nil, nil end
  local realDt = now - lastReal
  lastReal = now
  -- How far the cars will move in this frame. Our clock is read a moment after Unreal's; Unreal tells the exact length of
  -- the frame before, so only this one reading can be off, not two.
  stepDt = worldDelta and R.valid(pc) and worldDelta() or nil
  lead = realDt
  if stepDt and stepDt > 0 and realDt < 0.2 then
    engineNow = (engineNow or now - realDt - stepDt) + stepDt        -- when the frame before began, in Unreal's time
    local behind = now - realDt - engineNow
    late = late and late + math.max(-0.0002, math.min(0.0002, behind - late)) or behind
    if math.abs(behind - late) > 0.02 then engineNow, late = nil, nil
    else lead = math.max(0, now - engineNow - late) end
  else engineNow, late = nil, nil end
  local ready = usable()
  if not ready then
    replay.backend = nil
    pc, cam, clock, compat.raycast = nil, nil, nil, nil           -- connect() finds them again
    if D.held() then original = nil; D.lost() end     -- the level is gone: nothing to restore
    if tele then pcall(D.handlers.telemetry_stop) end        -- keep what was logged
    if now >= tryAt then tryAt = now + 2; ready = connect() and usable() end
  end
  if ready then
    -- Before tick: the cars still show the frame before. Only after ACC's clock has turned over once is our time exact.
    if tele and clock and clock.ticks > tele.ticks then tele.sample(clock.time()) end
    if clock then clock.tick(fixed and stepDt or realDt) end
    if scan and clock then scanFrame() end
    record(realDt)
    replay.stepDt, replay.nextDt = stepDt, fixed and 1 / fixed or lead
    box:poll(dispatch)
    D.frame(realDt)
  else
    box:poll(function (msg) box:send({ type = 'result', id = msg.id, cmd = msg.cmd, ok = false,
      error = 'not ready: load an offline replay and press F7' }) end)
  end
  if now >= stateAt and not D.runningCar() then      -- writing the file costs 1.5 ms: never during a shot
    stateAt = now + 0.5
    local s = D.handlers.get_state()
    s.ready = ready
    box:send({ type = 'state', data = s })
  end
end

-- Only the newest copy may run. A reload through ACCDev starts a second one in another Lua state; the first went on writing
-- its state file twice a second, 1.4 ms just before our clock was read: camera jumps of up to 17 cm at 250 km/h (27 Dec 2026).
local SHARED, stopped = 'ACCDirectorSession', false
local function newest()
  if not (ModRef and ModRef.GetSharedVariable) then return true end
  local ok, v = pcall(function () return ModRef:GetSharedVariable(SHARED) end)
  return not ok or v == nil or v == box.sid
end
if ModRef and ModRef.SetSharedVariable then
  local ok, err = pcall(function () ModRef:SetSharedVariable(SHARED, box.sid) end)
  if not ok then log.write('shared', 'ERROR', tostring(err)) end
end

local failures = 0
if EngineTickAvailable then
  LoopInGameThreadAfterFrames(1, function ()
    if stopped or failures > 20 then return end        -- stop, do not fill the disk with the same error
    if not newest() then stopped = true; log.write('stopped', 'OK', 'a newer copy took over'); return end
    local ok, err = pcall(tick)
    if not ok then failures = failures + 1; log.write('tick', 'ERROR', tostring(err)) end
  end)
  log.write('load', 'OK')
else log.write('load', 'ERROR', 'no EngineTick hook: not started') end
