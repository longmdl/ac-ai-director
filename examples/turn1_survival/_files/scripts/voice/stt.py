"""faster-whisper large-v3 STT of takes, word timestamps -> voice/stt/<take>.json and printed text."""
import sys, os, json
from faster_whisper import WhisperModel
m = WhisperModel("large-v3", device="cpu", compute_type="int8")
os.makedirs("voice/stt", exist_ok=True)
for p in sys.argv[1:]:
    segs, info = m.transcribe(p, language="vi", word_timestamps=True, beam_size=5, vad_filter=False)
    words = [dict(w=w.word.strip(), s=round(w.start, 3), e=round(w.end, 3), p=round(w.probability, 2)) for s in segs for w in s.words]
    json.dump(words, open(f"voice/stt/{os.path.basename(p)[:-4]}.json", "w", encoding="utf8"), ensure_ascii=False)
    print(os.path.basename(p), "|", " ".join(w["w"] for w in words), "| low:", [w["w"] for w in words if w["p"] < 0.5])