# Assetto Corsa AI Film Director

[English](README.md) · **Tiếng Việt**

Biến một replay Assetto Corsa thành video đua xe dọc (9:16) hoàn chỉnh, do một AI coding agent (Claude Code hoặc Codex)
đạo diễn. Agent tự tìm những khoảnh khắc có thật trong replay, điều khiển camera trong game, quay bằng OBS theo thời gian
thực với âm thanh gốc của AC, ghép voice-over của bạn, caption, mũi tên chỉ xe và thẻ telemetry, kiểm tra tất cả bằng các
QA gate tự động, rồi giao cho bạn `final.mp4`, bản cắt 15 giây, phụ đề và một project Premiere Pro với chữ chỉnh sửa được.

**Ví dụ:** *Turn 1 survival*, video học viện dài 137 giây cho Saigon United Motorsport (SUM) về 4 lỗi kinh điển ở Turn 1
Shanghai, làm từ đầu đến cuối bằng repo này. Mọi thứ trừ footage, giọng đọc và nhạc đều nằm trong
[`examples/turn1_survival`](examples/turn1_survival), kể cả project Premiere và kịch bản đọc voice.

App camera chỉ di chuyển camera. Nó không bao giờ lái xe, đánh lái hay đụng vào bàn đạp.

---

## 1. Bạn cần những gì

### Phần cứng

| | Tối thiểu | Máy đã test |
|---|---|---|
| Máy tính | Windows 10 hoặc 11 | Windows 11, 16 luồng CPU |
| GPU | giữ được 60 fps ổn định trong AC ở độ phân giải quay | RTX 3070 Laptop (driver 596.49) |
| RAM | 16 GB (AC + 4 tiến trình render, mỗi cái khoảng 1 GB) | |
| Ổ cứng | trống khoảng 10 GB mỗi video (raw take ~5 GB, media Premiere ~2,3 GB) | |

**GPU NVIDIA (NVENC).** Mặc định video được encode bằng NVENC của card NVIDIA (xuất bản final mất khoảng 1 phút thay vì 3).
Nếu không có card NVIDIA, hoặc ffmpeg không làm việc được với driver của bạn, pipeline sẽ báo và tự chuyển sang encode bằng
CPU (x264): kết quả như nhau, chỉ chậm hơn. Muốn ép dùng CPU thì đặt `ENCODER=x264`. Nếu ffmpeg báo *"Driver does not support
the required nvenc API version"*, hãy cập nhật driver NVIDIA hoặc trỏ `FFMPEG_NVENC` tới một bản ffmpeg 7.x (xem
[Lỗi thường gặp](#7-lỗi-thường-gặp)).

### Phần mềm

| Phần mềm | Bản đã test | Dùng để |
|---|---|---|
| **Assetto Corsa** (Steam) | 1.16.4 | replay |
| **Content Manager** | mới nhất | mở replay, cài app camera |
| **Custom Shaders Patch (CSP)** | 0.3.2-preview76 | app camera (Lua) |
| **OBS Studio** | 32.1.1 | quay theo thời gian thực |
| **Adobe Premiere Pro** | 2024 (24.x) | project chỉnh sửa được (không bắt buộc: các file MP4 không cần nó) |
| **Python** | 3.10 trở lên (đã test 3.13.1) | bridge + pipeline |
| **ffmpeg** trong PATH | 7.x trở lên | mọi bước xử lý media |
| **faster-whisper** trong một môi trường Python riêng | 1.2.1 | canh thời gian giọng đọc + voice QA |
| **Claude Code** hoặc **Codex** | bản hiện tại | agent điều khiển toàn bộ |
| Git | bản nào cũng được | clone repo |
| API key Fish Audio (không bắt buộc) | | giọng AI đọc kịch bản; hoặc bạn tự thu giọng |

---

## 2. Cài đặt một lần

**Cách nhanh nhất nằm ở [docs/QUICK_START.vi.md](docs/QUICK_START.vi.md)**: cài các phần mềm, rồi chạy

```powershell
git clone https://github.com/longmdl/ac-ai-director
cd ac-ai-director
.\acd setup       # gói Python, app camera, profile OBS, font, cầu nối Premiere; có giữ lại những gì bị thay
.\acd doctor      # cho biết còn thiếu gì
```

`.\acd setup --dry-run` cho xem trước, `.\acd setup --undo` trả lại như cũ. Đường dẫn được tự tìm và ghi vào `acd_config.ini`, sai chỗ nào thì sửa ở đó. Những
việc setup không làm thay bạn, và cách làm tay từng bước:

- [ ] **App camera (làm tay).** Kéo `dist/ai_director_v0.4.0.zip` thả vào cửa sổ Content Manager rồi bấm **Install**. Gỡ: xoá thư mục
  `<AC root>\apps\lua\ai_director`. Chi tiết: [docs/CAMERA_DIRECTOR.md](docs/CAMERA_DIRECTOR.md).
- [ ] **Key giọng đọc.** `FISH_KEY` và `FISH_VOICE` nằm trong file `.env` (git bỏ qua file này). Giọng riêng chỉ chạy với key của tài khoản sở hữu giọng đó,
  và không clone giọng của ai khi họ chưa đồng ý. Bạn cũng có thể tự thu giọng.
- [ ] **Look NV Studio (không bắt buộc).** Filter và app của [NightVenom](https://www.patreon.com/NightVenom) không nằm trong repo này: bạn tự tải bản của mình, rồi chạy
  `.\acd setup nvstudio --zip "<file zip của bạn>"`. Cách dùng, và các camera tương tự do repo tự viết: [docs/NVSTUDIO.md](docs/NVSTUDIO.md).
- [ ] **Graphics của AC để replay mượt.** Làm theo [docs/GRAPHICS_SETTINGS.md](docs/GRAPHICS_SETTINGS.md): khoá 60 fps,
  reflection cập nhật 1 mặt mỗi frame, gương vẽ cách 1 frame. Nhớ backup thư mục `Documents\Assetto Corsa\cfg` trước.
- [ ] **Tắt app HUD khi quay.** Đóng các app HUD kiểu broadcast (ví dụ CMRT Broadcast HUD) trên desktop của replay: chúng có
  thể làm game đứng vài giây và khiến take bị giật.
- [ ] **Profile OBS (làm tay).** `powershell -ExecutionPolicy Bypass -File pipeline\obs\install_obs_profile.ps1` thêm profile và scene
  collection `AI_Director` (game capture `acs.exe`, chỉ thu tiếng game, encode NVENC). Profile của bạn không bị đụng tới;
  muốn gỡ thì xoá profile đó trong OBS. [docs/OBS_SETUP.md](docs/OBS_SETUP.md).
- [ ] **Font (làm tay)** (Alexandria, Inter, Roboto; font miễn phí OFL):
  `powershell -ExecutionPolicy Bypass -File pipeline\premiere_panel\install_fonts.ps1`.
- [ ] **Cầu nối Premiere (SUM Bridge), làm tay**, để agent tự mở Premiere và dựng project, không cần bấm gì:
  chạy `powershell -ExecutionPolicy Bypass -File pipeline\premiere_panel\install.ps1` trong terminal của bạn, rồi mở lại
  Premiere. Từ đó nó tự chạy. Gỡ: `pipeline\premiere_panel\uninstall.ps1`.
  [pipeline/premiere_panel/README.md](pipeline/premiere_panel/README.md).

---

## 3. Làm video đầu tiên

Video mới bắt đầu từ **template phân tích khúc cua** ([templates/corner_lesson](templates/corner_lesson)), đúng phong cách hiện tại của kênh: nó tìm bài học trong
replay của bạn, viết kịch bản nháp với số liệu thật, lên góc máy, dựng bảng số liệu, biểu đồ và phụ đề. Các bước, cho cả agent lẫn tự chạy lệnh:
[docs/QUICK_START.vi.md](docs/QUICK_START.vi.md). Tài liệu (tiếng Anh): [kịch bản](docs/SCRIPT_GUIDE.md), [góc máy](docs/CAMERA_GUIDE.md),
[phong cách](docs/SUM_STYLE_GUIDE.md), [nhạc](docs/MUSIC.md). Muốn làm video về nhiều tình huống trong cuộc đua thì bắt đầu từ ví dụ cũ bằng
`--template turn1_survival`; phần dưới đây mô tả cách làm đó.

Mở Claude Code hoặc Codex trong thư mục repo rồi nói bạn muốn gì, ví dụ:

> Làm video học viện SUM mới từ replay `my_race.acreplay`: tìm các pha va chạm ở lap 1, viết kịch bản 14 câu, lên khoảng
> 25 shot, quay hết và dựng video với voice-over của mình.

Agent làm theo [AGENTS.md](AGENTS.md) và cùng bạn đi qua các bước sau:

1. **Kịch bản.** Agent phân tích replay (tốc độ, phanh, số, va chạm, xoay xe, vượt của từng xe) và đề xuất kịch bản chỉ dựa
   trên những gì thật sự xảy ra. Bạn duyệt.
2. **Kịch bản đọc voice.** Bạn nhận các câu đánh số 01, 02, ... có đánh dấu chỗ ngắt nghỉ
   ([mẫu](docs/VOICEOVER_SCRIPT_TEMPLATE.md)).
3. **Thu giọng.** Mỗi câu một file, `01.wav`, `02.wav`, ... bỏ vào `_files\voice\user_raw\`. Agent sẽ lọc tiếng và canh
   thời gian.
4. **Chọn replay và lên camera.** Agent chọn khoảnh khắc trong replay và lên từng shot (drone, orbit, tripod, keyframe
   path), chụp ảnh thử và chạy camera gate (camera không lọt vào tường, xuống dưới mặt đất hay xuyên qua xe).
5. **Quay.** AC chạy replay, app camera bay theo shot và OBS quay từng shot theo thời gian thực với tiếng của AC. Trong
   lúc đó đừng đụng vào máy: AC phải luôn là cửa sổ trên cùng.
6. **Dựng.** Overlay và caption, hiệu ứng âm thanh, mix âm thanh (−16 LUFS), `final.mp4`, bản cắt 15 giây, phụ đề SRT và
   preview 720p. Khoảng 15 phút cho video dài 2–3 phút.
7. **QA.** Các gate bên dưới chạy tự động; còn gate nào fail thì chưa giao file. Một sub-agent mới cũng xem thử như người xem
   lần đầu để chắc là các cảnh dễ hiểu ([docs/SHOT_REVIEW.md](docs/SHOT_REVIEW.md)); cảnh nào chưa ổn thì agent tự làm lại.
8. **Premiere.** Agent dựng `<video>.prproj` với đủ các shot trên timeline, chữ là layer live chỉnh sửa được.
9. **Chia sẻ.** Upload `final.mp4`, file `.prproj` và thư mục `premiere_media` cùng nhau (ví dụ lên Google Drive). Người
   mở project chỉ cần bấm **Locate** một lần khi Premiere báo "media offline" và chọn tới bản `premiere_media` của họ;
   Premiere tự tìm phần còn lại.

Làm tay: xem các bước trong [docs/QUICK_START.vi.md](docs/QUICK_START.vi.md#3b-tự-chạy-lệnh).

---

## 4. Các QA gate chặn những gì

| Gate | Script | Chặn |
|---|---|---|
| Camera gate | `gates.py` | camera lọt vào vật thể, xuống dưới mặt đất, xuyên qua xe |
| Overlay QA | `comp.py qa` | chữ hoặc thẻ chồng lên nhau, khoảng cách không đều, chữ ra ngoài vùng an toàn (kiểm từng frame) |
| Voice QA + timeline lint | `voice_qa.py` | mất chữ cuối câu, đuôi câu quá to, thiếu fade, speech-to-text không nghe ra chữ cuối, giọng chồng hoặc bị che, bản 15 giây tắt tiếng giữa chữ, XML/media Premiere không khớp, prproj cũ |
| Motion lint | `motion_lint.py` | frame bị giữ, nhân bản hoặc đổi tốc độ và mọi filter speed/fps. Chỗ AC bị lag sẵn trong raw take chỉ được liệt kê trong một dòng *stutter report* để bạn tự xem (`MOTION_STRICT=1` thì sẽ fail) |

Các quy tắc agent và gate luôn giữ: footage thời gian thực với tiếng gốc của AC (không slow-mo, không tiếng động cơ giả),
caption Alexandria Bold màu vàng `#D1DD29`, không bao giờ nêu tên tay đua mắc lỗi. Style đầy đủ:
[docs/SUM_STYLE_GUIDE.md](docs/SUM_STYLE_GUIDE.md).

---

## 5. Điều khiển bằng Claude Code hoặc Codex

- Mở agent **trong thư mục repo, trên cùng máy với AC** (bridge chỉ nghe ở `127.0.0.1`, nên agent chạy trên cloud không với
  tới game được).
- Agent đọc [AGENTS.md](AGENTS.md) (Claude Code đọc qua [CLAUDE.md](CLAUDE.md)): trình tự khởi động, API camera, pipeline,
  các quy tắc QA và house style.
- Cứ nói bằng lời bình thường. Vài yêu cầu để thử: *"kiểm tra bridge và liệt kê các xe"*, *"cho mình một cú orbit chậm
  quanh xe dẫn đầu"*, *"làm highlight lap 1"*.
- Agent sẽ hỏi trước những việc không hoàn tác được (publish, xoá, đổi cài đặt ngoài project).

---

## 6. Tốc độ

Dựng video mẫu 137 giây từ footage đã quay tới file thành phẩm mất khoảng 15 phút, cộng từ thời gian đo riêng từng bước
trên laptop RTX 3070 (riêng render khoảng 10 phút với 4 tiến trình; xuất bản final khoảng 1 phút với NVENC). Chạy lại khi
không có gì thay đổi chỉ mất vài giây: shot nào đầu vào không đổi thì được bỏ qua (`FORCE=1` để render lại) và overlay QA
dùng lại kết quả kiểm tra từng frame lúc render. Muốn đo một lần dựng sạch từ đầu tới cuối trên máy của bạn (xoá cache,
chạy trong bản sao riêng): `python tools/bench.py <label> [--encoder x264]`, chạy từ `examples/turn1_survival/_files`.

---

## 7. Lỗi thường gặp

| Lỗi | Cách xử lý |
|---|---|
| OBS mở ở **safe mode** / hỏi có chạy bình thường không | Bấm *Run Normally*. Lỗi này xảy ra khi OBS bị tắt ngang; đừng kill OBS bằng Task Manager. |
| OBS không ghi ra file | Xem có đang kẹt ở hộp thoại safe mode ở trên không, và đường dẫn recording của profile `AI_Director` có tồn tại không. |
| Take bị giật | Áp dụng graphics settings, tắt app HUD, để replay chạy ~15 giây rồi mới quay, theo dõi nhiệt độ GPU (`nvidia-smi`): tới ~88 °C GPU laptop sẽ hạ xung rất mạnh. Thu nhỏ AC giữa các đợt quay cho máy nguội. |
| AC mất focus khi đang quay | Đừng dùng máy lúc đang quay; script sẽ đưa `acs.exe` lên trước mỗi take. |
| Hộp thoại **Resolve Fonts** trong Premiere | Cài font (bước cài đặt ở trên). Nếu vẫn còn font trong danh sách, đóng bằng nút *Close* chứ đừng bấm *OK*, để Premiere không tự thay font trong project. |
| **Media offline** sau khi copy project | Bấm *Locate*, chọn một file trong thư mục `premiere_media` của bạn; Premiere tự link lại phần còn lại. |
| `comp.py` dừng và báo *"... is open in another program"* | Premiere đang giữ file media khi project còn mở. Đóng project trong Premiere, render, rồi dựng lại project. |
| Premiere không nhận job | Chạy `python pipeline\premiere_panel\premiere_ctl.py status`: nó báo nếu có hộp thoại đang chờ. Để máy thức và đăng nhập trong lúc dựng. Dự phòng: *Window > Extensions > SUM Bridge*. |
| *"Driver does not support the required nvenc API version"* | Bản ffmpeg mới cần driver NVIDIA mới hơn. Cập nhật driver, hoặc đặt `FFMPEG_NVENC` trỏ tới `ffmpeg.exe` bản 7.x. Không có cả hai thì pipeline tự dùng x264. |
| Không thấy app camera trong thanh app | Thiếu CSP hoặc CSP quá cũ, hoặc zip được giải nén sai chỗ: phải có `apps\lua\ai_director\manifest.ini`. |
| `bridge not reachable` | Chạy `ai-director-bridge` (hoặc `python -m ai_director_bridge.server`); không chương trình nào khác được dùng cổng 9787. |

---

## 8. Cấu trúc repo

```
lua/ai_director/            app camera Lua cho CSP (thứ mà file zip cài vào)
python/                     bridge chạy local (127.0.0.1:9787) + CLI ai-director
pipeline/                   cấu hình, house style + font, panel Premiere, profile OBS, công cụ
examples/turn1_survival/    ví dụ hoàn chỉnh: script, plan, kịch bản voice, SRT, project Premiere + XML, benchmark
docs/                       API camera, thư viện shot, pipeline, QA gate, style guide, graphics, mẫu kịch bản voice
tests/                      test Lua (giả lập CSP) + Python
dist/                       file zip cài qua Content Manager
```

Cho developer: `pytest tests/python`, `luajit tests/lua/test_director.lua`; link app Lua trực tiếp vào AC bằng
`scripts\install_lua_app.ps1` (PowerShell quyền admin).

Font trong `pipeline/sum_style/fonts` theo giấy phép SIL Open Font License. Logo SUM thuộc về Saigon United Motorsport.
Template "Basic Title" của Premiere được đọc từ bản Premiere bạn đã cài, không đi kèm repo. Thư viện shot tham khảo từ Drone
Camera Pro (docs/DRONECAMPRO_NOTES.md).
