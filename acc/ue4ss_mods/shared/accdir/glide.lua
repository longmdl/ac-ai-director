-- glide: the camera flies a path that was worked out and smoothed BEFORE the shot (tools/glide_plan.py). It never looks at the
-- car while filming, so nothing that twitches in the replay can shake it.
-- params: car (only for the log), t0 (replay s of the first point), step (s between points), pos and aim (lists of [x, y, z],
-- director metres), fov (vertical deg). Its clock adds up Unreal's own frame lengths and is never corrected during a shot:
-- a correction would be a jump.
local replay = require('src/replay')
local M = { name = 'glide', defaults = {}, schema = {} }

local function num(x) return type(x) == 'number' and x == x and math.abs(x) < 1e7 end
function M.mergeParams(_, p)
  if type(p) ~= 'table' or not (num(p.t0) and num(p.step) and p.step > 0 and num(p.fov)) then return nil, 'glide needs t0, step, fov, pos, aim' end
  if type(p.pos) ~= 'table' or type(p.aim) ~= 'table' or #p.pos ~= #p.aim or #p.pos < 4 then return nil, 'glide: pos and aim need the same length, at least 4' end
  for _, l in ipairs({ p.pos, p.aim }) do for i, v in ipairs(l) do
    if not (num(v[1]) and num(v[2]) and num(v[3])) then return nil, 'glide: point ' .. i .. ' is not [x, y, z]' end
  end end
  return { car = p.car or 0, t0 = p.t0, step = p.step, fov = p.fov, pos = p.pos, aim = p.aim, focus = 'off', target = 'body' }
end

-- goes exactly through the points (they are one frame apart and already smooth)
local function at(l, u)
  local n = #l
  u = math.max(0, math.min(n - 1.000001, u))
  local i = math.floor(u); local f = u - i
  local function g(k) return l[math.max(1, math.min(n, k + 1))] end
  local a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2)
  local w0, w1 = (-f + 2 * f ^ 2 - f ^ 3) / 2, (2 - 5 * f ^ 2 + 3 * f ^ 3) / 2
  local w2, w3 = (f + 4 * f ^ 2 - 3 * f ^ 3) / 2, (f ^ 3 - f ^ 2) / 2
  local o = {}
  for k = 1, 3 do o[k] = a[k] * w0 + b[k] * w1 + c[k] * w2 + d[k] * w3 end
  return vec3(o[1], o[2], o[3])
end

function M.new(p)
  local self = { T = nil }
  function self.setParams(q) p = q end
  function self.update()
    if replay.isLive() and replay.phase() == 'run' then
      if not self.T then self.T = replay.time() else self.T = self.T + (replay.stepDt or 1 / 60) end
    else self.T = nil end
    -- the picture being prepared is one frame later than the one that is on the screen now
    local t = (self.T or replay.time()) + (self.T and (replay.nextDt or 1 / 60) or 0)
    local u = (t - p.t0) / p.step
    local pos, aim = at(p.pos, u), at(p.aim, u)
    self.drawT = t
    return { position = pos, look = (aim - pos):normalize(), up = vec3(0, 1, 0), fov = p.fov }
  end
  function self.status() return { shot_type = 'glide', car = p.car, occluded = false, ground_clamped = false } end
  return self
end
return M
