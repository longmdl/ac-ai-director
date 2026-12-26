# F1 (2025): how two scenes are shot, and the presets made from them

Scenes: the **24 Hours of Daytona opening** (night) and **Sonny's first test at Silverstone** (grey daylight).
Use it with `shot_type = f1_study` (table below).

How this was studied:
- **Seen**: both scenes checked frame by frame in online clips (Daytona: JoBlo Movie Clips; Silverstone: Fandango's extended preview). Timings below are measured from those clips, so treat them as close, not exact.
- **Read**: interviews with the crew, listed at the end.
- **Judged**: focal lengths, heights and distances in the presets are my estimates from the picture. The crew has not published them per shot.

## What makes it look like that

1. **The camera on the car never floats.** It is bolted on, the car is dead still in frame, and the world does the moving. The crew tried a stabilised head and rejected it.
2. **It pans, and only pans.** The on-car heads had no tilt motor. A whip from the road ahead to the driver takes **about 1.0 s** in the test scene (measured twice), starting and ending softly, with one clear view before and one after.
3. **Very wide on the car, long from the ground.** 10, 12 and 15 mm on the car, long zooms trackside. Little in between.
4. **The camera is low.** Road level, kerb level or bumper height. Height is saved for one or two shots that show where we are.
5. **The horizon stays level.** On the Daytona banking the road tilts and the lamp posts stay upright. That is why the banking looks steep.
6. **Few drone moves.** The crew turned down FPV drones as too slick and flew a helicopter, often against the cars' direction, to add speed.
7. **Real speed.** No obvious slow motion in the driving in either scene. That matches our rule for gameplay footage.

## The two scenes compared

| | Daytona (night race) | Silverstone (test) |
|---|---|---|
| Feeling | Traffic, chaos, other cars always in frame | One car alone, big empty track |
| Average shot | about 1.8 s | about 1.5 s |
| Longest driving shots | about 5 s (low lead on the banking) | about 8 s (driver), 6 s (overhead) |
| Light | Black sky, headlights into the lens, tail lights, fireworks | Flat cloud, muted colour, red and white kerbs stand out |
| Structure | Inside the car, then the pass from outside, then the pit wall | Long calm holds, then shorter and shorter shots until he spins |
| Outside cameras | Low, moving with the cars | Planted; the car comes and goes |

Averages include the cuts to the pit wall.

## Presets

`params: {preset, car, mirror?, format?, ...any param of the engine to override}`

- `mirror = true` moves the shot to the other side of the car or track. Choose the side that suits the corner.
- `format = vertical` re-aims the on-car shots for a 9:16 crop. **Use it for the SUM shorts.**
- `get_shot_defaults {shot_type: "f1_study"}` lists every preset; add `preset` to see all its params.

| preset | engine | on screen | seen in the film | use it for |
|---|---|---|---|---|
| `daytona_banking_lead` | drone_follow | 3-5 s | Low ahead of the BMW, falling away until the Porsche appears behind it | Two cars fighting; fast corners |
| `daytona_banking_chase` | drone_follow | 2-3 s | Low behind the car on the banking | Closing in, before a pass |
| `daytona_release` | drone_follow | 3-4.5 s | Starts over the two cars, lets them go, sky and fireworks open up | End of a fight, section change |
| `daytona_grandstand_whip` | pass_cam | 2-3 s | High view, cars pass below, whip of about 0.9 s | Showing the place; hiding a cut in the blur |
| `daytona_road_split` | pass_cam | 1.5-2.5 s | On the road, cars go by either side, view flips | Packs of cars, starts |
| `daytona_flank` | swish_pan | 1.5-2 s | Side of the car, front wheel, car ahead | Side by side, drafting |
| `daytona_hood_back` | swish_pan | 1-2 s | Windscreen and lights behind | Being chased |
| `test_launch` | pass_cam | 2-3 s | Rear wing fills the frame, car leaves the garage | Standing starts, pit exit |
| `test_wheel_to_driver` | swish_pan | 3.5-5 s | **The signature whip** | A decision: turn-in, braking point |
| `test_driver_hold` | swish_pan | 5-8 s | Driver, corners behind the helmet | One long calm shot |
| `test_overhead` | swish_pan | 4-6 s | Centred above the helmet | Racing line, teaching |
| `test_shoulder` | swish_pan | 1-2 s | Over the shoulder to the apex kerb | Apex |
| `test_rear_wheel` | swish_pan | 1-2 s | Rear wheel, smoke starts | Slides, traction |
| `test_rear_deck` | swish_pan | 1-1.5 s | Rear wing and smoke | Slides, a car behind |
| `test_kerb` | pass_cam | 1-1.5 s | Kerb in front, car blurs through | A hard, fast accent |
| `test_road_whip` | pass_cam | 3-4 s | Dot, snap past, dot | Emptiness, one car alone |
| `test_head_on` | pass_cam | 2-3 s | Car grows until it fills the frame (about 2.8 s) | Tension; **cut before it reaches the camera** |
| `test_helicopter` | pass_cam | 4-6 s | Tiny car, track as a shape, no sky | Explaining a corner |
| `test_long_lens` | pass_cam | 0.8-1.5 s | Background turns to streaks | Pure speed |

## Order of shots to copy

**Daytona pass (about 20 s):** `daytona_flank` 2 s, `daytona_banking_chase` 2.5 s, `daytona_hood_back` 1 s,
`daytona_banking_lead` 5 s (start as the cars get close), `daytona_road_split` 2 s, `daytona_release` 4 s, and stop on the open sky.

**Silverstone build (about 30 s):** `test_launch` 2.5 s, `test_road_whip` 3.5 s, `test_driver_hold` 6 s, `test_overhead` 5 s,
`test_helicopter` 5 s, `test_wheel_to_driver` 4 s, then speed up: `test_kerb` 1 s, `test_shoulder` 1 s, `test_rear_wheel` 1 s, `test_long_lens` 1 s.

Rules that hold it together:
- One whip per sequence, two at most. It is an accent.
- After a long hold, cut to something under 1.5 s.
- Go from on the car to outside the car. Two on-car shots in a row should look in opposite directions.
- Cut on the car leaving the frame, or in the middle of a whip.
- The user wants cockpit-style shots **used sparingly**. Count `test_driver_hold` as one.

## Using it in AC

```
ai-director shot f1_study preset=daytona_banking_lead car=3
ai-director shot f1_study preset=test_wheel_to_driver car=0 format=vertical mirror=true
ai-director defaults f1_study
```

In `shot_run` (and `plan.py`): `shot_type="f1_study", params={"preset": "test_kerb", "lead": 120}`.

- **Timing a pass**: planted cameras stand `lead` metres ahead of where the car is at `t0`. The car arrives after `lead / speed`: at 200 km/h (55 m/s), `lead=110` is 2 s.
- Inside `shot_run`, whips and pull-aways count from `t0`, so the QC pass and the recording match.
- `status` reports `placed_by` (`ai_line`, or `heading` if the track has no AI line: check the still), `closest_m` (under about 1.5 m means the car hits the camera) and `body_lift_m`.
- `test_kerb` and `daytona_road_split` sit 14-16 cm off the ground, so `FLYCHECK` can flag the ground or kerb beside them. Look at the still before moving the camera.
- Motion blur does a lot of the work in the film. Turn it on in the AC/CSP video settings for whips and `test_long_lens`.
- On closed cars the driver is seen through the windscreen. The effect is strongest on open cars.

## Sources

- [American Cinematographer: On the Fast Track for F1](https://theasc.com/article/on-the-fast-track-for-f1-the-movie/): mount positions, lenses, helicopter, no drones
- [British Cinematographer: Claudio Miranda](https://britishcinematographer.co.uk/claudio-miranda-asc-acc-f1-the-movie/): hard mounts instead of a stabilised head, helicopter counter-moves
- [Film and Digital Times](https://www.fdtimes.com/2025/07/07/f1/): camera position map, 10/12/15 mm, mostly locked off
- [Panavision](https://www.panavision.com/highlights/highlights-detail/custom-solutions-behind-the-cinematography-of-f1-the-movie) and [Society of Camera Operators](https://soc.org/project/f1/): pan-only heads, whip pans as cars pass
- [The Credits: aerials](https://www.motionpictures.org/2025/07/flying-at-125-mph-to-keep-up-with-f1-cars-aerial-cinematographer-phil-arntz-on-the-abu-dhabi-grand-prix-sequence/): low helicopter, flying at the cars
- [Petrolicious: the stunt drivers](https://petrolicious.com/blogs/articles/behind-the-scenes-f1-movie-bacheta-dolby-pitt-idris): a prototype race car was the Daytona camera car
- Clips: [Daytona](https://www.youtube.com/watch?v=bNCvV5uW4Mo), [Silverstone](https://www.youtube.com/watch?v=f2S1yMJ-_Ac)
