"""Every corner of the track, from its AI line:  python scripts/corners.py
number, side, where it starts / tightest point / ends (metres along the lap), total angle, and the straight that follows.
The "slow in, fast out" lesson works best where a slow corner (90 degrees or more) is followed by a long straight."""
import numpy as np, line as L
def corners(kmin=1 / 260, angle=22, join=35):
    c = L.curvature(); S = L.S; on = np.abs(c) > kmin; seg = []; i = 0; n = len(c)
    while i < n:
        if not on[i]: i += 1; continue
        j = i
        while j + 1 < n and ((on[j + 1] and np.sign(c[j + 1]) == np.sign(c[i])) or (S[min(j + 1, n - 1)] - S[i] < 5)): j += 1
        seg.append([i, j]); i = j + 1
    m = []
    for a, b in seg:                                    # one corner = pieces of the same side with little road between them
        if m and np.sign(c[m[-1][0]]) == np.sign(c[a]) and S[a] - S[m[-1][1]] < join: m[-1][1] = b
        else: m.append([a, b])
    out = []
    for a, b in m:
        ang = float(np.degrees(np.sum(c[a:b + 1] * np.gradient(S)[a:b + 1])))
        if abs(ang) < angle: continue
        k = a + int(np.argmax(np.abs(c[a:b + 1]))); out.append(dict(start=float(S[a]), tight=float(S[k]), end=float(S[b]), angle=abs(ang), rt=float(np.sign(ang)), radius=float(1 / abs(c[k]))))
    for i, x in enumerate(out): x["straight"] = float((out[(i + 1) % len(out)]["start"] - x["end"]) % L.LEN)
    return out
if __name__ == "__main__":
    print("track length %.0f m" % L.LEN); print(" no   start  tight    end  angle  radius  straight after")
    for i, x in enumerate(corners(), 1):
        good = "   <- good for this lesson" if x["angle"] > 80 and x["straight"] > 250 else ""
        print(f"{i:3} {x['start']:7.0f}{x['tight']:7.0f}{x['end']:7.0f}{x['angle']:6.0f}°{x['radius']:6.0f} m{x['straight']:10.0f} m{good}")
