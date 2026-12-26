# The whole pipeline, step by step

The newest and cleanest template is `turn1_survival\` (SUM Academy "Turn 1 survival", 121 s, 21 Dec 2026).
`hairpin_tap01\source\` is the previous one (same structure, older text style). Start every new video by
**copying** the scripts you need from `turn1_survival` into a new folder; never edit an old project in place.

```
<repo>\<new_project>\
  script.txt            the user's narration, one spoken line per row, verbatim
  SCRIPT.md             shot table: out time | shot | replay time | what happens
  ctl.py keys.py lib.py proj.py           bridge client, AC window focus/keys, shot helpers, camera projection
  replay.py tel.py line.py race.py lap1.py events.py passes*.py   replay telemetry + track geometry + finding moments
  plan.py               the shot list (camera, car, replay window)
  gates.py scout.py record.py retake2.py fixhitch.py               QC, recording, retakes
  voice\fish_take.py voice\stt.py voice\tts_text.txt              voice-over
  edit.py caps.py comp.py mix2.py deliver2.py th.py               timeline, captions, compositing, audio, delivery, thumbnail
  obs\ raw\ seg\ stills\ qc\ previews\                            working folders
```

Run scripts from the project folder (`cd` into it first): they use relative paths.

## 1. Brief and script

- The user gives the topic and, for Academy episodes, the **script text**. Read it verbatim, never rewrite it.
  Ask for it if you don't have it. Put it in `script.txt`, one spoken line per row.
- Format: vertical 1080x1920, 60 fps, about 1–2 minutes, Vietnamese narration, plus a 15 s cut.
- Pick the replay with the user (see SETUP_AND_LAUNCH.md for the ones on disk).

## 2. Read the replay without the game (find the moments)

AC doesn't need to run for this. `replay.py` reads the `.acreplay` (format v16) straight from disk:

1. Set `P` (replay path) and `NF` (frame count) at the top of `replay.py`. `DT = 0.030` (33.33 Hz).
   NF for the two replays on disk: Q replay 35922, race replay 57712. For a new replay, get it from
   `replay_info` (`length_s / 0.03`) or the header, and sanity-check that `index()` finds every car.
2. `python -c "import replay, json; json.dump(replay.index(), open('cars.json','w', encoding='utf8'), ensure_ascii=False)"`
   gives `cars.json` (model, driver, skin, stride, data offset per car). **Car order here = AC car index.**
3. `tel.load(i)` returns per-frame position, speed, gas, brake, gear, steer, lap, lap times, wheel positions.
4. `line.py` reads the track's `ai\fast_lane.ai` (centre line, left/right widths). Change its path for another track.
   `L.proj(points)` gives lap distance `s` and lateral offset.
5. `race.py` builds `race.pkl` (s, lateral, total distance D, speed, brake... for every car), cached.
6. Analysis helpers: `lap1.py` (who is actually racing, grid order), `events.py T0 T1` (contacts/overlaps,
   spins, cars off track in a window), `passes.py` / `passes_all.py` (overtakes), `lap1stats.py` (braking points,
   weaving). Write new ones in the same style for the story you need.

Write the shot table into `SCRIPT.md` as you go.

## 3. Plan the shots (`plan.py`)

Each entry is `(id, car, t0, duration, shot)`; `S[id]` ends up with `t0`, `t1` in replay seconds.
Style (the user's words): **pseudo TV broadcast of the whole field, not one car; wide variety and artistic**
(drone, orbit, low trackside, tripod, overhead, chase); cockpit only sparingly where it serves the story;
average shot length 2.3–3.6 s like the SUM reels. See CAMERA_BRIDGE.md for the shot types.

## 4. Start the machinery

AC with the replay loaded, the bridge running with its log in the project folder, OBS running with the recording
path set to `<project>\obs`. Check `python ctl.py ping`. See SETUP_AND_LAUNCH.md.

## 5. QC gates and stills (frame-locked, no recording)

```powershell
python gates.py              # all shots, or: python gates.py s05_weave s06_hold
python scout.py s05_weave    # 3 stills per shot -> qc\scout_<id>.jpg
```

`gates.py` runs each shot frame-locked at 20 fps, writes `qc\<id>_gates.json`, and a 3-still sheet `qc\<id>.jpg`.
**Look at every sheet** (camera inside a wall, a tree in front, the subject out of frame, a boring frame) and fix
the plan until it's good. `CLIPCHECK` fails on real contacts too, which may be the point of the shot.

## 6. Record in real time

```powershell
python record.py             # all shots, or: python record.py s05_weave
python retake2.py 3          # re-record stuttering shots, keep the best of up to 3 takes
python fixhitch.py           # optional: motion-interpolate a short AC render hitch in specific shots (edit W first)
```

For each shot `record.py`: focuses AC and parks the mouse, refuses to run if the gates failed, presses **F13**
(OBS start), runs `shot_run live=true marker=true preroll=1.5`, presses **F14** (stop), takes the new file from
`obs\`, decodes the frame marker to find frame 0, cuts exactly N frames to `raw\<id>.mkv` (crop to the game area,
2560x1600, x264 crf 13) and the audio with 0.25 s handles to `raw\<id>.wav`, saves the pose timeline to
`raw\<id>.json`, and deletes the OBS file. It prints a line per shot, which goes to `qc\record.log`:

```
s05_weave distinct 460/672 sync spread p5-95 33 ms, AC max step 137 ms, audio -23.9 dB, fg Assetto Corsa
```

- `distinct` = how many output frames were actually seen (AC drops frames under load; higher is better).
- `sync spread` should be ~33 ms; hundreds of ms = the capture stuttered.
- `AC max step` = biggest replay jump between frames; > 45 ms is visible stutter → retake.
- `fg` must be `Assetto Corsa` (focus stayed on AC).

`GX, GY, GW, GH` in `record.py` is the game area inside the OBS canvas: check it on one test recording whenever the
AC resolution or OBS canvas changes.

## 7. Voice-over

See [VOICE_FISH.md](VOICE_FISH.md): Fish takes per line, speech-to-text for word timing, assemble `voice.wav`
and `voice_spans.json` (start/end of each spoken line).

## 8. Edit, mix, deliver, QC

See [EDIT_QC_DELIVER.md](EDIT_QC_DELIVER.md): `edit.py` (timeline), `caps.py` (captions), `comp.py`
(1080x1920 + overlays + SUM text), `mix2.py` (AC sound + voice, −16 LUFS), `deliver2.py` (final, cut15, srt, previews),
`th.py` (thumbnail), social captions, then the user reviews.

## 9. Hand back and clean up

- Restore anything you changed (AC `video.ini`, OBS recording path if the user wants it back), release the camera
  (`python -m ai_director_bridge.cli release`), stop the bridge you started.
- Send the user the 720p previews, the thumbnail and the social captions for review.
- **After the user approves:** clean the project folder so only `final.mp4` remains (that's the user's rule;
  `shanghai_highlight\` is what a finished folder looks like). Never clean before approval.
