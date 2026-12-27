# NV Studio (optional): the filter, and its cameras

**NV Studio** is a photo and video app for Assetto Corsa with its own chase camera and the post-processing filter **NVPHOTOREALISM**, made by **NightVenom**.
Get it from the author: **https://www.patreon.com/NightVenom**. All credit for it goes to them.

It comes without a licence that lets others share it, so **none of its files are in this repo** and you must not add them. You download your own copy, and one command
puts it in place. Nothing here needs it: without NV Studio every camera, script and check works, and recordings use the filter you have now.

## Install your copy

```powershell
.\acd setup nvstudio --zip "C:\path\to\NVSTUDIO1.1.zip" --dry-run
```

```powershell
.\acd setup nvstudio --zip "C:\path\to\NVSTUDIO1.1.zip"
```

- It first checks every path in the zip and writes only to NV Studio's own folders: the app, the chase camera `NVcam`, the filter with its scripts, and its colour tables.
- A file it replaces is kept in `setup_backup`. `.\acd setup --undo nvstudio` puts everything back.
- The filter you use now stays selected.
- Left out: the `framegen` folder and every program file (dll, exe, bat). That is OptiScaler (GPL 3) and Intel's XeSS frame generation: it makes extra pictures between the
  real ones by replacing graphics files of the game. This pipeline records real frames only, so it is not needed. Don't run the `.bat` in it for this.
- The filter needs Pure (LCS version) and a recent Custom Shaders Patch (build 2583 or newer, says its settings page). `.\acd doctor` shows what is installed.

## Use the look in a video

In the project's `_files\project.ini`:

```ini
look = NVPHOTOREALISM
```

`acd session start` switches Assetto Corsa to that filter before it opens the replay, and `acd session stop` puts your own back. Any installed filter name works. Empty means the
filter you use now. If the filter is not installed, the session says so and records with yours. Keep one look per video, and look at the stills: a strong look can hide the
road marks that a lesson needs.

## Its camera controls and ours

These are our own cameras, written for the AI Director from what NV Studio's settings file, tutorial clips and screens show. No code was taken over. The advantage of having them here: an
agent can call them, they run frame by frame with the replay, and they go through the camera gates and the shake check. Details: [SHOTS.md](SHOTS.md).

| NV Studio | In the AI Director | State |
|---|---|---|
| Chase camera: distance, height, angle | `dynamic_chase`: `distance`, `height`, `angle` | new |
| Chase camera: max FOV with speed | `fov`, `maxFov`, `fullSpeed` | new |
| Reaction to G (side, up, front) | `gSide`, `gUp`, `gFront`, `maxG`, `gSmoothing` | new |
| Reaction to speed | `speedBack`, `speedUp`, `headingLag` | new |
| Bounce, vertical limit | `bounce`, `heightSmoothing`, `maxVertical` | new |
| Roll | `rollPerG` | new |
| Drift angle, start and full | `slideFollow`, `slideStart`, `slideFull` | new |
| Shake | `set_camera_fx shake=...` | was there. **Off by default, and it stays off for lessons**: the shake check rejects it |
| Camera profiles | presets: `chase_classic`, `chase_low`, `chase_swing`, `chase_drift`, `chase_lesson` | new |
| Orbit when the car stands still: wait, return, blend, FOV | `idleAfter`, `idleSpeed`, `idleRate`, `idleBlend`, `idleFov`, preset `parked_orbit` | new |
| Motion camera | presets `push_in`, `pull_out`, `crane_up`, `slide_past`; `keyframe_path`, `drone_follow`, takes | presets new, moves were there |
| 360 camera | preset `look_around`, `drone_follow aim=locked pan=... panRate=...` | view in every direction. Not a 360° video file |
| Driver's head movement | `driver_head`, presets `driver_eyes`, `driver_eyes_still` | new |
| Camera hold | `hold_camera` (in the world or on the car) | new |
| Depth of field, focus on the car | `focus = subject`, `raycast` or `fixed`; preset `wheel_focus` | was there |
| Saved presets | `save_preset`, `list_presets` | new |
| Exposure, contrast, colour, colour tables | the filter (`look`) | the filter itself; set it up in NV Studio |
| Grading only a part of the picture (masks) | none | not possible from a camera app. Use NV Studio itself or Premiere |
| Moving, lifting or turning the car, flames, paint and skins | none | **for beauty shots only, never in lesson footage**: a lesson shows what really happened. Do it in NV Studio by hand |
| Its own speed display | our data cards and delta bar | was there, in the house style |

The list comes from NV Studio's readable settings and its tutorial clips.
