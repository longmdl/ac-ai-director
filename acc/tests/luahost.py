"""Runs Lua code in OBS's lua51.dll (LuaJIT) through ctypes. Loads the DLL only; OBS is not started.
UE4SS itself uses Lua 5.4, so the code under test sticks to what both versions share."""
import ctypes as C

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")); from paths import OBS_BIN
DLL = os.path.join(OBS_BIN, "lua51.dll")
L = C.CDLL(DLL)
L.luaL_newstate.restype = C.c_void_p
for f, args in {"luaL_openlibs": [C.c_void_p], "lua_close": [C.c_void_p], "luaL_loadstring": [C.c_void_p, C.c_char_p],
                "lua_pcall": [C.c_void_p, C.c_int, C.c_int, C.c_int], "lua_settop": [C.c_void_p, C.c_int],
                "lua_tolstring": [C.c_void_p, C.c_int, C.POINTER(C.c_size_t)]}.items():
    getattr(L, f).argtypes = args
L.lua_tolstring.restype = C.c_void_p


class Lua:
    def __init__(self, *paths):
        self.s = L.luaL_newstate()
        L.luaL_openlibs(self.s)
        self.run("package.path = [[" + ";".join(str(p).replace("\\", "/") for p in paths) + "]]")

    def run(self, code: str):
        """Runs a chunk; returns its first result as a string (or None)."""
        bad = L.luaL_loadstring(self.s, code.encode()) or L.lua_pcall(self.s, 0, 1, 0)
        n = C.c_size_t()
        p = L.lua_tolstring(self.s, -1, C.byref(n))
        out = C.string_at(p, n.value).decode("utf-8", "replace") if p else None
        L.lua_settop(self.s, 0)
        if bad:
            raise RuntimeError(out)
        return out

    def close(self):
        L.lua_close(self.s)
