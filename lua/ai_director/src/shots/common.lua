-- Shared helpers for shots.
local M = {}

function M.merge(name, DEFAULTS, LIMITS, base, params)
  local out = {}
  for k, v in pairs(base) do out[k] = v end
  if params == nil then return out end
  if type(params) ~= 'table' then return nil, 'params must be an object' end
  for k, v in pairs(params) do
    if DEFAULTS[k] == nil then return nil, 'unknown ' .. name .. ' param: ' .. tostring(k) end
    local expected = type(DEFAULTS[k])
    if type(v) ~= expected then return nil, string.format('param %s must be a %s', k, expected) end
    local lim = LIMITS[k]
    if lim then v = math.clamp(v, lim[1], lim[2]) end
    if k == 'car' then v = math.floor(v) end
    out[k] = v
  end
  return out
end

function M.car(idx)
  if idx == nil or idx < 0 then idx = ac.getSim().focusedCar end
  if idx == nil or idx < 0 then idx = 0 end
  return ac.getCar(idx), idx
end

function M.v3(t) return vec3(t[1], t[2], t[3]) end

return M
