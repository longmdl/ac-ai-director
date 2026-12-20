-- Post effects applied to whatever pose the active shot produced.
--   shake : handheld / helicopter camera shake. Sum of incommensurate sines (smooth, never
--           repeats visibly), on sim time so a paused frame stays frozen and slow-mo shakes slowly.
--   punch : momentary FOV kick that decays (impact / gear-shift accent).

local rm = require('src/rig_math')

local M = {}
local cfg = { shake = 0, shakeFrequency = 1.2, shakePosition = 0.0, punch = 0, punchDecay = 0.25 }
local t = 0
local punchLeft = 0

local LIMITS = { shake = { 0, 10 }, shakeFrequency = { 0.05, 20 }, shakePosition = { 0, 2 }, punchDecay = { 0.02, 5 } }

function M.configure(p)
  if type(p) ~= 'table' then error('params must be an object') end
  for k, val in pairs(p) do
    if k == 'punch' then
      if type(val) ~= 'number' then error('punch must be a number (deg of FOV)') end
      punchLeft = math.clamp(val, -40, 40)
    elseif LIMITS[k] then
      if type(val) ~= 'number' then error(k .. ' must be a number') end
      cfg[k] = math.clamp(val, LIMITS[k][1], LIMITS[k][2])
    else
      error('unknown fx param: ' .. tostring(k))
    end
  end
  return M.state()
end

function M.state()
  return { shake = cfg.shake, shakeFrequency = cfg.shakeFrequency, shakePosition = cfg.shakePosition, punchDecay = cfg.punchDecay }
end

local function noise(x, seed)
  return (math.sin(x * 1.0 + seed) * 0.5 + math.sin(x * 2.37 + seed * 1.7) * 0.3 + math.sin(x * 5.13 + seed * 2.9) * 0.2)
end

---Modifies `pose` in place. dt = sim time step (0 when paused).
function M.apply(pose, dt)
  if dt > 0 then t = t + dt end
  if punchLeft ~= 0 and dt > 0 then
    punchLeft = punchLeft * math.exp(-dt / cfg.punchDecay)
    if math.abs(punchLeft) < 0.05 then punchLeft = 0 end
  end
  if cfg.shake <= 0 and cfg.shakePosition <= 0 and punchLeft == 0 then return pose end
  local out = { position = pose.position:clone(), look = pose.look:clone(), up = pose.up:clone(),
    fov = pose.fov, dofDistance = pose.dofDistance }
  local x = t * cfg.shakeFrequency * math.pi * 2
  if cfg.shake > 0 then
    local fr = rm.frame(out.look, out.up)
    local yaw, pitch, roll = noise(x, 0.0) * cfg.shake, noise(x, 4.1) * cfg.shake, noise(x, 9.3) * cfg.shake * 0.5
    out.look = rm.yawPitch(fr, yaw, pitch)
    local r = math.rad(roll)
    local left = fr.right * -1
    out.up = fr.up * math.cos(r) + left * math.sin(r)
  end
  if cfg.shakePosition > 0 then
    local fr = rm.frame(out.look, out.up)
    out.position = out.position + fr.right * (noise(x * 0.7, 2.2) * cfg.shakePosition) +
        fr.up * (noise(x * 0.7, 6.6) * cfg.shakePosition)
  end
  if punchLeft ~= 0 and out.fov then out.fov = math.clamp(out.fov + punchLeft, 2, 120) end
  return out
end

return M
