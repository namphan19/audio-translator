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

## Thư mục
| Đường dẫn | Nội dung |
|---|---|
| `dub.py`, `pipeline/` | Chương trình |
| `assets/` | Thư viện tranh hết bản quyền dùng chung |
| `jobs/<tên>/` | Đầu vào và kết quả của từng bài |
| `.venv`, `.venv-tts` | Môi trường Python (không di chuyển được, chuyển máy thì chạy `python dub.py setup`) |

`transcribe.py`, `tts.py`, `make_video.py`, `source/`, `video/` thuộc bài đầu tiên (Carl Jung).

## Lưu ý
Model giọng đọc theo giấy phép CC-BY-NC (phi thương mại).
