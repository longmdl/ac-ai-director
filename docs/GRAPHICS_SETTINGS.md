# Assetto Corsa settings for stutter-free replay capture

Measured on an RTX 3070 laptop (hybrid graphics) recording 2560x1600 with OBS NVENC, Dec 2026. Before: capture had freezes
of 9 to 15 frames and an effective 20 fps in busy lap-1 shots. After: 50 to 60 unique fps and **no run of 3+ identical
frames** in 18 retakes (the longest repeat was 1 frame, about 33 ms; AC's max step was 27 to 42 ms).

All files are in `%USERPROFILE%\Documents\Assetto Corsa\cfg\`. Back them up first.

| File | Key | Before | After | Why |
|---|---|---|---|---|
| `video.ini` `[CUBEMAP]` | `FACES_PER_FRAME` | 6 | **1** | reflections update one cube face per frame instead of all six: the biggest per-frame cost |
| `video.ini` `[VIDEO]` | `FPS_CAP_MS` | 0 | **16.6666666666667** | 60 fps cap: steady frame pacing and headroom for OBS (also caps driving; set 0 to undo) |
| `video.ini` `[VIDEO]` | `ANISOTROPIC` | 8 | 16 | sharper road texture at no measurable cost |
| `replay.ini` | `LEVEL` / `MAX_SIZE_MB` | 3 / 606 | 4 / 1000 | higher replay quality for new replays (smoother remote cars) |
| `extension\general.ini` `[OPTIMIZATIONS_MEMORY]` | `FIX_MISSING_BC_MIPS` | – | 1 | lower texture memory |
| `extension\smart_mirror.ini` | `SKIP_FRAMES` | 0 | 1 | mirrors draw every other frame |

Resolution, MSAA, shadows and Extra FX can stay as they are.

## Other things that matter more than settings

- **Close HUD apps before recording.** The CMRT Broadcast/Complete HUD apps froze the game for about 8 s each time they
  appeared. Hide them on the replay desktop, or move their folders out of `<AC>\apps\lua\` for the session and put them back
  afterwards (that's what the pipeline did).
- **Pre-roll.** `record.py` plays 1.5 s before the shot. After a long seek, let the replay run about 15 s once before the first take.
- **GPU heat.** Watch `nvidia-smi`. At about 88 °C this laptop dropped to about 15 fps. 86 to 87 °C was still fine.
  Minimise AC between batches to cool it down.
- **Keep AC in front.** `keys.focus_ac()` finds the window by the `acs.exe` process, not by its title.
- **Check every take**: `python scripts/take_motion.py raw/<id>.mkv a-b` (longest run must be <= 1) before you move on. The
  motion lint in `deliver2.py` prints a "stutter report" of any run of 3+ identical frames inside the parts the edit uses;
  set `MOTION_STRICT=1` to make that fail.

## Capture geometry

With these settings AC filled the whole 2560x1600 OBS canvas. If yours is letterboxed (an older setup had the game at x128 y80,
2304x1440), set `CAP_GEOM=128,80,2304,1440` for `record.py`. A wrong value shows up as `-ss nan` in the ffmpeg step:
`record.py` couldn't find the frame markers it reads from the top rows of the game image.
