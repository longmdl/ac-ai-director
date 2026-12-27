"""Carries messages between the file mailbox in acc/ipc (the UE4SS Lua side) and the bridge's /game/poll.

    python -m ai_director_bridge.server --port 9788      (the AC bridge, unchanged; AC keeps port 9787)
    python acc_relay.py

Controllers use POST http://127.0.0.1:9788/command exactly as with AC. Opens no port of its own.
"""
from __future__ import annotations

import argparse
import http.client
import json
import os
import re
import time
from pathlib import Path

HOST = "127.0.0.1"
IPC = Path(__file__).resolve().parent.parent / "ipc"
FILE = re.compile(r"^(\d+)-(in|out)-(\d{8})\.json$")
ALIVE = 3.0            # seconds without a game message before the game counts as gone (it sends state every 0.5 s)
COMMAND_LIFE = 5       # seconds a command may wait in the mailbox


class Relay:
    def __init__(self, ipc: Path = IPC, port: int = 9788):
        self.ipc, self.port = Path(ipc), port
        self.sid: str | None = None
        self.next_in = 1
        self.seen = 0.0
        self.conn: http.client.HTTPConnection | None = None
        self.held: list[dict] = []

    def _files(self) -> list[tuple[str, str, int, Path]]:
        out = []
        for e in os.scandir(self.ipc):
            m = FILE.match(e.name)
            if m:
                out.append((m[1], m[2], int(m[3]), Path(e.path)))
        return sorted(out)

    def collect(self) -> list[dict]:
        """Reads and removes everything the game has written, oldest first."""
        msgs = []
        for sid, way, _, path in self._files():
            if way != "out":
                continue
            try:
                msg = json.loads(path.read_text("utf-8"))
                path.unlink()
            except (OSError, ValueError):
                continue                      # still held by the game: next round
            if self.sid is None or int(sid) > int(self.sid):
                self._new_session(sid, int(msg.get("next_in") or 1))
            if sid == self.sid:               # leftovers of an older game session are dropped
                self.seen = time.monotonic()
                msgs.append(msg)
        return msgs

    def _new_session(self, sid: str, next_in: int) -> None:
        waiting = [n for s, way, n, _ in self._files() if s == sid and way == "in"]
        self.sid, self.next_in = sid, max([next_in - 1, *waiting]) + 1
        for s, way, _, path in self._files():
            if s != sid and way == "in":
                path.unlink(missing_ok=True)

    def deliver(self, cmd: dict) -> None:
        cmd = cmd | {"expires": int(time.time()) + COMMAND_LIFE}
        path = self.ipc / f"{self.sid}-in-{self.next_in:08d}.json"
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(cmd), "utf-8")
        for n in range(40):          # a virus scanner may hold the new file for a moment (killed the relay on 27 Dec 2026)
            try: os.replace(tmp, path); break
            except PermissionError:
                if n == 39: raise
                time.sleep(.05)
        self.next_in += 1

    def _post(self, msgs: list[dict]) -> list[dict]:
        if self.conn is None:
            self.conn = http.client.HTTPConnection(HOST, self.port, timeout=5)
        try:
            self.conn.request("POST", "/game/poll", json.dumps({"messages": msgs}), {"Content-Type": "application/json"})
            r = self.conn.getresponse()
            body = r.read()
            if r.status != 200:
                raise OSError(f"bridge answered {r.status}")
            return json.loads(body)["commands"]
        except (OSError, http.client.HTTPException):
            self.conn.close()
            self.conn = None
            raise

    def step(self) -> bool:
        """One round. Returns True while the game is alive and the bridge answers."""
        self.held += self.collect()
        if not self.held and time.monotonic() - self.seen > ALIVE:
            return False                      # not polling makes the bridge report the game as disconnected
        try:
            commands = self._post(self.held)
        except OSError:
            self.held = self.held[-200:]
            return False
        self.held = []
        for c in commands:
            if c.get("cmd"):
                self.deliver(c)
        return True


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", type=int, default=9788)
    a = p.parse_args()
    relay, was = Relay(port=a.port), None
    print(f"relay: {relay.ipc} <-> http://{HOST}:{a.port}/game/poll", flush=True)
    while True:
        ok = relay.step()
        if ok != was:
            print("game connected" if ok else "waiting for the game and the bridge", flush=True)
            was = ok
        time.sleep(0.01 if ok else 0.25)


if __name__ == "__main__":
    main()
