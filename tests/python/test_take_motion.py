"""take_motion: the per-take stutter check used after every recording (and the rule the strict motion lint enforces)."""
import shutil, subprocess, pytest, numpy as np
pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
import take_motion as T

def make(path, hold_at=None, hold_n=0, n=120):
    """moving test pattern at 60 fps; optionally repeat one frame hold_n extra times (what AC lag looks like in a capture)"""
    idx = list(range(n))
    if hold_at is not None: idx = idx[:hold_at] + [hold_at] * hold_n + idx[hold_at:]
    fr = np.stack([np.roll(np.tile(np.linspace(0, 255, 160, dtype=np.uint8), (100, 1)), 3 * i, axis=1) for i in idx])
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "160x100", "-r", "60", "-i", "-",
                    "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv420p", str(path)], input=fr.tobytes(), check=True)

def test_clean_take(tmp_path):
    make(tmp_path / "clean.mkv")
    n, reps, longest, fps = T.stats(str(tmp_path / "clean.mkv"))
    assert reps == 0 and longest == 0 and fps == 60.0

def test_lagged_take_is_caught(tmp_path):
    make(tmp_path / "lag.mkv", hold_at=50, hold_n=6)   # a 100 ms freeze
    n, reps, longest, fps = T.stats(str(tmp_path / "lag.mkv"))
    assert longest == 6 and reps == 6 and fps < 60

def test_range(tmp_path):
    make(tmp_path / "lag.mkv", hold_at=90, hold_n=4)
    assert T.stats(str(tmp_path / "lag.mkv"), 0, 1.0)[2] == 0      # first second clean
    assert T.stats(str(tmp_path / "lag.mkv"), 1.2, 2.0)[2] == 4    # freeze at 1.5 s
