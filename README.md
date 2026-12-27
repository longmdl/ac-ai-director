# Assetto Corsa AI Film Director

**English** · [Tiếng Việt](README.vi.md)

Turn an Assetto Corsa replay into a finished vertical (9:16) racing video, directed by an AI coding agent (Claude Code
or Codex). The agent picks real moments from the replay, flies the in-game camera, records with OBS in real time with AC's
own sound, adds your voice-over, captions, pointer arrows and telemetry cards, checks everything with automatic QA gates,
and hands you an `final.mp4`, a 15 s cut, subtitles and a Premiere Pro project with editable text.

**Example:** *Turn 1 survival*, a 137 s Vietnamese academy short for Saigon United Motorsport (SUM) about the 4 classic
mistakes at Turn 1 of Shanghai, built end to end with this repo. Everything except the footage, voice and music is in
[`examples/turn1_survival`](examples/turn1_survival), including its Premiere project and the read-along voice script.

The camera app only moves the camera. It never drives, steers or touches pedals.

**Assetto Corsa Competizione too:** [`acc/`](acc/README.md) films smooth chase shots from saved ACC replays and checks every one of them. It has its own setup and steps:
[acc/RECORDING.md](acc/RECORDING.md).

---

## 1. What you need

### Hardware

| | Minimum | Tested on |
|---|---|---|
| PC | Windows 10 or 11 | Windows 11, 16 threads |
| GPU | one that holds a steady 60 fps in AC at your capture size | RTX 3070 Laptop (driver 596.49) |
| RAM | 16 GB (AC + 4 render workers at about 1 GB each) | |
| Disk | about 10 GB free per video (raw takes ~5 GB, Premiere media ~2.3 GB) | |

**NVIDIA GPU (NVENC).** Video encoding uses the GPU's NVENC encoder by default (final export about 1 min instead of 3).
Without an NVIDIA GPU, or without an ffmpeg that can talk to your driver, the pipeline says so and falls back to the CPU
encoder (x264) on its own: same result, just slower. Force the CPU with `ENCODER=x264`. If your ffmpeg reports *"Driver
does not support the required nvenc API version"*, either update the NVIDIA driver or point `FFMPEG_NVENC` at an ffmpeg
7.x build (see [Common problems](#7-common-problems)).

### Software

| What | Tested version | Needed for |
|---|---|---|
| **Assetto Corsa** (Steam) | 1.16.4 | the replays |
| **Content Manager** | latest | starting replays, installing the camera app |
| **Custom Shaders Patch (CSP)** | 0.3.2-preview76 | the camera app (Lua) |
| **OBS Studio** | 32.1.1 | real-time recording |
| **Adobe Premiere Pro** | 2024 (24.x) | the editable project (optional: the MP4s don't need it) |
| **Python** | 3.10 or newer (tested 3.13.1) | bridge + pipeline |
| **ffmpeg** on PATH | 7.x or newer | every media step |
| **faster-whisper** in a second Python env | 1.2.1 | voice timing + voice QA |
| **Claude Code** or **Codex** | current | the agent that runs it all |
| Git | any | cloning the repo |
| Fish Audio API key (optional) | | an AI voice for the narration; or record your own voice |

---

## 2. One-time setup

**The short way is [docs/QUICK_START.md](docs/QUICK_START.md)**: install the programs, then

```powershell
git clone https://github.com/longmdl/ac-ai-director
cd ac-ai-director
.\acd setup       # Python packages, camera app, OBS profile, fonts, Premiere bridge; keeps what it replaces
.\acd doctor      # says in plain words what is missing
```

`.\acd setup --dry-run` shows what would change and `.\acd setup --undo` puts it back. Paths are found by themselves and written to `acd_config.ini`,
where you can correct them. What setup does not do for you, and how to do its steps by hand:

- [ ] **Camera app by hand.** Drag `dist/ai_director_v0.3.1.zip` onto the Content Manager window and click **Install**. Undo: delete
  `<AC root>\apps\lua\ai_director`. Details: [docs/CAMERA_DIRECTOR.md](docs/CAMERA_DIRECTOR.md).
- [ ] **Voice key.** `FISH_KEY` and `FISH_VOICE` in the git-ignored `.env`. A private voice only works with a key of the account that owns it, and
  nobody's voice should be cloned without their consent. Or record your own voice.
- [ ] **AC graphics for smooth replays.** Apply [docs/GRAPHICS_SETTINGS.md](docs/GRAPHICS_SETTINGS.md): 60 fps cap,
  reflections 1 face per frame, mirrors every other frame. Back up your `Documents\Assetto Corsa\cfg` first.
- [ ] **HUD apps off while recording.** Close broadcast HUD apps (for example CMRT Broadcast HUD) on the replay desktop:
  they can freeze the game for several seconds and make the takes choppy.
- [ ] **OBS profile by hand.** `powershell -ExecutionPolicy Bypass -File pipeline\obs\install_obs_profile.ps1` adds an
  `AI_Director` profile and scene collection (game capture of `acs.exe`, game audio only, NVENC). Your own profiles are not
  touched; undo by deleting the profile in OBS. [docs/OBS_SETUP.md](docs/OBS_SETUP.md).
- [ ] **Fonts by hand** (Alexandria, Inter, Roboto; free OFL fonts):
  `powershell -ExecutionPolicy Bypass -File pipeline\premiere_panel\install_fonts.ps1`.
- [ ] **Premiere bridge (SUM Bridge) by hand**, lets the agent open Premiere and build the project with no clicks:
  `powershell -ExecutionPolicy Bypass -File pipeline\premiere_panel\install.ps1` in your own terminal, then restart Premiere.
  It starts by itself from then on. Undo: `pipeline\premiere_panel\uninstall.ps1`.
  [pipeline/premiere_panel/README.md](pipeline/premiere_panel/README.md).

---

## 3. Make your first video

New videos start from the **corner lesson template** ([templates/corner_lesson](templates/corner_lesson)), the channel's current style: it finds the lesson in
your replay, drafts the script with the real numbers, plans the cameras and builds the cards, gap graph and captions. The steps, for an agent and by hand:
[docs/QUICK_START.md](docs/QUICK_START.md). Guides: [script](docs/SCRIPT_GUIDE.md), [cameras](docs/CAMERA_GUIDE.md), [style](docs/SUM_STYLE_GUIDE.md),
[music](docs/MUSIC.md). For a video about several incidents in a race, start from the older worked example with `--template turn1_survival`; the walk-through
below describes that way of working.

Open Claude Code or Codex in the repo folder and say what you want, for example:

> New SUM academy video from replay `my_race.acreplay`: find the lap-1 incidents, write a 14-line script, plan about 25
> shots, record them, and build the video with my voice-over.

The agent follows [AGENTS.md](AGENTS.md) and walks through these steps with you:

1. **Script.** The agent analyses the replay (speed, brake, gear, contacts, spins, passes for every car) and proposes a
   script built only on moments that really happened. You approve it.
2. **Read-along voice script.** You get the lines numbered 01, 02, ... with pauses marked
   ([template](docs/VOICEOVER_SCRIPT_TEMPLATE.md)).
3. **Record your voice.** One file per line, `01.wav`, `02.wav`, ... into `_files\voice\user_raw\`. The agent cleans and
   times them.
4. **Replay and camera plan.** The agent picks the replay moments and plans each shot (drone, orbit, tripod, keyframe
   paths), takes test stills and runs the camera gates (no camera inside walls, under the ground or through cars).
5. **Record.** AC plays the replay, the camera app flies the shots and OBS records each one in real time with AC's sound.
   Leave the PC alone meanwhile: AC has to stay the front window.
6. **Build.** Overlays and captions, sound effects, audio mix (−16 LUFS), `final.mp4`, the 15 s cut, SRT subtitles and
   720p previews. About 15 minutes for a 2–3 minute video.
7. **QA.** The gates below run automatically; nothing is delivered while one fails. A fresh sub-agent also checks that a first-time viewer can follow the shots
   ([docs/SHOT_REVIEW.md](docs/SHOT_REVIEW.md)); what fails is redone.
8. **Premiere.** The agent builds `<video>.prproj` with every shot on the timeline and the text as live, editable layers.
9. **Share.** Upload `final.mp4`, the `.prproj` and the `premiere_media` folder together (for example to Google Drive).
   Whoever opens the project clicks **Locate** once on the "media offline" prompt and points it at their copy of
   `premiere_media`; Premiere finds the rest.

By hand, the same steps for the corner lesson are in [docs/QUICK_START.md](docs/QUICK_START.md#3b-by-hand-only-commands).

---

## 4. QA gates: what each one blocks

| Gate | Script | Blocks |
|---|---|---|
| Camera gates | `gates.py` | camera inside geometry, under the ground, through cars |
| Overlay QA | `comp.py qa` | text or cards overlapping, uneven gaps, text outside the safe area (every frame) |
| Voice QA + timeline lint | `voice_qa.py` | clipped last words, loud tails, missing fades, last word not heard by speech-to-text, overlapping or masked voice, the 15 s cut muting mid-word, Premiere XML/media mismatch, stale .prproj |
| Motion lint | `motion_lint.py` | shots that shake ([docs/SHAKE_LINT.md](docs/SHAKE_LINT.md)), held, cloned or retimed frames and any speed/fps filter. AC lag already in the raw takes is only listed in a one-line *stutter report* for you to check by eye (`MOTION_STRICT=1` makes it fail) |

House rules the gates and agent keep: real-time footage with AC's own sound (no slow motion, no fake engine sounds),
captions in Alexandria Bold yellow `#D1DD29`, never naming a driver who makes a mistake. Full style:
[docs/SUM_STYLE_GUIDE.md](docs/SUM_STYLE_GUIDE.md).

---

## 5. Driving it with Claude Code or Codex

- Open the agent **in this repo folder on the same PC as AC** (the bridge only listens on `127.0.0.1`, so cloud-only
  agents can't reach the game).
- It reads [AGENTS.md](AGENTS.md) (Claude Code reads it through [CLAUDE.md](CLAUDE.md)): the boot sequence, the camera
  API, the pipeline, the QA rules and the house style.
- Ask in plain words. Good first requests: *"check the bridge and list the cars"*, *"give me a slow orbit on the leader"*,
  *"make a highlight of lap 1"*.
- The agent asks before anything that can't be undone (publishing, deleting, changing settings outside the project).

---

## 6. Speed

Building the 137 s example from recorded takes to finished files takes about 15 minutes, summed from stages timed one by
one on an RTX 3070 laptop (render about 10 min with 4 worker processes; final export about 1 min with NVENC). Re-running
with nothing changed takes seconds: shots whose inputs didn't change are skipped (`FORCE=1` re-renders) and the overlay
QA reuses the render's per-frame checks. To time a clean end-to-end build on your machine (caches cleared, in a scratch
mirror): `python tools/bench.py <label> [--encoder x264]`, run from `examples/turn1_survival/_files`.

---

## 7. Common problems

| Problem | Fix |
|---|---|
| OBS opens in **safe mode** / asks to start normally | Click *Run Normally*. It happens after OBS was closed badly; don't kill OBS from Task Manager. |
| OBS writes no file | Check the safe-mode prompt above, and that the `AI_Director` profile's recording path exists. |
| Choppy takes | Apply the graphics settings, close HUD apps, let the replay run ~15 s before recording, watch GPU temperature (`nvidia-smi`): at ~88 °C a laptop GPU throttles hard. Minimise AC between batches to cool it. |
| AC loses focus during recording | Don't use the PC while recording; the scripts bring `acs.exe` to the front before each take. |
| **Resolve Fonts** dialog in Premiere | Install the fonts (setup step). If it still lists a font, close the dialog with *Close*, not *OK*, so Premiere doesn't swap fonts in your project. |
| **Media offline** after copying a project | Click *Locate*, pick one file in your `premiere_media` folder; Premiere relinks the rest. |
| `comp.py` stops: *"... is open in another program"* | Premiere holds the media while the project is open. Close the project in Premiere, render, then rebuild the project. |
| Premiere doesn't answer jobs | Run `python pipeline\premiere_panel\premiere_ctl.py status`: it says if a dialog is waiting. Keep the PC awake and signed in during a build. Fallback: *Window > Extensions > SUM Bridge*. |
| *"Driver does not support the required nvenc API version"* | Newer ffmpeg builds need a newer NVIDIA driver. Update the driver, or set `FFMPEG_NVENC` to an ffmpeg 7.x `ffmpeg.exe`. Without either, the pipeline uses x264 by itself. |
| Camera app missing from the apps sidebar | CSP missing or too old, or the zip went to the wrong place: it must end up as `apps\lua\ai_director\manifest.ini`. |
| `bridge not reachable` | Start `ai-director-bridge` (or `python -m ai_director_bridge.server`); nothing else may use port 9787. |

---

## 8. Where things are

```
lua/ai_director/            CSP Lua camera app (what the zip installs)
python/                     local bridge (127.0.0.1:9787) + ai-director CLI
pipeline/                   config, house style + fonts, Premiere panel, OBS profile, tools
templates/corner_lesson/    what a new video starts from (scripts you edit: plan, timeline, overlays)
acc/                        Assetto Corsa Competizione: camera mod, recording steps, smoothness check
acd.cmd                     acd setup | doctor | new | run | session
examples/turn1_survival/    worked example: scripts, plan, voice script, SRT, Premiere project + XML, benchmark
docs/                       camera API, shot library, pipeline, QA gates, style guide, graphics, voice template
tests/                      Lua (mock CSP) + Python tests
dist/                       Content Manager install zip
```

Developers: `pytest tests/python`, `luajit tests/lua/test_director.lua`; live-link the Lua app with
`scripts\install_lua_app.ps1` (elevated PowerShell).

Fonts in `pipeline/sum_style/fonts` are under the SIL Open Font License. The SUM logo belongs to Saigon United Motorsport.
Premiere's "Basic Title" template is read from your own Premiere install and never shipped. Shot library studied from Drone
Camera Pro (docs/DRONECAMPRO_NOTES.md).
