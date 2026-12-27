"""MANDATORY motion lint (with the overlay and voice gates): proves the edit shows only real captured frames, 1:1.
For every shot: decode the clean footage the edit delivers (../premiere_media/footage/<shot>.mp4) and the raw OBS take over the
same piece ranges (edit.PIECES), find runs of repeated frames (full-frame mean abs diff < 0.12 at 160x100 gray), and FAIL if
  - the footage has more frames than its pieces hold in the raw take (comp.reader repeats the last frame past the end of a take)
  - the footage has a run of >2 identical frames (diff < HOLD) that the raw take does not have at the same place
    (held/cloned frames)
  - any edit/comp/deliver/fx script uses setpts, minterpolate, tpad, framerate/fps filters, or "-r" other than 60 on footage
  - a shot shakes: camera path, picture (finished shot, graphics included), followed car or the graphics on it (docs/SHAKE_LINT.md; whip and light-leak
    frames are left out). rec_all.py runs the same check on every take right after recording and records again
Repeated frames that ARE in the raw take are AC/capture lag: by default they are only reported ("stutter report" line,
"raw_lag" in the json); with MOTION_STRICT=1 a run of 3+ identical frames in a used raw range FAILS (re-record the take).
  python scripts/motion_lint.py [shot ...]        exit 1 on FAIL"""
import sys, os, re, json, subprocess, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import edit
W, H, TH = 160, 100, .12
HOLD = .025   # a held/cloned frame re-encodes to a near-zero difference; a real static shot (grid, far tripod) keeps
              # 0.03-0.15 of noise and AC flicker frame to frame
def frames(p, ss=None, n=None):
    cmd = ["ffmpeg", "-v", "error"] + (["-ss", f"{ss:.4f}"] if ss is not None else []) + ["-i", p] + (["-frames:v", str(n)] if n else []) + ["-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, np.uint8).reshape(-1, H, W).astype(np.int16)
def reps(f):
    """indices k where frame k repeats frame k-1"""
    return np.nonzero(np.abs(np.diff(f, axis=0)).mean((1, 2)) < TH)[0] + 1
def runs(idx):
    out = []; s = None
    for k in idx:
        if s is not None and k == e + 1: e = k
        else:
            if s is not None: out.append((int(s), int(e - s + 1)))
            s = e = k
    if s is not None: out.append((int(s), int(e - s + 1)))
    return out
STRICT = os.environ.get("MOTION_STRICT", "0") == "1"   # raw AC lag is reported, not blocking (user 26 Dec: "the no stutter check i can do manually, just have a quick lint to tell me"); MOTION_STRICT=1 makes it fail
FOOT = os.environ.get("FOOTAGE_DIR", "../premiere_media/footage")   # override only to test the lint
R = {"fail": 0, "shots": {}, "scripts": []}
def bad(msg): R["fail"] += 1; print("FAIL", msg)
want = sys.argv[1:] or [k for k, a, b in edit.SHOTS]
def load(k):   # all decodes of one shot (ffmpeg runs outside the GIL, so shots decode in parallel threads)
    return frames(f"{FOOT}/{k}.mp4"), [frames(f"raw/{edit.RAW[k]}.mkv", pa, round((pb - pa) * 60)) for pa, pb in edit.PIECES[k]]
LOCKED = {k for k, a, b in edit.SHOTS if edit.plan.S[edit.RAW[k]].get("locked")}   # fixed camera from above: only cars a few pixels long move, so the whole-frame mean says nothing
def local(p, ss, n, vf):
    """largest change of any 6x6 px block between neighbouring frames, on the 9:16 picture at 540x960"""
    q = subprocess.Popen(["ffmpeg", "-v", "error"] + (["-ss", f"{ss:.4f}"] if ss else []) + ["-i", p, "-frames:v", str(n), "-vf", vf + "scale=540:960", "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
    out = []; a = None
    while len(b := q.stdout.read(540 * 960)) == 540 * 960:
        c = np.frombuffer(b, np.uint8).reshape(960, 540).astype(np.int16)
        if a is not None: out.append(float(np.abs(c - a).reshape(160, 6, 90, 6).mean((1, 3)).max()))
        a = c
    return np.array(out)
def locked_held(k, a):
    """a frame is held when the raw take clearly moves somewhere there (a car) and the footage does not"""
    pa, pb = edit.PIECES[k][0]; n = round((pb - pa) * 60); w = json.load(open(f"raw/{edit.RAW[k]}.json")).get("w", 2560)
    f = local(f"{FOOT}/{k}.mp4", None, n, ""); r = local(f"raw/{edit.RAW[k]}.mkv", pa, n, f"crop=878:1560:{(w - 878) // 2}:40,"); m = min(len(f), len(r)); f, r = f[:m], r[:m]
    mv = r > 6; h = np.nonzero(mv & (f < .25 * r))[0] + 1; print(f"{k}: locked camera, a car moves in {mv.sum()} of {m} steps, held {len(h)}")
    if mv.sum() < 30: bad(f"{k}: hardly anything moves in this take, so held frames can't be checked: is the car in the picture?")
    return [(round(a + s0 / 60, 2), n) for s0, n in runs(sorted(h))]
from concurrent.futures import ThreadPoolExecutor
POOL = ThreadPoolExecutor(int(os.environ.get("LINT_JOBS", "8")))
JOBS = {k: POOL.submit(load, k) for k, a, b in edit.SHOTS if k in want}
for k, a, b in edit.SHOTS:
    if k not in want: continue
    fo, rawp = JOBS.pop(k).result(); nout = round(b * 60) - round(a * 60)
    raw = []; held = []
    for (pa, pb), r in zip(edit.PIECES[k], rawp):
        n = round((pb - pa) * 60); raw.append(r)
        if len(r) < n: held.append(f"piece {pa:.2f}-{pb:.2f} s needs {n} frames, take has {len(r)}")
    rf = np.concatenate(raw)[:len(fo)] if raw else fo[:0]
    for h in held: bad(f"{k}: {h} (the last frame would be repeated)")
    m = min(len(fo), len(rf)); ro = set(np.nonzero(np.abs(np.diff(fo[:m], axis=0)).mean((1, 2)) < HOLD)[0] + 1); rr = set(np.nonzero(np.abs(np.diff(rf[:m], axis=0)).mean((1, 2)) < 3 * TH)[0] + 1)   # raw near-static (encode noise differs)
    # a run of repeated frames in the footage is ours unless the raw take repeats (nearly) as long at the same place;
    # AC replays at ~33 fps, so single repeats are everywhere in the raw takes and only runs are compared
    cuts = set(np.cumsum([round((pb - pa) * 60) for pa, pb in edit.PIECES[k]])[:-1].tolist())
    ours = []
    for s0, n in runs(sorted(ro - {i for i in range(len(fo)) if fo[i].mean() < 6})):      # not the last frames of the fade to black
        idx = set(range(s0, s0 + n)) - cuts
        if n >= 2 and len(idx & rr) < n - 1: ours.append((s0, n))
    lag = [(round(a + s0 / 60, 2), n) for s0, n in runs(sorted(ro & rr)) if n >= 2]
    R["shots"][k] = dict(out_frames=len(fo), expected=nout, raw_frames=len(rf), ours=[(round(a + s0 / 60, 2), n) for s0, n in ours], raw_lag=lag)
    if STRICT:   # raw take itself: no run of 3+ identical frames inside the used pieces (AC replay lag)
        for pa, pb in edit.PIECES[k]:
            r = rawp[edit.PIECES[k].index((pa, pb))]; lr = max([n for s0, n in runs(sorted(reps(r)))] or [0])
            if lr >= 2: bad(f"{k}: raw take lags in {pa:.2f}-{pb:.2f} s (run of {lr + 1} identical frames): re-record it")
    if abs(len(fo) - nout) > 1: bad(f"{k}: footage has {len(fo)} frames, edit says {nout}")
    if len(fo) > len(rf) + 1: bad(f"{k}: {len(fo)} footage frames from {len(rf)} raw frames")
    if k in LOCKED: R["shots"][k]["ours"] = locked_held(k, a)
    long_ours = [(t, n) for t, n in R["shots"][k]["ours"] if n >= (1 if k in LOCKED else 2)]    # 2 repeats = 3 identical frames in a row
    if long_ours: bad(f"{k}: repeated-frame runs not in the raw take at {long_ours[:6]}")
    print(f"{k}: {len(fo)} frames, raw lag runs {len(lag)} (longest {max([n for t, n in lag] or [0])}), ours {len(ours)}")
# ---- shake: the finished shots seg/<shot>.mkv against the limits in shake_lint.LIM. Never only reported: a shaking shot blocks delivery
import shake, fx
SEG = os.environ.get("SEG_DIR", "seg")
def shaky(k):
    a, b = [(x, y) for i, x, y in edit.SHOTS if i == k][0]; n = round(b * 60) - round(a * 60)
    return shake.used(edit.RAW[k], edit.PIECES[k][0][0], n, f"{SEG}/{k}.mkv", [i for i in range(n) if fx.active(round(a * 60) / 60 + i / 60)])
with ThreadPoolExecutor(int(os.environ.get("SHAKE_JOBS", "5"))) as P:
    for k, r in zip(want, P.map(shaky, want)):
        R["shots"][k]["shake"] = r; print(shake.L.line(k, r))
        for m in r["bad"]: bad(f"{k}: {m}. Re-record it with a steady camera (docs/SHAKE_LINT.md)")
pat = re.compile(r"setpts|minterpolate|tpad|framerate=|fps=|\"-r\",\s*\"(?!60\")")
for s in ("edit.py", "comp.py", "fx.py", "deliver2.py", "premiere_xml.py"):
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), s)
    for n, l in enumerate(open(p, encoding="utf8"), 1):
        if pat.search(l) and "setpts=PTS-STARTPTS" not in l: bad(f"{s}:{n} retiming filter: {l.strip()[:100]}"); R["scripts"].append(f"{s}:{n}")
st = [(t, n + 1, k) for k, v in R["shots"].items() for t, n in v["raw_lag"]]
print("stutter report (AC lag in the raw takes, output time s / frames frozen / shot):", sorted(st) or "none")
os.makedirs("qc", exist_ok=True); json.dump(R, open("qc/motion_lint.json", "w"), indent=1)
print(f"motion lint: {R['fail']} FAIL -> qc/motion_lint.json"); sys.exit(1 if R["fail"] else 0)
