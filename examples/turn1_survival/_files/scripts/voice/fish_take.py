"""Fish voice 525d5f98 (Giong nam tre ro rang) takes of script.txt, one full take per line.
usage: python fish_take.py [line numbers to (re)take, 1-based]   -> voice/takes/L{n}_v{k}.wav"""
import os, sys, glob, requests
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import acd
key = acd.fish_key   # env FISH_API_KEY / FISH_KEY, else .env in the checkout; never printed
HERE = os.path.abspath("voice"); ROOT = os.path.abspath(".")   # run from _files
RID = os.environ.get("FISH_VOICE", "85754f9bd0824b5d9174d4a9ed2696f1"); SPEED = float(os.environ.get("SPEED", "1.1"))
H = {"Authorization": f"Bearer {key()}", "Content-Type": "application/json", "model": "drama-3"}
lines = [l.strip() for l in open(os.path.join(HERE, "tts_text.txt"), encoding="utf8") if l.strip()]
want = [int(x) for x in sys.argv[1:]] or range(1, len(lines) + 1)
T = os.path.join(HERE, os.environ.get("TAKES", "takes")); os.makedirs(T, exist_ok=True)
for n in want:
    v = len(glob.glob(os.path.join(T, f"L{n}_v*.wav"))) + 1
    r = requests.post("https://api.fish.audio/v1/tts", headers=H, timeout=240,
                      json={"text": lines[n - 1], "reference_id": RID, "format": "wav", "prosody": {"speed": SPEED}})
    r.raise_for_status(); p = os.path.join(T, f"L{n}_v{v}.wav"); open(p, "wb").write(r.content); print("take", p, flush=True)