"""Proves the check: takes a real good take, damages it on purpose in every way we have seen, and expects FAIL each time (and PASS undamaged).
python test_smooth_check.py <good take without ending>     about a minute, no game needed"""
import json, subprocess, sys, tempfile, os
import cv2, numpy as np
import smooth_check as S
from concurrent.futures import ThreadPoolExecutor
def main(base, sec=6):
    d = json.load(open(base + ".json")); a = d["shot"]["t0"] + 1; ss = a + d["sync"]["offset"] + .004; n = sec * 60; F = S.read(base + ".mp4", ss, n + 3); _, L = S.check_log(d, a, a + sec); T = a + np.arange(n + 1) / 60; box = S.boxes_from(L, T); r = np.random.default_rng(1)
    def judge(G, B=None):
        cv2.setNumThreads(1); B = B or box; m = min(len(G) - 2, n); return S.judge_picture(np.array([(*S._car(G[k], G[k + 1], B[k]), *S._ground(G[k], G[k + 1], G[k + 2], B[k]), 0) for k in range(m)], float))
    sh = lambda f, x, y: cv2.warpAffine(f, np.float32([[1, 0, x], [0, 1, y]]), (S.W, S.H), borderMode=cv2.BORDER_REPLICATE)
    def move(xy): return lambda: np.stack([sh(f, *v) for f, v in zip(F, xy)])          # xy in finished px
    z = np.zeros((len(F), 2)); k = np.arange(len(F)); u = S.UP
    def one(px, every): v = z.copy(); v[every // 2::every, 1] = px / u; return v
    wob = lambda px, hz: np.c_[px / u * np.sin(2 * np.pi * hz * k / 60), .6 * px / u * np.cos(2 * np.pi * hz * k / 60)]
    pick = lambda i: (lambda: F[np.clip(i, 0, len(F) - 1)])
    rep = k.copy(); rep[100:] -= 1; rep[200:] -= 1; skip = k + (k > 100) + (k > 200); beat = k.copy(); beat[60::40] -= 1
    cases = [("undamaged", True, lambda: F), ("three jolts of 12 px", False, move(one(12, 90))), ("tremble 8 px at 3 per second", False, move(wob(8, 3))), ("tremble 8 px at 8 per second", False, move(wob(8, 8))), ("random shake 6 px", False, move(r.normal(0, 6 / u, z.shape))),
             ("two repeated pictures", False, pick(rep)), ("two missing pictures", False, pick(skip)), ("a repeat and a catch-up every 0.7 s", False, pick(beat)), ("stands still", False, lambda: np.repeat(F[:1], len(F), 0)), ("black", False, lambda: F * 0), ("hardly visible wobble 1 px", True, move(wob(1, 3)))]
    def run(c):
        R = judge(c[2]()); ok = all(x[1] for x in R); return c[0], ok == c[1], ok, [x[0] for x in R if not x[1]]
    with ThreadPoolExecutor(4) as ex: out = list(ex.map(run, cases))
    # faults only the log can show
    for name, f in (("log: camera pushed 5 cm by the game", lambda x, i: x["shown"].__setitem__(0, x["shown"][0] + (5 if i > 200 else 0))), ("log: one frame of 40 ms", lambda x, i: x.__setitem__("dt", .04 if i == 200 else x["dt"]))):
        q = json.loads(json.dumps(d)); [f(x, i) for i, x in enumerate(q["frames"])]; R, _ = S.check_log(q, a, a + sec); ok = all(x[1] for x in R); out.append((name, not ok, ok, [x[0] for x in R if not x[1]]))
    q = dict(d, frames=None); out.append(("log: missing", not S.check_log(q, a, a + sec)[0][0][1], False, ["log complete"]))
    for n_, good, ok, why in out: print("right" if good else "WRONG", "|", n_, "->", "PASS" if ok else "FAIL " + ", ".join(why))
    print("TEST", "PASSED" if all(o[1] for o in out) else "FAILED"); return all(o[1] for o in out)
if __name__ == "__main__": sys.exit(0 if main(sys.argv[1]) else 1)
