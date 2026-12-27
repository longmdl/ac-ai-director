"""ACC telemetry log -> the files our video scripts read: race.pkl (one row per 30 ms from replay time 0, same keys and types as in
the AC projects), cars.json, line.pkl and sources.json (where each value comes from, and what is missing).
Nothing is made up: times without a log, and values ACC did not give, are NaN (lap and cur: -1).
python telemetry_build.py logs/<name>.csv <out folder>"""
import csv, json, os, pickle, re, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from acc_line import Line
DT, GAP = .030, .1                     # s; a hole in the log longer than GAP stays empty
def read(path):
    with open(path, encoding="utf8") as f:
        r = csv.reader(f); head = next(r); rows = [x for x in r if len(x) == len(head)]
    cols = {h: [x[i] for x in rows] for i, h in enumerate(head)}
    fl = lambda v: np.array([float(x) if x not in ("", "nan") and re.match(r"^-?[\d.]", x) else np.nan for x in v])
    return {h: (v if h == "gearText" else fl(v)) for h, v in cols.items()}
def grid(t, v, T, hold=False):
    """v at the times T; holes stay NaN. hold = take the last value (gears do not blend)"""
    ok = np.isfinite(v); out = np.full(len(T), np.nan)
    if ok.sum() < 2: return out
    t, v = t[ok], v[ok]; i = np.clip(np.searchsorted(t, T, "right") - 1, 0, len(t) - 2); inside = (T >= t[0]) & (T <= t[-1]) & (t[i + 1] - t[i] <= GAP)
    out[inside] = (v[i] if hold else v[i] + (v[i + 1] - v[i]) * np.clip((T - t[i]) / np.maximum(t[i + 1] - t[i], 1e-9), 0, 1))[inside]; return out
def build(path, out):
    d = read(path); meta = json.load(open(path[:-4] + ".json", encoding="utf8")); os.makedirs(out, exist_ok=True)
    N = int(np.floor(np.nanmax(d["t"]) / DT)) + 1; T = np.arange(N) * DT; cars, src, G = [], {}, {}
    for c in meta["cars"]:
        i = c["car"]; m = np.nonzero(d["car"] == i)[0]
        if len(m) < 2: continue
        m = m[np.argsort(d["t"][m], kind="stable")]; t = d["t"][m]; u = np.r_[True, np.diff(t) > 1e-6]; m, t = m[u], t[u]
        G[i] = {k: grid(t, d[k][m], T, k in ("gear", "loc")) for k in d if k not in ("t", "car", "gearText", "yaw")}
        G[i]["p"] = np.stack([G[i]["y"], G[i]["z"], G[i]["x"]], 1) / 100                        # metres: x right, y up, z forward
        v = np.linalg.norm(np.gradient(G[i]["p"], DT, axis=0), axis=1) * 3.6; G[i]["v"] = np.where(v > 400, np.nan, v)      # > 400 km/h = a jump in the replay
        cars.append(dict(car=i, model=re.sub(r"_C_\d+$", "", c["actor"]), actor=c["actor"], driver=None, number=None, team=None, nf=N))
    moving = [i for i in G if np.nanmax(np.nan_to_num(G[i]["v"])) > 50]
    # a getter that never changes on any moving car is not filled in by ACC in a replay: drop it
    for k in ("kmh", "gas", "brk", "gear", "steer", "clutch", "rpm", "spline", "outside", "loc"):
        have = [i for i in moving if k in G[i] and np.isfinite(G[i][k]).sum() > 10]; live = [i for i in have if np.nanstd(G[i][k]) > 1e-6]
        if k in ("outside", "loc"): src[k] = "ACC, unchecked" if have else "missing"; continue
        src[k] = f"ACC, changes on {len(live)} of {len(moving)} moving cars" if live else "missing: " + ("always the same value" if have else "no value")
        for i in G:
            if i not in live or k not in G[i]: G[i][k] = np.full(N, np.nan)
    if not src["kmh"].startswith("missing"):
        e = np.concatenate([np.abs(G[i]["kmh"] - G[i]["v"]) for i in moving]); src["kmh"] += f"; differs from the speed of the positions by {np.nanmedian(e):.1f} km/h (median)"
    # the track line and the start line need a full lap by ACC's own lap position
    line = None
    if not src["spline"].startswith("missing"):
        best = None
        for i in moving:
            sp = G[i]["spline"]; w = np.nonzero(np.diff(sp) < -.5)[0] + 1
            for a, b in zip(w[:-1], w[1:]):
                if np.isfinite(sp[a:b]).all() and (best is None or b - a < best[2] - best[1]): best = (i, a, b)
        if best: line = Line(G[best[0]]["p"][best[1]:best[2]]); src["line"] = f"lap of car {best[0]}, {best[1] * DT:.2f} to {best[2] * DT:.2f} s, {line.LEN:.0f} m: lat is measured from this lap; track edges unknown"
    if not line: src["line"] = "missing: no full lap with ACC's lap position"
    R = {}
    for i, g in G.items():
        nan = np.full(N, np.nan); s, lat = line.proj(g["p"])[:2] if line else (nan, nan); lap, cur, D = np.full(N, -1), np.full(N, -1), nan.copy()
        if line and np.isfinite(s).any():
            ok = np.nonzero(np.isfinite(s))[0]; ds = np.diff(s[ok]); hole = np.diff(ok) > 1
            ds[ds < -line.LEN / 2] += line.LEN; ds[ds > line.LEN / 2] -= line.LEN
            if not hole.any():                                                        # across a hole the number of laps is unknown
                x = np.r_[s[ok[0]], s[ok[0]] + np.cumsum(ds)]; D[ok] = x; lp = np.maximum.accumulate(np.floor(x / line.LEN + 1e-9)).astype(int); lap[ok] = lp - lp[0]
                for a in np.nonzero(np.diff(lp) > 0)[0]:                              # exact crossing between two rows
                    X = (lp[a + 1]) * line.LEN; tc = T[ok[a]] + DT * (X - x[a]) / max(x[a + 1] - x[a], 1e-9); q = ok[a + 1:][lp[a + 1:] == lp[a + 1]]; cur[q] = np.round((T[q] - tc) * 1000)
        f = lambda v: v.astype(np.float32)
        R[i] = dict(s=f(s), lat=f(lat), D=f(D), v=f(g["v"]), brk=f(g["brk"]), gas=f(g["gas"]), steer=f(g["steer"]), lap=lap.astype(np.int64), p=f(g["p"]), cur=cur.astype(np.int64),
                    gear=f(g["gear"]), rpm=f(g["rpm"]), spline=f(g["spline"]))
    src |= dict(p="ACC car position, logged every frame, put on the 30 ms grid by straight lines", v="worked out from the positions, as in the AC projects", s="position projected on the line", D="lap distance added up from the start of the log; empty if the log has holes",
                lap="counted from the start of the log at the start line, not ACC's own lap counter", cur="ms since the car crossed the start line, worked out from the positions; -1 before the first crossing",
                steer=src["steer"] + "; unit not known yet", gear=src["gear"] + "; what 0 stands for is not known yet",
                not_available=["driver name, car number, team", "ACC's own lap and sector times", "tyres, fuel, damage", "track edges", "race position (work it out from D)"], refused=meta.get("refused"), failed=meta.get("failed"), rows=len(d["t"]))
    pickle.dump(R, open(f"{out}/race.pkl", "wb")); pickle.dump(line, open(f"{out}/line.pkl", "wb"))
    json.dump(cars, open(f"{out}/cars.json", "w"), indent=1); json.dump(src, open(f"{out}/sources.json", "w"), indent=1); return R, line, cars, src
if __name__ == "__main__":
    R, line, cars, src = build(sys.argv[1], sys.argv[2]); print(len(R), "cars"); [print(f" {k}: {v}") for k, v in src.items()]
