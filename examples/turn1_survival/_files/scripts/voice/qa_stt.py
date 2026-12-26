"""Voice QA, transcription half (run with the faster-whisper env, CPU int8):
  <voice_py> scripts/voice/qa_stt.py voice/takes_v6
Transcribes the last 3 s of every take L{n}_v1.wav (with word times) -> <takes>/qa_stt.json. scripts/voice_qa.py reads it and
fails a line whose last script word is not heard complete inside the clip.
A take whose file (size + mtime) is unchanged since the last run keeps its saved transcription (QA_STT_FULL=1 redoes all)."""
import sys, os, json, subprocess, numpy as np
from faster_whisper import WhisperModel
D = sys.argv[1]; m = None; out = {}
try: old = {} if os.environ.get("QA_STT_FULL") == "1" else json.load(open(f"{D}/qa_stt.json", encoding="utf8"))
except (OSError, ValueError): old = {}
reused = 0
for f in sorted(os.listdir(D)):
    if not (f.startswith("L") and f.endswith("_v1.wav")): continue
    st = os.stat(f"{D}/{f}"); key = f"{st.st_size}:{st.st_mtime_ns}"
    if old.get(f[1:-7], {}).get("key") == key: out[f[1:-7]] = old[f[1:-7]]; reused += 1; continue
    if m is None: m = WhisperModel("small", device="cpu", compute_type="int8")
    y = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", f"{D}/{f}", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32)
    t0 = max(0, len(y) - 3 * 16000); segs, _ = m.transcribe(y[t0:], language="vi", word_timestamps=True, beam_size=5)
    out[f[1:-7]] = dict(dur=len(y) / 16000, words=[[w.word.strip(), round(t0 / 16000 + w.start, 3), round(t0 / 16000 + w.end, 3)] for s in segs for w in s.words], key=key)
json.dump(out, open(f"{D}/qa_stt.json", "w", encoding="utf8"), ensure_ascii=False, indent=0); print("qa_stt", D, len(out), f"({reused} unchanged takes reused)")
