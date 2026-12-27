# Saigon United Motorsport (SUM): editing style guide

These measurements come from 5 SUM reels, all 1080x1920 at 60 fps:
- `SUM_Academy_02` (Drive): the team's own cut of the Turn 1 script
- TikTok 7686844078792658184: mistakes at the start
- TikTok 7708700438547254549: when to overtake / slipstream
- TikTok 7684991175614401810: AE86
- TikTok 7680549537018121490: touge

The source files are in `turn1_survival\refs\`, and the frames, cut lists and crops I measured from are in `turn1_survival\refs_an\`.

The reusable code is in `sum_style\sum_style.py`, next to its fonts and logo. Import it in every new video script:

```python
import sys; sys.path.insert(0, r"pipeline\sum_style")
import sum_style as S
S.caption(canvas, "Trung bình một lobby online|trong ACC kiểu:")
S.title(canvas, ["SLIP", "STREAM"])
S.header(canvas, "LỖI 1", "Weaving · lạng lách trước Turn 1", big_color=S.WHITE)
S.label(canvas, x, y, "GIỮ LINE")
S.endcard(canvas, logo, credits=[...]);  frame = S.endcard_bg(frame)
```

All sizes below are pixels on a 1080x1920 frame.

## House default for captions (set by the user, 21 Dec 2026, updated for v3; this beats anything read from the reels)

| | |
|---|---|
| Font | **Alexandria Bold** (Google Fonts, OFL, variable `Alexandria[wght].ttf`, in `sum_style\fonts\`). It covers every Vietnamese diacritic in our scripts (checked against the font's cmap and rendered). |
| Colour | **Yellow `#D1DD29` (209, 221, 41)**, see "Caption yellow" below |
| Outline / shadow | black 3 px outline + black drop shadow offset (+3, +4) px, blur 0.8 px |
| Size | 46 px (drops to 40 px rather than wrap to a third line), line pitch 58 px, max line width 780 px (x 150–930), 1–2 balanced lines per chunk, no one-word orphans |
| Position | **lower third: block centred at y = 1260** (65.6 % of height). That is above the bottom 22 % (y > 1500) that TikTok's and Instagram Reels' caption, comment and audio rows cover, and inside x 150–930, left of the like/comment/share column (x > 950). Replaces the centred position used in v2. |
| Grouping | sentence chunks as spoken (punctuation kept), hard cut on/off, no box, no word highlight, no emoji (as in the reels) |

Everything else in the text styling (titles, labels, credits, end card) follows the reels, as below. On-car labels move up or down to stay out of the caption band (y 1150–1370).

## Caption yellow: how `#D1DD29` was measured

- **Frames:** one every 1.5 s across all 5 reels (the end cards are excluded), 330 frames with captions in total.
- **Pixels:** only the caption band (y 950–1250). The yellow mask is eroded by 3 px, so only interior fill pixels count, away from the stroke, the anti-aliasing and the 4:2:0 chroma bleed. That is about 760 k pixels.
- **Decoding:** every reel was decoded as **BT.709 limited range**, the way phones and TikTok display HD video.
  - The four TikTok files are tagged bt709.
  - The Drive master is untagged. Decoded as BT.709 it gives the same yellow as the TikTok uploads, so TikTok didn't shift the colour; only the decode matrix matters.
- **Medians:**

  | Reel | Median fill |
  |---|---|
  | Drive master | #D1DC27 |
  | TikTok 7686… | #D0DE2D |
  | TikTok 7708… | #D1DC27 |
  | TikTok 7684… | #D0DD2B |
  | TikTok 7680… | #D0DD29 |
  | **All 5** | **#D1DD29** (10th–90th percentile 204–214 / 217–225 / 35–62) |

- **The wrong decode:** the same pixels decoded with BT.601 read as #D1EA30, which is too green. That is the trap to avoid.
- **Encoding rule:** convert RGB to YUV with the **BT.709 matrix and tag the file bt709** (`sum_style.FFMPEG_TAGS`), or the yellow drifts on phones. I re-measured our own render the same way to confirm.

## Top 10 traits (measured from the reels)

1. **One colour: yellow `#D1DD29` (209, 221, 41).** All captions and keyword titles use it (see "Caption yellow" above). White is the only secondary text colour, used for credits and sub-lines. There are no boxes, chips or panels behind text.
2. **Every text has a black outline and a hard black drop shadow.**
   - Captions: 3 px outline, shadow offset (+3, +4) px, slightly soft (blur 0.8 px).
   - Titles: 8 px outline, hard shadow offset (+7, +8) px.
3. **In the reels, captions are Roboto Bold 44 px, centred, with the block centred at y = 1100.** Our house default replaces the font and position (see above). Line pitch is 53 px and lines are at most about 900 px wide. They come in sentence chunks of one or two lines, in sentence case with the speaker's punctuation kept. They are not word-by-word karaoke. They change on a hard cut, with no animation, emoji or highlighted words.
4. **Keyword titles are a heavy grotesk in ALL CAPS, 1–2 words per line, centred in the middle of the frame.** Examples: "SLIP STREAM", "NÚP GIÓ", "BẠN", "Trọng lượng: 900 - 1065KG".
   - Size: cap height is about 160 px, so 200 px in Inter Black, with line pitch 1.1 em.
   - Inter Black is the closest free match I found. I compared Inter Black/ExtraBold, Archivo Black, Roboto Black, Arial Black and Arial Bold against a crop of "STREAM".
   - In the reels, titles sit just above the caption line (block y ≈ 770–1150). Ours are centred at y ≈ 700, because our captions are at 960.
   - An optional small lime note line can sit above a title, such as "(tùy từng phiên bản)".
   - A title appears with a hard cut, usually while the caption repeats the same word.
5. **Source credits are Roboto Light Italic, about 26 px, white, top-left of the picture** (for example "Initial D - First Stage"). Each one stays as long as its clip.
6. **End card** (the last 5–7 s of every reel):
   - background: the last shot, blurred heavily and darkened to about 45 % brightness
   - credits: Roboto Light Italic 32 px, white, at x = 124, starting at y ≈ 190 with 56 px between lines ("Script & Voiceover: …", "Footage: …", "Edit: …")
   - logo: the full SUM mascot logo, about 840 px wide, centred at y ≈ 676
   - caption: stays at its normal place (y ≈ 1100 in the reels; ours at the lower-third y 1260, below the icons), carrying the follow CTA from the voice-over
   - social row: three round icons, 236 px across, at x = 230 / 538 / 846, y ≈ 1320 (TikTok black, Facebook #3B5998, YouTube red)
   - optionally the sponsor mark (Pixalab.co) under the icons
7. **Picture layout:** when the source is 16:9, it is fit to the full width in the middle of the frame, and the bands above and below are filled with a blurred, zoomed copy of the same clip. Native vertical shots and cockpit cams fill the frame.
8. **Pacing:** average shot length is about 2.3–3.6 s. (Lesson videos are different: see "Teaching shots" below.)

   | Reel | Cuts | Length | Average shot |
   |---|---|---|---|
   | Academy 02 | 29 | 108 s | 3.6 s |
   | Mistakes at the start | 31 | 114 s | 3.6 s |
   | When to overtake | 36 | 88 s | 2.4 s |
   | AE86 | 50 | 115 s | 2.3 s |
   | Touge | 42 | 115 s | 2.7 s |

   - Cuts are hard cuts, with no transitions apart from an occasional quick zoom.
   - The hook is the narration over chaotic racing footage from the first frame. There is no title card at the start.
9. **Meme and reaction cutaways:** 0.5–2 s inserts break up the explanation, such as a cat, an anime reaction, a streamer reaction or a document screenshot with a "source" credit. Racing footage from ACC, LMU and AC, including cockpit cams with the HUD visible, makes up most of the runtime.
10. **The voice-over leads, with the game's sound underneath.** Each reel's audio track is labelled "original sound". There is no bed of sound effects. Keep AC's own sound and the voice; don't add car SFX.
    - SUM narration voice: Fish Audio `85754f9bd0824b5d9174d4a9ed2696f1`, model drama-3 (default from v3, 21 Dec 2026).

## Teaching shots (set by the user, 27 Dec 2026; for every lesson video, beats the reels' pacing)

The first Okayama lesson had 43 shots of 3.2 s and the corner was hard to follow. It was rebuilt with 20 shots of 6.8 s, 60 % of the time from above.

- **Held shots, one idea per shot.** About 6 s on average; teaching shots 7–12 s. No cut between braking and the exit.
- **Mainly top-down or wide.** The same locked view from above for every pass of the corner (`map_cam`); closer shots are accents.
- **Comparison in one picture:** both cars on the locked view, level before the braking point, a card that says who leads (`DUO`).
- Colours on the locked view: lime `S.ACCENT` = the pass to copy, red `S.MISTAKE` = the mistake, white = neutral marks. Labels go to the inside of the corner,
  cards stay above it, captions below it.
- How to film it: [CAMERA_GUIDE.md](CAMERA_GUIDE.md).
- Every video passes the [shot sense check](SHOT_REVIEW.md) by a fresh sub-agent before it is delivered.

## Rules for our AC Director videos

- Use the module's `caption`, `title`, `header`, `label` and `endcard` for all text. Don't use Segoe/Bahnschrift chips or dark caption boxes any more.
- Keep our own signature overlays: the pointer lines and dots that track cars, and the telemetry cards (speed/brake/throttle, the 36/44 counter, the braking-speed card, current position). They follow the overlay rules below.
- On-car (arrow) labels follow the overlay rules below: one style for all, off-white Inter Medium 30 px on a graphite box. Only the pointer line says good (off-white) or mistake (red).
- Big titles and section headers use **Alexandria Black** (user's brand spec), yellow or white with the black outline and hard shadow.
- Section headers sit in the top third (y ≈ 300) so they don't hit the caption line: a 120 px title, plus a Roboto Bold 50 px white sub-line.
  - Mistakes: "LỖI n" in white.
  - Fixes: "CÁCH SỬA" in lime.
- Big title cards, such as "4 LỖI SAI / Ở TURN 1", use `title()` in the middle of the frame and pop from scale 1.25 to 1 in 0.15 s.
- Keep text between y = 160 and y = 1600, out of the TikTok UI.
- Encode every render with `S.FFMPEG_TAGS` (BT.709 matrix, tagged).
- Captions must match the script word for word (`caps.py` checks this). Graphics say "Shanghai", not "Thượng Hải". Never name a driver who makes a mistake.
- End-card credits: only list what is true. For AI-voiced episodes, use "Footage: Assetto Corsa replay" plus the track, and add people's names only if the user gives them.
- No slow-mo of gameplay, and no synthesised car sound effects.

## Fonts (free, OFL, in `sum_style\fonts\`)

| Use | Reference | Our file / weight |
|---|---|---|
| Captions | Roboto Bold in the reels; **house default: Alexandria Bold** | `Alexandria[wght].ttf` Bold |
| Header sub-lines, title notes | Roboto Bold | `Roboto[wdth,wght].ttf` Bold |
| Titles | heavy grotesk (Helvetica-style Black) | `Inter[opsz,wght].ttf` Black |
| On-car labels | (not in refs) | Roboto Black |
| Credits | Roboto Light Italic | `Roboto-Italic[wdth,wght].ttf` Light Italic |

The fonts are loaded from that folder by path, so nothing is installed system-wide.

The logo `sum_style\sum_logo_full.png` (846x432, alpha) is matted from a reference end card. Swap in the original vector logo if the team can share it.

## Title box: default for titles and highlight cards (set by the user, 26 Dec 2026; new videos only)
The big title (e.g. "4 LỖI SAI / Ở TURN 1") and the highlight headers ("LỖI 1", "CÁCH SỬA", ...) sit in the house title box,
redrawn from the user's reference (`turn1_survival/_files/docs/title_box_ref/reference.jpg`):
- **Panel:** solid lime `#D1DD29` (the reference measures `#D6DE26`; unified with the caption yellow), top-left and
  bottom-right corners cut (115 x 100 px at 1237 x 433, same angle at every size).
- **Outline:** black, the same shape offset down-right (+34, +37 at 1237 x 433; proportional), stroke 7 (proportional,
  min 2.5 px), round caps. Top edge: 3 dashes, a gap with 6 short diagonal hatch strokes near the right, then a dash running
  into the right side. Bottom edge: two short dashes, then a long one running into the bottom-right cut. Left side and
  top-left cut solid.
- **Text:** black Alexandria Black, ALL CAPS, centred in the panel; padding 0.75 x text size left/right, 0.42 x top/bottom;
  line pitch 1.3 x size (room for Ỗ/Ở). Header sub-line: white Alexandria SemiBold 46 with the house outline, below the box.
- **Motion:** one entrance, `box_enter`: scale 0.92 -> 1 with alpha 0 -> 1 over 0.18 s (11 frames), ease-out cubic (the
  same curve as every panel). No exit animation beyond the section cut/fade.
- **Code:** `sum_style.TITLE_STYLE = "box"` (default) makes `title()` and `header()` draw it (`boxed_title()`); the box itself is
  `title_box(w, h)` (RGBA, cached) or `title_box_svg(w, h)`. It registers as a card for the overlay QA gate. Turn 1 v1-v6
  keep the old outlined lime titles (`TITLE_STYLE = "classic"` in their comp.py).
- **Premiere:** `sum_style/assets/title_box_header.png`, `title_box_title.png` (1080 x 1920, transparent, at the header and title
  positions) and `*_in.mov` (ProRes 4444 with alpha, the entrance, 0.5 s); put the live text layer on the track above.
  Scalable master: `sum_style/assets/title_box.svg`.
- Sample: `turn1_survival/_files/docs/title_box_sample.png`.

## Overlay design rules (panels, telemetry, stat cards, arrow labels, end card)

Set by the user for v3. Captions and the big titles keep the brand spec above. Everything drawn on a panel follows these rules. The values are the defaults in `sum_style.py`.

| Rule | Value |
|---|---|
| Spacing | **uniform, not grid-exact**: every card has the same 24 px padding on all four sides and ONE 16 px gap between every stacked element (label, figure, text, bar, divider), measured ink to ink. Cards of the same kind use the same values. Build cards with `S.Card` / `S.Stack`, never with hand-placed y offsets. Arrow labels: padding 12 x 8. |
| Surfaces | one graphite ramp: panel `#16171A` at 88 %; track/divider white 10 %; hairline border white 8 %, 1 px |
| Never | gradients, glows, neon, coloured or soft drop shadows on panels, emoji, shimmer, pulses, bounces |
| Text roles | primary `#F2F2EF`, secondary `#B0B3B8`, muted `#7A7D83` |
| Type | Inter; weights 400 / 500 / 600 only; sentence case, no wide-tracked ALL-CAPS labels; no italics |
| Numbers | tabular figures (each digit in a fixed-width cell, `S.tnum`), one format: `213 km/h`, `36/44`, `P7`, `+3` |
| Telemetry colours | brake = red `#E24C40` (`S.BRAKE`), throttle/gas = green `#48C46E` (`S.THROTTLE`), in every bar, trace and legend. Speed stays primary text. |
| Bars | a bar always has its own row: under its label or text, never behind or beside text. Track white 10 %, height 8, radius 4. |
| Accent | one accent, the brand yellow `#D1DD29`, used rarely: the key figure or progress of a stat card, a positive change. Never for labels. |
| Stat card | label (secondary 28/500) + big figure (primary or accent, 600) + change line that says what it compares to ("+3 so với xuất phát (P10)", "−41 km/h so với vòng bay") |
| Radii | cards 14, inner elements / labels 8 (nested) |
| **Delta** | the default for any time difference (from 27 Dec 2026): the iRacing-style bar, `S.delta_bar`. Zero in the middle. **Ahead of the reference = green, to the right, `−0,32`. Behind = red, to the left, `+0,32`.** Two decimals. The label above says what it is compared with ("So với lượt nhanh nhất"). A full half is 0.5 s; if a video needs more, 1 or 2 s for the whole video (`facts.gap_scale()`), never per shot. Values from the replay at the same place on the track, through `S.delta_curve` (smooth, no lag). Not a stopwatch count, not a graph, unless the shape of the gap is the point. |
| Arrow labels | one style for every car label: off-white Inter Medium 30 on a graphite box (radius 8, hairline). The pointer line and dot carry the meaning: off-white = good example, red `#E8483C` = mistake (lines only, never text). |
| Motion | quiet: fade + 8 px rise, ease-out cubic, 180 ms, the same curve everywhere (`S.enter`). |
| End card | blurred and dimmed last shot, logo, flat social icons without shadows, credits in Inter 400 secondary (no italics); the caption stays in the lower third |

## Footage timing rules (v3)

- **No retiming of footage, ever:** no setpts or speed changes, no fps conversion, no frame blending or motion interpolation. Every output frame is a real captured frame, played 1:1 at 60 fps.
- AC sometimes freezes for 80–150 ms per frame (a "hitch"). Cut around it: start the shot after it (`edit.SKIP`), split the take into real-time pieces with a hard cut over the hitch (`edit.PIECES`), or use another clean take.
- Check each take's render rate in `raw/<id>.json` (camera timeline). AC recorded at 33–55 fps here. OBS captures at 60 fps, so slower game frames are shown 1 or 2 times, unevenly. That judder is in the recording itself. To remove it, re-record with AC holding 60 fps: lower graphics settings, keep the GPU cool, and use lighter camera views.

## Overlay QA gate (mandatory, from v4)

Every overlay frame of every video must pass `S.qa_check()` before delivery.
- `comp.py` runs it on every rendered frame and writes `qc/qa_<shot>.json`. `python comp.py qa` checks every output frame's overlays alone (on a blank frame) and exits non-zero on any failure.
- It fails a frame when, with 8 px clearance:
  - any text overlaps a bar, trace, divider or other text inside a card;
  - any element comes closer than 8 px to its card edge;
  - a card's padding differs between top, bottom and left by more than 1 px, or the gaps between its rows differ by more than 1 px;
  - two cards overlap, or a caption, header, title or arrow label overlaps a card.
- A video with any QA failure is not delivered. Fix the layout, re-render, re-run.

## Music pool (default background music, set by the user 22 Dec 2026)

Use these for SUM videos from now on (replaces the Ace Combat 7 playlist). One track per video unless the user says otherwise.

| Track | Artist | Notes |
|---|---|---|
| Blade Runner 2049 | Synthwave Goose | Instrumental synthwave. Official upload: YouTube `_gYjh863j4g` (channel "Synthwave Goose"). Beat drop at 16.53 s. Used in turn1_survival v4. |
| Feeling Blue | Caleb Arredondo | Saxophone instrumental. |
| GONE, GONE / THANK YOU | Tyler, the Creator | **Has vocals.** Under narration use an instrumental version or a section without vocals, and duck it harder (about −6 dB more than an instrumental). Vocals over VO are not allowed. |

Mix: AC's own sound stays audible; music louder in the montage (−22 dB rms), under AC elsewhere (−31 dB rms), sidechain-ducked by the VO; put a strong musical hit on the montage's first cut. All three are commercial releases: expect a Content ID claim or muted audio on YouTube/Facebook; TikTok/Reels are usually fine only when the track comes from the platform's own sound library.

## Transitions and SFX (from v5, user request 25 Dec 2026)

- **Where:** one transition at the intro→body cut (about 00:10) and one at every new script section (title, each Lỗi, takeaway, end card). Cuts inside a section stay hard cuts.
- **Look (measured in the SUM reels):** a directional whip smear (about 0.15 s each side, slide plus horizontal motion blur), and a warm orange→pink light-leak flash with a short white peak for the biggest changes (intro→body, takeaway). The footage is never retimed: the effect runs on the real frames around the cut.
- **SFX:** whoosh on every transition, riser + impact into the montage, a low hit on the title and Lỗi / Cách sửa cards and the end card, a soft pop when a card or arrow label appears. All synthesised in `sfx.py` (no licence needed). Never car sounds. They sit under the voice (ducked with the bed); the mix stays at −16 LUFS.
