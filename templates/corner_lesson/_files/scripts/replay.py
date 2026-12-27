"""Direct .acreplay reader (format v16): track, car index and per-frame arrays, straight from the file. The game is not needed.
Frame count and frame time come from the file's own header.   python scripts/replay.py  -> prints what is in the replay (no driver names)"""
import struct, os, json, numpy as np, acd
P = acd.replay_path()            # replay= in project.ini
if not os.path.isfile(P): raise SystemExit(f"replay not found: {P}\nset replay= in _files/project.ini")
mm = np.memmap(P, np.uint8, "r"); SZ = len(mm)
def _s(o):
    n = struct.unpack("<I", mm[o:o+4].tobytes())[0]
    if n > 200: raise ValueError(n)
    return mm[o+4:o+4+n].tobytes().decode("utf8", "replace"), o + 4 + n
VERSION, _ms = struct.unpack("<Id", mm[:12].tobytes())
if VERSION != 16: raise SystemExit(f"replay format v{VERSION}: only v16 (Assetto Corsa 1.16) is supported")
_, _o = _s(12); TRACK, _o = _s(_o); LAYOUT, _o = _s(_o); NCARS, NF = struct.unpack("<II", mm[_o:_o+8].tobytes())
DT = _ms / 1000; HEAD = _o + 16  # then NF global frames of 52 bytes, then one block per car
def index():
    o = HEAD + NF * 52; cars = []
    while o < SZ - 100 and len(cars) < NCARS:
        h = []; q = o
        for _ in range(5): s, q = _s(q); h.append(s)
        nf, nw = struct.unpack("<II", mm[q:q+8].tobytes()); st = 276 + 4 * nw; d0 = q + 28
        cars.append(dict(model=h[0], driver=h[1], team=h[3], skin=h[4], nf=nf, nw=nw, stride=st, d0=d0))
        if len(cars) == NCARS: break
        e = d0 + (nf - 1) * st + 276 - 20   # about the end; look for the next valid car header
        for k in range(e - 400, min(e + 400000, SZ - 100)):
            try:
                n = int(mm[k]) | int(mm[k+1]) << 8 | int(mm[k+2]) << 16
                if 3 < n < 60 and mm[k+3] == 0:
                    a, q2 = _s(k)
                    if not a.isascii() or not all(c.isalnum() or c in "_-." for c in a): continue
                    for _ in range(4): b, q2 = _s(q2)
                    x, w = struct.unpack("<II", mm[q2:q2+8].tobytes())
                    if x == nf and w < 60: break
            except Exception: pass
        else: break
        o = k
    return cars
def cars():
    """car index, cached in data/cars.json (git-ignored: it holds the drivers' names)"""
    p = "data/cars.json"; tag = [os.path.basename(P), SZ]
    if os.path.exists(p):
        j = json.load(open(p, encoding="utf8"))
        if j["replay"] == tag: return j["cars"]
    c = index(); os.makedirs("data", exist_ok=True); json.dump(dict(replay=tag, cars=c), open(p, "w", encoding="utf8"), ensure_ascii=False); return c
def raw(c):
    n = c["nf"]; return np.lib.stride_tricks.as_strided(mm[c["d0"]:], (n - 1, c["stride"]), (c["stride"], 1))
def f(c, off, dt, k=1):
    r = np.array(raw(c)[:, off:off + np.dtype(dt).itemsize * k]); return r.view(dt).reshape(len(r), k) if k > 1 else r.view(dt).ravel()
if __name__ == "__main__":
    c = cars(); print(f"{os.path.basename(P)}: track {TRACK} / {LAYOUT or '(no layout)'}, {len(c)} of {NCARS} car slots, {NF * DT / 60:.1f} min, {DT * 1000:.0f} ms per frame")
    if len(c) < NCARS: raise SystemExit("could not read every car block")
    print("cars:", ", ".join(f"{i}:{x['model']}" for i, x in enumerate(c)))
