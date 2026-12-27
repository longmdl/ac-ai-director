-- The part of CSP's vec3 that our AC spring.lua and rig_math.lua use, so both run unchanged outside AC.
-- As in CSP, set / normalize / cross change the vector itself and return it.
local V = {}
V.__index = V
local function new(x, y, z) return setmetatable({ x = x or 0, y = y or 0, z = z or 0 }, V) end
function V:clone() return new(self.x, self.y, self.z) end
function V:set(x, y, z)
  if type(x) == 'table' then x, y, z = x.x, x.y, x.z end
  self.x, self.y, self.z = x, y, z
  return self
end
function V:distance(b) return (self - b):length() end
function V:dot(b) return self.x * b.x + self.y * b.y + self.z * b.z end
function V:lengthSquared() return self:dot(self) end
function V:length() return math.sqrt(self:dot(self)) end
function V:normalize()
  local l = self:length()
  if l > 0 then self.x, self.y, self.z = self.x / l, self.y / l, self.z / l end
  return self
end
function V:cross(b)
  return self:set(self.y * b.z - self.z * b.y, self.z * b.x - self.x * b.z, self.x * b.y - self.y * b.x)
end
function V.__add(a, b) return new(a.x + b.x, a.y + b.y, a.z + b.z) end
function V.__sub(a, b) return new(a.x - b.x, a.y - b.y, a.z - b.z) end
function V.__unm(a) return new(-a.x, -a.y, -a.z) end
function V.__mul(a, b)
  if type(a) == 'number' then a, b = b, a end
  if type(b) == 'number' then return new(a.x * b, a.y * b, a.z * b) end
  return new(a.x * b.x, a.y * b.y, a.z * b.z)
end
function V.__div(a, b) return new(a.x / b, a.y / b, a.z / b) end
return new
