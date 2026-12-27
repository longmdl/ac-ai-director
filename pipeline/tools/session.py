"""Everything AC needs for a recording session, started and put back with one command.

  acd session start <project> [--audio-gain 14]   bridge, OBS (recording into this project), AC with the project's replay
  acd session status <project>
  acd session stop <project>                      releases the camera, closes what start opened, restores the OBS settings

It changes two things in OBS's AI_Director profile while a session runs: the recording folder, and (with --audio-gain) the level of the game
sound. Both are copied to <project>/_files/session.json first and put back by stop.
With  look = <filter>  in project.ini it also switches Assetto Corsa's post-processing filter for the session, and back in the same way. Programs that were already open are left alone."""
import argparse, ctypes, json, os, re, socket, subprocess, sys, time, urllib.request
from ctypes import wintypes
sys.stdout.reconfigure(encoding="utf8", errors="replace")
HOME = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.join(HOME, "pipeline"))
a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("what", choices=("start", "status", "stop")); a.add_argument("project"); a.add_argument("--audio-gain", type=float, default=0); a.add_argument("--wait", type=int, default=240)
o = a.parse_args(); F = os.path.abspath(os.path.join(o.project, "_files")); F = F if os.path.isdir(F) else os.path.abspath(o.project); os.chdir(F)
import acd_core as C, look as LOOK
ST = "session.json"; BASE = "http://127.0.0.1:9787"; OBS = os.path.join(os.environ["APPDATA"], "obs-studio", "basic"); INI = os.path.join(OBS, "profiles", C.OBS_PROFILE, "basic.ini"); SCENE = os.path.join(OBS, "scenes", C.OBS_PROFILE + ".json")
def pid(exe):
    r = subprocess.run(["tasklist", "/FO", "CSV", "/NH", "/FI", f"IMAGENAME eq {exe}"], capture_output=True, text=True, errors="replace").stdout; m = re.search(r'^"[^"]+","(\d+)"', r, re.M); return int(m[1]) if m else 0
def status():
    try: return json.loads(urllib.request.urlopen(BASE + "/status", timeout=3).read())
    except OSError: return None
def load(): return json.load(open(ST, encoding="utf8")) if os.path.exists(ST) else {}
def save(s): json.dump(s, open(ST, "w", encoding="utf8"), ensure_ascii=False, indent=1)
def rec_path(new=None):
    b = open(INI, "rb").read(); m = re.search(rb"(?m)^RecFilePath=([^\r\n]*)", b)
    if not m: sys.exit(f"no RecFilePath in {INI}: run  acd setup obs")
    if new is not None: open(INI, "wb").write(b[:m.start(1)] + new.encode("utf8") + b[m.end(1):])
    return m[1].decode("utf8")
def gain(new=None):
    t = open(SCENE, encoding="utf8", newline="").read(); j = json.loads(t); s = [x for x in j["sources"] if x["name"] == "AC Audio"]
    if not s: return None
    old = s[0].get("volume", 1.0)
    if new is not None: s[0]["volume"] = new; open(SCENE, "w", encoding="utf8", newline="").write(json.dumps(j, ensure_ascii=False, indent=4))
    return old
u = ctypes.windll.user32
def post(p, cls, title, msg, w=0):
    """send a window message to this process's own windows of that class and title; True if one was found"""
    hit = []
    @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    def cb(h, l):
        q = wintypes.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(q))
        if q.value == p:
            c = ctypes.create_unicode_buffer(200); t = ctypes.create_unicode_buffer(300); u.GetClassNameW(h, c, 200); u.GetWindowTextW(h, t, 300)
            if cls in c.value and t.value.startswith(title): u.PostMessageW(h, msg, w, 0); hit.append(t.value)
        return True
    u.EnumWindows(cb, 0); return bool(hit)
def gone(exe, p, s):
    for _ in range(int(s * 2)):
        if pid(exe) != p: return True
        time.sleep(.5)
    return False
def look_on(s):
    """switch to the filter the project asks for; without it installed the recording simply uses the current one"""
    w = C.project("look"); v = LOOK.video_ini(C.AC_DOCS); now = LOOK.current(v)
    if not w or now is None or w.lower() == now.lower(): return
    if not LOOK.installed(w, C.AC_ROOT, C.AC_DOCS): print(f"note: the filter {w} is not installed, recording with {now} (docs/NVSTUDIO.md)"); return
    if pid("acs.exe"): print(f"note: Assetto Corsa is already open with {now}. Close it and start the session again to record with {w}"); return
    s["look"] = [now, w]; save(s); LOOK.switch(v, w); print(f"look: {w} (your filter {now} comes back at stop)")
def look_off(s):
    if not s.get("look"): return
    old, w = s["look"]; v = LOOK.video_ini(C.AC_DOCS); now = LOOK.current(v)
    if now and now.lower() == w.lower(): LOOK.switch(v, old)
    elif now != old: print(f"the filter was changed to {now} in the meantime: left as it is (it was {old} before the session)")
def start():
    s = load()
    if s: sys.exit("a session is already noted in _files/session.json: run stop first")
    rp = C.replay_path()
    if not os.path.isfile(rp): sys.exit(f"replay not found: {rp}")
    if pid("obs64.exe"): sys.exit("OBS is already open. Close it (its settings can only be changed while it is closed), then run start again")
    if not os.path.isfile(INI): sys.exit("the AI_Director OBS profile is not installed: acd setup obs")
    if pid("acs.exe") and not (status() or {}).get("connected"): sys.exit("Assetto Corsa is already running without the camera bridge. Close it, then run start again")
    cm = C.cm_exe()
    if not pid("acs.exe") and not os.path.isfile(cm): sys.exit("Content Manager not found: set cm_exe in acd_config.ini")
    os.makedirs("obs", exist_ok=True); s = dict(rec_path=rec_path(), started=[]); save(s); rec_path(os.path.join(F, "obs").replace("\\", "/"))
    look_on(s)
    if o.audio_gain: s["audio_gain"] = gain(o.audio_gain); save(s)
    if status() is None:
        env = dict(os.environ, PYTHONPATH=os.path.join(HOME, "python")); lg = open("bridge.log", "ab"); s["bridge"] = subprocess.Popen([sys.executable, "-m", "ai_director_bridge.server"], cwd=F, env=env, stdout=lg, stderr=lg, stdin=subprocess.DEVNULL, creationflags=0x08000000).pid; save(s); time.sleep(2)
        if status() is None: sys.exit("the camera bridge did not start: see _files/bridge.log, then run stop")
    print("bridge ok"); subprocess.Popen([os.path.join(C.OBS_BIN, "obs64.exe"), "--profile", C.OBS_PROFILE, "--collection", C.OBS_PROFILE, "--minimize-to-tray", "--disable-updater", "--disable-shutdown-check"], cwd=C.OBS_BIN, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(20):
        time.sleep(1)
        if pid("obs64.exe"): break
    s["obs"] = pid("obs64.exe"); save(s); print("OBS ok, recording into _files/obs")
    if not pid("acs.exe"):
        subprocess.Popen([cm, rp], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); print("Content Manager is opening the replay ...", flush=True)
    t = time.time()
    while not (status() or {}).get("connected"):
        if time.time() - t > o.wait: sys.exit("AC did not connect to the camera bridge. Is the replay on screen? Is the AI Director app installed (acd doctor)? Then run stop and try again")
        time.sleep(2)
    s["ac"] = pid("acs.exe"); save(s); time.sleep(15); print("AC ok, replay loaded, camera connected. Leave the PC alone while it records.\nnext:  acd run <project> gates, then record")
def stop():
    s = load()
    if not s: print("no session noted here: nothing to stop"); return
    try: urllib.request.urlopen(urllib.request.Request(BASE + "/command", data=b'{"cmd":"release_camera","params":{}}', headers={"Content-Type": "application/json"}), timeout=5)
    except OSError: pass
    left = []
    if s.get("ac") and pid("acs.exe") == s["ac"]:
        post(s["ac"], "", "Assetto Corsa", 0x10)
        if not gone("acs.exe", s["ac"], 25): left.append("Assetto Corsa")
    p = s.get("obs")
    if p and pid("obs64.exe") == p:
        post(p, "QWindowIcon", "OBS ", 0x10)
        if not gone("obs64.exe", p, 12): post(p, "#32770", "OBS has crashed", 0x111, 7)          # OBS 32 can show this box while closing; 7 = No (do not copy the log)
        if not gone("obs64.exe", p, 8): left.append("OBS")
    if s.get("bridge") and (status() is not None):
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(s["bridge"])], capture_output=True)      # our own hidden Python process, it has no window to close
    if left: sys.exit(f"still open: {', '.join(left)}. Close it yourself, then run stop again (the OBS settings are put back then)")
    rec_path(s["rec_path"])
    if s.get("audio_gain") is not None: gain(s["audio_gain"])
    look_off(s)
    os.remove(ST); print("closed, settings put back")
if o.what == "status": print(json.dumps(dict(session=load(), bridge=status() is not None, ac_connected=bool((status() or {}).get("connected")), obs=bool(pid("obs64.exe")), ac=bool(pid("acs.exe"))), indent=1))
else: dict(start=start, stop=stop)[o.what]()
