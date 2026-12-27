import json, math, random, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from luahost import Lua

MODS = ROOT / "ue4ss_mods"
SHARED = MODS / "shared/?.lua"


def config(lua, d):
    d = str(d).replace("\\", "/")
    lua.run(f"package.loaded['accdir.config'] = {{ROOT=[[{d}]],IPC=[[{d}/ipc]],LOGS=[[{d}/logs]],VERSION='t',PROTOCOL=1}}")


class Json(unittest.TestCase):
    def test_round_trip(self):
        lua = Lua(SHARED)
        for v in ({"a": [1, 2.5, -3e-7], "b": {"c": True, "d": "Đua \"xe\"\n\\ \t"}, "e": []}, [], [[1], []], "x", 0, 123456789012, "\U0001F3CE"):
            src = json.dumps(v)                      # escapes non-ASCII, so \u and surrogates are covered
            out = lua.run(f"local j=require('accdir.json') return j.encode(j.decode([==[{src}]==]))")
            self.assertEqual(json.loads(out), v)

    def test_bad_input(self):
        lua = Lua(SHARED)
        for bad in ("", "{", "[1,", '{"a" 1}', "tru", '"abc', "1 2", '{"a":1]'):
            self.assertEqual(lua.run(f"return tostring(pcall(require('accdir.json').decode, [==[{bad}]==]))"), "false", bad)

    def test_nan(self):
        self.assertEqual(Lua(SHARED).run("return require('accdir.json').encode({0/0, 1/0})"), "[null,null]")


class Maths(unittest.TestCase):
    def setUp(self):
        self.lua = Lua(SHARED)
        self.lua.run("""vec3=require('accdir.vec3'); U=require('accdir.ue_math'); RM=require('src/rig_math'); SP=require('src/spring')
        function csv(...) local t={...} for i=1,#t do t[i]=string.format('%.12g',t[i]) end return table.concat(t,',') end""")

    def nums(self, code):
        return [float(x) for x in self.lua.run(code).split(",")]

    def test_ac_files_unchanged(self):
        for f in ("spring.lua", "rig_math.lua"):
            self.assertEqual((MODS / "shared/src" / f).read_text("utf-8"), (ROOT.parent / "lua/ai_director/src" / f).read_text("utf-8"))   # line endings may differ

    def test_axes(self):
        self.assertEqual(self.nums("local p=U.posToUE({x=1,y=2,z=3}) return csv(p.X,p.Y,p.Z)"), [300, 100, 200])
        # AC frame of a car heading +Z: its right must be Unreal's right (+Y) when Unreal looks along +X
        self.assertEqual(self.nums("local f=RM.frame(vec3(0,0,1),vec3(0,1,0)); local d=U.dirToUE(f.right) return csv(d.X,d.Y,d.Z)"), [0, 1, 0])

    def test_rotator_rebuilds_camera(self):
        random.seed(1)
        cases = [[random.uniform(-1, 1) for _ in range(3)] + [random.uniform(-60, 60)] for _ in range(300)]
        cases += [[0, -1, 0, 0], [1e-9, -1, 0, 0], [0, 0, 1, 0], [1, 0, 0, 30]]
        for x, y, z, roll in cases:
            ref = "vec3(0,0,1)" if abs(y) > 0.999 else "nil"
            v = self.nums(f"""local l=vec3({x!r},{y!r},{z!r}):normalize(); local up=RM.rolledUp(l,{roll!r},{ref}); local d,u=U.dirToUE(l),U.dirToUE(up)
              local a,_,c=U.axes(U.rotator(d,u)) return csv(d.X,d.Y,d.Z,u.X,u.Y,u.Z,a.X,a.Y,a.Z,c.X,c.Y,c.Z)""")
            for want, got in zip(v[:6], v[6:]):
                self.assertAlmostEqual(want, got, 5, (x, y, z, roll))

    def test_position_round_trip_and_fov(self):
        self.assertEqual(self.nums("local p=U.posFromUE(U.posToUE({x=1.5,y=-2,z=9})) return csv(p.x,p.y,p.z)"), [1.5, -2, 9])
        v = self.nums("return csv(U.hfov(60,16/10), U.vfov(U.hfov(42,2),2))")
        self.assertAlmostEqual(v[0], math.degrees(2 * math.atan(math.tan(math.radians(30)) * 1.6)), 6)
        self.assertAlmostEqual(v[1], 42, 6)

    def test_ac_spring_runs(self):
        v = self.nums("local s=SP.Spring3(vec3(0,0,0)); for i=1,300 do s:update(vec3(1,2,3),.3,1/60) end return csv(s.value.x,s.value.y,s.value.z)")
        for a, b in zip(v, (1, 2, 3)):
            self.assertAlmostEqual(a, b, 4)


class Mods(unittest.TestCase):
    def boot(self, mod):
        self.t = tempfile.TemporaryDirectory(); self.addCleanup(self.t.cleanup)
        d = Path(self.t.name); (d / "ipc").mkdir(); (d / "logs").mkdir()
        lua = Lua(SHARED); config(lua, d)
        lua.run((ROOT / "tests/mock_ue.lua").read_text("utf-8")); lua.run((MODS / mod / "Scripts/main.lua").read_text("utf-8"))
        self.addCleanup(lua.close)                   # closes the log before the folder is removed
        return lua, d

    def rows(self, d):
        return [json.loads(x) for x in next((d / "logs").iterdir()).read_text("utf-8").splitlines()]

    def test_probe_reads_everything_and_writes_nothing(self):
        lua, d = self.boot("ACCProbe")
        lua.run("MOCK.run(100)")
        self.assertEqual([r["step"] for r in self.rows(d)], ["load"])          # idle without the trigger file
        (d / "ipc/probe.go").write_text("all"); lua.run("MOCK.run(700)")
        rows = self.rows(d)
        self.assertEqual([r for r in rows if r["status"] == "ERROR"], [])
        ok = {r["step"]: r.get("data") for r in rows if r["status"] == "OK"}
        self.assertEqual(ok["engine"]["unreal"], "4.26")
        self.assertIn("/Script/AC2.AcLib", ok["functions"]["SetCurrentReplayTimeToSeconds"][0])
        self.assertEqual(ok["freecam"]["location"], [100, 200, 300])
        self.assertEqual(ok["replay"]["GetCurrentReplayTotalTimeInSeconds"]["value"], 120)
        self.assertEqual(ok["cars"]["count"], 1)
        frames = [r["data"] for r in rows if r["status"] == "ROW"]
        self.assertGreater(len(frames), 590); self.assertIn("replay", frames[0]); self.assertIn("car", frames[0])
        self.assertEqual(lua.run("return tostring(MOCK.wrote)..MOCK.moved"), "nil0")
        self.assertFalse((d / "ipc/probe.go").exists())

    def test_single_step(self):
        lua, d = self.boot("ACCProbe")
        (d / "ipc/probe.go").write_text("cars"); lua.run("MOCK.run(60)")
        self.assertEqual([r["step"] for r in self.rows(d) if r["status"] == "BEGIN"], ["cars"])

    def test_camera_test_moves_and_restores(self):
        lua, d = self.boot("ACCCamTest")
        (d / "ipc/camtest.go").write_text("freecam"); lua.run("MOCK.run(200)")
        self.assertNotEqual(lua.run("return MOCK.free.L.Z"), "300")
        lua.run("MOCK.run(300)")
        done = [r for r in self.rows(d) if r["step"] == "move" and r["status"] == "OK"][0]["data"]
        self.assertTrue(done["restored"]); self.assertGreater(done["frames"], 280); self.assertLess(done["worst_err_cm"], 1e-6)
        self.assertEqual(lua.run("return MOCK.free.L.Z..','..MOCK.free.R.Yaw..','..MOCK.comp.FieldOfView"), "300,170,60")

    def test_camera_test_measures_speed_dips(self):
        for stall, dips in ((0, 0), (20, None)):         # 20 frames = 3 stalls a second at 60 fps, like AC's old path
            lua, d = self.boot("ACCCamTest")
            if stall:
                lua.run(f"""local n, held = 0
                  MOCK.view = function (l) n = n + 1
                    if n % {stall} ~= 0 or not held then held = {{ X = l.X, Y = l.Y, Z = l.Z }} end
                    return held end""")
            (d / "ipc/camtest.go").write_text("freecam"); lua.run("MOCK.run(500)")
            rows = self.rows(d)
            s = [r for r in rows if r["step"] == "move" and r["status"] == "OK"][0]["data"]["steady"]
            frames = [r["data"] for r in rows if r["status"] == "ROW"]
            self.assertGreater(s["judged"], 250)
            if not stall:
                self.assertEqual(s["dips"], dips); self.assertAlmostEqual(s["min_ratio"], 1, 6)
                self.assertAlmostEqual(max(r.get("speed_cm_s", 0) for r in frames), 150, 0)   # 1.5 x 500 cm / 5 s
            else:
                self.assertGreaterEqual(s["dips"], 12); self.assertAlmostEqual(s["dip_every_s"], stall / 60, 2)
                self.assertLess(s["min_ratio"], 0.01)

    def test_dev_mod_runs_only_named_scripts(self):
        lua, d = self.boot("ACCDev")
        (d / "one.lua").write_text("local n=0; LoopInGameThreadAfterFrames(1, function () n=n+1; MOCK.n=n end)")
        (d / "ipc/dev.go").write_text("../x.lua"); lua.run("MOCK.run(40)")
        self.assertIn("bad script name", [r for r in self.rows(d) if r["status"] == "ERROR"][0]["data"])
        (d / "ipc/dev.go").write_text("one.lua"); lua.run("MOCK.run(100)")
        self.assertGreater(int(lua.run("return tostring(MOCK.n)")), 30)
        self.assertEqual(lua.run("return tostring(#MOCK.frames)"), "1")     # scripts never pile up loops

    def test_camera_test_refuses_without_replay(self):
        lua, d = self.boot("ACCCamTest"); lua.run("MOCK.total = 0")
        (d / "ipc/camtest.go").write_text("freecam"); lua.run("MOCK.run(100)")
        self.assertIn("refused", [r for r in self.rows(d) if r["status"] == "ERROR"][0]["data"])
        self.assertEqual(lua.run("return MOCK.moved"), "0")


if __name__ == "__main__":
    unittest.main()
