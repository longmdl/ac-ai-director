-- Ground safety: keep any camera position above the track surface.
-- Uses physics.raycastTrack(origin, dir, length, outPos?) which returns hit distance, or -1 on miss.

local M = {}

local DOWN = vec3(0, -1, 0)
local hitPos = vec3()
local tmpOrigin = vec3()

-- How far above the camera we start the downward ray. Keeps working when the spring
-- has already pushed the camera slightly below the surface, without hitting most bridges.
local PROBE_ABOVE = 3.0
local PROBE_LENGTH = 60.0
local RESCUE_ABOVE = 50.0

---Returns the track height under `pos`, or nil if nothing was hit.
---@param pos vec3
---@return number|nil
function M.groundHeight(pos)
  tmpOrigin:set(pos.x, pos.y + PROBE_ABOVE, pos.z)
  local d = physics.raycastTrack(tmpOrigin, DOWN, PROBE_LENGTH, hitPos)
  if d ~= nil and d >= 0 then return tmpOrigin.y - d end
  -- Missed: the camera may already be well under the surface (steep terrain, seek, teleport).
  -- Retry from high above. This can hit a bridge, which errs on the safe side (camera goes up).
  tmpOrigin:set(pos.x, pos.y + RESCUE_ABOVE, pos.z)
  d = physics.raycastTrack(tmpOrigin, DOWN, RESCUE_ABOVE + PROBE_LENGTH, hitPos)
  if d ~= nil and d >= 0 then return tmpOrigin.y - d end
  return nil
end

---Clamps `pos` (in place) so it stays at least `clearance` meters above the track.
---`fallbackGroundY` is used when the ray misses (e.g. over the void off a track edge).
---@param pos vec3
---@param clearance number
---@param fallbackGroundY number|nil
---@return boolean clamped, number|nil groundY
function M.clamp(pos, clearance, fallbackGroundY)
  local gy = M.groundHeight(pos) or fallbackGroundY
  if gy ~= nil and pos.y < gy + clearance then
    pos.y = gy + clearance
    return true, gy
  end
  return false, gy
end

---Pulls a camera in toward `from` if track geometry (walls, barriers, terrain) sits between them.
---Returns a new position; does not modify inputs.
---@param from vec3 @Point the camera looks at (usually the car).
---@param to vec3 @Desired camera position.
---@param margin number @Distance kept in front of the hit surface.
---@return vec3 position, boolean occluded
function M.lineOfSight(from, to, margin)
  local delta = to - from
  local dist = delta:length()
  if dist < 0.01 then return to:clone(), false end
  local dir = delta / dist
  local d = physics.raycastTrack(from, dir, dist, hitPos)
  if d ~= nil and d >= 0 and d < dist then
    return from + dir * math.max(0.5, d - margin), true
  end
  return to:clone(), false
end

return M
