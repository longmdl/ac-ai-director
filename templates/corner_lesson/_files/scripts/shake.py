"""Camera shake check for this project's takes: python scripts/shake.py [take ...]   exit 1 when one shakes. Method and limits: docs/SHAKE_LINT.md"""
import acd, sys, os, json, plan
from race import R, DT
sys.path.insert(0, os.path.join(acd.HOME, "pipeline", "tools")); import shake_lint as L
def used(take, ss=0., n=None, seg=None, mask=None):
    """the 9:16 part of the take that the viewer sees; seg = the finished shot, mask = its frames inside a transition"""
    s = plan.S[take]; js = f"raw/{take}.json"; w = json.load(open(js)).get("w", 2560)
    return L.check(js, f"raw/{take}.mkv", L.track(R, s["car"], L.load_tl(js), DT), ss, n, f"878:1560:{(w - 878) // 2}:40", seg, L.follows(s), mask)
if __name__ == "__main__":
    bad = 0
    for k in sys.argv[1:] or [k for k in plan.S if os.path.exists(f"raw/{k}.mkv")]:
        r = used(k); bad += bool(r["bad"]); print(L.line(k, r), *r["bad"], sep="\n    ", flush=True)
    sys.exit(1 if bad else 0)
