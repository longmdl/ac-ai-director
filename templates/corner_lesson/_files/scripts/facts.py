"""The numbers of this lesson, read from the replay. lesson.json (written by passes.py) says which corner and which passes.
Every number on screen or in the script comes from here:  python scripts/facts.py   -> prints them all"""
import json, os, numpy as np, line as L
from race import R, DT
if not os.path.exists("lesson.json"): raise SystemExit("no lesson.json yet: run  python scripts/corners.py  and  python scripts/passes.py --corner N --name \"...\"")
J = json.load(open("lesson.json", encoding="utf8")); CORNER = J["corner"]; PASS = {k: tuple(v) for k, v in J["pass"].items()}; N = J["count"]
A, AP, Z = CORNER["start"], CORNER["apex"], CORNER["end"]        # metres along the lap; Z may be past the finish line (> track length)
IN = CORNER["inside"]                                             # +1 / -1: which side of the road is the inside of this corner
ROLES = ("best", "slow", "spin", "fixed")
def rel(s): return (np.asarray(s, float) - A) % L.LEN
def norm(s): return A + rel(s)                                    # lap distance counted on from the start of the section
def track(role):
    """frame numbers and section distance (rising) of one pass"""
    c, t0 = PASS[role]; a = int(round(t0 / DT)); n = int(min(60 / DT, len(R[c]["s"]) - a)); x = rel(R[c]["s"][a:a + n]); x[0] = min(x[0], 20)
    j = np.nonzero(np.diff(x) < -L.LEN / 2)[0]; n = int(j[0]) + 1 if len(j) else n; x = np.maximum.accumulate(x[:n]); return a, a + n, A + x + np.arange(n) * 1e-6, R[c]
_T = {}
def t_at(role, s):
    """replay second at which this pass reaches lap distance s"""
    if role not in _T: _T[role] = track(role)
    a, b, x, r = _T[role]; return np.interp(s, x, np.arange(a, b) * DT)
def val(role, s, key="v"):
    a, b, x, r = (_T.get(role) or _T.setdefault(role, track(role))); return float(np.interp(s, x, r[key][a:b]))
def delta(role, s): s = np.asarray(s, float); return (t_at(role, s) - t_at(role, A)) - (t_at("best", s) - t_at("best", A))   # + = behind the best pass
_G = {}
def gap(role, ref, s):
    """seconds of one pass to another at lap distance s, level at the start of the section, + = behind. Smooth and without lag: for the delta bar"""
    import acd, sum_style as S
    if (role, ref) not in _G: (a, b, x, _), (a2, b2, x2, _) = track(role), track(ref); _G[role, ref] = S.delta_curve(x, np.arange(a, b) * DT, x2, np.arange(a2, b2) * DT, A, Z - 1)
    return _G[role, ref](s)
def gap_scale():
    """seconds at the end of the delta bar: one value for the whole video (0.5, 1 or 2), the smallest that holds the gap between the slow and the best pass"""
    m = max(abs(gap("best", "slow", s)) for s in np.arange(A, Z - 1, 5.)); return next((x for x in (.5, 1., 2.) if m <= x), 2.)
def first(role, key, lim, s0, s1, hold=.25):
    a, b, x, r = (_T.get(role) or _T.setdefault(role, track(role))); on = r[key][a:b] > lim; h = int(hold / DT)
    for k in np.nonzero((x >= s0) & (x <= s1))[0]:
        if on[k:k + h].all(): return float(x[k])
    return None
TURN = CORNER["turn"]
F = {}
for _r in PASS:
    F[_r] = dict(car=PASS[_r][0], brake=first(_r, "brk", .2, A - 1, AP, .1), gas=first(_r, "gas", .5, AP - 50, CORNER["exit"] + 150), v_brake=val(_r, CORNER["brake"]), v_turn=val(_r, TURN),
                 v_apex=val(_r, AP), v_end=val(_r, Z - 2), d_apex=float(delta(_r, AP)), d_end=float(delta(_r, Z - 1)), rank=J["rank"][_r])
def dbrake(role): return F[role]["brake"] - F["best"]["brake"]    # + = braked later than the best pass
def dgas(role): return F[role]["gas"] - F["best"]["gas"]          # + = on the throttle later
if __name__ == "__main__":
    print(f"{CORNER['name']}: {N} passes, section {A:.0f}-{Z:.0f} m, brake {CORNER['brake']:.0f}, turn-in {TURN:.0f}, apex {AP:.0f}, exit {CORNER['exit']:.0f}")
    for r, f in F.items(): print(f"{r:6} car {f['car']:2} at {PASS[r][1]:.1f} s, rank {f['rank']}/{N}: " + ", ".join(f"{k} {v:.2f}" if k[0] == "d" else f"{k} {v:.0f}" for k, v in f.items() if k not in ("car", "rank") and v is not None))
