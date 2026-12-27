"""Camera shake lint. Fails a take (just after recording) or a finished shot (before delivery) whose picture trembles.
Works on two independent sources and fails when either one shakes:
  path    the camera pose the app logged for every frame (raw/<take>.json): how the ground and the followed car move in the 1080x1920 picture
  pixels  the picture itself: tile-wise phase correlation between neighbouring frames (needs only numpy, scipy and ffmpeg)
Shake = movement that keeps changing direction or speed several times a second. Speed, pans, zooms, whips by the car's own motion and slow drifts are a smooth
curve over half a second and are taken out (local cubic); what is left is the shake. It is judged over one second, so a tremble fails; a single bump or hit is left out.
Time is replay time read from each frame's counter strip, so AC lag (repeated frames) is not counted as shake: the stutter report covers that."""
import json, os, subprocess, sys
import numpy as np
from scipy.signal import savgol_filter
from scipy import fft
FPS = 60; W31 = 31; WIN = 60          # half a second of smooth curve, one second of verdict
PW, PH, SH, Q = 270, 480, 8, 4        # analysis picture (1080x1920 / 4) + counter strip
TILE, HOP = 64, 48
LIM = dict(ratio=.20, px=2.0, car=12.0, graphics=6.0, rock=.4)   # set from 145 takes, see docs/SHAKE_LINT.md
# ---------------------------------------------------------------- path
def load_tl(p):
    t = np.array((json.load(open(p)) if isinstance(p, str) else p)["tl"], float); _, ix = np.unique(t[:, 0], return_index=True); return t[ix]
def _pj(P, F, U, R, K, X):
    q = X - P[:, None]; z = (q * F[:, None]).sum(-1); return np.stack([-K[:, None] * (q * R[:, None]).sum(-1) / z, -K[:, None] * (q * U[:, None]).sum(-1) / z], -1)
def path_series(tl, car=None, T0=None, T1=None):
    """tl rows [k, T, pos3, look3 (direction), up3, fov]; car = (times, positions n x 3) of the followed car. -> T, ground flow (n-1, 9, 2) px/frame, car (n, 2) px"""
    T = tl[:, 1]; _, ix = np.unique(T, return_index=True); t = tl[ix]; T = t[:, 1]
    g = np.arange(max(T[0], T0 if T0 is not None else -1e9), min(T[-1], T1 if T1 is not None else 1e9), 1 / FPS); a = np.stack([np.interp(g, T, t[:, c]) for c in range(2, 12)], 1)
    P, F, U = a[:, :3], a[:, 3:6], a[:, 6:9]; F = F / np.linalg.norm(F, axis=1)[:, None]; U = U - F * (U * F).sum(1)[:, None]; U = U / np.linalg.norm(U, axis=1)[:, None]; R = np.cross(U, F); K = 960 / np.tan(np.radians(a[:, 9]) / 2)
    C = np.stack([np.interp(g, car[0], car[1][:, k]) for k in range(3)], 1) if car is not None else None
    x, y = [v.ravel() for v in np.meshgrid((-300, 0, 300), (-500, 0, 500))]
    D = F[:, None] * K[:, None, None] - R[:, None] * x[None, :, None] - U[:, None] * y[None, :, None]; D /= np.linalg.norm(D, axis=-1, keepdims=True)
    d = np.linalg.norm(C - P, axis=1) if car is not None else np.full(len(P), 30.); gy = C[:, 1] if car is not None else P[:, 1] - 5
    with np.errstate(all="ignore"): s = (gy - P[:, 1])[:, None] / D[..., 1]
    s = np.where((s > 0) & (s < 6 * d[:, None]), s, 6 * d[:, None]); s = np.maximum(s, .6 * d[:, None]); X = P[:, None] + D * s[..., None]     # points on the ground (or far away) in this frame ...
    fl = _pj(P[1:], F[1:], U[1:], R[1:], K[1:], X[:-1]) - _pj(P, F, U, R, K, X)[:-1]                                                          # ... and where the next frame shows them
    return g, fl, (_pj(P, F, U, R, K, C[:, None] + [0, .4, 0])[:, 0] if car is not None else None)
def resid(x, w=W31):
    if len(x) < w: w = len(x) - (len(x) + 1) % 2
    return x - savgol_filter(x, w, 3, axis=0) if w > 4 else x * 0
def jolt(x):
    """frames within a quarter second of a single hard hit (a collision throws the car, and the camera with it): not shake. x (n, ..., 2).
    A trembling camera has no such lone peak, and more than one hit per second is judged as shake"""
    a = np.sqrt((np.diff(x, 2, axis=0) ** 2).sum(-1)); a = a if a.ndim == 1 else np.median(a, 1); out = np.zeros(len(x), bool)
    k = np.nonzero(a > max(10 * np.median(a), 8))[0] + 1; hits = [h for n, h in enumerate(k) if n == 0 or h - k[n - 1] > 8]
    if len(hits) <= max(1, len(x) // FPS):
        for h in k: out[max(0, h - 16):h + 17] = True
    return out
def _roll(e, skip):
    """median of each second, without the frames of a jolt; a second with under half of its frames left is not judged"""
    e = np.where(skip, np.nan, e); W = [e[i:i + WIN] for i in range(0, max(1, len(e) - WIN + 1), 5)]; return np.array([np.nanmedian(w) if np.isfinite(w).sum() >= min(30, len(w) // 2) else 0. for w in W])
def flow_score(fl):
    """fl (n, points, 2), nan = not measured. -> worst second: ratio shake/(3 px + speed), shake px/frame, speed px/frame, index"""
    e = np.sqrt((resid(fl) ** 2).sum(-1)); j = jolt(fl); e = _roll(np.median(e, 1), j); v = _roll(np.median(np.linalg.norm(fl, axis=2), 1), j); q = e / (3 + v); k = int(np.argmax(q)); return dict(ratio=round(float(q[k]), 3), px=round(float(e[k]), 2), speed=round(float(v[k]), 1), at=k * 5)
def rock_score(fl):
    """rocking of the picture (degrees) in the worst second: the turn part of the ground flow. Judged on its own, because fast ground hides it in the ratio"""
    x, y = [v.ravel() for v in np.meshgrid((-300, 0, 300), (-500, 0, 500))]; A = np.linalg.pinv(np.c_[np.ones(9), x, y]); w = np.degrees((fl[..., 1] @ A[1] - fl[..., 0] @ A[2]) / 2); return round(float(_roll(np.abs(resid(np.cumsum(w))), jolt(fl)).max()), 3)
def car_score(c):
    e = _roll(np.sqrt((resid(c) ** 2).sum(-1)), jolt(c)); k = int(np.argmax(e)); return round(float(e[k]), 2), k * 5
# ---------------------------------------------------------------- pixels
def read(video, ss=0., n=None, strip=False, crop=None):
    """gray frames 270x480 (+ counter strip rows on top when strip)"""
    v = (f"crop={crop}," if crop else "") + f"scale={PW}:{PH}:flags=area,format=gray"
    f = ["-filter_complex", f"[0:v]split[a][b];[a]crop=iw:20:0:4,scale={PW}:{SH}:flags=area,format=gray[s];[b]{v}[p];[s][p]vstack"] if strip else ["-vf", v]
    run = lambda hw: subprocess.run(["ffmpeg", "-v", "error", "-threads", "2", *hw] + (["-ss", f"{ss:.4f}"] if ss else []) + ["-i", video] + f + (["-frames:v", str(n)] if n else []) + ["-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    o = run(["-hwaccel", os.environ.get("SHAKE_HWACCEL", "cuda")]) or run([])   # GPU decode is 4x faster on the 2560x1600 takes; plain decode without it
    h = PH + (SH if strip else 0); a = np.frombuffer(o, np.uint8); return a[:len(a) // (h * PW) * h * PW].reshape(-1, h, PW)
def counters(a):
    """frame number drawn in the counter strip, nan when unreadable"""
    out = []
    for f in a[:, :SH].astype(float).mean(1):
        v = [f[int(PW * (i + .3) / 14):int(PW * (i + .7) / 14)].mean() for i in range(14)][::-1]; out.append(sum((x > 128) << i for i, x in enumerate(v[1:])) - 1 if v[0] >= 128 else np.nan)
    return np.array(out, float)
_w = np.outer(np.hanning(TILE), np.hanning(TILE)).astype(np.float32)
YX = [(y, x) for y in range(0, PH - TILE + 1, HOP) for x in range(0, PW - TILE + 1, 51)]
XY = np.array([(x + TILE / 2 - PW / 2, y + TILE / 2 - PH / 2) for y, x in YX]) / 100; TOGETHER = .8; TILES = 20
def flow(f):
    """(n-1, tiles, 2) px/frame in the 1080x1920 picture, nan where a tile can't be matched"""
    out = np.full((len(f) - 1, len(YX), 2), np.nan, np.float32); pre = None; B = 64
    for s in range(0, len(f) - 1, B):
        g = f[s:s + B + 1].astype(np.float32); t = np.stack([g[:, y:y + TILE, x:x + TILE] for y, x in YX], 1); t = t - t.mean((2, 3), keepdims=True); sd = t.std((2, 3)); T = fft.rfft2(t * _w, workers=1)
        c = T[1:] * np.conj(T[:-1]); c /= np.abs(c) + 1e-3 * np.abs(c).mean((2, 3), keepdims=True) + 1e-6
        ky = np.fft.fftfreq(TILE)[:, None]; kx = np.fft.rfftfreq(TILE)[None]; c *= np.exp(-(kx ** 2 + ky ** 2) / (2 * .16 ** 2)); r = fft.irfft2(c, s=(TILE, TILE), workers=1); R = r.reshape(*r.shape[:2], -1); m = R.argmax(-1); pk = R.max(-1); q = pk / (R.std(-1) + 1e-9)
        y, x = m // TILE, m % TILE; I, J = np.indices(m.shape); L = lambda a, b, c: np.where(np.abs(a + c - 2 * b) > 1e-9, .5 * (a - c) / (a + c - 2 * b + 1e-12), 0)
        dy = y + np.clip(L(r[I, J, y - 1, x], pk, r[I, J, (y + 1) % TILE, x]), -.5, .5); dx = x + np.clip(L(r[I, J, y, x - 1], pk, r[I, J, y, (x + 1) % TILE]), -.5, .5)
        dy = np.where(dy > TILE / 2, dy - TILE, dy); dx = np.where(dx > TILE / 2, dx - TILE, dx); ok = (q > 9) & (np.minimum(sd[1:], sd[:-1]) > 2.5) & (np.hypot(dx, dy) < TILE * .42)
        out[s:s + len(m)] = np.where(ok[..., None], np.stack([dx, dy], -1) * Q, np.nan)
    return out
def pixel_score(f, T):
    """f gray frames, T replay time of each frame. Tiles that can be followed for a second are judged like the ground points of the path"""
    F = flow(f); d = np.diff(T) * FPS; good = np.isfinite(d) & (d > .3) & (d < 4); F = F[good] / d[good][:, None, None]; t = ((T[1:] + T[:-1]) / 2)[good]
    if len(t) < 40: return dict(ratio=None, note="too short")
    g = np.arange(t[0], t[-1], 1 / FPS); G = np.full((len(g), F.shape[1], 2), np.nan)
    for j in range(F.shape[1]):
        o = np.isfinite(F[:, j, 0])
        if o.sum() > 20:
            for c in (0, 1): G[:, j, c] = np.interp(g, t[o], F[o, j, c])
            near = np.abs(g[:, None] - t[o][np.clip(np.searchsorted(t[o], g)[:, None] + np.array([-1, 0]), 0, o.sum() - 1)]).min(1); G[near > .06, j] = np.nan
    best = dict(ratio=None, note="picture too fast or too plain to follow", tiles=0); cover = 0; n = 0
    for s in range(0, max(1, len(g) - WIN + 1), 6):
        w = G[max(0, s - 0):s + WIN]; ok = np.isfinite(w[..., 0]).mean(0) > .9; n += 1
        if ok.sum() < 4 or len(w) < 40: continue
        cover += 1; w = w[:, ok]; w = np.stack([np.stack([np.interp(np.arange(len(w)), np.nonzero(np.isfinite(w[:, j, c]))[0], w[np.isfinite(w[:, j, c]), j, c]) for c in (0, 1)], -1) for j in range(w.shape[1])], 1)
        z = resid(w); A = np.c_[np.ones(ok.sum()), XY[ok]]; fit = np.einsum("ab,tbc->tac", A @ np.linalg.pinv(A), z); share = float((fit ** 2).sum() / ((z ** 2).sum() + 1e-9))      # a shaking camera moves the whole picture together (shift, turn, zoom)
        e = float(np.median(np.sqrt((fit ** 2).sum(-1)).mean(1))); v = float(np.median(np.linalg.norm(w, axis=2))); q = e / (3 + v)
        if share < TOGETHER or ok.sum() < TILES: q *= .01; e *= .01          # tiles that disagree = matching errors on fast ground or moving cars, not the camera
        if best["ratio"] is None or q > best["ratio"]: best = dict(ratio=round(q, 3), px=round(e, 2), speed=round(v, 1), at=s, tiles=int(ok.sum()), together=round(share, 2))
    best["cover"] = round(cover / max(1, n), 2); return best
# ---------------------------------------------------------------- verdicts
def drawn(tl, car, T, T0):
    """where graphics that follow the car are drawn (nominal time T0) minus where the car really is in that frame (time T): (n, 2) px"""
    ok = np.isfinite(T); out = []
    for t in (T0[ok], T[ok]):
        a = np.stack([np.interp(t, tl[:, 1], tl[:, c]) for c in range(2, 12)], 1); P, F, U = a[:, :3], a[:, 3:6], a[:, 6:9]; F = F / np.linalg.norm(F, axis=1)[:, None]; U = U - F * (U * F).sum(1)[:, None]; U /= np.linalg.norm(U, axis=1)[:, None]
        C = np.stack([np.interp(t, car[0], car[1][:, k]) for k in range(3)], 1); out.append(_pj(P, F, U, np.cross(U, F), 960 / np.tan(np.radians(a[:, 9]) / 2), C[:, None])[:, 0])
    return out[0] - out[1]
def judge(path=None, car=None, pixels=None, graphics=None, rock=None, L=None):
    """list of reasons, empty = steady"""
    L = dict(LIM, **(L or {})); bad = []
    for name, s in (("camera path", path), ("picture", pixels)):
        if s and s["ratio"] is not None and s["ratio"] > L["ratio"] and s["px"] > L["px"]: bad.append(f"{name} shakes: {s['px']:.1f} px per frame on top of {s['speed']:.0f} px smooth movement (ratio {s['ratio']:.2f}, limit {L['ratio']:.2f})")
    if car is not None and car > L["car"]: bad.append(f"the followed car trembles in the picture: {car:.1f} px (limit {L['car']:.0f})")
    if graphics is not None and graphics > L["graphics"]: bad.append(f"graphics on the car tremble against it: {graphics:.1f} px (limit {L['graphics']:.0f})")
    if rock is not None and rock > L["rock"]: bad.append(f"the picture rocks: {rock:.2f} degrees back and forth (limit {L['rock']:.1f})")
    return bad
def track(R, car, tl, DT):
    """(times, positions) of a car around a take, from race.pkl"""
    p = R[car]["p"]; a, b = max(0, int(tl[0, 1] / DT) - 2), min(len(p), int(tl[-1, 1] / DT) + 3); return np.arange(a, b) * DT, p[a:b].astype(float)
def check(js, video=None, car=None, ss=0., n=None, crop=None, seg=None, follows=True, mask=None):
    """js raw/<take>.json, video raw/<take>.mkv (its counter strip gives the time), car = track(), ss/n = the used part of the take (s, frames).
    mask = frame numbers inside a transition (left out, only these). seg = the finished shot instead of the raw picture: same frames, graphics and transitions included. follows = the camera follows that car: False for views of a place"""
    tl = load_tl(js); r = dict(path=None, car=None, pixels=None, graphics=None, rock=None); T = None
    if video:
        f = read(video, ss, n, strip=True, crop=crop); k = counters(f); ok = np.isfinite(k)
        T = np.where(ok, np.interp(np.nan_to_num(k), tl[:, 0], tl[:, 1]), np.nan) if ok.mean() > .8 else tl[0, 1] + ss + np.arange(len(f)) / FPS     # no counter strip: nominal times
        pic = f[:, SH:]
        if seg: pic = read(seg); m = min(len(pic), len(T)); pic, T = pic[:m], T[:m]
        if car is not None and follows and ok.mean() > .8: r["graphics"] = car_score(drawn(tl, car, T, tl[0, 1] + ss + np.arange(len(T)) / FPS))[0]
        if mask: T = T.copy(); T[[i for i in mask if i < len(T)]] = np.nan
        r["pixels"] = pixel_score(pic, T)
    a = tl[0, 1] + ss; g, fl, c = path_series(tl, car, a, a + n / FPS if n else None); r["path"] = flow_score(fl); r["rock"] = rock_score(fl)
    if c is not None and follows: r["car"] = car_score(c)[0]
    r["bad"] = judge(**{k: r[k] for k in ("path", "car", "pixels", "graphics", "rock")}); return r
def follows(shot): return shot["shot_type"] != "keyframe_path" or shot.get("params", {}).get("clock") == "replay"
def line(name, r):
    p, x = r["path"], r["pixels"] or {}; return f"{name:14} {'SHAKES' if r['bad'] else 'steady':7} path {p['ratio']:.3f} ({p['px']:.1f} px)  picture " + ("not measurable" if x.get("ratio") is None else f"{x['ratio']:.3f} ({x['px']:.1f} px)") + (f"  car {r['car']:.1f} px" if r["car"] is not None else "")
