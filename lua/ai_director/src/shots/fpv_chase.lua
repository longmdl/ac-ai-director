-- fpv_chase: spring-damped FPV drone that chases a car.
--
-- The drone tracks a point behind the car along a blend of the car's heading and its actual
-- direction of travel (so drifts read as sideways slides rather than the drone swinging wide),
-- banks into corners from lateral acceleration like a real quad, keeps line of sight past walls,
-- and never drops below the track surface.

local spring = require('src/spring')
local ground = require('src/ground')

local WORLD_UP = vec3(0, 1, 0)

local DEFAULTS = {
  car = -1,                 -- car index; -1 = currently focused car
  distance = 6.0,           -- m behind the car
  height = 1.8,             -- m above the car's position (world up)
  lateral = 0.0,            -- m to the car's right (+) or left (-)
  lookAhead = 4.0,          -- m ahead of the car the drone aims at
  lookHeight = 0.6,         -- m above the car origin the drone aims at
  positionSmoothing = 0.35, -- s; spring smooth time for position (higher = floatier)
  lookSmoothing = 0.12,     -- s; spring smooth time for the aim point
  velocityAlign = 0.6,      -- 0 = follow car nose, 1 = follow direction of travel
  bankPerG = 10.0,          -- deg of roll per 1 g of lateral acceleration
  maxBank = 18.0,           -- deg, roll clamp
  bankSmoothing = 0.25,     -- s
  fov = 70.0,               -- deg vertical
  dof = false,              -- auto-focus on the car (needs YEBIS / post-processing on)
  groundClearance = 0.6,    -- m above the track, minimum
  avoidOcclusion = true,    -- pull in when a wall sits between car and drone
}

local NUMERIC_LIMITS = {
  distance = { 0.5, 200 },
  height = { -2, 100 },
  lateral = { -50, 50 },
  lookAhead = { -20, 50 },
  lookHeight = { -2, 10 },
  positionSmoothing = { 0.01, 5 },
  lookSmoothing = { 0.01, 5 },
  velocityAlign = { 0, 1 },
  bankPerG = { 0, 60 },
  maxBank = { 0, 60 },
  bankSmoothing = { 0.01, 5 },
  fov = { 5, 120 },
  groundClearance = { 0.1, 20 },
}

local M = {}
M.name = 'fpv_chase'
M.defaults = DEFAULTS

---Validates and merges params over `base`. Returns a new table, or nil + error string.
function M.mergeParams(base, params)
  local out = {}
  for k, v in pairs(base) do out[k] = v end
  if params == nil then return out end
  if type(params) ~= 'table' then return nil, 'params must be an object' end
  for k, v in pairs(params) do
    if DEFAULTS[k] == nil then return nil, 'unknown fpv_chase param: ' .. tostring(k) end
    local expected = type(DEFAULTS[k])
    if type(v) ~= expected then
      return nil, string.format('param %s must be a %s', k, expected)
    end
    local lim = NUMERIC_LIMITS[k]
    if lim then v = math.clamp(v, lim[1], lim[2]) end
    if k == 'car' then v = math.floor(v) end
    out[k] = v
  end
  return out
end

---@param params table @Already merged/validated.
---@param startPosition vec3|nil @Where the drone starts (current AC camera), so the shot flies in.
function M.new(params, startPosition)
  local self = {
    params = params,
    pos = spring.Spring3(),   -- car-relative camera offset
    startPosition = startPosition and startPosition:clone() or nil,
    aim = spring.Spring3(),
    roll = spring.Spring1(0),
    lateralAccel = spring.Spring1(0),
    prevVel = nil,
    lastCarIndex = nil,
    occluded = false,
    clamped = false,
    settleTime = 0,
    lastPoseCache = nil,
  }

  local function settleWindow(p)
    return 4 * math.max(p.positionSmoothing, p.lookSmoothing, p.bankSmoothing) + 0.5
  end
  self.settleTime = settleWindow(params)

  function self.setParams(p)
    self.params = p
    self.settleTime = settleWindow(p)
  end

  local function resolveCar()
    local idx = self.params.car
    if idx == nil or idx < 0 then
      idx = ac.getSim().focusedCar
    end
    if idx == nil or idx < 0 then idx = 0 end
    local car = ac.getCar(idx)
    return car, idx
  end

  ---@param simDt number @Simulation delta (0 while paused; scaled by replay speed).
  ---@param realDt number @Wall-clock delta.
  ---@return CameraPose|nil, string|nil
  function self.update(simDt, realDt)
    local p = self.params
    local car, idx = resolveCar()
    if car == nil then return nil, 'car ' .. tostring(idx) .. ' not found' end

    -- First frame: start from where the viewer currently is, so the drone flies in.
    if self.startPosition then
      self.pos:reset(self.startPosition - car.position)
      self.startPosition = nil
    end

    -- Switching target car: drop velocity history so bank doesn't spike.
    if self.lastCarIndex ~= idx then
      self.prevVel = nil
      self.lastCarIndex = idx
    end

    -- Springs run on sim time so slow-mo replays stay consistent after speed-up in post, and so a
    -- paused frame is exactly the frame that would be recorded (important for preview QA).
    -- Exception: right after a shot starts or its params change, let it settle on real time
    -- even while paused, so a new framing is visible without un-pausing.
    local dt = simDt
    if dt <= 0 and self.settleTime > 0 then dt = realDt end
    self.settleTime = math.max(0, self.settleTime - realDt)
    dt = math.min(dt, 0.1) -- avoid huge jumps after hitches / seeks
    if dt <= 0 then
      -- Frozen: re-emit the last pose unchanged.
      if self.lastPoseCache then return self.lastPoseCache end
      dt = 1e-3
    end

    local carPos = car.position
    local look = car.look
    local vel = car.velocity
    local speed = vel:length()

    -- Chase direction: blend car nose with flattened travel direction.
    local fwd = vec3(look.x, 0, look.z)
    if fwd:lengthSquared() < 1e-6 then fwd:set(0, 0, 1) end
    fwd:normalize()
    if speed > 3 and p.velocityAlign > 0 then
      local travel = vec3(vel.x, 0, vel.z)
      if travel:lengthSquared() > 1e-6 then
        travel:normalize()
        -- Ignore travel direction when reversing so the drone doesn't flip in front.
        if travel:dot(fwd) > -0.2 then
          fwd:lerp(travel, p.velocityAlign):normalize()
        end
      end
    end
    -- In AC, cross(forward, up) points LEFT (car.side / local +X is the car's left),
    -- so the right-hand vector is the negation.
    local right = fwd:clone():cross(WORLD_UP):normalize() * -1

    local desired = carPos - fwd * p.distance + WORLD_UP * p.height + right * p.lateral
    local aimTarget = carPos + fwd * p.lookAhead + WORLD_UP * p.lookHeight

    -- Keep a clear view: pull the target position in front of walls/terrain.
    local carEye = carPos + WORLD_UP * math.max(0.8, p.lookHeight)
    self.occluded = false
    if p.avoidOcclusion then
      desired, self.occluded = ground.lineOfSight(carEye, desired, 0.4)
    end

    -- Springs run in a car-relative frame: we smooth the OFFSET from the car, not the world
    -- position. A world-space spring chasing a 30 m/s car lags ~v*smoothTime (10+ m) behind;
    -- smoothing the offset keeps distance exact on straights while turns/drifts still swing
    -- the drone around with a natural, damped delay.
    local carGround = carPos.y - 0.5
    ground.clamp(desired, p.groundClearance, carGround) -- never aim the spring underground
    local camOffset = self.pos:update(desired - carPos, p.positionSmoothing, dt)
    local camPos = carPos + camOffset

    -- Ground safety on the final position; feed the correction back into the spring
    -- so it doesn't keep pushing into the surface.
    local clamped = ground.clamp(camPos, p.groundClearance, carGround)
    if clamped then
      camOffset.y = camPos.y - carPos.y
      if self.pos.velocity.y < 0 then self.pos.velocity.y = 0 end
    end
    self.clamped = clamped

    local aim = carPos + self.aim:update(aimTarget - carPos, p.lookSmoothing, dt)
    local lookDir = aim - camPos
    if lookDir:lengthSquared() < 1e-6 then lookDir = fwd:clone() end

    -- FPV bank from lateral acceleration (only measurable while sim time advances).
    if simDt > 0 then
      if self.prevVel ~= nil then
        local accel = (vel - self.prevVel) / simDt
        local latG = accel:dot(right) / 9.81
        self.lateralAccel:update(latG, 0.15, simDt)
      end
      self.prevVel = vel:clone()
    end
    local targetRoll = math.clamp(-self.lateralAccel.value * p.bankPerG, -p.maxBank, p.maxBank)
    local rollDeg = self.roll:update(targetRoll, p.bankSmoothing, dt)

    -- Build an up vector rolled around the look axis.
    local ln = lookDir:clone():normalize()
    -- cross(look, up) = camera-left in AC's convention. Positive roll tilts "up" toward the left,
    -- i.e. banks left, which is what a drone does when the car accelerates left (left-hander).
    local camLeft = ln:clone():cross(WORLD_UP)
    if camLeft:lengthSquared() < 1e-6 then camLeft:set(1, 0, 0) end
    camLeft:normalize()
    local levelUp = camLeft:clone():cross(ln):normalize()
    if levelUp.y < 0 then levelUp = levelUp * -1 end
    local r = math.rad(rollDeg)
    local up = levelUp * math.cos(r) + camLeft * math.sin(r)

    self.lastPoseCache = {
      position = camPos:clone(),
      look = lookDir,
      up = up,
      fov = p.fov,
      dofDistance = p.dof and camPos:distance(carPos) or nil,
    }
    return self.lastPoseCache
  end

  function self.status()
    return {
      shot_type = M.name,
      car = self.lastCarIndex,
      occluded = self.occluded,
      ground_clamped = self.clamped,
      params = self.params,
    }
  end

  return self
end

return M
