# OBS setup (recording AC in real time with its own sound)

`pipeline/obs/` holds the profile and scene collection the pipeline was built with:

- **Profile `AI_Director`**: 2560x1600 at 60 fps, BT.709 partial range, MKV, NVENC H.264 CQP 18 preset p1 low-latency, no
  B-frames, 1 s keyframes. Hotkeys: **F13 = start recording, F14 = stop** (`record.py` presses them; no keyboard has
  these keys, so nothing else triggers them).
- **Scene collection `AI_Director`**: one scene "AC" with a Game Capture of `acs.exe` (cursor and overlays off) and an
  Application Audio Capture of `acs.exe` only, so no Windows sounds or music end up in the takes.

`.\acd setup obs` installs both; `.\acd session start <project>` points the recordings at that project. By hand (OBS closed):
```powershell
powershell -ExecutionPolicy Bypass -File pipeline\obs\install_obs_profile.ps1 -Project projects\my_video
```
Undo with `-Uninstall`. Your existing profile, if it had the same name, is kept as `AI_Director.bak_<date>`.

Start OBS for a session:
```powershell
& "C:\Program Files\obs-studio\bin\64bit\obs64.exe" --profile AI_Director --collection AI_Director --minimize-to-tray --disable-updater --disable-shutdown-check
```
(run it with the OBS `bin\64bit` folder as the working directory). Close OBS normally at the end: if it's killed, it
opens in a "safe mode" prompt next time and won't record until someone clicks through it.

No AMD/Intel? Change `RecEncoder` in `basic.ini` to your encoder (`jim_nvenc`, `amd_amf_h264`, `obs_qsv11`), keep CQP/CRF ~18.
