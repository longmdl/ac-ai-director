-- Logs every car once per frame while an offline replay plays. Read only: getters without arguments, nothing is set.
-- The values are what ACC's own car object answers. Whether ACC fills them in for other cars in a replay is checked
-- afterwards (tools/telemetry_build.py), not assumed here: a getter that fails is written as null, never as 0.
local R = require('accdir.reflect')
local M = {}

-- file key -> function on CarAvatar
M.GETTERS = { { 'kmh', 'GetSpeedKMH' }, { 'gas', 'GetGas' }, { 'brk', 'GetBrake' }, { 'gear', 'GetGearAsIndex' }, { 'gearText', 'GetGear' },
  { 'steer', 'GetSteer' }, { 'clutch', 'GetClutch' }, { 'rpm', 'GetRPMS' }, { 'spline', 'GetNormalizedSplinePosition' },
  { 'loc', 'getCarLocation' }, { 'outside', 'GetOutsideBoundariesValue' } }

local function num(v) return type(v) == 'number' and v == v and string.format('%.6g', v) or '' end
local function text(v)
  if type(v) == 'number' then return num(v) end
  if v == nil then return '' end
  local ok, s = pcall(function () return type(v) == 'string' and v or v:ToString() end)
  return ok and type(s) == 'string' and s:gsub('[,\r\n]', ' ') or ''
end

---Which getters exist on this car and take no arguments; the others are listed with the reason.
function M.usable(car)
  local use, refused = {}, {}
  for _, g in ipairs(M.GETTERS) do
    local fn = R.findFunction(car, g[2])
    if not fn then refused[g[2]] = 'no such function'
    elseif #R.params(fn) > 0 then refused[g[2]] = 'needs arguments: ' .. table.concat(R.params(fn), ', ')
    else use[#use + 1] = g end
  end
  return use, refused
end

---cars = the actors in the director's order. path = csv file. Rows are kept in memory and written in stop(), because a
---file write during playback holds the game up.
function M.new(cars, path)
  local use, refused = M.usable(cars[1])
  local head, rows, self = { 't', 'car', 'x', 'y', 'z', 'pitch', 'yaw', 'roll' }, {}, { refused = refused, failed = {}, path = path }
  for _, g in ipairs(use) do head[#head + 1] = g[1] end
  ---t = replay time of the frame that is on the cars now
  function self.sample(t)
    for i, a in ipairs(cars) do
      if R.valid(a) then
        local p, r = a:K2_GetActorLocation(), a:K2_GetActorRotation()
        local row = { string.format('%.5f,%d,%.2f,%.2f,%.2f,%.3f,%.3f,%.3f', t, i - 1, p.X, p.Y, p.Z, r.Pitch, r.Yaw, r.Roll) }
        for _, g in ipairs(use) do
          local ok, v = pcall(a[g[2]], a)
          if not ok then self.failed[g[2]] = (self.failed[g[2]] or 0) + 1; v = nil end
          row[#row + 1] = text(v)
        end
        rows[#rows + 1] = table.concat(row, ',')
      end
    end
  end
  function self.count() return #rows end
  function self.stop()
    local f = assert(io.open(path, 'w'))
    f:write(table.concat(head, ','), '\n', table.concat(rows, '\n'), '\n')
    f:close()
    local n = #rows
    rows = {}
    return { file = path, rows = n, columns = head, refused = refused, failed = self.failed }
  end
  return self
end

return M
