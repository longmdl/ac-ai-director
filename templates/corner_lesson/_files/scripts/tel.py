"""per-car telemetry arrays from the replay"""
from replay import *
C = cars()
def load(i):
    c = C[i]; p = f(c, 0, "<f4", 3).astype(float); n = len(p); R = raw(c)
    s = np.linalg.norm(np.gradient(p, DT, axis=0), axis=1) * 3.6; ker = np.hanning(9); ker /= ker.sum()
    s = np.convolve(np.where(s > 400, 0, np.nan_to_num(s)), ker, "same")
    return dict(p=p, v=s, gas=np.array(R[:, 244]) / 255, brk=np.array(R[:, 245]) / 255, steer=f(c, 212, "<f2").astype(float),
                lap=np.array(R[:, 252]).astype(int), cur=f(c, 220, "<u4").astype(int))
