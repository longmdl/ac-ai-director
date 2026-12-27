"""Send a key to the Assetto Corsa window (brings it to the foreground first)."""
import ctypes, time, sys
from ctypes import wintypes
u = ctypes.windll.user32
k32 = ctypes.windll.kernel32
def _exe(pid):
    h = k32.OpenProcess(0x1000, False, pid); b = ctypes.create_unicode_buffer(520); n = wintypes.DWORD(520)
    if not h: return ""
    k32.QueryFullProcessImageNameW(h, 0, b, ctypes.byref(n)); k32.CloseHandle(h); return b.value
def find_ac():
    res = []
    @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    def cb(h, l):
        n = ctypes.create_unicode_buffer(256); u.GetWindowTextW(h, n, 256)
        pid = wintypes.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if u.IsWindowVisible(h) and _exe(pid.value).lower().endswith("acs.exe"): res.append((h, n.value))
        return True
    u.EnumWindows(cb, 0); return res
def fg():
    h = u.GetForegroundWindow(); n = ctypes.create_unicode_buffer(256); u.GetWindowTextW(h, n, 256); return n.value
def press(vk, hold=0.08):
    scan = u.MapVirtualKeyW(vk, 0)
    u.keybd_event(vk, scan, 0, 0); time.sleep(hold); u.keybd_event(vk, scan, 2, 0)

class KI(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]
class INP(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("ki", KI), ("pad", ctypes.c_byte * 32)]
    _anonymous_ = ("u",); _fields_ = [("type", wintypes.DWORD), ("u", _U)]
def press_scan(scan, hold=0.1):
    for fl in (0x0008, 0x0008 | 0x0002):
        i = INP(type=1); i.ki = KI(0, scan, fl, 0, 0)
        u.SendInput(1, ctypes.byref(i), ctypes.sizeof(INP)); time.sleep(hold)
def focus_ac():
    w = find_ac()
    if w and u.GetForegroundWindow() != w[0][0]:
        u.keybd_event(0x12, 0, 0, 0); u.keybd_event(0x12, 0, 2, 0)   # ALT lets SetForegroundWindow through
        u.ShowWindow(w[0][0], 9); u.SetForegroundWindow(w[0][0]); time.sleep(0.8)
    return fg()
if __name__ == "__main__":
    w = find_ac(); print("windows", w, "fg", fg())
    if len(sys.argv) > 1:
        if w and fg() != w[0][1]:
            u.ShowWindow(w[0][0], 9); u.SetForegroundWindow(w[0][0]); time.sleep(0.5)
        print("fg now", fg()); press(int(sys.argv[1], 16))
