"""Smoothness gate of the finished shots: the clean picture of every shot, frame by frame (acc/smooth_check).  python scripts/smooth.py [shot ...]
exit 0 = every shot PASSES. motion_lint.py and with it deliver2.py run this: FAIL blocks delivery."""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import edit, fx
from concurrent.futures import ThreadPoolExecutor
FOOT = os.environ.get("FOOTAGE_DIR", "../premiere_media/footage")
_d = os.path.dirname(os.path.abspath(__file__))
while not os.path.exists(os.path.join(_d, "acc", "smooth_check", "smooth_check.py")): _d = os.path.dirname(_d)
sys.path.insert(0, os.path.join(_d, "acc", "smooth_check")); import smooth_check as SC
END_SHOT = {"s12": edit.VO[12] + 2.4}     # from here the picture is blurred behind the end card
def smooth(k):
    a, b = [(x, y) for i, x, y in edit.SHOTS if i == k][0]; f0 = round(a * 60); n = round(b * 60) - f0; on = [i for i in range(n) if fx.active((f0 + i) / 60)]; lo = max([i + 1 for i in on if i < n / 2] or [0]); hi = min([i for i in on if i > n / 2] + [n] + ([round(END_SHOT[k] * 60) - f0] if k in END_SHOT else []))
    r = SC.check_clip(f"{FOOT}/{k}.mp4", f"raw/{edit.RAW[k]}.json", edit.PIECES[k][0][0], n, edit.SHIFT[k], lo, hi)
    q = f"qc/labels_{k}.json"        # the name labels move with the cars: they may not jump either
    if os.path.exists(q):
        w = 0
        for nm, P in json.load(open(q, encoding="utf8")).items():
            P = np.array([x for x in P if x[3] > .02]); 
            for run in np.split(P, np.nonzero(np.diff(P[:, 0]) > .02)[0] + 1) if len(P) else []: w = max(w, SC.jolt(run[:, 1:3]).max() if len(run) > 2 else 0)
        r.append(("labels steady", w <= SC.LIM["log_car_px"], f"worst jump {w:.1f} px (limit {SC.LIM['log_car_px']:.0f})", "fix the label position in comp.py"))
    return r
if __name__ == "__main__":
    want = sys.argv[1:] or [k for k, a, b in edit.SHOTS]; res = {}
    with ThreadPoolExecutor(3) as P:
        for k, r in zip(want, P.map(smooth, want)): res[k] = [list(map(str, x)) for x in r]; res[k].append(["PASS" if SC.show(k, r) else "FAIL"])
    old = json.load(open("qc/smooth.json")) if os.path.exists("qc/smooth.json") else {}; json.dump({**old, **res}, open("qc/smooth.json", "w"), indent=1)
    bad = [k for k in want if res[k][-1] == ["FAIL"]]; print("SMOOTH: ALL PASS" if not bad else "SMOOTH: FAIL " + " ".join(bad)); sys.exit(1 if bad else 0)
