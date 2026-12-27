"""Gets the camera loader ready (once per PC, and again after moving this folder).   python setup_ue4ss.py
Downloads UE4SS v4.0.0 from its official GitHub release, checks the file's SHA256, unpacks it to acc/vendor and points it at acc/ue4ss_mods.
Puts NOTHING into the game folder: only tools/session.py start does that, and session.py stop takes it out again."""
import hashlib, os, re, sys, urllib.request, zipfile
ROOT = os.path.dirname(os.path.abspath(__file__)); V = os.path.join(ROOT, "vendor"); D = os.path.join(V, "ue4ss_v4.0.0"); Z = os.path.join(V, "UE4SS_v4.0.0.zip")
URL = "https://github.com/UE4SS-RE/RE-UE4SS/releases/download/v4.0.0/UE4SS_v4.0.0.zip"
SHA = "251ad0d1381a241750e036f5918cbf2b5d7ec58ebc608cb2dd09d459d0c81e45"
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
def configure():
    """points UE4SS at our mods only (none of its bundled ones), and tells the mods where this folder is"""
    p = os.path.join(D, "ue4ss", "UE4SS-settings.ini"); s = open(p, encoding="utf-8-sig").read(); root = ROOT.replace("\\", "/")
    s, n = re.subn(r"(?m)^ModsFolderPath *=.*$", lambda m: f"ModsFolderPath = {root}/ue4ss_mods", s)
    if n != 1: sys.exit("STOP: UE4SS-settings.ini has no ModsFolderPath line")
    open(p, "w", encoding="utf8").write(s)
    open(os.path.join(ROOT, "ue4ss_mods", "shared", "accdir", "root.lua"), "w", encoding="utf8").write(f"return [[{root}]]\n")
    for d in ("ipc", "logs", "takes", "obs", "backup"): os.makedirs(os.path.join(ROOT, d), exist_ok=True)
if __name__ == "__main__":
    os.makedirs(V, exist_ok=True)
    if not os.path.exists(Z): print("downloading", URL); urllib.request.urlretrieve(URL, Z)
    if sha(Z) != SHA: sys.exit(f"STOP: {Z} is not the expected file (SHA256 differs). Delete it and run this again")
    if not os.path.exists(os.path.join(D, "dwmapi.dll")): zipfile.ZipFile(Z).extractall(D)
    configure(); print("READY: loader unpacked, nothing was put into the game folder")
