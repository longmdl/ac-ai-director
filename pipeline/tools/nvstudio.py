"""Installs YOUR OWN copy of NV Studio (by NightVenom, https://www.patreon.com/NightVenom) into Assetto Corsa. This repo contains none of it.
Used by  acd setup nvstudio --zip <the zip you downloaded>.  Only the known NV Studio folders are written; programs (dll, exe, bat ...) and the
frame-generation folder are left out: they replace graphics files of the game and the pipeline does not need them."""
import os, re, stat, zipfile
SITE = "https://www.patreon.com/NightVenom"; FILTER = "NVPHOTOREALISM"; APP = "apps/lua/NVPhotoStudio"
ALLOW = tuple(re.compile(x, re.I) for x in (r"apps/lua/NVPhotoStudio/.+", r"extension/lua/chaser-camera/NVcam/.+", r"extension/textures/color_grading/NVPHOTOREALISM/.+", r"system/cfg/ppfilters/NVPHOTOREALISM\.ini",
    r"system/cfg/ppfilters/purelcs_scripts/NVPHOTOREALISM[^/]*(/.+)?"))
NO_EXT = {".dll", ".exe", ".bat", ".cmd", ".com", ".ps1", ".vbs", ".js", ".msi", ".scr", ".reg", ".asi", ".sys", ".lnk", ".hta", ".jar"}; MAX = 2_000_000_000
class Bad(Exception): pass
def plan(z):
    """-> [(entry, path below the AC folder)], [what is left out]. Refuses a zip with unsafe or unknown paths as a whole."""
    L = [i for i in z.infolist() if not i.is_dir()]; N = [i.filename.replace("\\", "/") for i in L]
    for i, n in zip(L, N):
        if n.startswith("/") or ":" in n or any(p in ("", ".", "..") or p != p.rstrip(" .") for p in n.split("/")) or re.search(r"[\x00-\x1f]", n): raise Bad(f"unsafe path in the zip: {n!r}")
        if stat.S_ISLNK(i.external_attr >> 16): raise Bad(f"the zip has a link in it: {n}")
        if i.flag_bits & 1: raise Bad("the zip has a password: unpack it and zip the folders again")
    if sum(i.file_size for i in L) > MAX: raise Bad("the zip unpacks to more than 2 GB: that is not NV Studio")
    k = next((n.lower().find(APP.lower() + "/") for n in N if APP.lower() + "/" in n.lower()), -1)
    if k < 0: raise Bad(f"this is not the NV Studio zip (no {APP} in it)")
    top = next(n for n in N if APP.lower() + "/" in n.lower())[:k]; put, skip, seen = [], [], set()          # the folders may sit inside one more folder
    for i, n in zip(L, N):
        r = n[len(top):] if n.startswith(top) else None
        if r is None or not any(a.fullmatch(r) for a in ALLOW) or "/framegen/" in r.lower() or os.path.splitext(r)[1].lower() in NO_EXT: skip.append(n); continue
        if r.lower() in seen: raise Bad(f"twice in the zip: {r}")
        seen.add(r.lower()); put.append((i, r))
    if f"system/cfg/ppfilters/{FILTER}.ini".lower() not in seen: raise Bad(f"the filter {FILTER}.ini is not in this zip")
    return put, skip
def installed(root):
    return dict(app=os.path.isfile(os.path.join(root, *APP.split("/"), "manifest.ini")), camera=os.path.isfile(os.path.join(root, "extension", "lua", "chaser-camera", "NVcam", "manifest.ini")), filter=os.path.isfile(os.path.join(root, "system", "cfg", "ppfilters", FILTER + ".ini")))
