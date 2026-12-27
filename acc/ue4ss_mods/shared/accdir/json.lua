-- Small JSON encoder/decoder (works on Lua 5.1 to 5.4). NaN and infinity are written as null.
local M = {}
M.null = setmetatable({}, { __tostring = function () return 'null' end })
local ARRAY = {}
function M.array(t) return setmetatable(t or {}, ARRAY) end

local ESC = { ['"'] = '\\"', ['\\'] = '\\\\', ['\n'] = '\\n', ['\r'] = '\\r', ['\t'] = '\\t', ['\b'] = '\\b', ['\f'] = '\\f' }
local function str(s)
  return '"' .. s:gsub('[%c"\\]', function (c) return ESC[c] or string.format('\\u%04x', c:byte()) end) .. '"'
end

local function isArray(t)
  if getmetatable(t) == ARRAY then return true end
  local n = 0
  for k in pairs(t) do
    if type(k) ~= 'number' then return false end
    n = n + 1
  end
  return n > 0 and n == #t
end

local function enc(v, out, depth)
  if depth > 60 then error('json: nested too deeply') end
  local ty = type(v)
  if v == nil or v == M.null then out[#out + 1] = 'null'
  elseif ty == 'boolean' then out[#out + 1] = tostring(v)
  elseif ty == 'number' then
    if v ~= v or v == math.huge or v == -math.huge then out[#out + 1] = 'null'
    elseif v == math.floor(v) and math.abs(v) < 1e15 then out[#out + 1] = string.format('%.0f', v)
    else out[#out + 1] = string.format('%.14g', v) end
  elseif ty == 'string' then out[#out + 1] = str(v)
  elseif ty == 'table' then
    if isArray(v) then
      out[#out + 1] = '['
      for i = 1, #v do
        if i > 1 then out[#out + 1] = ',' end
        enc(v[i], out, depth + 1)
      end
      out[#out + 1] = ']'
    else
      out[#out + 1] = '{'
      local first = true
      for k, x in pairs(v) do
        if not first then out[#out + 1] = ',' end
        first = false
        out[#out + 1] = str(tostring(k)) .. ':'
        enc(x, out, depth + 1)
      end
      out[#out + 1] = '}'
    end
  else out[#out + 1] = str(tostring(v)) end
end

function M.encode(v)
  local out = {}
  enc(v, out, 0)
  return table.concat(out)
end

local function utf8char(c)
  if c < 0x80 then return string.char(c) end
  if c < 0x800 then return string.char(0xC0 + math.floor(c / 64), 0x80 + c % 64) end
  if c < 0x10000 then
    return string.char(0xE0 + math.floor(c / 4096), 0x80 + math.floor(c / 64) % 64, 0x80 + c % 64)
  end
  return string.char(0xF0 + math.floor(c / 262144), 0x80 + math.floor(c / 4096) % 64,
    0x80 + math.floor(c / 64) % 64, 0x80 + c % 64)
end

local UNESC = { b = '\b', f = '\f', n = '\n', r = '\r', t = '\t', ['"'] = '"', ['\\'] = '\\', ['/'] = '/' }

function M.decode(s)
  local i = 1
  local value
  local function fail(what) error('json: ' .. what .. ' at ' .. i, 0) end
  local function ws() i = s:find('[^ \t\r\n]', i) or #s + 1 end
  local function hex()
    local h = s:match('^%x%x%x%x', i)
    if not h then fail('bad \\u escape') end
    i = i + 4
    return tonumber(h, 16)
  end
  local function parseString()
    i = i + 1
    local out = {}
    while true do
      local j = s:find('["\\]', i)
      if not j then fail('unterminated string') end
      out[#out + 1] = s:sub(i, j - 1)
      i = j + 1
      if s:sub(j, j) == '"' then return table.concat(out) end
      local e = s:sub(i, i)
      i = i + 1
      if e == 'u' then
        local c = hex()
        if c >= 0xD800 and c < 0xDC00 and s:sub(i, i + 1) == '\\u' then
          i = i + 2
          c = 0x10000 + (c - 0xD800) * 1024 + (hex() - 0xDC00)
        end
        out[#out + 1] = utf8char(c)
      elseif UNESC[e] then out[#out + 1] = UNESC[e]
      else fail('bad escape') end
    end
  end
  value = function (depth)
    if depth > 60 then fail('nested too deeply') end
    ws()
    local c = s:sub(i, i)
    if c == '"' then return parseString() end
    if c == '{' or c == '[' then
      local obj, close = c == '{', c == '{' and '}' or ']'
      local t = obj and {} or M.array()
      i = i + 1
      ws()
      if s:sub(i, i) == close then i = i + 1; return t end
      while true do
        local k
        if obj then
          ws()
          if s:sub(i, i) ~= '"' then fail('expected a key') end
          k = parseString()
          ws()
          if s:sub(i, i) ~= ':' then fail('expected :') end
          i = i + 1
        end
        local v = value(depth + 1)
        if obj then
          if v ~= M.null then t[k] = v end
        else t[#t + 1] = v end
        ws()
        local d = s:sub(i, i)
        i = i + 1
        if d == close then return t end
        if d ~= ',' then fail('expected , or ' .. close) end
      end
    end
    for word, v in pairs({ ['true'] = true, ['false'] = false, null = M.null }) do
      if s:sub(i, i + #word - 1) == word then i = i + #word; return v end
    end
    local num = s:match('^-?%d+%.?%d*[eE]?[+-]?%d*', i)
    local n = num and tonumber(num)
    if not n then fail('unexpected character') end
    i = i + #num
    return n
  end
  local v = value(0)
  ws()
  if i <= #s then fail('trailing data') end
  if v == M.null then return nil end
  return v
end

return M
