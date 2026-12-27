"""Find the lesson in the data: every pass of every car through one corner + the straight after it, compared.
  python scripts/corners.py                                   list the corners first
  python scripts/passes.py --corner 3 --name "Turn 3"         measure that corner, suggest the passes, write lesson.json
  python scripts/passes.py --corner 3 --name "Turn 3" --best 12 --slow 4 [--spin 40] [--fixed 7]   choose passes by their # in the list
Only car numbers are printed. A driver who makes a mistake is never named in the video.
Roles: best = fastest through the whole section; slow = faster to the apex but slower at the end of the straight (the lesson);
spin (optional) = lost the car there; fixed (optional) = same car as slow, a later and better lap."""
import argparse, json, numpy as np, line as L
from corners import corners
from race import R, DT
def measure(C):
    A, AP, Z = C["start"], C["apex"], C["end"]; LX = Z - A; rel = lambda s: (s.astype(float) - A) % L.LEN; out = []
    for car, r in R.items():
        x = rel(r["s"]); st = np.nonzero((x[1:] < 40) & (x[:-1] > L.LEN - 60))[0] + 1
        for a in st:
            m = int(60 / DT); y = x[a:a + m]; j = np.nonzero(y >= LX)[0]
            if not len(j): continue
            b = int(j[0]) + 1; y = y[:b]
            if b < 20 or np.abs(np.diff(y)).max() > 15: continue                # teleport / back to pits
            y = np.maximum.accumulate(y) + np.arange(b) * 1e-6; t = np.arange(b) * DT; T = lambda s: float(np.interp(s - A, y, t)); g = lambda k, s: float(np.interp(s - A, y, r[k][a:a + b]))
            z = (y > C["brake0"] - A - 60) & (y < C["exit"] - A + 120); v = r["v"][a:a + b]; br = np.nonzero(r["brk"][a:a + b] > .2)[0]; p = r["p"][a:a + b]; near = 99.
            for o, q in R.items():
                if o != car: near = min(near, float(np.linalg.norm(q["p"][a:a + b][z] - p[z], axis=1).min()))
            out.append(dict(car=car, t0=round(a * DT, 2), T=T(Z), ta=T(AP) - T(A), vturn=g("v", C["turn"]), vmin=float(v[z].min()), brake=float(A + y[br[0]]) if len(br) else None, v0=g("v", A + 5), near=near))
    med = np.median([p["T"] for p in out]) if out else 0
    for p in out: p["spin"] = p["vmin"] < 25 and p["v0"] > 80 and p["T"] > med + 2.5
    return sorted(out, key=lambda p: p["T"])
def suggest(P):
    ok = [p for p in P if not p["spin"]]; best = ok[0]; pick = dict(best=best); c = []
    for p in ok[1:]:
        ga, ge = best["ta"] - p["ta"], p["T"] - best["T"]
        if ga > .08 and .15 < ge < 2.5: c.append((min(ga, .5) + min(ge, .6) + (.15 if p["car"] != best["car"] else 0) + (.15 if any(q["spin"] and q["car"] == p["car"] for q in P) else 0) + (.1 if p["near"] > 12 else 0), p["t0"], p))
    if c: pick["slow"] = max(c, key=lambda k: k[:2])[2]
    s = pick.get("slow")
    sp = [p for p in P if p["spin"]]; same = [p for p in sp if s and p["car"] == s["car"]]
    if sp: pick["spin"] = (same or sp)[0]
    if s:
        f = [p for p in ok if p["car"] == s["car"] and p["t0"] > s["t0"] and p["T"] < s["T"] - .1]
        if f: pick["fixed"] = f[0]
    return pick
if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("--corner", type=int, required=True); a.add_argument("--name", default=None); a.add_argument("--track-name", default=None)
    for k in ("start", "apex", "end"): a.add_argument("--" + k, type=float, help=f"override the {k} of the section (metres along the lap)")
    for k in ("best", "slow", "spin", "fixed"): a.add_argument("--" + k, type=int)
    a.add_argument("--all", action="store_true", help="print every pass"); o = a.parse_args()
    K = corners(); k = K[o.corner - 1]; A = o.start if o.start is not None else k["start"] - 120; nx = K[o.corner % len(K)]["start"]; run = (nx - k["end"]) % L.LEN
    C = dict(name=o.name or f"Turn {o.corner}", track=o.track_name or "", number=o.corner, start=round(A, 1), brake0=k["start"] - 60, turn=k["start"] - 15, apex=o.apex if o.apex is not None else k["tight"], exit=(k["tight"] + k["end"]) / 2,
             end=o.end if o.end is not None else k["end"] + min(max(run - 100, 80), 900), angle=k["angle"], inside=int(k["rt"]))
    for q in ("brake0", "turn", "apex", "exit", "end"): C[q] = round(A + (C[q] - A) % L.LEN, 1)
    P = measure(C)
    if len(P) < 3: raise SystemExit(f"only {len(P)} clean passes through this corner in this replay: not enough to compare")
    S = suggest(P)
    for r in ("best", "slow", "spin", "fixed"):
        n = getattr(o, r)
        if n is not None: S[r] = P[n - 1]
    C["brake"] = round(S["best"]["brake"] or C["brake0"], 1); C.pop("brake0")
    print(f"{C['name']}: {len(P)} passes. gaps are to the fastest pass: apex - = got there sooner, end + = slower overall\n   #  car  starts at   apex    end   v turn-in  braked at  nearest car")
    for n, p in enumerate(P, 1):
        role = [r for r, q in S.items() if q is p]
        if o.all or n <= 10 or role or p["spin"]:
            print(f"{n:4} {p['car']:4} {p['t0']:9.1f} s {p['ta'] - P[0]['ta']:+6.2f} {p['T'] - P[0]['T']:+6.2f} {p['vturn']:8.0f} {p['brake'] or 0:9.0f} m {p['near']:8.0f} m " + ("SPIN " if p["spin"] else "") + ("<- " + ", ".join(role) if role else ""))
    J = dict(corner=C, count=len(P), rank={r: P.index(p) + 1 for r, p in S.items()}, **{"pass": {r: [p["car"], p["t0"]] for r, p in S.items()}})
    if "slow" not in S:
        raise SystemExit("\nno pass here was sooner at the apex but slower at the end, so this corner does not show the lesson. Try another corner, or name one with --slow N")
    json.dump(J, open("lesson.json", "w", encoding="utf8"), ensure_ascii=False, indent=1); print("\nwrote lesson.json. next: python scripts/facts.py, then python scripts/starter.py")
