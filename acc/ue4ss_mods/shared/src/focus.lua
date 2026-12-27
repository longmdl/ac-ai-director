-- Focus pulling (depth of field), from DroneCamPro's autofocus.
--   off     : no DOF
--   subject : focus distance = camera-to-subject distance (always sharp on the car)
--   raycast : focus on whatever is under the centre of the frame (cars first, then track),
--             like a real AF point. Rejects single-frame glitches (ray slipping through a gap)
--             by holding the last good distance for a few frames, then eases the change in.
--   fixed   : manual focus distance (`focusDistance`), for rack-focus via keyframes.

local spring = require('src/spring')

local M = {}
M.MODES = { 'off', 'subject', 'raycast', 'fixed' }

local GLITCH_FRAMES = 3
local GLITCH_JUMP = 50

local function raycastDistance(pos, dir, maxDist)
  local best = -1
  local ok = pcall(function ()
    if render and render.createRay and ac.findNodes then
      local ray = render.createRay(pos, dir, maxDist)
      local nodes = ac.findNodes('carsRoot:yes')
      local d = nodes and nodes:raycast(ray)
      if type(d) == 'number' and d >= 0 then best = d end
    end
  end)
  if not ok then best = -1 end
  local dTrack = physics.raycastTrack(pos, dir, maxDist)
  if dTrack ~= nil and dTrack >= 0 and (best < 0 or dTrack < best) then best = dTrack end
  return best
end

---@class FocusPuller
local Focus = {}
Focus.__index = Focus

function M.new()
  return setmetatable({ s = spring.Spring1(), last = -1, misses = 0 }, Focus)
end

---@param mode string
---@param camPos vec3
---@param lookDir vec3
---@param subjectPos vec3|nil
---@param smoothing number @seconds
---@param fixedDistance number
---@param dt number
---@return number|nil focus distance (nil = DOF off)
function Focus:update(mode, camPos, lookDir, subjectPos, smoothing, fixedDistance, dt)
  if mode == 'off' or mode == nil then return nil end
  local target
  if mode == 'fixed' then
    target = fixedDistance
  elseif mode == 'subject' then
    target = subjectPos and camPos:distance(subjectPos) or fixedDistance
  else
    local d = raycastDistance(camPos, lookDir:clone():normalize(), 300)
    if d < 0 or (self.last >= 0 and math.abs(d - self.last) > GLITCH_JUMP) then
      self.misses = self.misses + 1
      if self.misses < GLITCH_FRAMES and self.last >= 0 then
        d = self.last
      elseif d < 0 then
        d = subjectPos and camPos:distance(subjectPos) or fixedDistance
      end
    else
      self.misses = 0
    end
    self.last = d
    target = d
  end
  target = math.clamp(target, 0.1, 1000)
  if smoothing <= 0 or not self.s.initialized then
    self.s:reset(target)
  elseif dt > 0 then
    self.s:update(target, smoothing, dt)
  end
  return self.s.value
end

return M
