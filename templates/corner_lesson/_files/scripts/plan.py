"""Shot list: YOURS TO EDIT. One line per take: (name, car, start in replay seconds, length, camera). See docs/CAMERA_GUIDE.md.
Times and places are worked out from lesson.json, so the starter list fits any corner. Leave about 2 s spare at both ends of a take.
Sides: +1 = inside of this corner, -1 = outside. Drone offsets are [side, up, forward] in metres; + side = outside of the corner.
The same camera on two passes (brake_cam, apex_cam, top_cam) gives comparisons that cut together."""
import numpy as np, line as L
from facts import PASS, CORNER, IN, A, AP, Z, TURN, F, t_at, norm
from race import R, DT
def tp(s, side=0, extra=0, h=0):
    """a point beside the road at lap distance s: `extra` metres off the edge on that side, `h` metres up"""
    s = s % L.LEN; i = int(np.argmin(abs(L.S - s))); p = L.POS[i].copy(); k = side * IN
    if k: p = p + L.RT[i] * k * ((L.SR[i] if k > 0 else L.SL[i]) + extra)
    p[1] += h; return [round(float(x), 2) for x in p]
def _x(p):                                              # side offsets are written for "outside"; mirror them for the other turn direction
    return {k: [v[0] * IN] + list(v[1:]) if k in ("offset", "aimOffset", "targetOffset") else v for k, v in p.items()}
def drone(car, **p): return dict(car=car, shot_type="drone_follow", params=_x(p))
def orbit(car, **p): return dict(car=car, shot_type="orbit", params=_x(p))
def pod(car, pos, **p): return dict(car=car, shot_type="tripod", params=dict(dict(place="world", position=pos, lookSmoothing=.03), **p))
def path(car, keys):
    """a fixed view of the place, not of one car: the check "is the car hidden" does not apply (scene=True)"""
    return dict(car=car, scene=True, shot_type="keyframe_path", params=dict(space="world", avoidOcclusion=False, keys=keys))
def f1(car, preset, **p): return dict(car=car, shot_type="f1_study", params=dict(preset=preset, format="vertical", **p))
CHASE = dict(offset=[0, 1.7, -6.2], aimOffset=[0, -.8, 4], fov=58, heading="travel", headingLag=.3)
HIGH = dict(offset=[0, 9, -13], aimOffset=[0, 0, 7], fov=52, heading="yaw", headingLag=.5)
SIDE = dict(offset=[7.6, 1.5, .3], aimOffset=[0, .1, 0], fov=54, heading="yaw", headingLag=.3)
EXIT = dict(offset=[3, 1.7, -7], aimOffset=[0, .2, 1.2], fov=56, heading="yaw", headingLag=.4)
def brake_cam(car): return pod(car, tp(TURN + 5, 1, 5, 1.8), zoom="lock", frameHeight=8.4, maxFov=50)
def apex_cam(car): return pod(car, tp(AP + 6, 1, 3.5, 2.6), zoom="lock", frameHeight=8.4, maxFov=62)
def top_cam(car): return drone(car, offset=[0, 24, -3], aimOffset=[0, 0, -.5], fov=46, heading="world")
def end_cam(car): return pod(car, tp(Z - 100, 1, 4, 2.2), zoom="lock", frameHeight=7, maxFov=45)
def busy(s, span=260):
    """(car, time) when the most cars pass lap distance s close together: the "whole field" shot"""
    ev = []
    for c, r in R.items():
        x = (r["s"].astype(float) - s + 50) % L.LEN; k = np.nonzero((x[1:] >= 50) & (x[:-1] < 50) & (x[1:] < 90))[0]; ev += [(round(float(i * DT), 2), c) for i in k if r["v"][i] > 40]
    ev.sort(); n = [(sum(1 for t, _ in ev if a <= t < a + 5), -a, c) for a, c in ev if a > 12]
    if not n: return PASS["best"][0], max(12., PASS["best"][1])
    m = max(n); return m[2], -m[1]
b, s = PASS["best"][0], PASS["slow"][0]; T = t_at
pk, tk = busy(AP + 60)
Q = [
 # the car that looks fast
 ("s1_chase", s, T("slow", CORNER["brake"]) - 2.6, 9.0, drone(s, **CHASE)),
 ("s1_apex", s, T("slow", AP) - 2.6, 5.6, apex_cam(s)),
 ("s1_top", s, T("slow", TURN) - 2.6, 8.0, top_cam(s)),
 ("s1_exit", s, T("slow", AP) - 1.5, 9.0, drone(s, **EXIT)),
 ("s1_end", s, T("slow", Z - 100) - 6.5, 9.5, end_cam(s)),
 # the field, the corner from the air
 ("s2_pack", pk, tk - 3.6, 8.0, pod(pk, tp(AP + 60, 1, 4, 5.5), fov=46)),
 ("s2_air", b, PASS["best"][1] + 2, 10.5, path(b, [dict(t=0, pos=tp(TURN - 17, -1, 6, 34), look=tp(AP, 0), fov=58), dict(t=10, pos=tp(TURN - 42, -1, 10, 56), look=tp(AP + 4, 0), fov=58)])),
 # where the time goes
 ("s3_brake", s, T("slow", CORNER["brake"]) - 2.4, 6.0, brake_cam(s)),
 ("s3_side", s, T("slow", TURN) - 1.5, 8.0, drone(s, **SIDE)),
 # the fastest pass
 ("s4_brake", b, T("best", CORNER["brake"]) - 2.4, 7.6, brake_cam(b)),
 ("s4_apex", b, T("best", AP) - 2.6, 5.6, apex_cam(b)),
 ("s4_high", b, T("best", CORNER["brake"]) - 2.6, 9.0, drone(b, **HIGH)),
 ("s4_top", b, T("best", TURN) - 2.6, 9.0, top_cam(b)),
 ("s4_exit", b, T("best", AP) - 1.5, 9.0, drone(b, **EXIT)),
 # end
 ("s5_hero", b, T("best", (CORNER["exit"] + Z) / 2) - 3, 10.0, orbit(b, radius=6.5, height=1.7, angle=165, rate=-4, fov=54)),
]
S = {k: dict(shot, id=k, t0=round(float(t), 3), t1=round(float(t) + d, 3)) for k, car, t, d, shot in Q}
if __name__ == "__main__":
    for k, v in S.items(): print(f"{k:10} car {v['car']:2} {v['shot_type']:14} {v['t0']:8.2f} - {v['t1']:8.2f}")
    print(len(S), "takes,", round(sum(v["t1"] - v["t0"] for v in S.values())), "s of footage")
