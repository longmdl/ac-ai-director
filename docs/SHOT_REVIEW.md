# Shot sense check (mandatory for every video)

The maker is free to choose the best shots. This check only catches what the maker can't see any more: too many cuts, a viewer who loses the car, a picture that
doesn't show what the words say. Somebody who has never seen the video looks at it cold, and what fails is redone **without asking the owner**.

## When

| Stage | When | What the reviewer sees |
|---|---|---|
| `plan` | before the cameras are tried | script and shot list with cameras |
| `stills` | after `gates`, before `record` | three stills of every shot |
| `final` | after `comp`, before `deliver` | one frame per second with captions, shot list with lengths |

`final` is a gate: the delivery script stops without a passing result for exactly this cut. `plan` and `stills` save recording time, do them too.

## How

```powershell
.\acd review projects\my_video pack final
```
1. This writes `_files\qc\review\final\pack.md` and the picture sheets.
2. Start a **new sub-agent** that did not plan, film or edit anything (Claude Code: the agent `shot-reviewer`). Say only: *Read pack.md in this folder and do what it
   says.* **Don't explain a shot, don't say what you think of it, don't say what the owner said.** It writes `verdict.json`.
3. Save the result:
```powershell
.\acd review projects\my_video check final
```
4. Something failed? Redo the plan, the shot or the edit the way you think is best. The fix in the verdict is a suggestion. Then `pack` again: only the failed and
   changed sections are in it. **A new reviewer every round**, never the one from before.
5. After 3 failed rounds take the best version, run `accept final --reason "what is still weak"` and tell the owner plainly.

The log is `_files\qc\shot_review.json`. It is tied to the cuts, words, cameras and rendered pictures of each section: change one and that section needs a new look.

Before filming, the reviewer can't see your graphics. Describe them in `SHOWS` in `timeline.py`, facts only, or it will miss comparisons that you do draw.

## What it judges, and what not

Each section gets pass or fail for: place (where is the car, what do I look at), words and picture say the same, no cut inside an explained action, pace, a big
picture where position or line matters, graphics that help. The reviewer first says in one sentence what the pictures alone teach.

**Clarity only, never taste.** Low, fast, unusual shots and montages are welcome wherever the idea still comes across. There is no required number of shots and no
required length: such numbers appear only as hints. If the reviewer is factually wrong ("the car is hidden" and it isn't), keep the shot and say why:
`keep final --section 7 --reason "..."`. That is for wrong facts, not for a different opinion, and it stays in the log.

## Without sub-agents

This is weaker, so the log says so.
- Open a separate, fresh session with only the review folder, or
- write the cold review yourself: go through the sheets once, write the "teaches" sentences before you read the words, and put `"by": "maker, cold review"` into
  `verdict.json`, or
- a person watches the video once and confirms: `.\acd review projects\my_video accept final --person "name"`.

## Tested

Blind, on two versions of one real two-minute lesson, new reviewers each time and no hint which was which:

| Cut | Result |
|---|---|
| 43 clips, 3.2 s on average (its owner found it hard to follow) | not followable; the explaining parts failed on cuts that rewind the action, too many viewpoints, and not knowing where on the track |
| 20 held clips, 6.8 s on average (its owner liked it) | no fails on cuts or pace; two or three spots where the words and the picture didn't match, or the marked car came into the picture late |

So expect findings on good videos too. Two reviewers don't agree on every detail: that is why every round gets a new one and why there are at most three.
