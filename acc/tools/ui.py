"""Look at and click in ACC's own menu (only while ACC is the window in front).  python ui.py shot out.jpg | click x y [dbl] | key F7   (x, y in screenshot pixels, 2560x1600)"""
import ctypes, subprocess, sys, time
import acc_rec as A
u = ctypes.windll.user32
try: ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception: pass
def shot(p): subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "gdigrab", "-offset_x", "0", "-offset_y", "0", "-video_size", "2560x1600", "-i", "desktop", "-frames:v", "1", "-vf", "scale=1280:-1", p])
def click(x, y, n=1):
    if not A.focus(): raise SystemExit("ACC is not in front: " + A.front_exe())
    u.SetCursorPos(x, y); time.sleep(.25)
    for _ in range(n): u.mouse_event(2, 0, 0, 0, 0); time.sleep(.06); u.mouse_event(4, 0, 0, 0, 0); time.sleep(.08)
if __name__ == "__main__":
    a = sys.argv
    if a[1] == "shot": A.focus(); shot(a[2])
    elif a[1] == "click": click(int(a[2]), int(a[3]), 2 if "dbl" in a else 1)
    elif a[1] == "key":
        if not A.focus(): raise SystemExit("ACC is not in front")
        A.press({"F7": 0x76, "ESC": 0x1B, "ENTER": 0x0D}[a[2]])
