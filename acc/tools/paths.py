"""Where things are on this PC. Every value: environment variable (ACC_WIN64, OBS_BIN, FFMPEG_NVENC, ...) > acd_config.ini [paths] > found by itself."""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); REPO = os.path.dirname(ROOT)      # <repo>/acc, <repo>
sys.path.insert(0, os.path.join(REPO, "pipeline")); import acd_core as C
UE4SS = os.path.join(ROOT, "vendor", "ue4ss_v4.0.0")
def _win64():
    steam = C._reg("HKEY_CURRENT_USER", r"Software\Valve\Steam", "SteamPath"); libs = [steam] if steam else []
    try: libs += [x.replace("\\\\", "\\") for x in re.findall(r'"path"\s+"([^"]+)"', open(os.path.join(steam, "steamapps", "libraryfolders.vdf"), encoding="utf8").read())]
    except OSError: pass
    for l in libs:
        p = os.path.normpath(os.path.join(l, "steamapps", "common", "Assetto Corsa Competizione", "AC2", "Binaries", "Win64"))
        if os.path.isfile(os.path.join(p, "AC2-Win64-Shipping.exe")): return p
    return ""
WIN64 = C.get("acc_win64") or _win64()                                   # the game's program folder
DOCS = C.get("acc_docs") or os.path.join(C.find_documents(), "Assetto Corsa Competizione")
OBS_BIN = C.OBS_BIN
FF = C.get("ffmpeg_nvenc") or "ffmpeg"                                   # an ffmpeg whose NVENC fits the installed driver
