"""Telemetry: the in-game logger on the mock game, and the converter on a made-up race with known answers. No game involved."""
import json, math, sys, tempfile, unittest
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools")]
import telemetry_build as B
from luahost import Lua
from test_lua import MODS, SHARED, config

LEN = 2 * math.pi * 300
COLS = ["t", "car", "x", "y", "z", "pitch", "yaw", "roll", "kmh", "gas", "brk", "gear", "steer", "clutch", "rpm", "spline", "loc", "outside"]

class Convert(unittest.TestCase):
    def make(self, hole=None, spline=True, frames=6000):
        """two cars on a 300 m circle at 50 and 48 m/s with uneven frames, one parked. gas moves, brk is always 0, rpm is never given"""
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); d = Path(t.name); g = np.random.default_rng(3); T = np.cumsum(g.uniform(.012, .030, frames)); rows = []
        for x in T:
            if hole and hole[0] < x < hole[1]: continue
            for c, v in ((0, 50.), (1, 48.), (2, 0.)):
                a = (v * x + (1000 if c == 2 else 0)) / 300; X, Y = 300 * math.cos(a), 300 * math.sin(a)
                rows.append([f"{x:.5f}", c, f"{Y * 100:.2f}", f"{X * 100:.2f}", 500, 0, 0, 0, v * 3.6, .5 + .5 * math.sin(x) if v else 0, 0, 4 if v else 0, math.sin(x) if v else 0, 1, "", f"{(v * x / LEN) % 1:.6g}" if spline else "", 1, 0])
        (d / "a.csv").write_text(",".join(COLS) + "\n" + "\n".join(",".join(map(str, r)) for r in rows))
        (d / "a.json").write_text(json.dumps({"cars": [{"car": c, "actor": f"test_gt3_C_{100 + c}"} for c in range(3)], "refused": {}, "failed": {}}))
        return B.build(str(d / "a.csv"), str(d / "out")) + (d / "out",)

    def test_values(self):
        R, line, cars, src, out = self.make(); T = np.arange(len(R[0]["v"])) * .03; q = slice(50, -50)
        self.assertAlmostEqual(line.LEN, LEN, delta=1)
        self.assertLess(np.abs(R[0]["v"][q] - 180).max(), 1.5); self.assertLess(np.abs(R[1]["v"][q] - 172.8).max(), 1.5)
        self.assertLess(np.abs(R[0]["D"][q] - R[0]["D"][50] - 50 * (T[q] - T[50])).max(), .5)
        self.assertLess(np.abs(R[1]["lat"][q]).max(), .2); self.assertLess(np.abs(R[0]["gas"][q] - (.5 + .5 * np.sin(T[q]))).max(), .001)
        self.assertEqual(R[0]["lap"].max(), int(50 * T[-1] / LEN)); self.assertEqual(R[2]["lap"].max(), 0)
        k = np.nonzero(np.diff(R[0]["cur"]) < 0)[0]; self.assertLess(np.abs(R[0]["cur"][k] / 1000 + .03 - LEN / 50).max(), .031)      # last row of a lap = the lap time, to one row
        gap = R[0]["D"][q] - R[1]["D"][q]; self.assertTrue((np.diff(gap) > -.2).all())

    def test_missing_is_never_zero(self):
        R, _, cars, src, out = self.make()
        self.assertTrue(np.isnan(R[0]["brk"]).all()); self.assertIn("always the same value", src["brk"])
        self.assertTrue(np.isnan(R[0]["rpm"]).all()); self.assertIn("no value", src["rpm"]); self.assertIsNone(cars[0]["driver"])
        self.assertTrue(np.isnan(R[2]["gas"]).all())                                 # the parked car says 0, which proves nothing

    def test_hole_stays_empty(self):
        R, *_ = self.make(hole=(40, 42)); T = np.arange(len(R[0]["v"])) * .03; h = (T > 40.05) & (T < 41.95)
        self.assertTrue(np.isnan(R[0]["p"][h]).all() and np.isnan(R[0]["v"][h]).all() and np.isnan(R[0]["D"]).all() and (R[0]["lap"] == -1).all())
        self.assertTrue(np.isfinite(R[0]["p"][(T > 1) & (T < 39)]).all())

    def test_no_lap_position_no_line(self):
        R, line, _, src, _ = self.make(spline=False); self.assertIsNone(line); self.assertTrue(np.isnan(R[0]["s"]).all()); self.assertIn("missing", src["line"])


class Logger(unittest.TestCase):
    def test_through_the_mod(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); d = Path(t.name); (d / "ipc").mkdir(); (d / "logs").mkdir()
        lua = Lua(SHARED); config(lua, d); self.addCleanup(lua.close); lua.run((ROOT / "tests/mock_ue.lua").read_text("utf-8"))
        lua.run("""MOCK.speed=5000
          MOCK.getters={GetGas=function() return 0.5 end, GetSpeedKMH=function() return 180 end, GetBrake=function() error('boom') end, GetGear=function() return {ToString=function() return '4,x' end} end}""")
        lua.run("MOCK.addGetters(MOCK.all.CarAvatar[1], MOCK.getters, {GetSteer={'Index','ReturnValue'}})")
        lua.run((MODS / "ACCDirector/Scripts/main.lua").read_text("utf-8")); lua.run("MOCK.run(20)"); n = [0]
        def call(cmd, **p):
            out = lambda: [json.loads(f.read_text("utf-8")) for f in sorted((d / "ipc").glob("*-out-*.json"))]
            n[0] += 1; (d / f"ipc/{out()[0]['sid']}-in-{n[0]:08d}.json").write_text(json.dumps({"id": f"c{n[0]}", "cmd": cmd, "params": p})); lua.run("MOCK.run(1)")
            return next(m for m in out() if m.get("id") == f"c{n[0]}")
        self.assertIn("name", call("telemetry_start", name="../x")["error"]); self.assertIn("not running", call("telemetry_stop")["error"])
        r = call("telemetry_start", name="t1"); self.assertTrue(r["ok"], r); self.assertIn("needs arguments", r["data"]["refused"]["GetSteer"]); self.assertIn("already", call("telemetry_start")["error"])
        lua.run("MOCK.run(300)"); s = call("telemetry_stop"); self.assertTrue(s["ok"], s); self.assertGreater(s["data"]["failed"]["GetBrake"], 200)
        v = B.read(str(d / "logs/t1.csv")); self.assertNotIn("steer", v); self.assertTrue(np.isnan(v["brk"]).all()); self.assertTrue((v["gas"] == .5).all()); self.assertEqual(v["gearText"][5], "4 x")
        self.assertLess(np.abs(v["y"] - 5000 * v["t"]).max(), 5000 / 60 * 1.01)          # position and time belong together, to within the clock's one frame
        e = v["y"] - 5000 * v["t"]; self.assertLess(np.ptp(e), 1)

if __name__ == "__main__": unittest.main()
