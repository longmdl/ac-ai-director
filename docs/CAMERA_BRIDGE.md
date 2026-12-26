# Driving the camera through the bridge

```
CSP Lua app (inside acs.exe) ──ws://127.0.0.1:9787/game──▶ bridge (python, aiohttp) ◀──POST /command── you
```

CSP Lua can't listen on a port, so the Python bridge is the only listener and the game dials out to it
(HTTP poll fallback on `/game/poll`). You talk to the bridge only.

## Endpoints

| | |
|---|---|
| `POST /command` | `{"cmd": "...", "params": {...}, "timeout": 10}` → `{"ok": bool, "data": ..., "error": ...}`. 503 = game not connected, 504 = timeout |
| `GET /status` | connection state + last heartbeat from the game |
| `GET /events?since=N` | `{"events": [{"kind", "data"}...], "next": M}`. Async results (`shot_done`, `live_tick`, `drive_done`, `screenshot`, `diag_dt`) arrive here |

No `Origin` header, JSON content type only, Host must be `127.0.0.1:9787` or `localhost:9787` (CSRF guard).

## Two ways to call it

1. **CLI** (stdlib only), from `python`:
   `python -m ai_director_bridge.cli <action> key=value ...` (values may be JSON: `offset=[2,1.5,-6]`).
   Actions: `ping`, `state`, `cars`, `shot <type> ... [--transition cut|blend|dip_black|dip_white] [--blend s]`,
   `tweak ...`, `defaults <type>`, `focus <car> [--transition dip_black]`, `fx shake=1.5`,
   `record <name>` / `stop-take` / `takes` / `import-dcp <slot>`, `release`, `raw '{"cmd":...,"params":...}'`.
2. **Python helper** used by every video script: `ctl.py` (copy it from `turn1_survival\`):
   `call(cmd, params)`, `mark()` (current event cursor), `wait_event(kind, since, timeout, pred)`, `status()`.
   Also runnable: `python ctl.py list_cars` or `python ctl.py replay_info`.

## Commands (all of them, from `lua\ai_director\src\director.lua`)

| cmd | params | notes |
|---|---|---|
| `ping` | | `{pong, version: "0.2.0", protocol: 1}` |
| `get_state` | | camera held, active shot, `sim` (is_replay, is_paused, focused_car, cars_count, ...), current `run` |
| `list_cars` | | `[{index, driver, model, skin, speed_kmh, focused}]`. **Car index = the index used everywhere** |
| `get_shot_defaults` | `{shot_type}` | every param: default, min/max, enum, one-line doc. Call it before using a shot |
| `set_camera_shot` | `{shot_type, params, blend_in?, transition?, transition_time?}` | live, free-running shot |
| `update_shot_params` | `{params}` | tweak the running shot without restarting it |
| `release_camera` | `{blend_out?}` | always release when finished |
| `focus` | `{car, transition?}` | switch AC's focused car |
| `replay_info` | | `{length_s, time_s, sim}` |
| `replay_seek` | `{t}` | seconds from replay start; pauses there |
| `replay_drive` | `{t0, t1, keys?, fps?, hold?, settle?}` | frame-locked replay driver (`keys` = `[[t, rate], ...]`). Event `drive_done` |
| `replay_stop`, `pause {paused}` | | |
| **`shot_run`** | see below | **the workhorse for production** |
| `screenshot` | `{path}` | PNG via AC, event `screenshot` |
| `apps_hidden {hidden}`, `set_ac_camera {mode}` | | |
| `record_take`, `stop_take`, `list_takes`, `import_dronecampro {slot}`, `set_camera_fx {...}` | | takes and fx, see `docs\SHOTS.md` |
| `telemetry_dump {from, to, step}` | | streams every car's state frame by frame (slow; prefer reading the .acreplay file directly, see PIPELINE.md) |
| `diag_dt`, `eval`, `eval_frames` | | dev only. `eval` runs Lua in the game: don't use it in production, and it must be removed before a public release |

## `shot_run`: one shot over a replay window, with QC

```python
call("shot_run", dict(
    id="s05_weave1", shot_type="drone_follow", params={...}, car=15,
    t0=59.4, t1=70.6,          # replay seconds
    fps=60, hold=1, settle=40, # frame-locked mode: each output frame held `hold` rendered frames; `settle` frames at t0 for springs
    desktop=3, overlay=False,  # desktop 4 (clean), all apps hidden. names=True would show driver names
    still_path=None,           # PNG written ~4 frames after the end (used for stills/scouting)
    marker=True, live=True, preroll=1.5,   # recording mode, see below
))
done = wait_event("shot_done", m, timeout=900, pred=lambda d: d["id"] == "s05_weave1")
# done = {id, report (QC gates), timeline [[k, T, px,py,pz, lx,ly,lz, ux,uy,uz, fov], ...], still, still_err}
```

What it does: focuses `car`, sets the desktop, hides apps, turns driver names and the racing line off, starts the
shot, then either

- **frame-locked** (`live` false, default): steps the replay one output frame at a time (`fps`, `hold`). Not real time,
  no usable audio. Use it for **QC gates and stills** (`fps=20` is enough for gates).
- **live** (`live=true`): seeks to `t0 - preroll`, settles, then plays at **1x real time** to `t1` and pauses. Use it
  for **recording** (AC's sound is right only at 1x). Emits `live_tick` every 15 frames.

`marker=true` draws a 14-block binary frame counter across the top 2.5 % of the frame (outside the 16:9/9:16 crop).
`record.py` decodes it from the OBS file to find exactly which recorded frame is output frame 0, so the cut
is frame-accurate and the pose timeline lines up with overlays.

The `timeline` gives the camera pose for every output frame, so overlays (pointer lines to cars, racing lines)
are projected onto the video in post with `proj.py` (`cam()`, `px()`).

### QC gates in the `report` (computed in game, per frame, frame-locked mode only)

| Gate | Fails when |
|---|---|
| `CLIPCHECK` | two cars' footprints overlap near the subject (a real contact shows up here too: read it, don't blindly reject) |
| `CAMCHECK` | track geometry blocks the camera's view of the subject |
| `EYECHECK` | camera below the track surface |
| `FLYCHECK` | camera path passes through or skims (< 0.6 m) geometry |
| `GROUNDCHECK_cm` / `FLOATCHECK_cm` | subject's tyres sunk into / floating above the surface |

Physics raycasts only see the track's physics mesh: trees, banners and crowd are not tested, so always look at the stills too.
`record.py` refuses to record a shot unless `CAMCHECK`, `EYECHECK` and `FLYCHECK` are PASS.
(These are the "racing-academy-blender QC gates", AC edition.)

## Shot types (v0.2)

Local coordinates are `[right, up, forward]` metres from the tracked point. `heading`: `world` (frame frozen at start,
helicopter), `yaw` (car heading, level horizon), `travel` (direction of travel), `rigid` (full car orientation).
Full reference: [../ac_app/SHOTS.md](../ac_app/SHOTS.md).

| shot | use it for | params used in our videos |
|---|---|---|
| `drone_follow` | chase, high follow, helicopter | `offset=[0,9,-16] aimOffset=[0,0,8] fov=55 heading=yaw headingLag=.5` (high), `offset=[0,3.2,-9] aimOffset=[0,0,4] heading=travel headingLag=.3` (chase), `heading=world` (car moves through a fixed-orientation frame) |
| `tripod` | trackside planted cam, broadcast long lens | `place=world position=[x,y,z] fov=34..42 lookSmoothing=.08..15`, or `zoom=lock frameHeight=11 maxFov=50` |
| `orbit` | hero / end shots | `radius=8 height=1.6 angle=160 rate=-10 fov=55` |
| `keyframe_path` | fixed overhead / crane / any authored move | `space=world`, two identical keys = a static world camera (`lib.world()`) |
| `take_playback` | replay a recorded or Drone Camera Pro move | `take=dcp_3 attach=rigid mirror=true` |
| `f1_study` (v0.3) | 19 presets from studying F1 (2025): on-car whip, low banking lead, pass-by whip, kerb cam, helicopter. Read [../ac_app/F1_STUDY.md](../ac_app/F1_STUDY.md) | `preset="test_wheel_to_driver" format="vertical"` for 9:16; `mirror=true` for the other side |
| `trackside`, `mount`, `fpv_chase` | older shots | `mount` = cockpit/on-car: use sparingly |

`plan.py` in `turn1_survival` has helpers: `tp(s, side, extra, h)` gives a world point at lap distance `s` on the
track edge (from `line.py`), `drone()`, `pod()`, `orbit()`, `heli()`.

## Gotchas learned the hard way

- In AC, `cross(forward, up)` points **left**; `car.side` is the car's left.
- Springs smooth the car-relative offset and run on sim time; a paused replay is a frozen frame except a short settle window after a shot or param change.
- `ac.setReplayPosition` is called with **ms** in our `replay.lua` (verified in game). You always pass seconds to the bridge.
- Car indices are AC's slots, not race positions. Many slots can be empty or spectators: use `list_cars` and the replay's own data.
- The AC copy of the app is not a link: changes in `ac_app` do nothing until copied to `<AC root>\apps\lua\ai_director\`.
