"""One-time setup of this PC. Run it as  acd setup  (it can be repeated: what is already in place is left alone).

  acd setup                      all steps
  acd setup obs fonts            only these steps
  acd setup --dry-run            say what would change, change nothing
  acd setup --undo [steps]       put back what setup changed (from setup_backup\\state.json)

steps
  packages   Python packages, inside this checkout's .venv
  voice      a second environment (.venv-voice) with faster-whisper, which times and checks the narration (about 1 GB, plus a 3 GB model on first use)
  config     acd_config.ini with the program paths found on this PC, and an empty .env for the Fish Audio key
  app        AI Director camera app -> <Assetto Corsa>\\apps\\lua\\ai_director
  obs        OBS profile and scene collection "AI_Director" (your own profiles are not touched)
  fonts      Alexandria, Inter, Roboto for the current Windows user (open licence)
  premiere   SUM Bridge extension, so that the Premiere project is built without clicks
  nvstudio   only when you name it:  acd setup nvstudio --zip "NVSTUDIO1.1.zip"   your own copy of NV Studio by NightVenom (docs/NVSTUDIO.md)
Not installed by this: Assetto Corsa, Content Manager, CSP, OBS, ffmpeg, Premiere. acd doctor says what is missing."""
import argparse, json, os, re, shutil, subprocess, sys, time
HOME = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.join(HOME, "pipeline")); import acd_core as C
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import nvstudio as NV
for f in (sys.stdout, sys.stderr): f.reconfigure(encoding="utf8", errors="replace")
STEPS = ("packages", "voice", "config", "app", "obs", "fonts", "premiere"); EXTRA = ("nvstudio",); BK = os.path.join(HOME, "setup_backup"); STATE = os.path.join(BK, "state.json")
AP = os.environ.get("APPDATA", ""); LAD = os.environ.get("LOCALAPPDATA", "")
def state(): return json.load(open(STATE, encoding="utf8")) if os.path.exists(STATE) else {}
def save(s): os.makedirs(BK, exist_ok=True); json.dump(s, open(STATE, "w", encoding="utf8"), ensure_ascii=False, indent=1)
def running(exe): return exe.lower() in subprocess.run(["tasklist", "/NH", "/FI", f"IMAGENAME eq {exe}"], capture_output=True, text=True, errors="replace").stdout.lower()
def same(a, b):
    """same files in b as in a (line endings do not count)"""
    for d, sub, F in os.walk(a):
        sub[:] = [x for x in sub if x != "__pycache__"]
        for f in F:
            q = os.path.join(b, os.path.relpath(os.path.join(d, f), a))
            if not os.path.isfile(q) or open(q, "rb").read().replace(b"\r\n", b"\n") != open(os.path.join(d, f), "rb").read().replace(b"\r\n", b"\n"): return False
    return True
class Stop(Exception): pass
class Setup:
    def __init__(s, dry, zip=None): s.dry = dry; s.zip = zip; s.st = state(); d = os.path.join(BK, time.strftime("%Y%m%d_%H%M%S")); s.dir = next(p for p in (d + f"_{n}" * (n > 1) for n in range(1, 1000)) if not os.path.exists(p))      # never into an older backup
    def do(s, text): print(("  would " if s.dry else "  ") + text); return not s.dry
    def put(s, step, src, dst):
        """copy a file or folder over dst, keeping the old one in setup_backup; the first original is the one undo returns to"""
        old = None
        if os.path.lexists(dst):
            old = os.path.join(s.dir, step, os.path.basename(dst)); os.makedirs(os.path.dirname(old), exist_ok=True)
            shutil.copytree(dst, old) if os.path.isdir(dst) else shutil.copy2(dst, old); shutil.rmtree(dst) if os.path.isdir(dst) else os.remove(dst); print(f"  the old one is kept in {os.path.relpath(old, HOME)}")
        os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__")) if os.path.isdir(src) else shutil.copy2(src, dst)
        L = s.st.setdefault(step, {}).setdefault("files", [])
        if not any(x["dst"] == dst for x in L): L.append(dict(dst=dst, old=old and os.path.relpath(old, HOME)))
        save(s.st)
    def ps(s, script, *a):
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script, *a], capture_output=True, text=True, errors="replace")
        if r.returncode: raise Stop((r.stderr or r.stdout).strip()[-600:])
    def pip(s, py, *a):
        if subprocess.run([py, "-m", "pip", "install", "--disable-pip-version-check", "-q", *a]).returncode: raise Stop("pip failed: check the internet connection and try again")
    # ---- steps
    def packages(s):
        if sys.prefix == sys.base_prefix: print("  note: this is the system Python, not the checkout's .venv (use  acd setup)")
        if s.do("install the packages of pipeline/requirements.txt and the camera bridge"): s.pip(sys.executable, "-r", os.path.join(HOME, "pipeline", "requirements.txt")); s.pip(sys.executable, "-e", os.path.join(HOME, "python"))
    def voice(s):
        if subprocess.run([C.VOICE_PY, "-c", C.VOICE_TEST], capture_output=True).returncode == 0: print(f"  already there: {C.VOICE_PY}"); return
        d = os.path.join(HOME, ".venv-voice"); py = os.path.join(d, "Scripts", "python.exe")
        if s.do("create .venv-voice and install faster-whisper"):
            if not os.path.exists(py) and subprocess.run([sys.executable, "-m", "venv", d]).returncode: raise Stop("could not create .venv-voice")
            s.pip(py, *C.VOICE_PACKAGES)
            if subprocess.run([py, "-c", C.VOICE_TEST]).returncode: raise Stop("faster-whisper is installed but cannot open a sound file")
    def config(s):
        p = os.path.join(HOME, "acd_config.ini")
        if os.path.exists(p): print("  acd_config.ini is there already")
        elif s.do("write acd_config.ini"):
            cm = C.cm_exe(); q = lambda k, v, ok: f"{k} = {v}\n" if ok else f"; NOT FOUND, fill in:\n; {k} =\n"
            t = "; paths of this PC (git-ignored). Written by acd setup, change what is wrong. Meaning of each line: pipeline/acd_config.example.ini\n[paths]\n" + q("ac_root", C.AC_ROOT, os.path.isfile(os.path.join(C.AC_ROOT, "acs.exe"))) + q("ac_docs", C.AC_DOCS, os.path.isdir(C.AC_DOCS)) + q("cm_exe", cm, cm) + q("obs_bin", C.OBS_BIN, os.path.isdir(C.OBS_BIN)) + q("premiere_dir", C.PREMIERE_DIR, C.PREMIERE_DIR) + "; name shown and said at the end of the video, and its logo (PNG; empty = the SUM logo)\nchannel = Saigon United Motorsport\nlogo =\n"
            open(p, "w", encoding="utf8").write(t); print("\n".join("    " + l for l in t.splitlines() if "=" in l and l[0] != ";"))
        e = os.path.join(HOME, ".env")
        if os.path.exists(e): print("  .env is there already")
        elif s.do("create .env (empty): open it in Notepad and paste your Fish Audio key after FISH_KEY="): shutil.copy(os.path.join(HOME, ".env.example"), e)
    def app(s):
        src, dst = os.path.join(HOME, "lua", "ai_director"), os.path.join(C.AC_ROOT, "apps", "lua", "ai_director")
        if not os.path.isfile(os.path.join(C.AC_ROOT, "acs.exe")): raise Stop(f"Assetto Corsa not found in {C.AC_ROOT}: set ac_root in acd_config.ini")
        if os.path.isdir(dst) and same(src, dst): print("  already installed, same version"); return
        if running("acs.exe"): raise Stop("Assetto Corsa is running: close it first")
        if s.do(f"copy the camera app to {dst}"):
            try: s.put("app", src, dst)
            except PermissionError: raise Stop("Windows refused to write there. Open the terminal with 'Run as administrator' and run  acd setup app  again")
    def obs(s):
        b = os.path.join(AP, "obs-studio", "basic"); prof, scn = os.path.join(b, "profiles", "AI_Director"), os.path.join(b, "scenes", "AI_Director.json")
        if os.path.isdir(prof) and os.path.isfile(scn): print("  the AI_Director profile is there already (delete it in OBS, or use --undo obs, to get a fresh one)"); return
        if running("obs64.exe"): raise Stop("OBS is running: close it first")
        if s.do("add the AI_Director profile and scene collection to OBS"):
            here = os.path.join(HOME, "pipeline", "obs"); s.put("obs", os.path.join(here, "profiles", "AI_Director"), prof); s.put("obs", os.path.join(here, "scenes", "AI_Director.json"), scn)
            ini = os.path.join(prof, "basic.ini"); t = open(ini, encoding="utf8").read(); import re
            rec = os.path.join(HOME, "projects", "_obs"); os.makedirs(rec, exist_ok=True); t = re.sub(r"(?m)^RecFilePath=.*$", lambda m: "RecFilePath=" + rec.replace("\\", "/"), t)
            if not shutil.which("nvidia-smi"):
                t = t.replace("RecEncoder=obs_nvenc_h264_tex", "RecEncoder=obs_x264"); json.dump(dict(rate_control="CRF", crf=16, preset="veryfast"), open(os.path.join(prof, "recordEncoder.json"), "w")); print("  no NVIDIA card found: recording uses the CPU encoder (x264)")
            open(ini, "w", encoding="utf8").write(t)
    def fonts(s):
        src = os.path.join(C.SUM_STYLE, "fonts"); d = os.path.join(LAD, "Microsoft", "Windows", "Fonts"); want = [f for f in os.listdir(src) if f.lower().endswith(".ttf")]
        if all(os.path.isfile(os.path.join(d, f)) or os.path.isfile(os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", f)) for f in want): print("  already installed"); return
        if s.do("install the fonts for this Windows user"): s.ps(os.path.join(C.PREMIERE_PANEL, "install_fonts.ps1")); s.st.setdefault("fonts", {})["installed"] = True; save(s.st)
    def premiere(s):
        if not C.PREMIERE_DIR: print("  Premiere Pro not found: skipped (final.mp4 does not need it)"); return
        dst = os.path.join(AP, "Adobe", "CEP", "extensions", "com.sum.prbridge"); jf = os.path.join(dst, "jobs_dir.txt"); mine = os.path.join(C.PREMIERE_PANEL, "jobs")
        j = ""
        if os.path.isfile(jf): j = open(jf, encoding="utf8", errors="replace").read().strip()
        elif os.path.isfile(os.path.join(dst, "watcher.js")):
            import re; m = re.search(r"var JOBS = '([^']+)'", open(os.path.join(dst, "watcher.js"), encoding="utf8", errors="replace").read()); j = m[1] if m else ""
        if j:
            if os.path.normcase(os.path.normpath(j)) == os.path.normcase(os.path.normpath(C.PREMIERE_JOBS)): print("  SUM Bridge is installed and this checkout uses it"); return
            if os.path.isdir(j):
                if s.do(f"use the SUM Bridge that is installed already (its jobs folder goes into acd_config.ini as premiere_jobs)"):
                    p = os.path.join(HOME, "acd_config.ini"); t = open(p, encoding="utf8").read() if os.path.exists(p) else "[paths]\n"; open(p, "w", encoding="utf8").write(t.rstrip("\n") + f"\npremiere_jobs = {j}\n")
                return
        if s.do("install the SUM Bridge extension and allow unsigned extensions for this Windows user"):
            import winreg; was = {}
            for v in (9, 10, 11, 12): was[str(v)] = C._reg("HKEY_CURRENT_USER", rf"Software\Adobe\CSXS.{v}", "PlayerDebugMode")
            if os.path.isdir(dst): old = os.path.join(s.dir, "premiere", "com.sum.prbridge"); shutil.copytree(dst, old); old = os.path.relpath(old, HOME)
            else: old = None
            s.ps(os.path.join(C.PREMIERE_PANEL, "install.ps1")); s.st.setdefault("premiere", dict(debug=was, files=[dict(dst=dst, old=old)])); save(s.st); print("  restart Premiere if it is open")
    def nvstudio(s):
        have = NV.installed(C.AC_ROOT)
        if not s.zip:
            if all(have.values()): print("  already installed"); return
            raise Stop(f"download your own copy from {NV.SITE} , then:  acd setup nvstudio --zip \"path to the zip\"")
        import zipfile
        if not os.path.isfile(os.path.join(C.AC_ROOT, "acs.exe")): raise Stop(f"Assetto Corsa not found in {C.AC_ROOT}: set ac_root in acd_config.ini")
        if not os.path.isfile(s.zip): raise Stop(f"not found: {s.zip}")
        try:
            with zipfile.ZipFile(s.zip) as z:
                put, skip = NV.plan(z); new = []
                if z.testzip(): raise Stop("the zip is damaged: download it again")
                for i, r in put:
                    p = os.path.join(C.AC_ROOT, *r.split("/")); b = z.read(i)
                    if not (os.path.isfile(p) and os.path.getsize(p) == len(b) and open(p, "rb").read() == b): new.append((r, p, i))
                print(f"  {len(put)} files of NV Studio, {len(put) - len(new)} of them in place already, {sum(os.path.isfile(p) for _, p, _ in new)} would replace a different version"); print(f"  left out (not needed): {len(skip)} files" + (", such as " + ", ".join(skip[:3]) if skip else ""))
                if not new: print("  already installed, same version"); return
                if running("acs.exe"): raise Stop("Assetto Corsa is running: close it first")
                if not s.do(f"copy {len(new)} files into {C.AC_ROOT} (your current filter stays selected)"): return
                L = s.st.setdefault("nvstudio", {}).setdefault("files", []); known = {x["dst"] for x in L}
                for r, p, i in new:
                    old = None
                    if os.path.lexists(p): old = os.path.join(s.dir, "nvstudio", *r.split("/")); os.makedirs(os.path.dirname(old), exist_ok=True); shutil.copy2(p, old)
                    if p not in known: L.append(dict(dst=p, old=old and os.path.relpath(old, HOME))); save(s.st)          # noted before it is written, so undo works after an interruption
                    os.makedirs(os.path.dirname(p), exist_ok=True)
                    with open(p, "wb") as f: f.write(z.read(i))
        except zipfile.BadZipFile: raise Stop("this is not a zip file, or it is damaged")
        except NV.Bad as e: raise Stop(str(e))
        except PermissionError: raise Stop("Windows refused to write there. Open the terminal with 'Run as administrator' and run the command again (or --undo nvstudio)")
        if not os.path.isdir(os.path.join(C.AC_ROOT, "extension", "config-ext", "Pure LCS")): print("  note: the filter needs Pure (LCS version) by Peter Boese, which is not installed here")
        print(f"  use it for a video:  look = {NV.FILTER}  in _files\\project.ini")
    # ---- undo
    def undo(s, step):
        r = s.st.get(step)
        if not r: print("  setup changed nothing here" + (" (delete the folder .venv or .venv-voice by hand if you want)" if step in ("packages", "voice") else "")); return
        if step in ("app", "nvstudio") and running("acs.exe"): raise Stop("close Assetto Corsa first")
        if step == "obs" and running("obs64.exe"): raise Stop("close OBS first")
        if step == "premiere" and running("Adobe Premiere Pro.exe"): raise Stop("close Premiere first")
        if not s.do("put back " + (", ".join(x["dst"] for x in r["files"]) if len(r["files"]) < 5 else f"{len(r['files'])} files in {C.AC_ROOT}") if r.get("files") else "remove the fonts that setup installed"): return
        for x in r.get("files", []):
            if os.path.isdir(x["dst"]): shutil.rmtree(x["dst"])
            elif os.path.lexists(x["dst"]): os.remove(x["dst"])
            if x["old"]: o = os.path.join(HOME, x["old"]); shutil.copytree(o, x["dst"]) if os.path.isdir(o) else shutil.copy2(o, x["dst"])
        if step == "nvstudio":                     # folders that are empty now were made by setup
            for d in sorted({os.path.dirname(x["dst"]) for x in r["files"]}, key=len, reverse=True):
                while re.search(r"nvphoto|nvcam", os.path.relpath(d, C.AC_ROOT), re.I) and os.path.isdir(d) and not os.listdir(d): os.rmdir(d); d = os.path.dirname(d)
        if r.get("installed"): s.ps(os.path.join(C.PREMIERE_PANEL, "install_fonts.ps1"), "-Uninstall")
        if r.get("debug") is not None:
            import winreg
            for v, w in r["debug"].items():
                try:
                    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"Software\Adobe\CSXS.{v}", 0, winreg.KEY_SET_VALUE) as k: winreg.SetValueEx(k, "PlayerDebugMode", 0, winreg.REG_SZ, w) if w else winreg.DeleteValue(k, "PlayerDebugMode")
                except OSError: pass
        del s.st[step]; save(s.st)
def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("steps", nargs="*", metavar="step"); a.add_argument("--dry-run", action="store_true"); a.add_argument("--undo", action="store_true"); a.add_argument("--zip", help="your NV Studio zip (step nvstudio)"); o = a.parse_args()
    if o.zip and not o.steps: o.steps = ["nvstudio"]
    bad = [x for x in o.steps if x not in STEPS + EXTRA]
    if bad: sys.exit(f"unknown step {bad[0]}: {', '.join(STEPS + EXTRA)}")
    S = Setup(o.dry_run, o.zip); fail = []
    for k in (o.steps or STEPS)[::-1] if o.undo else (o.steps or STEPS):
        print(f"[{k}]", flush=True)
        try: S.undo(k) if o.undo else getattr(S, k)()
        except Stop as e: print("  NOT DONE:", e); fail.append(k)
    print("\nnot done: " + ", ".join(fail) if fail else "\nfinished. Next:  acd doctor" if not o.undo else "\nput back"); sys.exit(1 if fail else 0)
if __name__ == "__main__": main()
