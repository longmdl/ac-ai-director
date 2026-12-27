"""Checks this PC for everything the pipeline needs and says in plain words what is missing.

  acd doctor            quick check, changes nothing
  acd doctor --fish     also asks Fish Audio whether the key and the voice in .env work (no credit used)

ok = fine, WARN = works but read it, MISSING = fix this first. Exit code 1 if something needed is missing."""
import configparser, glob, importlib.util, json, os, re, subprocess, sys, urllib.request, urllib.error, ctypes, shutil
HOME = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.join(HOME, "pipeline")); import acd_core as C
for f in (sys.stdout, sys.stderr): f.reconfigure(encoding="utf8", errors="replace")
if "-h" in sys.argv or "--help" in sys.argv: print(__doc__); sys.exit()
BAD = []; WARN = []
def ok(what, text=""): print(f"  ok       {what}" + (f": {text}" if text else ""))
def warn(what, text): print(f"  WARN     {what}: {text}"); WARN.append(what)
def miss(what, text): print(f"  MISSING  {what}: {text}"); BAD.append(what)
def out(*c):
    try: r = subprocess.run(c, capture_output=True, text=True, errors="replace", timeout=60); return r.returncode, r.stdout + r.stderr
    except (OSError, subprocess.TimeoutExpired): return 1, ""
def filever(p):
    r, t = out("powershell", "-NoProfile", "-Command", f"(Get-Item -LiteralPath '{p.replace(chr(39), chr(39) * 2)}').VersionInfo.ProductVersion"); return t.strip().splitlines()[0] if not r and t.strip() else "?"
def ini(p, sec, key):
    c = configparser.ConfigParser(interpolation=None, strict=False, allow_no_value=True, inline_comment_prefixes=(";",))
    try: c.read_string(open(p, encoding="utf-8-sig", errors="replace").read()); return (c.get(sec, key, fallback="") or "").strip()
    except (OSError, configparser.Error): return ""
def tup(v): return tuple(int(x) for x in re.findall(r"\d+", v)[:3])
print("Assetto Corsa")
ac = os.path.isfile(os.path.join(C.AC_ROOT, "acs.exe"))
ok("game", C.AC_ROOT) if ac else miss("game", f"not found in {C.AC_ROOT}. Install it with Steam, or set ac_root in acd_config.ini")
if ac:
    v = ini(os.path.join(C.AC_ROOT, "extension", "config", "data_manifest.ini"), "VERSION", "SHADERS_PATCH")
    if not v: miss("Custom Shaders Patch (CSP)", "not installed. Content Manager > Settings > Custom Shaders Patch > Install")
    elif tup(v) < (0, 2, 0): warn("CSP", f"{v} is old, tested with 0.3.2-preview76. Update it in Content Manager if the camera app does not load")
    else: ok("CSP", v + (" (tested version)" if v == "0.3.2-preview76" else " (tested with 0.3.2-preview76)"))
    a = ini(os.path.join(C.AC_ROOT, "apps", "lua", "ai_director", "manifest.ini"), "ABOUT", "VERSION"); w = ini(os.path.join(HOME, "lua", "ai_director", "manifest.ini"), "ABOUT", "VERSION")
    miss("AI Director camera app", "run  acd setup app") if not a else ok("AI Director camera app", a) if a == w else warn("AI Director camera app", f"version {a} is installed, this checkout has {w}: run  acd setup app")
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import nvstudio as NV; h = NV.installed(C.AC_ROOT)
    if all(h.values()): ok("NV Studio (optional)", f"app, camera and filter {NV.FILTER}")
    elif any(h.values()): warn("NV Studio (optional)", "only partly installed, missing: " + ", ".join(k for k, v in h.items() if not v) + " (docs/NVSTUDIO.md)")
    else: ok("NV Studio (optional)", "not installed, nothing needs it. docs/NVSTUDIO.md says how to add your own copy")
cm = C.cm_exe(); ok("Content Manager", cm) if os.path.isfile(cm or "") else miss("Content Manager", "not found. Get it from acstuff.club, start it once, or set cm_exe in acd_config.ini")
if not os.path.isdir(C.AC_DOCS): miss("Documents\\Assetto Corsa", f"{C.AC_DOCS} not found: start the game once, or set ac_docs")
else:
    n = len(glob.glob(os.path.join(C.AC_DOCS, "replay", "*.acreplay"))); ok("replays", f"{n} in {os.path.join(C.AC_DOCS, 'replay')}") if n else warn("replays", "none yet: save one in the game first")
    vi = os.path.join(C.AC_DOCS, "cfg", "video.ini"); W, H = ini(vi, "VIDEO", "WIDTH"), ini(vi, "VIDEO", "HEIGHT")
    if H.isdigit(): ok("game resolution", f"{W} x {H}") if int(H) >= 1440 else warn("game resolution", f"{W} x {H} works, but the vertical crop is scaled up and looks softer. 2560 x 1440 or 2560 x 1600 is better (a 1080p screen can do it with NVIDIA DSR / AMD VSR)")
    if ini(vi, "CUBEMAP", "FACES_PER_FRAME") not in ("", "0", "1"): warn("reflections", "set 'Reflections: faces per frame' to 1 for smooth recordings (docs/GRAPHICS_SETTINGS.md)")
print("Recording")
o = os.path.join(C.OBS_BIN, "obs64.exe")
if not os.path.isfile(o): miss("OBS Studio", f"not found in {C.OBS_BIN}. Install it from obsproject.com, or set obs_bin")
else:
    v = filever(o); ok("OBS Studio", v) if tup(v) >= (30,) else warn("OBS Studio", f"{v}: tested with 32.1, update it if recording fails")
    b = os.path.join(os.environ.get("APPDATA", ""), "obs-studio", "basic"); ok("OBS profile AI_Director") if os.path.isfile(os.path.join(b, "profiles", C.OBS_PROFILE, "basic.ini")) and os.path.isfile(os.path.join(b, "scenes", C.OBS_PROFILE + ".json")) else miss("OBS profile AI_Director", "run  acd setup obs")
r, t = out("nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"); ok("graphics card", t.strip().splitlines()[0]) if not r and t.strip() else warn("graphics card", "no NVIDIA card found: recording and export use the slower CPU encoder")
g = shutil.disk_usage(HOME).free / 1e9; ok("free disk space", f"{g:.0f} GB") if g > 25 else warn("free disk space", f"{g:.0f} GB: one video needs about 10 GB while you work on it")
print("Tools")
ok("Python", sys.version.split()[0]) if sys.version_info >= (3, 10) else miss("Python", "3.10 or newer is needed")
lack = [p for m, p in dict(numpy="numpy", PIL="pillow", scipy="scipy", aiohttp="aiohttp", requests="requests").items() if importlib.util.find_spec(m) is None]
miss("Python packages", ", ".join(lack) + ": run  acd setup packages") if lack else ok("Python packages")
r, t = out("ffmpeg", "-version"); v = re.search(r"ffmpeg version \D*([\d.]+)?", t); r2, _ = out("ffprobe", "-version")
if r or r2: miss("ffmpeg", "not found. Run  winget install Gyan.FFmpeg  and open a new terminal")
elif v and v[1] and "." in v[1] and tup(v[1]) < (6,): warn("ffmpeg", f"{v[1]} is old, 7 or newer is tested")
else: ok("ffmpeg", v[1] if v and v[1] and "." in v[1] else "recent build")
r, _ = out(C.VOICE_PY, "-c", C.VOICE_TEST); miss("voice tools (faster-whisper)", "run  acd setup voice") if r else ok("voice tools (faster-whisper)", C.VOICE_PY)
F = os.path.join(C.SUM_STYLE, "fonts"); D = [os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts"), os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")]
ok("fonts for Premiere") if all(any(os.path.isfile(os.path.join(d, f)) for d in D) for f in os.listdir(F) if f.endswith(".ttf")) else warn("fonts for Premiere", "run  acd setup fonts  (the MP4 does not need it, the Premiere project does)")
print("Premiere")
if not C.PREMIERE_DIR: warn("Premiere Pro", "not found: you still get final.mp4, but no .prproj")
else:
    y = re.search(r"(20\d\d)", C.PREMIERE_DIR); p = os.path.join(C.PREMIERE_DIR, "Adobe Premiere Pro.exe"); v = filever(p)
    ok("Premiere Pro", v) if y and y[1] == "2024" else warn("Premiere Pro", f"{v}: built and tested with 2024, other versions may need the manual import in docs/EDIT_QC_DELIVER.md")
    try: C.basic_title_mogrt(); ok("Basic Title template (part of Premiere)")
    except SystemExit as e: miss("Basic Title template", str(e))
    d = os.path.join(os.environ.get("APPDATA", ""), "Adobe", "CEP", "extensions", "com.sum.prbridge"); j = os.path.join(d, "jobs_dir.txt")
    if not os.path.isdir(d): miss("SUM Bridge", "run  acd setup premiere")
    else:
        t = open(j, encoding="utf8", errors="replace").read() if os.path.isfile(j) else open(os.path.join(d, "watcher.js"), encoding="utf8", errors="replace").read(); n = lambda x: os.path.normcase(os.path.normpath(x)).replace("\\", "/")
        ok("SUM Bridge") if n(C.PREMIERE_JOBS) in n(t) else warn("SUM Bridge", "it watches the jobs folder of another checkout: run  acd setup premiere")
print("Voice")
k, vo = C.dotenv("FISH_API_KEY", "FISH_KEY"), C.fish_voice()
if not k: warn("Fish Audio key", "none in .env (FISH_KEY=). Get one at fish.audio, or record your own voice into _files/voice/user_raw/01.wav, 02.wav ...")
else: ok("Fish Audio key", "set")
ok("Fish voice", "set") if vo else warn("Fish voice", "FISH_VOICE is empty: Fish's default voice reads the script. Pick a voice you may use on fish.audio and put its id in .env")
if "--fish" in sys.argv and k:
    def ask(u):
        try: return 200, json.loads(urllib.request.urlopen(urllib.request.Request("https://api.fish.audio" + u, headers={"Authorization": "Bearer " + k, "User-Agent": "ac-ai-director"}), timeout=20).read())
        except urllib.error.HTTPError as e: return e.code, {}
        except (OSError, ValueError): return 0, {}
    s, r = ask("/model?self=true&page_size=1")
    ok("Fish answers", "the key works (your credit is shown on fish.audio)") if s == 200 else miss("Fish answers", "no internet?" if not s else f"it refused the key (error {s}): copy it again from fish.audio")
    if vo and s == 200:
        s, _ = ask("/model/" + vo); ok("the voice works with this key") if s == 200 else miss("Fish voice", f"this key cannot use it (error {s}). A private voice only works with a key of the account that owns it")
print(f"\n{len(BAD)} missing, {len(WARN)} warning(s)." + (" Fix the MISSING lines, then run  acd doctor  again." if BAD else " Ready.")); sys.exit(1 if BAD else 0)
