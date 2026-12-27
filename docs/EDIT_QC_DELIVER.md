# Edit, QC, deliver, clean up

All text styling comes from `sum_style` and [SUM_STYLE_GUIDE.md](SUM_STYLE_GUIDE.md). Read the guide fully before
editing. The scripts named here are in `turn1_survival\`; copy and adapt them.

## The house style in one screen

| | |
|---|---|
| Canvas | 1080x1920, 60 fps, BT.709, tagged (`S.FFMPEG_TAGS` on every encode, or the yellow turns green on phones) |
| Captions | **Alexandria Bold 46 px, yellow `#D1DD29`, black 3 px outline + drop shadow (+3,+4), centred at y = 960** (screen centre, clear of the TikTok UI). Sentence chunks of 1–2 lines, hard cut on/off, no box, no karaoke, no emoji. `S.caption(img, "line 1|line 2")` |
| Titles | Inter Black ALL CAPS, 200 px, yellow, 8 px outline + hard shadow, centred around y ≈ 700, pop 1.25 → 1 in 0.15 s. `S.title(img, ["4 LỖI SAI", "Ở TURN 1"])` |
| Section headers | top third (y ≈ 300): "LỖI n" white for mistakes, "CÁCH SỬA" yellow for fixes, Roboto Bold 50 px white sub-line. `S.header(...)` |
| On-car labels | Roboto Black ~42 px, yellow for good examples, white + red pointer line for mistakes, kept out of y 870–1080. `S.label(...)` |
| Keep (user likes them) | car-tracking pointer lines/dots, telemetry cards (speed/brake/throttle, the 36/44 counter, braking-speed card, P-start → P-now). Their text uses the SUM fonts/yellow; the dark panels stay |
| End card | last 5–7 s: blurred last shot at 45 % brightness, logo, credits (Roboto Light Italic), social icons. `S.endcard_bg(frame)` + `S.endcard(img, logo, credits=[...])`. Credits only what's true: "Footage: Assetto Corsa replay", "Track: ...", names only if the user gives them |
| Safe area | all text between y = 160 and y = 1600 |
| Pacing | hard cuts, average shot 2.3–3.6 s (lesson videos: about 6 s, held, mainly from above, see CAMERA_GUIDE.md), hook = narration over chaotic racing from frame 1, no title card at the start |
| Sound | voice leads, AC's own sound under it, no SFX, no slow-mo |
| Words | "Shanghai" not "Thượng Hải" in graphics; never name a driver who makes a mistake |

## Steps

1. **Timeline, `edit.py`.** `SHOTS = [(id, out0, out1), ...]` (output seconds), `SKIP` (seconds dropped from the head of a
   raw shot), `END`, `VO` (speech start per line), `TAKE` (take per line), `MONTAGE` (opening montage window).
   Replay time of an output frame = `t0 + (out − out0) + skip`.
2. **Captions, `caps.py`.** `CH[n]` splits spoken line n into chunks (`|` = line break). It asserts the chunks join
   back to `script.txt` exactly, then times them across `voice_spans.json` by character count. `python caps.py`
   must print `N captions ok`.
3. **Compose, `comp.py`.** For each shot: read `raw\<id>.mkv`, centre-crop 9:16 below the marker strip, scale to
   1080x1920, light contrast LUT, then draw that shot's overlay function (`o_<shot>`: headers, labels, pointer lines
   projected with the pose timeline from `raw\<id>.json`, telemetry cards from `race.pkl`) and the caption, and encode
   `seg\<id>.mkv` (x264 crf 15, `S.FFMPEG_TAGS`).
   ```powershell
   python comp.py                    # all shots, or: python comp.py s05_weave s06_hold
   python comp.py stills 12.5 43 71  # full-res stills at output times -> qc\comp5\*.jpg (check before a full render)
   ```
4. **Audio, `mix2.py`.** Builds `bed.wav` from each shot's AC sound (gain-matched per shot, 0.25 s crossfades,
   louder in the montage), then mixes `voice.wav` on top with sidechain ducking and two-pass `loudnorm` to
   −16 LUFS / −1.5 dBTP → `mix.wav`, and prints the `ebur128` summary.
5. **Deliver, `deliver2.py`.** Concats `seg\*.mkv` + `mix.wav` → `final.mp4` (x264 slow crf 17, BT.709 tags, AAC 256k,
   faststart); a 15 s cut `cut15.mp4` (hook + montage + the question/title, own mix); `captions.srt` from `CAPS`;
   720p previews in `previews\`.
6. **Thumbnail, `th.py`.** `python th.py FRAME.jpg thumbnail.jpg --lines "HOOK|LINE" --colors "#D1DD29|#ffffff" --arrow x1,y1,x2,y2`
   (portrait frame gives 1080x1920; keep text inside y 900–1600). Use a clean frame (no captions).
7. **Social captions.** `social media captions.txt`: TikTok/Reels/Shorts text in Vietnamese, a YouTube title, a 15 s hook,
   hashtags (`#simracing #assettocorsa ... #SUM #SaigonUnitedMotorsport`). Follow `turn1_survival\previews\social media captions.txt`.

## QC (do all of it before showing the user)

| Gate | How |
|---|---|
| In-game camera gates | `gates.py`: CAMCHECK / EYECHECK / FLYCHECK must PASS; read CLIPCHECK (see CAMERA_BRIDGE.md) |
| Capture quality | `qc\record.log`: distinct frames high, sync spread ≈ 33 ms, AC max step ≤ 45 ms, fg = Assetto Corsa. Else `retake2.py`, or cut around the hitch. Never interpolate or retime footage |
| Framing | look at every scout sheet (`qc\<id>.jpg`) and composed stills (`comp.py stills ...`); build contact sheets of the final (`qc\comp*_sheet.jpg` style: one frame every few seconds) and look at them |
| Text | captions verbatim (`caps.py`), no text outside y 160–1600, captions never covered by a label, "Shanghai" spelling, no mistake-driver names |
| Colour | encoded with BT.709 tags (`ffprobe -show_streams final.mp4` shows `color_space=bt709`) |
| Audio | `ebur128` ≈ −16 LUFS integrated, true peak ≤ −1.5 dB; voice intelligible over AC; no gaps or clicks at shot joins |
| Length | `ffprobe` duration matches `edit.END`; full ~1–2 min, cut ≈ 15 s |
| Facts | any number on screen (speeds, positions, 36/44) comes from the replay data or the script's source, and matches the narration |

Keep QC artefacts in `qc\` while the video is in review.

## Hand-off and clean-up

- Show the user `previews\final_720p.mp4`, `previews\cut15_720p.mp4`, `thumbnail.jpg`, `social media captions.txt`.
- Iterate on their notes (re-run only the affected `comp.py` shots, then `mix2.py` / `deliver2.py`).
- **Only after the user says it's final:** delete everything in the project folder except `final.mp4`
  (the user's rule). Ask before deleting if there is any doubt about approval.

## Shot sense check (mandatory, from 27 Dec 2026)
A fresh sub-agent that made nothing of the video looks at it as a first-time viewer: before filming (`plan`), at the stills (`stills`) and at the finished cut (`final`). It judges
clarity, never taste. What fails is redone without asking the owner, at most 3 rounds, a new reviewer each time. `deliver` refuses a cut without a passing `final`. How: [SHOT_REVIEW.md](SHOT_REVIEW.md).

## Overlay QA gate (mandatory, from turn1_survival v4)
- Build every card with `sum_style.Card` / `Stack` (one 16 px gap, 24 px padding, bars on their own row; brake red `S.BRAKE`, throttle green `S.THROTTLE`).
- `comp.py` calls `S.qa_reset()` / `S.qa_check()` on every frame and logs failures to `qc/qa_<shot>.json`; `python comp.py qa` sweeps all frames' overlays and exits 1 on any failure.
- Checks: text vs bar/text overlap (8 px clearance), card edge clearance, equal padding, equal row gaps, card vs card, caption/header/label vs card.
- Deliver only with 0 failures; report the count.

## Voice QA gate + timeline lint (mandatory, from turn1_survival v6, 26 Dec 2026)
Why: the v6 line split cut 0.07-0.35 s off the end of every line. Whisper glues a line's last word to the next line's first
word and reports word ends early, so cutting at word times clips the last syllable (and the old heads started inside the
previous word). Never cut voice at whisper word times; cut at real pauses in the audio.
- Cutting: `scripts/voice/cut_source.py` (one continuous read) cuts each line at the first real pause (>= 120 ms, else
  >= 60 ms, below the noise floor + 10 dB) after the transcribed last word, keeps up to 0.22 s of that pause as tail, 30 ms
  fade-in / 40 ms fade-out, and pads with silence to >= 80 ms head and >= 220 ms tail. No gate/expander in the cleaning chain.
- Gate, transcription half (faster-whisper env), whenever the takes change:
  `voice-env\Scripts\python.exe scripts/voice/qa_stt.py voice/takes_<v>`
- Gate: `python scripts/voice_qa.py` (clips + timeline + Premiere XML), `python scripts/voice_qa.py deliver` (no Premiere
  checks), `python scripts/voice_qa.py clips <folder>` (any takes folder). Exits 1 on any FAIL, report in `qc/voice_qa*.json`.
  - clips: last 50 ms <= floor + 6 dB, tail >= 150 ms, head >= 50 ms, faded edges, last script word heard complete.
  - timeline: vo3 placement keeps every voiced frame, lines don't overlap, last line ends >= 150 ms before END, voice.wav holds
    each line's last 0.4 s intact, AC+SFX(+music) >= 3 dB under the voice there, the mix still carries it, the 15 s cut's VO
    mute falls in a pause, Premiere XML voice clips enabled/full length/right file, RAW reference off, prproj newer than XML.
- `deliver2.py` and `premiere_build.py` run the gate first and refuse to deliver/build on a FAIL. Run `voice_qa.py` once more
  after the Premiere build (prproj_fresh). Proof on v6: the old clipped cuts fail 67 checks, the fixed cuts pass all.

## Motion lint (mandatory, from turn1_survival v6, 26 Dec 2026)
`python scripts/motion_lint.py` (deliver2.py runs it first and refuses to deliver on a FAIL; report qc/motion_lint.json).
Checks every shot's clean footage against its raw OBS take over edit.PIECES: fails if a piece needs more frames than the take
has (comp.reader would repeat the last frame), if the footage has a run of >2 held frames the raw take doesn't have, or if
edit/comp/fx/deliver/premiere_xml use setpts/minterpolate/tpad/fps/framerate. Stutter that IS in the raw take is AC replay
lag: it is REPORTED, not blocking (user 26 Dec: "the no stutter check i can do manually, just have a quick lint to tell me"):
the lint prints one "stutter report" line (output time / frames frozen / shot) for the user to check by eye. MOTION_STRICT=1
makes a run of 3+ identical frames inside a used raw range fail (re-record that take). Lag we introduce always fails. Recording tips that
fixed it: CMRT HUD apps off (they freeze AC for ~8 s), the smooth-replay graphics settings (60 fps cap, 1-face reflections),
`python scripts/take_motion.py raw/<take>.mkv a-b` after each take (longest run must be <= 1). OBS now captures AC full frame:
record with CAP_GEOM=0,0,2560,1600. Re-record plans: PLAN=plan_rec (gates/scout/record take PLAN=<module>). The x*_pre/x*_post alt
clips come from take heads/tails, where AC lag is worst; prefer the middle of a take when an alt clip has to be widened.
Tested: a 0.5 s cloned-frame hold injected into s12_gap fails; the delivered v6 passes.

**Camera shake (from 27 Dec 2026):** the same gate fails a shot whose picture trembles: camera path, picture, followed car, rocking, graphics on the car.
Only the frames of a transition are left out. `rec_all.py` runs it on every take and records again by itself. Fix the camera, never stabilise or retime.
Limits, numbers and the steady camera: [SHAKE_LINT.md](SHAKE_LINT.md).

## Transitions, SFX, Premiere project, user voice-over (mandatory, from turn1_survival v5)
- **Transitions** (`fx.py`): one at the intro→body cut (~00:10) and one at every script-section change (title, each Lỗi, takeaway, end). Styles from the SUM reels: whip (9 frames each side: directional smear + slide, mirrored edges) and warm light-leak flash for the big section changes. Pixel effects on the real frames only: no retiming, no extra or blended frames.
- **SFX** (`sfx.py`, synthesised, licence-free): whoosh on every transition, riser + impact into the montage, hit on title and Lỗi / Cách sửa cards and the end card, soft pop when a card or arrow label appears (onsets logged by `comp.py` in `qc/events_<shot>.json`). Never car sounds. SFX ride on the bed, so the VO ducks them; mix stays −16 LUFS.
- **Premiere project with every finished video** (Premiere Pro is not installed on this PC, so it is FCP7 XML, which Premiere imports with File > Import):
  - `premiere/<video>.xml` + `premiere/media/`: `footage/<shot>.mp4` (transitions baked, no text), `overlays/<shot>.mov` and `captions/<shot>.mov` (ProRes 4444 with alpha), `audio/voice|ac_sound|music|sfx.wav` (stems with the final ducking and gain: they sum to the delivered mix), `captions.srt`.
  - Built by `comp.py` (layers) + `mix3.py` (stems) + `premiere_xml.py`. Markers at every transition and line start.
  - **Native .prproj (Premiere Pro 2024, 24.0.3, installed 25 Dec 2026):** open Premiere > New Project (turn off "Create new sequence") > Create > Ctrl+I the XML > Ctrl+Shift+S, typing the full path `premiere/<video>.prproj` into the File name box. Then check: the .prproj is gzip XML; all `<ActualMediaFilePath>` exist, FrameRect 1080x1920, 60 fps (4233600000 ticks), 3 video + audio tracks, and spot-check frames in the Program monitor against final.mp4. Premiere's panels need full-screen computer control (background clicks are refused); the Windows file dialogs only accept typing in the File name box.
  - **Cleanup rule:** keep `premiere/` and its media with the deliverables (not only final.mp4).
- **Voice-over by the user** (from 25 Dec 2026): deliver a read-along script first (numbered sections 01–14, line break = short pause, blank line = longer pause). The user records `01.wav`…`14.wav` into `voice/user_raw/`. `voice/ingest_user.py` keeps the last full read in each file (drops retakes), caps pauses at 0.6 s, cleans (high-pass, light denoise, compression, de-harsh) and loudness-matches to −19 LUFS into `voice/takes_user/`. Then rebuild everything with `VOICE_DIR=voice/takes_user`: the edit, captions, SFX and transitions re-time to the user's voice automatically (`edit.SEC`), footage is never retimed. Fish TTS is only a fallback or timing guide.

## Project folder layout (mandatory, from 25 Dec 2026)
The user wants the video easy to find and the Premiere project easy to share. Every video folder looks like this:
```
<video>\
  final.mp4              finished video
  <video>.prproj         native Premiere project
  premiere_media\        ONLY what the .prproj links to (footage/, overlays/, captions/, audio/, captions.srt)
  _files\                everything else; this is the working directory for all scripts
    scripts\  (all .py; voice\ = voice scripts)      run as: cd _files && python scripts\<x>.py
    raw\ seg\ voice\ music\ qc\ refs\ obs\ stills*\ ...   (same names as before)
    audio\ (mix/bed/voice/sfx wav)   data\ (race.pkl, cars.json, sfx_list.json, ...)
    deliverables\ (cut15.mp4, captions.srt, previews\, thumbnail.jpg, social media captions.txt)
    docs\ (SCRIPT.md, script.txt, MOVED_*.txt)   premiere_xml\ (FCP7 XML)   versions\ (v1.. and old scripts)
    HOW_TO_SHARE.txt     what to upload to Google Drive (the .prproj + premiere_media\, never _files\)
```

## Premiere scripting: SUM Bridge panel
Drop ExtendScript jobs into `pipeline\premiere_panel\jobs\*.jsx`; the bridge runs them and writes `<job>.jsx.out`. It starts by itself with Premiere, and `premiere_ctl.py status | open | run | close` opens and drives Premiere with nobody at the PC. Commands, exit codes, what it changes on the PC and how to undo it: `pipeline\premiere_panel\README.md`.

## Speed (from 26 Dec 2026; output pixel-identical to the old path)
Measured on turn1_survival v6 (137 s, 41 shots, 8226 frames), RTX 3070 laptop, 16 threads:
| stage | before | after |
|---|---|---|
| `comp.py` full render | 41 min 33 s | 10 min 22 s (JOBS=4) |
| `comp.py` re-run, nothing changed | 41 min 33 s | 1.7 s (cache) |
| `comp.py qa` overlay gate | 34 min 6 s | 1.4 s (reuses the render's per-frame QA) |
| `voice/qa_stt.py`, takes unchanged | 31 s | 0.7 s |
| `deliver2.py` | 5 min 54 s | 4 min 50 s |
| whole chain render -> deliver | ~81 min 40 s | ~15 min 25 s |
What does it:
- sum_style: text shadows blurred on a small tile and cached; panels drawn on box-sized tiles (were full 1080x1920 layers).
- comp.py: layer pastes cropped to their bounding box; decode + crop + resize + grade run in a prefetch thread; shots render in
  JOBS (default 4) worker processes, longest first; RAM: about 1 GB per worker.
- Cache: qc/key_<shot>.txt hashes the scripts, sum_style, edit/caption timeline, data/*, the raw take and LIVE_TEXT. A shot whose
  key matches is skipped (FORCE=1 re-renders). `comp.py qa` reuses qc/qa_<shot>.json for fresh shots (QA_FULL=1 redoes it).
- Live text: qc/live_text.json is rebuilt from per-shot qc/live_<shot>.json files (fixes a drift bug: every merge used to add
  1/60 s to every item, so headers overlapped the next section by 2-4 s and the credits ran past the end).
- deliver2.py: motion lint and voice QA run while the final encodes into seg/final_tmp.mp4 (moved into place only if both
  pass); the final's 720p preview encodes alongside cut15; the lint decodes 8 shots at a time (LINT_JOBS).
- qa_stt.py: keeps the transcription of every take whose size + mtime is unchanged (QA_STT_FULL=1 redoes all).
Gotcha: comp.py stops at once if Premiere holds premiere_media open (close the project first, rebuild it after rendering).
NVENC (default from 26 Dec 2026, owner's call: internal tool, licensing not a concern): `scripts/enc.py` picks the encoder.
- `ENCODER=nvenc` (default) or `ENCODER=x264` (the old pixel-identical path). Segments, footage clips, final, cut15 and the
  previews use h264_nvenc (p5 cq15/16 for intermediates; p7 cq19 VBR, maxrate 24M for the final; spatial + temporal AQ, B-frames
  as reference). ProRes overlay/caption layers are unchanged.
- ffmpeg 8+ needs NVIDIA driver 610+ for NVENC; on driver 596 `enc.py` finds an ffmpeg 7.x that works (FFMPEG_NVENC, PATH, the
  Streamlabs OBS copy) and falls back to x264 with a message if there is none.
- Gotcha: concat into mp4 with ffmpeg 7 adds one duplicated frame unless `-fps_mode passthrough` (set in enc.py).
- Quality: final vs the segments, frame-aligned: x264 slow crf17 43.28 dB / SSIM 0.9864 (192 s), h264_nvenc 43.07 dB / 0.9853
  (60 s). Neither reaches SSIM 0.99 against the segments; the difference between the two is 0.2 dB.
- The render itself is CPU-bound (compositing), so NVENC saves most in deliver. Clean-build timing: `tools/bench.py`.
faster-whisper on CUDA needs ~1 GB of cuBLAS/cuDNN in the voice env; with the cache the STT QA is under a second, so it was left
on CPU.
