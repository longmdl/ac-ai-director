"""Shot list: YOURS TO EDIT. One line per take: (name, car, start in replay seconds, length, camera). See docs/CAMERA_GUIDE.md.
Times and places are worked out from lesson.json, so the starter list fits any corner. Leave about 2 s spare at both ends of a take.
Sides: +1 = inside of this corner, -1 = outside. Drone offsets are [side, up, forward] in metres; + side = outside of the corner.
House rule: few, long, held shots. The teaching shots look down on the corner (map_cam): one idea = one shot, from braking to the exit without a cut.
map_cam is the same fixed camera for every pass, so two passes can be compared, or shown in one picture (DUO in timeline.py)."""
import numpy as np, line as L, mapview as M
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
LEADIN = 1.8                                            # a path starts to run this many seconds before the recorded part, and stops at its last key
def path(car, keys):
    """a view of the place, not of one car: the check "is the car hidden" does not apply (scene=True). Key times count from LEADIN s before the take"""
    return dict(car=car, scene=True, above=True, shot_type="keyframe_path", params=dict(space="world", avoidOcclusion=False, keys=keys))
def f1(car, preset, **p): return dict(car=car, shot_type="f1_study", params=dict(preset=preset, format="vertical", **p))
def cam(car, preset, **p):
    """a named camera of the AI Director app (docs/SHOTS.md, "Presets"), e.g. cam(b, "chase_low", fov=60)"""
    return dict(car=car, shot_type="preset", params=dict(preset=preset, **p))
CHASE = dict(offset=[0, 1.7, -6.2], aimOffset=[0, -.8, 4], fov=58, heading="travel", headingLag=.3)
HIGH = dict(offset=[0, 9, -13], aimOffset=[0, 0, 7], fov=52, heading="yaw", headingLag=.5)
SIDE = dict(offset=[7.6, 1.5, .3], aimOffset=[0, .1, 0], fov=54, heading="yaw", headingLag=.3)
RUN = dict(offset=[0, 24, -27], aimOffset=[0, 0, 18], fov=50, heading="yaw", headingLag=.7)
EXIT = dict(offset=[3, 1.7, -7], aimOffset=[0, .2, 1.2], fov=56, heading="yaw", headingLag=.4)
def brake_cam(car): return pod(car, tp(TURN + 5, 1, 5, 1.8), zoom="lock", frameHeight=8.4, maxFov=50)
def apex_cam(car): return pod(car, tp(AP + 6, 1, 3.5, 2.6), zoom="lock", frameHeight=8.4, maxFov=62)
def top_cam(car): return drone(car, offset=[0, 24, -3], aimOffset=[0, 0, -.5], fov=46, heading="world")
def map_cam(car):
    """the locked view of the whole corner from above, the same for every pass (mapview.py)"""
    return dict(car=car, above=True, locked=True, shot_type="keyframe_path", params=dict(space="world", avoidOcclusion=False, keys=[dict(t=0, **M.MAP), dict(t=90, **M.MAP)]))
def glide_cam(car, t0, d, h=95., win=.9):
    """straight down like map_cam and with the same map direction, but closer: glides along with the car.
    Steady because key times are replay seconds (clock="replay"), camera and aim are the same smoothed curve, and nothing eases at a key (ease="linear")"""
    p = R[car]["p"].astype(float); n = int(win / DT) | 1; k = np.hanning(n + 2)[1:-1]; k /= k.sum(); keys = []
    for i in range(round((t0 - 2.4) / DT), round((t0 + d + 1.2) / DT), round(.3 / DT)):      # keys sit exactly on replay frames
        j = int(np.clip(i, n // 2, len(p) - n // 2 - 1)); keys.append(dict(t=round(i * DT, 3), **M.cam((p[j - n // 2:j + n // 2 + 1] * k[:, None]).sum(0), M.UP, h, 60)))
    s = dict(path(car, keys), scene=False); s["params"].update(clock="replay", ease="linear"); return s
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
def map_take(role, more=1.5):
    """start and length of a map_cam take: from before the comparison point until `more` seconds after the car has left the picture"""
    a = T(role, M.LEVEL) - 2.6; return a, max(10., T(role, min(Z - 2, M.S1 + 90)) - a + more)
Q = [
 # the car that looks fast
 ("s1_chase", s, T("slow", CORNER["brake"]) - 2.6, 11.0, drone(s, **CHASE)),
 ("s1_end", s, T("slow", Z - 100) - 6.5, 11.5, end_cam(s)),
 # the field, the corner from the air
 ("s2_pack", pk, tk - 3.6, 8.0, pod(pk, tp(AP + 60, 1, 4, 5.5), fov=46)),
 ("s2_air", b, PASS["best"][1] + 2, 11.0, path(b, [dict(t=0, pos=tp(TURN - 17, -1, 6, 34), look=tp(AP, 0), fov=58), dict(t=14.5, pos=tp(TURN - 42, -1, 10, 56), look=tp(AP + 4, 0), fov=58)])),
 # the mistake: high behind the car towards the corner, then the whole corner from above in one piece. The road stays in the picture for the explanation
 ("s3_run", s, T("slow", CORNER["brake"]) - 7.5, 8.0, dict(drone(s, **RUN), above=True)),
 ("s3_map", s, *map_take("slow", 5.0), map_cam(s)),
 # the fastest pass: the same camera, then high behind the car down the straight
 ("s4_map", b, *map_take("best"), map_cam(b)),
 ("s4_run", b, T("best", CORNER["exit"]) - .8, 9.0, dict(drone(b, **RUN), above=True)),
 # end
 ("s5_hero", b, T("best", (CORNER["exit"] + Z) / 2) - 3, 10.0, orbit(b, radius=6.5, height=1.7, angle=165, rate=-4, fov=54)),
]
S = {k: dict(shot, id=k, t0=round(float(t), 3), t1=round(float(t) + d, 3)) for k, car, t, d, shot in Q}
if __name__ == "__main__":
    for k, v in S.items(): print(f"{k:10} car {v['car']:2} {v['shot_type']:14} {v['t0']:8.2f} - {v['t1']:8.2f}")
    print(len(S), "takes,", round(sum(v["t1"] - v["t0"] for v in S.values())), "s of footage")
