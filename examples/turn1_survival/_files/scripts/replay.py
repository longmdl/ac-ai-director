"""Direct .acreplay reader (v16): car index + per-frame arrays. No game needed."""
import struct, os, numpy as np
import acd; P = acd.replay_path()   # replay= in project.ini
mm = np.memmap(P, np.uint8, "r"); SZ = len(mm)
NF = 57712; DT = 0.030
def _s(o):
    n = struct.unpack("<I", mm[o:o+4].tobytes())[0]
    if n > 200: raise ValueError(n)
    return mm[o+4:o+4+n].tobytes().decode("utf8", "replace"), o + 4 + n
def index():
    o = 61 + NF * 52; cars = []
    while o < SZ - 100 and len(cars) < 36:
        h = []; q = o
        for _ in range(5): s, q = _s(q); h.append(s)
        nf, nw = struct.unpack("<II", mm[q:q+8].tobytes()); st = 276 + 4 * nw
        d0 = q + 8 + 20
        cars.append(dict(model=h[0], driver=h[1], team=h[3], skin=h[4], nf=nf, nw=nw, stride=st, d0=d0))
        e = d0 + (nf - 1) * st + 276 - 20   # about the end; look for the next valid header
        for k in range(e - 400, e + 400000):
            try:
                n = int(mm[k]) | int(mm[k+1]) << 8 | int(mm[k+2]) << 16
                if 3 < n < 60 and mm[k+3] == 0:
                    a, q2 = _s(k); 
                    if not a.isascii() or not all(c.isalnum() or c in "_-." for c in a): continue
                    b, q2 = _s(q2); c, q2 = _s(q2); d, q2 = _s(q2); f, q2 = _s(q2)
                    x, w = struct.unpack("<II", mm[q2:q2+8].tobytes())
                    if x == nf and w < 60: break
            except Exception: pass
        else: print("no next after", len(cars)); break
        cars[-1]["gap"] = k - e; o = k
    return cars
def raw(c):
    n = c["nf"]; return np.lib.stride_tricks.as_strided(mm[c["d0"]:], (n - 1, c["stride"]), (c["stride"], 1))
def f(c, off, dt, k=1):
    r = np.array(raw(c)[:, off:off + np.dtype(dt).itemsize * k]); return r.view(dt).reshape(len(r), k) if k > 1 else r.view(dt).ravel()
