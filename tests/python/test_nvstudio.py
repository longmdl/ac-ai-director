"""NV Studio installer and the per-project look, with a made-up zip and a made-up game folder: nothing of the real ones is touched."""
import importlib, io, json, os, subprocess, sys, zipfile
import pytest
HOME = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path[:0] = [os.path.join(HOME, "pipeline", "tools"), os.path.join(HOME, "pipeline")]
import look as LOOK, nvstudio as NV
P = "system/cfg/ppfilters/"
GOOD = {"apps/lua/NVPhotoStudio/manifest.ini": "a", "apps/lua/NVPhotoStudio/app.lua": "x", "apps/lua/NVPhotoStudio/framegen/OptiScaler.ini": "f", "apps/lua/NVPhotoStudio/framegen/OptiScaler.dll": "d", "apps/lua/NVPhotoStudio/tool.exe": "e",
    "extension/lua/chaser-camera/NVcam/manifest.ini": "c", "extension/lua/chaser-camera/NVcam/settings.ini": "s", "extension/textures/color_grading/NVPHOTOREALISM/Warm.cube": "w", P + "NVPHOTOREALISM.ini": "new", P + "purelcs_scripts/NVPHOTOREALISM.lua": "l",
    P + "purelcs_scripts/NVPHOTOREALISM_ui/u.lua": "u", "dwrite.dll": "bad", "README.txt": "r"}
def mk(path, files):
    with zipfile.ZipFile(path, "w") as z:
        for n, t in files.items(): z.writestr(n, t)
    return str(path)
@pytest.fixture
def pc(tmp_path, monkeypatch):
    ac = tmp_path / "ac"; (ac / "system/cfg/ppfilters").mkdir(parents=True); (ac / "acs.exe").write_text(""); (ac / "apps/lua").mkdir(parents=True)
    import setup as S
    monkeypatch.setattr(S.C, "AC_ROOT", str(ac)); monkeypatch.setattr(S, "BK", str(tmp_path / "bk")); monkeypatch.setattr(S, "STATE", str(tmp_path / "bk/state.json")); monkeypatch.setattr(S, "HOME", str(tmp_path)); monkeypatch.setattr(S, "running", lambda e: False)
    return S, ac, tmp_path
def tree(d): return {os.path.relpath(os.path.join(a, f), d).replace("\\", "/"): open(os.path.join(a, f)).read() for a, _, F in os.walk(d) for f in F}
@pytest.mark.parametrize("wrap", ["", "NVSTUDIO1.1/"])
def test_install_and_undo(pc, wrap):
    S, ac, t = pc; (ac / P / "NVPHOTOREALISM.ini").write_text("mine"); (ac / P / "other.ini").write_text("o"); before = tree(ac); z = mk(t / "n.zip", {wrap + k: v for k, v in GOOD.items()})
    S.Setup(True, z).nvstudio(); assert tree(ac) == before                                    # --dry-run
    S.Setup(False, z).nvstudio(); now = tree(ac)
    assert now[P + "NVPHOTOREALISM.ini"] == "new" and now["extension/lua/chaser-camera/NVcam/settings.ini"] == "s" and all(NV.installed(str(ac)).values())
    assert not [k for k in now if "framegen" in k or k.endswith((".dll",)) or k == "README.txt" or k.endswith("tool.exe")]
    S.Setup(False, z).nvstudio(); assert tree(ac) == now                                      # again: nothing to do
    z2 = mk(t / "n2.zip", dict(GOOD, **{P + "NVPHOTOREALISM.ini": "newer"})); S.Setup(False, z2).nvstudio(); assert tree(ac)[P + "NVPHOTOREALISM.ini"] == "newer"
    S.Setup(False).undo("nvstudio"); assert tree(ac) == before; assert not (ac / "apps/lua/NVPhotoStudio").exists() and (ac / "apps/lua").is_dir()
def test_interrupted_install_can_be_undone(pc, monkeypatch):
    S, ac, t = pc; (ac / "apps/lua/NVPhotoStudio").mkdir(); (ac / "apps/lua/NVPhotoStudio/app.lua").write_text("old"); before = tree(ac); z = mk(t / "n.zip", GOOD); n = [0]; keep = S.save
    def boom(st):
        keep(st); n[0] += 1
        if n[0] == 4: raise PermissionError()
    monkeypatch.setattr(S, "save", boom)
    with pytest.raises(S.Stop): S.Setup(False, z).nvstudio()
    monkeypatch.setattr(S, "save", keep); S.Setup(False).undo("nvstudio"); assert tree(ac) == before
@pytest.mark.parametrize("bad", ["../evil.lua", "apps/lua/NVPhotoStudio/../../x.lua", "/abs.lua", "C:/x.lua", "apps\\lua\\NVPhotoStudio\\..\\..\\..\\x.lua", "apps/lua/NVPhotoStudio/a:stream", "apps/lua/NVPhotoStudio/ ./x"])
def test_refuses_unsafe_paths(pc, bad):
    S, ac, t = pc; b = tree(ac)
    with pytest.raises(S.Stop): S.Setup(False, mk(t / "n.zip", dict(GOOD, **{bad: "x"}))).nvstudio()
    assert tree(ac) == b and not (t / "evil.lua").exists()
def test_refuses_other_files(pc):
    S, ac, t = pc; no_filter = {k: v for k, v in GOOD.items() if not k.endswith("REALISM.ini")}
    for z in (mk(t / "a.zip", {"readme.txt": "x"}), mk(t / "b.zip", no_filter), str(t / "missing.zip")):
        with pytest.raises(S.Stop): S.Setup(False, z).nvstudio()
    (t / "c.zip").write_text("no zip")
    with pytest.raises(S.Stop): S.Setup(False, str(t / "c.zip")).nvstudio()
    with pytest.raises(S.Stop, match="patreon"): S.Setup(False).nvstudio()
def test_not_while_the_game_runs(pc, monkeypatch):
    S, ac, t = pc; b = tree(ac); monkeypatch.setattr(S, "running", lambda e: True)
    with pytest.raises(S.Stop, match="running"): S.Setup(False, mk(t / "n.zip", GOOD)).nvstudio()
    assert tree(ac) == b
INI = b"[SATURATION]\r\nFILTER=keep\r\n[POST_PROCESS]\r\nENABLED=1\r\n; note\r\nFILTER=my filter\r\n__X=1\r\n[VIDEO]\r\nWIDTH=2560\r\nFILTER=no\r\n"
def test_look_changes_one_line_and_comes_back(tmp_path):
    p = tmp_path / "video.ini"; p.write_bytes(INI); assert LOOK.current(p) == "my filter"
    assert LOOK.switch(str(p), NV.FILTER) == "my filter" and p.read_bytes() == INI.replace(b"my filter", b"NVPHOTOREALISM"); LOOK.switch(str(p), "my filter"); assert p.read_bytes() == INI
    for x in ("a\nb", "", "../x", "a;b"):
        with pytest.raises(ValueError): LOOK.switch(str(p), x)
    p.write_bytes(b"[VIDEO]\r\nFILTER=no\r\n"); assert LOOK.current(p) is None and LOOK.current(tmp_path / "none") is None
def session(tmp_path, body, look="NVPHOTOREALISM"):
    docs, ac, f = tmp_path / "docs", tmp_path / "ac", tmp_path / "p/_files"; [d.mkdir(parents=True, exist_ok=True) for d in (docs / "cfg", ac / P, f)]; v = docs / "cfg/video.ini"
    if not v.exists(): v.write_bytes(INI)
    (f / "project.ini").write_text(f"[project]\nreplay = r.acreplay\nlook = {look}\n", encoding="utf8"); T = os.path.join(HOME, "pipeline", "tools", "session.py")
    code = f"import sys; sys.argv = ['s', 'status', {str(tmp_path / 'p')!r}]; src = open({T!r}, encoding='utf8').read().split('if o.what ==')[0]; __file__ = {T!r}; exec(src); pid = lambda e: 0\n{body}"
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf8", env=dict(os.environ, ACD_AC_DOCS=str(docs), ACD_AC_ROOT=str(ac), PYTHONIOENCODING="utf8", PYTHONDONTWRITEBYTECODE="1")); assert not r.returncode, r.stderr
    return v, ac, r.stdout
def test_session_look(tmp_path):
    v, ac, out = session(tmp_path, "s = {}; look_on(s); assert not s"); assert v.read_bytes() == INI and "not installed" in out       # without NV Studio: own filter, no error
    (ac / P / "NVPHOTOREALISM.ini").write_text(""); v, _, _ = session(tmp_path, "s = {}; look_on(s); assert load() == s"); assert LOOK.current(v) == "NVPHOTOREALISM"
    session(tmp_path, "look_off(load())"); assert v.read_bytes() == INI
    session(tmp_path, "s = {}; look_on(s)", look=""); assert v.read_bytes() == INI
    LOOK.switch(str(v), "third"); _, _, out = session(tmp_path, "look_off(dict(look=['my filter', 'NVPHOTOREALISM']))"); assert LOOK.current(v) == "third" and "left as it is" in out
def test_repo_holds_nothing_of_nv_studio():
    r = subprocess.run(["git", "-C", HOME, "ls-files"], capture_output=True, text=True)
    if r.returncode or not r.stdout: pytest.skip("not a git checkout")
    assert not [f for f in r.stdout.splitlines() if any(x in f.lower() for x in ("nvphoto", "nvcam", ".cube", "optiscaler", "nvstudio1"))]
