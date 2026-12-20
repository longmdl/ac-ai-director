-- Critically damped springs (frame-rate independent).
-- Based on the closed-form "SmoothDamp" approximation (Game Programming Gems 4, ch. 1.10).
-- `smoothTime` is roughly the time to reach the target; smaller = snappier.

local M = {}

---Scalar critically damped step.
---@return number value, number velocity
function M.damp(current, target, velocity, smoothTime, dt)
  smoothTime = math.max(0.0001, smoothTime)
  local omega = 2 / smoothTime
  local x = omega * dt
  local e = 1 / (1 + x + 0.48 * x * x + 0.235 * x * x * x)
  local change = current - target
  local temp = (velocity + omega * change) * dt
  local newVel = (velocity - omega * temp) * e
  local value = target + (change + temp) * e
  return value, newVel
end

---Vector spring with internal state. All math writes into owned vectors, never into inputs.
---@class Spring3
local Spring3 = {}
Spring3.__index = Spring3

function M.Spring3(initial)
  return setmetatable({
    value = (initial or vec3()):clone(),
    velocity = vec3(),
    initialized = initial ~= nil,
  }, Spring3)
end

function Spring3:reset(value)
  self.value:set(value)
  self.velocity:set(0, 0, 0)
  self.initialized = true
end

---@param target vec3
---@param smoothTime number
---@param dt number
---@return vec3
function Spring3:update(target, smoothTime, dt)
  if not self.initialized then
    self:reset(target)
    return self.value
  end
  if dt <= 0 then return self.value end
  local v, vel = self.value, self.velocity
  v.x, vel.x = M.damp(v.x, target.x, vel.x, smoothTime, dt)
  v.y, vel.y = M.damp(v.y, target.y, vel.y, smoothTime, dt)
  v.z, vel.z = M.damp(v.z, target.z, vel.z, smoothTime, dt)
  return v
end

---Scalar spring with internal state.
---@class Spring1
local Spring1 = {}
Spring1.__index = Spring1

function M.Spring1(initial)
  return setmetatable({ value = initial or 0, velocity = 0, initialized = initial ~= nil }, Spring1)
end

function Spring1:reset(value)
  self.value, self.velocity, self.initialized = value, 0, true
end

function Spring1:update(target, smoothTime, dt)
  if not self.initialized then
    self:reset(target)
    return self.value
  end
  if dt <= 0 then return self.value end
  self.value, self.velocity = M.damp(self.value, target, self.velocity, smoothTime, dt)
  return self.value
end

return M
