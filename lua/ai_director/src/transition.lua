-- Dip-to-colour transitions (DroneCamPro fades to black when switching cars).
-- The overlay is drawn from script.fullscreenUI; the state machine runs on real time.

local M = {}
local st = nil -- { colour, half, alpha, phase = 'out'|'in', onBlack }

function M.begin(kind, duration, onBlack)
  local colour = kind == 'dip_white' and rgbm(1, 1, 1, 1) or rgbm(0, 0, 0, 1)
  st = { colour = colour, half = math.max(0.05, (duration or 0.6) / 2), alpha = st and st.alpha or 0, phase = 'out', onBlack = onBlack }
end

function M.busy() return st ~= nil end

function M.update(realDt)
  if not st then return end
  if st.phase == 'out' then
    st.alpha = math.min(1, st.alpha + realDt / st.half)
    if st.alpha >= 1 then
      local cb = st.onBlack
      st.onBlack = nil
      st.phase = 'in'
      if cb then
        local ok, err = pcall(cb)
        if not ok then ac.log('[ai_director] transition callback failed: ' .. tostring(err)) end
      end
    end
  else
    st.alpha = math.max(0, st.alpha - realDt / st.half)
    if st.alpha <= 0 then st = nil end
  end
end

function M.alpha() return st and st.alpha or 0 end

function M.draw()
  if not st or st.alpha <= 0 then return end
  local c = st.colour
  local size = ac.getUI and ac.getUI().windowSize
  if size and ui and ui.drawRectFilled then
    ui.drawRectFilled(vec2(0, 0), size, rgbm(c.r or 0, c.g or 0, c.b or 0, st.alpha))
  end
end

return M
