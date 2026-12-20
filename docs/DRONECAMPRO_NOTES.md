# What we took from Drone Camera Pro 0.4.3

Source studied: `Addon_DroneCamPro_0.4.3.zip` (riseart inc.), a CSP Lua app for flying a drone camera by
gamepad/keyboard/mouse. No code was copied verbatim; the techniques below were re-implemented to fit the
director's intent-driven model. The bundled `SendWKey.exe` / `.bat` helpers (they trigger Windows Game Bar
recording) were not used or run.

| DroneCamPro technique | Where it lives now |
|---|---|
| Follow targets: bounding-box body centre (`bodyTransform:transformPoint(aabbCenter)`) and each wheel | `rig_math.subjectPoint` (`target`, plus free `targetOffset`) |
| Heading lock modes Yaw / Movement / Rigid, heading lag, and "heading lock off" | `rig_math.heading`: `yaw` / `travel` / `rigid` / `world` + `headingLag` |
| Six-axis camera language (pedestal, dolly, truck, pan, tilt, roll) + zoom, each with its own lag | `drone_follow` rate params + `moveEase` |
| Altitude lock (moves stay level) | `drone_follow.altitudeLock` |
| Raycast autofocus through cars and track, glitch-frame rejection, eased focus | `src/focus.lua` (`focus = raycast`) |
| Height check (`physics.raycastTrack` down + clearance) | already in `ground.lua`; reused by every shot |
| Track mode (camera stays, follows by panning) | `tripod` (auto placement, zoom lock, dolly-zoom, slider, leapfrog); `trackside` remains for exact world placement |
| AutoMove: record camera + car basis per frame, re-attach to the current car by basis rebasing | `src/takes.lua` + `take_playback` (`attach`, `mirror`, `offset`) |
| AutoMove replay hook (start when the replay reaches the recorded time) | `take_playback.sync = wait / seek` |
| AutoMove `.dat` format v6 | `import_dronecampro` reads it directly |
| Replay override: own clock + `ac.setReplayPosition` every frame for smooth speed / pause | already covered by our `src/replay.lua` (`replay_drive`, `shot_run`). Note DroneCamPro passes a 0..1 fraction as the second argument; our driver passes milliseconds, which is what was verified in game. |
| Fade to black on car switch | `transition = dip_black / dip_white` on `set_camera_shot` and `focus` |
| Car switch keeps the camera's relative view | shots re-attach to the new car through the heading frame |

Not taken: the gamepad/keyboard/mouse binding system, HUD, presets UI, and the high-resolution follow
screenshot workaround (useful for stills, not for video).

## Things worth knowing from its code

* Camera control there is `ac.grabCamera` + writing `ac.setCameraPosition/Direction/FOV/DOF` each frame,
  same model as our rig. It disables CSP's own camera blending with `ownShare = 0`.
* "Movement" heading only trusts the velocity above ~10 km/h and falls back to the nose below that,
  otherwise the frame spins when the car is stationary. Our `travel` mode does the same.
* Rigid rebasing is a change of basis: express the camera in the old car frame, rebuild it in the new one.
  The same function moves a camera between cars, between laps, and between recorded and live car poses.
