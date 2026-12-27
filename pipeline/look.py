"""The look of a recording: which Assetto Corsa post-processing filter is on while a video is recorded.
A project names it in project.ini (look = NVPHOTOREALISM). acd session start switches to it, acd session stop puts the old one back.
Only the FILTER line of [POST_PROCESS] in video.ini is touched, byte for byte; nothing else in the file changes."""
import os, re

def video_ini(ac_docs): return os.path.join(ac_docs, "cfg", "video.ini")
def _line(b):
    s = re.search(rb"(?mi)^\[POST_PROCESS\][^\n]*\n", b)
    if not s: return None
    e = re.search(rb"(?m)^\[", b[s.end():]); e = s.end() + e.start() if e else len(b); m = re.search(rb"(?mi)^FILTER[ \t]*=[ \t]*([^\r\n;]*)", b[s.end():e])
    return m and (s.end() + m.start(1), s.end() + m.end(1))
def current(path):
    """name of the filter that is set now, None if the file does not say"""
    try: b = open(path, "rb").read()
    except OSError: return None
    p = _line(b); return b[p[0]:p[1]].decode("utf8", "replace").strip() if p else None
def switch(path, name):
    """sets the filter, returns the old name"""
    if not re.fullmatch(r"[^\r\n;=\[\]\\/:*?\"<>|]+", name): raise ValueError(f"not a filter name: {name!r}")
    b = open(path, "rb").read(); p = _line(b)
    if not p: raise ValueError(f"no FILTER line in {path}")
    t = path + ".acd_tmp"
    with open(t, "wb") as f: f.write(b[:p[0]] + name.encode("utf8") + b[p[1]:])
    os.replace(t, path); return b[p[0]:p[1]].decode("utf8", "replace").strip()
def installed(name, ac_root, ac_docs):
    return any(os.path.isfile(os.path.join(d, name + ".ini")) for d in (os.path.join(ac_root, "system", "cfg", "ppfilters"), os.path.join(ac_docs, "cfg", "ppfilters")))
