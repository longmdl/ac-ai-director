"""Where does the replay itself run cleanly?  python clean_spots.py <scan.txt> ...   -> list of clean stretches (replay seconds), logs/clean.json
The replay's own clock skips in places: every car on track lurches together, always at the same replay times. No camera can hide that, so film elsewhere."""
import json, os, sys, numpy as np
from scipy.ndimage import median_filter, gaussian_filter1d
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def load(p):
    """replay time of every logged frame, car positions (frames, cars, 2) in m. Time = whole clock + frames counted from the last tick"""
    d = np.array([l.split() for l in open(p) if len(l.split()) > 50 and l.endswith("\n")], float); w = d[:, 0]; k = np.nonzero(np.diff(w) == 1)[0] + 1; i = np.arange(len(d)); t = w[k[0]] + (i - k[0]) / 60.; return t, d[:, 2:].reshape(len(d), -1, 2) / 100, w
def warp(X):
    """how fast the replay's clock ran on each frame (1 = right), from all moving cars"""
    s = np.linalg.norm(np.diff(X, axis=0), axis=-1); v = gaussian_filter1d(median_filter(s, (41, 1)), 15, axis=0); q = np.where(v > .3, s / np.maximum(v, .1), np.nan); n = np.isfinite(q).sum(1); w = np.ones(len(q)); m = n >= 3; w[m] = np.nanmedian(q[m], 1); return np.r_[1, w]
def clean(t, w, lim=.2, least=8):
    b = np.r_[t[0], t[np.abs(w - 1) > lim], t[-1]]; return [(round(float(a), 2), round(float(c), 2)) for a, c in zip(b[:-1], b[1:]) if c - a >= least]
if __name__ == "__main__":
    out = []
    for p in sys.argv[1:]:
        t, X, w = load(p); e = (t - w)[np.r_[False, np.diff(w) == 1]]; q = warp(X); c = clean(t, q); out += c; print(os.path.basename(p), f"{t[0]:.0f}-{t[-1]:.0f} s, clock drift {np.ptp(e) * 1000:.0f} ms, skipping frames {int((abs(q - 1) > .2).sum())}, clean: {sum(b - a for a, b in c):.0f} s\n ", c)
    json.dump(out, open(R + "/logs/clean.json", "w"))
