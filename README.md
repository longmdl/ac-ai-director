# Assetto Corsa AI Film Director

An agentic camera director for Assetto Corsa + Custom Shaders Patch: an LLM sends high-level shot intent, and a CSP Lua app does all the frame-rate camera work inside AC's replay engine.

**Status: v0.2**: Phase 1 + replay driver / `shot_run`, plus a shot library built from studying Drone Camera Pro: `drone_follow`, `orbit`, `tripod`, `keyframe_path`, `take_playback`, takes (record + DroneCamPro import), FX and dip transitions. See [docs/SHOTS.md](docs/SHOTS.md). Target setup: CSP 0.3.2-preview2, AC at `C:\Program Files (x86)\Steam\steamapps\common\assettocorsa`.

Out of scope by design: any car driving, steering or pedal control.

## Layout

```
ac-ai-director/
├── lua/ai_director/              # CSP Lua app → <AC root>\apps\lua\ai_director\
│   ├── manifest.ini
│   ├── ai_director.lua           # entry: script.update loop + test window
│   └── src/
│       ├── config.lua            # bridge address (hard-locked to 127.0.0.1)
│       ├── bridge.lua            # WebSocket client, HTTP-poll fallback
│       ├── director.lua          # command router, active shot, state heartbeat
│       ├── camera_rig.lua        # ac.grabCamera, ownShare blend in/out, pose apply, DOF
│       ├── spring.lua            # critically damped springs (frame-rate independent)
│       ├── ground.lua            # physics.raycastTrack ground clamp + line-of-sight
│       └── shots/fpv_chase.lua   # Phase 1 shot
├── python/                       # local bridge (Phase 3 adds the MCP server here)
│   ├── pyproject.toml
│   └── ai_director_bridge/
│       ├── server.py             # aiohttp, 127.0.0.1:9787 only
│       └── cli.py                # test client
├── tests/lua/                    # mock CSP runtime + tests for the Lua app (plain LuaJIT)
├── scripts/install_lua_app.ps1   # junction the app into AC
└── docs/PROTOCOL.md              # commands, params, timing rules
```

Planned for later phases: `shots/spline_flyby.lua`, `orbit_hero.lua`, `static_whip.lua`, `src/replay.lua` + `src/telemetry.lua` (Phase 2), `python/ai_director_mcp/` with `capture_preview` and the OBS + FFmpeg pipeline (Phase 3).

## Install

1. **Lua app.** From an elevated PowerShell in the repo root:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\install_lua_app.ps1
   ```
   This makes `apps\lua\ai_director` a junction to the repo, so edits in the repo are what AC loads (restart the session to pick up changes). Use `-Copy` to copy instead, or just copy `lua\ai_director` there by hand.
2. **Bridge.** Python 3.10+:
   ```powershell
   cd python
   pip install -e .
   ai-director-bridge          # or: python -m ai_director_bridge.server
   ```

## Phase 1 test plan (in game)

1. Start the bridge, then load any session in AC (a replay is ideal) and open **AI Director** from the CSP apps taskbar.
2. The window should say `connected (websocket)`. If it says `http`, your CSP build lacks `web.socket` and the poll fallback is in use; that's fine.
3. Click **Start FPV chase** in the window. The camera should fly from the current view to behind the car in under a second.
4. From a terminal:
   ```powershell
   ai-director ping
   ai-director cars
   ai-director chase distance=8 height=2.5 velocityAlign=0.9 dof=true
   ai-director tweak lateral=2 positionSmoothing=0.6
   ai-director release
   ```
5. Things to look at: no clipping under the track over crests and kerbs, drone banks *into* corners, it pulls in at walls/barriers instead of looking through them, and pausing the replay freezes the frame.

## Offline tests

```bash
luajit tests/lua/test_director.lua     # needs lua-cjson; runs the real app code against a mock CSP
luajit tests/lua/test_shots.lua        # shot library, takes, DroneCamPro import, fx, transitions
```
