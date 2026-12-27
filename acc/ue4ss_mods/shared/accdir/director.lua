-- ACC director: the AC app's shot commands over Unreal.
-- `game` is supplied by the mod: { aspect, pose() -> loc, rot, hfov; apply(loc, rot, hfov); release(); names();
--   event(kind, data); cars(dt) refreshes the cars }
-- Not here yet, and refused as unknown: replay_drive, takes, fx, screenshot, focus.
local compat = require('accdir.ac_compat')
local config = require('accdir.config')
local U = require('accdir.ue_math')
local paramsLib = require('src/params')
local replay = require('src/replay')

local SHOTS = {}
for _, n in ipairs({ 'drone_follow', 'orbit', 'tripod', 'keyframe_path' }) do SHOTS[n] = require('src/shots/' .. n) end
SHOTS.glide = require('accdir.glide')

-- Sync signal of shot_run {sync = true}: the camera looks straight at the sky for a moment, three times before t0 and three
-- times after t1, at uneven distances. In a recording those cuts can be found and lined up with the times in the report.
local CLAP = 0.05
local HEAD, TAIL = { -1.0, -0.8, -0.45 }, { 0.3, 0.5, 0.85 }
local SKY = { look = vec3(0, 1, 0), up = vec3(0, 0, 1) }

local M = {}

function M.new(game)
  local self = { handlers = {} }
  local H = self.handlers
  local active, params, held, lastError, blend, run

  local function names()
    local out = {}
    for k in pairs(SHOTS) do out[#out + 1] = k end
    table.sort(out)
    return out
  end
  local function shotOf(t)
    return SHOTS[t or ''] or error('unknown shot_type: ' .. tostring(t) .. ' (available: ' .. table.concat(names(), ', ') .. ')', 0)
  end
  -- What AC can do and this port cannot must fail loudly, not quietly look different.
  local function merge(shot, base, p)
    local m, err = shot.mergeParams(base, p)
    if not m then error(err, 0) end
    if m.focus ~= 'off' then error('focus (depth of field) is not available in ACC yet', 0) end
    if m.target:sub(1, 6) == 'wheel_' then error('wheel targets are not available in ACC yet', 0) end
    if m.car >= 0 and not compat.cars[m.car] then error('car ' .. m.car .. ' not found', 0) end
    return m
  end
  local function v3(t) return vec3(t.x, t.y, t.z) end
  local function gamePose()
    local loc, rot, hfov = game.pose()
    local f, _, u = U.axes(rot)
    return { position = v3(U.posFromUE(loc)), look = v3(U.dirFromUE(f)), up = v3(U.dirFromUE(u)), fov = U.vfov(hfov, game.aspect) }
  end

  function H.ping() return { pong = true, version = config.VERSION, protocol = config.PROTOCOL, game = 'acc' } end
  function H.get_state()
    return { version = config.VERSION, game = 'acc', camera_held = held == true, shot = active and active.status() or nil,
      shot_error = lastError, run = run and { id = run.id, phase = replay.phase() } or nil,
      replay_control = replay.available(), available_shots = names(), ground_checks = compat.raycast ~= nil }
  end
  function H.list_cars()
    local out, label = require('accdir.json').array(), game.names and game.names() or {}
    for i, c in pairs(compat.cars) do
      out[#out + 1] = { index = i, driver = label[i], speed_kmh = c.speedKmh, focused = i == compat.focused,
        position = { c.position.x, c.position.y, c.position.z } }
    end
    table.sort(out, function (a, b) return a.index < b.index end)
    return { cars = out }
  end
  function H.get_shot_defaults(p)
    local s = shotOf(p.shot_type)
    return { shot_type = p.shot_type, defaults = s.defaults, schema = paramsLib.describe(s.schema) }
  end
  local function idle() if run then error('shot_run ' .. run.id .. ' is running: replay_stop first', 0) end end
  function H.set_camera_shot(p)
    idle()
    local shot = shotOf(p.shot_type)
    local kind = p.transition or 'blend'
    if kind ~= 'blend' and kind ~= 'cut' then error('transition must be blend or cut in ACC', 0) end
    local m = merge(shot, shot.defaults, p.params)
    local seconds = kind == 'cut' and 0 or p.blend_in or 0.6
    local from = seconds > 0 and (held and active and active.lastPose or gamePose()) or nil
    local instance = shot.new(m, nil)
    blend = from and { from = from, t = 0, seconds = seconds } or nil
    active, params, held, lastError = instance, m, true, nil
    active.shot = shot
    return active.status()
  end
  function H.update_shot_params(p)
    idle()
    if not active then error('no active shot', 0) end
    params = merge(active.shot, params, p.params)
    active.setParams(params)
    return active.status()
  end
  function H.release_camera()
    replay.stop('camera released')
    active, params, blend = nil, nil, nil
    if held then held = false; game.release() end
    return { released = true }
  end

  -- ---- replay
  local function needReplay() if not replay.available() then error('replay control is not available: its functions were not found', 0) end end
  local function seconds(p, k)
    local v = p[k]
    if type(v) ~= 'number' or v ~= v or v < 0 or v > replay.length() then
      error(string.format('%s must be 0 to %.2f s', k, replay.length()), 0)
    end
    return v
  end
  function H.replay_info()
    needReplay()
    return { length_s = replay.length(), time_s = replay.currentTime(), driving = replay.isDriving() }
  end
  function H.replay_seek(p)
    needReplay()
    local t = seconds(p, 't')
    replay.stop('replay_seek')
    replay.backend.pause(true)
    replay.backend.seek(t)
    return { t = t }
  end
  function H.pause(p)
    needReplay(); idle()
    replay.backend.pause(p.paused ~= false)
    return { ok = true }
  end
  function H.replay_stop()
    replay.stop('stopped')
    return { stopped = true }
  end

  ---As in AC: sets the shot, runs it over t0..t1, then sends the event shot_done {id, report, timeline, error}.
  function H.shot_run(p)
    needReplay(); idle()
    for _, k in ipairs({ 'marker', 'names', 'keys', 'still_path' }) do
      if p[k] then error(k .. ' is not available in ACC yet', 0) end
    end
    local t0, t1 = seconds(p, 't0'), seconds(p, 't1')
    if t1 <= t0 then error('t1 must be after t0', 0) end
    if type(p.fps or 60) ~= 'number' or (p.fps or 60) < 1 or (p.fps or 60) > 240 then error('fps must be 1 to 240', 0) end
    local sp = p.shot_type == 'glide' and (p.params or {}) or paramsLib.copy(p.params or {})
    sp.car = p.car or 0
    H.set_camera_shot({ shot_type = p.shot_type, params = sp, transition = 'cut' })
    local ignored = require('accdir.json').array()
    for _, k in ipairs({ 'desktop', 'overlay', 'focus' }) do if p[k] ~= nil then ignored[#ignored + 1] = k end end
    if p.sync and not p.live then error('sync needs live = true', 0) end
    run = { id = tostring(p.id or 'run'), car = sp.car, timeline = {}, moved = 0, last = math.floor((t1 - t0) * (p.fps or 60) + 0.5) }
    if p.sync then
      run.sync, run.claps = {}, require('accdir.json').array()
      for _, t in ipairs(HEAD) do run.sync[#run.sync + 1] = t0 + t end
      for _, t in ipairs(TAIL) do run.sync[#run.sync + 1] = t1 + t end
      t1 = t1 + 1.2
    end
    local r = run
    replay.start({ t0 = t0, t1 = t1, fps = p.fps, hold = p.hold, settle = p.settle, live = p.live, preroll = p.sync and math.max(1.5, p.preroll or 0) or p.preroll }, function (err, info)
      run = nil
      -- Never PASS: without a ray cast and car sizes nothing was tested.
      local none = 'NOT TESTED'
      local report = { frames = #r.timeline, CLIPCHECK = none, CAMCHECK = none, EYECHECK = none, FLYCHECK = none,
        seek_worst_ms = info.seek_worst_ms, car_moved_m = r.moved, occluded_frames = r.occluded or 0, ground_clamped_frames = r.clamped or 0, claps = r.claps }
      game.event('shot_done', { id = r.id, error = err, report = report, timeline = r.timeline })
    end)
    return { running = r.id, ignored = ignored }
  end

  local function logFrame()
    local pose, k = active and active.lastPose, replay.frameIndex()
    local c = compat.cars[run.car]
    if not pose or k < 0 or k == run.lastK or k > run.last then return end
    run.lastK = k
    if c then
      if run.at then run.moved = run.moved + c.position:distance(run.at) end
      run.at = c.position:clone()
    end
    local s = active.status()
    if s.occluded then run.occluded = (run.occluded or 0) + 1 end
    if s.ground_clamped then run.clamped = (run.clamped or 0) + 1 end
    local q, l, u = pose.position, pose.look, pose.up
    run.timeline[#run.timeline + 1] = { k, math.floor(replay.time() * 100000) / 100000, q.x, q.y, q.z, l.x, l.y, l.z, u.x, u.y, u.z, pose.fov }
    if replay.isLive() and k % 15 == 0 then game.event('live_tick', { k = k, t = replay.time() }) end
  end

  ---The mod calls this once per rendered frame.
  function self.frame(realDt)
    local dt, carDt, newFrame, readCars = replay.update()
    if readCars then game.cars(carDt) end
    if newFrame then self.update(dt, realDt)
    elseif held and active and active.lastPose then game.apply(U.poseToUE(active.lastPose, game.aspect)) end
    if run and run.sync and replay.isLive() and active and active.lastPose and replay.phase() == 'run' then
      local T, on = replay.time(), false
      for _, t in ipairs(run.sync) do if T >= t and T < t + CLAP then on = true end end
      if on then
        local a = active.lastPose
        game.apply(U.poseToUE({ position = a.position, look = SKY.look, up = SKY.up, fov = a.fov }, game.aspect))
      end
      if on ~= (run.clapOn == true) then run.claps[#run.claps + 1] = { T, on and 1 or 0 } end
      run.clapOn = on
    end
    if run and newFrame then
      if lastError then replay.stop('shot error: ' .. lastError) else logFrame() end
    end
    replay.advance()
  end

  ---Once per frame, after the cars were refreshed. simDt = replay seconds (0 when paused), realDt = wall seconds.
  function self.update(simDt, realDt)
    if not active then return end
    local ok, pose, err = pcall(active.update, simDt, realDt)
    if not ok or not pose then
      lastError = tostring(ok and err or pose)
      if not ok then H.release_camera() end
      return
    end
    if blend then
      blend.t = blend.t + realDt
      local k = math.min(1, blend.t / blend.seconds)
      local e = k * k * (3 - 2 * k)
      local a, b = blend.from, pose
      pose = { position = a.position + (b.position - a.position) * e,
        look = a.look:clone():normalize() * (1 - e) + b.look:clone():normalize() * e,
        up = a.up * (1 - e) + b.up * e, fov = a.fov + (b.fov - a.fov) * e }
      if pose.look:lengthSquared() < 1e-6 then pose.look, pose.up = b.look, b.up end     -- exactly opposite views
      if k >= 1 then blend = nil end
    end
    active.lastPose = pose
    game.apply(U.poseToUE(pose, game.aspect))
  end

  ---The replay or level was unloaded: end everything without touching the game.
  function self.lost()
    replay.abandon('the replay was closed')
    active, params, blend, held = nil, nil, nil, false
  end
  function self.held() return held == true end
  function self.runningCar() return run and run.car end
  return self
end

return M
