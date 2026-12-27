"""Word times of every voice clip, and a check of what was really said against the script. Needs faster-whisper (voice_py in acd_config.ini):
  <voice_py> scripts/voice/stt_words.py     -> <voice_dir>/stt/L{n}_v1.json, speech.json, qa_stt.json   (unchanged clips are skipped)
Speech recognition runs on this PC only; it never makes a voice. env STT_MODEL: large-v3 (best, 3 GB download once), medium, small"""
import sys, os, re, json, difflib, wave, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import acd, words
D = words.VOICE_DIR; os.makedirs(D + "/stt", exist_ok=True); MODEL = os.environ.get("STT_MODEL") or acd.get("stt_model", "large-v3"); m = None
def load(p, d):
    try: return json.load(open(p, encoding="utf8"))
    except (OSError, ValueError): return d
QA = load(f"{D}/qa_stt.json", {}); out = {}; sp = {}; low = []
T = words.sections("docs/tts_text.txt") if os.path.exists("docs/tts_text.txt") else {}
for n in words.SC:
    p = f"{D}/L{n}_v1.wav"; st = os.stat(p); key = f"{st.st_size}:{st.st_mtime_ns}:{MODEL}"; sj = f"{D}/stt/L{n}_v1.json"
    with wave.open(p) as w: y = np.frombuffer(w.readframes(10**9), np.int16).astype(float) / 32768; sr = w.getframerate()
    h = sr // 100; k = len(y) // h; e = 20 * np.log10(np.sqrt((y[:k * h].reshape(k, h) ** 2).mean(1)) + 1e-9); nz = e[e > -150]; v = np.nonzero(e > np.percentile(nz, 10) + 10)[0]; sp[n] = [round(max(.05, v[0] * h / sr), 2), round((v[-1] + 1) * h / sr, 2)]
    if QA.get(str(n), {}).get("key") == key and os.path.exists(sj): W = json.load(open(sj, encoding="utf8"))
    else:
        if m is None:
            try: from faster_whisper import WhisperModel
            except ImportError: raise SystemExit("faster-whisper is not in this Python: use the voice_py one (python pipeline/tools/setup.py voice-tools)")
            print(f"loading {MODEL} (the first time it is downloaded)", flush=True); m = WhisperModel(MODEL, device="cpu", compute_type="int8", cpu_threads=int(os.environ.get("THREADS", "6")))
        g, _ = m.transcribe(p, language=acd.project("language", "vi"), word_timestamps=True, beam_size=5, condition_on_previous_text=False); W = [dict(w=w.word.strip(), s=round(w.start, 2), e=round(w.end, 2), p=round(w.probability, 2)) for s in g for w in s.words]
        json.dump(W, open(sj, "w", encoding="utf8"), ensure_ascii=False)
    out[str(n)] = dict(dur=len(y) / sr, words=[[w["w"], w["s"], w["e"]] for w in W], key=key)
    N = lambda t: [words.N(x) for x in t.split() if words.N(x)]; h1 = N(" ".join(w["w"] for w in W)); r = max(difflib.SequenceMatcher(None, N(t), h1, autojunk=False).ratio() for t in (words.SC[n], " ".join(T.get(n, [words.SC[n]]))))
    print(f"section {n:02}: {100 * r:.0f} % of the words heard as written", *([" <<< listen to it: maybe a word is wrong or missing"] if r < .85 else []), flush=True); low += [n] if r < .6 else []
json.dump(sp, open(f"{D}/speech.json", "w")); json.dump(out, open(f"{D}/qa_stt.json", "w", encoding="utf8"), ensure_ascii=False, indent=0)
if low: raise SystemExit(f"sections {low} do not sound like the script: make them again, or fix docs/script.txt")
