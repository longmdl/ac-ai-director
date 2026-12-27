-- Jumps through the whole replay second by second and logs where every car is. Moves no camera.
local R = require('accdir.reflect')
local log = require('accdir.log')('scan')
local pc
for _, c in ipairs(R.all('PlayerController')) do if R.valid(c.PlayerCameraManager) then pc = c end end
local total = pc:GetCurrentReplayTotalTimeInSeconds()
local cars = R.all('CarAvatar')
table.sort(cars, function (a, b) return R.fullName(a) < R.fullName(b) end)
local names = {}
for i, c in ipairs(cars) do names[i] = R.name(c) end
log.write('cars', 'OK', { total = total, names = names })
pc:SetCurrentReplayPausedState(true)
local s, wait = 0, 0
pc:SetCurrentReplayTimeToSeconds(0)
LoopInGameThreadAfterFrames(1, function ()
  if not s then return end
  wait = wait + 1
  if wait < 3 then return end
  if pc:GetCurrentReplayCurrentTimeInSeconds() ~= s and wait < 100 then return end
  local row = { s = s, clock = pc:GetCurrentReplayCurrentTimeInSeconds(), c = {} }
  for i, c in ipairs(cars) do
    local p, r = c:K2_GetActorLocation(), c:K2_GetActorRotation()
    row.c[i] = { math.floor(p.X), math.floor(p.Y), math.floor(p.Z), math.floor(r.Yaw * 10) / 10,c:GetNormalizedSplinePosition() }
  end
  log.write('row', 'ROW', row)
  s, wait = s + 1, 0
  if s >= total then s = nil; log.write('done', 'OK'); return end
  pc:SetCurrentReplayTimeToSeconds(s)
end)

