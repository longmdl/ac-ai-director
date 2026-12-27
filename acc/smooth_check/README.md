# Smoothness check (ACC and any chase footage)

One question: does this footage shake, stutter or jump? One answer: **PASS** or **FAIL**, with the time and what to do. Exit code 0 = PASS, 1 = FAIL.

```
python smooth_check.py <take.mp4> <take.json>          a take, right after filming (film_all.py does it by itself)
python scripts/smooth.py                               every finished shot of a project (deliver2.py refuses to deliver without PASS)
python test_smooth_check.py <a good take, no ending>   proves the check itself: damages good footage in 13 ways, each must FAIL
```

Rules
- What cannot be measured is a FAIL, never a skip.
- Never raise a limit to get a PASS, and never say "looks fine to me" over a FAIL. Film again, or choose another moment.
- Nothing is ever smoothed afterwards. A take that fails is not used.

## Why the old check (`shake_lint`) passed shaking footage
It read the camera position our mod *asked for*. ACC moved the point the camera hangs on afterwards, so the camera really shown was 0.6 to 8 m elsewhere, with 111 to 495 jumps in each shot. This check reads the position the game *drew*, for every frame, and measures the picture itself as a second, independent proof.

## The nine questions (px = pixels of the finished 1080x1920 picture)
| Check | Measured from | Limit | Old takes (27 Dec 2026) | Good take |
|---|---|---|---|---|
| log complete | game log | 90 % of the frames | | 100 % |
| camera where it should be | game log | 0.01 m | 1.3 to 5.8 m | 0.000 m |
| camera path smooth | game log | 45 mm off the line between its neighbours | 388 to 2889 mm | 33 mm |
| game kept up | game log | longest frame 25 ms | 21 to 45 ms | 17 ms |
| car steady in the replay | game log | skip of 6 px | 17 to 395 px | 2 px |
| car seen / ground seen | picture | missing in at most 10 % of the frames | | 0 % |
| car doesn't jump | picture | 2 jumps over 6 px | 25 to 399 jumps | 0 |
| car doesn't tremble | picture | 4 px rms in the worst second | 5 to 51 px | 2 px |
| ground moves evenly | picture, three frames at a time | 1 uneven step over 0.35 (0 = even, 1 = stands still, then jumps) | 119 to 321 | 0 |

All 12 old takes FAIL. 11 were measured in full; the log of the 12th (pack) has gaps, so it fails at "log complete".

`scripts/smooth.py` also checks that the name labels do not jump.

## Known limits
- "car doesn't tremble" uses the followed car only. The other cars are covered by the log (they skip together when the replay skips).
- A slow, wide camera sway over more than about a second is not a shake here; the shot sense check looks at that.
