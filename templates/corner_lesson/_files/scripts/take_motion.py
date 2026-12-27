"""Frame pacing of raw takes: repeated frames (full-frame mean abs diff < 0.12 at 160x100) per take and per range.
  python scripts/take_motion.py raw/<take>.mkv [a-b ...]   -> repeats, longest run, effective fps"""
import sys, subprocess, numpy as np
def stats(p, a=None, b=None):
    cmd = ["ffmpeg", "-v", "error"] + (["-ss", str(a)] if a is not None else []) + ["-i", p] + (["-t", str(b - a)] if b is not None else []) + ["-vf", "scale=160:100", "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    f = np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, np.uint8).reshape(-1, 100, 160).astype(np.int16)
    d = np.abs(np.diff(f, axis=0)).mean((1, 2)) < .12; runs = []; n = 0
    for x in d:
        if x: n += 1
        elif n: runs.append(n); n = 0
    if n: runs.append(n)
    return len(f), int(d.sum()), max(runs or [0]), round(60 * (1 - d.mean()), 1)
if __name__ == "__main__":
    p = sys.argv[1]; R = [tuple(map(float, r.split("-"))) for r in sys.argv[2:]] or [(None, None)]
    for a, b in R: print(p, f"{a}-{b}" if a is not None else "all", "frames %d repeats %d longest run %d effective fps %.1f" % stats(p, a, b))
