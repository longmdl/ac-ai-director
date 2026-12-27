"""Predicts the check result of a shot list from the logs, without filming (a few seconds).  python preflight.py <shots.json> [id ...]   exit 0 = all GO"""
import json, os, sys
import numpy as np
from scipy.signal import savgol_filter
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [R + "/tools", R + "/smooth_check"]
import glide_plan as G, smooth_check as S
LIM = dict(skip=4.5, tremble=3.6, ground=.2, jolt=43)       # a little stricter than the real check, so that GO means a good chance to PASS
def look(s):
    tr = G.track(f"{R}/logs/{s['csv']}.csv"); p = G.plan(tr, s["car"], s["t0"], s["t1"], s["offset"], s["ahead"], s["fov"], s.get("sec", .45), s.get("turn", .7), sharp=s.get("sharp", False)); pos, aim = np.array(p["pos"]), np.array(p["aim"]); T = p["t0"] + np.arange(len(pos)) * p["step"]; m = (T >= s["t0"]) & (T <= s["t1"]); T, pos, aim = T[m], pos[m], aim[m]
    d = aim - pos; rot = np.c_[np.degrees(np.arcsin(d[:, 1] / np.linalg.norm(d, axis=1))), np.degrees(np.unwrap(np.arctan2(d[:, 0], d[:, 2]))), 0 * T]; ue = lambda X: np.c_[X[:, 2], X[:, 0], X[:, 1]] * 100
    t, P = tr[s["car"]]; X = np.stack([np.interp(T, t, P[:, i]) for i in range(3)], 1); q, _ = S.project(ue(pos), rot, s["fov"], ue(X) + [0, 0, 50]); z = np.linalg.norm(q - savgol_filter(q, 41, 3, axis=0), axis=1)
    v = np.linalg.norm(np.diff(pos, axis=0), axis=1); v = np.maximum(v, 1e-3); u = np.abs(2 * (v[1:] - v[:-1]) / (v[1:] + v[:-1]))
    return dict(skip=S.jolt(q).max(), tremble=max(np.sqrt((z[k:k + 60] ** 2).mean()) for k in range(0, max(1, len(z) - 59), 5)), ground=u.max(), jolt=S.jolt(pos).max() * 1000)
if __name__ == "__main__":
    spec = json.load(open(sys.argv[1])); bad = 0
    for i in sys.argv[2:] or spec:
        try: r = look(spec[i]); w = [k for k in LIM if r[k] > LIM[k]]; txt = ", ".join(f"{k} {r[k]:.2f} (limit {LIM[k]})" for k in LIM)
        except SystemExit as e: w = ["log"]; txt = str(e)
        bad += bool(w); print("GO   " if not w else "NO-GO", i, "|", txt, "" if not w else "| " + ("log a longer time with log_cars.py" if w == ["log"] else "choose another moment (clean_spots.py) or a camera farther away"))
    sys.exit(1 if bad else 0)
