"""Clean full-build benchmark of the Turn 1 pipeline, in a mirror project (never touches the real deliverables).

  python tools/bench.py <label> [--encoder nvenc|x264] [--old]        (run from _files)

Builds bench/<label>/proj/ (= a copy of this project: scripts, data, audio, voice, docs, premiere_xml; raw/ is a read-only
directory junction to the real raw takes), clears every cache (qc/key_*, qa_*, live_*, events_*, voice qa_stt.json, seg/,
premiere_media/, deliverables/), then runs and times each stage in order:
  voice_stt   scripts/voice/qa_stt.py voice/takes_v6     (faster-whisper, CPU int8)
  render      LIVE_TEXT=1 comp.py                       (all 41 shots)
  overlay_qa  LIVE_TEXT=1 comp.py qa
  sfx         sfx.py
  mix         mix3.py
  premiere    premiere_live.py + premiere_xml.py + premiere_build.py   (inputs + .jsx; the Premiere build itself is not timed)
  deliver     deliver2.py                              (motion lint + voice QA gates, final.mp4, cut15, SRT, previews)
--old runs the pipeline as it was before the 26 Dec speed work (versions/*_before_opt.py + the old sum_style), x264.
Writes bench/<label>/bench.log (start/end timestamps + output of every stage) and bench/<label>/result.json, and prints a
table. Machine info goes into result.json too."""
import os, sys, json, time, shutil, subprocess, platform, datetime

HERE = os.getcwd()                                  # _files
LABEL = sys.argv[1]; OLD = "--old" in sys.argv
ENCODER = sys.argv[sys.argv.index("--encoder") + 1] if "--encoder" in sys.argv else "nvenc"
if OLD: ENCODER = "x264"
VOICE_PY = os.environ.get("VOICE_PY", r"<voice_py>")
SUM_STYLE = os.path.abspath(os.path.join(HERE, "..", "..", "..", "pipeline", "sum_style"))
B = os.path.join(HERE, "bench", LABEL); P = os.path.join(B, "proj"); F = os.path.join(P, "_files")

# ---- mirror
if os.path.exists(B):
    if os.path.isdir(os.path.join(F, "raw")): os.rmdir(os.path.join(F, "raw"))   # the junction only, never the takes
    shutil.rmtree(B)
os.makedirs(F)
for d in ("scripts", "data", "audio", "voice", "docs", "premiere_xml", "fonts", "music"):
    shutil.copytree(os.path.join(HERE, d), os.path.join(F, d), ignore=shutil.ignore_patterns("__pycache__", "user_raw*", "takes_v3", "takes"))
subprocess.run(["cmd", "/c", "mklink", "/J", os.path.join(F, "raw"), os.path.join(HERE, "raw")], check=True, capture_output=True)
os.makedirs(os.path.join(F, "qc")); os.makedirs(os.path.join(F, "seg")); os.makedirs(os.path.join(F, "deliverables"))
for f in os.listdir(os.path.join(HERE, "qc")):      # small reference files only (gates reports, ...); no caches, no images
    q = os.path.join(HERE, "qc", f)
    if os.path.isfile(q) and f.endswith((".json", ".txt")) and not f.startswith(("key_", "qa_", "live_", "events_")) and os.path.getsize(q) < 2e6:
        shutil.copy2(q, os.path.join(F, "qc", f))
for f in ("social media captions.txt",):
    if os.path.exists(os.path.join(HERE, "deliverables", f)): shutil.copy2(os.path.join(HERE, "deliverables", f), os.path.join(F, "deliverables", f))
stt = os.path.join(F, "voice", "takes_v6", "qa_stt.json")
if os.path.exists(stt): os.remove(stt)
# frozen copy of sum_style for this run (live edits during a run must not change it), patched into every mirror script
SS_COPY = os.path.join(B, "sum_style_old" if OLD else "sum_style")
shutil.copytree(SUM_STYLE, SS_COPY, ignore=shutil.ignore_patterns("__pycache__"))
if OLD:   # the pre-optimisation scripts and sum_style
    V = os.path.join(HERE, "versions")
    for src, dst in (("comp_before_opt.py", "comp.py"), ("deliver2_before_opt.py", "deliver2.py"), ("motion_lint_before_opt.py", "motion_lint.py"), ("qa_stt_before_opt.py", "voice/qa_stt.py")):
        shutil.copy2(os.path.join(V, src), os.path.join(F, "scripts", dst))
    shutil.copy2(os.path.join(V, "sum_style_before_opt.py"), os.path.join(B, "sum_style_old", "sum_style.py"))

for root, _, files in os.walk(os.path.join(F, "scripts")):
    for f in files:
        if f.endswith(".py"):
            q = os.path.join(root, f); t = open(q, encoding="utf8").read()
            if SUM_STYLE in t: open(q, "w", encoding="utf8").write(t.replace(SUM_STYLE, SS_COPY))
if SS_COPY not in open(os.path.join(F, "scripts", "comp.py"), encoding="utf8").read():
    print("note: comp.py finds sum_style by itself (no absolute path to patch); the run uses the live copy")

# ---- run
env = dict(os.environ, PYTHONIOENCODING="utf8", PYTHONUNBUFFERED="1", LIVE_TEXT="1", ENCODER=ENCODER)
for k in ("FORCE", "QA_FULL", "QA_STT_FULL", "JOBS"): env.pop(k, None)
STAGES = [("voice_stt", [[VOICE_PY, "scripts/voice/qa_stt.py", "voice/takes_v6"]]),
          ("render", [[sys.executable, "scripts/comp.py"]]),
          ("overlay_qa", [[sys.executable, "scripts/comp.py", "qa"]]),
          ("sfx", [[sys.executable, "scripts/sfx.py"]]),
          ("mix", [[sys.executable, "scripts/mix3.py"]]),
          ("premiere", [[sys.executable, "scripts/premiere_live.py"], [sys.executable, "scripts/premiere_xml.py"], [sys.executable, "scripts/premiere_build.py"]]),
          ("deliver", [[sys.executable, "scripts/deliver2.py"]])]
log = open(os.path.join(B, "bench.log"), "w", encoding="utf8")
def say(m): print(m, flush=True); log.write(m + "\n"); log.flush()
gpu = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version,temperature.gpu", "--format=csv,noheader"], capture_output=True, text=True).stdout.strip()
say(f"bench {LABEL}: encoder={ENCODER} old={OLD} cache=cold (all caches cleared) host={platform.node()} cpu_threads={os.cpu_count()} gpu={gpu} python={platform.python_version()}")
R = {"label": LABEL, "encoder": ENCODER, "old": OLD, "cache": "cold", "gpu": gpu, "cpu_threads": os.cpu_count(), "stages": {}}
t_all = time.time()
for name, cmds in STAGES:
    t0 = time.time(); say(f"== {name} start {datetime.datetime.now().isoformat(timespec='seconds')}")
    for c in cmds:
        say("$ " + " ".join(os.path.relpath(x, F) if os.path.isabs(x) and x.startswith(F) else x for x in c))
        p = subprocess.run(c, cwd=F, env=env, capture_output=True, text=True, encoding="utf8", errors="replace")
        out = [l for l in (p.stdout + p.stderr).splitlines() if not l.startswith(("grid (front", "race cars"))]
        for l in out[-12:]: say("  " + l[:220])
        if p.returncode: say(f"!! {name} failed (exit {p.returncode})"); R["stages"][name] = None; json.dump(R, open(os.path.join(B, "result.json"), "w"), indent=1); sys.exit(1)
    dt = time.time() - t0; R["stages"][name] = round(dt, 1)
    say(f"== {name} end {datetime.datetime.now().isoformat(timespec='seconds')}  {dt:.1f} s")
R["total"] = round(time.time() - t_all, 1)
say(f"TOTAL {R['total']:.1f} s")
json.dump(R, open(os.path.join(B, "result.json"), "w"), indent=1)
fmt = lambda s: f"{int(s // 60)}m{s % 60:04.1f}s"
say("\n| stage | time |\n|---|---|\n" + "\n".join(f"| {k} | {fmt(v)} |" for k, v in R["stages"].items()) + f"\n| **total** | **{fmt(R['total'])}** |")
