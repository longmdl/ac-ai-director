"""Run the video pipeline for one project, stage by stage, stopping at the first failing step or QA gate.
Also the way to rebuild premiere_media/ (and final.mp4) from a replay on a new PC: media is never in git.

  python pipeline/tools/run_pipeline.py <project dir> [stage ...]          (no stage = all, in order)

stages:
  analyse   replay.py -> race.py -> events/passes (no game needed)                 data/race.pkl, printed events
  record    gates.py + record.py for every shot in plan.py (AC replay + bridge + OBS running, see docs/SETUP_AND_LAUNCH.md)
  voice     cut_source.py voice/user_raw -> voice_dir, qa_stt.py (voice_py), voice_qa.py clips gate
  edit      edit.py, vo3.py, caps.py
  comp      LIVE_TEXT=1 comp.py (all shots -> seg/), comp.py qa  (overlay QA gate)
  mix       sfx.py, mix3.py
  deliver   deliver2.py  (motion lint + voice/timeline gates run first) -> ../final.mp4, cut15, SRT, previews, ../premiere_media
  premiere  premiere_live.py, premiere_xml.py, premiere_build.py, then the SUM Bridge job (starts Premiere if needed; stops if a project is open)
Env/ini: project.ini [project] voice_dir, version; MOTION_STRICT=1 (default) fails on any AC lag in the used raw ranges."""
import os, sys, subprocess, configparser
HOME = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(HOME, "pipeline")); import acd_core as C
proj = os.path.abspath(sys.argv[1]); F = os.path.join(proj, "_files") if os.path.isdir(os.path.join(proj, "_files")) else proj
P = configparser.ConfigParser(); P.read(os.path.join(F, "project.ini"), encoding="utf8"); pr = P["project"] if P.has_section("project") else {}
VD = pr.get("voice_dir", "voice/takes"); name = pr.get("name", os.path.basename(proj))
env = dict(os.environ, PYTHONIOENCODING="utf8", VOICE_DIR=VD, VERSION=pr.get("version", "v1"), ACD_HOME=HOME)
py, vpy = sys.executable, C.VOICE_PY
def run(*cmd, **e):
    print(">>", " ".join(cmd), flush=True)
    if subprocess.run(list(cmd), cwd=F, env=dict(env, **e)).returncode: sys.exit(f"FAILED: {' '.join(cmd)}")
STAGES = {
 "analyse":  lambda: [run(py, "scripts/replay.py"), run(py, "scripts/race.py"), run(py, "scripts/events.py"), run(py, "scripts/passes_all.py")],
 "record":   lambda: [run(py, "scripts/gates.py"), run(py, "scripts/record.py")],
 "voice":    lambda: [run(vpy, "scripts/voice/cut_source.py", "voice/user_raw", VD), run(vpy, "scripts/voice/qa_stt.py", VD), run(py, "scripts/voice_qa.py", "clips", VD)],
 "edit":     lambda: [run(py, "scripts/edit.py"), run(py, "scripts/vo3.py"), run(py, "scripts/caps.py")],
 "comp":     lambda: [run(py, "scripts/comp.py", LIVE_TEXT="1"), run(py, "scripts/comp.py", "qa")],
 "mix":      lambda: [run(py, "scripts/sfx.py"), run(py, "scripts/mix3.py")],
 "deliver":  lambda: [run(py, "scripts/deliver2.py")],
 "premiere": lambda: [run(py, "scripts/premiere_live.py"), run(py, "scripts/premiere_xml.py"), run(py, "scripts/premiere_build.py"),
                      run("bash", os.path.join(C.PREMIERE_PANEL, "run_job.sh").replace("\\", "/"), f"build_{name}", "premiere_xml/premiere_build.jsx", "900")],
}
for s in sys.argv[2:] or list(STAGES):
    if s not in STAGES: sys.exit(f"unknown stage {s}: {', '.join(STAGES)}")
    print(f"==== {s}"); STAGES[s]()
print("pipeline ok")
