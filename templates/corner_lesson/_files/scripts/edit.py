"""Works out the timeline from timeline.py + the voice. Every clip is one real-time piece of a take, 1:1, never retimed.
python scripts/edit.py   prints it and stops with an error if a clip runs past its take. Works before the voice and the recording exist (as a draft)."""
import json, os, wave, numpy as np, plan, words, facts, mapview, timeline as TL
from timeline import SEC, LEAK
VOICE_DIR = words.VOICE_DIR; SP = words.SP
FPS = 60; LEAD = .25; TAIL = .35; ENDTAIL = .85
def q(t): return round(round(t * FPS) / FPS, 4)
LAST = SEC[-1][0]; SHOTS = []; PIECES = {}; RAW = {}; VO = {}; SECT = {}; T0 = {}; cut = 0.0
if [n for n, _ in SEC] != list(words.SC): raise SystemExit("timeline.py SEC and docs/script.txt have different sections")
for t in sorted({c[1] for _, cl in SEC for c in cl}):      # sorted: comp.py's cache key must not depend on set order
    if t not in plan.S: raise SystemExit(f"timeline.py uses the take \"{t}\", which is not in plan.py")
    T0[t] = json.load(open(f"raw/{t}.json"))["t0"] if os.path.exists(f"raw/{t}.json") else plan.S[t]["t0"]
def _cut(n, c):
    if isinstance(c, (int, float)): return float(c)
    w, k = (c, 0) if isinstance(c, str) else (c[0], c[1] - 1); return words.find(n, w, k)[1] - .06
for n, clips in SEC:
    sp = SP[n][1] - SP[n][0]; SECT[n] = cut; VO[n] = q(cut + (.15 if n == SEC[0][0] else LEAD)); end = q(VO[n] + sp + TL.PAUSE.get(n, ENDTAIL if n == LAST else TAIL))
    for i, take, r0, c in clips:
        if i in RAW: raise SystemExit(f"timeline.py: the clip name \"{i}\" is used twice")
        o1 = end if c is None else q(VO[n] + _cut(n, c)); r0 = round(r0[1] - T0[take] - (o1 - cut if r0[0] == "E" else 0), 4) if isinstance(r0, tuple) else r0; SHOTS.append((i, cut, o1)); PIECES[i] = [(r0, round(r0 + o1 - cut, 4))]; RAW[i] = take; cut = o1
DUO = {}; DT = {}                                        # clip -> (role, take) of the added car, and how many seconds later the clip's own pass is
for i, (role, take) in getattr(TL, "DUO", {}).items():
    if i not in RAW: raise SystemExit(f"timeline.py: DUO names the clip \"{i}\", which does not exist")
    if not (plan.S[RAW[i]].get("locked") and plan.S[take].get("locked")): raise SystemExit(f"DUO {i}: both takes must use map_cam, or the two pictures do not match")
    own = [r for r in facts.PASS if facts.PASS[r][0] == plan.S[RAW[i]]["car"] and abs(facts.t_at(r, mapview.LEVEL) - plan.S[RAW[i]]["t0"]) < 30]
    if not own or own[0] == role: raise SystemExit(f"DUO {i}: the clip must show one pass and DUO name another one")
    T0[take] = json.load(open(f"raw/{take}.json"))["t0"] if os.path.exists(f"raw/{take}.json") else plan.S[take]["t0"]
    DUO[i] = (role, take); DT[i] = float(facts.t_at(own[0], mapview.LEVEL) - facts.t_at(role, mapview.LEVEL))
def duo_start(i, r): return r + T0[RAW[i]] - DT[i] - T0[DUO[i][1]]         # seconds into the second take
END = cut; OVK = {}; SKIP = {}
_p = next(iter(TL.PAUSE), None)                          # the first silent window: AC sound up, no voice
SPINW = MONTAGE = (round(VO[_p] + SP[_p][1] - SP[_p][0], 3), q(VO[_p] + SP[_p][1] - SP[_p][0] + TL.PAUSE[_p])) if _p else (0.0, 0.0)
def word(n, s): return round(VO[n] + s, 3)
TITLE = word(TL.TITLE[0], words.find(*TL.TITLE)[1])
def _quiet():
    """where the 15 s cut stops the voice: the quietest moment between the last word it keeps and the next one"""
    n, j = TL.CUT15; w = words.WT[n]; k = words.chunk_span(n, j - 1)[1]; a = w[k][2] - .06; b = (w[k + 1][1] if k + 1 < len(w) else SP[n][1] - SP[n][0] + .2) + .12; t = (a + b) / 2
    if words.READY:
        with wave.open(f"{VOICE_DIR}/L{n}_v1.wav") as f: y = np.frombuffer(f.readframes(10**9), np.int16).astype(float); sr = f.getframerate()
        on = SP[n][0]; h = int(.03 * sr); g = np.arange(max(0, int((on + a) * sr)), min(len(y) - h, int((on + b) * sr)), int(.005 * sr))
        if len(g): t = (g[int(np.argmin([(y[x:x + h] ** 2).mean() for x in g]))] + h) / sr - on
    return word(n, t)
QMUTE = _quiet(); QEND = round(QMUTE - .1, 3)
def blocked(take, r):
    """camera-gate problems (r = qc/<take>_gates.json) that fall inside the parts of the take this edit uses"""
    U = [(T0[take] + PIECES[i][0][0], T0[take] + PIECES[i][0][1]) for i in RAW if RAW[i] == take]; out = []
    for k, what in (("cam_spans", "the car is hidden"), ("eye_spans", "camera under the road"), ("fly_spans", "camera inside something")):
        if k == "cam_spans" and plan.S[take].get("scene"): continue
        out += [f"{what} at {a - T0[take]:.1f}-{b - T0[take]:.1f} s of the take" for a, b in r.get(k) or [] if any(a < y + .1 and b > x - .1 for x, y in U) or not U]
    return out
def gate(take):
    p = f"qc/{take}_gates.json"; return blocked(take, json.load(open(p))) if os.path.exists(p) else []
def pieces(i, o0=None, o1=None): return PIECES[i]
def start(i): return [a for k, a, b in SHOTS if k == i][0]
def t0(i): return T0[RAW[i]]
if __name__ == "__main__":
    bad = 0
    for i, a, b in SHOTS:
        r0, r1 = PIECES[i][0]; t = RAW[i]; d = plan.S[t]["t1"] - plan.S[t]["t0"]; w = []
        if b - a < .7: w.append("very short clip")
        if r1 > d - .02: w.append(f"RUNS PAST THE TAKE ({d:.2f} s): start earlier, cut earlier, or record a longer take")
        if r0 < .44: w.append("starts too early in the take (AC's replay bar is still on screen): start at .44 s or later")
        if i in DUO:
            q = plan.S[DUO[i][1]]; e = duo_start(i, r0), duo_start(i, r1)
            if e[0] < .1 or e[1] > q["t1"] - q["t0"] - .02: w.append(f"THE SECOND CAR'S TAKE does not cover this clip ({e[0]:.2f} - {e[1]:.2f} s of it)")
        if gate(t): w.append("CAMERA: " + "; ".join(gate(t)[:2]))
        bad += any(x[0].isupper() or x.startswith("starts") for x in w); print(f"{i:6}{a:7.2f} -{b:7.2f} {b - a:5.2f} s  take {t:10} {r0:5.2f} -{r1:5.2f}  replay {t0(i) + r0:8.2f}", *w)
    print(f"END {END:.2f} s, {len(SHOTS)} clips, average {END / len(SHOTS):.2f} s, title at {TITLE:.2f} s, 15 s cut ends its voice at {QMUTE:.2f} s" + ("" if words.READY else "  [DRAFT: no voice yet, times are guesses]"))
    up = sum(b - a for i, a, b in SHOTS if plan.S[RAW[i]].get("above")) / END
    print(f"{up:.0%} of the video is seen from above or wide")
    if END / len(SHOTS) < 5: print("note: many short clips. House rule: about 6 s per clip, one idea = one held shot (docs/CAMERA_GUIDE.md)")
    if up < .4: print("note: little of the video is seen from above. House rule: teach the corner on map_cam, so people can follow the whole line")
    if QMUTE > 14.6: print("the 15 s cut would be cut off mid-sentence: choose an earlier CUT15 in timeline.py"); bad += 1
    import re                                        # the words overlays.py waits for: a wrong one must show up now, not after filming
    for n, w, k in re.findall(r"""when\((\d+), *["']([^"']+)["'](?:, *(\d+))?""", open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "overlays.py"), encoding="utf-8-sig").read()):
        try: words.find(int(n), w, int(k or 0))
        except (KeyError, IndexError, SystemExit) as e: print(f"overlays.py: {e}"); lost = True
    raise SystemExit(1 if (bad and words.READY) or "lost" in globals() else 0)
