"""Open, drive and close Premiere Pro with nobody at the PC (needs the SUM Bridge extension, which starts with Premiere).

  python premiere_ctl.py status                        running? bridge alive? open projects? unsaved changes? queued jobs?
  python premiere_ctl.py open [project.prproj]         start Premiere if needed (never a second copy), wait for the bridge, open the project
  python premiere_ctl.py run <job.jsx> [--timeout S] [--name N]    open if needed, run the job, print its result
  python premiere_ctl.py close                         close normally, only if nothing is unsaved
  --run-queued   (open/run) allow a start although jobs are already waiting in jobs\\ (they run as soon as Premiere starts)

Exit codes: 0 ok | 1 failed (job error, project not opened, bad arguments) | 2 Premiere is up but the bridge doesn't answer (a dialog is
waiting, or a long job is running) | 3 not running | 4 refused (unsaved changes, several projects open, or old jobs waiting) | 5 job timeout.
It never kills Premiere, never saves, never answers a dialog, and opens no network connection.
"""
import argparse, csv, ctypes, glob, io, json, os, shutil, subprocess, sys, time
from ctypes import wintypes

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import acd_core
NAME = "Adobe Premiere Pro.exe"
JOBS = acd_core.PREMIERE_JOBS                              # must be the folder install.ps1 told the bridge to watch
LOCK = os.path.join(JOBS, "_watcher.lock")
U = ctypes.windll.user32
U.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
U.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
for f in (U.IsWindowVisible, U.IsWindowEnabled): f.argtypes = [wintypes.HWND]
for f in (U.GetWindowTextW, U.GetClassNameW): f.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]


def pids():
    r = subprocess.run(["tasklist", "/fo", "csv", "/nh", "/fi", "imagename eq " + NAME], capture_output=True, text=True).stdout
    return [int(l[1]) for l in csv.reader(io.StringIO(r)) if len(l) > 1 and l[1].isdigit()]


def exe():
    """premiere_dir in acd_config.ini (or env ACD_PREMIERE_DIR), else the newest installed version."""
    c = [acd_core.PREMIERE_DIR] if acd_core.PREMIERE_DIR else sorted(glob.glob(r"C:\Program Files\Adobe\Adobe Premiere Pro *"), reverse=True)
    for d in c:
        if os.path.isfile(os.path.join(d, NAME)): return os.path.join(d, NAME)
    raise SystemExit("Premiere Pro not found: set premiere_dir in acd_config.ini")


def windows():
    """Visible Premiere windows: (handle, class, title, enabled)."""
    P, out = set(pids()), []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(h, _):
        p = wintypes.DWORD(); U.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value in P and U.IsWindowVisible(h):
            t = ctypes.create_unicode_buffer(500); c = ctypes.create_unicode_buffer(200)
            U.GetWindowTextW(h, t, 500); U.GetClassNameW(h, c, 200)
            out.append((h, c.value, t.value, bool(U.IsWindowEnabled(h))))
        return True
    U.EnumWindows(cb, 0)
    return out


def main_window(ws): return next((w for w in ws if w[1] == "Premiere Pro"), None)


def dialog(ws):
    """Describe a dialog that blocks Premiere, or None. A modal dialog disables the main window."""
    m = main_window(ws)
    d = [w[2] or "(no title, class %s)" % w[1] for w in ws if w[1] == "#32770"]
    if d or (m and not m[3]): return "; ".join(d) or "the main window is blocked; windows: " + ", ".join(w[2] or w[1] for w in ws if w is not m)
    return None


def unsaved(ws):
    """Premiere marks unsaved changes with * at the end of its title. None = can't tell."""
    m = main_window(ws)
    return None if not m else m[2].rstrip().endswith("*")


def queued():
    os.makedirs(JOBS, exist_ok=True)
    return sorted(f for f in os.listdir(JOBS) if f.endswith(".jsx"))


def retry(fn, *a, tries=40):
    """Virus scanners and indexers hold new files for a moment."""
    for i in range(tries):
        try: return fn(*a)
        except PermissionError:
            if i == tries - 1: raise
            time.sleep(.25)


def put_aside(p):
    if os.path.exists(p):
        d = os.path.join(JOBS, "old_results"); os.makedirs(d, exist_ok=True)
        retry(os.replace, p, os.path.join(d, time.strftime("%Y%m%d_%H%M%S_") + os.path.basename(p)))


def job(name, timeout, src=None, code=None):
    """Queue one job and wait. None = no result in time; a job nobody has started is taken back so it can't run later by surprise."""
    p = os.path.join(JOBS, name + ".jsx"); out, done = p + ".out", os.path.join(JOBS, name + ".done")
    if os.path.exists(p) or os.path.exists(p + ".running"): raise SystemExit("a job named %s is already waiting or running" % name)
    put_aside(out); put_aside(done)
    if src: shutil.copyfile(src, p + ".tmp")
    else:
        with open(p + ".tmp", "w", encoding="utf-8") as f: f.write(code)
    retry(os.replace, p + ".tmp", p)                              # the bridge never sees half a file
    end = time.time() + timeout; alive = time.time()
    while time.time() < end:
        if os.path.exists(out) and os.path.exists(done):
            with retry(open, out, "r", -1, "utf-8") as f: return f.read()
        time.sleep(.3)
        if time.time() - alive > 5:
            alive = time.time()
            if not pids(): print("Premiere closed while the job was waiting"); break
    try: retry(os.remove, p)
    except FileNotFoundError: print("The job has started but not finished. Its result will appear in " + out)
    return None


def quick(code, timeout):
    n = "00_ctl_%d" % time.time_ns(); r = job(n, timeout, code=code)
    if r is not None:
        for e in (".jsx.out", ".done"): retry(os.remove, os.path.join(JOBS, n + e))
    return r


def projects(timeout):
    r = quick('var a=[];for(var i=0;i<app.projects.numProjects;i++)a.push(app.projects[i].path);"OK\\n"+a.join("\\n");', timeout)
    if r is None or not r.startswith("OK"): return None
    return [x.replace("\\\\?\\", "") for x in r.split("\n")[1:] if x]


def same(a, b): return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def blocked():
    d = dialog(windows())
    if d: print("Premiere is running, but a dialog is waiting on screen and needs a person: " + d)
    elif os.path.exists(LOCK): print("Premiere is running, and the bridge is busy with another job")
    else: print("Premiere is running, but the bridge doesn't answer. Windows: " + ", ".join(w[2] for w in windows() if w[2]))
    return 2


def ensure(run_queued):
    """(exit code, open projects). Starts Premiere if it isn't running."""
    if not pids():
        q = queued()
        if q and not run_queued:
            print("Not started: these old jobs are waiting and would run at once: " + ", ".join(q) + ". Move them away, or add --run-queued."); return 4, None
        t = time.time(); subprocess.run(["explorer.exe", exe()])   # started by Windows, so it doesn't end with the program that ran this script
        while not pids():
            if time.time() - t > 40: print("Premiere did not start"); return 1, None
            time.sleep(1)
        print("Premiere started")
    r = projects(150)
    return (blocked(), None) if r is None else (0, r)


def cmd_status(a):
    print("queued jobs: " + (", ".join(queued()) or "none"))
    if not pids(): print("Premiere is not running"); return 3
    r = projects(20)
    if r is None: return blocked()
    u = unsaved(windows())
    print("Premiere is running, bridge ok"); print("open projects: " + ("; ".join(r) or "none"))
    print("unsaved changes: " + {None: "can't tell", True: "YES", False: "no"}[u] + (" (active project only)" if len(r) > 1 else "")); return 0


def cmd_open(a):
    pr = os.path.abspath(a.project) if a.project else None
    if pr and not (os.path.isfile(pr) and pr.lower().endswith(".prproj")): print("project not found: " + pr); return 1
    c, r = ensure(a.run_queued)
    if c: return c
    if pr and not any(same(x, pr) for x in r):
        e = quick("app.openDocument(%s,true,true,true);" % json.dumps(pr), 180); r = projects(60)
        if r is None: return blocked()
        if not any(same(x, pr) for x in r): print("Premiere did not open %s (answer: %s)" % (pr, e)); return 1
    print("Premiere is ready. Open projects: " + ("; ".join(r) or "none")); return 0


def cmd_run(a):
    if not os.path.isfile(a.job): print("job file not found: " + a.job); return 1
    c, _ = ensure(a.run_queued)
    if c: return c
    r = job(a.name or os.path.splitext(os.path.basename(a.job))[0], a.timeout, src=a.job)
    if r is None:
        d = dialog(windows())
        print("TIMEOUT" + (": a dialog is waiting on screen: " + d if d else "")); return 5
    print(r); return 1 if r.startswith("ERROR") else 0


def cmd_close(a):
    if not pids(): print("Premiere is not running"); return 0
    if queued(): print("Not closed: jobs are waiting: " + ", ".join(queued())); return 4
    r = projects(20)
    if r is None: return blocked()
    if len(r) > 1: print("Not closed: several projects are open, so I can't check them all for unsaved changes: " + "; ".join(r)); return 4
    ws = windows()
    if r and unsaved(ws) is not False: print("Not closed: %s has unsaved changes" % r[0]); return 4
    U.PostMessageW(main_window(ws)[0], 0x0010, 0, 0)       # the same as clicking the window's X
    end = time.time() + 60
    while pids():
        d = dialog(windows())
        if d: print("Not closed: Premiere asks something that needs a person: " + d); return 2
        if time.time() > end: print("Premiere is still closing after 60 s"); return 2
        time.sleep(1)
    print("Premiere closed"); return 0


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = ap.add_subparsers(dest="c", required=True)
    s.add_parser("status"); s.add_parser("close")
    p = s.add_parser("open"); p.add_argument("project", nargs="?"); p.add_argument("--run-queued", action="store_true")
    p = s.add_parser("run"); p.add_argument("job"); p.add_argument("--timeout", type=float, default=120); p.add_argument("--name"); p.add_argument("--run-queued", action="store_true")
    a = ap.parse_args(); return globals()["cmd_" + a.c](a)


if __name__ == "__main__": sys.exit(main())
