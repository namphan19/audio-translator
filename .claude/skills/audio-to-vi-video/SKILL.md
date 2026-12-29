---
name: audio-to-vi-video
description: Biến audio tiếng Anh thành video tiếng Việt (phiên âm, dịch, đọc bằng giọng mẫu, dựng tranh + phụ đề). Dùng khi người dùng muốn làm video tiếng Việt, lồng tiếng Việt, hoặc chạy lại một bước của quy trình này.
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

`python dub.py status TEN` cho biết đã xong bước nào. Bước 2, 6, 8 chạy lâu: chạy nền.
GPU 6 GB: không chạy hai bước dùng GPU cùng lúc.

## Quy tắc dịch (bước 3)
- Đọc hết transcript trước khi dịch.
- Văn xuôi tự nhiên, chia đoạn. Dòng đầu là `# Tiêu đề` (hiện ở đầu video).
- Viết số và từ viết tắt theo cách đọc thành tiếng.
- Audio lặp lại nguyên đoạn thì dịch một lần, ghi chú bằng một dòng bắt đầu `*(` (không được đọc), và báo người dùng.
- Thuật ngữ Jung: "shadow" = "Cái Bóng".

## Sửa lỗi giọng đọc
- Tên riêng đọc sai: thêm vào `jobs/TEN/pronounce.txt`, mỗi dòng `Jung=Giung`. Văn bản và phụ đề giữ nguyên.
- Sửa câu trong `script_vi.md` rồi chạy lại `tts`: chỉ đoạn thay đổi được đọc lại (cache ở `work/tts/`).
- Đoạn đọc lỗi mà chữ không đổi: đổi nhẹ câu đó.

## Chọn tranh theo nội dung (bước 6b, làm cho mọi bài)
1. Đọc `script_vi.md`, chia theo ý thành các đoạn dài khoảng một đến ba phút.
2. Mỗi đoạn ghi một dòng `= <vài chữ đầu đoạn, chép đúng từ bản dịch>`, bên dưới là tên tranh theo thứ tự.
   Chọn tranh theo hình ảnh hoặc ý của đoạn đó. Mỗi cảnh khoảng 25–35 giây; `diptych` dùng hai tranh một cảnh.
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

## Kiểu cảnh
Video luân phiên năm kiểu theo `STYLES` trong `pipeline/video.py`: `wall` (tranh giữa, nền mờ), `pan` (tràn khung, lướt dọc theo tranh), `detail` (cận cảnh rồi lùi ra), `split` (tranh lệch một bên), `diptych` (hai tranh cạnh nhau).
Muốn bỏ kiểu nào thì xóa khỏi `STYLES`. `SHOT_SECONDS` chỉnh độ dài mỗi cảnh.

## Những lỗi đã gặp
- `av>=16` làm `faster-whisper` 1.2.1 lỗi `metadata_errors`: giữ `av<16`.
- `transformers` tự tải và chạy kernel từ Hugging Face (lỗi thiếu `triton`): giữ `USE_HUB_KERNELS=NO`.
- Whisper hay bịa câu "Cảm ơn các bạn đã theo dõi" / "subscribe cho kênh…" ở khoảng lặng cuối file.
  Cắt riêng đoạn cuối phiên âm lại trước khi kết luận giọng đọc bị lỗi.

## Giới hạn cần nói với người dùng
- Model OmniVoice theo giấy phép CC-BY-NC: không dùng cho mục đích thương mại.
- Audio nguồn của người khác thì cần được phép trước khi đăng bản dịch.

## Cài đặt lại
`python dub.py setup` (Windows, GPU NVIDIA, CUDA 12.8, Python 3.12, cần `ffmpeg` trong PATH).
