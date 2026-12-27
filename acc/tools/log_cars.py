"""Log every car's position while the replay plays.  python log_cars.py <name> <from>-<to> ...   (whole replay seconds) -> logs/<name>.csv"""
import sys, time, ctl, acc_rec as A
def c(cmd, p=None):
    r = ctl.call(cmd, p, 60)
    if not r.get("ok"): raise SystemExit(f"{cmd}: {r}")
    return r["data"]
A.focus(); c("frame_rate", dict(fps=60)); c("telemetry_start", dict(name=sys.argv[1]))
for w in sys.argv[2:]:
    a, b = map(int, w.split("-")); c("replay_seek", dict(t=a)); time.sleep(.6); c("pause", dict(paused=False)); time.sleep(b - a); c("pause", dict(paused=True))
print(c("telemetry_stop"))
