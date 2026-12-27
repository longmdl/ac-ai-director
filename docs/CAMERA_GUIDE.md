# Camera guide

Every shot is one line in `_files\scripts\plan.py`: `(name, car, start in replay seconds, length, camera)`. `plan.py` writes a first plan from the corner
you picked, so most of the work is looking at the stills and moving what is not good.

## Teaching shots: held, and from above

The viewer has to follow one car through one corner. Fast cutting between close shots makes that impossible, so lesson videos follow these rules:

1. **One idea is one held shot.** About 6 seconds per clip on average, 7 to 12 for a teaching shot. A one-minute lesson has about 10 clips, a two-minute one about 20.
2. **Teach from above.** Braking, line, throttle and "who is ahead" are shown on `map_cam`, the locked view of the whole corner. About half of the video or more is
   seen from above or wide.
3. **Never cut between braking and the exit.** Slow in, fast out is one movement, so it is one shot.
4. **The same camera for every pass that is compared.** `map_cam` is worked out once per corner (`mapview.py`), so every pass has exactly the same picture.
5. **Put the comparison in one picture.** `DUO` in `timeline.py` adds the car of the other pass to the clip, level before the braking point. Those are the real
   recorded pixels at the real time and place, nothing is animated or retimed. The viewer sees the fast entry lead and the slow entry come past.
6. **Close shots are accents**: a short look at the car at the start of an idea, the speed at the end of the straight, the hook, the end card.
7. **No rewinds inside an explanation.** End a clip with `until(role, place)` and start the next with `place(role, same place)`: the car goes on where it was. Cut to the view from
   above about one second before braking, when the car has just come into the picture, and put a ring on it.
8. Draw only what helps: the driven line behind the car (`trail`), a ring around it (`ring`), marks that appear when the car reaches them (`stripe` with `seen`).

`python scripts\edit.py` prints the average clip length and how much of the video is seen from above, and says so when either is far from these rules.

| On screen | In plan.py | Good for |
|---|---|---|
| Whole corner, camera fixed | `map_cam(car)` | a mistake, the right way, two passes in one picture |
| From above, closer, moves with the car | `glide_cam(car, start, length)` | speed and pedals through the corner |
| High and wide, slow move | `path(car, keys)` | what the corner looks like, the straight after it |
| High behind the car | `drone(car, **RUN)` | the run down the straight |

`python scripts\mapview.py` prints how high the camera is and how big a car gets. Under about 4 pixels per metre cars are hard to see: shorten `S0`/`S1` there.
In a `path` (not `glide_cam`, which uses replay seconds), key times count from 1.8 s before the take (`LEADIN`), and the camera stops at the last key: put that key after the end of the take.

These are the way to a clear lesson, not a limit: use another shot when it tells the idea better. Whether it does is judged by the [shot sense check](SHOT_REVIEW.md).

## Which camera for which moment

| Say or show | Camera | In plan.py |
|---|---|---|
| "Look at this car" | chase, low and close | `drone(car, **CHASE)` |
| Braking point | planted at the inside of the entry, car comes at you | `brake_cam(car)` |
| The whole corner, the line, two passes | locked, straight above | `map_cam(car)` |
| Apex, close | planted at the inside of the apex | `apex_cam(car)`, `top_cam(car)` from straight above |
| Balance, a slide | beside the car, same height | `drone(car, **SIDE)` |
| Getting on the gas | behind and to the side, exit in view | `drone(car, **EXIT)` |
| Pedals or speed card | high chase: the road leaves room for the card | `drone(car, **HIGH)` |
| Driven lines, the whole corner | fixed view from the air | `path(car, keys)` |
| The field | planted where most cars come by together | `pod(...)` at `busy(...)` |
| Speed at the end of the straight | long lens, car coming | `end_cam(car)` |
| End card | slow orbit from the front | `orbit(car, ...)` |
| The feel of the drive (hook, accents) | chase that reacts to G and speed | `cam(car, "chase_low")`, `cam(car, "chase_swing")` |
| What the driver sees | in the helmet, head turns into the corner | `cam(car, "driver_eyes")` |

All shot types and their settings: [SHOTS.md](SHOTS.md). 19 cameras copied from the film *F1*: [F1_STUDY.md](F1_STUDY.md), `f1(car, "preset")`.

Helpers: `T("best", metres)` = when that pass reaches that point of the lap. `tp(s, side, extra, height)` = a place beside the road: `side` +1 is the inside of the
corner, -1 the outside, `extra` metres off the road edge. Drone offsets are `[side, up, forward]`; +side is the outside of the corner.

## Rules of the house

- **Vertical first.** Only the middle 9:16 of the recording is used. Keep the car in the middle third.
- **Show the whole field**, not one car all the time, in the hook and the introduction.
- Few cuts (see above). A cut comes on a word, not in the middle of one.
- The lower third belongs to the captions, the upper third to cards. The car and the corner sit between them.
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
