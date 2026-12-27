"""The corner lesson template and its tools, on made-up data (no game, no replay, no network)."""
import json, os, re, struct, subprocess, sys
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
