"""Run the video pipeline for one project, stage by stage, stopping at the first failing step or QA gate.

  acd run <project dir> [stage ...] [-- extra words for the stage's script]

stages (corner_lesson template):
  analyse   read the replay, list the corners                             then: ... pick -- --corner 3 --name "Turn 3" --track-name "My track"
  pick      compare every pass through one corner, write lesson.json, print the numbers
  script    first draft of the narration with the real numbers            then edit docs/script.txt
  voice     Fish Audio takes for sections without one (or your own voice/user_raw/01.wav ...), clips, word times, clip gate
  draft     check shots, timeline and captions
  gates     AC running (session.py start): camera gates and stills        then look at qc/*.jpg
  record    AC running: record every take through OBS, best of 3          then look at qc/take_*.jpg
  edit      timeline, voice track, captions
  comp      render every clip + overlay QA
  mix       editing sounds, game sound, music, voice at -16 LUFS
  (now the shot sense check: acd review <project> pack final, a new sub-agent, check final. docs/SHOT_REVIEW.md)
  deliver   needs that check; motion lint + voice QA, final.mp4, 15 s cut, SRT, previews, thumbnail
  premiere  live text, timeline XML, native .prproj (starts Premiere; stops if a project is open)
  build     = edit comp mix deliver premiere (stops before deliver until the shot sense check has passed)
No stage = voice + build (use it when the takes are recorded). turn1_survival projects: analyse record voice edit comp mix deliver premiere."""
import os, sys, subprocess, configparser, glob
HOME = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(HOME, "pipeline")); import acd_core as C
for f in (sys.stdout, sys.stderr): f.reconfigure(encoding="utf8", errors="replace")
if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"): print(__doc__); sys.exit(0 if len(sys.argv) > 1 else 1)
A = sys.argv[2:]; X = A[A.index("--") + 1:] if "--" in A else []; A = A[:A.index("--")] if "--" in A else A
proj = os.path.abspath(sys.argv[1]); F = os.path.join(proj, "_files") if os.path.isdir(os.path.join(proj, "_files")) else proj
if not os.path.isfile(os.path.join(F, "project.ini")): raise SystemExit(f"no project.ini in {F}: is this a project made by new_project.py?")
P = configparser.ConfigParser(interpolation=None); P.read(os.path.join(F, "project.ini"), encoding="utf8"); pr = P["project"]
VD = pr.get("voice_dir") or ("voice/clips" if os.path.exists(os.path.join(F, "scripts", "timeline.py")) else "voice/takes"); name = pr.get("name", os.path.basename(proj))
env = dict(os.environ, PYTHONIOENCODING="utf8", PYTHONUNBUFFERED="1", VOICE_DIR=VD, VERSION=pr.get("version", "v1"), ACD_HOME=HOME); py, vpy = sys.executable, C.VOICE_PY
def run(*cmd, **e):
    print(">>", " ".join(cmd), flush=True)
    if subprocess.run(list(cmd), cwd=F, env=dict(env, **e)).returncode: sys.exit(f"STOPPED at: {' '.join(cmd[1:])}")
def s(script, *a, exe=None, **e): run(exe or py, "scripts/" + script, *a, **e)
def voice():
    have = {int(os.path.basename(p)[1:3]) for p in glob.glob(os.path.join(F, "voice", "takes", "S??_v*.wav"))} | {int(os.path.basename(p)[:2]) for p in glob.glob(os.path.join(F, "voice", "user_raw", "[0-9][0-9].*"))}
    n = [l[:2] for l in open(os.path.join(F, "docs", "script.txt"), encoding="utf-8-sig") if l[:2].isdigit() and l[2:4] == ". " and int(l[:2]) not in have]
    if n: s("voice/fish_sections.py", *n)
    s("voice/join_sections.py", *X); s("voice/stt_words.py", exe=vpy); s("voice_qa.py", "clips", VD)
if pr.get("template") == "corner_lesson" or os.path.isfile(os.path.join(F, "scripts", "timeline.py")):
    STAGES = {
     "analyse": lambda: [s("replay.py"), s("race.py"), s("corners.py")], "pick": lambda: [s("passes.py", *X), s("facts.py")], "script": lambda: s("starter.py", *X), "voice": voice,
     "draft": lambda: [s("plan.py"), s("words.py"), s("edit.py")], "gates": lambda: s("gates.py", *X), "record": lambda: s("rec_all.py", *X), "edit": lambda: [s("edit.py"), s("vo3.py"), s("caps.py")],
     "comp": lambda: [s("comp.py", *X, LIVE_TEXT="1"), s("comp.py", "qa", LIVE_TEXT="1")], "mix": lambda: [s("sfx.py"), s("mix3.py")], "deliver": lambda: [s("deliver2.py"), s("th.py"), s("mkdoc.py")],
     "premiere": lambda: [s("premiere_live.py"), s("premiere_xml.py"), s("premiere_build.py", "run")]}
    STAGES["build"] = lambda: [STAGES[k]() for k in ("edit", "comp", "mix", "deliver", "premiere")]; ALL = ["voice", "build"]
else:
    STAGES = {
     "analyse": lambda: [s("replay.py"), s("race.py"), s("events.py"), s("passes_all.py")], "record": lambda: [s("gates.py"), s("record.py")],
     "voice": lambda: [s("voice/cut_source.py", "voice/user_raw", VD, exe=vpy), s("voice/qa_stt.py", VD, exe=vpy), s("voice_qa.py", "clips", VD)],
     "edit": lambda: [s("edit.py"), s("vo3.py"), s("caps.py")], "comp": lambda: [s("comp.py", LIVE_TEXT="1"), s("comp.py", "qa")], "mix": lambda: [s("sfx.py"), s("mix3.py")], "deliver": lambda: [run(py, os.path.join(HOME, "pipeline", "tools", "shot_review.py"), ".", "status", "final"), s("deliver2.py")],
     "premiere": lambda: [s("premiere_live.py"), s("premiere_xml.py"), s("premiere_build.py"), run(py, os.path.join(C.PREMIERE_PANEL, "premiere_ctl.py"), "run", os.path.join(F, "premiere_xml", "premiere_build.jsx"), "--name", f"build_{name}", "--timeout", "900")]}; ALL = list(STAGES)
bad = [k for k in A if k not in STAGES]
if bad: sys.exit(f"unknown stage {bad[0]}: {', '.join(STAGES)}")
for k in A or ALL: print(f"==== {k}", flush=True); STAGES[k]()
print("done:", " ".join(A or ALL))
