# Setup and launch: preflight, AC + replay, bridge, OBS

Shell: PowerShell on Windows. Quote every path: most of them contain spaces (`AC vid`, `Program Files (x86)`, `Assetto Corsa`).

## 0. Preflight (run once per session)

```powershell
python --version  # 3.10+ required. Default python (3.13.1) passed core imports on 21 Dec 2026.
# Neither default Python nor %USERPROFILE%\.venv had faster_whisper. Verify the STT interpreter before voice timing.
python -c "import aiohttp, numpy, scipy, PIL, matplotlib, requests; print('ok')"
python -c "import faster_whisper; print('stt ok')"     # only needed for voice timing
ffmpeg -version | Select-Object -First 1 # the scripts call ffmpeg/ffprobe by bare name, so they must be on PATH
Get-Process acs, obs64 -ErrorAction SilentlyContinue   # is AC / OBS already running? If AC is and you didn't start it, ask first
Test-NetConnection 127.0.0.1 -Port 9787 -InformationLevel Quiet   # True = a bridge is already listening
```

Missing packages: `python -m pip install aiohttp numpy scipy pillow matplotlib requests faster-whisper`.
`luajit` is only needed for the app's offline tests.

## 1. Launch AC with a replay

Replays live in `%USERPROFILE%\Documents\Assetto Corsa\replay\`. On 21 Dec there were two, both Shanghai, GT3:

| File | Session | Used by |
|---|---|---|
| `AC_291026-094104_Q_bcrc_huracan_gt3_shanghai_normal.acreplay` (402 MB) | qualifying | `hairpin_tap01` |
| `bcrc_huracan_gt3_shanghai_normal_291026-100953.acreplay` (646 MB) | race, 23 cars started | `shanghai_highlight`, `turn1_survival` |

Replay frames are recorded at 33.33 Hz (`replay.ini` quality 3), so one replay frame = 0.030 s.

**A. Content Manager (how the user normally does it).** Open Content Manager, go to the replays list
(Content > Replays in CM's UI), pick the file, press Play. CM writes the `[REPLAY]` section of `race.ini` and starts `acs.exe`.

**B. Scripted (unverified on this PC; try it once with the user watching).** AC's own launcher mechanism: set the
`[REPLAY]` section of `Documents\Assetto Corsa\cfg\race.ini`, then start `acs.exe` from the AC root with Steam running.
On 21 Dec `race.ini` already contained, as left by the last session:

```ini
[REPLAY]
ACTIVE=1
FILENAME=bcrc_huracan_gt3_shanghai_normal_291026-100953.acreplay
```

```powershell
$ac = "C:\Program Files (x86)\Steam\steamapps\common\assettocorsa"
# change only FILENAME= under [REPLAY]; never print or copy the rest of race.ini (it has a server password)
Start-Process -FilePath "$ac\acs.exe" -WorkingDirectory $ac
```

If AC opens the main menu or a normal session instead, fall back to A and record what worked here.

**Check it loaded:** `Documents\Assetto Corsa\logs\log.txt` shows `[REPLAY] ACTIVE: 1`. The AI Director app has
`LAZY = NONE` in its manifest, so it starts with the session and dials the bridge on its own (every 2 s until it connects).
The bridge log then prints `game connected (websocket)` and `game hello: app=ai_director version=0.2.0 protocol=1`.

### Resolution

- The user's own setting is **1920x1080 fullscreen** (`cfg\video.ini`, `[VIDEO] WIDTH/HEIGHT`).
- The Turn 1 recordings ran AC at **2560x1600** to match the OBS canvas (2560x1600). Backups on 21 Dec:
  `video.ini.bak_turn1_20261221` (1920x1080, the user's original) and `video.ini.user_1080p_20261221b` (2560x1600, despite the name).
- If you change resolution, copy `video.ini` to `video.ini.bak_<project>_<date>` first, change it only while AC is closed,
  and restore the user's 1920x1080 when you finish. Then re-check the crop box in `record.py` (`GX, GY, GW, GH`) on one test recording.

### In-game display (all handled by `shot_run`, listed so you know what it does)

- App desktops: desktop 2 = broadcast overlay, desktop 4 = clean. `shot_run` takes a 0-based `desktop` (`3` = desktop 4) and hides all apps unless `overlay=true`.
- Ctrl+L toggles driver names; `shot_run` turns them off unless `names=true`.
- Racing line (Ideal Line) is always turned off by `shot_run`.
- No timing tower in our videos.

## 2. Start the bridge

```powershell
cd "python"
python -m ai_director_bridge.server 2>> "<repo>\<project>\bridge.log"
#   options: --port 9787 (default)  -v (verbose access log)
```

Leave it running in its own terminal (or `Start-Process` it minimised). It's the only listener; the game connects to it.
`pip install -e .` in that folder would also give you the `ai-director-bridge` and `ai-director` commands; `python -m` works without installing.

Health check:

```powershell
python -m ai_director_bridge.cli ping      # {"ok": true, "data": {"pong": true, "version": "0.2.0", "protocol": 1}}
Invoke-RestMethod http://127.0.0.1:9787/status
```

`bridge not reachable` = bridge down. HTTP 503 = bridge up but AC/app not connected (replay not loaded, or app error:
see `custom_shaders_patch.log`).

## 3. OBS (real-time capture)

Installed: `C:\Program Files\obs-studio\bin\64bit\obs64.exe` (OBS 32.1.1). Last launch line from the OBS log:

```powershell
Start-Process -FilePath "C:\Program Files\obs-studio\bin\64bit\obs64.exe" `
  -WorkingDirectory "C:\Program Files\obs-studio\bin\64bit" `
  -ArgumentList "--profile AI_Director --collection AI_Director --minimize-to-tray --disable-updater --disable-shutdown-check"
```

(OBS must be started with its own folder as the working directory or it fails to find its locale files.)

Profile `AI_Director` (`%APPDATA%\obs-studio\basic\profiles\AI_Director\basic.ini`):

| Setting | Value |
|---|---|
| Canvas / output | 2560x1600, 60 fps, NV12, Rec.709 partial range |
| Encoder | NVENC H.264 (`obs_nvenc_h264_tex`), Advanced output, Standard recording |
| Format | `mkv` |
| **Recording path** | `<repo>/turn1_survival/obs` on 21 Dec. **Point it at `<your project>\obs` before recording** (OBS Settings > Output > Recording > Recording Path, or edit `RecFilePath=` while OBS is closed) |
| Hotkeys | **F13 = Start Recording, F14 = Stop Recording** (`record.py` presses them with virtual keys 0x7C / 0x7D) |
| Audio | 48 kHz stereo, one track |

Scene collection `AI_Director`, scene `AC`:
- `AC Game`: Game Capture, window `Assetto Corsa:acsW:acs.exe`, capture audio off.
- `AC Audio`: Application Audio Capture of `acs.exe` only. So recordings carry AC's own sound and nothing else (no Discord, no system sounds).

obs-websocket is installed but **disabled** (port 4455, auth on). You don't need it: the hotkeys work. If you enable it, never write its password anywhere.

Test before a real take: record 3 s with F13/F14, grab a still with
`ffmpeg -ss 1 -i <file>.mkv -frames:v 1 qc\obs_test.jpg`, and look at it (AC visible, not black, nothing on top).
