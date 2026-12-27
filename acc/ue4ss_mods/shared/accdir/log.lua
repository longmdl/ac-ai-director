-- JSON-lines log, flushed on every line: after a native crash the last BEGIN line names the culprit.
local json = require('accdir.json')
local config = require('accdir.config')
return function (prefix)
  local path = string.format('%s/%s_%s.jsonl', config.LOGS, prefix, os.date('%Y%m%d_%H%M%S'))
  local f = assert(io.open(path, 'a'))
  local L = { path = path }
  function L.write(step, status, data)
    f:write(json.encode({ clock = os.clock(), step = step, status = status, data = data }), '\n')
    f:flush()
    print(string.format('[%s] %s %s\n', prefix, step, status))
  end
  function L.step(name, fn)
    L.write(name, 'BEGIN')
    local ok, r = pcall(fn)
    L.write(name, ok and 'OK' or 'ERROR', ok and r or tostring(r))
    return ok, r
  end
  return L
end
