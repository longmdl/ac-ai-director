-- ACCCamTest: step two, OFF by default (mods.txt). For 5 s it moves the camera every frame, reads it back, then puts
-- everything back. Camera only. Offline replays only: it refuses unless the game reports a loaded replay.
-- Trigger: acc/ipc/camtest.go holding one method name:
--   freecam      move the actor that holds ACC's own F7 camera (press F7 in the replay first)
--   freecomp     move the F7 camera component itself
--   cameraactor  switch the view to an existing CameraActor and move that
--   povcache     overwrite the camera manager's cached view
-- Log: acc/logs/camtest_*.jsonl
local config = require('accdir.config')
local R = require('accdir.reflect')
local log = require('accdir.log')('camtest')

local GO = config.IPC .. '/camtest.go'
local SECONDS, RISE_CM, YAW_DEG, FOV_DEG = 5, 500, 10, -10
local run

local function controller()
  for _, pc in ipairs(R.all('PlayerController')) do
    if R.valid(pc.PlayerCameraManager) then return pc end
  end
  error('no PlayerController with a camera manager')
end

local function gameGet(owners, name, world)
  for _, cls in ipairs(owners[name]) do
    local obj = R.instance(cls)
    if obj then
      local ok, v = R.get(obj, name, world)
      if ok then return v end
    end
  end
end

---A setter is only used when its parameters are the ones we expect.
local function signature(obj, name, count)
  local fn = R.findFunction(obj, name)
  if not fn then return false, name .. ' not found' end
  local p = R.params(fn)
  if #p ~= count then return false, name .. ' has unexpected parameters: ' .. table.concat(p, ', ') end
  return true
end

local function actorMover(actor)
  assert(signature(actor, 'K2_SetActorLocationAndRotation', 5))
  return function (l, r) actor:K2_SetActorLocationAndRotation(l, r, false, {}, true) end
end

local function fovSetter(actor, pc, known)
  local ok, comp = pcall(function () return known or actor and actor.CameraComponent end)
  if ok and R.valid(comp) and signature(comp, 'SetFieldOfView', 1) then
    local before = comp.FieldOfView
    return 'CameraComponent.SetFieldOfView', function (f) comp:SetFieldOfView(f) end, function () comp:SetFieldOfView(before) end
  end
  if signature(pc, 'FOV', 1) then
    return 'PlayerController.FOV', function (f) pc:FOV(f) end, function () pc:FOV(0) end    -- 0 unlocks the FOV
  end
  return 'none', function () end, function () end
end

local METHODS = {}
function METHODS.freecam(ctx)
  local comp = gameGet(ctx.owners, 'GetFreeCamera', ctx.world)       -- a CineCameraComponent (seen 2026-12-27)
  assert(R.valid(comp), 'GetFreeCamera returned nothing: press F7 in the replay first')
  ctx.comp = comp
  local actor = comp:GetOwner()
  local l, r = R.vec(actor:K2_GetActorLocation()), R.rot(actor:K2_GetActorRotation())
  ctx.move = actorMover(actor)
  ctx.restore = function () ctx.move({ X = l[1], Y = l[2], Z = l[3] }, { Pitch = r[1], Yaw = r[2], Roll = r[3] }) end
  return actor
end
function METHODS.freecomp(ctx)
  local comp = gameGet(ctx.owners, 'GetFreeCamera', ctx.world)
  assert(R.valid(comp), 'GetFreeCamera returned nothing: press F7 in the replay first')
  assert(signature(comp, 'K2_SetWorldLocationAndRotation', 5))
  ctx.comp = comp
  local l, r = R.vec(comp:K2_GetComponentLocation()), R.rot(comp:K2_GetComponentRotation())
  ctx.move = function (loc, rot) comp:K2_SetWorldLocationAndRotation(loc, rot, false, {}, true) end
  ctx.restore = function () ctx.move({ X = l[1], Y = l[2], Z = l[3] }, { Pitch = r[1], Yaw = r[2], Roll = r[3] }) end
  return comp:GetOwner()
end
function METHODS.cameraactor(ctx)
  local actor = R.all('CameraActor')[1]
  assert(actor, 'no CameraActor in this level')
  assert(signature(ctx.pc, 'SetViewTargetWithBlend', 5))
  local before = ctx.pc:GetViewTarget()
  local l, r = R.vec(actor:K2_GetActorLocation()), R.rot(actor:K2_GetActorRotation())
  ctx.move = actorMover(actor)
  ctx.restore = function ()
    if R.valid(before) then ctx.pc:SetViewTargetWithBlend(before, 0, 0, 0, false) end
    ctx.move({ X = l[1], Y = l[2], Z = l[3] }, { Pitch = r[1], Yaw = r[2], Roll = r[3] })
  end
  ctx.begin = function () ctx.pc:SetViewTargetWithBlend(actor, 0, 0, 0, false) end
  return actor
end
function METHODS.povcache(ctx)
  local pov = ctx.pcm.CameraCachePrivate.POV
  ctx.move = function (l, r)
    pov.Location.X, pov.Location.Y, pov.Location.Z = l.X, l.Y, l.Z
    pov.Rotation.Pitch, pov.Rotation.Yaw, pov.Rotation.Roll = r.Pitch, r.Yaw, r.Roll
  end
  ctx.restore = function () end          -- the game refills its own cache on the next frame
end

local function start(method)
  local setup = assert(METHODS[method], 'unknown method: ' .. tostring(method))
  local pc = controller()
  local ctx = { pc = pc, pcm = pc.PlayerCameraManager, world = pc:GetWorld(), method = method }
  ctx.owners = R.owners({ 'GetFreeCamera', 'GetCurrentReplayTotalTimeInSeconds' })
  local total = gameGet(ctx.owners, 'GetCurrentReplayTotalTimeInSeconds', ctx.world)
  assert(type(total) == 'number' and total > 0, 'refused: the game does not report a loaded replay')
  local l, r = ctx.pcm:GetCameraLocation(), ctx.pcm:GetCameraRotation()
  ctx.l, ctx.r, ctx.f = R.vec(l), R.rot(r), ctx.pcm:GetFOVAngle()
  local actor = setup(ctx)
  ctx.fovMethod, ctx.setFov, ctx.restoreFov = fovSetter(actor, pc, ctx.comp)
  if ctx.begin then ctx.begin() end
  ctx.t0, ctx.rows = os.clock(), {}
  run = ctx
  return { method = method, actor = R.plain(actor), fov_method = ctx.fovMethod, replay_seconds = total, from = ctx.l,
    f7 = select(2, R.get(pc, 'isCurrentF7Camera', ctx.world)), view_target = R.plain(pc:GetViewTarget()) }
end

---Dips: frames where the shown camera moved less than half as far as asked. Comparing steps, not speeds, keeps
---uneven frame times out of it. Steps under 0.05 cm (the soft start and end) are too small to judge.
local function steadiness(rows)
  local s = { dips = 0, dip_times = {}, judged = 0, worst_dt = 0 }
  local inDip = false
  for _, r in ipairs(rows) do
    s.worst_dt = math.max(s.worst_dt, r.dt or 0)
    if r.step_cm and r.asked_step_cm and r.asked_step_cm > 0.05 then
      local ratio = r.step_cm / r.asked_step_cm
      r.step_ratio = ratio
      s.judged = s.judged + 1
      s.min_ratio, s.max_ratio = math.min(s.min_ratio or ratio, ratio), math.max(s.max_ratio or ratio, ratio)
      if ratio < 0.5 and not inDip then s.dips = s.dips + 1; s.dip_times[s.dips] = r.t end
      inDip = ratio < 0.5
    end
  end
  if s.dips > 1 then s.dip_every_s = (s.dip_times[s.dips] - s.dip_times[1]) / (s.dips - 1) end
  return s
end

local function tickRun()
  local c = run
  local ok, err = pcall(function ()
    -- what we asked for last frame against what the camera manager shows now
    if c.asked then
      local l, r = c.pcm:GetCameraLocation(), c.pcm:GetCameraRotation()
      local a = c.asked
      local now, p, shown = os.clock(), c.prev, nil
      if p then shown = math.sqrt((l.X - p.X) ^ 2 + (l.Y - p.Y) ^ 2 + (l.Z - p.Z) ^ 2) end
      c.prev = { X = l.X, Y = l.Y, Z = l.Z, t = now }
      c.rows[#c.rows + 1] = { t = now - c.t0, dt = p and now - p.t or nil, step_cm = shown, asked_step_cm = a.step,
        speed_cm_s = p and now > p.t and shown / (now - p.t) or nil, err_cm = math.sqrt((l.X - a.X) ^ 2 + (l.Y - a.Y) ^ 2 + (l.Z - a.Z) ^ 2),
        err_yaw = (r.Yaw - a.yaw + 180) % 360 - 180, fov = c.pcm:GetFOVAngle(), asked_fov = a.fov }
    end
    local u = math.min(1, (os.clock() - c.t0) / SECONDS)
    u = u * u * (3 - 2 * u)
    local a = { X = c.l[1], Y = c.l[2], Z = c.l[3] + RISE_CM * u, yaw = c.r[2] + YAW_DEG * u, fov = c.f + FOV_DEG * u }
    c.move({ X = a.X, Y = a.Y, Z = a.Z }, { Pitch = c.r[1], Yaw = a.yaw, Roll = c.r[3] })
    c.setFov(a.fov)
    a.step = c.asked and math.abs(a.Z - c.asked.Z) or nil      -- the move is straight up
    c.asked = a
  end)
  if ok and os.clock() - c.t0 < SECONDS then return end
  run = nil
  local okR, errR = pcall(c.restore)
  local okF, errF = pcall(c.restoreFov)
  local worst, steady = 0, steadiness(c.rows)
  for _, row in ipairs(c.rows) do
    worst = math.max(worst, row.err_cm)
    log.write('move', 'ROW', row)
  end
  log.write('move', ok and 'OK' or 'ERROR', { error = not ok and tostring(err) or nil, frames = #c.rows, worst_err_cm = worst, steady = steady,
    restored = okR and okF, restore_error = (not okR and tostring(errR)) or (not okF and tostring(errF)) or nil })
end

local frame = 0
local function tick()
  if run then return tickRun() end
  frame = frame + 1
  if frame % 30 ~= 0 then return end
  local f = io.open(GO, 'r')
  if not f then return end
  local want = (f:read('*a') or ''):match('[%w_]+')
  f:close()
  os.remove(GO)
  log.step('start', function () return start(want) end)
end

if EngineTickAvailable then
  LoopInGameThreadAfterFrames(1, tick)
  log.write('load', 'OK', { trigger = GO })
else
  log.write('load', 'ERROR', 'no EngineTick hook, so the camera cannot be set every frame: not started')
end
