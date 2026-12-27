-- Camera hold: freezes the camera where it is, in the world or relative to a car, while the shot keeps running underneath.
-- Letting go eases back into the running shot.

local rm = require('src/rig_math')
local M = {}
local h = nil          -- {mode, car, pose, l = {pos, look, up}}
local back = nil       -- {pose, t, time}

local function carFrame(i)
  local car = ac.getCar(i)
  if not car then return nil end
  return rm.frame(rm.flat(car.look) or vec3(0, 0, 1), rm.UP), car.position
end

local function copy(p) return { position = p.position:clone(), look = p.look:clone(), up = p.up:clone(), fov = p.fov, dofDistance = p.dofDistance } end

function M.start(pose, mode, car)
  mode = mode or 'world'
  if mode ~= 'world' and mode ~= 'car' then error('mode must be world or car') end
  local new = { mode = mode, car = car, pose = copy(pose) }
  if mode == 'car' then
    local fr, o = carFrame(car)
    if not fr then error('car ' .. tostring(car) .. ' not found') end
    new.l = { pos = rm.toLocal(fr, o, pose.position), look = rm.dirToLocal(fr, pose.look), up = rm.dirToLocal(fr, pose.up) }
  end
  h, back = new, nil
end

function M.stop(time)
  if not h then return end
  back = h.last and { pose = h.last, t = 0, time = math.clamp(time or 1, 0, 10) } or nil
  h = nil
end

function M.clear() h, back = nil, nil end
function M.active() return h and h.mode or nil end

---The pose to show instead of the shot's own one.
function M.apply(pose, dt)
  if h then
    local p = copy(h.pose)
    if h.l then
      local fr, o = carFrame(h.car)
      if fr then p.position, p.look, p.up = rm.toWorld(fr, o, h.l.pos), rm.dirToWorld(fr, h.l.look), rm.dirToWorld(fr, h.l.up) end
    end
    h.last = p
    return p
  end
  if back then
    back.t = back.t + dt
    if back.t >= back.time then back = nil; return pose end
    local u = rm.ease('smooth', back.t / back.time)
    local p = copy(back.pose)
    p.position:lerp(pose.position, u)
    p.look = p.look:normalize():lerp(pose.look:clone():normalize(), u)
    if p.look:lengthSquared() < 1e-6 then p.look = pose.look:clone() end
    p.look:normalize()
    p.up = p.up:lerp(pose.up, u):normalize()
    p.fov = p.fov and pose.fov and p.fov + (pose.fov - p.fov) * u or pose.fov
    p.dofDistance = pose.dofDistance
    return p
  end
  return pose
end

return M
