"""The corner lesson template and its tools, on made-up data (no game, no replay, no network)."""
import json, os, re, shutil, struct, subprocess, sys
import numpy as np, pytest
HOME = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); T = os.path.join(HOME, "templates", "corner_lesson", "_files", "scripts")
def py(code, cwd, **env):
    e = dict(os.environ, ACD_HOME=HOME, PYTHONPATH=T, PYTHONIOENCODING="utf8", ACD_CONFIG=str(cwd / "none.ini")); e.update({k: str(v) for k, v in env.items()})
    return subprocess.run([sys.executable, "-c", code], cwd=cwd, env=e, capture_output=True, text=True, encoding="utf8")
def tool(name, *a, cwd=None): return subprocess.run([sys.executable, os.path.join(HOME, "pipeline", "tools", name), *a], cwd=cwd, capture_output=True, text=True, encoding="utf8", env=dict(os.environ, PYTHONIOENCODING="utf8"))
def header(track="made_up_ring", layout="gp"):
    s = lambda x: struct.pack("<I", len(x)) + x.encode(); return struct.pack("<Id", 16, 30.0) + s("") + s(track) + s(layout) + struct.pack("<II", 2, 1000) + b"\0" * 900

@pytest.mark.parametrize("a,b", [("0,8 giây", "không phẩy tám giây"), ("164 km/h", "một trăm sáu mươi bốn ki lô mét trên giờ"), ("15 mét", "mười lăm mét"), ("21 m", "hai mươi mốt mét"), ("105", "một trăm lẻ năm"), ("90%", "chín mươi phần trăm"), ("1005", "một nghìn không trăm lẻ năm")])
def test_spell(a, b, tmp_path):
    r = py(f"import spell; print(spell.say({a!r}))", tmp_path); assert r.stdout.strip() == b, r.stderr

def test_captions_are_word_for_word(tmp_path):
    d = tmp_path / "docs"; d.mkdir(); line = "Lượt nhanh nhất vào cua chậm hơn một chút, nên xe xoay xong sớm, và lên ga sớm hơn mười mét ở lối ra."
    (d / "script.txt").write_text(f"01. Mở đầu\nAnh em nhìn thử chiếc này nhé.\n[ không đọc ]\n02. Kết\n{line}\n", encoding="utf8")
    r = py("import words, json; print(json.dumps([words.SC, words.CH]))", tmp_path); assert not r.returncode, r.stderr
    sc, ch = json.loads(r.stdout.strip().splitlines()[-1]); assert sc["2"] == line and "đọc" not in sc["1"]
    for k in sc: assert " ".join(ch[k]).replace("|", " ").split() == sc[k].split()
    assert all(len(x) <= 38 for k in ch for c in ch[k] for x in c.split("|"))

def test_new_project_reads_track_from_replay(tmp_path):
    p = tmp_path / "my race.acreplay"; p.write_bytes(header()); out = tmp_path / "my videos"
    r = tool("new_project.py", "Test 1", "--replay", str(p), "--title", "Vào chậm, ra nhanh", "--dir", str(out)); assert not r.returncode, r.stderr
    f = out / "test_1" / "_files"; ini = (f / "project.ini").read_text(encoding="utf8")
    assert "track = made_up_ring" in ini and "layout = gp" in ini and "title = Vào chậm, ra nhanh" in ini and "template = corner_lesson" in ini
    assert (f / "scripts" / "timeline.py").is_file() and not list(f.rglob("__pycache__"))
    assert tool("new_project.py", "Test 1", "--replay", str(p), "--dir", str(out)).returncode          # never writes over a project
    r = tool("run_pipeline.py", str(out / "test_1"), "nonsense"); assert r.returncode and "unknown stage" in r.stderr

def test_new_project_needs_a_real_replay(tmp_path):
    r = tool("new_project.py", "x", "--replay", str(tmp_path / "none.acreplay"), "--dir", str(tmp_path)); assert r.returncode and "replay not found" in r.stderr

def test_camera_gate_counts_only_the_used_parts(tmp_path):
    src = open(os.path.join(T, "edit.py"), encoding="utf8").read(); m = re.search(r"def blocked\(.*?\n    return out\n", src, re.S); assert m
    class plan: S = {"a": {}, "air": {"scene": True}}
    g = dict(plan=plan, T0={"a": 100.0, "air": 100.0}, PIECES={"c1": [(1.0, 3.0)], "c2": [(1.0, 3.0)]}, RAW={"c1": "a", "c2": "air"}); exec(m[0], g); b = g["blocked"]
    assert not b("a", dict(cam_spans=[[104.0, 105.0]])) and b("a", dict(cam_spans=[[102.0, 105.0]])) and b("a", dict(fly_spans=[[101.5, 101.6]]))
    assert not b("air", dict(cam_spans=[[102.0, 105.0]])) and b("air", dict(eye_spans=[[102.0, 105.0]]))

def test_record_finds_a_letterboxed_picture(tmp_path):
    src = open(os.path.join(T, "record.py"), encoding="utf8").read(); g = dict(np=np, os=os, subprocess=subprocess); exec(re.search(r"def geometry\(.*?(?=def bits)", src, re.S)[0], g)
    for name, w, h, x, y in (("wide", 2560, 1440, 0, 80), ("full", 2560, 1600, 0, 0), ("box", 2304, 1440, 128, 80)):
        f = str(tmp_path / f"{name}.mkv"); subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=gray:s={w}x{h}:r=10:d=2,pad=2560:1600:{x}:{y}:black", "-c:v", "libx264", "-preset", "ultrafast", f], check=True)
        assert g["geometry"](f) == (x, y, w, h)

def test_setup_dry_run_changes_nothing():
    before = {p: os.path.exists(os.path.join(HOME, p)) for p in ("acd_config.ini", ".env", "setup_backup", ".venv-voice")}
    r = tool("setup.py", "--dry-run", "config", "fonts"); assert not r.returncode, r.stderr
    assert before == {p: os.path.exists(os.path.join(HOME, p)) for p in before}

def test_nothing_private_in_the_template():
    bad = re.compile(r"C:[\\/]+Users[\\/]+\w|FISH_KEY\s*=\s*\w|Bearer [A-Za-z0-9]{12}|[a-f0-9]{32}")
    for d, _, F in os.walk(os.path.join(HOME, "templates")):
        for f in F:
            if f.endswith((".py", ".md", ".ini", ".txt")): s = open(os.path.join(d, f), encoding="utf8").read(); assert not bad.search(s), (f, bad.search(s)[0])

def lesson_project(d):
    """a made-up track (oval with two hairpins) and two made-up passes, as the scripts see them"""
    (d / "data").mkdir(); (d / "raw").mkdir(); n = 1200; R, ST = 45., 300.; LEN = 2 * ST + 2 * np.pi * R; s = np.arange(n) * LEN / n; p = np.zeros((n, 3))
    for i, x in enumerate(s):
        if x < ST: p[i] = (x, 5, 0)
        elif x < ST + np.pi * R: a = (x - ST) / R; p[i] = (ST + R * np.sin(a), 5, R - R * np.cos(a))
        elif x < 2 * ST + np.pi * R: p[i] = (ST - (x - ST - np.pi * R), 5, 2 * R)
        else: a = (x - 2 * ST - np.pi * R) / R; p[i] = (-R * np.sin(a), 5, R + R * np.cos(a))
    return p, s, LEN

def test_locked_view_fits_any_corner(tmp_path):
    """the camera from above keeps the whole corner between the cards and the captions, whichever way the corner points"""
    p, s, LEN = lesson_project(tmp_path); np.savez(tmp_path / "t.npz", p=p, s=s)
    code = '''
import sys, types, json, numpy as np
z = np.load("t.npz"); a = float(sys.argv[1]) if len(sys.argv) > 1 else ANG
c, k = np.cos(a), np.sin(a); P = z["p"].copy(); P[:, [0, 2]] = P[:, [0, 2]] @ np.array([[c, k], [-k, c]]); S = z["s"]
L = types.ModuleType("line"); L.POS = P; L.S = S; L.LEN = LENGTH; F = np.roll(P, -1, 0) - np.roll(P, 1, 0); F /= np.linalg.norm(F, axis=1)[:, None]; L.FW = F; L.RT = np.stack([-F[:, 2], 0 * F[:, 0], F[:, 0]], 1); L.SL = L.SR = np.full(len(S), 6.); sys.modules["line"] = L
f = types.ModuleType("facts"); f.CORNER = dict(brake=240., turn=290., apex=365., exit=430.); f.A = 180.; f.Z = 700.; sys.modules["facts"] = f
import mapview as M; q = M.out(M.MAP, M.edges()); print(json.dumps([q.min(0).tolist(), q.max(0).tolist(), M.PXM, M.HEIGHT]))'''
    for ang in (0., .7, 2.1, 4.):
        r = py(code.replace("ANG", str(ang)).replace("LENGTH", str(LEN)), tmp_path); assert not r.returncode, r.stderr
        lo, hi, pxm, h = json.loads(r.stdout.strip().splitlines()[-1]); assert 40 <= lo[0] and hi[0] <= 1040 and 495 <= lo[1] and hi[1] <= 1140, (ang, lo, hi); assert pxm > 4 and hi[1] - lo[1] > 300

def test_guides_and_template_keep_the_held_shot_rule():
    g = open(os.path.join(HOME, "docs", "CAMERA_GUIDE.md"), encoding="utf8").read(); assert "One idea is one held shot" in g and "2 to 5 seconds" not in g
    t = open(os.path.join(T, "timeline.py"), encoding="utf8").read(); assert t.count('("c') <= 13 and "DUO" in t
    p = open(os.path.join(T, "plan.py"), encoding="utf8").read(); assert "def map_cam" in p and "def glide_cam" in p

@pytest.mark.skipif(sys.platform != "win32", reason="Windows setup")
def test_setup_and_undo_on_a_made_up_pc(tmp_path):
    """setup app + obs, then --undo: the old camera app is back byte for byte, the OBS profile is gone, the user's own OBS profile was never touched"""
    import shutil
    ig = shutil.ignore_patterns("__pycache__", "jobs"); home = tmp_path / "my checkout"
    for d in ("pipeline", "lua"): shutil.copytree(os.path.join(HOME, d), home / d, ignore=ig)
    ac = tmp_path / "game"; app = ac / "apps" / "lua" / "ai_director"; app.mkdir(parents=True); (ac / "acs.exe").write_bytes(b""); (app / "old.lua").write_text("mine")
    roam = tmp_path / "Roaming"; own = roam / "obs-studio" / "basic" / "profiles" / "Mine"; own.mkdir(parents=True); (own / "basic.ini").write_text("keep"); prof = own.parent / "AI_Director"
    env = dict(os.environ, APPDATA=str(roam), LOCALAPPDATA=str(tmp_path / "Local"), ACD_AC_ROOT=str(ac), ACD_CONFIG=str(home / "acd_config.ini"), PYTHONIOENCODING="utf8")
    run = lambda *a: subprocess.run([sys.executable, str(home / "pipeline" / "tools" / "setup.py"), *a], capture_output=True, text=True, encoding="utf8", env=env)
    r = run("app", "obs")
    if "is running" in r.stdout: pytest.skip("AC or OBS is open")
    assert not r.returncode, r.stdout + r.stderr
    assert (app / "ai_director.lua").exists() or any(app.glob("*.lua")) and not (app / "old.lua").exists(); assert (prof / "basic.ini").is_file() and str(home).replace("\\", "/") in (prof / "basic.ini").read_text(encoding="utf8")
    assert "same version" in run("app").stdout and "there already" in run("obs").stdout                 # a second run changes nothing
    r = run("--undo"); assert not r.returncode, r.stdout + r.stderr
    assert (app / "old.lua").read_text() == "mine" and len(list(app.iterdir())) == 1 and not prof.exists() and (own / "basic.ini").read_text() == "keep"

def test_delta_is_the_default_graphic():
    o = open(os.path.join(T, "overlays.py"), encoding="utf8").read(); assert "c08=o_delta" in o and 'delta_bar(cv, t, C("c08")' in o
    assert "delta bar" in open(os.path.join(T, "timeline.py"), encoding="utf8").read()

def review_project(d, cuts):
    s = d / "_files" / "scripts"; s.mkdir(parents=True); (d / "_files" / "seg").mkdir()
    (s / "edit.py").write_text(f"SHOTS = {cuts!r}\nVO = {{1: 0.1, 2: 4.0}}\nRAW = {{k: 't_' + k for k, a, b in SHOTS}}\nPIECES = {{k: [(1.0, 1.0 + b - a)] for k, a, b in SHOTS}}\n")
    (s / "plan.py").write_text("S = {'t_a': dict(car=1, t0=10., shot_type='orbit', params=dict(radius=5, height=2)), 't_b': dict(car=2, t0=50., shot_type='keyframe_path', params=dict(keys=[dict(t=0, pos=[0, 90, 0], look=[0, 0, 0], fov=50)])), 't_c': dict(car=2, t0=54., shot_type='tripod', params={})}\n")
    (s / "caps.py").write_text("CAPS = [(0.2, 3.5, 'one|two'), (4.1, 7.0, 'three')]\n")
    for k, a, b in cuts: subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=s=108x192:r=10:d={b - a}", "-c:v", "libx264", "-preset", "ultrafast", str(d / "_files" / "seg" / f"{k}.mkv")], check=True)

def test_shot_review_blocks_until_a_fresh_pass(tmp_path):
    """no review = blocked; a failed section is asked again alone; a changed picture asks again; three failed rounds are needed to accept"""
    review_project(tmp_path, [("a", 0.0, 3.9), ("b", 3.9, 6.0), ("c", 6.0, 8.0)]); R = lambda *a: tool("shot_review.py", str(tmp_path), *a); D = tmp_path / "_files" / "qc" / "review" / "final"
    checks = ("place", "words", "cuts", "pace", "big_picture", "graphics")
    def verdict(sec, bad=(), **kw):
        key = re.search(r'"key": "([0-9a-f]{16})"', (D / "pack.md").read_text(encoding="utf8"))[1]
        (D / "verdict.json").write_text(json.dumps(dict(key=key, by="sub-agent", story="a story", overall=dict(followable=not bad, why=""), sections={n: dict(teaches="shows a made-up car", checks={c: "fail" if n in bad and c == "pace" else "pass" for c in checks}, fails=[dict(check="pace", clip="c", time="6", reason="lost", fix="hold")] if n in bad else [], verdict="fail" if n in bad else "pass") for n in sec}, **kw)), encoding="utf8")
    assert R("status", "final").returncode == 1 and "not reviewed" in R("check", "final").stdout
    r = R("pack", "final"); assert not r.returncode, r.stderr
    t = (D / "pack.md").read_text(encoding="utf8"); assert "one two" in t and "another car" in t and (D / "sheet_01a.jpg").exists() and (D / "sheet_02a.jpg").exists()
    verdict(["1"]); assert "incomplete" in R("check", "final").stdout                                    # a section was not judged
    verdict(["1", "2"], bad=["2"]); r = R("check", "final"); assert r.returncode == 1 and "FAIL in sections 2" in r.stdout and "hold" in r.stdout
    assert R("accept", "final", "--reason", "tired").returncode                                           # not after one round
    assert "make a new pack" in R("check", "final").stdout or R("check", "final").returncode == 1
    R("pack", "final"); assert "Judge these sections: 2." in (D / "pack.md").read_text(encoding="utf8") and not (D / "sheet_01a.jpg").exists()
    verdict(["2"]); r = R("check", "final"); assert not r.returncode and "PASS" in r.stdout and not R("status", "final").returncode
    f = tmp_path / "_files" / "seg" / "a.mkv"; subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=108x192:r=10:d=2", "-c:v", "libx264", "-preset", "ultrafast", str(f)], check=True); r = R("status", "final"); assert r.returncode == 1 and "sections 1 have no passing" in r.stdout
    r = R("pack", "plan"); assert not r.returncode and "circles the car" in (D.parent / "plan" / "pack.md").read_text(encoding="utf8")

def test_delivery_asks_for_the_shot_review():
    s = open(os.path.join(T, "deliver2.py"), encoding="utf8").read(); assert s.index("shot_review.py") < s.index("final_tmp") and "sys.exit" in s[s.index("shot_review.py"):s.index("seg/list.txt")]


def test_same_pictures_in_a_new_file_keep_their_review(tmp_path):
    if not shutil.which("ffmpeg"): pytest.skip("needs ffmpeg")
    sys.path.insert(0, os.path.join(HOME, "pipeline", "tools")); import shot_review as R
    f = [str(tmp_path / x) for x in ("a.mkv", "b.mkv", "c.mkv")]
    for p, c in zip(f, ("red", "red", "blue")): subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=c={c}:s=64x64:d=0.2", "-c:v", "libx264", p], check=True)
    assert open(f[0], "rb").read() != open(f[1], "rb").read()       # the file id differs
    assert R.filehash(f[0]) == R.filehash(f[1]) != R.filehash(f[2])
