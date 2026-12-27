-- Director: holds the active shot, routes bridge commands, and runs the per-frame loop.
-- The LLM only ever sends high-level intent (shot type + params); all per-frame math happens here.

local config = require('src/config')
local rig = require('src/camera_rig')
local bridge = require('src/bridge')
local replay = require('src/replay')
local checks = require('src/checks')
local paramsLib = require('src/params')
local takes = require('src/takes')
local fx = require('src/fx')
local transition = require('src/transition')
local presets = require('src/presets')
local hold = require('src/hold')

local SHOTS = {
  fpv_chase = require('src/shots/fpv_chase'),
  trackside = require('src/shots/trackside'),
  mount = require('src/shots/mount'),
  -- DroneCamPro-derived library (docs/SHOTS.md)
  drone_follow = require('src/shots/drone_follow'),
  orbit = require('src/shots/orbit'),
  tripod = require('src/shots/tripod'),
  keyframe_path = require('src/shots/keyframe_path'),
  take_playback = require('src/shots/take_playback'),
  -- cameras that react to the drive
  dynamic_chase = require('src/shots/dynamic_chase'),
  driver_head = require('src/shots/driver_head'),
  -- F1 (2025) study (docs/F1_STUDY.md): two new cameras plus named presets built on the library
  swish_pan = require('src/shots/swish_pan'),
  pass_cam = require('src/shots/pass_cam'),
  f1_study = require('src/shots/f1_study'),
}
SHOTS.take_playback.replay = replay

local TRANSITIONS = { blend = true, cut = true, dip_black = true, dip_white = true }
local pendingShot = nil

local M = {}

local active = nil       -- running shot instance
local activeType = nil
local activeParams = nil
local lastShotError = nil
local stateTimer = 0

local run = nil          -- shot_run job
local dump = nil         -- telemetry_dump job
local diag = nil         -- sim.dt sampler

local function shotNames()
  local names = {}
  for k in pairs(SHOTS) do names[#names + 1] = k end
  table.sort(names)
  return names
end

local function simInfo()
  local sim = ac.getSim()
  return {
    is_replay = sim.isReplayActive,
    is_paused = sim.isPaused,
    focused_car = sim.focusedCar,
    cars_count = sim.carsCount,
    camera_mode = sim.cameraMode,
    replay_playback_rate = sim.replayPlaybackRate,
    replay_frame = sim.replayCurrentFrame,
    replay_frames = sim.replayFrames,
    replay_frame_ms = sim.replayFrameMs,
    sim_dt = sim.dt,
    driving = replay.isDriving(),
    drive_phase = replay.phase(),
    drive_t = replay.time(),
  }
end

function M.state()
  return {
    version = config.VERSION,
    camera_held = rig.isHeld(),
    camera_share = rig.share(),
    camera_error = rig.lastError(),
    shot = active and active.status() or nil,
    shot_error = lastShotError,
    pending_shot = pendingShot,
    available_shots = shotNames(),
    recording_take = takes.isRecording(),
    fx = fx.state(),
    camera_hold = hold.active(),
    sim = simInfo(),
    run = run and { id = run.id, phase = replay.phase() } or nil,
    dump = dump and { f = dump.f, to = dump.to } or nil,
  }
end

local function event(kind, data)
  bridge.send({ type = 'event', kind = kind, data = data })
end

-- ---------------------------------------------------------------- commands

local handlers = {}

function handlers.ping()
  return { pong = true, version = config.VERSION, protocol = config.PROTOCOL }
end

function handlers.get_state()
  return M.state()
end

function handlers.list_cars()
  local sim = ac.getSim()
  local cars = {}
  for i = 0, sim.carsCount - 1 do
    local car = ac.getCar(i)
    if car then
      cars[#cars + 1] = {
        index = i,
        driver = ac.getDriverName(i),
        model = ac.getCarName(i),
        skin = ac.getCarSkinID and ac.getCarSkinID(i) or nil,
        speed_kmh = car.speedKmh,
        focused = sim.focusedCar == i,
      }
    end
  end
  return { cars = cars }
end

function handlers.get_shot_defaults(params)
  local shotType = params and params.shot_type
  if shotType == 'preset' then return presets.list() end
  local shot = SHOTS[shotType or '']
  if not shot then error('unknown shot_type: ' .. tostring(shotType)) end
  if shot.describe then return shot.describe(params) end
  return { shot_type = shotType, defaults = shot.defaults, schema = shot.schema and paramsLib.describe(shot.schema) or nil }
end

local function beginShot(shot, shotType, merged, blendIn)
  local startPos = nil
  if blendIn ~= 0 then
    if active and rig.isHeld() then
      local pose = active.lastPose
      startPos = pose and pose.position or nil
    end
    if startPos == nil then startPos = rig.originalPose() end
  end

  -- Build the shot before grabbing the camera, so a bad shot (e.g. unknown take) never leaves it held.
  local instance = shot.new(merged, startPos)
  local ok, grabErr = rig.acquire(blendIn or 0.6)
  if not ok then error('could not grab camera: ' .. tostring(grabErr)) end

  hold.clear()
  active = instance
  activeType, activeParams = shotType, merged
  lastShotError = nil
  return active.status()
end

---Start (or restart) a shot.
---@param transitionKind string|nil @blend (default) | cut | dip_black | dip_white
function M.startShot(shotType, shotParams, blendIn, transitionKind, transitionTime)
  local shot = SHOTS[shotType or '']
  if not shot then error('unknown shot_type: ' .. tostring(shotType) .. ' (available: ' .. table.concat(shotNames(), ', ') .. ')') end
  local merged, err = shot.mergeParams(shot.defaults, shotParams)
  if not merged then error(err) end
  transitionKind = transitionKind or 'blend'
  if not TRANSITIONS[transitionKind] then error('transition must be blend, cut, dip_black or dip_white') end
  if transitionKind == 'cut' then return beginShot(shot, shotType, merged, 0) end
  if transitionKind == 'blend' then return beginShot(shot, shotType, merged, blendIn) end
  -- Dip: fade out, swap the shot on the solid frame with a hard cut, fade back in (real time).
  pendingShot = shotType
  transition.begin(transitionKind, transitionTime or 0.6, function ()
    pendingShot = nil
    local ok, e = pcall(beginShot, shot, shotType, merged, 0)
    if not ok then lastShotError = tostring(e) end
  end)
  return { pending = true, shot_type = shotType, transition = transitionKind }
end

function handlers.set_camera_shot(params)
  params = params or {}
  local shotType, shotParams = presets.resolve(params)
  return M.startShot(shotType, shotParams, params.blend_in, params.transition, params.transition_time)
end

function handlers.update_shot_params(params)
  if not active then error('no active shot') end
  local shot = SHOTS[activeType]
  local merged, err = shot.mergeParams(activeParams, params and params.params)
  if not merged then error(err) end
  activeParams = merged
  active.setParams(merged)
  return active.status()
end

---Freeze the camera in the world or relative to a car while the shot runs on; hold = false eases back into it.
function handlers.hold_camera(params)
  if not active or not active.lastPose then error('no active shot') end
  if params.hold == false then hold.stop(params.blend) else
    hold.start(active.lastPoseHeld or active.lastPose, params.mode, params.car or (activeParams.car or -1) >= 0 and activeParams.car or ac.getSim().focusedCar)
  end
  return { hold = hold.active() }
end

-- ---- presets
function handlers.list_presets() return presets.list() end
function handlers.save_preset(params)
  if params.shot_type == nil then
    if not active then error('no active shot: give shot_type and params') end
    return presets.save(params.name, activeType, activeParams, params.overwrite == true)
  end
  local shot = SHOTS[params.shot_type]
  if not shot then error('unknown shot_type: ' .. tostring(params.shot_type)) end
  local merged, err = shot.mergeParams(shot.defaults, params.params)
  if not merged then error(err) end
  return presets.save(params.name, params.shot_type, params.params or {}, params.overwrite == true)
end

function M.releaseCamera(blendOut)
  hold.clear()
  active, activeType, activeParams = nil, nil, nil
  rig.release(blendOut or 0.6)
end

function handlers.release_camera(params)
  M.releaseCamera(params and params.blend_out)
  return { released = true }
end

-- ---- replay control (Phase 2 piece)

function handlers.replay_info()
  return { length_s = replay.length(), time_s = replay.currentTime(), sim = simInfo() }
end

function handlers.replay_seek(params)
  replay.stop()
  ac.tryToPause(true)
  replay.place(params.t or 0)
  return { t = params.t }
end

function handlers.replay_drive(params)
  replay.drive(params, function () event('drive_done', { t = replay.time() }) end)
  return { driving = true }
end

function handlers.replay_stop()
  replay.stop()
  return { stopped = true }
end

function handlers.pause(params)
  return { ok = ac.tryToPause(params.paused ~= false) }
end

function handlers.focus(params)
  local kind = params.transition or 'cut'
  if kind == 'dip_black' or kind == 'dip_white' then
    if type(params.car) ~= 'number' then error('focus needs car') end
    transition.begin(kind, params.transition_time or 0.6, function () ac.focusCar(params.car) end)
    return { pending = true, car = params.car }
  end
  return { ok = ac.focusCar(params.car) }
end

-- ---- takes (record a camera move relative to a car, replay it on any car) + fx

function handlers.record_take(params)
  return takes.startRecording(params.name, params.car, params.target, params.max_seconds)
end
function handlers.stop_take() return takes.stopRecording() end
function handlers.list_takes() return takes.list() end
function handlers.import_dronecampro(params) return takes.importDcp(params.slot) end
function handlers.set_camera_fx(params) return fx.configure(params) end

function handlers.apps_hidden(params)
  ac.setAppsHidden(params.hidden ~= false)
  return { hidden = params.hidden ~= false }
end

function handlers.set_ac_camera(params)
  M.releaseCamera(0)
  rig.disposeNow()
  return { ok = ac.setCurrentCamera(params.mode) }
end

function handlers.screenshot(params)
  ac.makeScreenshot(params.path, ac.ScreenshotFormat.PNG, function (err)
    event('screenshot', { path = params.path, err = err })
  end)
  return { requested = params.path }
end

---sim.dt sampler for Phase 1 verification: records sim.dt / replay rate / pause for `seconds` of wall time.
function handlers.diag_dt(params)
  diag = { left = params.seconds or 5, rows = {} }
  return { sampling = true }
end

---Steps through the replay frame by frame and streams every car's state.
function handlers.telemetry_dump(params)
  replay.stop()
  ac.tryToPause(true)
  local fms = ac.getSim().replayFrameMs
  dump = { f = params.from or 0, to = params.to or (ac.getSim().replayFrames - 2), step = params.step or 4,
    batch = {}, waiting = false, fms = fms }
  replay.place(dump.f * fms / 1000)
  dump.waiting = true
  return { started = true, from = dump.f, to = dump.to, step = dump.step }
end

local function sampleCars()
  local sim = ac.getSim()
  local rows = {}
  for i = 0, sim.carsCount - 1 do
    local c = ac.getCar(i)
    if c then
      rows[#rows + 1] = {
        math.floor(c.position.x * 100) / 100, math.floor(c.position.y * 100) / 100, math.floor(c.position.z * 100) / 100,
        math.floor(c.speedKmh * 10) / 10, math.floor(c.splinePosition * 100000) / 100000, c.lapCount, c.racePosition,
        math.floor(c.gas * 100) / 100, math.floor(c.brake * 100) / 100, c.gear, c.isInPitlane and 1 or 0,
        math.floor(c.look.x * 1000) / 1000, math.floor(c.look.z * 1000) / 1000, c.collidedWith or -1,
      }
    end
  end
  return rows
end

---One-call shot: camera + replay window (frame-locked) + QC gates, optional still at the end.
---params: {id, shot_type, params, car, t0, t1, keys, fps, hold, settle, marker, still_path, focus}
function handlers.shot_run(params)
  local car = params.car or 0
  if params.focus ~= false then ac.focusCar(car) end
  if params.desktop ~= nil then ac.setCurrentDesktop(params.desktop) end
  ac.setAppsHidden(params.overlay ~= true)
  local wantNames = params.names == true
  if ac.getSim().driverNamesShown ~= wantNames then ac.trySimKeyPressCommand('Driver Names') end
  if ac.getSim().idealLineShown then ac.trySimKeyPressCommand('Ideal Line') end
  local shotType, sp = presets.resolve(params)
  sp = sp or {}
  sp.car = car
  M.startShot(shotType, sp, 0)
  if active and active.setClock then active.setClock(function () return replay.time() - params.t0 end) end
  checks.reset(car)
  run = { id = params.id, car = car, mounted = SHOTS[shotType].mounted or (active and active.mounted) or false, timeline = {},
    marker = params.marker == true, still_path = params.still_path }
  M.marker = nil
  local done = function ()
    run.finished = true
    run.after = 0
  end
  if params.live then
    run.live = true
    replay.live({ t0 = params.t0, t1 = params.t1, fps = params.fps or 60, preroll = params.preroll or 1.5,
      settle = params.settle or 30 }, done)
  else
    replay.drive({ t0 = params.t0, t1 = params.t1, keys = params.keys, fps = params.fps or 60,
      hold = params.hold or 2, settle = params.settle or 90 }, done)
  end
  return { running = params.id }
end

-- dev: run a Lua snippet now (eval) or once per frame for N frames (eval_frames -> event 'eval_frames')
local evalJob = nil
function handlers.eval(params)
  if not config.DEV_EVAL then error('eval is disabled (config.DEV_EVAL = false)') end
  local fn, err = loadstring(params.code)
  if not fn then error(err) end
  return { result = fn() }
end
function handlers.eval_frames(params)
  if not config.DEV_EVAL then error('eval_frames is disabled (config.DEV_EVAL = false)') end
  local fn, err = loadstring(params.code)
  if not fn then error(err) end
  evalJob = { fn = fn(), n = params.frames or 5, k = 0, out = {} }
  return { started = true }
end
local function updateEval(realDt)
  if not evalJob then return end
  evalJob.k = evalJob.k + 1
  local ok, r = pcall(evalJob.fn, evalJob.k, realDt)
  evalJob.out[#evalJob.out + 1] = ok and r or ('ERR ' .. tostring(r))
  if evalJob.k >= evalJob.n then event('eval_frames', { out = evalJob.out }); evalJob = nil end
end

local function handleMessage(msg)
  if msg.type == 'hello_ack' then
    bridge.markConnected()
    return
  end
  local cmd = msg.cmd
  if cmd == nil then return end
  local handler = handlers[cmd]
  local reply = { type = 'result', id = msg.id, cmd = cmd }
  if not handler then
    reply.ok = false
    reply.error = 'unknown command: ' .. tostring(cmd)
  else
    local ok, result = pcall(handler, msg.params or {})
    reply.ok = ok
    if ok then reply.data = result else reply.error = tostring(result) end
  end
  bridge.send(reply)
end

-- ---------------------------------------------------------------- loop

function M.init()
  bridge.init(handleMessage)
end

local function updateDump()
  if not dump then return end
  local sim = ac.getSim()
  -- the frame placed last update is now applied: sample it, then place the next one
  dump.batch[#dump.batch + 1] = { f = sim.replayCurrentFrame, cars = sampleCars() }
  if #dump.batch >= 25 then
    event('telemetry', { rows = dump.batch })
    dump.batch = {}
  end
  dump.f = dump.f + dump.step
  if dump.f > dump.to then
    if #dump.batch > 0 then event('telemetry', { rows = dump.batch }) end
    event('telemetry_done', { to = dump.to })
    dump = nil
    return
  end
  replay.place(dump.f * dump.fms / 1000)
end

---@param realDt number
function M.update(realDt)
  bridge.update()
  updateDump()
  updateEval(realDt)
  transition.update(realDt)

  local sim = ac.getSim()
  if diag then
    diag.rows[#diag.rows + 1] = { realDt, sim.dt, sim.replayPlaybackRate, sim.isPaused and 1 or 0, sim.replayCurrentFrame }
    diag.left = diag.left - realDt
    if diag.left <= 0 then event('diag_dt', { rows = diag.rows }); diag = nil end
  end

  -- Shot dt: replay time when the app drives the replay (frame-locked), else AC's sim.dt (0 while paused).
  local simDt, newFrame
  if replay.isDriving() then
    simDt = replay.update(realDt)
    newFrame = replay.isNewFrame()
  else
    simDt = sim.isPaused and 0 or (sim.dt or realDt)
    newFrame = not (run and run.finished)
  end

  if newFrame then takes.update(simDt) end

  if active then
    if newFrame then
      local ok, pose, err = pcall(active.update, simDt, realDt)
      if not ok then
        lastShotError = tostring(pose)
        ac.log('[ai_director] shot error: ' .. lastShotError)
        M.releaseCamera(0.3)
      elseif pose == nil then
        lastShotError = err
      else
        active.lastPose = pose
        active.lastPoseHeld = hold.apply(pose, simDt)
        active.lastPoseFx = fx.apply(active.lastPoseHeld, simDt)
        rig.apply(active.lastPoseFx)
        if run and replay.isDriving() then
          local k = replay.frameIndex()
          M.marker = (run.marker and k >= 0) and k or nil
          if run.live and k >= 0 and k % 15 == 0 and k ~= run.lastTick then
            run.lastTick = k
            event('live_tick', { k = k, t = replay.time(), f = sim.replayCurrentFrame })
          end
          M.markerPose = active.lastPoseFx or pose
          if k >= 0 then
            -- pose is logged too, so overlays (racing lines, labels) can be projected onto the recording in post
            local q = active.lastPoseFx or pose
            local u = q.up or vec3(0, 1, 0)
            run.timeline[#run.timeline + 1] = { k, math.floor(replay.time() * 100000) / 100000, q.position.x, q.position.y, q.position.z,
              q.look.x, q.look.y, q.look.z, u.x, u.y, u.z, q.fov or 60 }
            -- live recording: gates already ran frame-locked over this window; per-frame checks cost ~200 ms here
            if not run.live then checks.frame(replay.time(), active.lastPoseHeld.position, run.car, run.mounted) end
          end
        end
      end
    elseif active.lastPose then
      rig.apply(active.lastPoseFx or active.lastPose)
    end
  end

  if run and run.finished then
    run.after = run.after + 1
    if run.still_path and run.after == 4 then
      local path = run.still_path
      ac.makeScreenshot(path, ac.ScreenshotFormat.PNG, function (err) run.still_done = true; run.still_err = err end)
    end
    if run.after > 4 and (not run.still_path or run.still_done) then
      event('shot_done', { id = run.id, report = checks.report(), timeline = run.timeline, still = run.still_path, still_err = run.still_err })
      run = nil
      M.marker = nil
    end
  end

  rig.tick(realDt)

  stateTimer = stateTimer + realDt
  if stateTimer >= config.STATE_INTERVAL then
    stateTimer = 0
    bridge.send({ type = 'state', data = M.state() })
  end
end

function M.shutdown()
  rig.disposeNow()
  bridge.shutdown()
end

function M.drawOverlay() transition.draw() end

M.bridgeStatus = bridge.status
M.shotNames = shotNames
M.f1Presets = SHOTS.f1_study.names

return M
