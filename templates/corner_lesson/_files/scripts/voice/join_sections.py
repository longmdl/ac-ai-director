"""Chosen takes -> clean clips the edit uses:  python scripts/voice/join_sections.py [1=2 5=3]   (section=take; default the newest take of each)
Takes: voice/user_raw/01.wav, 02.wav ... (your own recording, any format ffmpeg reads) win over voice/takes/S01_v1.wav ... (Fish).
Only silence outside the speech is trimmed, never a word. Writes <voice_dir>/L{n}_v1.wav and voice/preview.mp3 to listen to."""
import os, sys, re, glob, json, subprocess, wave, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import acd, words
SR = 48000; HOP = 480; D = words.VOICE_DIR; PICK = dict(map(int, a.split("=")) for a in sys.argv[1:] if "=" in a)
P = "voice/picks.json"; old = {int(k): v for k, v in json.load(open(P)).items()} if os.path.exists(P) else {}; old.update(PICK); os.makedirs(D, exist_ok=True)
def save(p, y):
    with wave.open(p, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())
def source(n):
    own = sorted(glob.glob(f"voice/user_raw/{n:02}.*") + glob.glob(f"voice/user_raw/{n}.*"))
    if own and n not in PICK: return own[0], True
    v = old.get(n) or max([int(re.search(r"_v(\d+)", f)[1]) for f in glob.glob(f"voice/takes/S{n:02}_v*.wav")] or [0]); f = f"voice/takes/S{n:02}_v{v}.wav"
    if not os.path.exists(f): raise SystemExit(f"no voice for section {n:02}: record voice/user_raw/{n:02}.wav, or run fish_sections.py {n}")
    return f, False
out = []
for n in words.SC:
    f, own = source(n); flt = ["-af", "highpass=f=70,afftdn=nr=10:nf=-45,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=160"] if own else []
    y = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", f, *flt, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout, np.float32).astype(float)
    m = len(y) // HOP; e = 20 * np.log10(np.sqrt((y[:m * HOP].reshape(m, HOP) ** 2).mean(1)) + 1e-9); q = np.percentile(e, 5); on = np.nonzero(e > max(e.max() - 48, min(q + 9, e.max() - 24)))[0]
    a = max(0, on[0] * HOP - int(.05 * SR)); b = min(len(y), (on[-1] + 1) * HOP + int(.12 * SR)); y = y[a:b].copy()
    k = int(.03 * SR); y[:k] *= np.linspace(0, 1, k); k = int(.04 * SR); y[-k:] *= np.linspace(1, 0, k); y *= 10 ** (-20 / 20) / np.sqrt((y[np.abs(y) > .01 * np.abs(y).max()] ** 2).mean())
    c = np.concatenate([np.zeros(int(.08 * SR)), y, np.zeros(int(.22 * SR))]); save(f"{D}/L{n}_v1.wav", c); out += [c, np.zeros(int(.3 * SR))]; print(f"section {n:02}: {f}  {len(c) / SR:.1f} s")
json.dump(old, open(P, "w")); save("voice/_preview.wav", np.concatenate(out))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "voice/_preview.wav", "-af", "loudnorm=I=-16:TP=-1.5", "-ar", "48000", "-b:a", "192k", "voice/preview.mp3"], check=True); os.remove("voice/_preview.wav"); print("listen: voice/preview.mp3")
