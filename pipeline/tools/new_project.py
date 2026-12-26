"""Start a new video from the Turn 1 survival example.

  python pipeline/tools/new_project.py <name> --title "Video title" --replay <file.acreplay> [--track shanghai --layout normal] [--dir projects]

Creates <dir>/<name>/  with  _files/scripts (copied from examples/turn1_survival), _files/project.ini, empty work folders
(raw, obs, qc, seg, audio, data, voice/user_raw, docs) and a read-along voice-over script template in _files/docs/script.txt.
Then edit _files/scripts/plan.py (shots), write the script, and follow docs/EDIT_QC_DELIVER.md (or run_pipeline.py)."""
import argparse, os, shutil, re
HOME = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
a = argparse.ArgumentParser(); a.add_argument("name"); a.add_argument("--title", default=None); a.add_argument("--replay", required=True)
a.add_argument("--track", default="shanghai"); a.add_argument("--layout", default="normal"); a.add_argument("--dir", default=os.path.join(HOME, "projects"))
o = a.parse_args(); name = re.sub(r"[^a-z0-9_]+", "_", o.name.lower()).strip("_"); title = o.title or o.name
root = os.path.join(o.dir, name); f = os.path.join(root, "_files")
if os.path.exists(root): raise SystemExit(f"{root} exists")
shutil.copytree(os.path.join(HOME, "examples", "turn1_survival", "_files", "scripts"), os.path.join(f, "scripts"), ignore=shutil.ignore_patterns("__pycache__"))
for d in ("raw", "obs", "qc", "seg", "audio", "data", "stills", "voice/user_raw", "docs", "premiere_xml", "deliverables/previews"):
    os.makedirs(os.path.join(f, d), exist_ok=True)
for p in ("premiere_build.py", "premiere_xml.py"):   # project and sequence names
    q = os.path.join(f, "scripts", p); s = open(q, encoding="utf8").read()
    open(q, "w", encoding="utf8").write(s.replace("turn1_survival", name).replace("Turn 1 survival", title))
open(os.path.join(f, "project.ini"), "w", encoding="utf8").write(
    f"[project]\nname = {name}\ntitle = {title}\nreplay = {o.replay}\ntrack = {o.track}\nlayout = {o.layout}\nvoice_dir = voice/takes\nversion = v1\nacd_home = {HOME}\n")
shutil.copy(os.path.join(HOME, "docs", "VOICEOVER_SCRIPT_TEMPLATE.md"), os.path.join(f, "docs", "script_template.md"))
open(os.path.join(f, "docs", "script.txt"), "w", encoding="utf8").write("")
print("created", root, "\nnext: edit _files/scripts/plan.py + edit.py for your shots, write _files/docs/script.txt (one line per VO line)")
