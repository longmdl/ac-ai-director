-- Finds a spot beside (or on) the track a given distance ahead of a car, following the track's own
-- AI line so cameras land in the right place in corners. Falls back to the car's heading when the
-- track has no AI line.

local rm = require('src/rig_math')
local ground = require('src/ground')

local M = {}

local function linePoint(progress)
  local ok, p = pcall(function () return ac.trackProgressToWorldCoordinate(progress % 1) end)
  if ok and p and rm.finite(p) and (p.x ~= 0 or p.z ~= 0) then return p end
  return nil
end

---@param car any
---@param lead number @m ahead of the car
---@param side number @m, + right / - left
---@param from string @'line' = from the racing line, 'edge' = beyond the track edge on that side
---@return vec3 pos, vec3 fwd, string how  @fwd = direction cars travel there, level
function M.ahead(car, lead, side, from)
  local len = ac.getSim().trackLengthM
  if ac.trackProgressToWorldCoordinate and type(len) == 'number' and len > 100 and car.splinePosition then
    local pr = car.splinePosition + lead / len
    local p, q = linePoint(pr), linePoint(pr + 4 / len)
    local fwd = p and q and rm.flat(q - p)
    if fwd then
      local right = fwd:clone():cross(rm.UP):normalize() * -1
      local off = side
      if from == 'edge' then
        local ok, s = pcall(function () return ac.getTrackAISplineSides(pr % 1) end)
        local w = ok and s and (side >= 0 and s.y or s.x)
        if type(w) == 'number' and w > 0 and w < 60 then off = side + (side >= 0 and w or -w) end
      end
      return p + right * off, fwd, 'ai_line'
    end
  end
  local fwd = rm.flat(car.velocity and car.velocity:lengthSquared() > 4 and car.velocity or car.look) or vec3(0, 0, 1)
  local right = fwd:clone():cross(rm.UP):normalize() * -1
  local off = from == 'edge' and side + (side >= 0 and 6 or -6) or side
  return car.position + fwd * lead + right * off, fwd, 'heading'
end

---Sets pos.y to `height` above the ground there.
function M.onGround(pos, height, fallbackY)
  local gy = ground.groundHeight(pos) or fallbackY
  pos.y = gy + height
  return pos
end

return M
