---
name: audio-to-vi-video
description: Biến audio tiếng Anh thành video tiếng Việt (phiên âm, dịch, đọc bằng giọng mẫu, dựng tranh + phụ đề). Dùng khi người dùng muốn làm video tiếng Việt, lồng tiếng Việt, làm video dọc 9:16 (short hoặc chia phần) từ video ngang, hoặc chạy lại một bước của quy trình này.
---

# Audio tiếng Anh → video tiếng Việt

Chạy mọi lệnh từ thư mục gốc dự án (nơi có `dub.py`). Mỗi bài nằm trong `jobs/<tên>/`.
Người dùng nói tiếng Việt.

## Cần từ người dùng
- File audio nguồn.
- File giọng mẫu tiếng Việt (một người nói, không nhạc nền), của chính họ hoặc của người đã đồng ý.

## Quy trình

| Bước | Lệnh | Điểm dừng |
|---|---|---|
| 1. Tạo bài | `python dub.py new TEN --audio A --voice V` | |
| 2. Phiên âm | `python dub.py stt TEN` | |
| 3. Dịch | Claude dịch `transcript.txt` thành `script_vi.md` | |
| 4. Giọng mẫu | `python dub.py ref TEN` | Kiểm tra `ref.txt` đúng từng chữ |
| 5. Đọc thử | `python dub.py tts TEN --preview` | **Chờ người dùng nghe và duyệt** |
| 6. Đọc cả bài | `python dub.py tts TEN` | |
| 6b. Chọn tranh theo nội dung | Claude viết `jobs/TEN/art_list.txt`, rồi `python dub.py artcheck TEN` | |
| 7. Video thử | `python dub.py video TEN --preview` | **Chờ người dùng xem và duyệt** |
| 8. Video đầy đủ | `python dub.py video TEN` | Người dùng tự xem |
| 9. Video dọc | `python dub.py shorts jobs/TEN/video.mp4`, xem mục "Video dọc" | **Hỏi kiểu nào, rồi chờ người dùng xem và duyệt** |

`python dub.py status TEN` cho biết đã xong bước nào. Bước 2, 6, 8 chạy lâu: chạy nền.
GPU 6 GB: không chạy hai bước dùng GPU cùng lúc.

## Quy tắc dịch (bước 3)
- Đọc hết transcript trước khi dịch.
- Văn xuôi tự nhiên, chia đoạn. Dòng đầu là `# Tiêu đề` (hiện ở đầu video).
- Viết số và từ viết tắt theo cách đọc thành tiếng.
- Audio lặp lại nguyên đoạn thì dịch một lần, ghi chú bằng một dòng bắt đầu `*(` (không được đọc), và báo người dùng.
- Thuật ngữ Jung: chỉ giữ tiếng Anh sáu từ Self, ego, Shadow, Persona, Anima, Animus. Mọi thuật ngữ khác dịch tiếng Việt (nguyên mẫu, vô thức tập thể, vô thức cá nhân, cá nhân hóa…).

## Sửa lỗi giọng đọc
- Tên riêng đọc sai: thêm vào `jobs/TEN/pronounce.txt`, mỗi dòng `Jung=Giung`. Văn bản và phụ đề giữ nguyên.
- Sửa câu trong `script_vi.md` rồi chạy lại `tts`: chỉ đoạn thay đổi được đọc lại (cache ở `work/tts/`).
- Đoạn đọc lỗi mà chữ không đổi: đổi nhẹ câu đó.

## Chọn tranh theo nội dung (bước 6b, làm cho mọi bài)
1. Đọc `script_vi.md`, chia theo ý thành các đoạn dài khoảng một đến ba phút.
2. Mỗi đoạn ghi một dòng `= <vài chữ đầu đoạn, chép đúng từ bản dịch>`, bên dưới là tên tranh theo thứ tự.
   Chọn tranh theo hình ảnh hoặc ý của đoạn đó. Mỗi dòng tranh là một cảnh, khoảng 8–20 giây.
3. Ý nào kho chưa có tranh hợp: thêm tên bài Wikipedia vào `assets/art_list.txt`, chạy `python dub.py art`,
   xem từng ảnh mới rồi mới dùng. Tên tranh tải không được thì thay bằng tranh khác.
4. `python dub.py artcheck TEN`: không còn dòng báo thêm/bớt tranh và không lặp tranh.
5. Báo người dùng đoạn nào tranh chỉ hợp gượng.

## Tranh cho video
- Danh sách chung: `assets/art_list.txt`, tải bằng `python dub.py art`.
- Bài khác chủ đề: thêm tranh vào danh sách chung và tải (xem bước 6b).
- Sau khi tải, xem lại từng ảnh: loại ảnh đen trắng chụp lại, bản phác thảo, cảnh khỏa thân hay máu me quá mức.
- Wikimedia hay trả 429 hoặc "search too busy": đợi rồi chạy lại, ảnh đã tải được bỏ qua.

## Nhạc nền (tùy chọn)
- `jobs/TEN/music_list.txt`: mỗi dòng một tên file trong `assets/music/`, phát theo thứ tự. Không có file này thì video không có nhạc.
- Chỉ dùng bản ghi Public domain / CC0 (kiểm tra cả bản ghi, không chỉ tác phẩm); ghi nguồn vào `assets/music/CREDITS.txt`.
- Nhạc to/nhỏ: sửa `MUSIC_DB` trong `pipeline/video.py`, rồi dựng lại video (không cần đọc lại giọng).

## Video dọc 9:16 cho mạng xã hội (bước 9)
Đầu vào: `jobs/TEN/video.mp4`, hoặc video ngang có sẵn trong `video169/TEN.mp4`. Đầu ra: `video916/TEN/`.
Tiếng lấy từ video gốc, hình dựng lại từ tranh gốc trong `assets/art`, không cắt hình từ video ngang.

Có hai kiểu, chưa rõ thì hỏi người dùng:

| Kiểu | File kế hoạch | Cách chia |
|---|---|---|
| Trọn nội dung, chia phần | `parts.md` (`--plan parts`) | Khoảng 5 phút một phần, nối liền nhau, không bỏ câu nào; cắt ở chỗ chuyển ý |
| Short chọn lọc | `shorts.md` (mặc định) | 25–60 giây; câu đầu gây tò mò, tự hiểu được, kết trọn ý |

1. `python dub.py shorts VIDEO`: phiên âm, ghi `transcript.txt` và `words.json`.
   Có dòng `CANH BAO` là Whisper bịa câu ("subscribe cho kênh…") đè lên lời thật: cắt riêng đoạn đó phiên âm lại,
   rồi thay các từ của đoạn đó trong `words.json`. Khoảng trống vài giây không có chữ cũng phải kiểm tra.
2. Viết file kế hoạch trong `video916/TEN/` (định dạng ở đầu `pipeline/shorts.py`).
   - Lời: lấy từ `script_vi.md`; không có thì đối chiếu với phụ đề in trong video. Không chép nguyên chữ Whisper, không đổi lời.
   - Tên file các phần: `01_phan_1`… Tiêu đề hai dòng: `title: Tên bài\N{\fs50}Phần 1/5 · Tên phần`.
   - Tranh: 5–15 giây một tranh, hợp ý câu, không lặp trong cùng một phần.
   - Nhạc: bản đầy đủ ghi hai bản trở lên, cách nhau dấu phẩy.
     Video gốc đã có nhạc (có `jobs/TEN/music_list.txt`) thì bỏ dòng `music:`, nếu không hai bản nhạc chồng nhau.
3. `python dub.py shorts VIDEO --plan parts --check`: xem `check_parts.jpg`. Tiêu đề đè lên mặt hoặc khung dọc cắt mất
   nhân vật thì đổi tranh đó sang `fit`, hoặc chỉnh khoảng trượt. Làm lại đến khi ổn rồi mới dựng.
4. `python dub.py shorts VIDEO --plan parts`: dựng tất cả (video 24 phút mất khoảng 4 phút). `--only 03` chỉ dựng phần 3.
5. Kiểm tra độ dài, âm lượng (khoảng −14 LUFS) và vài khung hình. Không dùng Whisper để kết luận tiếng bị mất: so sóng âm với video gốc.
6. Báo người dùng: YouTube Shorts chỉ nhận tối đa 3 phút, phần dài hơn sẽ thành video thường.

## Kiểu dựng mặc định: toàn màn hình
Người dùng đã duyệt kiểu này làm mặc định: tranh (hoặc một phần tranh) phủ kín khung, zoom rất nhẹ, mờ chồng giữa hai cảnh.
- Khung cắt ghi sau tên tranh: `ten | tam_x tam_y be_rong` (tỷ lệ 0 đến 1; bề rộng 1 là thấy nhiều nhất).
- `python dub.py artcheck TEN` ghi `jobs/TEN/work/framing*.jpg`: xem hết, sửa khung cắt mất mặt hoặc lộ viền rồi mới dựng.
- Zoom và thời gian mờ chồng: `ZOOM`, `DISSOLVE` trong `pipeline/fullframe.py`.
- Máy sau proxy, Whisper báo lỗi 401 khi model đã tải sẵn: đặt `HF_HUB_OFFLINE=1`.

## Kiểu cũ (chỉ khi người dùng yêu cầu)
Thêm dòng `!classic` vào `jobs/TEN/art_list.txt`. Video luân phiên năm kiểu theo `STYLES` trong `pipeline/video.py`: `wall` (tranh giữa, nền mờ), `pan` (tràn khung, lướt dọc theo tranh), `detail` (cận cảnh rồi lùi ra), `split` (tranh lệch một bên), `diptych` (hai tranh cạnh nhau).
Muốn bỏ kiểu nào thì xóa khỏi `STYLES`. `SHOT_SECONDS` chỉnh độ dài mỗi cảnh.

## Những lỗi đã gặp
- Tiêu đề bị trộn font, chữ đậm nhạt lệch nhau: font thiếu chữ tiếng Việt (Georgia thiếu 92 chữ như ơ, ư, ạ, ế).
  Tiêu đề dùng Lora trong `assets/fonts/`. Đổi font khác thì phải là font có đủ chữ tiếng Việt, chép file `.ttf` tĩnh
  (không phải variable font) vào thư mục đó, rồi xem thử câu "Người khó chịu, ẩn dưới sự tốt lên, bỡ ngỡ, kỷ luật".
- `av>=16` làm `faster-whisper` 1.2.1 lỗi `metadata_errors`: giữ `av<16`.
- `transformers` tự tải và chạy kernel từ Hugging Face (lỗi thiếu `triton`): giữ `USE_HUB_KERNELS=NO`.
- Whisper hay bịa câu "Cảm ơn các bạn đã theo dõi" / "subscribe cho kênh…" ở khoảng lặng cuối file.
  Cắt riêng đoạn cuối phiên âm lại trước khi kết luận giọng đọc bị lỗi.

## Giới hạn cần nói với người dùng
- Model OmniVoice theo giấy phép CC-BY-NC: không dùng cho mục đích thương mại.
- Audio nguồn của người khác thì cần được phép trước khi đăng bản dịch.

## Cài đặt lại
`python dub.py setup` (Windows, GPU NVIDIA, CUDA 12.8, Python 3.12–3.14, cần `ffmpeg` trong PATH).
