-- ACC reports and accepts replay time in whole seconds only (measured 2026-12-27). A jump to second n lands on the
-- next frame, always at the same place, and the clock ticks exactly when n + 1 is reached. So: start from a jump,
-- count frame time while the replay plays, and check the count at every tick.
-- raw = { read() -> whole seconds, seek(n), pause(bool) }
local M = {}

function M.new(raw, length)
  local self = { coarse = true, worst_tick_error = 0, ticks = 0 }
  local fine, synced, paused, pending = raw.read(), false, nil, nil
  local seen = fine

  function self.length() return length end
  function self.whole() return raw.read() end
  function self.time() return pending and -1 or fine end      -- -1 = the jump has not landed yet
  function self.synced() return synced end
  function self.seek(s)
    local n = math.floor(s + 1e-6)
    raw.seek(n)
    pending = n
  end
  function self.pause(p) raw.pause(p); paused = p end

  ---Once per rendered frame, before the director. dt = real seconds since the last frame.
  function self.tick(dt)
    local r = raw.read()
    if pending then
      if r == pending then fine, seen, synced, pending = r, r, true, nil end
      return
    end
    if paused then return end
    if r == seen then
      fine = math.min(fine + dt, r + 1)                        -- also stops the count when ACC reaches the end
    elseif r == seen + 1 then
      if synced then
        self.ticks = self.ticks + 1
        self.worst_tick_error = math.max(self.worst_tick_error, math.abs(fine + dt - r))
      end
      fine = synced and math.max(fine + dt, r) or r
      synced = true
    else fine, synced = r, false end                           -- someone else jumped
    seen = r
  end
  return self
end

return M
