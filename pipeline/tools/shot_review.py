"""Shot sense check: can somebody who sees this for the first time follow it?
A fresh reviewer (a new sub-agent that did not plan or edit the video) looks at it cold. What fails is redone before the owner sees it. docs/SHOT_REVIEW.md

  python shot_review.py <project> pack plan      before the cameras are tried   (the shot list against the script)
  python shot_review.py <project> pack stills    after gates, before recording  (three stills of every shot)
  python shot_review.py <project> pack final     after compositing, before delivery (one frame per second with captions + the shot list)
        -> _files/qc/review/<stage>/pack.md and sheets, only for the sections that have not passed yet. The reviewer writes verdict.json there
  python shot_review.py <project> check <stage>  saves the verdict in _files/qc/shot_review.json. exit 0 = every section passed exactly as it is now
  python shot_review.py <project> status <stage> the same answer, only from what is saved (used by the delivery script)
  python shot_review.py <project> keep <stage> --section N --reason "..."     the reviewer's reason is factually wrong: say what is really there
  python shot_review.py <project> accept <stage> --reason "..."               after 3 failed rounds: go on with the best version and tell the owner
  python shot_review.py <project> accept <stage> --person "name"              a person watched it instead"""
import argparse, hashlib, json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw
for f in (sys.stdout, sys.stderr): f.reconfigure(encoding="utf8", errors="replace")
STAGES = ("plan", "stills", "final"); ROUNDS = 3; COLS, ROWS, FW, FH = 8, 4, 230, 409; LOG = "qc/shot_review.json"
CHECKS = dict(place="can the viewer tell where the car is, where it is going and what to look at, within about a second of every cut",
              words="does the picture match what is being said at that moment",
              cuts="no cut interrupts an action that is being explained (for example braking, turning in and getting back on the throttle)",
              pace="not more cuts or viewpoints than the idea needs; the viewer has time to find the car and see what happens before the picture changes",
              big_picture="when position, line, distance or a comparison matters, there is a view wide or high enough to see it",
              graphics="graphics help and do not hide or fight with the subject (pass if there are none yet)")
BRIEF = """You are a first-time viewer of a vertical video. You did not make it, and nobody explains to you why a shot was chosen: judge only what is in this folder.
{what}
Read this file first, then look at every sheet_*.jpg in order.

For each section, in this order:
1. Cover the words and look only at the pictures. Write one sentence: what do the pictures of this section teach or show? If you can't tell, say so.
2. Decide if the section "explains" something (true) or only sets a mood, introduces or closes (false). Then go through its cuts one by one and count "restarts": cuts
   after which the viewer has to find out again which car this is, where on the track it is, or which moment this is. A cut to a view the viewer already knows, or that
   carries on where the last one ended with the car in plain sight, is not a restart.
3. Then read the words and judge these checks, each "pass" or "fail":
{checks}
4. For every fail give the time, the clip, the reason, and one possible fix. The maker decides how to fix it.

How to judge
- Judge clarity only, never taste. Unusual angles, low or fast shots, chase views and quick montages are welcome wherever the idea still comes across. A hook, an
  introduction or an ending may be fast; a passage that explains something must be followable by somebody who doesn't know this track or these cars.
- There is no right number of shots and no right length. "hints" are measured by a script: places to look at, not faults.
- Be concrete and honest. Imagine watching once, on a phone, without pausing. Reading sheets is easier than watching: you can go back and forth, the viewer can't.
  If you needed the shot list, or had to compare frames, to find out which car this is, where on the track you are or that the moment changed, a viewer is lost there.
- A restart costs the viewer a second or two in which the words go past unheard. In a section that explains one action or one comparison, one restart is normal. When
  there are several, ask honestly whether the viewer still has the action in mind as one movement, or only loose pictures. Loose pictures fail "pace" or "cuts", even if
  every single shot is clear and good-looking.
- "followable" is about somebody who watches once, without pausing: could they afterwards draw on a map what the car does wrong and what the better way is? It is false
  when two or more sections that explain something fail on place, cuts, pace or big_picture.
- Don't fail a section to seem strict, and don't pass it to be kind. If something is fine but you would do it differently, put it into "note".

Write {verdict} (UTF-8, valid JSON, change no other file):
{{"key": "{key}", "by": "sub-agent",
 "story": "what the whole video shows and teaches, from the pictures alone",
 "sections": {{"<section number>": {{"teaches": "one sentence, from the pictures alone", "explains": true or false, "restarts": 0, "checks": {{{names}}},
   "fails": [{{"check": "...", "clip": "...", "time": "12.5", "reason": "...", "fix": "..."}}], "note": "", "verdict": "pass or fail"}}}},
 "overall": {{"followable": true or false, "why": "one or two sentences"}}}}
Judge these sections: {sections}. A section with a failed check has the verdict "fail". If the video as a whole is hard to follow, mark the sections that cause it as "fail".
"""
WHAT = dict(plan="Nothing is filmed yet. You get the script and the list of planned shots with their cameras. Judge whether these views, in this order, will show what the words say.",
            stills="Nothing is recorded yet. You get three stills of every planned shot (early, middle, late), without graphics and captions. A still can't show movement; the shot list says how the camera moves.",
            final="You get the finished video as one frame per second, with captions and graphics. The bar above a frame changes colour at every cut.")
def frame(j):
    b = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, j[1]):.3f}", "-i", j[0], "-frames:v", "1", "-vf", f"scale={FW}:{FH}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    if len(b) != FW * FH * 3: raise SystemExit(f"no picture at {j[1]:.2f} s of {j[0]}")
    return Image.frombytes("RGB", (FW, FH), b)
def sha(*x): return hashlib.sha1(repr(x).encode()).hexdigest()[:16]
def filehash(p):
    """of the pictures in a clip: a new render of the same pictures gives a file with another id inside, and must not cost a new review"""
    if p.endswith(".mkv"):
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-map", "0:v", "-c", "copy", "-f", "streamhash", "-hash", "md5", "-"], capture_output=True, text=True); m = re.findall(r"(?m)^0,.*?([0-9a-f]{32})\s*$", r.stdout)
        if r.returncode == 0 and m: return m[-1]
    h = hashlib.sha1()
    with open(p, "rb") as f:
        while b := f.read(1 << 22): h.update(b)
    return h.hexdigest()
def camera(q):
    """a planned camera in words"""
    p = q.get("params", {}); t = q.get("shot_type", "?"); v = lambda k: ", ".join(f"{x:g}" for x in p[k])
    if q.get("locked"): return "fixed camera straight above, the whole corner in the picture, the same for every pass that uses it"
    if t == "drone_follow": s = f"follows the car, camera [side, up, forward] = [{v('offset')}] m from it" if "offset" in p else "follows the car"
    elif t == "tripod": s = "stands beside the track, pans with the car" + (f", zoom keeps the car in a {p['frameHeight']:g} m high picture" if "frameHeight" in p else "")
    elif t == "orbit": s = f"circles the car at {p.get('radius', 0):g} m, {p.get('height', 0):g} m up"
    elif t == "keyframe_path":
        k = p.get("keys", []); h = [x["pos"][1] - x["look"][1] for x in k] or [0]; m = max((abs(x["pos"][i] - k[0]["pos"][i]) for x in k for i in range(3)), default=0)
        s = f"looks at a place from {min(h):.0f}-{max(h):.0f} m above it, " + ("fixed" if m < 1 else f"moves {m:.0f} m")
    else: s = f"{t} {p.get('preset', '')}"
    return s + (f", fov {p['fov']:g}" if "fov" in p else "")
class Project:
    def __init__(s, o):
        up = lambda p: p and os.path.abspath(p); s.scripts, s.video, s.out = up(o.scripts), up(o.video), up(o.out); s.stage = o.stage
        F = os.path.join(o.project, "_files"); os.chdir(F if os.path.isdir(F) else o.project); s.dir = os.path.join(s.out or os.path.abspath("qc/review"), s.stage); s.log = os.path.join(s.out, "shot_review.json") if s.out else os.path.abspath(LOG)
        sys.path.insert(0, s.scripts or os.path.abspath("scripts")); import edit, plan; s.edit, s.plan = edit, plan
        s.shots = [(k, float(a), float(b)) for k, a, b in edit.SHOTS]; s.raw = getattr(edit, "RAW", {}); s.pieces = getattr(edit, "PIECES", {})
        vo = sorted((float(t), n) for n, t in getattr(edit, "VO", {}).items()) or [(0., 1)]; s.sec = {}
        for k, a, b in s.shots: s.sec.setdefault(str(max([v for v in vo if v[0] <= a + 1.0] or [vo[0]])[1]), []).append((k, a, b))
        try: import caps; s.caps = [(a, b, x.replace("|", " ")) for a, b, x in caps.CAPS]
        except (Exception, SystemExit): s.caps = []
    def shot(s, k): return s.plan.S.get(s.raw.get(k, k), {})
    def pic(s, k): return f"qc/{s.raw.get(k, k)}.jpg" if s.stage == "stills" else s.video or f"seg/{k}.mkv"
    def t0(s, k): return s.shot(k).get("t0", 0) + (s.pieces[k][0][0] if k in s.pieces else 0)
    def heard(s, a, b): return " / ".join(x for u, v, x in s.caps if u < b - .15 and v > a + .15)
    def keys(s):
        """one key per section: changes when its cuts, words, cameras or pictures change"""
        out = {}; F = {}
        for n, L in s.sec.items():
            a0 = L[0][1]; x = [(k, round(a - a0, 2), round(b - a0, 2), s.heard(a, b), json.dumps({q: v for q, v in s.shot(k).items() if q in ("car", "shot_type", "params")}, sort_keys=True, default=str)) for k, a, b in L]
            for k, _, _ in L:
                p = s.pic(k)
                if s.stage == "final" and os.path.exists(p): F[p] = F.get(p) or filehash(p); x.append(F[p])
            out[n] = sha(s.stage, x)
        return out
    def load(s): return json.load(open(s.log, encoding="utf8")) if os.path.exists(s.log) else {}
    def save(s, st): d = s.load(); d[s.stage] = st; os.makedirs(os.path.dirname(s.log), exist_ok=True); json.dump(d, open(s.log, "w", encoding="utf8"), ensure_ascii=False, indent=1)
    def st(s): return s.load().get(s.stage, dict(passed={}, rounds=[]))
    def open_(s): p = s.st()["passed"]; return [n for n, k in s.keys().items() if p.get(n, {}).get("key") != k]
    def hints(s):
        H = {k: [] for k, _, _ in s.shots}
        for i, (k, a, b) in enumerate(s.shots):
            if i == 0: continue
            p, pa, pb = s.shots[i - 1]; q, pq = s.shot(k), s.shot(p)
            if q.get("car") != pq.get("car"): H[k].append("another car")
            elif q: 
                j = s.t0(k) - (s.t0(p) + pb - pa); H[k].append("the same movement goes on from another viewpoint" if abs(j) <= 1 else f"jumps {abs(j):.0f} s {'back' if j < 0 else 'ahead'} in the race")
        return H
    def pack(s):
        todo = s.open_(); L = [c for n in todo for c in s.sec[n]]
        if not todo: print(f"every section has passed '{s.stage}' as it is now: nothing to review"); return 0
        miss = sorted({s.pic(k) for k, _, _ in L if s.stage != "plan" and not os.path.exists(s.pic(k))})
        if miss: raise SystemExit(f"not ready for '{s.stage}': missing {', '.join(miss[:6])}")
        os.makedirs(s.dir, exist_ok=True); verdict = os.path.join(s.dir, "verdict.json"); H = s.hints(); key = sha(sorted((n, k) for n, k in s.keys().items() if n in todo))
        for f in os.listdir(s.dir):
            if f.startswith("sheet_"): os.remove(os.path.join(s.dir, f))
        if os.path.exists(verdict): os.replace(verdict, os.path.join(s.dir, f"verdict_{time.strftime('%Y%m%d_%H%M%S')}.json"))
        num = {k: i for i, (k, _, _) in enumerate(s.shots)}; COL = ((214, 224, 41), (70, 150, 255))
        for n in todo if s.stage != "plan" else []:
            C = []                                                  # (clip, second, picture)
            if s.stage == "stills":
                for k, a, b in s.sec[n]: im = Image.open(s.pic(k)).convert("RGB"); w = im.width / 3; C += [(k, None, im.crop((round(w * i), 0, round(w * (i + 1)) - 6, im.height)).resize((FW, FH))) for i in range(3)]
            else:
                J = []
                for k, a, b in s.sec[n]: t = [x + .5 for x in range(int(a), int(b) + 1) if a + .1 <= x + .5 <= b - .1] or [(a + b) / 2]; J += [(k, x, (s.pic(k), x if s.video else x - a)) for x in t]
                with ThreadPoolExecutor(6) as ex: C = [(k, x, im) for (k, x, _), im in zip(J, ex.map(frame, [j[2] for j in J]))]
            for q in range(0, len(C), COLS * ROWS):
                c = C[q:q + COLS * ROWS]; sh = Image.new("RGB", (COLS * (FW + 4), -(-len(c) // COLS) * (FH + 28)), (18, 18, 18)); d = ImageDraw.Draw(sh)
                for i, (k, x, im) in enumerate(c): X, Y = i % COLS * (FW + 4), i // COLS * (FH + 28); d.rectangle((X, Y, X + FW - 1, Y + 23), fill=COL[num[k] % 2]); d.text((X + 5, Y + 2), k + (f"   {x:.1f} s" if x is not None else ""), fill="black", font_size=17); sh.paste(im, (X, Y + 26))
                sh.save(os.path.join(s.dir, f"sheet_{int(n):02}{'abcdefgh'[q // (COLS * ROWS)]}.jpg"), quality=86)
        cam = s.stage != "final"; T = ["| section | clip | time | length | car no. |" + (" camera |" if cam else "") + " words heard | hints |", "|---" * (8 if cam else 7) + "|"]
        T += [f"| {n} | {k} | {a:.1f}-{b:.1f} | {b - a:.1f} s | {s.shot(k).get('car', '')} |" + (f" {camera(s.shot(k))} |" if cam else "") + f" {s.heard(a, b)} | {'; '.join(H[k])} |" for n, C in s.sec.items() for k, a, b in C]
        G = getattr(sys.modules.get("timeline"), "SHOWS", {}) if cam else {}; T += ["", "Graphics planned on these clips (not in the pictures yet):"] + [f"- {k}: {G[k]}" for k, _, _ in s.shots if k in G] if any(k in G for k, _, _ in s.shots) else []
        script = open("docs/script.txt", encoding="utf-8-sig").read() if s.stage == "plan" and os.path.exists("docs/script.txt") else ""
        rest = "" if len(todo) == len(s.sec) else "\nThe other sections were reviewed before. They are in the shot list so that you know what comes before and after.\n"; end = s.shots[-1][2]
        open(os.path.join(s.dir, "pack.md"), "w", encoding="utf8").write("# First viewer review\n\n" + BRIEF.format(what=WHAT[s.stage], checks="\n".join(f"   - `{k}`: {v}" for k, v in CHECKS.items()), names=", ".join(f'"{k}": "pass or fail"' for k in CHECKS),
            key=key, verdict=verdict.replace("\\", "/"), sections=", ".join(todo)) + rest + f"\n## Shot list ({len(s.shots)} clips, {end:.0f} s)\n\n" + "\n".join(T) + "\n" + (f"\n## Script\n\n{script}" if script else ""))
        print(f"review pack ({s.stage}, sections {', '.join(todo)}): {s.dir}\nStart a NEW sub-agent with only this: \"Read pack.md in this folder and do what it says.\" Don't tell it why the shots are the way they are.\nthen: check {s.stage}"); return 0
    def status(s, say=True):
        o = s.open_(); a = s.st().get("accepted")
        if o and a and a["keys"] == s.keys(): print(f"shot sense check ({s.stage}): accepted, not passed: {a['why']}"); return 0
        if say: print(f"shot sense check ({s.stage}): " + ("PASS, all sections" if not o else f"sections {', '.join(o)} have no passing review as they are now"))
        return 1 if o else 0
    def check(s):
        p = os.path.join(s.dir, "verdict.json"); st = s.st(); K = s.keys(); todo = s.open_()
        if not todo: return s.status()
        if not os.path.exists(p): print(f"shot sense check ({s.stage}): not reviewed yet. Make the pack and give it to a new sub-agent (docs/SHOT_REVIEW.md)"); return 1
        try: v = json.load(open(p, encoding="utf-8-sig"))
        except ValueError as e: print(f"verdict.json is not valid JSON: {e}"); return 1
        if v.get("key") != sha(sorted((n, K[n]) for n in todo)): print(f"shot sense check ({s.stage}): something changed after this review, or it is used up: make a new pack for a new reviewer"); return 1
        S = v.get("sections", {}); bad = [n for n in todo if len(S.get(n, {}).get("teaches", "")) < 10 or any(S[n].get("checks", {}).get(c) not in ("pass", "fail") for c in CHECKS)]
        if bad: print(f"the review is incomplete for sections {', '.join(bad)}: have it finished"); return 1
        F = {n: [f for f in S[n].get("fails", [])] or [dict(check=c, clip="", time="", reason="(no reason given)", fix="") for c in CHECKS if S[n]["checks"][c] == "fail"] for n in todo if S[n].get("verdict") != "pass" or "fail" in S[n]["checks"].values()}
        whole = v.get("overall", {}); lost = [n for n in F if S[n].get("explains", True) and any(S[n]["checks"][c] == "fail" for c in ("place", "cuts", "pace", "big_picture"))]
        if len(lost) > 1: whole["followable"] = False
        if whole.get("followable") is False and not F: print("the reviewer could not follow the whole, but failed no section: ask the reviewer which sections cause it"); return 1
        st["rounds"].append(dict(time=time.strftime("%Y-%m-%d %H:%M"), by=v.get("by", "?"), sections=todo, failed=sorted(F, key=int), fails=F, story=v.get("story", ""), overall=whole))
        for n in todo:
            if n not in F: st["passed"][n] = dict(key=K[n], by=v.get("by", "?"), teaches=S[n]["teaches"], restarts=S[n].get("restarts"))
        s.save(st); weak = "" if v.get("by") == "sub-agent" else f"  (weaker check: by {v.get('by', '?')})"
        if not F: print(f"shot sense check ({s.stage}): PASS{weak}"); return 0
        r = sum(1 for x in st["rounds"] if x["failed"]); print(f"shot sense check ({s.stage}): FAIL in sections {', '.join(sorted(F, key=int))}, round {r} of {ROUNDS}{weak}")
        if whole.get("followable") is False: print("  the video as a whole is hard to follow:", whole.get("why", ""))
        for n in sorted(F, key=int): [print(f"  {n} {f.get('clip', '')} {f.get('time', '')} [{f.get('check', '')}] {f.get('reason', '')}\n      possible fix: {f.get('fix', '')}") for f in F[n]]
        print("redo these the way you think is best, without asking the owner. Then a new pack (only the changed and failed sections) for a new reviewer" if r < ROUNDS else f"{ROUNDS} rounds used: take the best version, run  accept {s.stage} --reason \"what is still weak\"  and tell the owner"); return 1
    def keep(s, o):
        if not o.section or not o.reason: raise SystemExit("keep needs --section N and --reason \"what is really in the picture\"")
        st = s.st(); n = str(o.section)
        if not any(n in x["failed"] for x in st["rounds"]): raise SystemExit(f"section {n} has not failed a review")
        st["passed"][n] = dict(key=s.keys()[n], by="kept by the maker", why=o.reason); st.setdefault("kept", []).append(dict(section=n, reason=o.reason, time=time.strftime("%Y-%m-%d %H:%M"))); s.save(st); print(f"section {n} kept, the reason is in the log: mention it to the owner"); return 0
    def accept(s, o):
        st = s.st()
        if not o.person and sum(1 for x in st["rounds"] if x["failed"]) < ROUNDS: raise SystemExit(f"accept is for after {ROUNDS} failed rounds, or for a person who watched it (--person name)")
        if not (o.person or o.reason): raise SystemExit("say what is still weak: --reason \"...\"")
        st["accepted"] = dict(keys=s.keys(), why=": ".join(x for x in (o.person and f"watched by {o.person}", o.reason) if x), time=time.strftime("%Y-%m-%d %H:%M")); s.save(st); print("accepted" + ("" if o.person else ": tell the owner plainly what is still weak")); return 0
if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("project"); a.add_argument("what", choices=("pack", "check", "status", "keep", "accept")); a.add_argument("stage", choices=STAGES)
    a.add_argument("--section", type=int); a.add_argument("--reason"); a.add_argument("--person"); a.add_argument("--scripts", help="scripts of an older version"); a.add_argument("--video", help="a finished video instead of seg/"); a.add_argument("--out", help="another folder for pack and log"); o = a.parse_args()
    P = Project(o); f = getattr(P, o.what); sys.exit(f(o) if o.what in ("keep", "accept") else f())
