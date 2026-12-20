# Instructions for coding agents

This repo is a camera director for Assetto Corsa. You control the in-game camera by calling a local bridge.
You only move the camera: never try to drive, steer or control pedals.

## Before you start

1. The user runs AC with the AI Director app loaded and the bridge (`ai-director-bridge`) running.
   If the bridge isn't running, ask the user to start it (`cd python && pip install -e . && ai-director-bridge`)
   rather than starting a long-running server yourself, unless they ask you to.
2. Check the link: `ai-director ping`. `bridge not reachable` = bridge down. HTTP 503 = AC/app not connected.
3. Discover before you shoot: `ai-director state`, `ai-director cars`, and `ai-director defaults <shot_type>`
   for every shot you plan to use (it returns each param's default, range, allowed values and a doc line).

## How to call it

- CLI (preferred, stdlib only): `ai-director <action> key=value ...`. Values may be JSON (`offset=[2,1.5,-6]`).
  - `ai-director shot <shot_type> key=value ... [--transition cut|blend|dip_black|dip_white] [--blend s]`
  - `ai-director tweak key=value ...` (live-update the running shot)
  - `ai-director focus <car> [--transition dip_black]`, `ai-director fx shake=1.5`
  - `ai-director record <name>` / `stop-take` / `takes` / `import-dcp <slot>`
  - `ai-director release`
  - Anything else: `ai-director raw '{"cmd": "...", "params": {...}}'`
    (Windows PowerShell 5.1 strips the inner quotes; escape them: `'{\"cmd\": \"ping\"}'`)
- HTTP: `POST http://127.0.0.1:9787/command` with `Content-Type: application/json` and
  `{"cmd": "...", "params": {...}, "timeout": 5}`. Do not send an `Origin` header.
- Every reply is `{"ok": bool, "data": ..., "error": ...}`. If `ok` is false, read `error`: unknown params and
  wrong types are rejected, numbers are clamped to safe ranges.

## Shots

`fpv_chase`, `drone_follow`, `orbit`, `tripod`, `trackside`, `mount`, `keyframe_path`, `take_playback`.
Local coordinates are `[right, up, forward]` in metres. Read `docs/SHOTS.md` for concepts (`target`, `heading`,
focus modes) and recipes, including `replay_drive` speed ramps, and `docs/PROTOCOL.md` for the core commands.
For `shot_run` (timed shots), see the `handlers.shot_run` comment in `lua/ai_director/src/director.lua`.

## Rules of thumb

- Car indices come from `cars`; `car=-1` means the focused car.
- Prefer `tweak` over restarting a shot when adjusting framing; it keeps the move continuous.
- Paused replay = frozen frame (except ~2 s settle after a change), so you can set up a shot while paused.
- AC audio only matches at 1x replay speed; ask before using slow motion if the user is recording sound.
- Always `release` the camera when finished.
