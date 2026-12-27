-- Careful look-ups through UE4SS reflection. A getter is only called when its signature has no inputs,
-- because calling a UFunction with the wrong arguments can crash the game (pcall cannot catch that).
local M = {}

function M.valid(o)
  if o == nil then return false end
  local ok, v = pcall(function () return o:IsValid() end)
  return ok and v == true
end
function M.name(o)
  local ok, n = pcall(function () return o:GetFName():ToString() end)
  return ok and n or nil
end
function M.fullName(o)
  local ok, n = pcall(function () return o:GetFullName() end)
  return ok and n or nil
end
function M.all(class)
  local ok, t = pcall(FindAllOf, class)
  local out = {}
  if ok and t then
    for _, o in ipairs(t) do if M.valid(o) then out[#out + 1] = o end end
  end
  return out
end

---Class and parents, most derived first.
function M.chain(cls)
  local out = {}
  while M.valid(cls) and #out < 40 do
    out[#out + 1] = cls
    local ok, s = pcall(function () return cls:GetSuperStruct() end)
    cls = ok and s or nil
  end
  return out
end

---Parameters of a UFunction: list of names, without the return value.
function M.params(fn)
  local out = {}
  fn:ForEachProperty(function (p)
    local n = M.name(p)
    if n ~= 'ReturnValue' then out[#out + 1] = n end
  end)
  return out
end

---The UFunction `name` on the object's class or a parent, or nil.
function M.findFunction(obj, name)
  local found
  for _, c in ipairs(M.chain(obj:GetClass())) do
    c:ForEachFunction(function (f)
      if M.name(f) == name then found = f; return true end
    end)
    if found then return found end
  end
end

---Calls a getter that takes nothing (or only a world context). Returns ok, value-or-reason.
function M.get(obj, name, world)
  if not M.valid(obj) then return false, 'object not valid' end
  local fn = M.findFunction(obj, name)
  if not fn then return false, 'no such function' end
  local params = M.params(fn)
  if #params == 0 then return pcall(function () return obj[name](obj) end) end
  if #params == 1 and params[1]:lower():find('worldcontext', 1, true) and M.valid(world) then
    return pcall(function () return obj[name](obj, world) end)
  end
  return false, 'needs arguments: ' .. table.concat(params, ', ')
end

---Parameter names with their types, for the log only.
function M.typedParams(fn)
  local out = {}
  fn:ForEachProperty(function (p)
    local ok, t = pcall(function () return p:GetClass():GetFName():ToString() end)
    out[#out + 1] = (M.name(p) or '?') .. ':' .. (ok and t or '?')
  end)
  return table.concat(out, ', ')
end

---Functions and properties declared by one class (not its parents).
function M.describe(cls)
  local d = { class = M.fullName(cls), functions = {}, properties = {} }
  cls:ForEachFunction(function (f) d.functions[M.name(f) or '?'] = M.typedParams(f) end)
  cls:ForEachProperty(function (p)
    local ok, t = pcall(function () return p:GetClass():GetFName():ToString() end)
    d.properties[M.name(p) or '?'] = ok and t or '?'
  end)
  return d
end

---Which classes declare these functions? {function name = {UClass, ...}}.
---Looks at the live player controllers and camera managers first: in ACC (seen 2026-12-27) FindAllOf('Function')
---returns nothing, and those two classes own the replay and camera functions. The UFunction walk stays as a fallback.
function M.owners(names)
  local want, out = {}, {}
  for _, n in ipairs(names) do want[n] = true; out[n] = {} end
  local seen = {}
  local function look(obj)
    for _, c in ipairs(M.valid(obj) and M.chain(obj:GetClass()) or {}) do
      local id = M.fullName(c) or tostring(c)
      if not seen[id] then
        seen[id] = true
        c:ForEachFunction(function (f)
          local n = M.name(f)
          if want[n] then out[n][#out[n] + 1] = c end
        end)
      end
    end
  end
  for _, pc in ipairs(M.all('PlayerController')) do look(pc); look(pc.PlayerCameraManager) end
  for _, f in ipairs(M.all('Function')) do
    local n = M.name(f)
    if want[n] then
      local ok, o = pcall(function () return f:GetOuter() end)
      if ok and M.valid(o) and not seen[M.fullName(o) or ''] then out[n][#out[n] + 1] = o end
    end
  end
  return out
end

---A live instance of a class, else its default object (enough for static library functions).
function M.instance(cls)
  local list = M.all(M.name(cls))
  if list[1] then return list[1], 'instance' end
  local ok, cdo = pcall(function () return cls:GetCDO() end)
  if ok and M.valid(cdo) then return cdo, 'default object' end
end

function M.vec(v) return { v.X, v.Y, v.Z } end
function M.rot(r) return { r.Pitch, r.Yaw, r.Roll } end

---Plain value for the log.
function M.plain(v)
  local t = type(v)
  if v == nil or t == 'number' or t == 'boolean' or t == 'string' then return v end
  return M.fullName(v) or tostring(v)
end

return M
