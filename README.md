# Audio tiếng Anh → video tiếng Việt

## Cách dùng nhanh
Mở Claude Code trong thư mục này và nói, ví dụ:

> Làm video tiếng Việt từ `D:\bai_moi.mp3`, dùng giọng `voice\voice.mp3`.

Claude sẽ dùng skill `audio-to-vi-video`, dừng lại cho bạn duyệt giọng đọc thử và video thử.

## Tự chạy bằng tay
```
python dub.py new bai2 --audio D:\bai_moi.mp3 --voice voice\voice.mp3
python dub.py stt bai2
# dịch jobs\bai2\transcript.txt thành jobs\bai2\script_vi.md (cần Claude hoặc người dịch)
python dub.py ref bai2
python dub.py tts bai2 --preview
python dub.py tts bai2
python dub.py video bai2 --preview
python dub.py video bai2
```

## Video dọc cho mạng xã hội
Nói với Claude, ví dụ: *"Làm video dọc từ `video169\shadow.mp4`, chia phần 5 phút giữ trọn nội dung"* hoặc *"cắt short từ video này"*.

```
python dub.py shorts video169\shadow.mp4                        # lần đầu: phiên âm
# viết video916\shadow\parts.md (chia phần) hoặc shorts.md (short chọn lọc)
python dub.py shorts video169\shadow.mp4 --plan parts --check   # xem trước khung hình: check_parts.jpg
python dub.py shorts video169\shadow.mp4 --plan parts           # dựng tất cả các phần
python dub.py shorts video169\shadow.mp4 --plan parts --only 03 # chỉ phần 3
```
Bỏ `--plan parts` thì dùng `shorts.md`.

## Thư mục
| Đường dẫn | Nội dung |
|---|---|
| `dub.py`, `pipeline/` | Chương trình |
| `assets/` | Thư viện tranh hết bản quyền dùng chung |
| `jobs/<tên>/` | Đầu vào và kết quả của từng bài |
| `video169/`, `video916/<tên>/` | Video ngang đầu vào, short dọc đầu ra |
| `.venv`, `.venv-tts` | Môi trường Python (không di chuyển được, chuyển máy thì chạy `python dub.py setup`) |

`transcribe.py`, `tts.py`, `make_video.py`, `source/`, `video/` thuộc bài đầu tiên (Carl Jung).

## Lưu ý
Model giọng đọc theo giấy phép CC-BY-NC (phi thương mại).
