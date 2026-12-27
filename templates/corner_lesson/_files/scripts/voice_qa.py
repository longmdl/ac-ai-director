"""MANDATORY voice QA gate + timeline lint (same weight as the overlay QA gate). Exits 1 on any FAIL; deliver2.py and
premiere_build.py refuse to run until it passes. Report: qc/voice_qa.json (or qc/voice_qa_<dir>.json in clips mode).

  python scripts/voice_qa.py                 # clips gate on edit.VOICE_DIR + full timeline lint incl. Premiere (run it after the
                                             # Premiere build: it also checks prproj_fresh)
  python scripts/voice_qa.py prebuild        # everything except prproj_fresh (premiere_build.py runs this)
  python scripts/voice_qa.py deliver         # clips gate + timeline lint without the Premiere checks (deliver2.py runs this)
  python scripts/voice_qa.py clips <takes>   # clips gate only, on any takes folder (e.g. an old version)
  python scripts/voice_qa.py timeline        # timeline lint only

Run the transcription half first whenever the takes change (faster-whisper env):
  <voice_py> scripts/voice/stt_words.py

CLIP GATE, every L{n}_v1.wav (energy on <takes>/raw/ when present, i.e. the same cut before cleaning):
  tail_energy  RMS of the last 50 ms <= clip noise floor + 6 dB      (still speaking when cut)
  tail_len     >= 150 ms from the last voiced frame to the clip end
  head_len     >= 50 ms from the clip start to the first voiced frame
  fades        first/last 5 ms of the delivered clip below 2 % of its peak (no hard cut)
  last_word    the line's last script word is heard (diacritics ignored, fuzzy >= 0.6) among the last 3 words whisper hears
               in the clip, and it ends >= 50 ms before the clip end
TIMELINE LINT (edit.py + vo3.py output + mix stems + Premiere XML/project):
  trim         vo3's placement window [on-.05, off+.2] keeps every voiced frame of the take
  overlap      a line's speech ends before the next line's placed clip starts
  end          the last line's speech ends >= 150 ms before edit.END
  voice_stem   audio/voice.wav holds each line's last 0.4 s of speech untouched (corr >= 0.98, gain within 1 dB of the line's first 0.4 s)
  masking      in each line's last 0.4 s, AC sound + SFX (+ music) stay >= 3 dB under the voice
  mix          audio/mix.wav still carries the voice there (corr with the voice >= 0.5)
  cut15        the 15 s cut's VO mute point falls in a pause (voice below -40 dBFS)
  premiere     XML voice clips enabled, full length, pointing at premiere_media/audio/voice.wav (= audio/voice.wav up to the mix gain);
               the RAW reference disabled; ../<name>.prproj not older than the XML
"""
import os, sys, json, re, wave, difflib, unicodedata, numpy as np, acd
NAME = acd.project("name", "video")
SR = 48000; HOP = 480
R = {"checks": [], "fail": 0}
def chk(scope, name, ok, detail):
    R["checks"].append(dict(scope=scope, check=name, ok=bool(ok), detail=detail)); R["fail"] += (not ok)
    if not ok: print(f"FAIL {scope} {name}: {detail}")
def rd(p, mono=True):
    with wave.open(p) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, w.getnchannels()).astype(np.float64) / 32768
        assert w.getframerate() == SR, p
    return a.mean(1) if mono else a
def fdb(y):
    n = len(y) // HOP * HOP
    return 20 * np.log10(np.sqrt(np.add.reduceat(y[:n] ** 2, np.arange(0, n, HOP)) / HOP) + 1e-9) if n else np.array([-180.])
def floor(e):
    nz = e[e > -150]; return np.percentile(nz, 10) if len(nz) else -90
def norm(w):
    w = unicodedata.normalize("NFD", w.lower().replace("đ", "d")); return re.sub(r"^gi(?=[aeouy])", "d", re.sub(r"[^a-z0-9]", "", "".join(c for c in w if unicodedata.category(c) != "Mn")))   # gi- and d- sound the same: giay = day
def script_lines():
    import words; return [words.SC[n] for n in sorted(words.SC)]
def voiced(e, nf): return np.nonzero(e > nf + 10)[0]

def clips(D):
    lines = script_lines(); stt_p = f"{D}/qa_stt.json"
    stt = json.load(open(stt_p, encoding="utf8")) if os.path.exists(stt_p) else None
    takes = sorted((int(f[1:-7]), f) for f in os.listdir(D) if re.fullmatch(r"L\d+_v1\.wav", f))
    chk(D, "count", len(takes) == len(lines), f"{len(takes)} takes for {len(lines)} script lines")
    newest = max(os.path.getmtime(f"{D}/{f}") for _, f in takes)
    chk(D, "stt_fresh", stt is not None and os.path.getmtime(stt_p) >= newest, "run scripts/voice/stt_words.py first" if stt is None else "qa_stt.json older than the takes: rerun scripts/voice/stt_words.py")
    for n, f in takes:
        sc = f"L{n}"; y = rd(f"{D}/{f}"); e_src = rd(f"{D}/raw/{f}") if os.path.exists(f"{D}/raw/{f}") else y
        e = fdb(e_src); nf = floor(e); v = voiced(e, nf); dur = len(e_src) / SR
        last50 = 20 * np.log10(np.sqrt((e_src[-int(.05 * SR):] ** 2).mean()) + 1e-9)
        chk(sc, "tail_energy", last50 <= nf + 6, f"last 50 ms {last50:.1f} dB vs floor {nf:.1f} dB")
        tail = dur - (v[-1] + 1) * HOP / SR if len(v) else 0; head = v[0] * HOP / SR if len(v) else 0
        chk(sc, "tail_len", tail >= .15, f"{tail * 1000:.0f} ms after the last voiced frame")
        chk(sc, "head_len", head >= .05, f"{head * 1000:.0f} ms before the first voiced frame")
        pk = np.abs(y).max() + 1e-9; k = int(.005 * SR)
        chk(sc, "fades", np.abs(y[:k]).max() <= .02 * pk and np.abs(y[-k:]).max() <= .02 * pk,
            f"head {np.abs(y[:k]).max() / pk:.3f}, tail {np.abs(y[-k:]).max() / pk:.3f} of peak")
        if stt is not None and n <= len(lines):
            want = norm(lines[n - 1].split()[-1]); heard = stt.get(str(n), {}).get("words", [])
            hit = [w for w in heard[-3:] if difflib.SequenceMatcher(None, norm(w[0]), want).ratio() >= .6]
            ok = bool(hit) and hit[-1][2] <= dur - .05
            chk(sc, "last_word", ok, f"script '{lines[n - 1].split()[-1]}' / heard: {' '.join(w[0] for w in heard[-4:])}"
                + (f" (ends {hit[-1][2]:.2f} of {dur:.2f} s)" if hit else ""))

def timeline(premiere=True, prproj=True):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import edit
    D = edit.VOICE_DIR; vo = rd("audio/voice.wav"); spans = json.load(open("data/voice_spans.json"))
    lines = sorted(edit.SP); placed = {}
    stems = [p for p in ("../premiere_media/audio/ac_sound.wav", "../premiere_media/audio/sfx.wav", "../premiere_media/audio/music.wav") if os.path.exists(p)]
    other = sum(rd(p)[:len(vo)] if len(rd(p)) >= len(vo) else np.pad(rd(p), (0, len(vo) - len(rd(p)))) for p in stems)
    mix = rd("audio/mix.wav")
    for n in lines:
        sc = f"L{n}"; on, off = edit.SP[n]; t = rd(f"{D}/L{n}_v1.wav"); e = fdb(rd(f"{D}/raw/L{n}_v1.wav") if os.path.exists(f"{D}/raw/L{n}_v1.wav") else t)
        nf = floor(e); v = voiced(e, nf); a = max(0, on - .05); b = min(len(t) / SR, off + .2)
        vs, ve = v[0] * HOP / SR, (v[-1] + 1) * HOP / SR
        chk(sc, "trim", vs >= a - .01 and ve <= b + .01, f"speech {vs:.2f}-{ve:.2f} s, placed window {a:.2f}-{b:.2f} s")
        p0 = edit.VO[n] - .05 - (on - .05 - a); placed[n] = (edit.VO[n] - .05, edit.VO[n] - .05 + (b - a), edit.VO[n] + (ve - on))
        # last 0.4 s of speech: voice.wav must equal the take there, and stay on top of the bed
        w0, w1 = ve - .4, ve; T0 = edit.VO[n] + (w0 - on)
        i0, i1 = int(T0 * SR), int((T0 + .4) * SR); ref = t[int(w0 * SR):int(w0 * SR) + (i1 - i0)]
        seg = vo[i0:i1] if i1 <= len(vo) else np.zeros(0)
        if len(seg) == len(ref) and len(ref):
            h0 = int((edit.VO[n] + (vs - on)) * SR); hr = t[int(vs * SR):int(vs * SR) + int(.4 * SR)]   # first 0.4 s = reference gain
            g0 = 20 * np.log10((vo[h0:h0 + len(hr)].std() + 1e-9) / (hr.std() + 1e-9))
            c = np.corrcoef(seg, ref)[0, 1]; g = 20 * np.log10((seg.std() + 1e-9) / (ref.std() + 1e-9)) - g0   # end vs start of the line
            chk(sc, "voice_stem", c >= .98 and abs(g) <= 1, f"corr {c:.3f}, level {g:+.2f} dB at {T0:.2f}-{T0 + .4:.2f} s")
            ov = other[i0:i1] if not np.isscalar(other) else np.zeros_like(seg)
            m = 20 * np.log10((seg.std() + 1e-9) / (ov.std() + 1e-9))
            chk(sc, "masking", m >= 3, f"voice {m:+.1f} dB over AC+SFX in its last 0.4 s")
            cm = np.corrcoef(mix[i0:i1], seg)[0, 1] if i1 <= len(mix) else 0
            chk(sc, "mix", cm >= .5, f"mix/voice corr {cm:.2f}")
        else: chk(sc, "voice_stem", False, f"last words at {T0:.2f} s fall outside voice.wav ({len(vo) / SR:.2f} s)")
    for n, m in zip(lines, lines[1:]):
        chk(f"L{n}", "overlap", placed[n][2] <= placed[m][0] + .005, f"speech ends {placed[n][2]:.2f} s, L{m} placed at {placed[m][0]:.2f} s")
    chk(f"L{lines[-1]}", "end", placed[lines[-1]][2] + .15 <= edit.END, f"speech ends {placed[lines[-1]][2]:.2f} s, END {edit.END:.2f} s")
    if hasattr(edit, "QEND"):
        q = edit.QEND + .1; s = vo[int((q - .03) * SR):int(q * SR)]; lv = 20 * np.log10(np.sqrt((s ** 2).mean()) + 1e-9)
        chk("cut15", "cut15", lv <= -40, f"VO mute at {q:.2f} s, voice {lv:.1f} dBFS in the 30 ms before")
    if not premiere: return
    # Premiere
    X = [p for p in os.listdir("premiere_xml") if p.startswith(NAME + "_") and p.endswith(".xml")]
    xp = max((f"premiere_xml/{p}" for p in X), key=os.path.getmtime) if X else None
    if xp:
        x = open(xp, encoding="utf8").read(); nfr = round(len(vo) / SR * edit.FPS) if hasattr(edit, "FPS") else round(len(vo) / SR * 60)
        for side in ("L", "R"):
            blk = re.search(r"<clipitem id=\"[^\"]+\"><name>voice \(cleaned\) " + side + r"</name>(.*?)</clipitem>", x, re.S)
            mm = blk and re.search(r"<enabled>(\w+)</enabled><duration>(\d+)</duration>.*?<start>(\d+)</start><end>(\d+)</end><in>(\d+)</in>.*?<file id=\"([^\"]+)\"", blk.group(1), re.S)
            fe = mm and re.search(r"<file id=\"" + re.escape(mm.group(6)) + r"\"><name>[^<]*</name><pathurl>([^<]+)</pathurl>", x)
            ok = bool(mm and fe) and mm.group(1) == "TRUE" and abs(int(mm.group(2)) - nfr) <= 1 and mm.group(3) == "0" and mm.group(5) == "0" and fe.group(1).endswith("premiere_media/audio/voice.wav")
            chk("premiere", f"xml_voice_{side}", ok, f"{xp}: " + (f"enabled {mm.group(1)}, {mm.group(2)} frames (voice.wav {nfr}), start {mm.group(3)}, in {mm.group(5)}, file {fe.group(1)[-40:] if fe else 'unresolved'}" if mm else "voice clip missing"))
        raw = re.findall(r"<name>voice RAW[^<]*</name><enabled>(\w+)</enabled>", x)
        chk("premiere", "xml_raw_off", all(r == "FALSE" for r in raw), f"RAW reference enabled flags {raw}")
        pm = "../premiere_media/audio/voice.wav"; ok = os.path.exists(pm)
        if ok:   # mix3 writes the stem gain-matched to the mix: same audio, any constant gain
            q = rd(pm); n = min(len(q), len(vo)); ok = abs(len(q) - len(vo)) <= 1 and np.corrcoef(q[:n:4], vo[:n:4])[0, 1] >= .999      # one sample: the video's length does not always end on a whole one
        chk("premiere", "media_voice", ok, "premiere_media/audio/voice.wav must be audio/voice.wav (gain-matched), same length")
        pj = f"../{NAME}.prproj"
        if prproj and os.path.exists(pj): chk("premiere", "prproj_fresh", os.path.getmtime(pj) >= os.path.getmtime(xp), "rebuild the Premiere project (premiere_build.py) after the XML changed")
    else: chk("premiere", "xml", False, "no premiere_xml/*.xml")

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"; os.makedirs("qc", exist_ok=True)
    if mode == "clips": D = sys.argv[2]; clips(D); out = f"qc/voice_qa_{os.path.basename(os.path.normpath(D))}.json"
    else:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import edit
        if mode in ("all", "deliver", "prebuild"): clips(edit.VOICE_DIR)
        timeline(premiere=(mode != "deliver"), prproj=(mode != "prebuild")); out = f"qc/voice_qa{'_' + mode if mode != 'all' else ''}.json"
    json.dump(R, open(out, "w", encoding="utf8"), ensure_ascii=False, indent=1)
    print(f"voice QA: {len(R['checks']) - R['fail']} pass, {R['fail']} FAIL -> {out}")
    sys.exit(1 if R["fail"] else 0)
