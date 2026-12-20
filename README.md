# Assetto Corsa AI Film Director

A cinematic camera director for Assetto Corsa + Custom Shaders Patch (CSP). You (or an AI coding agent) send high-level shot commands like "orbit car 3 at 8 m" over a local bridge, and a CSP Lua app flies the camera inside AC, frame by frame, live or in replays.

**Version 0.2.0.** Shots: `fpv_chase`, `drone_follow`, `orbit`, `tripod`, `trackside`, `mount`, `keyframe_path`, `take_playback`, plus takes (record a move and reuse it, or import Drone Camera Pro AutoMove slots), camera FX and dip/cut transitions. Full reference: [docs/SHOTS.md](docs/SHOTS.md) and [docs/PROTOCOL.md](docs/PROTOCOL.md).

It only moves the camera. It never drives, steers or touches pedals.

## What you need

- Assetto Corsa (Steam) with **Content Manager**.
- **Custom Shaders Patch** 0.3.x (tested on 0.3.2-preview2). Install or update it in Content Manager → Settings → Custom Shaders Patch.
- **Python 3.10+** for the bridge, only if you want to control the camera from outside the game.

## 1. Install the mod with Content Manager

1. Download **`ai_director_v0.2.0.zip`** from [`dist/`](dist/ai_director_v0.2.0.zip) (open it on GitHub and click the download button).
2. Open Content Manager and **drag the zip onto its window**. An install banner appears at the top; click **Install**. CM copies it to `<AC root>\apps\lua\ai_director\`.
   - No drag and drop? Unzip it and copy the `apps` folder into your AC root (`C:\Program Files (x86)\Steam\steamapps\common\assettocorsa`), merging folders.
3. Start any session in AC, or open a replay (replays are where this shines).
4. Open the in-game apps sidebar (move the mouse to the right edge of the screen) and click **AI Director**. The window shows the bridge status and has a **Start FPV chase** button, which works even without the bridge.

To update, drag the new zip onto CM again. To uninstall, delete `apps\lua\ai_director`.

## 2. Run the bridge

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

## 3. Wire it to a coding agent (Claude Code, Codex, Antigravity, Cursor, ...)

There is no agent-specific plugin: any agent that can run terminal commands can direct the camera through the `ai-director` CLI, or with plain HTTP. Setup is the same for all of them:

1. Keep `ai-director-bridge` running and AC open with the app loaded.
2. Open your agent in this repo folder. It picks up [`AGENTS.md`](AGENTS.md) (Codex, Antigravity, Cursor and most others read it; Claude Code reads it through [`CLAUDE.md`](CLAUDE.md)), which tells it what commands exist and the rules to follow.
3. Ask in plain words, for example:
   > A replay is loaded in AC. Check the bridge, list the cars, then give me a slow 180° orbit on the leader, cut to a low tripod at the apex for the car behind, and finish with a drone chase. Tweak the framing until it looks good, then release the camera.

The agent must run on the same PC as AC, because the bridge only listens on `127.0.0.1`. Cloud-only agents can't reach it.

### Calling the bridge directly

Every command is one JSON POST, so you can also wire it from your own scripts, Node, OBS scripts, etc.:

```bash
curl -s -X POST http://127.0.0.1:9787/command \
  -H "Content-Type: application/json" \
  -d '{"cmd": "set_camera_shot", "params": {"shot_type": "orbit", "params": {"radius": 8, "rate": 30}}}'
```

Response: `{"ok": true, "data": {...}, "error": null}`. `GET /status` shows whether the game is connected. Requests from web pages (with an `Origin` header) are refused on purpose.

### Commands at a glance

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

## Troubleshooting

- **App not in the apps sidebar:** CSP is missing or too old, or the zip landed in the wrong folder. The path must be `apps\lua\ai_director\manifest.ini`.
- **Window says disconnected:** start `ai-director-bridge` first; the app reconnects on its own.
- **`bridge not reachable`** from the CLI: the bridge isn't running, or something else is using port 9787.
- **Depth of field does nothing:** `dof=true` needs YEBIS post-processing turned on in AC/CM video settings.

## For developers

```
lua/ai_director/      CSP Lua app (what the zip installs to apps\lua\ai_director)
python/               local bridge (aiohttp) + CLI
tests/lua/            mock CSP runtime and offline tests (LuaJIT + lua-cjson)
scripts/              install_lua_app.ps1: junction the repo into AC for live editing
docs/                 PROTOCOL.md, SHOTS.md, DRONECAMPRO_NOTES.md
dist/                 release zip for Content Manager
```

Live editing: from an elevated PowerShell, `powershell -ExecutionPolicy Bypass -File scripts\install_lua_app.ps1` links `apps\lua\ai_director` to the repo (`-Copy` to copy instead). Offline tests:

```bash
luajit tests/lua/test_director.lua
luajit tests/lua/test_shots.lua
```
