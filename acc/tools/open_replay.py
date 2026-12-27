"""From ACC's start screen to a loaded replay with the camera ready.  python open_replay.py      (after session.py start; about 90 s)
Opens the FIRST replay in the saved replays list. Prints READY with the number of cars, or NOT READY and saves what is on the screen to logs/screen.jpg"""
import sys, time
import acc_rec as A, ctl, ui
def cars():
    try: r = ctl.call("list_cars", None, 4); return len(r["data"]["cars"]) if r.get("ok") else 0
    except BaseException: return 0
def wait(f, s):
    t = time.time()
    while time.time() - t < s:
        if f(): return True
        time.sleep(1)
    return False
def fail(why): A.focus(); ui.shot(A.ROOT + "/logs/screen.jpg"); print("NOT READY:", why, "-> look at logs/screen.jpg"); sys.exit(1)
if __name__ == "__main__":
    if not wait(A.focus, 90): fail("ACC did not come to the front")
    time.sleep(25)
    for x, y, s in ((1280, 800, 6), (1500, 1170, 5), (1200, 405, 2), (1950, 408, 0)): ui.click(x, y); time.sleep(s)      # start screen, Gallery, first replay, Play
    time.sleep(30); A.focus(); A.press(0x76); time.sleep(3)                                                                # F7 = free camera
    if not wait(cars, 40): fail("no cars: the replay did not load")
    r = ctl.call("frame_rate", dict(fps=60), 10)
    print("READY:", cars(), "cars") if r.get("ok") else fail(str(r)); sys.exit(0)
