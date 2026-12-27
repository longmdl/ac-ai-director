# Filming Assetto Corsa Competizione (ACC)

Smooth chase shots of any car in a saved ACC replay, recorded in real time with the game's own sound, each one checked by a hard PASS / FAIL test.

| You want to | Read |
|---|---|
| film | [RECORDING.md](RECORDING.md): one command per step, the word that means success, what to do otherwise. Made for any agent, also small ones |
| know why footage passes or fails | [smooth_check/README.md](smooth_check/README.md) |
| understand or change the camera | this page |
| bring takes into a video | [example/README.md](example/README.md) |

**Rules.** Saved replays only, never online play. Camera only, never steering or pedals. All connections stay on 127.0.0.1. No unpacking of game files, no way around copy protection.
The loader files (`dwmapi.dll`, `override.txt`) must be out of the game folder before anyone plays online: `session.py stop` does that and prints `CLEAN`.
**Before publishing:** ACC's start screen forbids public, promotional and educational use without written permission from Kunos Simulazioni. That is the video owner's decision, not the agent's.

## How it works

```
you / agent ──POST /command──▶ bridge 127.0.0.1:9788 ◀──poll── acc_relay.py ◀──files in ipc/──▶ Lua mod inside ACC ──▶ free camera
                                                                                                        │
OBS records the screen at 120 per second ──▶ film_glide.py keeps each drawn picture once ──▶ smooth_check ◀── log of every drawn frame
```

1. **Getting in.** ACC has no official free camera control. UE4SS, a mod loader for Unreal games, runs our Lua mod `ACCDirector` inside the game. Two files in the game folder start it.
2. **Finding the camera.** After F7 the game looks through a `CineCameraComponent`, which `GetFreeCamera` returns. The mod moves that component. Moving the actor that holds it is undone by the game on every frame.
3. **Commands.** UE4SS Lua has no network, so messages are small files in `ipc/`; the relay carries them to the same bridge Assetto Corsa uses (`../python`). About 45 ms per round trip, fine because only the plan of a shot is sent, never single frames.
4. **Knowing the cars.** `log_cars.py` plays the stretch once and writes every car's place on every frame to `logs/<name>.csv`.
5. **Planning the path.** `glide_plan.py` works out the whole camera path before filming, from the car's logged way with its twitches smoothed out. Along the road the camera keeps the car's own pace; sideways, up and turning are smooth.
6. **Flying it.** The shot type `glide` only reads the next point of that path on every frame.
7. **Recording.** The engine runs at a fixed 60 pictures per second. OBS samples at 120, only the middle 1216 x 1600 that a 9:16 video needs. Every drawn picture is then kept exactly once. Nothing is slowed, sped up or made up.
8. **Checking.** The mod also logs where the game **really drew** the camera and the cars. `smooth_check` compares that with the plan and measures the pictures themselves.

## Why the first video shook, and what fixed it (27 Dec 2026)

The first version was rejected for shaking, yet its shake test had passed. Learn from both.

| Fault | How it showed | Fix |
|---|---|---|
| ACC goes on moving the actor the camera hangs on **after** the mod has placed the camera | real camera 0.6 to 8 m from where we put it, 111 to 495 jumps in each shot | `SetAbsolute(true, true, true)` on the component: it no longer takes part in its parent's movement. Now 0.0000 m off. Test: `test_the_game_cannot_drag_the_camera` |
| The camera reacted to the car live, from uneven frame times | small trembles | path worked out beforehand (`glide`) and a fixed frame length (`frame_rate {fps: 60}`) |
| OBS at 60 and the game at 60 drift against each other | pictures repeated and missing | OBS at 120, each drawn picture kept once |
| 2560 x 1600 at 120 per second was too much for the encoder | 63 to 68 % of the pictures lost | record only the middle 1216 x 1600 |
| The replay's own clock skips at certain moments | all cars lurch together, at the same time in every run | no camera can hide it: choose clean stretches with `clean_spots.py` |
| **The test read the position the mod had asked for** | PASS on badly shaking footage | the new test reads what was drawn, and measures the picture as a second, independent proof |

Lessons for any check: measure the result, not the intention; prove the check on known bad footage and with deliberate faults; what can't be measured is a FAIL.

## Facts about ACC worth knowing

- Unreal 4.26. UE4SS 4.0.0 loads without trouble (build 21257365, ACC 1.10.4).
- Unreal axes in cm: X forward, Y right, Z up. Ours in metres: `[right, up, forward]` = Unreal `(Y, Z, X) / 100`. A car's nose is its actor's **+Y**.
- `fov` is the height of view; Unreal's own value is the width (`ue_math.hfov`).
- Replay jumps land on **whole seconds** only, so frame by frame capture is impossible: film live at 1x.
- **Car names and numbers change every time ACC starts.** `film_glide.py` finds the car again by its place on the track and refuses when nothing stands within 1.5 m of the logged place.
- The telemetry log names each row one frame early; `glide_plan.track` corrects that.
- Speed, gas, brake, gear, steering, rpm and lap position have functions in the game. A value that never changes is thrown out by `telemetry_build.py`. Never show a guessed value.
- Online replays work, but hold more skips than offline ones.
- Only one copy of the mod may run. A newer copy makes the older one stop.
- Line traces need channel 1 (Camera); channel 0 misses the ground.
- `glide` has **no** ground or wall check: look at the take.
- The game rewrites its settings files on every run. `session.py` backs up and restores them and compares hashes.

## Commands of the mod

`python ctlx.py <command> "{json}"` from `tools`. As in Assetto Corsa ([PROTOCOL.md](../docs/PROTOCOL.md)): `ping get_state list_cars get_shot_defaults set_camera_shot update_shot_params release_camera replay_info replay_seek pause replay_stop shot_run`.
Only here: `frame_rate {fps}` (empty = back to normal), `scan {name}` (every car, every frame; empty = stop), `telemetry_start {name}`, `telemetry_stop`.

The shot types `drone_follow`, `orbit`, `tripod` and `keyframe_path` are Assetto Corsa's own files and run in ACC, but react live. Use them for looking around. **Film with `glide` only.**

## Folders

| | |
|---|---|
| `setup_ue4ss.py` | gets the loader once per PC (official release, checked by SHA256). Puts nothing into the game folder |
| `tools/` | the steps of RECORDING.md, plus `paths.py` (finds ACC and OBS), `ui.py` (clicks in ACC's menu), `telemetry_build.py` (log to `race.pkl`) |
| `ue4ss_mods/ACCDirector`, `shared/accdir` | the camera mod. `shared/src` are copies of `../lua/ai_director/src`; a test compares them. Change the original, then copy |
| `ue4ss_mods/ACCProbe`, `ACCCamTest`, `ACCDev` | after a game update: list the game's functions, test moving the camera, run a script without a restart. Triggers are described at the top of each file |
| `smooth_check/` | the test and the test of the test |
| `film_settings/film.json` | the few picture settings changed while filming |
| `obs_profile/` | OBS profile, installed by `session.py start`, removed by `stop` |
| `tests/` | no game needed: `python acc/tests/test_lua.py`, and the others the same way. They use the Lua inside OBS |

If a game update breaks something: ACCProbe first, compare the function names in `ACCDirector/Scripts/main.lua` with what it finds, then ACCCamTest.

## What is proven, what is not

- **Filmed with it:** 12 of 12 shots of a Zandvoort lesson, 27 cars, up to about 250 km/h, all PASS. One PC: Windows 11, RTX 3070 laptop, game at 2560 x 1600.
- **This copy** has the paths taken out of the working copy on that PC. Its tests, its settings change, its start and stop (on made-up folders) and its check of a real take were run; it has not yet filmed in the game itself.
- **Fixed to 2560 x 1600:** menu clicks (`open_replay.py`), OBS crop and `film_glide.py`. Another size needs changes there.
- **NVIDIA only:** `film_glide.py` uses CUDA and NVENC.
- No small model has followed RECORDING.md on its own yet.
