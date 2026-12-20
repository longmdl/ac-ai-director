-- trackside: broadcast-style camera at a fixed world position that pans with the car and zooms so the car
-- keeps a constant size in frame (frameWidth metres of world across the vertical FOV at the car's distance).
-- Optional slow dolly from `eye` to `eye2` over the shot (both world coordinates, AC axes: y up).

local spring = require('src/spring')
local common = require('src/shots/common')

local DEFAULTS = {
  car = -1,
  eye = { 0, 0, 0 },
  eye2 = { 0, 0, 0 },     -- same as eye (or all zero) = static
  dolly = 0.0,            -- s of replay time to travel eye -> eye2
  frameHeight = 7.0,      -- metres of world spanned vertically at the car (smaller = tighter)
  minFov = 3.0,
  maxFov = 60.0,
  lookHeight = 0.6,
  lookLead = 0.12,        -- s of velocity lead on the aim point (keeps the car slightly behind centre)
  lookSmoothing = 0.10,
  fovSmoothing = 0.25,
  dof = false,
}
local LIMITS = {
  dolly = { 0, 120 }, frameHeight = { 0.5, 400 }, minFov = { 1, 120 }, maxFov = { 1, 120 },
  lookHeight = { -2, 10 }, lookLead = { -2, 2 }, lookSmoothing = { 0.01, 5 }, fovSmoothing = { 0.01, 5 },
}

local M = { name = 'trackside', defaults = DEFAULTS }

function M.mergeParams(base, params) return common.merge(M.name, DEFAULTS, LIMITS, base, params) end

function M.new(params)
  local self = { params = params, aim = spring.Spring3(), fov = spring.Spring1(), age = 0, lastCarIndex = nil }
  function self.setParams(p) self.params = p end
  function self.update(simDt, realDt)
    local p = self.params
    local car, idx = common.car(p.car)
    if car == nil then return nil, 'car not found' end
    self.lastCarIndex = idx
    self.age = self.age + simDt
    local eye = common.v3(p.eye)
    local e2 = common.v3(p.eye2)
    if p.dolly > 0 and e2:lengthSquared() > 0 then
      local u = math.clamp(self.age / p.dolly, 0, 1)
      u = u * u * (3 - 2 * u)
      eye = eye + (e2 - eye) * u
    end
    local tgt = car.position + vec3(0, p.lookHeight, 0) + car.velocity * p.lookLead
    local dt = simDt > 0 and simDt or 0
    local aim = self.aim:update(tgt, p.lookSmoothing, dt)
    local dist = aim:distance(eye)
    local fovT = math.deg(2 * math.atan(p.frameHeight * 0.5 / math.max(0.1, dist)))
    fovT = math.clamp(fovT, p.minFov, p.maxFov)
    local fov = self.fov:update(fovT, p.fovSmoothing, dt)
    self.lastPoseCache = { position = eye, look = aim - eye, up = vec3(0, 1, 0), fov = fov,
      dofDistance = p.dof and dist or nil }
    return self.lastPoseCache
  end
  function self.status() return { shot_type = M.name, car = self.lastCarIndex, params = self.params } end
  return self
end

return M
