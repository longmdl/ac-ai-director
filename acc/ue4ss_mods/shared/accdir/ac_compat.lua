-- The few AC / CSP calls our shot files use, answered from Unreal data, so those files run unchanged.
-- Everything handed to the shots is in director space (metres, Y up; see ue_math).
vec3 = vec3 or require('accdir.vec3')
math.clamp = math.clamp or function (x, a, b) return math.max(a, math.min(b, x)) end
local U = require('accdir.ue_math')

local M = { cars = {}, focused = 0, raycast = nil }
local BODY_CENTRE = 0.6      -- m above the actor origin; assumed (AC reads it from the car). Measure it in game.
local VELOCITY_LAG = 0.1     -- s, evens out uneven steps (best of 0.05 to 0.2 on a car at 240 km/h)
local MAX_SPEED = 150        -- m/s; a bigger step is a replay seek, not motion

ac = {
  getSim = function () return { focusedCar = M.focused } end,
  getCar = function (i) return M.cars[i] end,
}
-- Returns the hit distance or -1. Without a proven line trace every ray misses: the shots then keep the camera
-- above the car's own height only, and nothing pulls it out of walls.
physics = { raycastTrack = function (from, dir, len, hit) return M.raycast and M.raycast(from, dir, len, hit) or -1 end }

local function v(t) return vec3(t.x, t.y, t.z) end

---Refreshes one car from an Unreal location (cm) and rotator. dt = replay seconds since the last call, 0 when paused.
---Velocity comes from the movement, because an actor in a replay may report none.
---lead = seconds until the frame being prepared is drawn: we run before ACC moves the cars, so without it the camera
---would follow last frame's car and shake with every uneven frame.
---stepDt = Unreal's own length of the frame that made the step (exact), when known.
function M.updateCar(i, loc, rot, dt, lead, stepDt)
  local c = M.cars[i]
  if not c then
    c = { index = i, velocity = vec3(), aabbCenter = vec3(0, BODY_CENTRE, 0) }
    c.bodyTransform = { transformPoint = function (_, p) return c.position + c.up * p.y end }
    M.cars[i] = c
  end
  local pos = v(U.posFromUE(loc))
  -- The step seen now was made during the frame before, so it is divided by that frame's time, not by this one's.
  local d = stepDt or c.lastDt or dt
  c.lastDt = dt > 0 and dt or nil
  if c.seen and dt > 0 then
    local vel = (pos - c.seen) / d
    if vel:length() > MAX_SPEED then c.velocity, c.moving = vec3(), nil
    elseif c.moving then c.velocity = c.velocity + (vel - c.velocity) * math.min(1, d / VELOCITY_LAG)
    else c.velocity, c.moving = vel, true end
  end
  c.seen = pos
  if lead and lead > 0 then pos = pos + c.velocity * lead end
  local _, f, u = U.axes(rot)          -- ACC's car actors have the nose along +Y, not +X (seen 2026-12-27)
  c.position, c.look, c.up = pos, v(U.dirFromUE(f)), v(U.dirFromUE(u))
  c.speedKmh = c.velocity:length() * 3.6
  return c
end

return M
