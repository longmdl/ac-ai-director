"""Narration takes from Fish Audio, one per script section:  python scripts/voice/fish_sections.py [1 5]   -> voice/takes/S01_v1.wav, S01_v2.wav ...
Reads docs/tts_text.txt. Key and voice: FISH_KEY and FISH_VOICE in .env (never printed). Each run costs Fish credit; at most 4 takes per section (--more to go on).
env: SPEED (1.0), FISH_MODEL (drama-3)"""
import os, sys, re, glob, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import acd, words
from concurrent.futures import ThreadPoolExecutor
def take(n, text):
    import requests
    v = len(glob.glob(f"voice/takes/S{n:02}_v*.wav")) + 1
    if v > 4 and "--more" not in sys.argv: return f"S{n:02} already has 4 takes (--more for another)"
    body = dict(text=text, format="wav", sample_rate=44100, latency="normal", prosody=dict(speed=float(os.environ.get("SPEED", "1.0"))))
    if acd.fish_voice(): body["reference_id"] = acd.fish_voice()
    for a in range(3):
        r = requests.post("https://api.fish.audio/v1/tts", headers={"Authorization": "Bearer " + acd.fish_key(), "model": os.environ.get("FISH_MODEL", "drama-3")}, timeout=240, json=body)
        if r.status_code != 429: break
        time.sleep(5)
    if not r.ok:
        why = {401: "the key was refused", 402: "no credit left on this Fish account", 403: "this key may not use this voice: a private voice only works with a key of the account that owns it", 404: "voice not found: check FISH_VOICE"}.get(r.status_code, r.text[:160]); return f"S{n:02} FAILED, HTTP {r.status_code}: {why}"
    p = f"voice/takes/S{n:02}_v{v}.wav"; open(p, "wb").write(r.content); d = (len(r.content) - 44) / 2 / 44100; w = len(text.split()); return f"{p} {d:.1f} s, {w / d:.1f} words/s"
if __name__ == "__main__":
    S = words.sections("docs/tts_text.txt"); os.makedirs("voice/takes", exist_ok=True); acd.fish_key(); bad = 0
    if set(S) != set(words.SC): raise SystemExit("docs/tts_text.txt and docs/script.txt have different sections (python scripts/spell.py makes it again)")
    if not acd.fish_voice(): print("FISH_VOICE is empty: using Fish's default voice")
    with ThreadPoolExecutor(3) as ex:
        for o in ex.map(lambda n: take(n, "\n".join(S[n])), [int(x) for x in sys.argv[1:] if x.isdigit()] or list(S)): print(o, flush=True); bad += "FAILED" in o
    raise SystemExit(1 if bad else 0)
