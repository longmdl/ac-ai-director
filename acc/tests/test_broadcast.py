import json, socket, struct, sys, tempfile, threading, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))
import acc_broadcast as B

s = B._s
LAP = struct.pack("<iHHB3i4B", 138123, 7, 0, 3, 41000, 52000, B.NO_TIME, 0, 1, 0, 0)
NOLAP = struct.pack("<iHHB4B", B.NO_TIME, 7, 0, 0, 1, 0, 1, 0)


def session(replay):
    p = struct.pack("<BHHBBff", 2, 1, 2, 10, 5, 600000.0, 3000000.0) + struct.pack("<i", 7) + s("set1") + s("Cam 4") + s("Basic HUD")
    p += struct.pack("<Bff", 1, 540000.0, 9000.0) if replay else b"\0"
    return p + struct.pack("<f5B", 43200000.0, 24, 31, 3, 0, 1) + LAP


CAR = struct.pack("<BHHBBfffBHHHHfHi", 3, 7, 0, 1, 6, 12.5, -340.25, 1.5, 1, 243, 2, 1, 3, 0.4375, 5, -120) + LAP + NOLAP + LAP
ENTRY = struct.pack("<BHB", 6, 7, 32) + s("Đội Sài Gòn") + struct.pack("<iBBHB", 88, 0, 0, 0, 1) + s("A") + s("B") + s("AAB") + struct.pack("<BH", 1, 3)
TRACK = (struct.pack("<Bi", 5, 42) + s("Spa") + struct.pack("<ii", 8, 7004) + b"\2" + s("set1") + b"\2" + s("Cam 1") + s("Cam 4")
         + s("Helicam") + b"\1" + s("Helicam") + b"\2" + s("Basic HUD") + s("Blank"))


class Packets(unittest.TestCase):
    def test_register_bytes(self):
        self.assertEqual(B.pack_register("AB", "", 250, "x"), bytes([1, 4, 2, 0]) + b"AB" + b"\0\0" + b"\xfa\0\0\0" + b"\1\0x")

    def test_focus_bytes(self):
        self.assertEqual(B.pack_focus(42, 7), b"\x32" + b"\x2a\0\0\0" + b"\1\7\0" + b"\0")
        self.assertEqual(B.pack_focus(42, None, "s", "c"), b"\x32" + b"\x2a\0\0\0" + b"\0" + b"\1" + b"\1\0s" + b"\1\0c")
        self.assertEqual(B.pack_focus(42), b"\x32\x2a\0\0\0\0\0")

    def test_hud_and_replay_bytes(self):
        self.assertEqual(B.pack_hud(1, "H"), b"\x31\1\0\0\0\1\0H")
        self.assertEqual(B.pack_replay(1, 1000.0, 2000.0), b"\x33\1\0\0\0" + struct.pack("<ffi", 1000, 2000, -1) + b"\0\0\0\0")

    def test_session(self):
        kind, d = B.parse(session(False))
        self.assertEqual((kind, d["session"], d["phase"], d["camera_set"], d["camera"]), ("session", "race", "session", "set1", "Cam 4"))
        self.assertEqual((d["focused_car"], d["ambient"], d["clouds"], d["best_lap"]["ms"]), (7, 24, 0.3, 138123))
        self.assertNotIn("replay_time_ms", d)
        d = B.parse(session(True))[1]
        self.assertEqual((d["replay"], d["replay_time_ms"], d["track_temp"]), (True, 540000.0, 31))

    def test_car(self):
        d = B.parse(CAR)[1]
        self.assertEqual((d["car"], d["gear"], d["x"], d["y"], d["kmh"], d["spline"], d["laps"], d["delta_ms"]), (7, 4, 12.5, -340.25, 243, 0.4375, 5, -120))
        self.assertEqual((d["location"], d["best"]["splits"], d["last"]["ms"], d["last"]["type"], d["last"]["invalid"]),
                         ("track", [41000, 52000, None], None, "out", True))

    def test_entry_and_track(self):
        d = B.parse(ENTRY)[1]
        self.assertEqual((d["team"], d["number"], d["drivers"][0]["short"]), ("Đội Sài Gòn", 88, "AAB"))
        d = B.parse(TRACK)[1]
        self.assertEqual((d["track"], d["metres"], d["camera_sets"], d["hud_pages"]),
                         ("Spa", 7004, {"set1": ["Cam 1", "Cam 4"], "Helicam": ["Helicam"]}, ["Basic HUD", "Blank"]))

    def test_every_truncation_is_an_error(self):
        for p in (session(True), CAR, ENTRY, TRACK):
            for n in range(1, len(p)):
                with self.assertRaises(struct.error):
                    B.parse(p[:n])

    def test_config(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "b.json"
            f.write_bytes('{\n "updListenerPort": 9000, "connectionPassword": "", "commandPassword": ""}'.encode("utf-16-le"))
            self.assertEqual(B.read_config(f), {"port": 9000, "password": "", "command_password": ""})


class FakeACC(threading.Thread):
    """Answers like the game does, on a free loopback port."""
    def __init__(self, writable=1, ok=1):
        super().__init__(daemon=True)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.port, self.got, self.reg = self.sock.getsockname()[1], [], (ok, writable)

    def run(self):
        while True:
            p, who = self.sock.recvfrom(4096)
            self.got.append(p)
            send = lambda b: self.sock.sendto(b, who)
            if p[0] == 1:
                send(struct.pack("<BiBB", 1, 42, *self.reg) + s("" if self.reg[0] else "wrong password"))
                send(session(False))
            elif p[0] == 10:
                send(struct.pack("<BiHH", 4, 42, 1, 7)); send(ENTRY); send(CAR); send(b"\3\1")
            elif p[0] == 11:
                send(TRACK)
            elif p[0] == 9:
                return


class Live(unittest.TestCase):
    def client(self, **k):
        acc = FakeACC(**k); acc.start()
        c = B.Client(acc.port); self.addCleanup(c.close)
        return acc, c

    def test_full_exchange(self):
        acc, c = self.client()
        c.connect(); c.pump(1, until=lambda: c.track and c.cars and c.bad_packets)
        self.assertEqual((c.id, c.readonly, c.track["track"], c.entries[7]["number"], c.cars[7]["kmh"], c.bad_packets), (42, False, "Spa", 88, 243, 1))
        c.focus(7, "set1", "Cam 4"); c.hud("Blank"); c.replay(30, 10)
        with self.assertRaises(ValueError):
            c.focus(None, "set1", "Nope")
        c.close(); acc.join(2)
        self.assertEqual(acc.got[-4:], [B.pack_focus(42, 7, "set1", "Cam 4"), B.pack_hud(42, "Blank"), B.pack_replay(42, 570000.0, 10000.0), b"\t"])

    def test_readonly_and_refused(self):
        _, c = self.client(writable=0)
        c.connect()
        with self.assertRaises(PermissionError):
            c.hud("Blank")
        _, c = self.client(ok=0)
        with self.assertRaises(PermissionError):
            c.connect()

    def test_no_game(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); sock.bind(("127.0.0.1", 0)); port = sock.getsockname()[1]; sock.close()
        c = B.Client(port); self.addCleanup(c.close)
        with self.assertRaises(TimeoutError):
            c.connect(timeout=1)


if __name__ == "__main__":
    unittest.main()
