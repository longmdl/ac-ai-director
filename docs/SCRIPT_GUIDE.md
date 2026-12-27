# Script guide: how the narration sounds

The narration is Vietnamese and sounds like a good driver explaining something to friends: relaxed, exact, never loud, never showing off.
It lives in `_files\docs\script.txt`. The stage `script` writes a short first draft with the real numbers; make it yours after that.

## Structure

Short version (the draft, about 60 s): 1 hook, 2 topic, 3 the mistake, 4 the right way, 5 close.
Full version (about 2 minutes), in this order:

| # | Section | What it does |
|---|---|---|
| 1 | Mở đầu (hook) | One surprising fact about a car on screen, in the first 5 seconds. No greeting, no channel name |
| 2 | Phản ứng (reaction) | One line that reacts to what just happened |
| 3 | Giới thiệu | The question of the video, and that the answer comes from data |
| 4 | Khúc cua | Which corner, its shape, what comes after it, why the exit matters |
| 5 | Lỗi 1 | The mistake everybody can see |
| 6 | Lỗi 2 | The mistake that looks like good driving |
| 7 | Vì sao | Where the time goes, in cause and effect |
| 8 | Cách chạy đúng | The fastest pass, what it does differently, by how much |
| 9 | Lưu ý | When this does not apply |
| 10 | Tự thử | One exercise the viewer can do tonight |
| 11 | Quay lại chiếc xe đầu | How the first car did it better later (only if the replay shows it) |
| 12 | Kết | One sentence to remember, the channel, "Chào mọi người!" |

Write each section around one picture: what the viewer sees from braking to the exit in one held shot (docs/CAMERA_GUIDE.md). If a section needs three pictures, it has
three ideas: split it or cut it.

## Tone

- The narrator is **mình**, viewers are **anh em** or **bạn**.
- Spoken endings, about one per two sentences: **nè, nha, nhé, ha, đó, thôi**. Too many sounds fake.
- Connect sentences the way people talk: *thì, mà, cho nên, vậy mà, nhờ vậy, với lại*.
- Signposts: "Bắt đầu từ lỗi dễ thấy nhất nhé", "Sang tới lỗi thứ hai", "Giờ cùng xem lượt nhanh nhất", "Nhìn chung lại".
- A short reaction after a striking number, then a pause.
- Sim words stay English: *apex, line, delta, lap, replay*. Everything else is plain Vietnamese.
- **No put-downs, no crude jokes, no hype** ("siêu", "đỉnh", "không thể tin nổi"), no lecturing.
- **Never name a driver who makes a mistake**: "chiếc này", "xe này", "bạn này". Name a driver who does well only if they agreed.

## Truth

- Every number comes from the replay. `pick` prints them and `facts.py` holds them. Round for the ear: "khoảng 12 mét", "gần 180 độ".
- Say what the data shows, not what a driver was thinking.
- If the replay doesn't show it, leave it out.

## Writing it down

```
01. Mở đầu
Anh em nhìn thử chiếc này nhé.
Trong 96 lượt qua khúc cua này,
đây là chiếc tới apex sớm nhất...
[ xe mất đuôi, khoảng 3 giây, không đọc ]
```

- `01. Name` starts a section. Text in `[ ]` is a note and is not read. To make the pause real, set `PAUSE = {1: 3.0}` in `timeline.py`.
- One line is one breath, 5 to 12 words. Two short sentences are better than one long one.
- Write numbers as digits, that is how they appear in the captions. `spell.py` writes the spoken form into `docs\tts_text.txt` ("0,8" becomes "không phẩy
  tám", "km/h" becomes "ki lô mét trên giờ"). Look through that file and spell a name the way it should sound.
- Captions are in `docs\captions.txt`: one line is one caption, `|` breaks it into two rows. The words must stay the same as in the script. After you change the
  script, `python scripts\words.py --new` writes the captions again.
- About 3.2 words per second. 60 seconds is about 180 words.

## Before recording

Read it aloud once. If you stumble, rewrite the line. Then ask: does the first sentence make a stranger stay? Is there one clear lesson? Is every number true?

## A made-up example

Invented track, corner and numbers, to show the tone of the full version:

```
01. Mở đầu
Anh em nhìn thử chiếc này nhé.
Trong 96 lượt qua khúc cua này,
đây là chiếc tới apex sớm nhất...
[ xe mất đuôi, khoảng 3 giây, không đọc ]
02. Phản ứng
Thấy chưa, tới apex sớm
thì chưa chắc đã qua cua nhanh đâu nha.
05. Lỗi 1: phanh quá trễ
Bắt đầu từ lỗi dễ thấy nhất nhé: phanh quá trễ.
Bạn này phanh trễ hơn lượt nhanh nhất tới 18 mét,
nên lúc bẻ lái xe vẫn còn chạy hơn 130 km/h.
08. Cách chạy đúng
Giờ cùng xem lượt nhanh nhất.
Bạn này vào cua chậm hơn một chút, xe xoay xong sớm,
nên lên ga sớm hơn khoảng 10 mét.
12. Kết
Nhìn chung lại, vào chậm là để ra nhanh hơn, chứ không phải chạy chậm.
Nếu thấy hay, hãy nhớ theo dõi kênh nhé. Chào mọi người!
```
