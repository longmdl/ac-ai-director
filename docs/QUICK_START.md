# Quick start: from a replay to a finished video

**English** · [Tiếng Việt](QUICK_START.vi.md)

You get a vertical lesson video about one corner: real data from your replay, moving cameras, narration, yellow captions, data
cards, the 15 s cut, subtitles, a thumbnail and a Premiere project with editable text. About 60 seconds long to begin with, longer when you write more.

All commands run in PowerShell, in the folder of this repository.

## 1. Install the programs (once)

| Program | Where | Needed |
|---|---|---|
| Assetto Corsa | Steam | yes |
| Content Manager | acstuff.club | yes |
| Custom Shaders Patch (CSP) | Content Manager > Settings > Custom Shaders Patch. Tested with 0.3.2-preview76 | yes |
| OBS Studio 30 or newer | obsproject.com | yes |
| Python 3.10 or newer | python.org, tick **Add python.exe to PATH** | yes |
| ffmpeg | `winget install Gyan.FFmpeg` | yes |
| Git | git-scm.com | yes |
| Premiere Pro 2024 | Adobe | only for the Premiere project |
| Fish Audio account and API key | fish.audio | only for an AI voice. You can record your own |

An NVIDIA card makes recording and export faster. Without one the CPU encoder is used, which has not been tested for recording.

## 2. Set up this repository (once)

```powershell
git clone https://github.com/longmdl/ac-ai-director
```
```powershell
cd ac-ai-director
```
```powershell
.\acd setup
```
```powershell
.\acd doctor
```

- `setup` installs the Python packages (in this folder only), the camera app, an OBS profile, the fonts and the Premiere bridge. It keeps
  what it replaces in `setup_backup\`. `.\acd setup --dry-run` shows the changes first, `.\acd setup --undo` takes them back.
- If it says Windows refused to write into the Assetto Corsa folder, open PowerShell as administrator and run `.\acd setup app`.
- `doctor` lists what is missing and how to fix it. Repeat it until nothing is MISSING.
- **Voice key:** open the file `.env` in Notepad, paste your Fish Audio key after `FISH_KEY=` and a voice id after `FISH_VOICE=`. Check
  both with `.\acd doctor --fish`. More in [Voice](#4-the-voice). Never share this file.
- In Content Manager, set 60 fps and the [graphics settings for smooth recording](GRAPHICS_SETTINGS.md). Use 2560 x 1440 or higher if you can: the video uses a
  narrow upright part of the picture, so 1080p looks softer.

## 3A. With a coding agent (Claude Code, Codex, ...)

Open the agent **in this folder, on the PC that has the game**, and say for example:

> Read AGENTS.md. Make a corner lesson from my replay `my_race.acreplay`. Show me the corners and the numbers first, then a script in the
> house style. Wait for my OK on the script before you record.

The agent does the steps of 3B and shows you the script, the stills and the finished video. Keep your hands off the PC while it records:
the game has to stay in front.

## 3B. By hand, only commands

**Create the video.** The replay is a file name from `Documents\Assetto Corsa\replay`.
```powershell
.\acd new my_video --replay my_race.acreplay --title "Slow in, fast out"
```
**List the corners** of the track, found in the track's own data:
```powershell
.\acd run projects\my_video analyse
```
**Pick one.** Slow corners before a long straight show the lesson best. This compares every pass of every car and prints the numbers.
```powershell
.\acd run projects\my_video pick -- --corner 3 --name "Turn 3" --track-name "My track"
```
**Get a first script** with the real numbers in it, then edit `_files\docs\script.txt` (see [SCRIPT_GUIDE.md](SCRIPT_GUIDE.md)):
```powershell
.\acd run projects\my_video script
```
**Make the voice** (Fish, or your own recordings) and listen to `_files\voice\preview.mp3`:
```powershell
.\acd run projects\my_video voice
```
**Check the edit.** It prints each clip and says which one needs work. Shots are in `scripts\plan.py`, the edit in `scripts\timeline.py`, what is on
screen in `scripts\overlays.py`:
```powershell
.\acd run projects\my_video draft
```
**Start the game, the camera bridge and OBS** with the replay loaded:
```powershell
.\acd session start projects\my_video
```
**Check the cameras**, then look at the pictures in `_files\qc`. Move a camera that is blocked ([CAMERA_GUIDE.md](CAMERA_GUIDE.md)):
```powershell
.\acd run projects\my_video gates
```
**Record.** 10 to 20 minutes, don't touch the PC. Choppy takes are repeated by themselves.
```powershell
.\acd run projects\my_video record
```
**Close** the game and OBS and put the OBS settings back:
```powershell
.\acd session stop projects\my_video
```
**Build the picture and the sound:**
```powershell
.\acd run projects\my_video edit comp mix
```
**Check that the shots make sense.** Every video needs this before delivery. The first command makes picture sheets in `_files\qc\review\final`. With an agent, a fresh
sub-agent judges them ([SHOT_REVIEW.md](SHOT_REVIEW.md)). Without one, look at the sheets as if you had never seen the video, then confirm with your name:
```powershell
.\acd review projects\my_video pack final
```
```powershell
.\acd review projects\my_video accept final --person "your name"
```
**Finish**: final video, 15 s cut, thumbnail, Premiere project. Close your own Premiere project first.
```powershell
.\acd run projects\my_video deliver premiere
```

The result is in `projects\my_video`: `final.mp4`, `my_video.prproj`, and in `_files\deliverables` the 15 s cut, subtitles, thumbnail and small
previews. Watch it once from start to end before you post it.

If something stops, the last line says what is wrong. Fix that and repeat only that stage. To change one card, edit it and run
`.\acd run projects\my_video comp -- c06`, then `mix deliver premiere`.

## 4. The voice

- **Fish Audio.** The key goes into `.env` and nowhere else. `FISH_VOICE` is the last part of the address of a voice on fish.audio. The channel's
  earlier videos used the public voice `85754f9bd0824b5d9174d4a9ed2696f1`, which any account can use.
- **A private (cloned) voice only works with a key from the account that owns it.** Another person's key gets an error. The newest video of the
  channel uses a private voice that is not in this repository.
- **Never clone somebody's voice without their consent**, and only use it for what they agreed to.
- **Your own voice.** Read the script and save one file per section as `_files\voice\user_raw\01.wav`, `02.wav`, ... They are used instead of Fish.

## 5. What is not in this repository

- The game, replays, footage, music and voices. Music: which tracks the channel uses and what to watch out for is in [MUSIC.md](MUSIC.md).
- Real driver names. If car skins in your replay show names, ask the drivers or choose other cars.
- The logo in the end card is Saigon United Motorsport's. For your own channel set `channel` and `logo` in `acd_config.ini`.

## 6. Common problems

| What you see | What to do |
|---|---|
| `AC did not connect to the camera bridge` | Is the replay on screen? In the game, open the app list on the right edge and start **AI Director**. Run `.\acd doctor` |
| `frame markers were readable` | Something covers the top of the game picture, or OBS does not show the game. Close overlays (Discord, FPS counters) |
| Takes are choppy | Lower the graphics settings, let the graphics card cool down, close other HUD apps |
| The game sound is very quiet | The Windows volume mixer has the game turned down. `session start ... --audio-gain 14` raises it in OBS while you record |
| Camera gate failed | The camera is in a wall or something hides the car: move it in `plan.py`, repeat `gates -- shot_name` |
| Premiere stops with a dialog | Answer it in Premiere, then run the `premiere` stage again |
| `clips run past the take` | Start that clip earlier in `timeline.py`, or make the take longer in `plan.py` and record it again |
