"""Record one ACC shot through OBS (ACC plays at 1x, its own sound) and line it up with the camera log.
python acc_rec.py <id> <shots.json>   ->  takes/<id>.mkv (the untouched OBS file), takes/<id>.json (camera log, sync result)
Needs: ACC in front with the replay open and F7 on, the director running (bridge on 9788), OBS on the ACC_Director profile."""
import ctypes, glob, json, os, shutil, subprocess, sys, time, urllib.request
from ctypes import wintypes
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
u, k32 = ctypes.windll.user32, ctypes.windll.kernel32
EXE = "ac2-win64-shipping.exe"
URL = "http://127.0.0.1:9788"

def call(cmd, params=None):
    r = urllib.request.Request(URL + "/command", json.dumps({"cmd": cmd, "params": params or {}}).encode(), {"Content-Type": "application/json"})
    try: d = json.load(urllib.request.urlopen(r, timeout=10))
    except urllib.error.HTTPError as e: raise SystemExit(f"{cmd}: {e.code} {e.read().decode()[:400]}")
    if not d.get("ok"): raise SystemExit(f"{cmd}: {d.get('error')}")
    return d["data"]
def front_exe():
    pid = wintypes.DWORD(); u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(pid))
    h = k32.OpenProcess(0x1000, False, pid.value); b = ctypes.create_unicode_buffer(520); n = wintypes.DWORD(520)
    if not h: return ""
    k32.QueryFullProcessImageNameW(h, 0, b, ctypes.byref(n)); k32.CloseHandle(h); return os.path.basename(b.value)
def focus():
    """ACC to the front (found by its program name, like keys.focus_ac in the AC projects)"""
    if front_exe().lower() == EXE: return True
    found = []
    @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    def each(h, _):
        c = ctypes.create_unicode_buffer(64); u.GetClassNameW(h, c, 64); pid = wintypes.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if c.value == "UnrealWindow" and u.IsWindowVisible(h) and pid.value in pids: found.append(h)
        return True
    pids = [int(l.split(",")[1].strip('"')) for l in subprocess.run(["tasklist", "/fo", "csv", "/nh", "/fi", f"imagename eq {EXE}"], capture_output=True, text=True).stdout.splitlines() if "," in l]
    u.EnumWindows(each, 0)
    if found: u.keybd_event(0x12, 0, 0, 0); u.keybd_event(0x12, 0, 2, 0); u.ShowWindow(found[0], 5); u.SetForegroundWindow(found[0]); time.sleep(1)
    return front_exe().lower() == EXE
def press(vk):                                            # F13 / F14: OBS start and stop, nothing else listens to them
    u.keybd_event(vk, u.MapVirtualKeyW(vk, 0), 0, 0); time.sleep(.08); u.keybd_event(vk, u.MapVirtualKeyW(vk, 0), 2, 0)
def run_shot(rid, shot, sync=True):
    """starts a live shot and waits for its report"""
    seen = json.load(urllib.request.urlopen(URL + "/events?since=0", timeout=5)); after = seen.get("next", 0)
    rid = f"{rid}_{int(time.time())}"
    call("shot_run", dict(id=rid, live=True, sync=sync, **shot)); end = time.time() + shot["t1"] - shot["t0"] + 15
    while time.time() < end:
        e = json.load(urllib.request.urlopen(f"{URL}/events?since={after}", timeout=5))
        for x in e["events"]:
            d = x.get("data") or {}
            if x.get("kind") == "shot_done" and d.get("id") == rid:
                if d.get("error"): raise SystemExit("shot failed: " + d["error"])
                return d
        time.sleep(.1)
    raise SystemExit("no answer from the shot")

def small(path, w=128, h=80):
    o = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={w}:{h}:flags=area", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    return np.frombuffer(o, np.uint8).reshape(-1, h, w).astype(np.float32)
def sync(frames, claps, fps=60):
    """video time of replay time 0, from the sky cuts: the offset at which every logged cut falls on a frame that changed.
    Many cuts at uneven distances narrow it to less than a frame; `plus_minus_ms` is half the range that fits equally well."""
    step = np.r_[0, np.abs(np.diff(frames, axis=0)).mean((1, 2))]; t = np.array([x for x, _ in claps])
    def at(o): return np.ceil((t + o) * fps - 1e-6).astype(int)
    grid = np.arange(-t[0], len(frames) / fps - t[-1], .001); best = []
    for o in grid:
        n = at(o); best.append(step[n].clip(max=40).sum() if n.min() >= 1 and n.max() < len(step) else -1)
    best = np.array(best)
    if not len(best) or best.max() < 0: raise SystemExit("sync: the recording is shorter than the shot")
    i = int(best.argmax()); a = b = i; ok = best.max() * .97
    while a > 0 and best[a - 1] >= ok: a -= 1
    while b < len(best) - 1 and best[b + 1] >= ok: b += 1
    o = float((grid[a] + grid[b]) / 2); near = np.abs(grid - o) > .02
    return dict(offset=o, plus_minus_ms=round((b - a) / 2 + .5, 1), strength=[round(float(x), 1) for x in step[at(o)]],
                typical_step=round(float(np.median(step)), 2), next_best=round(float(best[near].max() / best.max()), 2))

if __name__ == "__main__":
    rid, shot = sys.argv[1], json.load(open(sys.argv[2], encoding="utf8"))[sys.argv[1]]
    if not focus(): raise SystemExit("ACC is not in front: " + front_exe())
    had = set(glob.glob(ROOT + "/obs/*.mkv")); press(0x7C); time.sleep(1.5)
    try: d = run_shot(rid, shot)
    finally: time.sleep(.5); press(0x7D); time.sleep(3)
    new = sorted(set(glob.glob(ROOT + "/obs/*.mkv")) - had)
    if not new: raise SystemExit("OBS wrote no file")
    out = f"{ROOT}/takes/{rid}.mkv"; shutil.move(new[-1], out)
    f = small(out); s = sync(f, d["report"]["claps"]); d["shot"], d["sync"] = shot, s
    json.dump(d, open(f"{ROOT}/takes/{rid}.json", "w"))
    a, b = [int(round((t + s["offset"]) * 60)) for t in (shot["t0"], shot["t1"])]; step = np.abs(np.diff(f[a:b + 1], axis=0)).mean((1, 2))
    print(rid, "sync", s, "| frames", b - a, "repeated", int((step < .02).sum()), "| front", front_exe())
