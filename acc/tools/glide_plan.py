"""Works out a smooth camera path from the logged positions of a car, before filming.
track(csv) reads a telemetry log; plan(track, car, t0, t1, offset, ahead, fov) -> parameters of a `glide` shot."""
import csv, numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d
HZ, STEP = 240, 1 / 60
def track(path):
    """{car: (t, xyz m in director axes)} from a telemetry csv. The logger names each row one frame too early (measured against the frame log), hence + 1/60"""
    d = np.genfromtxt(path, delimiter=",", skip_header=1, usecols=range(8)); out = {}
    for c in np.unique(d[:, 1]).astype(int):
        r = d[d[:, 1] == c]; _, i = np.unique(r[:, 0], return_index=True); r = r[i]; out[c] = (r[:, 0] + 1 / 60, np.c_[r[:, 3], r[:, 4], r[:, 2]] / 100)
    return out
def smooth(t, P, a, b, sec):
    """the car's way without its twitches: gaussian over `sec` seconds. Needs data 3 x sec beyond both ends"""
    g = np.arange(a - 3 * sec, b + 3 * sec, 1 / HZ)
    if g[0] < t[0] - .05 or g[-1] > t[-1] + .05: raise SystemExit(f"the log covers {t[0]:.1f}-{t[-1]:.1f} s, needed {g[0]:.1f}-{g[-1]:.1f}")
    k = np.arange(len(g)); Q = np.stack([gaussian_filter1d(np.interp(g, t, P[:, i]), sec * HZ, mode="nearest") for i in range(3)], 1); return g, Q
def plan(tr, car, t0, t1, offset, ahead, fov, sec=.45, turn=.7, height=.5, hold=.008, sharp=False):
    """sharp: plain smoothing cuts corners by about 1.5 m, which pushes a near car out of the middle; this takes that error away.
    offset [right, up, forward] m from the car; ahead = the camera looks this far in front of it. sec, turn = smoothing of place and direction.
    Along the road the camera keeps the car's own pace (smoothed over `hold` s only): the replay's small clock wobble then changes the speed of the
    ground by a few per cent, which nobody sees, instead of rocking the cars, which everybody sees. Sideways, up and turning stay fully smooth."""
    a, b = t0 - 3, t1 + 2; t, P = tr[car]; g, Q = smooth(t, P, a, b, sec); Q = 2 * Q - np.stack([gaussian_filter1d(Q[:, i], sec * HZ, mode='nearest') for i in range(3)], 1) if sharp else Q; _, D = smooth(t, P, a, b, turn)
    v = np.gradient(D, 1 / HZ, axis=0); v[:, 1] = 0; v /= np.linalg.norm(v, axis=1)[:, None] + 1e-9; h = np.unwrap(np.arctan2(v[:, 0], v[:, 2])) if len(v) else 0
    m = min(len(Q), len(h)); g2 = np.arange(a - 3 * turn, b + 3 * turn, 1 / HZ); h = np.interp(g, g2, h[:len(g2)])
    f = np.c_[np.sin(h), 0 * h, np.cos(h)]; r = np.c_[np.cos(h), 0 * h, -np.sin(h)]; y = gaussian_filter1d(Q[:, 1], .6 * HZ, mode="nearest")
    _, N = smooth(t, P, a, b, hold); gn = np.arange(a - 3 * hold, b + 3 * hold, 1 / HZ); N = np.stack([np.interp(g, gn, N[:, i]) for i in range(3)], 1); al = ((N - Q) * f).sum(1); base = np.c_[Q[:, 0], y + height, Q[:, 2]] + f * al[:, None]
    pos = base + r * offset[0] + f * offset[2] + [0, offset[1], 0]; aim = base + f * ahead; T = np.arange(a, b, STEP); at = lambda X: np.stack([np.interp(T, g, X[:, i]) for i in range(3)], 1)
    return dict(car=int(car), t0=float(T[0]), step=STEP, fov=fov, pos=np.round(at(pos), 4).tolist(), aim=np.round(at(aim), 4).tolist())
def twitch(tr, car, t0, t1):
    """how badly the car itself jumps in the replay: list of (time, metres off a smooth line) and the worst"""
    t, P = tr[car]; m = (t > t0 - 1.5) & (t < t1 + 1.5); t, P = t[m], P[m]; g = np.arange(t[0], t[-1], 1 / 60); X = np.stack([np.interp(g, t, P[:, i]) for i in range(3)], 1)
    e = np.linalg.norm(X - np.stack([gaussian_filter1d(X[:, i], 7, mode="nearest") for i in range(3)], 1), axis=1); k = (g > t0) & (g < t1); return g[k], e[k]
