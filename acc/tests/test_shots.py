"""The four AC shots through the Unreal layer, and the ACCDirector mod on a mock game. No game involved."""
import json, math, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from luahost import Lua
from test_lua import MODS, SHARED, config

HARNESS = """C=require('accdir.ac_compat'); U=require('accdir.ue_math'); J=require('accdir.json'); out={}
D=require('accdir.director').new({aspect=1.6, pose=function() return {X=0,Y=0,Z=500},{Pitch=0,Yaw=0,Roll=0},U.hfov(50,1.6) end,
  apply=function(l,r,f) out={l=l,r=r,f=f} end, release=function() released=true end})
-- a car at 50 m/s along Unreal yaw `yaw`, starting at (1000,2000,100) cm
function drive(n,yaw,dt) dt=dt or 1/60; for i=1,n do T=(T or 0)+dt; local d=5000*T; car={X=1000+d*math.cos(math.rad(yaw)),Y=2000+d*math.sin(math.rad(yaw)),Z=100}
  C.updateCar(0,car,{Pitch=0,Yaw=yaw-90,Roll=0},dt); D.update(dt,1/60) end end
function shot(raw) local p=J.decode(raw); p.transition=p.transition or 'cut'; return D.handlers.set_camera_shot(p) end
function res() local f,_,u=U.axes(out.r); return J.encode({cam={out.l.X-car.X,out.l.Y-car.Y,out.l.Z-car.Z},world={out.l.X,out.l.Y,out.l.Z},
  f={f.X,f.Y,f.Z},u={u.X,u.Y,u.Z},vfov=U.vfov(out.f,1.6),speed=C.cars[0].speedKmh,car={car.X,car.Y,car.Z}}) end"""


class Shots(unittest.TestCase):
    def shot(self, kind, params, yaw=0, n=600, before=1, **kw):
        lua = Lua(SHARED); lua.run(HARNESS)
        lua.run(f"drive({before},{yaw})")
        lua.run(f"shot([==[{json.dumps({'shot_type': kind, 'params': params} | kw)}]==])")
        lua.run(f"drive({n},{yaw})")
        self.lua = lua
        return json.loads(lua.run("return res()"))

    def near(self, got, want, places=1):
        for a, b in zip(got, want):
            self.assertAlmostEqual(a, b, places, (got, want))

    def aims_at(self, r, target):                       # target in cm relative to the car
        d = [t - c for t, c in zip(target, r["cam"])]
        n = math.sqrt(sum(x * x for x in d))
        self.near(r["f"], [x / n for x in d], 4)

    def test_uneven_frames_do_not_shake_the_camera(self):
        # 66 m/s with frames of 16 to 33 ms: each step belongs to the frame before it, and the lead to the coming one
        lua = Lua(SHARED); lua.run(HARNESS)
        lua.run("""local x, last, worst = 0, 1/60, 0
          for i = 1, 400 do
            local dt = (i % 7 == 0) and 0.033 or (i % 3 == 0) and 0.024 or 0.016
            C.updateCar(0, {X=x*100,Y=0,Z=0}, {Pitch=0,Yaw=-90,Roll=0}, dt, dt, last)
            x = x + 66 * dt; last = dt                          -- ACC moves the car after us
            if i > 60 then worst = math.max(worst, math.abs(C.cars[0].position.z - x)) end
          end
          W = worst""")
        self.assertLess(float(lua.run("return tostring(W)")), 0.001)

    def test_files_are_ac_copies(self):
        for f in (MODS / "shared/src").rglob("*.lua"):
            if f.name != "replay.lua":
                rel = f.relative_to(MODS / "shared/src")
                self.assertEqual(f.read_text("utf-8"), (ROOT.parent / "lua/ai_director/src" / rel).read_text("utf-8"), rel)   # line endings may differ

    def test_drone_follow_offsets_in_unreal(self):
        p = {"offset": [2, 3, -8], "aimOffset": [0, 0, 4], "fov": 55}
        r = self.shot("drone_follow", p)                # heading +X: forward = +X, right = +Y
        self.near(r["cam"], [-800, 200, 360]); self.aims_at(r, [400, 0, 60])
        self.assertAlmostEqual(r["vfov"], 55, 4); self.assertAlmostEqual(r["speed"], 180, 1)
        r = self.shot("drone_follow", p, yaw=90)        # heading +Y: forward = +Y, right = -X
        self.near(r["cam"], [-200, -800, 360]); self.aims_at(r, [0, 400, 60])

    def test_orbit_sides(self):
        base = {"radius": 8, "height": 1.6, "rate": 0}
        self.near(self.shot("orbit", base | {"angle": 0})["cam"], [-800, 0, 220])
        r = self.shot("orbit", base | {"angle": 90})    # 90 = the car's right
        self.near(r["cam"], [0, 800, 220]); self.aims_at(r, [0, 0, 60])
        r = self.shot("orbit", {"radius": 8, "height": 1.6, "angle": 0, "rate": 45, "maxSweep": 180}, n=900)
        self.near(r["cam"], [800, 0, 220], 0)           # ends in front, and maxSweep holds it there

    def test_tripod_world_and_zoom_lock(self):
        # director position [x, y, z] m = Unreal (z, x, y) * 100
        r = self.shot("tripod", {"place": "world", "position": [40, 6, 300], "lookSmoothing": 0, "zoom": "lock", "frameHeight": 11,
                                 "zoomSmoothing": 0, "maxFov": 50, "minFov": 1})
        self.near(r["world"], [30000, 4000, 600]); self.aims_at(r, [0, 0, 60])
        dist = math.dist(r["cam"], [0, 0, 60]) / 100
        self.assertAlmostEqual(r["vfov"], math.degrees(2 * math.atan(5.5 / dist)), 3)

    def test_tripod_auto_is_planted_on_the_right(self):
        r = self.shot("tripod", {"lead": 45, "side": 7, "height": 1.1}, before=30, n=30)
        self.assertGreater(r["world"][0], r["car"][0]); self.near(r["world"][1:], [2700, 210], 0)

    def test_keyframe_straight_down(self):
        k = {"pos": [20, 80, 60], "look": [20, 0, 60]}
        r = self.shot("keyframe_path", {"space": "world", "keys": [k | {"t": 0}, k | {"t": 5}], "avoidOcclusion": False})
        self.near(r["world"], [6000, 2000, 8000]); self.near(r["f"], [0, 0, -1], 4)

    def test_keyframe_path_reaches_last_key(self):
        r = self.shot("keyframe_path", {"keys": [{"t": 0, "pos": [-4, 1, -7]}, {"t": 2, "pos": [3, 2, 9], "fov": 40}]})
        self.near(r["cam"], [900, 300, 260]); self.assertAlmostEqual(r["vfov"], 40, 4)

    def test_roll_direction(self):
        # AC: positive roll tilts the top of the camera to its left. Looking along +X, left is -Y.
        r = self.shot("drone_follow", {"offset": [0, 0, -8], "aimOffset": [0, 0, 0], "roll": 20})
        self.near(r["u"], [0, -math.sin(math.radians(20)), math.cos(math.radians(20))], 4)

    def test_blend_starts_at_game_camera_and_ends_on_shot(self):
        r = self.shot("drone_follow", {"offset": [0, 3, -8]}, n=1, transition="blend", blend_in=1)
        self.assertLess(math.dist(r["world"], [0, 0, 500]), 20)
        self.lua.run("drive(600,0)")
        self.near(json.loads(self.lua.run("return res()"))["cam"], [-800, 0, 360])

    def test_paused_replay_is_frozen(self):
        self.shot("drone_follow", {"offset": [0, 3, -8]})
        a = self.lua.run("for i=1,300 do D.update(0,1/60) end return res()")
        self.assertEqual(a, self.lua.run("for i=1,60 do D.update(0,1/60) end return res()"))

    def test_seek_is_not_speed(self):
        lua = Lua(SHARED); lua.run(HARNESS); lua.run("drive(5,0); T=T+100; drive(1,0)")
        self.assertEqual(json.loads(lua.run("return res and J.encode({s=C.cars[0].speedKmh})"))["s"], 0)

    def test_unsupported_is_refused(self):
        lua = Lua(SHARED); lua.run(HARNESS); lua.run("drive(1,0)")
        for raw, why in (({"shot_type": "f1_study"}, "unknown shot_type"), ({"shot_type": "orbit", "transition": "dip_black"}, "blend or cut"),
                         ({"shot_type": "orbit", "params": {"focus": "subject"}}, "depth of field"), ({"shot_type": "orbit", "params": {"car": 9}}, "car 9 not found"),
                         ({"shot_type": "orbit", "params": {"target": "wheel_fl"}}, "wheel targets"), ({"shot_type": "orbit", "params": {"nope": 1}}, "unknown orbit param")):
            self.assertIn(why, lua.run(f"local ok,e=pcall(shot,[==[{json.dumps(raw)}]==]) return tostring(ok)..' '..tostring(e)"))


class DirectorMod(unittest.TestCase):
    def test_commands_through_the_mailbox(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); d = Path(t.name); (d / "ipc").mkdir(); (d / "logs").mkdir()
        lua = Lua(SHARED); config(lua, d); self.addCleanup(lua.close)
        lua.run((ROOT / "tests/mock_ue.lua").read_text("utf-8")); lua.run((MODS / "ACCDirector/Scripts/main.lua").read_text("utf-8"))
        n = [0]

        def out():
            return [json.loads(f.read_text("utf-8")) for f in sorted((d / "ipc").glob("*-out-*.json"))]

        def call(cmd, params=None):
            sid = out()[0]["sid"]; n[0] += 1
            (d / f"ipc/{sid}-in-{n[0]:08d}.json").write_text(json.dumps({"id": f"c{n[0]}", "cmd": cmd, "params": params or {}}))
            lua.run("MOCK.run(3)")
            return next(m for m in out() if m.get("id") == f"c{n[0]}")

        lua.run("MOCK.run(200)")
        self.assertEqual(call("list_cars")["data"]["cars"][0]["driver"], "Car0")
        self.assertTrue(call("get_shot_defaults", {"shot_type": "orbit"})["ok"])
        self.assertTrue(call("set_camera_shot", {"shot_type": "orbit", "transition": "cut", "params": {"radius": 8, "height": 1.6, "angle": 90, "rate": 0}})["ok"])
        lua.run("MOCK.run(300)")
        x, y, z = map(float, lua.run("local l=MOCK.free.L return l.X..' '..l.Y..' '..l.Z").split())   # car at (1000,0,0) facing +Y
        for got, want in ((x, 200), (y, 0), (z, 220)):
            self.assertAlmostEqual(got, want, 0)
        self.assertTrue(call("update_shot_params", {"params": {"radius": 5}})["ok"])
        self.assertTrue(call("release_camera")["ok"])
        self.assertEqual(lua.run("return MOCK.free.L.X..','..MOCK.free.L.Z..','..MOCK.comp.FieldOfView"), "100,300,60")
        self.assertIn("unknown command", call("record_take")["error"])
        self.assertEqual([x for f in (d / "logs").iterdir() for x in f.read_text().splitlines() if "ERROR" in x], [])

    def test_only_the_newest_copy_runs(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); d = Path(t.name); (d / "ipc").mkdir(); (d / "logs").mkdir()
        lua = Lua(SHARED); config(lua, d); self.addCleanup(lua.close); src = (MODS / "ACCDirector/Scripts/main.lua").read_text("utf-8")
        lua.run((ROOT / "tests/mock_ue.lua").read_text("utf-8"))
        lua.run("VARS={}; ModRef={SetSharedVariable=function(_,k,v) VARS[k]=v end, GetSharedVariable=function(_,k) return VARS[k] end}")
        lua.run(src); lua.run("MOCK.run(100)"); first = lua.run("return VARS.ACCDirectorSession")
        count = lambda: len(list((d / "ipc").glob(f"{first}-out-*")))
        self.assertGreater(count(), 1); n = count()
        lua.run("MOCK.run(100)"); self.assertGreater(count(), n); n = count()                    # alone: goes on writing
        lua.run("VARS.ACCDirectorSession='another copy'; MOCK.run(300)"); self.assertLessEqual(count(), n + 1)
        self.assertTrue(any('"stopped"' in f.read_text() for f in (d / "logs").iterdir()))

    def test_not_ready_without_replay(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); d = Path(t.name); (d / "ipc").mkdir(); (d / "logs").mkdir()
        lua = Lua(SHARED); config(lua, d); self.addCleanup(lua.close)
        lua.run((ROOT / "tests/mock_ue.lua").read_text("utf-8")); lua.run("MOCK.total=0"); lua.run((MODS / "ACCDirector/Scripts/main.lua").read_text("utf-8"))
        sid = json.loads(next((d / "ipc").iterdir()).read_text())["sid"]
        (d / f"ipc/{sid}-in-00000001.json").write_text('{"id":"c1","cmd":"set_camera_shot","params":{"shot_type":"orbit"}}')
        lua.run("MOCK.run(200)")
        r = next(m for m in (json.loads(f.read_text()) for f in (d / "ipc").glob("*-out-*")) if m.get("id") == "c1")
        self.assertIn("not ready", r["error"]); self.assertEqual(lua.run("return MOCK.moved"), "0")


class ReplayRuns(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.d = Path(t.name); (self.d / "ipc").mkdir(); (self.d / "logs").mkdir()
        self.lua = Lua(SHARED); config(self.lua, self.d); self.addCleanup(self.lua.close); self.n = 0
        self.lua.run((ROOT / "tests/mock_ue.lua").read_text("utf-8")); self.lua.run("MOCK.speed=5000")
        self.lua.run((MODS / "ACCDirector/Scripts/main.lua").read_text("utf-8")); self.lua.run("MOCK.run(10)")

    def out(self):
        return [json.loads(f.read_text("utf-8")) for f in sorted((self.d / "ipc").glob("*-out-*.json"))]

    def call(self, cmd, **params):
        self.n += 1
        (self.d / f"ipc/{self.out()[0]['sid']}-in-{self.n:08d}.json").write_text(json.dumps({"id": f"c{self.n}", "cmd": cmd, "params": params}))
        self.lua.run("MOCK.run(1)")
        return next(m for m in self.out() if m.get("id") == f"c{self.n}")

    def shot(self, **kw):
        return self.call("shot_run", **({"id": "s1", "shot_type": "drone_follow", "car": 0, "t0": 20, "t1": 21, "fps": 60, "live": True, "settle": 40, "desktop": 3,
                                         "params": {"offset": [2, 3, -8], "aimOffset": [0, 0, 4], "heading": "travel"}} | kw))

    def done(self):
        return [m["data"] for m in self.out() if m.get("kind") == "shot_done"]

    def test_info_seek_pause(self):
        self.assertEqual(self.call("replay_info")["data"]["length_s"], 120)
        self.assertTrue(self.call("replay_seek", t=33)["ok"]); self.lua.run("MOCK.run(5)")
        self.assertEqual(self.lua.run("return MOCK.rt..tostring(MOCK.paused)"), "33true")
        self.assertTrue(self.call("pause", paused=False)["ok"]); self.assertEqual(self.lua.run("return tostring(MOCK.paused)"), "false")
        self.assertIn("0 to 120", self.call("replay_seek", t=500)["error"])

    def test_frame_locked_is_refused(self):                # ACC jumps to whole seconds only (measured in game)
        r = self.shot(live=False); self.assertEqual(r["data"], {"running": "s1", "ignored": ["desktop"]})
        self.assertIn("whole seconds", self.done()[0]["error"])

    def test_live_follows_the_car(self):
        self.shot(); self.lua.run("MOCK.run(260)"); (d,) = self.done(); self.assertNotIn("error", d)
        for k, T, x, y, z, *_, fov in d["timeline"]:       # director x = Unreal Y: 50 m/s, 8 m behind; right of +Y is -X
            self.assertAlmostEqual(x, 50 * T - 8, delta=0.9)                      # the time label is good to one frame
            self.assertAlmostEqual(z, 10 - 2, 2); self.assertAlmostEqual(y, 3.6, 2)
        rep = d["report"]
        self.assertAlmostEqual(rep["car_moved_m"], 50, delta=1); self.assertEqual(rep["seek_worst_ms"], 0)
        self.assertEqual({rep[g] for g in ("CLIPCHECK", "CAMCHECK", "EYECHECK", "FLYCHECK")}, {"NOT TESTED"})

    def test_camera_is_placed_for_the_frame_being_drawn(self):
        # the car moves after the mods ran: camera and car must still match in the drawn picture
        self.shot(); self.lua.run("MOCK.run(150)")
        self.assertAlmostEqual(float(self.lua.run("return tostring(MOCK.all.CarAvatar[1].L.Y - MOCK.free.L.Y)")), 800, delta=1)

    def test_the_game_cannot_drag_the_camera(self):
        # why the first ACC video shook: ACC moved the point the camera hangs on, after we had placed the camera
        self.shot(); self.lua.run("MOCK.drag=60; MOCK.run(150)")
        self.assertAlmostEqual(float(self.lua.run("return tostring(MOCK.free.L.X)")), 1000 - 200, delta=1); self.assertEqual(self.lua.run("return tostring(MOCK.absolute)"), "true")
        self.lua.run("MOCK.drag=0"); self.call("release_camera"); self.assertEqual(self.lua.run("return tostring(MOCK.absolute)"), "false")      # given back to the game

    def test_needs_the_free_camera(self):
        self.lua.run("MOCK.f7=false; MOCK.run(3)"); self.assertIn("press F7", self.shot()["error"])
        self.lua.run("MOCK.f7=true; MOCK.run(130)"); r = self.shot(); self.assertTrue(r["ok"], r)

    def test_live_plays_at_real_time(self):
        self.shot(live=True, preroll=1.5, settle=30); self.lua.run("MOCK.run(220)"); (d,) = self.done()
        self.assertNotIn("error", d); t = d["timeline"]
        self.assertIn(len(t), (60, 61, 62)); self.assertEqual(t[0][0], 0)
        for a, b in zip(t, t[1:]):
            self.assertAlmostEqual(b[1] - a[1], 1 / 60, 4); self.assertAlmostEqual(b[2] - a[2], 50 / 60, 2)
        self.assertEqual(len([m for m in self.out() if m.get("kind") == "live_tick"]), 5)
        self.assertEqual(self.lua.run("return tostring(MOCK.paused)"), "true")

    def test_replay_clock_keyframes(self):
        k = [{"t": 20, "pos": [0, 5, 0], "look": [0, 0, 50]}, {"t": 21, "pos": [10, 5, 0], "look": [0, 0, 50]}]
        self.shot(shot_type="keyframe_path", params={"space": "world", "clock": "replay", "interp": "linear", "ease": "linear", "keys": k})
        self.lua.run("MOCK.run(400)"); t = self.done()[0]["timeline"]
        for r in t[::20]: self.assertAlmostEqual(r[2], min(10, 10 * (r[1] - 20)), 3)

    def test_failures_are_reported(self):
        self.lua.run("MOCK.seekError=1"); self.shot(); self.lua.run("MOCK.run(200)")
        self.assertIn("did not land", self.done()[0]["error"])
        self.lua.run("MOCK.seekError=0; MOCK.stuck=true"); self.shot(live=True); self.lua.run("MOCK.run(300)")
        self.assertIn("stopped playing", self.done()[1]["error"])

    def test_interrupts(self):
        self.shot(); self.lua.run("MOCK.run(60)")
        self.assertIn("is running", self.call("set_camera_shot", shot_type="orbit")["error"]); self.assertIn("is running", self.shot()["error"])
        self.assertTrue(self.call("replay_stop")["ok"]); self.assertEqual(self.done()[0]["error"], "stopped")
        self.shot(); self.lua.run("MOCK.run(60)"); self.assertTrue(self.call("release_camera")["ok"])
        self.assertEqual(self.done()[1]["error"], "camera released"); self.assertEqual(self.lua.run("return MOCK.free.L.X..','..MOCK.free.L.Z"), "100,300")
        self.shot(); self.lua.run("MOCK.run(60); MOCK.comp.IsValid=function() return false end; MOCK.run(3)")
        self.assertEqual(self.done()[2]["error"], "the replay was closed")

    def test_bad_requests(self):
        for kw, why in (({"t1": 19}, "after t0"), ({"t1": 999}, "0 to 120"), ({"marker": True}, "marker is not"), ({"still_path": "x"}, "still_path is not"),
                        ({"car": 7}, "car 7 not found"), ({"fps": 0}, "fps must")):
            self.assertIn(why, self.shot(**kw)["error"])
        self.assertEqual(self.done(), []); self.assertTrue(self.shot()["ok"])


if __name__ == "__main__":
    unittest.main()
