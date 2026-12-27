"""One command to open and to close an ACC filming session. Nothing else may touch the loader files or the settings.
python session.py start    back up ACC and OBS settings, put in filming settings and the camera loader, start ACC, bridge, relay and OBS
python session.py stop     close them, remove the loader, put every setting back, compare hashes. Prints CLEAN or what is wrong
python session.py status"""
import glob, hashlib, json, os, re, shutil, subprocess, sys, time
import paths
from paths import ROOT, WIN64 as W, DOCS as DOC, UE4SS, OBS_BIN
LOC = os.path.expandvars(r"%LOCALAPPDATA%\AC2\Saved\Config\WindowsNoEditor"); OBS = os.path.expandvars(r"%APPDATA%\obs-studio")
SAVE = {"Config": DOC + r"\Config", "Drivers": DOC + r"\Customs\Drivers", "WindowsNoEditor": LOC}
ENV = os.environ | {"PYTHONPATH": os.path.join(paths.REPO, "python")}      # the bridge is the same one Assetto Corsa uses
LOADER = ["dwmapi.dll", "override.txt"]; STATE = ROOT + r"\ipc\session.json"; FILM = ROOT + r"\film_settings\film.json"
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
tree = lambda d: {os.path.relpath(f, d): sha(f) for f in glob.glob(d + "/**/*", recursive=True) if os.path.isfile(f)}
def running(exe): return exe.lower() in subprocess.run(["tasklist", "/fi", f"imagename eq {exe}"], capture_output=True, text=True).stdout.lower()
def loader(): return [f for f in LOADER if os.path.exists(f"{W}\\{f}")]
def close(exe):
    """asks the program to close (never kills it)"""
    subprocess.run(["taskkill", "/im", exe], capture_output=True)
    for _ in range(6 if exe == "obs64.exe" else 60):
        if not running(exe): return True
        time.sleep(.5)
    if exe == "obs64.exe":            # in the tray it does not answer; nothing is being recorded here, and the start uses --disable-shutdown-check
        subprocess.run(["taskkill", "/f", "/im", exe], capture_output=True); time.sleep(1)
        for f in glob.glob(OBS + r"\.sentinel\run_*"): os.remove(f)        # else the next start stops at a "crash detected" question
        return not running(exe)
    return False
def film_settings(menu, ini):
    """changes only the picture settings listed in film_settings/film.json; everything else in the user's files stays"""
    want = json.load(open(FILM)); s = json.load(open(menu, encoding="utf-8-sig"))
    for k, v in want["menuSettings.json"].items():
        *way, last = k.split("/"); d = s
        for w in way: d = d[w]
        if last not in d: raise KeyError(k)
        d[last] = v
    json.dump(s, open(menu, "w", encoding="utf8"), indent="\t", ensure_ascii=False)
    t = open(ini, encoding="utf-8-sig").read()
    for k, v in want["GameUserSettings.ini"].items():
        t, n = re.subn(rf"(?m)^{k}=.*$", f"{k}={v}", t)
        if n != 1: raise KeyError(k)
    open(ini, "w", encoding="utf8").write(t)
def start():
    if not os.path.isfile(W + r"\AC2-Win64-Shipping.exe"): sys.exit("STOP: ACC not found. Set acc_win64 in acd_config.ini")
    if not os.path.isfile(UE4SS + r"\dwmapi.dll"): sys.exit("STOP: the loader is missing. Run: python ../setup_ue4ss.py")
    for e in ("AC2-Win64-Shipping.exe", "acs.exe", "obs64.exe"):
        if running(e): sys.exit(f"STOP: {e} is already running. Ask the user.")
    if loader() or os.path.exists(STATE): sys.exit("STOP: an earlier session was not closed. Run: python session.py stop")
    b = f"{ROOT}\\backup\\{time.strftime('%Y%m%d_%H%M%S')}_session"; h = {"win64": tree(W)}
    for k, d in SAVE.items(): shutil.copytree(d, f"{b}\\{k}"); h[k] = tree(d)
    os.makedirs(b + r"\obs"); 
    for f in ("global.ini", "user.ini"):
        if os.path.exists(f"{OBS}\\{f}"): shutil.copy2(f"{OBS}\\{f}", b + r"\obs")
    json.dump(h, open(b + r"\hashes.json", "w")); s = dict(backup=b, pids=[]); json.dump(s, open(STATE, "w"))
    film_settings(SAVE["Config"] + r"\menuSettings.json", LOC + r"\GameUserSettings.ini")
    shutil.copytree(ROOT + r"\obs_profile\ACC_Director", OBS + r"\basic\profiles\ACC_Director", dirs_exist_ok=True); shutil.copy2(ROOT + r"\obs_profile\ACC_Director.json", OBS + r"\basic\scenes")
    q = OBS + r"\basic\profiles\ACC_Director\basic.ini"; t = open(q, encoding="utf-8-sig").read().replace("@ACC_OBS@", ROOT.replace("\\", "/") + "/obs"); open(q, "w", encoding="utf-8-sig").write(t)
    shutil.copy2(UE4SS + r"\dwmapi.dll", W); open(W + r"\override.txt", "w").write(UE4SS.replace("\\", "/") + "/ue4ss")
    for f in glob.glob(ROOT + r"\ipc\*"):
        if f != STATE and os.path.isfile(f): os.remove(f)
    for n, a in (("bridge", ["-m", "ai_director_bridge.server", "--port", "9788"]), ("relay", ["acc_relay.py"])):
        p = subprocess.Popen([sys.executable, *a], cwd=ROOT + r"\python", stdout=open(f"{ROOT}\\logs\\{n}_session.log", "w"), stderr=subprocess.STDOUT, creationflags=0x00000208, env=ENV); s["pids"].append(p.pid)
    json.dump(s, open(STATE, "w")); os.startfile("steam://rungameid/805550")
    subprocess.Popen([OBS_BIN + r"\obs64.exe", "--profile", "ACC_Director", "--collection", "ACC_Director", "--disable-updater"], cwd=OBS_BIN, creationflags=0x00000208)
    print("STARTED, backup in", b)
def stop():
    if not os.path.exists(STATE): print("no open session"); return status()
    s = json.load(open(STATE)); b = s["backup"]; bad = []
    for e in ("AC2-Win64-Shipping.exe", "obs64.exe"):
        if running(e) and not close(e): bad.append(f"{e} did not close: close it by hand, then run stop again")
    if bad: sys.exit("NOT CLEAN: " + "; ".join(bad))
    for p in s["pids"]: subprocess.run(["taskkill", "/f", "/pid", str(p)], capture_output=True)
    time.sleep(3)
    for f in loader(): os.remove(f"{W}\\{f}")
    h = json.load(open(b + r"\hashes.json"))
    for k, d in SAVE.items():
        shutil.copytree(d, f"{b}\\written_by_acc\\{k}", dirs_exist_ok=True); shutil.copytree(f"{b}\\{k}", d, dirs_exist_ok=True)
        now = tree(d); bad += [f"{k}\\{f} differs" for f in h[k] if now.get(f) != h[k][f]]
    for f in glob.glob(b + r"\obs\*"): shutil.copy2(f, OBS)
    shutil.rmtree(OBS + r"\basic\profiles\ACC_Director", ignore_errors=True)
    for f in glob.glob(OBS + r"\basic\scenes\ACC_Director.json*"): os.remove(f)
    if tree(W) != h["win64"]: bad.append("the Win64 folder is not as it was")
    if loader(): bad.append("loader files still there: " + ", ".join(loader()))
    if not bad: os.remove(STATE)
    print("CLEAN: dwmapi.dll and override.txt are gone, all settings are back" if not bad else "NOT CLEAN: " + "; ".join(bad)); return not bad
def relay():
    """starts the relay again if it died"""
    s = json.load(open(STATE)); p = subprocess.Popen([sys.executable, "acc_relay.py"], cwd=ROOT + r"\python", stdout=open(ROOT + r"\logs\relay_session.log", "a"), stderr=subprocess.STDOUT, creationflags=0x208); s["pids"].append(p.pid); json.dump(s, open(STATE, "w")); print("relay started")
def status():
    print("loader files in the game folder:", loader() or "none", "| ACC running:", running("AC2-Win64-Shipping.exe"), "| OBS running:", running("obs64.exe"), "| session open:", os.path.exists(STATE)); return True
if __name__ == "__main__":
    sys.exit(0 if {"start": start, "stop": stop, "status": status, "relay": relay}[sys.argv[1]]() in (None, True) else 1)
