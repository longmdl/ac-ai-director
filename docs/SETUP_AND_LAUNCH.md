# Setup and launch: what runs during a recording

`.\acd doctor` checks the PC, `.\acd session start <project>` starts everything below and `.\acd session stop <project>` closes it and puts the OBS settings back.
This page is for when you want to do it by hand or something does not start.

## 1. The three programs

| Program | Job | Started by hand |
|---|---|---|
| Camera bridge | takes commands from the scripts, passes them to the game. Listens on 127.0.0.1:9787 only | from `python\`: `python -m ai_director_bridge.server` |
| OBS, profile and scene collection `AI_Director` | records the game picture and only the game's sound. F13 starts, F14 stops a recording | see [OBS_SETUP.md](OBS_SETUP.md) |
| Assetto Corsa with the replay | plays the replay. The AI Director app connects to the bridge by itself, every 2 s | Content Manager > Content > Replays > Play |

A replay also starts with `"<path>\Content Manager.exe" "<path>\file.acreplay"`. Never print or copy `race.ini`: it can hold a server password.

```powershell
Invoke-RestMethod http://127.0.0.1:9787/status
```

`connected: true` = ready. No answer = the bridge is not running. `connected: false` = the game is not running or the app did not load: look in the game's app list on the
right edge for **AI Director**, then in `Documents\Assetto Corsa\logs\custom_shaders_patch.log`.

## 2. OBS by hand

```powershell
Start-Process -FilePath "C:\Program Files\obs-studio\bin\64bit\obs64.exe" -WorkingDirectory "C:\Program Files\obs-studio\bin\64bit" -ArgumentList "--profile AI_Director --collection AI_Director --minimize-to-tray --disable-updater --disable-shutdown-check"
```

- OBS must start in its own folder, or it can't find its language files.
- The recording path has to be `<project>\_files\obs`: change `RecFilePath=` in `%APPDATA%\obs-studio\basic\profiles\AI_Director\basic.ini` while OBS is closed.
- Close OBS with its own window or tray menu. After a crash or a kill it asks about safe mode next time: choose **Run Normally**.

## 3. Picture size

The OBS canvas is 2560 x 1600. The game picture is found inside the recording by itself, whatever the shape of the screen; every take is saved 1600 pixels high.
The video uses the middle 9:16, so with a 1080p game it is scaled up about 1.8 times. 2560 x 1440 or 2560 x 1600 looks clearly sharper. On a 1080p screen, turn on NVIDIA DSR or
AMD VSR and choose the higher resolution in Content Manager > Settings > Assetto Corsa > Video. Close the game before you change it, and write down the old values.

## 4. While it records

- The game must stay in front and nothing may cover it: the scripts read small black and white marks at the top edge of the picture, which are cropped away later.
- A shot hides all game apps, driver names and the ideal line.
- The first seconds after loading are choppy: let the replay run about 15 s once (`session start` waits for that).
- Watch the graphics card's temperature. A laptop slows down hard at about 88 °C; `record` waits for it to cool.
- Broadcast HUD apps can freeze the game for seconds. Close them on the replay's desktop.

## 5. Afterwards

`.\acd session stop <project>` gives the camera back to the game, closes only what `session start` opened, and restores OBS's recording path and sound level.
