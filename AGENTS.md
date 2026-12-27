# AC AI Film Director: handoff for coding agents (Claude Code, Codex, Cursor, ...)

This repo turns Assetto Corsa (AC) replays into finished videos:
- **Camera**: a CSP Lua app (`lua/ai_director`) flies the in-game camera; a local bridge (`python/`, 127.0.0.1:9787) lets any
  script or agent drive it. It only moves the camera: never drive, steer or control pedals.
- **Video pipeline** (`pipeline/` + `templates/corner_lesson/_files/scripts`): parse the replay, plan shots, record them in
  real time through OBS with AC's own sound, run QA gates, composite overlays and captions in the SUM house style, mix
  the audio, deliver 9:16 video + 15 s cut + SRT + previews, and build a native Premiere Pro project with live text.

- **Assetto Corsa Competizione (ACC)**: `acc/` films chase shots in the other game. Different way of working: read `acc/README.md` (how the camera
  works, why the first ACC video shook), then follow `acc/RECORDING.md` word for word. Every ACC take must PASS `acc/smooth_check`; never film ACC with the AC shot types.

Read first:
- `docs/QUICK_START.md`: every command from replay to finished video. `.\acd doctor` first; `.\acd setup` only after the user agreed (it installs things).
- `docs/SHOT_REVIEW.md`: the shot sense check, mandatory before delivery.
- `docs/SCRIPT_GUIDE.md` (narration), `docs/CAMERA_GUIDE.md` (shots and gates), `docs/MUSIC.md`.
- `README.md`: requirements and setup in detail.
- `docs/SETUP_AND_LAUNCH.md`: boot AC + bridge + OBS for recording (resolution, focus, GPU heat).
- `docs/CAMERA_BRIDGE.md`, `docs/SHOTS.md`, `docs/PROTOCOL.md`, `docs/F1_STUDY.md`: camera API and shot library.
- `docs/PIPELINE.md` and `docs/EDIT_QC_DELIVER.md`: the pipeline step by step, the QA gates, deliverables.
- `docs/SUM_STYLE_GUIDE.md`: the house text style (measured values); required for every video.
- `docs/GRAPHICS_SETTINGS.md`: AC settings that make replay capture stutter-free.
- `examples/turn1_survival/_files/docs/SCRIPT.md`: a full worked example (14 voice lines, 42 shots, replay moment per shot).

## Paths and config

Nothing is hard-coded to one PC. `pipeline/acd_core.py` reads env vars (`ACD_<KEY>`), then `acd_config.ini` at the repo
root (copy `pipeline/acd_config.example.ini`), then defaults: `ac_root`, `ac_docs`, `cm_exe`, `obs_bin`, `voice_py`,
`premiere_dir`. Per video: `_files/project.ini` (`replay`, `track`, `layout`, `voice_dir`, `version`). Project scripts start
with `import acd`, which finds the checkout (env `ACD_HOME`, or by walking up) and puts `sum_style` and the Premiere helpers
on `sys.path`. In docs, `<repo>` means your checkout and `%USERPROFILE%` your Windows profile.

## Camera: how to call it

1. The user runs AC with the AI Director app loaded and the bridge running (`cd python && pip install -e . && ai-director-bridge`).
   Ask before starting long-running servers yourself.
2. `ai-director ping` (`bridge not reachable` = bridge down; HTTP 503 = AC not connected), then `ai-director cars` and
   `ai-director defaults <shot_type>` for every shot you plan to use.
3. CLI `ai-director shot <type> key=value ... [--transition cut|blend|dip_black|dip_white]`, `tweak`, `focus`, `fx`,
   `release`; or HTTP `POST /command {"cmd", "params"}` without an `Origin` header. Replies are `{"ok","data","error"}`.
4. Pipeline helpers (`scripts/ctl.py`, `scripts/lib.py`): `lib.run(shot, t0, t1, ...)` sends a frame-locked `shot_run` on a
   clean app desktop; `plan.py` helpers `drone()`, `pod()`, `orbit()`, `world()`, `tp()`. Replay time is in seconds.
5. Always `release` the camera when finished.

## Making a video: the corner lesson template (default, the channel's current style)

`.\acd new <name> --replay <file.acreplay> --title "..."` creates `projects/<name>/_files`; `.\acd run projects\<name> <stage>` runs a stage. Work in this order:

1. `analyse` lists the corners; `pick -- --corner N --name ... --track-name ...` compares all passes and writes `lesson.json`. Show the user the numbers. If `pick`
   finds no clear lesson, say so and try another corner: **never bend the data to the story**.
2. `script` drafts `docs/script.txt`. Rewrite it by `docs/SCRIPT_GUIDE.md`, then **wait for the user's OK**.
3. `voice`: Fish sections or the user's `voice/user_raw/NN.wav`. Keys only in `.env`; never print them. Never clone or use a person's voice without their consent.
4. Plan few, held shots. `draft` checks edit and captions. You edit only `scripts/plan.py` (shots), `scripts/timeline.py` (clips on words) and `scripts/overlays.py` (cards). The rest is engine.
5. `.\acd session start projects\<name>`, `gates`, **look at every `qc/<shot>.jpg`**, fix cameras, **shot sense check `stills`**, `record`, look at `qc/take_*.jpg`, `.\acd session stop projects\<name>`.
6. `edit comp mix`, then the **shot sense check `final`**, then `deliver premiere`. Deliver refuses a cut that has not passed. Look at stills (`python scripts/comp.py stills 3 12.5 ...` from `_files`) and the whole video before you hand it over.

**Shot sense check (mandatory, docs/SHOT_REVIEW.md).** Creative freedom is yours; a fresh sub-agent guards clarity. `.\acd review projects\<name> pack plan|stills|final`, give the
folder to a **new** sub-agent with only "Read pack.md in this folder and do what it says", then `check <stage>`. What fails you redo yourself, **without asking the user**, and a
new reviewer looks at those sections again, at most 3 rounds. Never explain your shots to the reviewer. Do `plan` before step 5. Tell the user in one line what the check changed.

To change one card, shot or line: edit it, then `comp -- <clip>`, `mix`, `deliver`, `premiere`. Unchanged clips are skipped.

## Making a video: several incidents (older worked example)

`.\acd new <name> --template turn1_survival --replay <file.acreplay>` copies the example scripts into `projects/<name>/_files`. Run everything from `_files`.
`.\acd run projects\<name> [stage]` runs the stages below in order and stops at the first failure (details in docs/EDIT_QC_DELIVER.md).

1. **Analyse** (no game): `replay.py`, `race.py`, `lap1.py`, `events.py`, `passes_all.py` find contacts, spins, passes.
   Pick real moments; **never invent events**.
2. **Plan** `plan.py`: shots as `(id, car, t0, dur, shot)`. `scout.py <ids>` takes stills; `gates.py <ids>` must PASS
   CAMCHECK / EYECHECK / FLYCHECK (CLIPCHECK flags real online contacts: report them, don't hide them).
3. **Record** `record.py <ids>`: real time through OBS (F13/F14), AC sound, 0.25 s handles. After each take run
   `take_motion.py raw/<id>.mkv`: no run of 3+ identical frames. Retake (`retake2.py`) until clean.
4. **Voice**: a person reads the script (template: `docs/VOICEOVER_SCRIPT_TEMPLATE.md`) or Fish Audio TTS as a guide
   (`voice/fish_take.py`; the key comes from env `FISH_API_KEY` or the git-ignored `.env`; never print it or write it elsewhere).
   `voice/cut_source.py` cuts lines at real pauses; `voice/qa_stt.py` + `voice_qa.py clips` gate the takes.
5. **Edit** `edit.py` (spans, VO placement, pieces that skip AC hitches), `vo3.py`, `caps.py` (asserts captions == script).
6. **Composite** `LIVE_TEXT=1 comp.py` -> `seg/<id>.mkv` (1080x1920, 60 fps): 9:16 crop, pointer lines, telemetry cards,
   headers, captions, all through `sum_style`. `comp.py qa` = overlay QA gate.
7. **Mix** `sfx.py` (editing SFX, synthesised whooshes only, no car sounds), `mix3.py` (AC per shot, optional music bed,
   VO ducking, loudnorm -16 LUFS / -1.5 dBTP).
8. **Deliver** `deliver2.py`: `final.mp4`, `cut15.mp4`, `captions.srt`, `previews/*_720p.mp4`, `premiere_media/`.
   Before it: the shot sense check `final` (docs/SHOT_REVIEW.md); without a pass for this exact cut nothing is delivered.
9. **Premiere** `premiere_live.py` (live Essential Graphics text), `premiere_xml.py` (FCP7 XML), `premiere_build.py` + the
   SUM Bridge job -> native `<project>.prproj` at the project root. Open and drive Premiere yourself, no clicks:
   `python pipeline/premiere_panel/premiere_ctl.py status | open [x.prproj] | run job.jsx | close`
   (guide and exit codes: `pipeline/premiere_panel/README.md`).

## Mandatory gates (a delivery or Premiere build is refused while any fails)

| Gate | Script | Fails on |
|---|---|---|
| Camera | `gates.py` | camera inside geometry, below ground, flying through cars |
| Overlay QA | `comp.py qa` (`sum_style.qa_check`) | text over bars, uneven gaps, text off-safe-area, overlapping cards |
| Shot sense check | `acd review <project> pack / check final` | too many cuts, viewer loses the car or the place, picture and words differ, cuts inside an explained action |
| Voice QA + timeline lint | `voice_qa.py` (`clips`, `deliver`, `prebuild`, `all`) | clipped last words, loud tails, missing fades, last word not heard, VO overlaps, masking, cut15 mute inside a word, Premiere XML/media mismatch, stale .prproj |
| Motion lint | `motion_lint.py` (run by `deliver2.py`) | a shot that shakes (`docs/SHAKE_LINT.md`; `rec_all.py` checks every take too and records again), held/cloned/retimed frames, frame-count mismatch, any `setpts`/`minterpolate`/`fps=` retiming, fails; AC lag in the raw takes (runs of 3+ identical frames) is printed as a one-line stutter report, failing only with MOTION_STRICT=1 |

## House rules (from the channel owner; keep them)

- Real-time recording with AC's original sound. **No synthesised car sounds, no slow motion, never retime footage** (no
  interpolation, speed change or fps conversion). Cut around AC hitches, or re-record.
- **Lesson videos: few, held shots, mainly from above.** One idea per shot, about 6 s on average, no cut between braking and the exit, the same locked
  `map_cam` for every pass, the two cars compared in one picture (`DUO`). `docs/CAMERA_GUIDE.md`, "Teaching shots".
- Race stories: varied, artistic cameras covering the whole field. Racing line off; cockpit shots only where they fit.
- **Never name a driver who makes a mistake.** Write track names in English ("Shanghai", "Turn 14").
- Captions: Alexandria Bold, yellow #D1DD29, black outline + shadow, lower third (block centred at y = 1260). Panels,
  telemetry, arrows and end card per `docs/SUM_STYLE_GUIDE.md`. Encode with `sum_style.FFMPEG_TAGS` (BT.709). -16 LUFS.
- Deliverables: 9:16 video, 15 s cut, SRT, thumbnail, social captions, 720p previews, Premiere project.
- Keep raw takes until the user approves. Never publish anything without the user's OK.
- Don't change things outside the project without saying so (OBS profile, `video.ini`, AC apps); back up and restore.
- Music is the user's choice; tell them about copyright-claim risk. Music, reference reels, replays, voices and footage
  never go into git.

## Dev notes

- Lua tests: `luajit tests/lua/test_director.lua`, `luajit tests/lua/test_shots.lua` (mock CSP). Python tests:
  `pip install pytest numpy pillow && pytest tests/python` (needs ffmpeg on PATH).
- Live editing the app: `scripts/install_lua_app.ps1` junctions `lua/ai_director` into AC. CSP hot-reloads it: don't
  replace it while a shot is running.
- ACC tests (no game): `python acc/tests/test_lua.py`, then `test_shots`, `test_session`, `test_telemetry`, `test_broadcast`, `test_bridge_chain`.
- A new check is only worth something when it reads what was really drawn or heard, fails known bad material, and fails deliberate faults (`acc/smooth_check/test_smooth_check.py`).
- The bridge's dev commands `eval` / `eval_frames` are off (`config.DEV_EVAL = false`). Turn them on only in a local copy.
