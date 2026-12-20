-- mount: camera rigidly attached to the car body (bumper, side pod, rear wing, roof).
-- offset / target are in the car frame: x = right, y = up, z = forward (metres from the car origin).

local common = require('src/shots/common')

local DEFAULTS = {
  car = -1,
  offset = { 0, 0.35, 2.4 },
  target = { 0, 0.3, 30 },
  fov = 55.0,
  rollFollow = 1.0,   -- 1 = horizon rolls with the car, 0 = world-level horizon
}
local LIMITS = { fov = { 5, 120 }, rollFollow = { 0, 1 } }

local M = { name = 'mount', defaults = DEFAULTS }
M.mounted = true

function M.mergeParams(base, params) return common.merge(M.name, DEFAULTS, LIMITS, base, params) end

function M.new(params)
  local self = { params = params, lastCarIndex = nil }
  function self.setParams(p) self.params = p end
  function self.update(simDt, realDt)
    local p = self.params
    local car, idx = common.car(p.car)
    if car == nil then return nil, 'car not found' end
    self.lastCarIndex = idx
    local fwd, up = car.look, car.up
    local right = fwd:clone():cross(up):normalize() * -1 -- AC: cross(look, up) points left
    local function toWorld(o) return car.position + right * o[1] + up * o[2] + fwd * o[3] end
    local pos = toWorld(p.offset)
    local tgt = toWorld(p.target)
    local camUp = (up * p.rollFollow + vec3(0, 1, 0) * (1 - p.rollFollow)):normalize()
    self.lastPoseCache = { position = pos, look = tgt - pos, up = camUp, fov = p.fov }
    return self.lastPoseCache
  end
  function self.status() return { shot_type = M.name, car = self.lastCarIndex, params = self.params } end
  return self
end

return M
