-- dynamic_chase: a chase camera that feels the drive. It hangs behind the car on a heading that trails through corners, is pushed to
-- the outside with side G, closes in under braking, drops back and widens the lens with speed, and leans a little. In a slide it can
-- line up with the direction of travel instead of the nose. When the car stands still for a while it can turn into a slow orbit.
-- G comes from the car's own velocity through a spring (a replay does not always carry acceleration), so there is no frame noise in it.
-- Everything is smooth by construction; handheld shake is not part of this shot (set_camera_fx, off by default).

local spring = require('src/spring')
local rm = require('src/rig_math')
local base = require('src/shot_base')
local params = require('src/params')
local focusLib = require('src/focus')

local SCHEMA = base.commonSchema({
  distance = { default = 5.0, min = 1, max = 60, doc = 'm behind the target at standstill' },
  height = { default = 1.5, min = -1, max = 40, doc = 'm above the target' },
  side = { default = 0, min = -20, max = 20, doc = 'm to the right' },
  angle = { default = 0, min = -45, max = 45, doc = 'deg the lens tilts, + up' },
  aimAhead = { default = 3.0, min = -20, max = 60, doc = 'm in front of the car the lens points at' },
  aimHeight = { default = 0.3, min = -5, max = 10, doc = 'm above the target the lens points at' },
  fov = { default = 50, min = 5, max = 110, doc = 'vertical FOV at standstill, deg' },
  maxFov = { default = 62, min = 5, max = 120, doc = 'vertical FOV at fullSpeed, deg' },
  speedBack = { default = 1.5, min = -10, max = 30, doc = 'm further back at fullSpeed' },
  speedUp = { default = 0, min = -5, max = 20, doc = 'm higher at fullSpeed' },
  fullSpeed = { default = 280, min = 30, max = 450, doc = 'km/h' },
  gSide = { default = 0.15, min = -3, max = 3, doc = 'm per G towards the outside of the corner (works against the trailing of headingLag; - = with it)' },
  gFront = { default = 0.25, min = -3, max = 3, doc = 'm per G: closer under braking, further back on the throttle' },
  gUp = { default = 0, min = -3, max = 3, doc = 'm per G over crests (up) and in dips (down)' },
  gSmoothing = { default = 0.45, min = 0.1, max = 3, doc = 's' },
  maxG = { default = 3, min = 0.2, max = 8, doc = 'G is limited to this' },
  rollPerG = { default = 0.8, min = -10, max = 10, doc = 'deg per side G, + leans into the corner' },
  headingLag = { default = 0.35, min = 0, max = 5, doc = 's the camera trails the nose; more = wider swing' },
  slideFollow = { default = 0.7, min = 0, max = 1, doc = 'in a slide: 0 = stay behind the nose, 1 = line up with the direction of travel' },
  slideStart = { default = 8, min = 0, max = 90, doc = 'deg slip where that begins' },
  slideFull = { default = 30, min = 1, max = 120, doc = 'deg slip where it is complete' },
  bounce = { default = 0.15, min = 0, max = 1, doc = 'share of kerb and bump movement the camera takes over' },
  heightSmoothing = { default = 0.4, min = 0, max = 3, doc = 's' },
  maxVertical = { default = 0.35, min = 0, max = 5, doc = 'm the camera height may differ from the car (hills)' },
  idleAfter = { default = 0, min = 0, max = 120, doc = 's of standing still before the slow orbit starts, 0 = never' },
  idleSpeed = { default = 3, min = 0, max = 50, doc = 'km/h that still counts as standing still' },
  idleRate = { default = 8, min = -90, max = 90, doc = 'deg/s of the orbit' },
  idleBlend = { default = 1.5, min = 0.1, max = 10, doc = 's in and out of the orbit' },
  idleFov = { default = 38, min = 5, max = 110, doc = 'vertical FOV in the orbit, deg' },
})

local M = params.shotModule('dynamic_chase', SCHEMA)
local mergeSchema = M.mergeParams
function M.mergeParams(b, p)
  local out, err = mergeSchema(b, p)
  if out and out.slideFull <= out.slideStart then return nil, 'slideFull must be larger than slideStart' end
  return out, err
end

local function smooth01(x) x = math.clamp(x, 0, 1); return x * x * (3 - 2 * x) end

function M.new(p, startPosition)
  local self = { params = p, focus = focusLib.new() }

  local function restart()
    self.fwd, self.vel, self.y = spring.Spring3(), spring.Spring3(), spring.Spring1()
    self.still, self.idle, self.idleS, self.orbit = 0, 0, spring.Spring1(0), 0
    self.rateS = spring.Spring1(0)
    self.settleTime = base.settleWindow(self.params.headingLag, self.params.gSmoothing)
  end
  restart()

  function self.setParams(np)
    self.params = np
    self.settleTime = base.settleWindow(np.headingLag, np.gSmoothing)
  end

  function self.update(simDt, realDt)
    local p = self.params
    local car, idx = base.resolveCar(p.car)
    if car == nil then return nil, 'car ' .. tostring(idx) .. ' not found' end
    if self.lastCarIndex ~= nil and self.lastCarIndex ~= idx then restart() end
    self.lastCarIndex = idx
    local dt = base.step(self, simDt, realDt)
    if dt == nil then
      if self.lastPoseCache then return self.lastPoseCache end
      dt = 1e-3
    end

    local subject = rm.subjectPoint(car, p.target, p.targetOffset)
    if self.lastSubject and subject:distance(self.lastSubject) > 25 then restart() end -- the replay jumped
    self.lastSubject = subject:clone()

    -- heading: the nose, or the direction of travel in a slide
    local nose = rm.flat(car.look) or vec3(0, 0, 1)
    local vel = car.velocity or vec3()
    local speed = vel:length()
    local travel = speed > 4 and rm.flat(vel) or nil
    local slip, slide = 0, 0
    if travel and travel:dot(nose) > -0.2 then
      slip = math.deg(math.acos(math.clamp(travel:dot(nose), -1, 1)))
      slide = smooth01((slip - p.slideStart) / (p.slideFull - p.slideStart)) * p.slideFollow * smooth01((speed - 4) / 6)
    end
    local want = slide > 0 and nose:clone():lerp(travel, slide):normalize() or nose
    if p.headingLag <= 0 then self.fwd:reset(want) else self.fwd:update(want, p.headingLag, dt) end
    local fr = rm.frame(rm.flat(self.fwd.value) or nose, rm.UP)

    -- G in the car's level frame, from the smoothed velocity
    self.vel:update(vel, p.gSmoothing, dt)
    local g = self.vel.velocity * (1 / 9.81)
    local gl = g:length()
    if gl > p.maxG then g = g * (p.maxG / gl) end
    local cf = rm.frame(nose, rm.UP)
    local gRight, gFwd = g:dot(cf.right), g:dot(cf.fwd)
    local v01 = smooth01(speed * 3.6 / p.fullSpeed)

    -- standing still: ease into the orbit; driving off: ease back the short way round
    if speed * 3.6 <= p.idleSpeed then self.still = self.still + dt else self.still = 0 end
    local wantIdle = p.idleAfter > 0 and self.still >= p.idleAfter
    if self.idling and not wantIdle then self.orbit = ((self.orbit + 180) % 360 - 180) / math.max(self.idle, 0.001) end
    if wantIdle and not self.idling then self.orbit = self.orbit * self.idle end -- stopped again before the way back was over
    self.idling = wantIdle
    self.idle = self.idleS:update(wantIdle and 1 or 0, p.idleBlend, dt)
    self.orbit = self.orbit + self.rateS:update(wantIdle and p.idleRate or 0, p.idleBlend, dt) * dt -- the turning coasts in and out too
    if not wantIdle and self.idle < 0.001 then self.orbit = 0 end

    -- height: a calm copy of the car's height that takes over only part of the bumps
    if p.heightSmoothing <= 0 then self.y:reset(subject.y) else self.y:update(subject.y, p.heightSmoothing, dt) end
    local y = subject.y + math.clamp((self.y.value - subject.y) * (1 - p.bounce), -p.maxVertical, p.maxVertical)
    local anchor = vec3(subject.x, y, subject.z)

    local back = p.distance + p.speedBack * v01 + p.gFront * gFwd
    local l = vec3(p.side - p.gSide * gRight, p.height + p.speedUp * v01 + p.gUp * -g.y, -math.max(1, back))
    local a = math.rad(wantIdle and self.orbit or self.orbit * self.idle)
    local c, s = math.cos(a), math.sin(a)
    l = vec3(l.x * c - l.z * s, l.y, l.x * s + l.z * c)
    local camPos, occluded, clamped = base.safety(rm.toWorld(fr, anchor, l), subject, p, car.position.y - 0.5)
    self.occluded, self.clamped = occluded, clamped

    local aim = anchor + fr.fwd * (p.aimAhead * (1 - self.idle)) + rm.UP * p.aimHeight
    local lookDir = aim - camPos
    if p.angle ~= 0 then lookDir = rm.yawPitch(rm.frame(lookDir, rm.UP), 0, p.angle) end
    local fov = p.fov + (p.maxFov - p.fov) * v01
    fov = fov + (p.idleFov - fov) * self.idle
    local dof = self.focus:update(p.focus, camPos, lookDir, subject, p.focusSmoothing, p.focusDistance, dt)
    self.info = { g_right = gRight, g_front = gFwd, slip_deg = slip, slide = slide, idle = self.idle }
    self.lastPoseCache = base.pose(camPos, lookDir, -p.rollPerG * gRight, fov, dof, rm.UP) -- + roll banks left
    return self.lastPoseCache
  end

  function self.status()
    return { shot_type = M.name, car = self.lastCarIndex, occluded = self.occluded, ground_clamped = self.clamped,
      feel = self.info, params = self.params }
  end
  return self
end

return M
