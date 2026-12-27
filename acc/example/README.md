# From takes to a video (Zandvoort slipstream lesson, 27 Dec 2026)

Real files of the first ACC video, to read and copy. They are not a finished template: a project also needs its own `edit.py`, `comp.py` and so on. Start from `templates/corner_lesson`
for those (style, captions, mix, delivery), and expect to change what reads Assetto Corsa data.

| File | What it shows |
|---|---|
| `shots.json` | all 12 shots that passed: `csv` is the car log, `t0` to `t1` replay seconds. For the format see [RECORDING.md](../RECORDING.md) |
| `scripts/use_takes.py` | takes with a PASS go into the project's `raw/`, others are refused. Also writes every car's exact place, 60 per second |
| `scripts/cars.py` | where a car is at any moment and the gap between two cars, for name labels and distance cards |
| `scripts/smooth.py` | the check again on every **finished** shot, name labels included. Call it from `motion_lint.py`, so that nothing is delivered with a FAIL |

They expect the project in `<repo>/projects/<name>/_files`.
`cars.py` also needs one place per second for the whole race: with ACCDev set to 1 and ACCDirector to 0 in `ue4ss_mods/mods.txt`, a file `ipc/dev.go` holding `dev/scan.lua` starts that scan. Set them back afterwards.

Worked well for a lesson: a chase from behind and above for closing in, straight down for gaps and pulling out, 6 to 12 s per shot, and the moment the words describe visible while they are said.
Draw the camera from the `timeline` in `raw/<id>.json`; it holds the pose of every drawn frame, so labels sit on the cars exactly.
