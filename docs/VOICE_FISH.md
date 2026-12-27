> For the corner lesson template use `.\acd run <project> voice`; this page explains the service and the older example's scripts. A person's own recording always works in
> place of Fish.

# Voice-over (Fish Audio) and timing

## Voice settings

| | |
|---|---|
| Service | Fish Audio, `POST https://api.fish.audio/v1/tts` |
| Voice | `FISH_VOICE` in `.env`. Public voices the channel has used: `85754f9bd0824b5d9174d4a9ed2696f1` ("Giọng Nam Doanh Nghiệp"), earlier `525d5f98ec9f49cea6a771a7ecf6c8fd` ("Giọng nam trẻ rõ ràng"). **A private voice only works with a key from the account that owns it.** Never clone a person's voice without their consent |
| Model | header `model: drama-3` |
| Free fallback | model `s2.1-pro-free`, only if the user agrees |
| Speed | `prosody.speed = 1.1` (env `SPEED` overrides) |
| Format | wav |
| Text | the user's script **verbatim**, one request per spoken line |

## The API key

Copy `.env.example` to `.env` at the repo root and paste the key after `FISH_KEY=`. `.env` is git-ignored. A key in the environment
(`FISH_API_KEY` or `FISH_KEY`) wins over the file. Never print it, commit it, or copy it into another file or log.

```powershell
cd "<project>\_files"
python scripts\voice\fish_take.py            # all lines -> voice\takes\L{n}_v{k}.wav (k increments, old takes are kept)
python scripts\voice\fish_take.py 3 5        # retake lines 3 and 5
```

## TTS text vs caption text

`voice\tts_text.txt` is the script with only the minimal spelling changes needed for Fish to *say* it right, e.g.
digits as words ("turn một", "một lobby", "2022 – 2023"). Captions always use the original `script.txt`.
Keep one line per spoken line in both files, in the same order.

## Check and time the takes (speech-to-text)

```powershell
python voice\stt.py voice\takes\L1_v1.wav voice\takes\L2_v1.wav ...   # faster-whisper large-v3, CPU int8, Vietnamese
```

Writes `voice\stt\<take>.json` (every word with start/end/probability) and prints the transcript plus low-confidence
words. Compare each transcript with the script: a dropped, doubled or mispronounced word means a retake.
STT spelling of English words is loose ("thơn một" for "turn một", "One Lobby" for "một lobby"); judge by ear on those.

## Assemble the voice track

- Pick one take per line (`TAKE` in `edit.py`; default take 1).
- Decide where each line starts on the output timeline (`VO` in `edit.py`, seconds), leaving room for the montage
  and the picture beats.
- Trim silence at both ends of each take (about 30 ms before onset, 80 ms after), fade 5 ms, place it at its `VO`
  time, normalise the whole track to −0.9 dBFS peak, mono 48 kHz → `voice.wav`.
- Save each line's `[start, end]` in output seconds to `voice_spans.json` (`{"1": [0.15, 2.011], ...}`);
  `caps.py` times the captions from it.
- Working code: `examples/turn1_survival/_files/scripts/vo3.py` and `templates/corner_lesson/_files/scripts/vo3.py`.

## Mix rules

The voice leads, AC's own sound sits underneath (ducked under speech). Music bed: use the user's music pool in `SUM_STYLE_GUIDE.md` ("Music pool").
Loudness target −16 LUFS integrated, −1.5 dBTP. Done by `mix3.py`, see EDIT_QC_DELIVER.md.
