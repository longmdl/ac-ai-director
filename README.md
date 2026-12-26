# Assetto Corsa AI Film Director

Turn Assetto Corsa replays into finished, broadcast-style videos with an AI coding agent (Claude Code, Codex, Cursor, ...):

- **Camera director**: a Custom Shaders Patch (CSP) Lua app flies AC's camera (drone, orbit, tripod, keyframe paths, F1-film
  study shots, ...), driven over a local bridge by any script or agent.
- **Video pipeline**: replay analysis, shot planning, real-time OBS recording with AC's own sound, QA gates, overlays and
  captions in a measured house style, audio mix, 9:16 delivery, and a native **Premiere Pro project with live, editable text**.

Version **0.3.0**. Example: *Turn 1 survival*, a 137 s Vietnamese academy short for Saigon United Motorsport (SUM), built
end to end with this repo (`examples/turn1_survival`).

It only moves the camera. It never drives, steers or touches pedals.

## Quick start

### Requirements

| What | Version used | For |
|---|---|---|
| Windows 10/11 | 11 | everything (window focus, OBS hotkeys, Premiere) |
| Assetto Corsa (Steam) + **Content Manager** | AC 1.16.4 | replays |
| **Custom Shaders Patch** | 0.3.2-preview2 | the camera app |
| **OBS Studio** | 32.1 | real-time recording |
| **Premiere Pro** | 2024+ | the editable project (optional: the MP4s don't need it) |
| **Python** | 3.10+ with `numpy pillow scipy aiohttp` | bridge + pipeline |
| **ffmpeg** on PATH | 7.x | every media step |
| faster-whisper in a second Python (optional) | | voice timing + voice QA |
| An NVIDIA/AMD GPU that holds 60 fps at your capture size | RTX 3070 laptop | stutter-free takes |

### Setup (once per PC)

```powershell
git clone https://github.com/longmdl/ac-ai-director
cd ac-ai-director
pip install numpy pillow scipy aiohttp
pip install -e python                       # the bridge + ai-director CLI
copy pipeline\acd_config.example.ini acd_config.ini   # then edit the paths in it
```

1. **Camera app**: drag `dist/ai_director_v0.3.0.zip` onto Content Manager and click Install (details below).
2. **AC graphics**: apply [docs/GRAPHICS_SETTINGS.md](docs/GRAPHICS_SETTINGS.md) (60 fps cap, 1-face reflections) and turn
   off HUD apps on the replay desktop.
3. **OBS**: `powershell -ExecutionPolicy Bypass -File pipeline\obs\install_obs_profile.ps1` ([docs/OBS_SETUP.md](docs/OBS_SETUP.md)).
4. **Fonts** (Alexandria, Inter, Roboto; OFL): `powershell -ExecutionPolicy Bypass -File pipeline\premiere_panel\install_fonts.ps1`.
5. **Premiere panel** (optional): `powershell -ExecutionPolicy Bypass -File pipeline\premiere_panel\install.ps1`, then
   restart Premiere: the bridge starts by itself. Agents can then open and drive Premiere with `premiere_ctl.py`. Undo: `uninstall.ps1`. See [pipeline/premiere_panel/README.md](pipeline/premiere_panel/README.md).
6. **Voice tools** (optional): `python -m venv %USERPROFILE%\voice-env` and `%USERPROFILE%\voice-env\Scripts\pip install faster-whisper`,
   then set `voice_py` in `acd_config.ini`.

### Make a video

Open your agent in the repo folder and ask, for example: *"New SUM academy video from replay X: find the lap-1 incidents,
plan 25 shots, record them, and build the video with my voice-over in voice/user_raw."* The agent follows
[AGENTS.md](AGENTS.md). By hand:

```powershell
python pipeline\tools\new_project.py my_video --title "My video" --replay my_race.acreplay --track shanghai
# write projects\my_video\_files\docs\script.txt and edit scripts\plan.py (shots) + scripts\edit.py (timing)
python pipeline\tools\run_pipeline.py projects\my_video analyse
# start AC on the replay + bridge + OBS (docs/SETUP_AND_LAUNCH.md), then:
python pipeline\tools\run_pipeline.py projects\my_video record
# put the voice-over in _files\voice\user_raw\01.wav .. (template: docs/VOICEOVER_SCRIPT_TEMPLATE.md), then:
python pipeline\tools\run_pipeline.py projects\my_video voice edit comp mix deliver premiere
```

Output: `projects/my_video/final.mp4`, `<name>.prproj`, `premiere_media/`, and in `_files/deliverables/` the 15 s cut,
SRT and 720p previews.

**Rebuilding the example's media.** Footage, voices and music are not in git. To rebuild `premiere_media/` for
`examples/turn1_survival` you need its replay (or your own: change `replay=` in `_files/project.ini` and re-plan): run
the `record` stage, add a voice-over, then `voice edit comp mix deliver premiere`. The shipped `turn1_survival.prproj` and
XML show the finished timeline layout; their media will be offline until you rebuild or relink.

### QA gates (a delivery or Premiere build is refused while any fails)

- **Camera gates** (`gates.py`): no camera inside geometry, under the ground or through cars.
- **Overlay QA** (`comp.py qa`): every frame's text and cards checked for overlaps, uneven gaps and safe area.
- **Voice QA + timeline lint** (`voice_qa.py`): no clipped last words or loud tails, fades in place, last word heard by
  speech-to-text, no overlaps or masking, the 15 s cut never mutes mid-word, Premiere XML and media match, .prproj fresh.
- **Motion lint** (`motion_lint.py`): no held, cloned or retimed frames and no speed/fps filters (these fail). AC lag in the
  raw takes (3+ identical frames) is listed in a one-line stutter report for you to check by eye; `MOTION_STRICT=1` fails on it.

## Speed

A full 137 s video renders in about 10 minutes with 4 worker processes (`JOBS=4`); a re-run with nothing changed takes
seconds, because shots whose inputs did not change are skipped (`FORCE=1` re-renders) and the overlay QA reuses the render's
per-frame checks. Close the project in Premiere before rendering: it locks the media files. Details and measurements:
[docs/EDIT_QC_DELIVER.md](docs/EDIT_QC_DELIVER.md#speed-from-26-dec-2026-output-pixel-identical-to-the-old-path).

## Camera director

### 1. Install the camera app with Content Manager

1. Download **`ai_director_v0.3.0.zip`** from [`dist/`](dist/ai_director_v0.3.0.zip) (open it on GitHub and click the download button).
2. Open Content Manager and **drag the zip onto its window**. An install banner appears at the top; click **Install**. CM copies it to `<AC root>\apps\lua\ai_director\`.
   - No drag and drop? Unzip it and copy the `apps` folder into your AC root (`C:\Program Files (x86)\Steam\steamapps\common\assettocorsa`), merging folders.
3. Start any session in AC, or open a replay (replays are where this shines).
4. Open the in-game apps sidebar (move the mouse to the right edge of the screen) and click **AI Director**. The window shows the bridge status and has a **Start FPV chase** button, which works even without the bridge.

To update, drag the new zip onto CM again. To uninstall, delete `apps\lua\ai_director`.

### 2. Run the bridge

The bridge is a small local server on `127.0.0.1:9787` (never exposed to your network). The game connects out to it, and anything that can make an HTTP request can then drive the camera.

```powershell
git clone https://github.com/longmdl/ac-ai-director
cd ac-ai-director\python
pip install -e .
ai-director-bridge          # leave this running
```

With AC running and the app loaded, the AI Director window should say `connected (websocket)` (or `http`, the poll fallback, which also works). Check it from a second terminal:

```powershell
ai-director ping
ai-director cars
ai-director shot orbit radius=8 rate=30
ai-director release
```

### 3. Wire it to a coding agent (Claude Code, Codex, Antigravity, Cursor, ...)

There is no agent-specific plugin: any agent that can run terminal commands can direct the camera through the `ai-director` CLI, or with plain HTTP. Setup is the same for all of them:

1. Keep `ai-director-bridge` running and AC open with the app loaded.
2. Open your agent in this repo folder. It picks up [`AGENTS.md`](AGENTS.md) (Codex, Antigravity, Cursor and most others read it; Claude Code reads it through [`CLAUDE.md`](CLAUDE.md)), which tells it what commands exist and the rules to follow.
3. Ask in plain words, for example:
   > A replay is loaded in AC. Check the bridge, list the cars, then give me a slow 180° orbit on the leader, cut to a low tripod at the apex for the car behind, and finish with a drone chase. Tweak the framing until it looks good, then release the camera.

The agent must run on the same PC as AC, because the bridge only listens on `127.0.0.1`. Cloud-only agents can't reach it.

#### Calling the bridge directly

Every command is one JSON POST, so you can also wire it from your own scripts, Node, OBS scripts, etc.:

```bash
curl -s -X POST http://127.0.0.1:9787/command \
  -H "Content-Type: application/json" \
  -d '{"cmd": "set_camera_shot", "params": {"shot_type": "orbit", "params": {"radius": 8, "rate": 30}}}'
```

Response: `{"ok": true, "data": {...}, "error": null}`. `GET /status` shows whether the game is connected. Requests from web pages (with an `Origin` header) are refused on purpose.

#### Commands at a glance

| cmd | what it does |
|---|---|
| `ping`, `get_state`, `list_cars` | health check, camera/replay state, cars with index, driver and speed |
| `get_shot_defaults {shot_type}` | every param of a shot with default, range and a one-line doc (agents should call this first) |
| `set_camera_shot {shot_type, params, blend_in?, transition?}` | start a shot; `transition` = `blend`, `cut`, `dip_black`, `dip_white` |
| `update_shot_params {params}` | live-tweak the running shot |
| `focus {car, transition?}` | switch the focused car |
| `record_take`, `stop_take`, `list_takes`, `import_dronecampro {slot}` | record and reuse camera moves |
| `set_camera_fx {shake?, punch?, ...}` | handheld shake and punch-ins |
| `replay_drive`, `shot_run` | scripted replay speed and timed shot sequences |
| `release_camera {blend_out?}` | hand the camera back to AC |

The CLI wraps all of these: run `ai-director --help`, or `ai-director raw '{"cmd": "...", "params": {...}}'` for anything else. In Windows PowerShell 5.1, escape the inner quotes or they get stripped: `ai-director raw '{\"cmd\": \"ping\"}'`.

### Camera troubleshooting

- **App not in the apps sidebar:** CSP is missing or too old, or the zip landed in the wrong folder. The path must be `apps\lua\ai_director\manifest.ini`.
- **Window says disconnected:** start `ai-director-bridge` first; the app reconnects on its own.
- **`bridge not reachable`** from the CLI: the bridge isn't running, or something else is using port 9787.
- **Depth of field does nothing:** `dof=true` needs YEBIS post-processing turned on in AC/CM video settings.

## Repo layout

```
lua/ai_director/            CSP Lua camera app (what the zip installs to apps\lua\ai_director)
python/                     local bridge (aiohttp, 127.0.0.1:9787) + ai-director CLI
pipeline/acd_core.py        path config (env > acd_config.ini > defaults)
pipeline/sum_style/         house text style module + OFL fonts + SUM logo
pipeline/premiere_panel/    SUM Bridge CEP panel, installers, live-text .prproj writer, job runner + helper jobs
pipeline/obs/               OBS profile + scene collection + installer
pipeline/tools/             new_project.py, run_pipeline.py
examples/turn1_survival/    worked example: all scripts, plan, voice script, SRT, Premiere project + XML
docs/                       setup, camera API, shot library, pipeline, QA gates, style guide, graphics, voice template
tests/                      Lua (mock CSP) + Python tests
dist/                       Content Manager install zips
```

## For developers

Live editing: from an elevated PowerShell, `powershell -ExecutionPolicy Bypass -File scripts\install_lua_app.ps1` links `apps\lua\ai_director` to the repo (`-Copy` to copy instead). Tests:

```bash
luajit tests/lua/test_director.lua
luajit tests/lua/test_shots.lua
pytest tests/python
```

## Credits and licences

Fonts in `pipeline/sum_style/fonts` are under the SIL Open Font License (licence files alongside). The SUM logo belongs to
Saigon United Motorsport. Premiere's "Basic Title" template is read from your own Premiere install and never shipped.
Shot library studied from Drone Camera Pro (see docs/DRONECAMPRO_NOTES.md).
