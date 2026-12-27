-- ACCDev: developer helper, OFF by default (mods.txt). Runs one of our own scripts without restarting the game.
-- Trigger: acc/ipc/dev.go holding a file name inside acc (letters, digits, _ and / only, no "..").
-- The script may call LoopInGameThreadAfterFrames(1, f) as a mod does: f replaces the function of the script before it.
-- Offline replays only, camera only, as for the other mods.
local config = require('accdir.config')
local log = require('accdir.log')('dev')
local GO = config.IPC .. '/dev.go'
local loop, failures, frame = nil, 0, 0
local realLoop = LoopInGameThreadAfterFrames

local function run(name)
  assert(name and name:match('^[%w_/]+%.lua$'), 'bad script name')
  for k in pairs(package.loaded) do
    if k:match('^accdir%.') and k ~= 'accdir.config' or k:match('^src/') then package.loaded[k] = nil end
  end
  loop, failures = nil, 0
  local chunk = assert(loadfile(config.ROOT .. '/' .. name))
  LoopInGameThreadAfterFrames = function (_, f) loop = f; return 1 end
  local ok, err = pcall(chunk)
  LoopInGameThreadAfterFrames = realLoop
  assert(ok, err)
  return name
end

if EngineTickAvailable then
  realLoop(1, function ()
    if loop and failures < 5 then
      local ok, err = pcall(loop)
      if not ok then failures = failures + 1; log.write('loop', 'ERROR', tostring(err)) end
    end
    frame = frame + 1
    if frame % 30 ~= 0 then return end
    local f = io.open(GO, 'r')
    if not f then return end
    local want = (f:read('*a') or ''):match('^%s*(%S+)')
    f:close(); os.remove(GO)
    log.step('run', function () return run(want) end)
  end)
  log.write('load', 'OK', { trigger = GO })
else log.write('load', 'ERROR', 'no EngineTick hook') end
