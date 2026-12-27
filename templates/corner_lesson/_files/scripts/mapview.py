"""The locked view from above: one fixed camera that holds the whole corner, worked out from the track line, so it fits any corner.
Every pass filmed with it has the same picture, so lines, marks and two cars can be compared (docs/CAMERA_GUIDE.md).
The road is fitted into the middle of the 9:16 picture: cards stay above it, captions below it."""
import numpy as np, line as L, proj
from facts import CORNER, A, Z
BOX = (60, 515, 1020, 1120)                       # x0, y0, x1, y1 of the finished 1080x1920 picture the corner has to fit into
S0, S1 = max(A, CORNER["brake"] - 25), min(Z, CORNER["exit"] + 30)      # metres of the lap that must be in the picture
LEVEL = max(A + 5, CORNER["brake"] - 60)         # comparison: both cars pass this point of the lap at the same moment
FOV = 50; ZOOM = 1920 / 1560; K = 800 / np.tan(np.radians(FOV / 2)) * ZOOM         # K / height = finished pixels per metre
def edges(s0=S0, s1=S1):
    i = [int(np.argmin(abs(L.S - s % L.LEN))) for s in np.arange(s0, s1, 4.)]
    return np.concatenate([L.POS[i] - L.RT[i] * L.SL[i][:, None], L.POS[i] + L.RT[i] * L.SR[i][:, None]])
def cam(c, up, h, fov=FOV):
    """camera h metres above point c, map direction `up` (x, z) at the top of the picture"""
    d = np.array([up[0], 0, up[1]]); p = c + [0, h, 0] - d * h * .0093
    return dict(pos=[round(float(x), 2) for x in p], look=[round(float(x), 2) for x in c], fov=fov)
def out(k, P):
    q, z = proj.px(proj.cam(k["pos"], k["look"], k["fov"]), P); return (q - [proj.W / 2, 40]) * ZOOM + [540, 0]
def fit():
    P = edges(); n = len(P) // 2; W, H = BOX[2] - BOX[0], BOX[3] - BOX[1]; best = None; y = float(P[:, 1].mean())
    for a in np.radians(np.arange(0, 360, 4)):
        u = np.array([np.cos(a), np.sin(a)]); r = np.array([-u[1], u[0]]); X, Y = P[:, [0, 2]] @ r, P[:, [0, 2]] @ u; k = min(W / np.ptp(X), H / np.ptp(Y))
        v = k * (1 if Y[[0, n]].mean() < np.median(Y) else .9)       # nicer when the cars come in at the bottom
        if best is None or v > best[0]: best = (v, k, u, r, (X.max() + X.min()) / 2, (Y.max() + Y.min()) / 2)
    _, k, u, r, x, z = best; c = r * x + u * z; c = np.array([c[0], y, c[1]]); h = float(np.clip(K / k, 60, 600))
    for _ in range(4):                                               # put the middle of the corner into the middle of the box
        q = out(cam(c, u, h), P); d = np.array([(BOX[0] + BOX[2]) / 2, (BOX[1] + BOX[3]) / 2]) - (q.max(0) + q.min(0)) / 2; e = 1.
        J = np.stack([out(cam(c + [e, 0, 0], u, h), P).mean(0) - q.mean(0), out(cam(c + [0, 0, e], u, h), P).mean(0) - q.mean(0)], 1); m = np.linalg.solve(J, d); c = c + [m[0], 0, m[1]]
    return cam(c, u, h), u, h
MAP, UP, HEIGHT = fit(); PXM = K / HEIGHT        # finished pixels per metre of road
_q = out(MAP, edges()); MID = tuple((_q.max(0) + _q.min(0)) / 2)       # the inside of the corner on screen: labels point there
if __name__ == "__main__":
    q = _q; print(f"camera {HEIGHT:.0f} m up, {PXM:.1f} px per metre (a car is about {PXM * 4.8:.0f} px), corner on screen x {q[:, 0].min():.0f}-{q[:, 0].max():.0f}, y {q[:, 1].min():.0f}-{q[:, 1].max():.0f}")
    if PXM < 4: print("the corner is long, so cars are small: shorten S0/S1 in mapview.py, or use glide_cam in plan.py")
