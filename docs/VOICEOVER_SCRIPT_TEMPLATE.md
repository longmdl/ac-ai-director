# Read-along voice-over script (template)

Give this to whoever records the voice-over. One numbered line = one audio file, `01.wav`, `02.wav`, ... in `voice/user_raw/`
(any format ffmpeg reads; mono or stereo, 44.1/48 kHz). Or record one long file and let `scripts/voice/split_user.py` cut it.

**How to record**
- Quiet room, phone or USB mic 15 to 20 cm away, same distance and level for every line.
- Leave **1 second of silence before and after** each line, and don't clip the last word: the voice QA gate fails a take whose
  last word ends less than 50 ms before the end of the file, or whose tail is still loud.
- Read the words exactly as written: captions are checked word-for-word against `docs/script.txt`.
- Pauses: `/` = short breath (about 0.3 s), `//` = full stop (about 0.8 s). They're for the reader, not part of the captions.
- Numbers are spelled the way you say them (in `voice/tts_text.txt` only, e.g. "turn một"); captions keep the digits.

| # | Section | Line (read exactly) | Mood / speed |
|---|---|---|---|
| 01 | Hook | ... | punchy, fast |
| 02 | Hook | ... / ... | |
| 03 | Fact | ... // ... | calm, clear |
| 04 | Title | ... | rising |
| 05 | Mistake 1 | ... | |
| 06 | Fix 1 | ... | |
| 07 | Mistake 2 | ... | |
| 08 | Fix 2 | ... | |
| 09 | Mistake 3 | ... | |
| 10 | Fix 3 | ... | |
| 11 | Mistake 4 | ... | |
| 12 | Fix 4 | ... | |
| 13 | Recap | ... | warm |
| 14 | Outro / CTA | ... | smile |

The finished example is `examples/turn1_survival/_files/docs/script_v6.txt` (14 lines, 137 s video).

**After recording** (from `_files`):
```
python scripts/voice/cut_source.py voice/user_raw voice/takes   # cut at real pauses, never at whisper word times
<voice_py> scripts/voice/qa_stt.py voice/takes                  # transcribe each take's last 3 s
python scripts/voice_qa.py clips voice/takes                    # MANDATORY gate: clipped ends, fades, last word heard
```
