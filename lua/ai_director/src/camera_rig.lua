-- Owns the grabbed camera: acquisition, smooth blend in/out (ownShare), and applying a pose each frame.
-- Shots never touch ac.GrabbedCamera directly; they return a pose table and the rig applies it.

local M = {}

---@type ac.GrabbedCamera|nil
local camera = nil
local share = 0          -- current ownShare (0 = AC camera, 1 = ours)
local shareTarget = 0
local blendTime = 0.6    -- seconds for a full 0..1 blend
local lastError = nil

function M.isHeld()
  return camera ~= nil and camera:active()
end

function M.lastError()
  return lastError
end

function M.share()
  return share
end

---Grabs the camera if not already held. Returns true on success.
---@param blendIn number @Seconds to blend from AC's camera into ours.
function M.acquire(blendIn)
  blendTime = math.max(0.0, blendIn or 0.6)
  shareTarget = 1
  if M.isHeld() then return true end
  local cam, err = ac.grabCamera('AI Director: scripted cinematic shot')
  if cam == nil then
    lastError = err or 'ac.grabCamera() returned nil'
    camera = nil
    return false, lastError
  end
  camera = cam
  lastError = nil
  share = blendTime > 0 and 0 or 1
  camera.ownShare = share
  return true
end

---Starts blending back to AC's camera; the camera is disposed once fully blended out.
---@param blendOut number
function M.release(blendOut)
  if not M.isHeld() then
    camera = nil
    share, shareTarget = 0, 0
    return
  end
  blendTime = math.max(0.0, blendOut or 0.6)
  shareTarget = 0
  if blendTime == 0 then M.disposeNow() end
end

function M.disposeNow()
  if camera ~= nil then
    pcall(function () camera:dispose() end)
  end
  camera = nil
  share, shareTarget = 0, 0
end

---Where the AC camera currently is (useful to start a shot's springs from the current view).
---@return vec3|nil position, vec3|nil look
function M.originalPose()
  if M.isHeld() then
    return camera.transformOriginal.position:clone(), camera.transformOriginal.look:clone()
  end
  local sim = ac.getSim()
  if sim and sim.cameraPosition then
    return sim.cameraPosition:clone(), (sim.cameraLook and sim.cameraLook:clone()) or nil
  end
  return nil, nil
end

---Advances the blend. Returns false once the camera has been fully released.
---@param dt number @Real (wall-clock) delta time, so blends still finish while the replay is paused.
function M.tick(dt)
  if camera == nil then return false end
  if not camera:active() then
    -- Something else took the camera from us (another script, or AC reset it).
    lastError = 'camera was released externally'
    camera = nil
    share, shareTarget = 0, 0
    return false
  end
  local step = blendTime > 0 and dt / blendTime or 1
  if share < shareTarget then
    share = math.min(shareTarget, share + step)
  elseif share > shareTarget then
    share = math.max(shareTarget, share - step)
  end
  -- Smoothstep easing on the blend so cuts in/out don't feel linear.
  local eased = share * share * (3 - 2 * share)
  camera.ownShare = eased
  if share <= 0 and shareTarget <= 0 then
    M.disposeNow()
    return false
  end
  return true
end

---@class CameraPose
---@field position vec3
---@field look vec3 @Direction (does not need to be normalized).
---@field up vec3
---@field fov number|nil @Vertical FOV in degrees.
---@field dofDistance number|nil @Focus distance in meters (nil disables DOF).

---@param pose CameraPose
function M.apply(pose)
  if camera == nil then return end
  local t = camera.transform
  t.position:set(pose.position)
  t.look:set(pose.look)
  t.up:set(pose.up)
  camera:normalize()
  if pose.fov then camera.fov = pose.fov end
  if pose.dofDistance and pose.dofDistance > 0 then
    camera.dofFactor = 1
    camera.dofDistance = pose.dofDistance
  else
    camera.dofFactor = 0
  end
end

return M
