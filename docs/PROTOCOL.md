# Bridge protocol (v1)

All traffic stays on `127.0.0.1:9787`. The Python bridge is the only listener; the CSP Lua app dials out to it (CSP Lua cannot open a listening socket).

```
CSP Lua app ──ws://127.0.0.1:9787/game──▶ bridge ◀──POST /command── controller (CLI today, MCP server in Phase 3)
             (fallback: POST /game/poll)
```

## Controller → bridge

`POST /command` with `Content-Type: application/json`:

```json
{"cmd": "set_camera_shot", "params": {...}, "timeout": 5}
```

Response: `{"ok": true, "data": {...}, "error": null}`. HTTP 503 if the game isn't connected, 504 on timeout.

`GET /status` returns connection state plus the last state heartbeat from the game.

Requests with an `Origin` header, a non-JSON content type, or a Host other than `127.0.0.1:9787` / `localhost:9787` are refused, so web pages cannot drive the camera.

## Bridge ↔ game messages

| Direction | Shape |
|---|---|
| bridge → game | `{"type": "hello_ack"}` on connect |
| bridge → game | `{"id": "c12", "cmd": "...", "params": {...}}` |
| game → bridge | `{"type": "hello", "app": "ai_director", "version": "0.1.0", "protocol": 1}` |
| game → bridge | `{"type": "result", "id": "c12", "cmd": "...", "ok": true, "data": {...}}` or `"ok": false, "error": "..."` |
| game → bridge | `{"type": "state", "data": {...}}` every 0.5 s |

## Commands (Phase 1)

| cmd | params | returns |
|---|---|---|
| `ping` | none | `{pong, version, protocol}` |
| `get_state` | none | camera held/blend, active shot + params, `sim` (is_replay, is_paused, focused_car, cars_count, camera_mode, replay_playback_rate) |
| `list_cars` | none | `{cars: [{index, driver, model, speed_kmh, focused}]}` |
| `get_shot_defaults` | `{shot_type}` | default params for that shot |
| `set_camera_shot` | `{shot_type, params?, blend_in?}` | shot status. Grabs the camera if needed and flies in from the current view. |
| `update_shot_params` | `{params}` | live-tweaks the running shot without restarting it |
| `release_camera` | `{blend_out?}` | blends back to AC's camera, then releases it |

Unknown params or wrong types are rejected; numbers are clamped to safe ranges.

## `fpv_chase` params

| param | default | meaning |
|---|---|---|
| `car` | -1 | car index; -1 follows the focused car |
| `distance` | 6.0 | m behind the car |
| `height` | 1.8 | m above the car (world up) |
| `lateral` | 0.0 | m to the car's right (+) or left (-) |
| `lookAhead` | 4.0 | m ahead of the car to aim at |
| `lookHeight` | 0.6 | m above the car origin to aim at |
| `positionSmoothing` | 0.35 | s, spring time on the drone's offset (higher = floatier swing in turns) |
| `lookSmoothing` | 0.12 | s, spring time on the aim point |
| `velocityAlign` | 0.6 | 0 follows the car's nose, 1 follows its direction of travel (drifts) |
| `bankPerG` | 10 | degrees of roll per g of lateral acceleration |
| `maxBank` | 18 | degrees, roll clamp |
| `bankSmoothing` | 0.25 | s |
| `fov` | 70 | vertical FOV, degrees |
| `dof` | false | auto-focus on the car (needs YEBIS post-processing) |
| `groundClearance` | 0.6 | m, minimum height above the track |
| `avoidOcclusion` | true | pull the drone in when a wall blocks the view of the car |

## Timing rules

- Springs run on **simulation time**, so a shot recorded at 0.25x and sped up 4x in post looks the same as real time.
- While the replay is **paused**, the frame is frozen (what you preview is what records). The exception is the first ~2 s after a shot starts or its params change, so a new framing settles without un-pausing.
- Camera blends in/out run on wall-clock time.

## Commands added in v0.2 (shot library)

Full param reference and recipes: [SHOTS.md](SHOTS.md). Background: [DRONECAMPRO_NOTES.md](DRONECAMPRO_NOTES.md).

| cmd | params | returns |
|---|---|---|
| `set_camera_shot` | now also `transition` (`blend` default, `cut`, `dip_black`, `dip_white`) and `transition_time` (s) | shot status, or `{pending}` for dips |
| `get_shot_defaults` | `{shot_type}` | now also `schema`: per param default, min/max, enum, doc |
| `focus` | `{car, transition?, transition_time?}` | switches focus, optionally on a dip |
| `record_take` | `{name, car?, target?, max_seconds?}` | starts sampling the live camera relative to the car |
| `stop_take` | none | `{name, samples, duration, saved}` |
| `list_takes` | none | `{takes, recording, folder}` |
| `import_dronecampro` | `{slot: 0-9}` | loads DroneCamPro AutoMove slot as take `dcp_<slot>` |
| `set_camera_fx` | `{shake?, shakeFrequency?, shakePosition?, punch?, punchDecay?}` | current fx |

Added in v0.4: `list_presets`, `save_preset {name, shot_type?, params?, overwrite?}`, `hold_camera {hold, mode?, blend?}`; shot types `dynamic_chase`, `driver_head` and
`preset` (`params.preset` = name), also inside `shot_run`.

New `shot_type`s: `drone_follow`, `orbit`, `tripod`, `keyframe_path`, `take_playback`. All accept `car` and work inside `shot_run`.
