# Camera guide

Every shot is one line in `_files\scripts\plan.py`: `(name, car, start in replay seconds, length, camera)`. `plan.py` writes a first plan from the corner
you picked, so most of the work is looking at the stills and moving what is not good.

## Which camera for which moment

| Say or show | Camera | In plan.py |
|---|---|---|
| "Look at this car" | chase, low and close | `drone(car, **CHASE)` |
| Braking point | planted at the inside of the entry, car comes at you | `brake_cam(car)` |
| Apex, the line through the corner | planted at the inside of the apex | `apex_cam(car)`, `top_cam(car)` from straight above |
| Balance, a slide | beside the car, same height | `drone(car, **SIDE)` |
| Getting on the gas | behind and to the side, exit in view | `drone(car, **EXIT)` |
| Pedals or speed card | high chase: the road leaves room for the card | `drone(car, **HIGH)` |
| Driven lines, the whole corner | fixed view from the air | `path(car, keys)` |
| The field | planted where most cars come by together | `pod(...)` at `busy(...)` |
| Speed at the end of the straight | long lens, car coming | `end_cam(car)` |
| End card | slow orbit from the front | `orbit(car, ...)` |

All shot types and their settings: [SHOTS.md](SHOTS.md). 19 cameras copied from the film *F1*: [F1_STUDY.md](F1_STUDY.md), `f1(car, "preset")`.

Helpers: `T("best", metres)` = when that pass reaches that point of the lap. `tp(s, side, extra, height)` = a place beside the road: `side` +1 is the inside of the
corner, -1 the outside, `extra` metres off the road edge. Drone offsets are `[side, up, forward]`; +side is the outside of the corner.

## Rules of the house

- **Vertical first.** Only the middle 9:16 of the recording is used. Keep the car in the middle third.
- **Show the whole field**, not one car all the time. Never the same camera twice in a row.
- A clip lasts 2 to 5 seconds. A cut comes on a word, not in the middle of one.
- The lower third belongs to the captions, the upper third to cards. The car and the corner sit between them.
- To compare two passes, use **the same camera** for both.
- Real time only: no slow motion, no speed-up, no frame interpolation. The sound is the game's.
- Ideal line, driver names and game HUD are off. Inside-the-car views only when they explain something.
- Don't put a real person's name in the picture. Look for names on the car.

## The gates

`run ... gates` flies every shot in the game and checks it: the car is not hidden (CAMCHECK), the camera is not under the road (EYECHECK) or inside something
(FLYCHECK). Only the parts the edit uses count. "Two cars touch" is information: online replays let cars overlap for a moment, so don't show that as a crash.

The gates can't see trees, people and banners. **Always look at `qc\<shot>.jpg`** (three moments of the shot). When one is bad:

| Problem | Try |
|---|---|
| Car hidden | raise the camera (last number of `tp`), change `extra`, move it 10 m along the track, or start the clip later in `timeline.py` |
| Camera inside something | smaller radius or offset, higher |
| Car too small or cut off | `frameHeight` (metres of picture height at the car: smaller = closer), `fov` for drones |
| Boring | lower camera, car coming towards you, something in the foreground |

After recording look at `qc\take_<shot>.jpg` too.
