# Turn 1 survival (SUM academy) — v1, 2026-12-21
Replay: bcrc_huracan_gt3_shanghai_normal_291026-100953 (race, 23 cars started). 1080x1920, 121.4 s, -16 LUFS. Narration = user's script verbatim (Fish 525d5f98, drama-3, speed 1.1).
TTS input only spells some digits as words (voice/tts_text.txt) so Fish reads "turn một", "một lobby", "2022 – 2023"; captions are the script verbatim.

| out s | shot | replay | what |
|---|---|---|---|
| 0–2.3 | s01_grid | 57.6 | race start |
| 2.3–10.8 | montage m1–m6 | lap 1 71.2/75.1/75.0/77.0, lap 8 1050.6/1054.4 | T1–T2 contacts, spins, cars off |
| 10.8–14.8 | s02_bunch | 66.2 | overhead, pack into T1 lap 1 |
| 14.8–22.2 | s03_stat | 60.2 | 36/44 graphic |
| 22.2–29.8 | s04_title | 309.4 | "4 LỖI SAI Ở TURN 1" |
| 29.8–40.45 | s05_weave | 59.95 | Mistake 1: car changes lines on the run to T1, touches the car beside it at 64.7 |
| 40.45–46.0 | s06_hold | 73.6 | Fix 1: car holds line through T1, passes at T2/T3 (78.3) |
| 46.0–60.5 | s07a/b/c | lap 2, 187.4–202.3 | Mistake 2: dive inside at T1 (contact 193.6), spins into run-off |
| 60.5–68.9 | s08a/b | lap 2, 227.6–235.9 | Fix 2: follows through T1–T4, better exit, passes on straight (~235) |
| 68.9–81.0 | s09a/b/c | lap 1, 63.2–73.3 | Mistake 3: late braker rear-ends car ahead at 70.5; card 213 vs 254 km/h, brake points spread 75 m |
| 81.0–87.9 | s10_clean | lap 1, 65.9 | Fix 3: leader brakes cleanly into T1 |
| 87.9–96.6 | s11_wide | lap 1, 69.4 | Mistake 4 (substitute): car goes far wide outside T1 |
| 96.6–104.6 | s12_gap | lap 1, 70.0 | Fix 4: car picks the gaps through the pile-up (P19 -> P9 by T3) |
| 104.6–112.4 | s13_hold | lap 1, 68.8 | car holds its line, P10 grid -> P6/P7 |
| 112.4–121.4 | s14_end | 1672.6 | winner near the finish + SUM end card |
No driver names on screen. Raw takes in raw/ (keep until approved); s02/s09a/s07c raw_orig = before hitch smoothing.
Rebuild: python comp.py [ids]; python mix2.py; python deliver2.py

## v2 (21 Dec 2026)
- Text restyled with sum_style (Alexandria Bold #D1DD29 centred captions, Inter Black titles, SUM end card). Footage, narration and edit points unchanged.
- Music bed: "Charge Assault" (Ace Combat 7 OST, track 05/63 from the user's playlist, YouTube id I91foK9Qwvw, uploader "Ace Combat Fan"), starting 11 s into the track; louder in the montage, under AC sound and ducked under the voice elsewhere. No licence statement in the upload; copyright Bandai Namco.

## v3 (21 Dec 2026)
- Narration: new Fish voice `85754f9bd0824b5d9174d4a9ed2696f1` (drama-3, speed 1.1), takes in `voice/takes_v3/`, checked with faster-whisper. Length 135.0 s (v2: 121.4 s).
- The edit is built from the narration (`edit.py` SEC): each script line owns its clips; VO starts 0.2 s after its section cut.
- No retiming: all motion interpolation removed. AC render hitches are cut out with hard cuts (`PIECES`): s02 raw 1.60–2.45, s09a 1.80–2.70, s11 8.00–8.22. s07c uses the clean overhead take (58 fps).
- Extra length comes from real alternate-camera takes (`x..` clips, copied from `raw_v2_unused/`):
  x02 car 14 T 63.3 · x03 car 15 T 59.4 · x04 car 27 T 74.2 · x05 car 18 T 70.0 · x06 car 12 T 73.9 · x08 replay of the pass, car 26 T 234.3 · x09 car 27 T 75.4 · x11 car 0 T 68.8 · x13 car 12 T 76.2 · x14 car 26 T 230.4
- Captions lower third (y 1260), timed to the spoken words; overlays per "Overlay design rules" in SUM_STYLE_GUIDE.md.
- v2 outputs and scripts kept in `v2\`; interpolated takes in `v2\raw_interp\`; the v1 s07c take in `v1\raw_s07c\`.

## v5 (25 Dec 2026): the user's own voice-over, transitions, SFX, Premiere project
- Voice: the user's recording `voice/user_raw/source/Recording (16).m4a`, split into lines with `voice/split_user.py` and cleaned with `voice/ingest_user.py` into `voice/takes_user/` (unprocessed versions of the same edits are in `takes_user/raw/`). Fish v3 takes are kept as the fallback (`VOICE_DIR=voice/takes_v3`).
- Length 157.2 s. Extra real takes (x05b, x07_replay, x09b, x10, x11b/c, x12a/b, x13b/c, x14b/c), copied from `raw_v2_unused`, `v1/raw_s07c` and the grid shot, fill the slower read. No footage retiming.
- Transitions: 0:10.8 leak, 0:26.5 whip, 0:37.3 whip, 0:58.8 whip, 1:26.5 whip, 1:49.9 whip, 2:12.9 leak, 2:24.4 whip.
- SFX (42 events, synthesised in `sfx.py`): see `sfx_list.json`.
- Premiere: `premiere/turn1_survival_v5.xml` (FCP7 XML) + `premiere/media/`.
- v4 is kept in `v4/`.

## v6 (25–26 Dec 2026): friend's voice-over, rewritten script, no music, live text in Premiere
- Voice: `PTr Voiceover 1.WAV` (one continuous read, 126 s), copy in `voice/user_raw_v6/source/`. Split by `scripts/voice/split_user.py`
  (VO_RAW=voice/user_raw_v6), then cut straight from the source at word boundaries by `scripts/voice/cut_source.py` -> `voice/takes_v6`
  (same cleaning chain as ingest_user.py). Script: `docs/script_v6.txt` (= docs/script.txt).
- Edit re-timed to the new read: 140.0 s (v5 157.2 s). No new shots: alt clips x02_pre, x05_post, x05b_post, x06_pre widened inside
  their existing takes; edit.py's tail trim now drops whole pieces (s11_wide).
- Section 03 stat card label: "chặng có va chạm ở vòng đầu".
- No music bed (user's request): mix3.py MUSIC=0 default, AC sound -19 / -24 dBFS (montage / rest), loudnorm -16 LUFS.
- Live text: comp.py with LIVE_TEXT=1 logs headers/titles/credits to qc/live_text.json; scripts/premiere_live.py builds
  premiere_xml/live_text.prproj (106 Essential Graphics text clips: 83 captions, 12 title lines, 9 header sub-lines, 2 credits);
  scripts/premiere_build.py writes the SUM Bridge job that makes ../turn1_survival.prproj (XML + nested live text on V4).
- Shot list and replay moments are unchanged from v5 (see above); output times are in edit.py (VOICE_DIR=voice/takes_v6).
