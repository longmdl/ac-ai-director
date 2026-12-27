# Camera shake check (Assetto Corsa)

> For Assetto Corsa Competizione use [acc/smooth_check](../acc/smooth_check/README.md). This check trusts the camera path the app logs. In ACC the game moved the camera
> after that log was written, and badly shaking footage passed.

Fails a shot whose picture trembles. A failing take is recorded again by itself, a failing finished shot blocks delivery.

| When | Where | What happens |
|---|---|---|
| right after every take | `scripts/rec_all.py` | records again, up to 3 tries. If it always shakes, the take is not accepted: the camera in `plan.py` has to change |
| before delivery, on every finished shot | `scripts/motion_lint.py` (run by `deliver2.py`) | FAIL, nothing is delivered |
| by hand | `python scripts/shake.py [take ...]` | exit 1 when one shakes |

## What it measures

Two independent sources; either one can fail a shot.
- **Camera path:** the pose the camera app logged for every frame. Gives how the ground and the followed car move in the 1080x1920 picture.
- **Picture:** neighbouring frames compared tile by tile, on the raw take or on the finished shot with its graphics.

A smooth curve over half a second is taken out first. Speed, pans, zooms, orbits, whips and drifts are part of that curve. What is left is shake, judged over one second.

| Limit (`LIM`) | Fails above | Why this number |
|---|---|---|
| `ratio` and `px` | 0.20 of the movement speed **and** 2 px per frame | the shaking shot: 0.46 and 5.4 px. Steady clips can reach 0.20 when almost nothing moves, but then under 1.2 px: both have to be exceeded |
| `rock` | 0.4 degrees back and forth | the shaking shot: 1.75. Steady clips: 0.09 or less |
| `car` | 12 px | the followed car: 22.8 px before, 0.3 px after |
| `graphics` | 6 px | graphics drawn on the car against where the car really is |

Not shake, and left out: frames inside a transition (only those), a single hit in a collision, repeated frames from game lag (the stutter report lists those).
A picture that is too fast or too plain to follow gives "not measurable"; the camera path still judges the shot.

## A camera that doesn't shake

The shot at 1:06 of the Okayama lesson shook because the camera eased to a stop at each 0.3 s point of its path. For a camera that follows a car on a path:
- `clock="replay"` with key times in replay seconds, on exact replay frames,
- `ease="linear"` (no stop at a key; also the default from app 0.3.1 with 3 or more keys),
- camera and aim point on the same smoothed curve (no twist).

`glide_cam()` in `plan.py` do this. Don't stabilise or retime the footage: record again.

## Test

`pytest tests/python/test_shake_lint.py`: made-up cameras and pictures, no game needed. Trembles from 2.5 to 12 per second must fail; chase, orbit, zoom, pan, locked and gliding cameras must pass.
