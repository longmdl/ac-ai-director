-- Local bridge client. CSP Lua cannot listen on a port, so the game dials OUT to the Python
-- bridge, which is bound to 127.0.0.1 only. Commands flow server -> game, results flow back.
--
-- Primary transport: WebSocket (web.socket). Fallback: HTTP polling (web.request), used
-- automatically if this CSP build has no web.socket.

local config = require('src/config')

local M = {}

local state = {
  transport = nil,      -- 'websocket' | 'http'
  connected = false,
  socket = nil,
  lastError = nil,
  reconnectAt = 0,
  pollAt = 0,
  pollInFlight = false,
  outbox = {},          -- http fallback: messages waiting to be POSTed
  received = 0,
  sent = 0,
}

local onMessage = function (_) end

local function now()
  return os.preciseClock()
end

local function decode(raw)
  if type(raw) ~= 'string' or #raw == 0 then return nil end
  local ok, data = pcall(JSON.parse, raw)
  if ok and type(data) == 'table' then return data end
  return nil
end

local function dispatch(raw)
  local msg = decode(raw)
  if msg == nil then
    state.lastError = 'invalid JSON from bridge'
    return
  end
  state.received = state.received + 1
  onMessage(msg)
end

-- ---------------------------------------------------------------- WebSocket

local function openWebSocket()
  state.transport = 'websocket'
  state.lastError = nil
  local ok, sockOrErr = pcall(web.socket, config.WS_URL, function (data)
    if not state.connected then
      state.connected = true
    end
    dispatch(data)
  end, {
    encoding = 'utf8',
    reconnect = true,
    onError = function (err)
      state.connected = false
      state.lastError = tostring(err)
    end,
    onClose = function (reason)
      state.connected = false
      state.socket = nil
      state.lastError = reason and ('closed: ' .. tostring(reason)) or 'closed'
      state.reconnectAt = now() + config.RECONNECT_DELAY
    end,
  })
  if not ok then
    state.lastError = tostring(sockOrErr)
    state.socket = nil
    state.reconnectAt = now() + config.RECONNECT_DELAY
    return
  end
  state.socket = sockOrErr
  -- Announce ourselves; the server replies with a hello_ack which flips `connected`.
  M.send({ type = 'hello', app = 'ai_director', version = config.VERSION, protocol = config.PROTOCOL })
end

-- ---------------------------------------------------------------- HTTP fallback

local function httpPoll()
  if state.pollInFlight then return end
  state.pollInFlight = true

  local batch = state.outbox
  state.outbox = {}
  local body = JSON.stringify({ messages = batch })

  web.request('POST', config.HTTP_BASE .. '/poll', { ['Content-Type'] = 'application/json' }, body,
    function (err, response)
      state.pollInFlight = false
      if err or response == nil or response.status ~= 200 then
        state.connected = false
        state.lastError = err and tostring(err) or ('HTTP ' .. tostring(response and response.status))
        -- Keep unsent messages (bounded) for the next attempt.
        for i = 1, math.min(#batch, 50) do table.insert(state.outbox, i, batch[i]) end
        state.pollAt = now() + config.RECONNECT_DELAY
        return
      end
      state.connected = true
      state.lastError = nil
      local data = decode(response.body)
      if data and type(data.commands) == 'table' then
        for _, cmd in ipairs(data.commands) do
          state.received = state.received + 1
          onMessage(cmd)
        end
      end
    end)
end

-- ---------------------------------------------------------------- public API

---@param handler fun(msg: table)
function M.init(handler)
  onMessage = handler
  if web and web.socket then
    openWebSocket()
  else
    state.transport = 'http'
    M.send({ type = 'hello', app = 'ai_director', version = config.VERSION, protocol = config.PROTOCOL })
  end
end

function M.markConnected()
  state.connected = true
end

---@param msg table
function M.send(msg)
  local ok, raw = pcall(JSON.stringify, msg)
  if not ok then
    state.lastError = 'failed to encode message: ' .. tostring(raw)
    return
  end
  if state.transport == 'websocket' then
    if state.socket then
      local sent = pcall(state.socket, raw)
      if sent then state.sent = state.sent + 1 end
    end
  else
    if #state.outbox < 200 then
      table.insert(state.outbox, msg)
      state.sent = state.sent + 1
    end
  end
end

function M.update()
  local t = now()
  if state.transport == 'websocket' then
    if state.socket == nil and t >= state.reconnectAt then
      openWebSocket()
    end
  elseif state.transport == 'http' then
    if t >= state.pollAt then
      state.pollAt = t + config.POLL_INTERVAL
      httpPoll()
    end
  end
end

function M.shutdown()
  if state.socket then
    pcall(state.socket.close)
    state.socket = nil
  end
  state.connected = false
end

function M.status()
  return {
    transport = state.transport,
    connected = state.connected,
    url = state.transport == 'websocket' and config.WS_URL or config.HTTP_BASE,
    lastError = state.lastError,
    received = state.received,
    sent = state.sent,
  }
end

return M
