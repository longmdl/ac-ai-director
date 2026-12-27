-- Schema-driven param validation shared by the newer shots.
-- A schema maps each param name to a spec:
--   { default = <value>, min = n, max = n }        number (clamped)
--   { default = <value>, int = true }              integer number
--   { default = 'a', enum = { 'a', 'b' } }         string from a fixed set
--   { default = true }                             boolean
--   { default = {x, y, z}, vec = 3 }               array of 3 numbers (JSON [x, y, z])
--   { default = {}, list = validatorFn }           array, validated by the shot
-- Unknown params and wrong types are rejected; numbers are clamped.

local M = {}

local function copy(v)
  if type(v) ~= 'table' then return v end
  local out = {}
  for k, x in pairs(v) do out[k] = copy(x) end
  return out
end
M.copy = copy

local function equal(a, b)
  if type(a) ~= type(b) then return false end
  if type(a) ~= 'table' then return a == b end
  for k, v in pairs(a) do if not equal(v, b[k]) then return false end end
  for k in pairs(b) do if a[k] == nil then return false end end
  return true
end
M.equal = equal

function M.defaults(schema)
  local out = {}
  for k, spec in pairs(schema) do out[k] = copy(spec.default) end
  return out
end

local function checkOne(shotName, k, spec, v)
  local expected = type(spec.default)
  if spec.vec then
    if type(v) ~= 'table' or #v ~= spec.vec then
      return nil, string.format('param %s must be an array of %d numbers', k, spec.vec)
    end
    local out = {}
    for i = 1, spec.vec do
      if type(v[i]) ~= 'number' or v[i] ~= v[i] then
        return nil, string.format('param %s[%d] must be a number', k, i)
      end
      out[i] = math.clamp(v[i], spec.min or -10000, spec.max or 10000)
    end
    return out
  end
  if spec.list then
    if type(v) ~= 'table' then return nil, string.format('param %s must be an array', k) end
    return spec.list(v)
  end
  if type(v) ~= expected then
    return nil, string.format('param %s must be a %s', k, expected)
  end
  if expected == 'number' then
    if v ~= v then return nil, string.format('param %s is NaN', k) end
    if spec.min then v = math.max(spec.min, v) end
    if spec.max then v = math.min(spec.max, v) end
    if spec.int then v = math.floor(v) end
  elseif expected == 'string' and spec.enum then
    local ok = false
    for _, e in ipairs(spec.enum) do if e == v then ok = true end end
    if not ok then
      return nil, string.format('param %s must be one of: %s', k, table.concat(spec.enum, ', '))
    end
  end
  return v
end

---Validates `params` and merges them over `base`. Returns a new table, or nil + error.
function M.merge(shotName, schema, base, params)
  local out = copy(base)
  if params == nil then return out end
  if type(params) ~= 'table' then return nil, 'params must be an object' end
  for k, v in pairs(params) do
    local spec = schema[k]
    if spec == nil then return nil, string.format('unknown %s param: %s', shotName, tostring(k)) end
    local value, err = checkOne(shotName, k, spec, v)
    if value == nil then return nil, err end
    out[k] = value
  end
  return out
end

---JSON-friendly description of a schema (for get_shot_defaults / the LLM).
function M.describe(schema)
  local out = {}
  for k, spec in pairs(schema) do
    out[k] = { default = spec.default, min = spec.min, max = spec.max, enum = spec.enum, doc = spec.doc }
  end
  return out
end

---Builds a standard shot module table from a schema.
function M.shotModule(name, schema)
  local mod = { name = name, schema = schema }
  mod.defaults = M.defaults(schema)
  function mod.mergeParams(base, params) return M.merge(name, schema, base, params) end
  return mod
end

function M.vec(a) return vec3(a[1], a[2], a[3]) end

return M
