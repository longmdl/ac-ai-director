"""A track line for ACC with the same names as line.py of the AC projects (POS, S, FW, RT, LEN, proj).
ACC's own racing line is inside its packed files, which we leave alone. So the line is one driven lap of a car in the replay:
`lat` is the distance to THAT car's lap, not to an ideal line, and the track edges SL/SR are unknown (NaN)."""
import numpy as np
class Line:
    def __init__(self, lap, step=1.0):
        """lap = positions (n,3) of one full lap, metres, y up, first point at the start line"""
        q = np.vstack([lap, lap[:1]]).astype(float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
        keep = np.r_[True, np.diff(d) > 1e-6]; q, d = q[keep], d[keep]; self.LEN = float(d[-1]); n = int(self.LEN / step)
        self.S = np.arange(n) * self.LEN / n; self.POS = np.stack([np.interp(self.S, d, q[:, k]) for k in range(3)], 1)
        f = np.roll(self.POS, -1, 0) - np.roll(self.POS, 1, 0); f[:, 1] = 0; self.FW = f / np.linalg.norm(f, axis=1)[:, None]
        self.RT = np.stack([-self.FW[:, 2], 0 * self.FW[:, 0], self.FW[:, 0]], 1); self.SL = self.SR = np.full(n, np.nan)
    def proj(self, p):
        """-> s (m along the lap), lateral offset (m, + along RT), index. NaN positions stay NaN"""
        p = np.asarray(p, float); s, lat, ix = np.full(len(p), np.nan), np.full(len(p), np.nan), np.zeros(len(p), int); ok = np.nonzero(np.isfinite(p).all(1))[0]
        X = self.POS[:, [0, 2]]
        for a in range(0, len(ok), 2000):
            k = ok[a:a + 2000]; i = ((p[k][:, None, [0, 2]] - X[None]) ** 2).sum(2).argmin(1); q = p[k] - self.POS[i]
            s[k] = (self.S[i] + (q * self.FW[i]).sum(1)) % self.LEN; lat[k] = (q * self.RT[i]).sum(1); ix[k] = i
        return s, lat, ix
