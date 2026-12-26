"""Machine paths for the AC AI Director video pipeline, so no script hard-codes a user's folders.

Lookup order for every value: environment variable  >  acd_config.ini (repo root, or the file named by ACD_CONFIG)  >  default.
Per-video values (replay, track) come from <project>/_files/project.ini (scripts run from _files).
Copy acd_config.example.ini to acd_config.ini and edit it once per PC; it is git-ignored."""
import os, sys, glob, configparser

PIPELINE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.dirname(PIPELINE)                      # the ac-ai-director checkout
_cfg = configparser.ConfigParser(interpolation=None)
_cfg.read([os.environ.get("ACD_CONFIG", os.path.join(HOME, "acd_config.ini"))], encoding="utf8")
_x = os.path.expandvars

def get(key, default=""):
    """Env var ACD_<KEY> or <KEY>, then [paths] <key> in acd_config.ini, then default (env vars like %USERPROFILE% expanded)."""
    v = os.environ.get("ACD_" + key.upper()) or os.environ.get(key.upper()) or _cfg.get("paths", key.lower(), fallback="") or default
    return _x(os.path.expanduser(v)) if v else v

USERPROFILE = os.environ.get("USERPROFILE", os.path.expanduser("~"))
AC_ROOT = get("ac_root", r"C:\Program Files (x86)\Steam\steamapps\common\assettocorsa")
AC_DOCS = get("ac_docs", os.path.join(USERPROFILE, "Documents", "Assetto Corsa"))   # cfg\, replay\
CM_EXE = get("cm_exe", "")                                                          # Content Manager.exe
OBS_BIN = get("obs_bin", r"C:\Program Files\obs-studio\bin\64bit")
OBS_PROFILE = get("obs_profile", "AI_Director")
VOICE_PY = get("voice_py", sys.executable)          # a Python with faster-whisper (speech timing / voice QA)
PREMIERE_DIR = get("premiere_dir", "")              # e.g. C:\Program Files\Adobe\Adobe Premiere Pro 2024
PREMIERE_JOBS = get("premiere_jobs", os.path.join(PIPELINE, "premiere_panel", "jobs"))
SUM_STYLE = os.path.join(PIPELINE, "sum_style")
PREMIERE_PANEL = os.path.join(PIPELINE, "premiere_panel")

def basic_title_mogrt():
    """Premiere's own 'Basic Title.mogrt' (Adobe's file: never committed; read from the local Premiere install)."""
    c = [get("basic_title_mogrt", "")]
    if PREMIERE_DIR: c.append(os.path.join(PREMIERE_DIR, "Essential Graphics", "Basic Title.mogrt"))
    c += sorted(glob.glob(r"C:\Program Files\Adobe\Adobe Premiere Pro *\Essential Graphics\Basic Title.mogrt"), reverse=True)
    c.append(os.path.join(PREMIERE_PANEL, "mogrt", "_base_basic_title.mogrt"))   # optional local copy (git-ignored)
    for p in c:
        if p and os.path.isfile(p): return p
    raise SystemExit("Premiere 'Basic Title.mogrt' not found: set basic_title_mogrt or premiere_dir in acd_config.ini")

def fish_key():
    """Fish Audio key: env FISH_API_KEY or FISH_KEY, else the same names in <checkout>/.env (git-ignored). Never print or log it."""
    for n in ("FISH_API_KEY", "FISH_KEY"):
        if os.environ.get(n, "").strip(): return os.environ[n].strip()
    p = os.path.join(HOME, ".env")
    if os.path.isfile(p):
        with open(p, encoding="utf-8-sig") as f:
            for l in f:
                n, _, v = l.partition("="); v = v.strip().strip("\"'")
                if n.strip() in ("FISH_API_KEY", "FISH_KEY") and v: return v
    raise SystemExit("No Fish Audio key: set FISH_KEY, or copy .env.example to .env and fill it in")

# ---- per-video settings: _files/project.ini ------------------------------------------------------------------------
PROJECT = configparser.ConfigParser(interpolation=None)
PROJECT.read(["project.ini"], encoding="utf8")
def project(key, default=""):
    return os.environ.get("ACD_" + key.upper()) or PROJECT.get("project", key, fallback=default)

def replay_path():
    r = project("replay")
    if not r: raise SystemExit("set replay= in _files/project.ini (file name in <AC docs>\\replay, or a full path)")
    return r if os.path.isabs(r) else os.path.join(AC_DOCS, "replay", r)

def fast_lane():
    """AI racing line of the project's track (used to project cars onto the lap)."""
    return os.path.join(AC_ROOT, "content", "tracks", project("track", "shanghai"), project("layout", "normal"), "ai", "fast_lane.ai")
