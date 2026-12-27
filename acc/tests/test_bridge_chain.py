"""POST /command -> AC bridge (unchanged copy) -> relay -> files -> Lua mailbox -> back. No game."""
import json, os, socket, subprocess, sys, tempfile, threading, time, unittest, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "python")]
from luahost import Lua
from acc_relay import Relay


class Chain(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.d = Path(t.name)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0)); self.port = s.getsockname()[1]
        p = subprocess.Popen([sys.executable, "-m", "ai_director_bridge.server", "--port", str(self.port)], cwd=t.name,
                             env=os.environ | {"PYTHONPATH": str(ROOT.parent / "python")}, stderr=subprocess.DEVNULL)
        self.addCleanup(p.wait); self.addCleanup(p.terminate)
        self.alive, self.playing = True, True
        self.relay = Relay(self.d, self.port)
        self.threads = [threading.Thread(target=self.relay_loop), threading.Thread(target=self.game_loop)]
        self.addCleanup(self.stop)
        for _ in range(100):
            try:
                self.get("/status"); break
            except OSError:
                time.sleep(0.1)
        [t.start() for t in self.threads]

    def stop(self):
        self.alive = False
        [t.join() for t in self.threads]

    def relay_loop(self):
        while self.alive:
            self.relay.step(); time.sleep(0.005)

    def game_loop(self):                                  # a 60 fps "game" that sends state every 0.5 s
        lua = Lua(ROOT / "ue4ss_mods/shared/?.lua")
        lua.run(f"box=require('accdir.mailbox').open([[{self.d.as_posix()}]],'ai_director_acc','t',1); n=0; "
                "h=box:dispatcher({ping=function() return {pong=true} end, echo=function(p) return p end, boom=function() error('bad shot') end})")
        while self.alive:
            if self.playing:
                lua.run("box:poll(h); n=n+1; if n%30==0 then box:send({type='state',data={frame=n}}) end")
            time.sleep(1 / 60)
        lua.close()

    def get(self, path):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=5) as r:
            return json.load(r)

    def call(self, cmd, params=None, timeout=5):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/command", json.dumps({"cmd": cmd, "params": params or {}, "timeout": timeout}).encode(),
                                     {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout + 5) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            return json.load(e) | {"status": e.code}

    def wait(self, want):
        for _ in range(120):
            if self.get("/status")["connected"] == want:
                return
            time.sleep(0.05)
        self.fail(f"connected never became {want}")

    def test_chain(self):
        self.wait(True)
        self.assertEqual(self.get("/status")["hello"]["app"], "ai_director_acc")
        self.assertEqual(self.call("ping")["data"], {"pong": True})
        p = {"text": "Vào chậm, ra nhanh", "offset": [2, 1.5, -6]}
        self.assertEqual(self.call("echo", p)["data"], p)
        self.assertIn("bad shot", self.call("boom")["error"])
        self.assertIn("unknown command", self.call("nope")["error"])
        times = []
        for i in range(60):
            t = time.perf_counter(); self.assertEqual(self.call("echo", {"i": i})["data"]["i"], i); times.append(time.perf_counter() - t)
        times.sort()
        print(f"\nround trip: median {times[30]*1000:.0f} ms, worst {times[-1]*1000:.0f} ms")
        # a relay restart in the middle of a session picks up the numbering
        self.relay = Relay(self.d, self.port)
        for _ in range(40):
            if self.relay.sid: break
            time.sleep(0.05)
        self.assertTrue(self.call("ping")["ok"])
        # a frozen game: timeout, then "not connected", and the stale command is never run late
        self.playing = False
        self.assertEqual(self.call("ping", timeout=1)["status"], 504)
        self.wait(False)
        self.assertEqual(self.call("ping")["status"], 503)
        time.sleep(3); self.playing = True
        self.wait(True)
        self.assertTrue(self.call("ping")["ok"])
        time.sleep(0.2)
        self.assertEqual([f.name for f in self.d.iterdir() if "-in-" in f.name], [])


if __name__ == "__main__":
    unittest.main()
