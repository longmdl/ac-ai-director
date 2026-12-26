import importlib, os

def test_env_overrides(monkeypatch, tmp_path):
    monkeypatch.setenv("ACD_AC_ROOT", str(tmp_path / "ac"))
    monkeypatch.chdir(tmp_path)
    (tmp_path / "project.ini").write_text("[project]\nreplay = x.acreplay\ntrack = monza\nlayout = gp\n", encoding="utf8")
    import acd_core; importlib.reload(acd_core)
    assert acd_core.AC_ROOT == str(tmp_path / "ac")
    assert acd_core.fast_lane().endswith(os.path.join("monza", "gp", "ai", "fast_lane.ai"))
    assert acd_core.replay_path() == os.path.join(acd_core.AC_DOCS, "replay", "x.acreplay")

def test_absolute_replay(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path); p = str(tmp_path / "r.acreplay")
    (tmp_path / "project.ini").write_text(f"[project]\nreplay = {p}\n", encoding="utf8")
    import acd_core; importlib.reload(acd_core)
    assert acd_core.replay_path() == p
