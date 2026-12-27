"""Client for ACC's official broadcasting UDP API (protocol 4). Fallback camera control: ACC's own cameras only.

    python acc_broadcast.py watch                 live state, once a second
    python acc_broadcast.py cams                  camera sets, cameras and HUD pages of this track
    python acc_broadcast.py focus 12              focus car index 12
    python acc_broadcast.py camera set1 Camera3   (names come from `cams`)
    python acc_broadcast.py hud "Basic HUD"
    python acc_broadcast.py replay 30 10          instant replay: from 30 s ago, 10 s long

Packet layout: ksBroadcastingNetwork (Kunos SDK). Talks to 127.0.0.1 only. Reads broadcasting.json, never writes it.
"""
from __future__ import annotations

import json
import socket
import struct
import sys
import time
from pathlib import Path

HOST = "127.0.0.1"
PROTOCOL = 4
CONFIG = Path.home() / "Documents/Assetto Corsa Competizione/Config/broadcasting.json"
REGISTER, UNREGISTER, ENTRY_LIST_REQ, TRACK_REQ, HUD, FOCUS, REPLAY = 1, 9, 10, 11, 49, 50, 51
NO_TIME = 0x7FFFFFFF

SESSIONS = {0: "practice", 4: "qualifying", 9: "superpole", 10: "race", 11: "hotlap", 12: "hotstint",
            13: "hotlap superpole", 14: "replay"}
PHASES = ["none", "starting", "pre-formation", "formation lap", "pre-session", "session", "session over",
          "post-session", "result ui"]
LOCATIONS = ["none", "track", "pitlane", "pit entry", "pit exit"]
EVENTS = ["none", "green flag", "session over", "penalty", "accident", "lap completed", "best session lap",
          "best personal lap"]


def _name(table, i):
    return table.get(i, str(i)) if isinstance(table, dict) else table[i] if i < len(table) else str(i)


def read_config(path: Path = CONFIG) -> dict:
    """ACC writes this file as UTF-16 LE without a BOM."""
    raw = Path(path).read_bytes()
    enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-16-le" if raw[1:2] == b"\0" else "utf-8-sig"
    c = json.loads(raw.decode(enc))
    port = c.get("updListenerPort", c.get("udpListenerPort", 0))     # the typo is ACC's own
    return {"port": int(port), "password": c.get("connectionPassword", ""), "command_password": c.get("commandPassword", "")}


# ---------------------------------------------------------------- outgoing

def _s(text: str) -> bytes:
    b = text.encode("utf-8")
    return struct.pack("<H", len(b)) + b


def pack_register(name: str, password: str, interval_ms: int, command_password: str) -> bytes:
    return bytes([REGISTER, PROTOCOL]) + _s(name) + _s(password) + struct.pack("<i", interval_ms) + _s(command_password)


def pack_request(kind: int, conn: int) -> bytes:
    return struct.pack("<Bi", kind, conn)


def pack_focus(conn: int, car: int | None = None, cam_set: str | None = None, cam: str | None = None) -> bytes:
    out = struct.pack("<Bi", FOCUS, conn)
    out += b"\0" if car is None else struct.pack("<BH", 1, car)
    if cam_set and cam:
        return out + b"\1" + _s(cam_set) + _s(cam)
    return out + b"\0"


def pack_hud(conn: int, page: str) -> bytes:
    return struct.pack("<Bi", HUD, conn) + _s(page)


def pack_replay(conn: int, start_ms: float, duration_ms: float, car: int = -1, cam_set: str = "", cam: str = "") -> bytes:
    return struct.pack("<Biffi", REPLAY, conn, start_ms, duration_ms, car) + _s(cam_set) + _s(cam)


# ---------------------------------------------------------------- incoming

class Reader:
    def __init__(self, data: bytes):
        self.d, self.i = data, 0

    def get(self, fmt: str):
        v = struct.unpack_from("<" + fmt, self.d, self.i)     # raises struct.error on a short packet
        self.i += struct.calcsize("<" + fmt)
        return v[0] if len(v) == 1 else v

    def str(self) -> str:
        n = self.get("H")
        if self.i + n > len(self.d):
            raise struct.error("string runs past the end of the packet")
        s = self.d[self.i:self.i + n].decode("utf-8", "replace")
        self.i += n
        return s

    def lap(self) -> dict:
        ms, car, driver, n = self.get("iHHB")
        splits = [self.get("i") for _ in range(n)]
        invalid, valid_best, out, inn = self.get("4B")
        return {"ms": None if ms == NO_TIME else ms, "car": car, "driver": driver,
                "splits": [None if s == NO_TIME else s for s in splits], "invalid": invalid > 0,
                "valid_for_best": valid_best > 0, "type": "out" if out else "in" if inn else "regular"}


def parse(data: bytes) -> tuple[str, dict]:
    r = Reader(data)
    kind = r.get("B")
    if kind == 1:
        conn, ok, writable = r.get("iBB")
        return "registered", {"id": conn, "ok": ok > 0, "readonly": writable == 0, "error": r.str()}
    if kind == 2:
        ev, idx, ses, phase, t, end = r.get("HHBBff")
        d = {"event": ev, "session_index": idx, "session": _name(SESSIONS, ses), "phase": _name(PHASES, phase),
             "time_ms": t, "end_ms": end, "focused_car": r.get("i"), "camera_set": r.str(), "camera": r.str(),
             "hud": r.str(), "replay": r.get("B") > 0}
        if d["replay"]:
            d["replay_time_ms"], d["replay_left_ms"] = r.get("ff")
        tod, d["ambient"], d["track_temp"], clouds, rain, wet = r.get("f5B")
        return "session", d | {"time_of_day_ms": tod, "clouds": clouds / 10, "rain": rain / 10, "wetness": wet / 10,
                               "best_lap": r.lap()}
    if kind == 3:
        car, driver, drivers, gear, x, y, yaw, loc, kmh, pos, cup, track_pos, spline, laps, delta = r.get("HHBBfffBHHHHfHi")
        return "car", {"car": car, "driver": driver, "drivers": drivers, "gear": gear - 2, "x": x, "y": y, "yaw": yaw,
                       "location": _name(LOCATIONS, loc), "kmh": kmh, "position": pos, "cup_position": cup,
                       "track_position": track_pos, "spline": spline, "laps": laps, "delta_ms": delta,
                       "best": r.lap(), "last": r.lap(), "current": r.lap()}
    if kind == 4:
        conn, n = r.get("iH")
        return "entry_list", {"id": conn, "cars": [r.get("H") for _ in range(n)]}
    if kind == 5:
        d = {"id": r.get("i"), "track": r.str(), "track_id": r.get("i"), "metres": r.get("i"), "camera_sets": {}}
        for _ in range(r.get("B")):
            name = r.str()
            d["camera_sets"][name] = [r.str() for _ in range(r.get("B"))]
        d["hud_pages"] = [r.str() for _ in range(r.get("B"))]
        return "track", d
    if kind == 6:
        d = {"car": r.get("H"), "model": r.get("B"), "team": r.str()}
        d["number"], d["cup"], d["driver_index"], d["nationality"], n = r.get("iBBHB")
        d["drivers"] = [{"first": r.str(), "last": r.str(), "short": r.str(), "category": r.get("B"),
                         "nationality": r.get("H")} for _ in range(n)]
        return "entry", d
    if kind == 7:
        return "event", {"type": _name(EVENTS, r.get("B")), "text": r.str(), "time_ms": r.get("i"), "car": r.get("i")}
    return "unknown", {"kind": kind}


class Client:
    """Keeps the latest state: .session, .track, .entries {car: entry}, .cars {car: update}, .events."""

    def __init__(self, port: int, password: str = "", command_password: str = "", interval_ms: int = 100,
                 name: str = "AI Director"):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.connect((HOST, port))          # connected socket: only packets from ACC on this PC are accepted
        self._reg = pack_register(name, password, interval_ms, command_password)
        self.id: int | None = None
        self.readonly = True
        self.session, self.track, self.entries, self.cars, self.events = {}, {}, {}, {}, []
        self.bad_packets = 0
        self._asked = 0.0

    def connect(self, timeout: float = 5.0) -> "Client":
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            try:
                self.sock.send(self._reg)
                self.pump(1.0, until=lambda: self.id is not None)
            except ConnectionError:              # nothing listens on the port yet
                time.sleep(0.5)
            if self.id is not None:
                return self
        raise TimeoutError("ACC did not answer: is it running, in a session or replay, with updListenerPort set?")

    def pump(self, seconds: float, until=None) -> None:
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            self.sock.settimeout(left)
            try:
                data = self.sock.recv(65535)
            except TimeoutError:
                return
            self.handle(data)
            if until and until():
                return

    def handle(self, data: bytes) -> None:
        try:
            kind, d = parse(data)
        except struct.error:
            self.bad_packets += 1
            return
        if kind == "registered":
            if not d["ok"]:
                raise PermissionError(f"ACC refused the connection: {d['error']}")
            self.id, self.readonly = d["id"], d["readonly"]
            self.request_entries()
            self.sock.send(pack_request(TRACK_REQ, self.id))
        elif kind == "session":
            self.session = d
        elif kind == "track":
            self.track = d
        elif kind == "entry_list":
            self.entries = {c: self.entries[c] for c in d["cars"] if c in self.entries}
        elif kind == "entry":
            self.entries[d["car"]] = d
        elif kind == "car":
            self.cars[d["car"]] = d
            known = self.entries.get(d["car"])
            if (known is None or len(known["drivers"]) != d["drivers"]) and time.monotonic() - self._asked > 1:
                self.request_entries()
        elif kind == "event":
            self.events.append(d)

    def request_entries(self) -> None:
        self._asked = time.monotonic()
        self.sock.send(pack_request(ENTRY_LIST_REQ, self.id))

    def _command(self, packet: bytes) -> None:
        if self.id is None:
            raise RuntimeError("not connected")
        if self.readonly:
            raise PermissionError("read-only connection: the command password does not match broadcasting.json")
        self.sock.send(packet)

    def focus(self, car: int | None = None, cam_set: str | None = None, cam: str | None = None) -> None:
        if cam_set is not None and self.track and cam not in self.track["camera_sets"].get(cam_set, []):
            raise ValueError(f"no camera {cam_set}/{cam} on {self.track['track']}: {self.track['camera_sets']}")
        self._command(pack_focus(self.id, car, cam_set, cam))

    def hud(self, page: str) -> None:
        self._command(pack_hud(self.id, page))

    def replay(self, seconds_back: float, duration: float, car: int = -1, cam_set: str = "", cam: str = "") -> None:
        start = max(0.0, self.session["time_ms"] - seconds_back * 1000)
        self._command(pack_replay(self.id, start, duration * 1000, car, cam_set, cam))

    def close(self) -> None:
        if self.id is not None:
            try:
                self.sock.send(bytes([UNREGISTER]))
            except OSError:
                pass
        self.sock.close()


def main(argv: list[str]) -> None:
    if not argv or argv[0] not in ("watch", "cams", "focus", "camera", "hud", "replay"):
        raise SystemExit(__doc__)
    cfg = read_config()
    c = Client(cfg["port"], cfg["password"], cfg["command_password"]).connect()
    try:
        c.pump(2.0, until=lambda: c.track and c.session)
        cmd, args = argv[0], argv[1:]
        if cmd == "watch":
            while True:
                c.pump(1.0)
                print(json.dumps({"session": c.session, "cars": len(c.cars), "bad_packets": c.bad_packets}, ensure_ascii=False))
        elif cmd == "cams":
            print(json.dumps(c.track, indent=1, ensure_ascii=False))
        elif cmd == "focus":
            c.focus(int(args[0]))
        elif cmd == "camera":
            c.focus(None, args[0], args[1])
        elif cmd == "hud":
            c.hud(args[0])
        elif cmd == "replay":
            c.replay(float(args[0]), float(args[1]))
        if cmd in ("focus", "camera", "hud", "replay"):
            c.pump(1.0)
            print(json.dumps({k: c.session.get(k) for k in ("focused_car", "camera_set", "camera", "hud", "replay")}))
    except KeyboardInterrupt:
        pass
    finally:
        c.close()


if __name__ == "__main__":
    main(sys.argv[1:])
