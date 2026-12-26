"""Voice-over read in ONE continuous take with no gaps between sections (v6 friend's read): cut each script line straight
from the source recording at word boundaries found by split_user.py (source_words.json + split.json), instead of re-transcribing
each split file (that left the previous line's last words at the head of the next take).
Per line: cut at the real pauses in the audio (see pause_after), 30/40 ms fades, then the ingest_user.py cleaning chain
and loudness match. Writes VO_OUT/L{n}_v1.wav, raw/L{n}_v1.wav (same cut, unprocessed), stt/L{n}_v1.json (source words, shifted), speech.json.
usage (from _files): python scripts/voice/cut_source.py voice/user_raw_v6 voice/takes_v6"""
import sys, os, json, subprocess, numpy as np
RAW, OUT = sys.argv[1], sys.argv[2]; SR = 48000
for d in ("", "raw", "stt"): os.makedirs(os.path.join(OUT, d), exist_ok=True)
W = json.load(open(f"{RAW}/source_words.json", encoding="utf8")); S = json.load(open(f"{RAW}/split.json", encoding="utf8"))
src = [os.path.join(RAW, "source", f) for f in os.listdir(os.path.join(RAW, "source")) if f.lower().endswith((".wav", ".m4a", ".mp3"))][0]
x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout, np.float32)
first = {d["line"]: (d["start"] + .3 if d["start"] > 0 else 0.0) for d in S}; last = {d["line"]: d["end"] - .35 for d in S}
# Whisper glues each line's last word to the next line's first word (no gap), and its word ends come 0.07-0.35 s early, so
# cutting at the word end clipped the last syllable (v6 review). Boundaries now come from the audio itself: the first real
# pause (>= 60 ms below noise floor + 10 dB) that starts after the transcribed last word. The line keeps up to 0.22 s of that
# pause as its tail (40 ms fade-out); the next line starts up to 80 ms before the pause ends (30 ms fade-in).
HOP = 480; nf = len(x) // HOP * HOP
edb = 20 * np.log10(np.sqrt(np.add.reduceat(x[:nf] ** 2, np.arange(0, nf, HOP)) / HOP) + 1e-9)
TH = np.percentile(edb, 10) + 10; low = edb < TH
def pause_after(t, look=0.8, minlen=6):
    i = int((t - .05) * 100); stop = min(len(low) - 1, int((t + look) * 100))
    while i < stop:
        if low[i]:
            j = i
            while j < len(low) - 1 and low[j]: j += 1
            if j - i >= minlen: return i / 100, j / 100
            i = j
        else: i += 1
    return None
w_lo, w_hi = dict(first), dict(last)   # whisper's own line spans: used only to pick each line's words
cut_a, cut_b = {}, {}
for d in S:
    n = d["line"]; look = 0.8 if n + 1 in first else 3.0
    g = pause_after(last[n], look, minlen=12) or pause_after(last[n], look, minlen=6)   # prefer a 120 ms pause (a final stop
    # consonant such as "khác" makes a short dip inside the word), else the first 60 ms one
    if g is None: g = (last[n] + .1, last[n] + .1 + (.3 if n + 1 not in first else .06))
    gs, ge = g; last[n] = gs                                   # real end of speech
    cut_b[n] = gs + min(.22, .6 * (ge - gs)) if n + 1 in first else gs + .25
    if n + 1 in first:
        cut_a[n + 1] = max(cut_b[n], ge - .08); first[n + 1] = ge   # real start of the next line's speech
cut_a[S[0]["line"]] = 0.0
AF = "highpass=f=80,afftdn=nr=10:nf=-50,deesser=i=0.4,acompressor=threshold=-22dB:ratio=3:attack=8:release=120:makeup=2,equalizer=f=6500:t=q:w=2:g=-2,loudnorm=I=-19:TP=-2:LRA=9"
sp = {}
def wav(path, y):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-c:a", "pcm_s16le", path], input=y.astype(np.float32).tobytes())
for d in S:
    n = d["line"]; a, b = cut_a[n], cut_b[n]
    y = x[int(a * SR):int(b * SR)].copy(); fi, fo = int(.03 * SR), int(.04 * SR)
    if a > 0: y[:fi] *= np.linspace(0, 1, fi)
    y[-fo:] *= np.linspace(1, 0, fo)
    # guarantee >= 80 ms of head and >= 220 ms of tail around the speech (voice_qa.py gate), padding with silence where the
    # read runs straight into the next line
    fr = 20 * np.log10(np.sqrt(np.add.reduceat(y[:len(y) // HOP * HOP] ** 2, np.arange(0, len(y) // HOP * HOP, HOP)) / HOP) + 1e-9)
    vo = np.nonzero(fr > TH)[0]; v0, v1 = vo[0] * HOP / SR, (vo[-1] + 1) * HOP / SR      # voiced span inside the cut
    pre = max(0., .08 - v0); post = max(0., .22 - (len(y) / SR - v1))
    y = np.concatenate([np.zeros(int(pre * SR)), y, np.zeros(int(post * SR))]); a -= pre
    wav(f"{OUT}/raw/L{n}_v1.wav", y); dst = f"{OUT}/L{n}_v1.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{OUT}/raw/L{n}_v1.wav", "-af", AF, "-ar", str(SR), dst])
    I = float([l for l in subprocess.run(["ffmpeg", "-hide_banner", "-i", dst, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr.splitlines() if l.strip().startswith("I:")][-1].split()[1])
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", dst, "-af", f"volume={-16.5 - I:.2f}dB,alimiter=limit=0.84:attack=3:release=60:level=disabled,aresample={SR}", "-c:a", "pcm_s16le", dst + ".tmp.wav"]); os.replace(dst + ".tmp.wav", dst)
    ws = [dict(w=w["w"], s=round(w["s"] - a, 3), e=round(w["e"] - a, 3)) for w in W if w_lo[n] - .02 <= w["s"] < w_hi[n] - .01]
    json.dump(ws, open(f"{OUT}/stt/L{n}_v1.json", "w", encoding="utf8"), ensure_ascii=False)
    sp[str(n)] = [round(first[n] - a, 3), round(last[n] - a, 3)]
    print(n, f"{a:.2f}-{b:.2f}", "words", len(ws), ws[0]["w"] if ws else "", "...", ws[-1]["w"] if ws else "")
json.dump(sp, open(f"{OUT}/speech.json", "w"))
