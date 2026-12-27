"""R[car] = lap distance s, side offset, speed, brake, throttle, steering, position for every car that moved. Cached in data/race.pkl."""
import numpy as np, pickle, os
from tel import load, C, DT, P, SZ
import line as L
TAG = (os.path.basename(P), SZ, round(float(L.LEN), 1))
def build():
    R = {}
    for i in range(len(C)):
        d = load(i)
        if np.percentile(d["v"], 99) < 5: continue                 # empty slot, or never left the pits
        s, lat, _ = L.proj(d["p"]); ds = np.diff(s); ds[ds < -L.LEN / 2] += L.LEN; ds[ds > L.LEN / 2] -= L.LEN
        D = np.concatenate([[s[0]], s[0] + np.cumsum(ds)]); f4 = np.float32
        R[i] = dict(s=s.astype(f4), lat=lat.astype(f4), D=D.astype(f4), lap=d["lap"], cur=d["cur"], **{k: d[k].astype(f4) for k in ("v", "brk", "gas", "steer", "p")})
    os.makedirs("data", exist_ok=True); pickle.dump((TAG, R), open("data/race.pkl", "wb")); return R
def get():
    if os.path.exists("data/race.pkl"):
        t, R = pickle.load(open("data/race.pkl", "rb"))
        if t == TAG: return R
    return build()
R = get()
if __name__ == "__main__": print(len(R), "cars moved, track length %.0f m" % L.LEN)
