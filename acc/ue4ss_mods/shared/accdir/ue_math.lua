-- Between the director space of our AC shots and Unreal.
--   director (AC): metres, X right, Y up, Z forward when heading 0
--   Unreal:        centimetres, X forward, Y right, Z up
-- Both are left-handed, so this is a pure relabelling of axes: nothing is mirrored.
local M = {}
local atan2 = math.atan2 or math.atan   -- Lua 5.4 has the two-argument math.atan

function M.posToUE(p) return { X = p.z * 100, Y = p.x * 100, Z = p.y * 100 } end
function M.posFromUE(p) return { x = p.Y / 100, y = p.Z / 100, z = p.X / 100 } end
function M.dirToUE(d) return { X = d.z, Y = d.x, Z = d.y } end
function M.dirFromUE(d) return { x = d.Y, y = d.Z, z = d.X } end

local function norm(v)
  local l = math.sqrt(v.X * v.X + v.Y * v.Y + v.Z * v.Z)
  if l < 1e-9 then return nil end
  return { X = v.X / l, Y = v.Y / l, Z = v.Z / l }
end
local function cross(a, b)
  return { X = a.Y * b.Z - a.Z * b.Y, Y = a.Z * b.X - a.X * b.Z, Z = a.X * b.Y - a.Y * b.X }
end

---Unreal rotator (degrees) for a camera looking along `look` with `up` roughly up; both in Unreal axes.
---Straight-down shots (our overhead lesson shots) take their heading from `up`.
function M.rotator(look, up)
  local f = norm(look)
  if not f then return nil end
  local r = norm(cross(up, f))            -- right = up x forward in Unreal's axes
  if not r then r = norm(cross({ X = 1, Y = 0, Z = 0 }, f)) or { X = 0, Y = 1, Z = 0 } end
  local u = cross(f, r)
  local cp = math.sqrt(f.X * f.X + f.Y * f.Y)
  local pitch = math.deg(atan2(f.Z, cp))
  if cp < 1e-6 then
    local s = f.Z > 0 and -1 or 1
    return { Pitch = pitch, Yaw = math.deg(atan2(s * u.Y, s * u.X)), Roll = 0 }
  end
  return { Pitch = pitch, Yaw = math.deg(atan2(f.Y, f.X)), Roll = math.deg(atan2(-r.Z, u.Z)) }
end

---Axes of an Unreal rotator (same formulas as FRotationMatrix): forward, right, up.
function M.axes(rot)
  local p, y, r = math.rad(rot.Pitch), math.rad(rot.Yaw), math.rad(rot.Roll)
  local sp, cp, sy, cy, sr, cr = math.sin(p), math.cos(p), math.sin(y), math.cos(y), math.sin(r), math.cos(r)
  return { X = cp * cy, Y = cp * sy, Z = sp },
    { X = sr * sp * cy - cr * sy, Y = sr * sp * sy + cr * cy, Z = -sr * cp },
    { X = -(cr * sp * cy + sr * sy), Y = cy * sr - cr * sp * sy, Z = cr * cp }
end

---AC shots use a vertical FOV; Unreal cameras normally use a horizontal one. Degrees, aspect = width / height.
function M.hfov(vfov, aspect) return math.deg(2 * math.atan(math.tan(math.rad(vfov) / 2) * aspect)) end
function M.vfov(hfov, aspect) return math.deg(2 * math.atan(math.tan(math.rad(hfov) / 2) / aspect)) end

---A pose from our shots {position, look, up, fov} -> Unreal location, rotation, horizontal FOV.
function M.poseToUE(pose, aspect)
  return M.posToUE(pose.position), M.rotator(M.dirToUE(pose.look), M.dirToUE(pose.up)), M.hfov(pose.fov or 60, aspect)
end

return M
