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

# ---- finding the programs (used when acd_config.ini leaves a path out) ----------------------------------------------
def _reg(root, path, name=None):
    try:
        import winreg
        with winreg.OpenKey(getattr(winreg, root), path) as k: return str(winreg.QueryValueEx(k, name)[0])
    except (ImportError, OSError): return ""

def _exe_in(cmd):
    """the .exe path inside a registry command line"""
    import re; m = re.search(r'"([^"]+?\.exe)"|(\S+?\.exe)', cmd or "", re.I); return (m[1] or m[2]) if m else ""

def find_ac_root():
    d = r"C:\Program Files (x86)\Steam\steamapps\common\assettocorsa"; steam = _reg("HKEY_CURRENT_USER", r"Software\Valve\Steam", "SteamPath")
    libs = [steam] if steam else []
    try:
        import re
        libs += [x.replace("\\\\", "\\") for x in re.findall(r'"path"\s+"([^"]+)"', open(os.path.join(steam, "steamapps", "libraryfolders.vdf"), encoding="utf8").read())]
    except OSError: pass
    for l in libs:
        p = os.path.normpath(os.path.join(l, "steamapps", "common", "assettocorsa"))
        if os.path.isfile(os.path.join(p, "acs.exe")): return p
    return d

def find_documents():
    """the real Documents folder (it may have been moved, e.g. to OneDrive)"""
    p = _x(_reg("HKEY_CURRENT_USER", r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders", "Personal"))
    return p if p and os.path.isdir(p) else os.path.join(USERPROFILE, "Documents")

def find_cm():
    """Content Manager registers itself for acmanager:// links and .acreplay files"""
    for k in (r"Software\Classes\acmanager\shell\open\command", r"Software\Classes\AcTools.ContentManager\shell\open\command"):
        p = _exe_in(_reg("HKEY_CURRENT_USER", k))
        if os.path.isfile(p): return p
    for d in ("Downloads", "Desktop", "Documents"):
        for p in glob.glob(os.path.join(USERPROFILE, d, "**", "Content Manager.exe"), recursive=True): return p
    return ""

def find_obs():
    d = _reg("HKEY_LOCAL_MACHINE", r"SOFTWARE\OBS Studio") or r"C:\Program Files\obs-studio"
    return os.path.join(d, "bin", "64bit")

def find_premiere():
    p = [d for d in glob.glob(r"C:\Program Files\Adobe\Adobe Premiere Pro *") if os.path.isfile(os.path.join(d, "Adobe Premiere Pro.exe"))]
    return sorted(p)[-1] if p else ""

def find_voice_py():
    for d in (os.path.join(HOME, ".venv-voice"), os.path.join(USERPROFILE, "voice-env")):
        p = os.path.join(d, "Scripts", "python.exe")
        if os.path.isfile(p): return p
    return sys.executable

AC_ROOT = get("ac_root") or find_ac_root()
AC_DOCS = get("ac_docs") or os.path.join(find_documents(), "Assetto Corsa")         # cfg\, replay\
OBS_BIN = get("obs_bin") or find_obs()
OBS_PROFILE = get("obs_profile", "AI_Director")
VOICE_PY = get("voice_py") or find_voice_py()        # a Python with faster-whisper (speech timing / voice QA)
VOICE_PACKAGES = ("faster-whisper==1.2.1", "av>=11,<19")     # av 19 dropped an option that faster-whisper 1.2.1 uses, so it could no longer open a sound file
VOICE_TEST = ("import io, wave; from faster_whisper.audio import decode_audio; b = io.BytesIO(); w = wave.open(b, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); "
              "w.writeframes(bytes(16000)); w.close(); b.seek(0); assert len(decode_audio(b)) > 7000")     # opens a real sound file: importing alone does not show a broken install
PREMIERE_DIR = get("premiere_dir") or find_premiere()   # e.g. C:\Program Files\Adobe\Adobe Premiere Pro 2024
PREMIERE_JOBS = get("premiere_jobs", os.path.join(PIPELINE, "premiere_panel", "jobs"))
CHANNEL = get("channel", "Saigon United Motorsport")   # said and shown at the end of a video
LOGO = get("logo", "")                                 # end-card logo (PNG with transparency); empty = the SUM logo
def cm_exe(): return get("cm_exe") or find_cm()        # a function: the search looks through Downloads/Desktop/Documents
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

def dotenv(*names):
    """value of the first name found in the environment, else in <checkout>/.env (git-ignored), else "" """
    for n in names:
        if os.environ.get(n, "").strip(): return os.environ[n].strip()
    p = os.path.join(HOME, ".env")
    if os.path.isfile(p):
        with open(p, encoding="utf-8-sig") as f:
            for l in f:
                n, _, v = l.partition("="); v = v.strip().strip("\"'")
                if n.strip() in names and v: return v
    return ""

def fish_key():
    """Fish Audio key: FISH_API_KEY or FISH_KEY from the environment or .env. Never print or log it."""
    k = dotenv("FISH_API_KEY", "FISH_KEY")
    if not k: raise SystemExit("No Fish Audio key: set FISH_KEY, or copy .env.example to .env and fill it in")
    return k

def fish_voice():
    """Fish voice id (FISH_VOICE). Empty = Fish's own default voice. A private voice only works with a key of the account that owns it."""
    return dotenv("FISH_VOICE")

# ---- per-video settings: _files/project.ini ------------------------------------------------------------------------
PROJECT = configparser.ConfigParser(interpolation=None)
PROJECT.read(["project.ini"], encoding="utf8")
def project(key, default=""):
    return os.environ.get("ACD_" + key.upper()) or PROJECT.get("project", key, fallback=default)

def replay_path():
    r = project("replay")
    if not r: raise SystemExit("set replay= in _files/project.ini (file name in <AC docs>\\replay, or a full path)")
    r = r if os.path.isabs(r) else os.path.join(AC_DOCS, "replay", r)
    return r if os.path.isfile(r) or not os.path.isfile(r + ".acreplay") else r + ".acreplay"

def fast_lane():
    """AI racing line of the project's track (used to project cars onto the lap)."""
    return os.path.join(AC_ROOT, "content", "tracks", project("track", "shanghai"), project("layout", "normal"), "ai", "fast_lane.ai")   # layout empty = track without layouts
