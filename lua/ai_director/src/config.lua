-- Static configuration for the AI Director app.
-- The bridge host is hard-locked to loopback. Do not change it to 0.0.0.0 or a LAN address.

local M = {}

M.VERSION = '0.2.0'
M.PROTOCOL = 1

M.BRIDGE_HOST = '127.0.0.1'
M.BRIDGE_PORT = 9787

M.WS_URL = string.format('ws://%s:%d/game', M.BRIDGE_HOST, M.BRIDGE_PORT)
M.HTTP_BASE = string.format('http://%s:%d/game', M.BRIDGE_HOST, M.BRIDGE_PORT)

-- HTTP long-poll fallback cadence (only used if web.socket is unavailable in this CSP build).
M.POLL_INTERVAL = 0.1

-- How often a compact state heartbeat is pushed to the bridge (seconds).
M.STATE_INTERVAL = 0.5

-- Seconds between reconnect attempts when the bridge is down.
M.RECONNECT_DELAY = 2.0

return M
