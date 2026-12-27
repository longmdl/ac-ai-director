-- Game end of the bridge. UE4SS Lua has no networking, so messages are files in acc/ipc, one JSON object
-- each, written as .tmp and renamed, so a half-written message is never read. python/acc_relay.py carries them
-- to the bridge's /game/poll. The messages are exactly those of the AC app.
--   <session>-in-00000001.json   commands for the game, numbered without gaps (one failed open per idle frame)
--   <session>-out-00000001.json  results, events and state from the game
local json = require('accdir.json')
local M = {}
M.__index = M

function M.open(dir, app, version, protocol)
  local self = setmetatable({ dir = dir, nextIn = 1, nextOut = 1, errors = 0 }, M)
  self.sid = string.format('%d%04d', os.time(), math.floor(os.clock() * 1000) % 10000)
  self:send({ type = 'hello', app = app, version = version, protocol = protocol })
  return self
end

function M:send(msg)
  msg.sid, msg.next_in = self.sid, self.nextIn
  local base = string.format('%s/%s-out-%08d', self.dir, self.sid, self.nextOut)
  local f = io.open(base .. '.tmp', 'wb')
  if not f then self.errors = self.errors + 1; return false end
  f:write(json.encode(msg))
  f:close()
  if not os.rename(base .. '.tmp', base .. '.json') then self.errors = self.errors + 1; return false end
  self.nextOut = self.nextOut + 1
  return true
end

---Call once per frame. Commands past their expiry (the caller has already had a timeout) are dropped.
function M:poll(handler, limit)
  for _ = 1, limit or 8 do
    local path = string.format('%s/%s-in-%08d.json', self.dir, self.sid, self.nextIn)
    local f = io.open(path, 'rb')
    if not f then return end
    local raw = f:read('*a')
    f:close()
    os.remove(path)
    self.nextIn = self.nextIn + 1
    local ok, msg = pcall(json.decode, raw)
    if not ok or type(msg) ~= 'table' then self.errors = self.errors + 1
    elseif not (msg.expires and os.time() > msg.expires) then handler(msg) end
  end
end

---Same envelope as handleMessage in the AC app's director.lua.
function M:dispatcher(handlers)
  return function (msg)
    if msg.cmd == nil then return end
    local reply = { type = 'result', id = msg.id, cmd = msg.cmd }
    local h = handlers[msg.cmd]
    if not h then reply.ok, reply.error = false, 'unknown command: ' .. tostring(msg.cmd)
    else
      local ok, r = pcall(h, msg.params or {})
      reply.ok = ok
      if ok then reply.data = r else reply.error = tostring(r) end
    end
    self:send(reply)
  end
end

return M
