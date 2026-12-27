-- Paths and constants. Everything stays inside the acc folder; nothing is written to the game folder.
local ROOT = (os.getenv and os.getenv('ACC_APP_DIR')) or require('accdir.root')      -- root.lua is written by setup_ue4ss.py
return {
  ROOT = ROOT,
  IPC = ROOT .. '/ipc',
  LOGS = ROOT .. '/logs',
  VERSION = '0.0.1',
  PROTOCOL = 1,          -- same protocol number as the AC app
}
