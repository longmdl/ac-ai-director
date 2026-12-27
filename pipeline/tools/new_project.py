"""Start a new video:

  acd new <name> --replay <file.acreplay> [--title "Video title"] [--template corner_lesson|turn1_survival] [--dir projects]

corner_lesson (default)  the current house style: a data lesson about one corner (lime title boxes, data cards, gap graph, driven lines)
turn1_survival           the older worked example: mistakes in a race start, shots placed by hand
Creates <dir>/<name>/_files with the scripts, project.ini and the work folders. Track and layout are read from the replay."""
import argparse, os, shutil, re, struct, sys
HOME = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.join(HOME, "pipeline")); import acd_core as C
def replay_track(p):
    with open(p, "rb") as f: b = f.read(600)
    o = 12; r = []
    for _ in range(3): n = struct.unpack_from("<I", b, o)[0]; r.append(b[o + 4:o + 4 + n].decode("utf8")); o += 4 + n
    return r[1], r[2]
def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("name"); a.add_argument("--title"); a.add_argument("--replay", required=True); a.add_argument("--template", default="corner_lesson", choices=("corner_lesson", "turn1_survival"))
    a.add_argument("--track"); a.add_argument("--layout"); a.add_argument("--dir", default=os.path.join(HOME, "projects")); o = a.parse_args()
    name = re.sub(r"[^a-z0-9_]+", "_", o.name.lower()).strip("_"); title = o.title or o.name; root = os.path.abspath(os.path.join(o.dir, name)); f = os.path.join(root, "_files")
    if not name: raise SystemExit("the name needs letters a-z or digits")
    if os.path.exists(root): raise SystemExit(f"{root} exists already: choose another name")
    os.environ["ACD_REPLAY"] = o.replay; p = C.replay_path(); track, layout = o.track, o.layout
    if os.path.isfile(p): t, l = replay_track(p); track = t if track is None else track; layout = l if layout is None else layout
    elif track is None: raise SystemExit(f"replay not found: {p}\ngive a file name from {os.path.join(C.AC_DOCS, 'replay')} or a full path")
    src = os.path.join(HOME, "templates", "corner_lesson", "_files", "scripts") if o.template == "corner_lesson" else os.path.join(HOME, "examples", "turn1_survival", "_files", "scripts")
    shutil.copytree(src, os.path.join(f, "scripts"), ignore=shutil.ignore_patterns("__pycache__"))
    for d in ("raw", "obs", "qc", "seg", "audio", "data", "stills", "music", "voice/user_raw", "voice/takes", "docs", "premiere_xml", "deliverables/previews"): os.makedirs(os.path.join(f, d), exist_ok=True)
    vd = "voice/clips"
    if o.template == "turn1_survival":
        vd = "voice/takes"; shutil.copy(os.path.join(HOME, "docs", "VOICEOVER_SCRIPT_TEMPLATE.md"), os.path.join(f, "docs", "script_template.md")); open(os.path.join(f, "docs", "script.txt"), "w").close()
        for q in ("premiere_build.py", "premiere_xml.py"):
            q = os.path.join(f, "scripts", q); s = open(q, encoding="utf8").read(); open(q, "w", encoding="utf8").write(s.replace("turn1_survival", name).replace("Turn 1 survival", title))
    open(os.path.join(f, "project.ini"), "w", encoding="utf8").write(f"""[project]
name = {name}
title = {title}
template = {o.template}
replay = {o.replay}
track = {track}
layout = {layout or ''}
voice_dir = {vd}
version = v1
; language of the narration for speech recognition
language = vi
; music = music/track.wav  (your own file; empty = no music, see docs/MUSIC.md), music_drop = second in the track where its beat drops: it lands on the title
music =
music_drop = 0
; post-processing filter for the recording, e.g. NVPHOTOREALISM (docs/NVSTUDIO.md). Empty = the filter you use now. It is put back after the session
look =
acd_home = {HOME}
""")
    print(f"created {root}\ntrack {track} / {layout or '(no layout)'}"); r = os.path.relpath(root)
    if o.template == "corner_lesson": print(f"next:  acd run \"{r}\" analyse")
    else: print("next: edit _files/scripts/plan.py + edit.py for your shots and write _files/docs/script.txt (one line per voice line)")
if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf8", errors="replace")
    main()
