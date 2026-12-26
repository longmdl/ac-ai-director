> **From 25 Dec 2026 the user voices the videos.** Give them a read-along script with pauses; ingest with `voice/ingest_user.py` (see EDIT_QC_DELIVER.md). Fish below is a fallback / timing guide only.

# Voice-over (Fish Audio) and timing

## Voice settings (fixed by the user)

| | |
|---|---|
| Service | Fish Audio, `POST https://api.fish.audio/v1/tts` |
| Voice | `reference_id = 85754f9bd0824b5d9174d4a9ed2696f1` (default from v3, user choice 21 Dec 2026; earlier videos: `525d5f98ec9f49cea6a771a7ecf6c8fd` "Giọng nam trẻ rõ ràng"). `fish_take.py` reads env `FISH_VOICE`. |
| Model | header `model: drama-3` |
| Free fallback | model `s2.1-pro-free` (sample: `turn1_survival\voice_test\sample_s2.1-pro-free.mp3`). Use only if the user OKs it or drama-3 is unavailable |
| Speed | `prosody.speed = 1.1` (env `SPEED` overrides) |
| Format | wav |
| Text | the user's script **verbatim**, one request per spoken line |

## The API key

The user pastes it in chat when a voice-over is needed. It lives **only** in the environment of the shell
that runs the TTS:

```powershell
$env:FISH_KEY = '<paste from the user>'    # this terminal only; never echo it, never write it to any file
cd "<repo>\<project>"
python voice\fish_take.py            # all lines -> voice\takes\L{n}_v{k}.wav (k increments, old takes are kept)
python voice\fish_take.py 3 5        # retake lines 3 and 5
Remove-Item Env:FISH_KEY             # when done
```

Use `turn1_survival\voice\fish_take.py` (reads `FISH_KEY` from the environment). Don't use the older
`hairpin_tap01\source\voice\fish_take.py`: it imports a key helper from another folder.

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
- A complete working example of trimming, splicing parts of two takes and laying lines out is
  `hairpin_tap01\source\voice\cut.py` (it also writes per-word times to `voice\lines.json`). The Turn 1 assembly
  was done the same way, but its script isn't in the folder.

## Mix rules

The voice leads, AC's own sound sits underneath (ducked under speech). No SFX. Music bed: use the user's music pool in `SUM_STYLE_GUIDE.md` ("Music pool").
Loudness target −16 LUFS integrated, −1.5 dBTP. Done by `mix2.py`, see EDIT_QC_DELIVER.md.
