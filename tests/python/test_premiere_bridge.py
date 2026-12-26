"""Offline tests: no Premiere, no Fish call."""
import importlib, os, sys, threading, time, pytest
HOME = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(HOME, "pipeline", "premiere_panel"))
win = pytest.mark.skipif(os.name != "nt", reason="premiere_ctl is Windows only")

def test_fish_key_env_wins_then_dotenv(monkeypatch, tmp_path):
    import acd_core
    for n in ("FISH_API_KEY", "FISH_KEY"): monkeypatch.delenv(n, raising=False)
    monkeypatch.setattr(acd_core, "HOME", str(tmp_path))
    with pytest.raises(SystemExit): acd_core.fish_key()
    (tmp_path / ".env").write_text("# note\nFISH_KEY='from-file'\n", encoding="utf8")
    assert acd_core.fish_key() == "from-file"
    monkeypatch.setenv("FISH_KEY", "from-env"); assert acd_core.fish_key() == "from-env"

@pytest.fixture
def ctl(monkeypatch, tmp_path):
    import premiere_ctl as c
    monkeypatch.setattr(c, "JOBS", str(tmp_path)); monkeypatch.setattr(c, "LOCK", str(tmp_path / "_watcher.lock"))
    return c

@win
def test_job_result_and_old_result_kept(ctl, tmp_path, monkeypatch):
    monkeypatch.setattr(ctl, "pids", lambda: [1]); (tmp_path / "a.jsx.out").write_text("old")
    def bridge():
        while not (tmp_path / "a.jsx").exists(): time.sleep(.02)
        ctl.retry(os.replace, tmp_path / "a.jsx", tmp_path / "a.jsx.running")
        (tmp_path / "a.jsx.out").write_text("new"); ctl.retry(os.replace, tmp_path / "a.jsx.running", tmp_path / "a.done")
    threading.Thread(target=bridge).start()
    assert ctl.job("a", 10, code="1") == "new"
    assert [p.read_text() for p in (tmp_path / "old_results").iterdir()] == ["old"]

@win
def test_unanswered_job_is_taken_back(ctl, tmp_path, monkeypatch):
    monkeypatch.setattr(ctl, "pids", lambda: [1]); assert ctl.job("b", 1, code="1") is None; assert ctl.queued() == []

@win
def test_does_not_start_with_old_jobs_waiting(ctl, tmp_path, monkeypatch):
    monkeypatch.setattr(ctl, "pids", lambda: []); (tmp_path / "old.jsx").write_text("1")
    monkeypatch.setattr(ctl.subprocess, "run", lambda *a, **k: pytest.fail("Premiere must not be started"))
    assert ctl.ensure(False) == (4, None)

@win
def test_close_refuses_unsaved_or_several(ctl, monkeypatch):
    monkeypatch.setattr(ctl, "pids", lambda: [1]); monkeypatch.setattr(ctl.U, "PostMessageW", lambda *a: pytest.fail("must not close"))
    monkeypatch.setattr(ctl, "windows", lambda: [(1, "Premiere Pro", "Adobe Premiere Pro 2024 - C:\\x.prproj *", True)])
    monkeypatch.setattr(ctl, "projects", lambda t: ["C:\\x.prproj"]); assert ctl.cmd_close(None) == 4
    monkeypatch.setattr(ctl, "projects", lambda t: ["a", "b"]); assert ctl.cmd_close(None) == 4

@win
def test_dialog_is_detected(ctl):
    assert ctl.dialog([(1, "Premiere Pro", "x", True)]) is None
    assert "Recover" in ctl.dialog([(1, "Premiere Pro", "x", False), (2, "#32770", "Recover?", True)])
