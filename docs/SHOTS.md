# Shot library (v0.4)

Every shot is started with `set_camera_shot {shot_type, params, blend_in?, transition?, transition_time?}` and
live-tweaked with `update_shot_params {params}`. `get_shot_defaults {shot_type}` returns every param with its
default, range, allowed values and a one-line doc, so an LLM can discover the library at runtime.

Existing shots `fpv_chase`, `trackside` and `mount` are unchanged. Most of the new ones are ported from studying **Drone Camera Pro 0.4.3** (riseart inc.), a manual gamepad drone app for
CSP. See [DRONECAMPRO_NOTES.md](DRONECAMPRO_NOTES.md) for what was taken and why.

## Concepts shared by the new shots

**Local coordinates** are always `[right, up, forward]` in metres, relative to the tracked point.

**`target`**, the point on the car the camera tracks: `body` (bounding-box centre, default), `origin`
(AC's car origin, near the floor), `wheel_fl`, `wheel_fr`, `wheel_rl`, `wheel_rr`. `targetOffset` adds a local
offset in the car's own frame (e.g. `[0, 0.8, 2.1]` = the nose, `[0, 1.1, -2.2]` = the rear wing).

**`heading`**, the frame the camera rides in:

| heading | what it looks like |
|---|---|
| `world` | Frame frozen at shot start. The camera translates with the car but never turns: helicopter / parallel tracking, car rotates under the lens. |
| `yaw` | Car heading, horizon level. Classic chase and orbit. |
| `travel` | Direction of travel. In a drift the car slides sideways through the frame instead of the camera swinging wide. |
| `rigid` | Full car orientation incl. pitch and roll. Hard-mounted rigs: bumper, wheel, wing cams. Horizon tilts with the car. |

`headingLag` (s) lets the frame trail the car through turns (DroneCamPro's heading lag). 0 = locked.

**Focus**: `focus = off | subject | raycast | fixed`. `raycast` is a real AF point: focuses on whatever is under
the frame centre (cars, then track), rejecting one-frame glitches. `fixed` + keyframed `focusDistance` = rack focus.

**Transitions** on `set_camera_shot`: `blend` (default, eased over `blend_in`), `cut`, `dip_black`, `dip_white`
(fade out, hard cut on the black frame, fade in; `transition_time` is the total).

## `drone_follow` (the DroneCamPro camera, driven by intent)

Holds `offset` from the target in the `heading` frame, plus an optional **live move** on the six camera axes:

| param | default | meaning |
|---|---|---|
| `offset` | `[0, 2, -7]` | start position, local |
| `aim` | `subject` | `subject` = keep the car framed; `locked` = lens fixed to the frame (car moves through shot) |
| `aimOffset` | `[0, 0, 2]` | look-at point offset, local (aim = subject) |
| `pan`, `tilt`, `roll` | 0 | deg. With aim = subject, pan/tilt shift the framing (rule of thirds). Roll = dutch angle. |
| `truckRate`, `pedestalRate`, `dollyRate` | 0 | m/s: sideways, up, along the lens (dolly stops at `minDistance`) |
| `panRate`, `tiltRate`, `rollRate`, `fovRate` | 0 | deg/s |
| `moveEase` | 0.6 | s to ramp rates in (no jerk at the start of the move) |
| `altitudeLock` | true | moves stay level with the horizon |
| `positionSmoothing`, `lookSmoothing` | 0.3, 0.1 | s springs |

## `orbit`

`radius`, `height`, `angle` (0 behind, 90 right, 180 front), `rate` deg/s, `radiusRate` / `heightRate` m/s for
spirals and crane moves, `maxSweep` to stop after N degrees, `heading`, framing `pan`/`tilt`/`roll`.

## `tripod`

Planted camera that pans to follow (`lookSmoothing` = operator lag on the pan).
`place = auto` (`lead` m ahead, `side` m right/left, `height` above ground) or `world` (`position`).
`zoom = lock` keeps the car the same size (`frameHeight` m visible at the car, FOV in `minFov..maxFov`).
`dollyRate` moves along the first lens axis: with `zoom = lock` that is the **dolly-zoom (vertigo)**.
`truckRate` = slider. `leapfrog = true` re-plants ahead once the car is `leapDistance` past.

## `keyframe_path` (Blender-style)

```json
{"space": "car", "heading": "yaw", "interp": "spline", "ease": "smooth", "speed": 1, "loop": false,
 "keys": [
   {"t": 0, "pos": [-4, 1.0, -7], "fov": 60},
   {"t": 3, "pos": [-6, 2.0,  2], "roll": -8},
   {"t": 6, "pos": [ 0, 1.2,  9], "fov": 32, "ease": "out"}
 ]}
```

Keys: `t` (s, increasing), `pos`, optional `look` (aim point, same space; default = the car), `pan`, `tilt`,
`roll`, `fov`, `focusDistance`, `ease` (`linear|in|out|in_out|smooth`, easing *into* this key). Channels
inherit from the previous key. `space = world` puts keys in world coordinates (crane over a hairpin while
the car drives through). `clock = real` ignores replay speed; `clock = replay` reads key times as replay seconds (use it to
follow a car). `ease` default `auto`: 2 keys = smooth start and stop, 3 or more = no stop at the keys. Never ease at the
points of a path that follows a car: the camera stops at each one and the picture shakes ([SHAKE](SHAKE_LINT.md)). 2 to 64 keys.

## `f1_study`, `swish_pan`, `pass_cam` (v0.3)

From studying *F1* (2025). `f1_study {preset, car, mirror, format}` is the one to use: 19 named shots, described in
[F1_STUDY.md](F1_STUDY.md) with timing, order of shots and tips. They are built on `drone_follow` and two new cameras:

- `swish_pan`: bolted to the car, holds `panFrom`, whips to `panTo` in `panTime` s after `holdBefore`. `mount` is
  `[right, up, forward]` in car sizes (1 = edge of the body, roof, nose), so it fits any car. `clearBody` keeps it out of the bodywork.
- `pass_cam`: planted `lead` m ahead along the track, `side` m from the racing line or the track edge.
  `pass` = `whip` (whip round as the car goes by), `hold` (never moves) or `track`. `moveRate` flies it against the traffic.

## `dynamic_chase` (v0.4): a chase that reacts to the drive

Hangs behind the car and trails it through corners, drops back and widens the lens with speed, closes in under braking, leans a little. In a slide it can line up with the
direction of travel. Parked cars can get a slow orbit. G is worked out from the car's speed through a spring, so nothing trembles. Handheld shake is not part of it.

| param | default | meaning |
|---|---|---|
| `distance`, `height`, `side`, `angle` | 5, 1.5, 0, 0 | place at standstill (m), lens tilt (deg) |
| `aimAhead`, `aimHeight` | 3, 0.3 | m, the point the lens looks at |
| `fov`, `maxFov`, `fullSpeed` | 50, 62, 280 | lens at standstill and at `fullSpeed` km/h |
| `speedBack`, `speedUp` | 1.5, 0 | m further back / higher at `fullSpeed` |
| `gSide`, `gFront`, `gUp`, `maxG`, `gSmoothing` | 0.15, 0.25, 0, 3, 0.45 | m per G: outside of the corner, closer under braking, over crests |
| `rollPerG` | 0.8 | deg lean per side G, 0 = level |
| `headingLag` | 0.35 | s the camera trails the nose: more = more of the car's side in corners |
| `slideFollow`, `slideStart`, `slideFull` | 0.7, 8, 30 | drift handling: share, and the slip angles (deg) where it starts and is complete |
| `bounce`, `heightSmoothing`, `maxVertical` | 0.15, 0.4, 0.35 | share of bumps, height smoothing (s), limit to the car's height (m) |
| `idleAfter`, `idleSpeed`, `idleRate`, `idleBlend`, `idleFov` | 0, 3, 8, 1.5, 38 | slow orbit after that many s of standing still (0 = never) |

## `driver_head` (v0.4): the driver's eyes

Sits where the car puts the driver's head. The head turns into the corner (`lookIntoCorner`, `maxLook`), leans and dives with G (`leanPerG`, `divePerG`, `nodPerG`,
`tiltPerG`, `maxMove`) and keeps the horizon steadier than the car (`horizon`). `pan` = 180 looks back. `eyes_found = false` in the status: the car gives no eye position.

## Presets (v0.4)

`list_presets` shows all. Use one with `set_camera_shot {shot_type: "preset", params: {preset: "chase_low", fov: 60}}` (extra params win), in `shot_run` the same way, in `plan.py`
with `cam(car, "chase_low", fov=60)`. `save_preset {name, shot_type?, params?, overwrite?}` keeps your own (without a shot type: the running shot).

| preset | what it is for |
|---|---|
| `chase_classic`, `chase_low`, `chase_swing`, `chase_drift` | calm chase, speed, the car's side in corners, slides |
| `chase_lesson` | high, steady, no G reaction: for teaching |
| `driver_eyes`, `driver_eyes_still` | in the helmet, with or without head movement |
| `hero_orbit`, `parked_orbit`, `look_around` | slow orbit, orbit when parked, a camera on the car that turns all the way round |
| `push_in`, `pull_out`, `crane_up`, `slide_past` | motion shots |
| `wheel_focus` | front wheel sharp, background soft (depth of field needs YEBIS or a filter that has it) |

## `hold_camera` (v0.4)

`{hold: true, mode: "world"}` freezes the camera where it is and lets the car drive off; `mode: "car"` keeps its place on the car. `{hold: false, blend: 1}` eases back.
A new shot ends the hold.

## Takes: record a move once, reuse it on any car

`record_take {name, car?, target?, max_seconds?}` samples **whatever camera is live** (AC's free cam,
DroneCamPro, or one of our shots) together with the car's pose, while the replay plays. `stop_take` saves
it to `<CSP state>\lua\app\ai_director\takes\<name>.json`. `list_takes` lists them.

`import_dronecampro {slot: 0-9}` loads a DroneCamPro AutoMove recording as take `dcp_<slot>`, so moves
flown by hand with a gamepad in DroneCamPro become presets the director can call.

### `take_playback`

| param | default | meaning |
|---|---|---|
| `take` | | take name |
| `attach` | `yaw` | `rigid`, `yaw`, `translate` (position only) or `world` (absolute) |
| `mirror` | false | flip left/right (reuse a right-hander move on a left-hander) |
| `offset` | `[0,0,0]` | local offset added to the move |
| `speed`, `loop` | 1, false | playback |
| `fov` / `fovScale` | 0 / 1 | override (0 = as recorded) / scale the recorded FOV |
| `sync` | `off` | `wait` holds the first frame until the replay reaches the recorded start; `seek` jumps there |

## Replay speed

Speed ramps, freezes and frame-locked rendering are handled by the existing replay driver
(`replay_drive {t0, t1, keys: [[t, rate], ...]}` and `shot_run`), which every shot above works with.
Remember AC audio only matches at 1x (`shot_run live=true`).

## FX

`set_camera_fx {shake (deg), shakeFrequency (Hz), shakePosition (m), punch (deg FOV kick), punchDecay (s)}`
applies to every shot. Shake runs on sim time (frozen when paused, slow in slow-mo).

## Recipes

| Shot | Command |
|---|---|
| Helicopter parallel track | `drone_follow heading=world offset=[-25,35,0] aimOffset=[0,0,0] fov=40` |
| Drift slide | `drone_follow heading=travel offset=[0,1.5,-6] headingLag=0.4` |
| Bumper cam | `drone_follow heading=rigid aim=locked offset=[0,0.45,2.3] target=origin tilt=-3 positionSmoothing=0 headingLag=0 fov=75` |
| Wheel cam | `drone_follow heading=rigid aim=subject target=wheel_fl offset=[0.6,0.1,0.9] aimOffset=[0,0,0] positionSmoothing=0 headingLag=0 fov=80` |
| Push-in reveal | `drone_follow offset=[0,1,-14] dollyRate=4 minDistance=4 fovRate=-3` |
| Crane up over the car | `drone_follow offset=[0,0.6,-5] pedestalRate=3 tiltRate=-12 moveEase=1.5` |
| Hero orbit | `orbit radius=6 height=0.8 rate=35 fov=40 focus=subject` |
| Spiral away | `orbit radius=5 rate=20 radiusRate=3 heightRate=1.5` |
| Front-to-side reveal | `orbit angle=180 rate=-45 maxSweep=90 radius=8` |
| Broadcast long lens | `tripod lead=120 side=15 zoom=lock frameHeight=3.5 lookSmoothing=0.18` |
| Vertigo | `tripod lead=40 side=6 zoom=lock frameHeight=3 dollyRate=-8 zoomSmoothing=0` |
| Slider | `tripod lead=15 side=4 truckRate=3 fov=30` |
| Low kerb cam | `tripod lead=25 side=2 height=0.15 groundClearance=0.1 fov=28` |
| Dutch handheld | `drone_follow offset=[2,1.2,-5] roll=12` + `fx shake=1.2 shakeFrequency=0.9` |
| Speed ramp through overtake (silent / music bed) | `raw '{"cmd":"replay_drive","params":{"t0":95,"t1":101,"keys":[[95,1],[97,0.25],[99,0.25],[100,1]]}}'` |
