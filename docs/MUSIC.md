# Music

Music files are never in this repository. The channel's videos use one of these tracks, which you have to get yourself:

| Track | Artist | Notes |
|---|---|---|
| Blade Runner 2049 | Synthwave Goose | instrumental synthwave, on the artist's YouTube channel (`_gYjh863j4g`). The beat drops at 16.53 s |
| Feeling Blue | Caleb Arredondo | saxophone instrumental |
| GONE, GONE / THANK YOU | Tyler, the Creator | has vocals: use a part without them, never sing over the narration |

**All three are commercial releases.** YouTube and Facebook may claim or mute the video. On TikTok and Instagram it is safest to post the version without
music and add the track from the app's own sound library. With a licence-free track none of this applies.

## Using a track

1. Put your file into `_files\music\`, for example `track.wav`.
2. In `_files\project.ini` set `music = music/track.wav` and `music_drop = 16.53`: the second in the track where the beat drops. The drop lands exactly on
   the big title (`TITLE` in `scripts\timeline.py`).
3. Run the stages `mix deliver premiere`.

`music =` left empty gives a video with narration, game sound and editing sounds only. The mix keeps the music under the narration, brings it up when nobody
speaks and ends at -16 LUFS.
