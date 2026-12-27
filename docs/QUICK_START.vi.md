# Bắt đầu nhanh: từ replay tới video hoàn chỉnh

[English](QUICK_START.md) · **Tiếng Việt**

Bạn sẽ có một video dọc phân tích một khúc cua: số liệu thật từ replay của bạn, nhiều góc máy, giọng đọc, phụ đề vàng, bảng số liệu, bản cắt 15 giây,
file phụ đề, thumbnail và project Premiere với chữ sửa được. Bản đầu dài khoảng 60 giây, viết thêm thì dài hơn.

Mọi lệnh đều chạy trong PowerShell, tại thư mục của repo này.

## 1. Cài phần mềm (một lần)

| Phần mềm | Lấy ở đâu | Cần không |
|---|---|---|
| Assetto Corsa | Steam | có |
| Content Manager | acstuff.club | có |
| Custom Shaders Patch (CSP) | Content Manager > Settings > Custom Shaders Patch. Đã thử với 0.3.2-preview76 | có |
| OBS Studio 30 trở lên | obsproject.com | có |
| Python 3.10 trở lên | python.org, nhớ tick **Add python.exe to PATH** | có |
| ffmpeg | `winget install Gyan.FFmpeg` | có |
| Git | git-scm.com | có |
| Premiere Pro 2024 | Adobe | chỉ khi cần project Premiere |
| Tài khoản và API key Fish Audio | fish.audio | chỉ khi dùng giọng AI. Bạn có thể tự thu giọng mình |

Có card NVIDIA thì quay và xuất nhanh hơn. Không có thì máy dùng CPU, cách quay này chưa được thử.

## 2. Cài đặt repo (một lần)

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

- `setup` cài các gói Python (chỉ trong thư mục này), app camera, profile OBS, font chữ và cầu nối Premiere. Những gì bị thay sẽ được giữ lại trong
  `setup_backup\`. Chạy `.\acd setup --dry-run` để xem trước, `.\acd setup --undo` để trả lại như cũ.
- Nếu báo Windows không cho ghi vào thư mục Assetto Corsa, mở PowerShell bằng quyền administrator rồi chạy `.\acd setup app`.
- `doctor` cho biết còn thiếu gì và sửa thế nào (các dòng này bằng tiếng Anh). Chạy lại tới khi không còn dòng MISSING.
- **Key giọng đọc:** mở file `.env` bằng Notepad, dán key Fish Audio sau `FISH_KEY=` và mã giọng sau `FISH_VOICE=`. Kiểm tra cả hai bằng
  `.\acd doctor --fish`. Xem thêm phần [Giọng đọc](#4-giọng-đọc). Đừng gửi file này cho ai.
- Trong Content Manager, đặt 60 fps và chỉnh [đồ họa để quay mượt](GRAPHICS_SETTINGS.md). Nên dùng 2560 x 1440 trở lên: video chỉ lấy một phần dọc của
  khung hình, nên 1080p sẽ hơi mờ.

## 3A. Dùng AI agent (Claude Code, Codex, ...)

Mở agent **trong thư mục này, trên máy có game**, rồi nói ví dụ:

> Đọc AGENTS.md. Làm video phân tích khúc cua từ replay `my_race.acreplay`. Cho mình xem danh sách cua và số liệu trước, rồi viết kịch bản đúng
> phong cách của kênh. Chờ mình duyệt kịch bản rồi mới quay.

Agent sẽ làm các bước ở phần 3B, rồi đưa bạn xem kịch bản, ảnh thử và video. Trong lúc quay đừng đụng vào máy: cửa sổ game phải luôn nằm trên cùng.

## 3B. Tự chạy lệnh

**Tạo video.** Replay là tên file trong `Documents\Assetto Corsa\replay`.
```powershell
.\acd new my_video --replay my_race.acreplay --title "Vào chậm, ra nhanh"
```
**Xem danh sách cua** của đường đua:
```powershell
.\acd run projects\my_video analyse
```
**Chọn một cua.** Cua chậm có đoạn thẳng dài phía sau là rõ bài học nhất. Lệnh này so mọi lượt chạy của mọi xe rồi in số liệu.
```powershell
.\acd run projects\my_video pick -- --corner 3 --name "Turn 3" --track-name "My track"
```
**Lấy kịch bản nháp** có sẵn số liệu thật, rồi sửa `_files\docs\script.txt` (xem [SCRIPT_GUIDE.md](SCRIPT_GUIDE.md)):
```powershell
.\acd run projects\my_video script
```
**Tạo giọng đọc** (Fish hoặc giọng bạn tự thu), sau đó nghe `_files\voice\preview.mp3`:
```powershell
.\acd run projects\my_video voice
```
**Kiểm tra bản dựng.** Lệnh in ra từng cảnh và báo cảnh nào cần sửa. Góc máy nằm ở `scripts\plan.py`, phần dựng ở `scripts\timeline.py`, chữ và bảng số
liệu ở `scripts\overlays.py`:
```powershell
.\acd run projects\my_video draft
```
**Mở game, cầu nối camera và OBS** với replay đã nạp sẵn:
```powershell
.\acd session start projects\my_video
```
**Kiểm tra góc máy**, rồi xem ảnh trong `_files\qc`. Góc nào bị che thì dời đi ([CAMERA_GUIDE.md](CAMERA_GUIDE.md)):
```powershell
.\acd run projects\my_video gates
```
**Quay.** Mất 10 tới 20 phút, đừng đụng vào máy. Cảnh nào giật sẽ tự quay lại.
```powershell
.\acd run projects\my_video record
```
**Đóng** game, OBS và trả lại cài đặt OBS:
```powershell
.\acd session stop projects\my_video
```
**Dựng hình và âm thanh:**
```powershell
.\acd run projects\my_video edit comp mix
```
**Kiểm tra các cảnh có dễ hiểu không.** Video nào cũng phải qua bước này trước khi xuất. Lệnh đầu tạo các tấm hình tổng hợp trong `_files\qc\review\final`. Nếu dùng agent
thì một sub-agent mới sẽ xem và chấm ([SHOT_REVIEW.md](SHOT_REVIEW.md)). Nếu làm tay, bạn xem các tấm hình như người chưa biết gì về video, thấy ổn thì xác nhận bằng tên mình:
```powershell
.\acd review projects\my_video pack final
```
```powershell
.\acd review projects\my_video accept final --person "tên của bạn"
```
**Hoàn tất**: video chính, bản 15 giây, thumbnail, project Premiere. Nhớ đóng project Premiere của bạn trước.
```powershell
.\acd run projects\my_video deliver premiere
```

Kết quả nằm trong `projects\my_video`: `final.mp4`, `my_video.prproj`, còn bản 15 giây, phụ đề, thumbnail và bản xem nhanh nằm trong `_files\deliverables`.
Xem hết một lượt trước khi đăng nhé.

Nếu bị dừng giữa chừng, dòng cuối cùng sẽ nói lỗi gì. Sửa lỗi đó rồi chạy lại đúng bước đó thôi. Muốn đổi một bảng chữ, sửa xong chạy
`.\acd run projects\my_video comp -- c06`, rồi chạy tiếp `mix deliver premiere`.

## 4. Giọng đọc

- **Fish Audio.** Key chỉ để trong `.env`, không để ở đâu khác. `FISH_VOICE` là phần cuối địa chỉ của giọng đó trên fish.audio. Các video trước của kênh dùng
  giọng công khai `85754f9bd0824b5d9174d4a9ed2696f1`, tài khoản nào cũng dùng được.
- **Giọng riêng (giọng clone) chỉ chạy với key của đúng tài khoản sở hữu giọng đó.** Key của người khác sẽ báo lỗi. Video mới nhất của kênh dùng một giọng
  riêng, giọng đó không có trong repo này.
- **Không clone giọng của ai khi họ chưa đồng ý**, và chỉ dùng đúng việc họ đã đồng ý.
- **Giọng của bạn.** Đọc kịch bản, mỗi phần lưu một file: `_files\voice\user_raw\01.wav`, `02.wav`, ... Các file này sẽ được dùng thay cho Fish.

## 5. Những gì không có trong repo

- Game, replay, cảnh quay, nhạc và giọng đọc. Kênh dùng nhạc nào và cần lưu ý gì: xem [MUSIC.md](MUSIC.md).
- Tên tay đua thật. Nếu xe trong replay có in tên, hãy hỏi họ trước hoặc chọn xe khác.
- Logo ở cuối video là của Saigon United Motorsport. Làm kênh của bạn thì đổi `channel` và `logo` trong `acd_config.ini`.

## 6. Lỗi thường gặp

| Bạn thấy | Cách xử lý |
|---|---|
| `AC did not connect to the camera bridge` | Replay đã hiện trên màn hình chưa? Trong game, đưa chuột sang mép phải, mở app **AI Director**. Chạy `.\acd doctor` |
| `frame markers were readable` | Có gì đó che phần trên khung hình, hoặc OBS không thấy game. Tắt overlay (Discord, bộ đếm FPS) |
| Cảnh quay bị giật | Giảm đồ họa, để card nguội bớt, tắt các app HUD khác |
| Tiếng game rất nhỏ | Volume mixer của Windows đang để game nhỏ. Thêm `--audio-gain 14` vào lệnh `session start` để OBS tăng tiếng khi quay |
| Camera gate failed | Máy quay nằm trong tường hoặc xe bị che: dời nó trong `plan.py`, rồi chạy lại `gates -- tên_cảnh` |
| Premiere dừng vì một hộp thoại | Trả lời hộp thoại đó trong Premiere, rồi chạy lại bước `premiere` |
| `clips run past the take` | Cho cảnh đó bắt đầu sớm hơn trong `timeline.py`, hoặc tăng độ dài trong `plan.py` rồi quay lại |
