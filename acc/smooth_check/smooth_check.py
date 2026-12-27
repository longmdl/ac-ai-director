"""Smoothness check for chase footage. One answer: PASS or FAIL, with the frame and the reason. Nothing is ever skipped: what can't be measured FAILS.

  python smooth_check.py <take.mkv> <take.json> [from s] [to s]        exit code 0 = PASS, 1 = FAIL

It looks at the footage in two independent ways:
  LOG      where the game really drew the camera and the cars, every single frame (not where the camera was told to be)
  PICTURE  the recorded pictures themselves: the followed car and the ground are measured from each frame to the next, and to the one after
All pixel numbers are pixels of the finished 1080x1920 picture. Limits and why: README.md"""
import json, os, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
import cv2, numpy as np
from scipy.signal import savgol_filter
FPS = 60; W, H = 1280, 800; UP = 2 * 1920 / 1600        # analysis picture (half of the 2560x1600 take); 1 px here = UP px in the finished picture
LIM = dict(cam_off_m=.01, cam_jolt_mm=45., frame_ms=25., log_car_px=6., car_jolt_px=6., car_jolts=2, car_shake_px=4., ground_jolt=.35, ground_jolts=1, blind=.10)
# ------------------------------------------------------------------ camera maths (Unreal axes, cm)
def axes(rot):
    p, y, r = np.radians(np.asarray(rot, float)).T; f = np.stack([np.cos(p) * np.cos(y), np.cos(p) * np.sin(y), np.sin(p)], -1); s = np.stack([-np.sin(y), np.cos(y), 0 * y], -1); return f, s, np.cross(f, s)
def project(cam, rot, fov, X, h=1920.):
    """X -> px in the finished picture, from its centre; and the depth in m"""
    f, s, u = axes(rot); d = X - cam; z = (d * f).sum(-1); k = h / 2 / np.tan(np.radians(fov) / 2); return np.stack([k * (d * s).sum(-1) / z, -k * (d * u).sum(-1) / z], -1), z / 100
def jolt(x):
    """how far each value is off the line between its two neighbours (length of that vector)"""
    e = np.zeros(len(x)); e[1:-1] = np.linalg.norm(x[1:-1] - (x[:-2] + x[2:]) / 2, axis=-1) if x.ndim > 1 else np.abs(x[1:-1] - (x[:-2] + x[2:]) / 2); return e
# ------------------------------------------------------------------ log
def check_log(d, a, b):
    F = [x for x in d.get("frames") or [] if a <= x["t"] <= b]
    if len(F) < .9 * (b - a) * FPS: return [("log complete", False, f"{len(F)} of {round((b - a) * FPS)} frames logged", "film again with tools/film_glide.py")], None
    g = lambda k: np.array([x[k] for x in F], float); cam, ask, car, rot = g("shown"), g("cam"), g("car"), g("rot"); fov = d["shot"]["params"]["fov"]; t = g("t"); at = lambda e: f"at replay {t[int(np.argmax(e))]:.2f} s"
    off = np.linalg.norm(cam - ask, axis=1) / 100; j = jolt(cam) * 10; ms = g("dt")[1:] * 1000; px, z = project(cam, rot, fov, car + [0, 0, 50]); c = jolt(px)
    out = [("camera where it should be", off.max() <= LIM["cam_off_m"], f"worst {off.max():.3f} m off {at(off)} (limit {LIM['cam_off_m']})", "the game moves the camera by itself: stop, this is a fault in the camera mod"),
           ("camera path smooth", j.max() <= LIM["cam_jolt_mm"], f"worst jolt {j.max():.1f} mm {at(j)} (limit {LIM['cam_jolt_mm']:.0f})", "make a new path with more smoothing (sec, turn)"),
           ("game kept up", ms.max() <= LIM["frame_ms"], f"longest frame {ms.max():.1f} ms (limit {LIM['frame_ms']:.0f})", "let the PC cool down and film again"),
           ("car steady in the replay", c.max() <= LIM["log_car_px"], f"worst skip {c.max():.1f} px {at(c)} (limit {LIM['log_car_px']:.0f})", "the replay itself skips here: choose another moment (tools/clean_spots.py)")]
    return out, dict(t=t, cam=cam, rot=rot, car=car, fov=fov)
# ------------------------------------------------------------------ picture
def read(video, a, n, pre=""):
    c = ["ffmpeg", "-v", "error", "-ss", f"{max(0, a):.4f}", "-i", video, "-frames:v", str(n), "-vf", (pre or f"scale={W}:{H}:flags=area") + ",format=gray", "-fps_mode", "passthrough", "-f", "rawvideo", "-"]
    return np.frombuffer(subprocess.run(c, capture_output=True).stdout, np.uint8).reshape(-1, H, W)
def _sub(r, x, y):
    f = lambda a, b, c: 0. if abs(a + c - 2 * b) < 1e-9 else float(np.clip(.5 * (a - c) / (a + c - 2 * b), -.5, .5))
    return (x + (f(r[y, x - 1], r[y, x], r[y, x + 1]) if 0 < x < r.shape[1] - 1 else 0), y + (f(r[y - 1, x], r[y, x], r[y + 1, x]) if 0 < y < r.shape[0] - 1 else 0))
def _car(A, B, box, R=26):
    """movement of the car patch from picture A to B, px; nan when it can't be found"""
    x0, y0, x1, y1 = box; x0, y0 = max(x0, R), max(y0, R); x1, y1 = min(x1, W - R), min(y1, H - R)
    if x1 - x0 < 24 or y1 - y0 < 20: return np.nan, np.nan
    t = A[y0:y1, x0:x1]
    if t.std() < 4: return np.nan, np.nan
    r = cv2.matchTemplate(B[y0 - R:y1 + R, x0 - R:x1 + R], t, cv2.TM_CCOEFF_NORMED); _, v, _, (x, y) = cv2.minMaxLoc(r)
    if v < .6: return np.nan, np.nan
    x, y = _sub(r, x, y); return x - R, y - R
LK = dict(winSize=(25, 25), maxLevel=4, criteria=(3, 20, .02))
def _ground(A, B, C, box):
    """the same ground points over three pictures: how unevenly they move. 0 = even, 1 = stands still and then jumps"""
    m = np.full(A.shape, 255, np.uint8); x0, y0, x1, y1 = box; m[max(0, y0 - 20):y1 + 20, max(0, x0 - 20):x1 + 20] = 0; m[:, :W // 2 - 300] = 0; m[:, W // 2 + 300:] = 0
    p = cv2.goodFeaturesToTrack(A, 350, .004, 8, mask=m)
    if p is None: return np.nan, np.nan, 0
    q, s, _ = cv2.calcOpticalFlowPyrLK(A, B, p, None, **LK); r, s2, _ = cv2.calcOpticalFlowPyrLK(B, C, q, None, **LK); back, s3, _ = cv2.calcOpticalFlowPyrLK(C, B, r, None, **LK); b2, s4, _ = cv2.calcOpticalFlowPyrLK(B, A, q, None, **LK)
    ok = (s & s2 & s3 & s4)[:, 0].astype(bool) & (np.linalg.norm((back - q)[:, 0], axis=1) < .4) & (np.linalg.norm((b2 - p)[:, 0], axis=1) < .4); d1, d2 = (q - p)[ok, 0], (r - q)[ok, 0]; v = np.linalg.norm(d1 + d2, axis=1) / 2
    k = v > 1.2
    if k.sum() < 8: return np.nan, float(np.median(v)) if len(v) else np.nan, int(k.sum())
    return float(np.median(((d2 - d1)[k] * (d1 + d2)[k]).sum(1) / (2 * v[k] ** 2))), float(np.median(v[k])), int(k.sum())
def _part(job):
    video, a, n, boxes, pre = job; cv2.setNumThreads(1); F = read(video, a, n + 2, pre); out = []
    for k in range(min(n, len(F) - 2)):
        b = boxes[k]; out.append((*_car(F[k], F[k + 1], b), *_ground(F[k], F[k + 1], F[k + 2], b), float(np.abs(F[k + 1].astype(np.int16) - F[k]).mean())))
    return out
def measure(video, a, n, boxes, procs=6, pre=""):
    m = int(np.ceil(n / procs)); J = [(video, a + s / FPS, min(m, n - s), boxes[s:s + m], pre) for s in range(0, n, m)]
    with ProcessPoolExecutor(procs) as ex: return np.array([r for p in ex.map(_part, J) for r in p], float)
def judge_picture(M):
    """M rows: car dx, car dy, ground unevenness, ground speed, points, picture change"""
    car = M[:, :2] * UP; ok = np.isfinite(car[:, 0]); n = len(M); I = np.arange(n); fill = lambda v, o: np.interp(I, I[o], v[o]) if o.sum() > 2 else np.zeros(n)
    c = np.stack([fill(car[:, i], ok) for i in (0, 1)], 1); med = np.stack([[np.median(c[max(0, k - 4):k + 5, i]) for k in range(n)] for i in (0, 1)], 1); e = np.linalg.norm(c - med, axis=1); hits = int((e > LIM["car_jolt_px"]).sum())
    pos = np.cumsum(c, 0); w = min(41, n - (n + 1) % 2); z = np.linalg.norm(pos - savgol_filter(pos, w, 3, axis=0), axis=1); roll = np.array([np.sqrt((z[s:s + 60] ** 2).mean()) for s in range(0, max(1, n - 59), 5)])
    g = M[:, 2]; og = np.isfinite(g); u = np.abs(np.nan_to_num(g)); gj = int((u > LIM["ground_jolt"]).sum()); sec = lambda k: f"{k / FPS:.2f} s into the clip"
    return [("car seen", 1 - ok.mean() <= LIM["blind"], f"not found in {100 * (1 - ok.mean()):.0f} % of the frames", "the car is hidden or too small: change the camera or the moment"),
            ("car doesn't jump", hits <= LIM["car_jolts"], f"{hits} jumps over {LIM['car_jolt_px']:.0f} px (allowed {LIM['car_jolts']}), worst {e.max():.1f} px, {sec(int(e.argmax()))}", "film again; if it is at the same place, choose another moment"),
            ("car doesn't tremble", roll.max() <= LIM["car_shake_px"], f"{roll.max():.2f} px in the worst second (limit {LIM['car_shake_px']}), {sec(int(roll.argmax()) * 5)}", "film again; if it is at the same place, choose another moment"),
            ("ground seen", 1 - og.mean() <= LIM["blind"], f"not measured in {100 * (1 - og.mean()):.0f} % of the frames", "the ground is too blurred or plain: change the camera"),
            ("ground moves evenly", gj <= LIM["ground_jolts"], f"{gj} uneven steps (repeated or missing pictures; allowed {LIM['ground_jolts']}), worst {u.max():.2f}, {sec(int(u.argmax()))}", "film again; let the PC cool down first")]
def boxes_from(L, T):
    """rectangle of the followed car in the analysis picture at replay times T"""
    i = lambda X: np.stack([np.interp(T, L["t"], X[:, k]) for k in range(3)], 1); rot = np.stack([np.interp(T, L["t"], np.unwrap(np.radians(L["rot"][:, k]))) for k in range(3)], 1) * 180 / np.pi; p, z = project(i(L["cam"]), rot, L["fov"], i(L["car"]) + [0, 0, 60], H)
    k = H / 2 / np.tan(np.radians(L["fov"]) / 2) / z; return [(int(W / 2 + x - 1.0 * m), int(H / 2 + y - .75 * m), int(W / 2 + x + 1.0 * m), int(H / 2 + y + .9 * m)) for (x, y), m in zip(p, k)]
def align(video, d, pre):
    """how many pictures the video runs behind the log: the car's movement measured in the picture against the one worked out from the log. -> lag, match (1 = the same)"""
    t0, t1 = d["shot"]["t0"], d["shot"]["t1"]; _, L = check_log(d, t0 - pre, t1); n = round((t1 - t0) * FPS) - 2; T = t0 + np.arange(n) / FPS; M = measure(video, pre + .004, n, boxes_from(L, T))
    p, _ = project(L["cam"], L["rot"], L["fov"], L["car"] + [0, 0, 60], H); v = np.stack([np.interp(T, L["t"][1:], np.diff(p[:, i])) for i in (0, 1)], 1); hp = lambda x: x - savgol_filter(x, 21, 2, axis=0); best = (0, -1.)
    m = np.nan_to_num(M[:, :2]); m = hp(np.clip(m, -20, 20)); v = hp(np.clip(v, -20, 20))
    for g in range(-8, 9):
        i = np.arange(10, n - 10); x, y = m[i + g].ravel(), v[i].ravel(); c = float((x * y).sum() / np.sqrt((x * x).sum() * (y * y).sum() + 1e-9))
        if c > best[1]: best = (g, round(c, 3))
    return best
def check(video, js, a=None, b=None):
    d = json.load(open(js)) if isinstance(js, str) else js; t0, t1 = d["shot"]["t0"], d["shot"]["t1"]; a, b = t0 + (a or 0), t0 + b if b else t1; out, L = check_log(d, a, b)
    if L is None: return out
    n = round((b - a) * FPS) - 2; T = a + np.arange(n) / FPS; return out + judge_picture(measure(video, a + d["sync"]["offset"] + .004, n, boxes_from(L, T)))
def check_clip(video, js, r0, n, shift=0, lo=0, hi=None, procs=3):
    """the finished 1080x1920 clip (clean picture, no graphics). It starts r0 s into the take and has n pictures; shift = sideways shift of the 9:16 crop
    in take px; lo, hi = first and last picture that count (transitions and the end card change the picture on purpose)"""
    d = json.load(open(js)); a = d["shot"]["t0"] + r0; hi = min(hi or n, n) - 2; out, L = check_log(d, a, a + n / FPS)
    if L is None or hi - lo < 90: return out + [("long enough", False, f"only {hi - lo} pictures to check", "make the shot longer")]
    T = a + np.arange(lo, hi) / FPS; pre = f"scale=450:800:flags=area,pad={W}:{H}:{W // 2 - 225 + round(shift / 2)}:0"
    return out + judge_picture(measure(video, lo / FPS - .004 if lo else 0, hi - lo, boxes_from(L, T), procs, pre))
def show(name, R):
    ok = all(r[1] for r in R); print(f"{'PASS' if ok else 'FAIL'}  {name}")
    for n, good, text, todo in R: print(f"   {'ok  ' if good else 'FAIL'}  {n}: {text}" + ("" if good else f"  -> {todo}"))
    return ok
if __name__ == "__main__":
    a = [float(x) for x in sys.argv[3:5]] + [None, None]; sys.exit(0 if show(os.path.basename(sys.argv[1]), check(sys.argv[1], sys.argv[2], a[0], a[1])) else 1)
