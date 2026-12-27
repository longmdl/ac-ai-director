# Template: corner lesson

What `.\acd new` copies into a new project. How to use it: [docs/QUICK_START.md](../../docs/QUICK_START.md).

| You edit | What it is |
|---|---|
| `docs/script.txt` | the narration, written first by the stage `script` ([guide](../../docs/SCRIPT_GUIDE.md)) |
| `docs/tts_text.txt`, `docs/captions.txt` | how it is spoken, how the captions are cut. Both are made from the script |
| `scripts/plan.py` | the shots ([guide](../../docs/CAMERA_GUIDE.md)) |
| `scripts/timeline.py` | which shot plays on which words, the two-car comparison (`DUO`), title, 15 s cut, thumbnail |
| `scripts/overlays.py` | cards, labels, delta bar, driven lines, end card |
| `project.ini` | replay, title, music, look (filter while recording) |

Everything else is the engine:

| Step | Scripts |
|---|---|
| replay and lesson | `replay` `tel` `line` `race` `corners` `passes` (writes `lesson.json`) `facts` (all numbers) `starter` (first script) |
| voice | `spell` `voice/fish_sections` `voice/join_sections` `voice/stt_words` `voice_qa` `words` |
| recording | `ctl` `keys` `lib` `gates` `scout` `record` `take_motion` `rec_all` |
| views from above | `mapview` (the locked camera that fits this corner) |
| edit and picture | `edit` `vo3` `caps` `kit` `proj` `fx` `comp` `enc` |
| sound and files | `sfx` `mix3` `motion_lint` `deliver2` `th` `finalsheet` `mkdoc` |
| Premiere | `premiere_live` `premiere_xml` `premiere_build` |

Nothing about a track, a car or a driver is written into the scripts: it all comes from the replay and `lesson.json`, which stay on your PC (`projects/` is git-ignored).
