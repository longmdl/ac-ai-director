-- Shared plumbing for shots: time stepping, safety (ground + walls) and pose building.

local ground = require('src/ground')
local rm = require('src/rig_math')

local M = {}

---Seconds the shot keeps settling on real time after start / param change, even when paused.
function M.settleWindow(...)
  local m = 0
  for _, v in ipairs({ ... }) do m = math.max(m, v or 0) end
  return 4 * m + 0.5
end

---Time step policy (same as fpv_chase): springs run on sim time so a paused replay is a frozen,
---deterministic frame; right after a start / tweak we settle on real time so the new framing is
---visible without unpausing. Returns dt, or nil when frozen.
function M.step(self, simDt, realDt)
  local dt = simDt
  if dt <= 0 and (self.settleTime or 0) > 0 then dt = realDt end
  self.settleTime = math.max(0, (self.settleTime or 0) - realDt)
  dt = math.min(dt, 0.1)
  if dt <= 0 then return nil end
  return dt
end

---Resolve the target car (-1 = focused car).
function M.resolveCar(idx)
  if idx == nil or idx < 0 then idx = ac.getSim().focusedCar end
  if idx == nil or idx < 0 then idx = 0 end
  return ac.getCar(idx), idx
end

---Applies wall line-of-sight and the ground clamp to a desired camera position.
---Returns position, occluded, clamped.
function M.safety(desired, subject, p, fallbackGroundY)
  local pos = desired
  local occluded = false
  if p.avoidOcclusion then
    local eye = subject + rm.UP * 0.3
    pos, occluded = ground.lineOfSight(eye, desired, 0.4)
  end
  pos = pos:clone()
  local clamped = ground.clamp(pos, p.groundClearance or 0.4, fallbackGroundY)
  return pos, occluded, clamped
end

function M.pose(camPos, lookDir, rollDeg, fov, dofDistance, refUp)
  if lookDir:lengthSquared() < 1e-8 then lookDir = vec3(0, 0, 1) end
  return {
    position = camPos:clone(),
    look = lookDir:clone(),
    up = rm.rolledUp(lookDir, rollDeg or 0, refUp),
    fov = fov,
    dofDistance = dofDistance,
  }
end

-- Shared schema entries most shots accept.
function M.commonSchema(schema)
  local common = {
    car = { default = -1, int = true, min = -1, max = 1000, doc = 'car index, -1 = focused car' },
    target = { default = 'body', enum = rm.TARGETS, doc = 'point on the car to track' },
    targetOffset = { default = { 0, 0, 0 }, vec = 3, min = -20, max = 20, doc = '[right, up, forward] m added to the target, car frame' },
    fov = { default = 60, min = 2, max = 120, doc = 'vertical FOV, deg' },
    focus = { default = 'off', enum = { 'off', 'subject', 'raycast', 'fixed' }, doc = 'DOF mode (needs YEBIS)' },
    focusDistance = { default = 10, min = 0.1, max = 1000, doc = 'm, for focus=fixed' },
    focusSmoothing = { default = 0.15, min = 0, max = 5, doc = 's' },
    groundClearance = { default = 0.4, min = 0.05, max = 50, doc = 'm above track, minimum' },
    avoidOcclusion = { default = true, doc = 'pull in front of walls blocking the car' },
  }
  for k, v in pairs(common) do if schema[k] == nil then schema[k] = v end end
  return schema
end

return M
