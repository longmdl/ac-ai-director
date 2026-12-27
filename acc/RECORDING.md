# Filming ACC shots: do exactly this

Written so that any agent (Haiku, Sonnet, Codex) can do it without knowing how it works. Run everything from `acc\tools`. Every step prints one clear word. **If it is not the good word, do what the table says. Never go on, never change a limit, never call a FAIL good.**

The PC belongs to filming while this runs: ACC must stay in front, no other work.

**Once per PC:** `.\acd setup` (Python packages), then `python acc\setup_ue4ss.py` must say `READY`. The main screen has to show 2560 x 1600 (a real screen or NVIDIA DSR), and the graphics card has to be NVIDIA.
**Before you start:** the user says the PC is free, ACC and OBS are closed, and the replay to film is the **first** one in ACC's saved replays list.

| # | Command | Good word | If not |
|---|---|---|---|
| 1 | `python session.py start` | `STARTED` | `STOP: ...`: tell the user what it says, and stop |
| 2 | `python open_replay.py` (90 s) | `READY` | open `logs\screen.jpg`, tell the user, go to step 8 |
| 3 | `python log_cars.py <name> <from>-<to>` | a line with `rows` | run it once more |
| 4 | `python clean_spots.py ../logs/<scan>.txt` (after a scan, see below) | a list `clean:` | |
| 5 | write `takes\shots.json` (below) | | |
| 6 | `python preflight.py ../takes/shots.json` | `GO` for every shot | it says which: another moment, or a camera farther away |
| 7 | `python film_all.py ../takes/shots.json` (about 1 min per shot) | `ALL PASS` | it already tried 3 times. Choose another moment for the shots it names, then steps 3, 5, 6, 7 again |
| 8 | `python session.py stop` **always, also after a failure** | `CLEAN` | `NOT CLEAN: ...`: do what it says, run it again; if it stays, tell the user the exact text |

A complete example of a shot list: [example/shots.json](example/shots.json). All 12 of those shots PASS (27 Dec 2026); steps 1, 2, 6, 7 and 8 were then repeated from a closed game with one shot.

Tell the user at the end: how many shots PASS, which do not, and that the loader files are gone (step 8 said CLEAN).

## shots.json
```json
{"n01_gap": {"csv": "zt2", "car": 8, "t0": 853, "t1": 861, "offset": [0, 6, -10], "ahead": 4, "fov": 57, "front": 17}}
```
- `csv`: the name used in step 3. It must hold 6 s before `t0` and 5 s after `t1`.
- `car`: the car to follow, by its number **in that csv** (numbers can change from log to log; film_all.py finds the right car again by its place on the track). `front`: the car in front of it, for the notes.
- `t0`, `t1`: replay seconds. Inside one clean stretch.
- `offset`: camera place from the car, in metres: right, up, forward (minus = behind). `ahead`: the camera looks this many metres in front of the car. `fov`: height of view in degrees.
- `sharp`: true for near cameras in corners (keeps the car in the middle). `sec`: smoothing in seconds, normally leave it out.
- Good chases: behind `[0, 6, -10] 4 57` · low `[0, 2.5, -7.8] 2 49` · from above `[0, 17, -12] 2 54` · high `[0, 21, -12] 6 61`.

## Finding a clean moment
The replay's own clock skips in places: all cars lurch at once, always at the same times, so filming again does not help.
```
python ctlx.py replay_seek "{\"t\": 150}"
python ctlx.py scan "{\"name\": \"myscan\"}"
python ctlx.py pause "{\"paused\": false}"
```
Let it run (1 s of race = 1 s), then `python ctlx.py pause "{\"paused\": true}"`, `python ctlx.py scan "{}"`, `python clean_spots.py ../logs/myscan.txt`.

## Then
[example/README.md](example/README.md): bringing the takes into a video, and the same check on the finished shots.

## Never
- never use `logs`/`takes` numbers you did not see printed; never invent a result
- never film with `drone_follow`, `orbit`, `tripod` or `keyframe_path`: only `glide`, through `film_all.py`
- never copy, delete or edit loader files or ACC settings by hand: only `session.py` does that
- never retime, stabilise or interpolate a take
