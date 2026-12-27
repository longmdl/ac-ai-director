"""Shake lint on made-up cameras and pictures: every kind of shake must fail, every kind of normal movement must pass. No game or footage needed."""
import numpy as np, pytest
from scipy.ndimage import gaussian_filter, map_coordinates
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "pipeline", "tools")); import shake_lint as L
FPS = 60
def tl(pos, look, up=None, fov=60.):
    """camera log rows from arrays of position and aim point"""
    n = len(pos); d = look - pos; d = d / np.linalg.norm(d, axis=1)[:, None]; up = np.tile([0., 1, 0], (n, 1)) if up is None else up; fov = np.broadcast_to(fov, n)
    return np.c_[np.arange(n), 100 + np.arange(n) / FPS, pos, d, up, fov]
def drive(n=300, v=55., R=140.):
    """a car round a bend"""
    a = np.arange(n) / FPS * v / R; return np.c_[R * np.cos(a), a * 0, R * np.sin(a)], np.c_[-np.sin(a), a * 0, np.cos(a)]
def path(pos, look, car=None, **k):
    t = tl(pos, look, **k); g, fl, c = L.path_series(t, None if car is None else (t[:, 1], car)); return L.judge(path=L.flow_score(fl), rock=L.rock_score(fl), car=None if c is None else L.car_score(c)[0])
S = np.arange(300) / FPS
def chase(): c, f = drive(); return c - f * 7 + [0, 2, 0], c + f * 4, c
def top(): c, f = drive(); return c + [0, 95, 0], c, c
def test_smooth_cameras_pass():
    p, l, c = chase(); assert not path(p, l, c)
    p, l, c = top(); assert not path(p, l, c, up=np.tile([1., 0, 0], (300, 1)))
    assert not path(np.tile([0., 60, 0], (300, 1)), np.tile([20., 0, 5], (300, 1)))                                     # locked
    c, f = drive(); assert not path(np.tile([150., 3, 60], (300, 1)), c, c)                                               # fast pan with a passing car
    p, l, c = chase(); assert not path(p, l, c, fov=60 - 25 * (.5 - .5 * np.cos(np.pi * S / S[-1])))                      # zoom
    a = np.radians(12 * S); assert not path(np.c_[8 * np.cos(a), a * 0 + 2, 8 * np.sin(a)], np.zeros((300, 3)))           # orbit
@pytest.mark.parametrize("hz", [2.5, 3.3, 5, 8, 12])
def test_trembling_aim_fails(hz):
    p, l, c = chase(); assert path(p, l + np.c_[S * 0, .5 * np.sin(2 * np.pi * hz * S), S * 0], c)
def test_stop_and_go_from_above_fails():
    """the fault of 27 Dec 2026: the camera eased to a stop at every 0.3 s point of its path while the car kept its speed"""
    c, f = drive(); T = np.arange(0, S[-1] + .6, .3); K = np.stack([np.interp(T, S, c[:, k]) for k in range(3)], 1); i = np.minimum((S / .3).astype(int), len(T) - 2); u = S / .3 - i; u = (u * u * (3 - 2 * u))[:, None]
    q = K[i] * (1 - u) + K[i + 1] * u; assert path(q + [0, 95, 0], q, c, up=np.tile([1., 0, 0], (300, 1)))
def test_turning_picture_fails():
    p, l, c = top(); a = np.radians(1.2 * np.sin(2 * np.pi * 3.3 * S)); assert path(p, l, c, up=np.c_[np.cos(a), a * 0, np.sin(a)])
def test_followed_car_trembling_fails():
    assert L.judge(car=22.8) and not L.judge(car=3.); assert L.judge(graphics=8.) and not L.judge(graphics=1.)
def test_one_hit_is_not_shake():
    """a collision throws the car, and the camera with it, once"""
    p, l, c = chase(); h = (np.arange(300) >= 150)[:, None] * np.array([.6, .3, 0]) * np.exp(-np.maximum(0, np.arange(300) - 150) / 10)[:, None]; assert not path(p + h, l + h, c)
# ------------------------------------------------ picture
_t = np.random.default_rng(1); TEX = sum(gaussian_filter(_t.normal(size=(1400, 1400)), s, mode="wrap") * s for s in (1.2, 3, 8)); TEX = 128 + 45 * TEX / TEX.std()
def film(x, y, ang=None, n=150):
    """frames of a textured ground seen by a camera at x, y (1080x1920 px) turned by ang (degrees)"""
    Y, X = np.mgrid[:L.PH, :L.PW].astype(float); X -= L.PW / 2; Y -= L.PH / 2; out = []
    for i in range(n):
        a = np.radians(0 if ang is None else ang[i]); u = X * np.cos(a) - Y * np.sin(a) + x[i] / L.Q + 700; v = X * np.sin(a) + Y * np.cos(a) + y[i] / L.Q + 700
        out.append(np.clip(map_coordinates(TEX, [v, u], order=1, mode="wrap"), 0, 255).astype(np.uint8))
    return np.array(out)
def picture(*a, **k):
    f = film(*a, **k); r = L.pixel_score(f, np.arange(len(f)) / FPS); assert r["ratio"] is not None and r["tiles"] >= L.TILES, r; return L.judge(pixels=r)
s = S[:150]
def test_steady_picture_passes():
    assert not picture(s * 0, s * 0); assert not picture(600 * s, 0 * s); assert not picture(300 * s ** 2, 200 * s); assert not picture(0 * s, 0 * s, 20 * s)
@pytest.mark.parametrize("hz,amp", [(3.3, 13), (5, 8), (8, 6)])
def test_shaking_picture_fails(hz, amp):
    assert picture(300 * s + amp * 1.4 * np.sin(2 * np.pi * hz * s), 0 * s) and picture(0 * s, amp * 1.4 * np.sin(2 * np.pi * hz * s))
def test_turning_back_and_forth_fails(): assert picture(0 * s, 0 * s, 1.2 * np.sin(2 * np.pi * 3.3 * s))
def test_repeated_frames_are_not_shake():
    """AC lag: a frame shown twice, the next one jumps on. The frame counter tells the true time, so only the stutter report lists it"""
    k = np.arange(150); k[::7] = np.maximum(0, k[::7] - 1); f = film(600 * s, 0 * s)[k]; r = L.pixel_score(f, k / FPS); assert not L.judge(pixels=r)
def test_transition_frames_are_left_out():
    x = 300 * s; x[-12:] += np.linspace(0, 900, 12) ** 1.2 * np.array([1, -1] * 6); T = np.arange(150) / FPS; f = film(x, 0 * s); T2 = T.copy(); T2[-13:] = np.nan; assert not L.judge(pixels=L.pixel_score(f, T2))
def test_template_glide_camera_is_steady():
    """glide_cam of the corner lesson, driven through the app's path curve (Catmull-Rom, no easing), follows a car without a tremble"""
    import re; from types import SimpleNamespace as N
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "templates", "corner_lesson", "_files", "scripts", "plan.py"), encoding="utf8").read()
    f = re.search(r"def glide_cam\(.*?return s\n", src, re.S)[0]; DT = .03; a = np.arange(1500) * DT * 55 / 140; p = np.c_[140 * np.cos(a), a * 0, 140 * np.sin(a)]
    cam = lambda c, up, h, fov: dict(pos=[round(float(x), 2) for x in c + [0, h, 0] - np.array([up[0], 0, up[1]]) * h * .0093], look=[round(float(x), 2) for x in c], fov=fov)
    g = dict(np=np, DT=DT, R={0: dict(p=p)}, M=N(cam=cam, UP=(1., 0.)), path=lambda car, keys: dict(shot_type="keyframe_path", params=dict(keys=keys))); exec(f, g); q = g["glide_cam"](0, 20.01, 6.)["params"]
    assert q["clock"] == "replay" and q["ease"] == "linear"; K = np.array([x["t"] for x in q["keys"]]); V = np.array([x["pos"] + x["look"] for x in q["keys"]]); t = 20.01 + S
    i = np.searchsorted(K, t, "right") - 1; u = ((t - K[i]) / (K[i + 1] - K[i]))[:, None]; A, B, C, D = (V[i + d] for d in (-1, 0, 1, 2)); v = .5 * (2 * B + (C - A) * u + (2 * A - 5 * B + 4 * C - D) * u ** 2 + (3 * B - A - 3 * C + D) * u ** 3)
    assert not path(v[:, :3], v[:, 3:], np.stack([np.interp(t, np.arange(1500) * DT, p[:, k]) for k in range(3)], 1), up=np.tile([1., 0, 0], (300, 1)))
