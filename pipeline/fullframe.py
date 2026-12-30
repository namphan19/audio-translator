"""Canh toan man hinh: tranh (hoac mot phan tranh) phu kin khung, zoom rat nhe, mo chong giua hai canh.

Moi canh la (anh, (cx, cy, w), so_khung). cx, cy: tam vung cat theo ty le anh (0..1);
w: be rong vung cat so voi khung 16:9 rong nhat lot trong anh (1 = thay nhieu nhat).
"""

import subprocess
from pathlib import Path

import cv2
import numpy as np

W, H = 1920, 1080
ZOOM = 0.06      # zoom toi da 6% trong ca canh
DISSOLVE = 1.2   # giay mo chong giua hai canh
EDGE = 0.012     # bo mep anh (vien trang, vien den cua ban chup)


class Shot:
    def __init__(self, image: Path, crop: tuple[float, float, float], zoom_in: bool):
        source = cv2.imdecode(np.fromfile(image, np.uint8), cv2.IMREAD_COLOR)
        if source is None:
            raise SystemExit(f"Khong doc duoc anh {image}")
        dy, dx = int(source.shape[0] * EDGE), int(source.shape[1] * EDGE)
        source = source[dy:source.shape[0] - dy, dx:source.shape[1] - dx]
        height, width = source.shape[:2]
        cx, cy, share = crop
        rect = min(width, height * W / H) * share
        shrink = min(W * (1 + ZOOM) / rect, 1.0)  # thu truoc anh lon de khong rang cua
        if shrink < 1:
            source = cv2.resize(source, None, fx=shrink, fy=shrink, interpolation=cv2.INTER_AREA)
            height, width = source.shape[:2]
            rect = min(width, height * W / H) * share
        self.source, self.rect, self.zoom_in = source, rect, zoom_in
        self.cx = min(max(cx * width, rect / 2), width - rect / 2)
        self.cy = min(max(cy * height, rect * H / W / 2), height - rect * H / W / 2)

    def frame(self, progress: float) -> np.ndarray:
        """Vi tri cat tinh den phan pixel nen chuyen dong khong bi giat."""
        amount = progress if self.zoom_in else 1 - progress
        rect = self.rect / (1 + ZOOM * amount)
        step = rect / W
        matrix = np.float32([[step, 0, self.cx - rect / 2 + 0.5 * step - 0.5],
                             [0, step, self.cy - rect * H / W / 2 + 0.5 * step - 0.5]])
        return cv2.warpAffine(self.source, matrix, (W, H), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
                              borderMode=cv2.BORDER_REPLICATE)


def frames(shots: list, fps: int, total: int):
    """Sinh tung khung hinh. Mo chong dat ngay giua ranh gioi hai canh."""
    cuts = [0]
    for _, _, length in shots:
        cuts.append(cuts[-1] + length)
    half = round(DISSOLVE * fps / 2)
    fade = fps
    loaded: dict[int, Shot] = {}

    def view(i: int, n: int) -> np.ndarray:
        if i not in loaded:
            loaded[i] = Shot(shots[i][0], shots[i][1], i % 2 == 0)
        begin = cuts[i] - (half if i else 0)
        end = cuts[i + 1] + (half if i < len(shots) - 1 else 0)
        return loaded[i].frame(min(max((n - begin) / max(end - begin - 1, 1), 0.0), 1.0))

    i = 0
    for n in range(min(total, cuts[-1])):
        while n >= cuts[i + 1]:
            i += 1
        for old in [k for k in loaded if k < i - 1]:
            del loaded[old]
        if i and n < cuts[i] + half:
            first, second, edge = i - 1, i, cuts[i]
        elif i < len(shots) - 1 and n >= cuts[i + 1] - half:
            first, second, edge = i, i + 1, cuts[i + 1]
        else:
            first, second, edge = i, None, 0
        image = view(first, n)
        if second is not None:
            t = (n - (edge - half)) / (2 * half)
            mix = t * t * (3 - 2 * t)  # ty trong cua canh sau
            image = cv2.addWeighted(image, 1 - mix, view(second, n), mix, 0)
        level = min(1.0, n / fade, (cuts[-1] - 1 - n) / fade)
        if level < 1:
            image = cv2.convertScaleAbs(image, alpha=level)
        yield image


def render(cwd: Path, shots: list, fps: int, total: int, audio: Path, subtitles: str,
           encoder: tuple, out: Path) -> None:
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
               "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
               "-i", str(audio), "-vf", f"{subtitles},format=yuv420p", "-map", "0:v", "-map", "1:a",
               "-t", f"{total / fps:.3f}", *encoder, "-c:a", "aac", "-b:a", "192k",
               "-movflags", "+faststart", str(out)]
    process = subprocess.Popen(command, cwd=cwd, stdin=subprocess.PIPE)
    try:
        for n, image in enumerate(frames(shots, fps, total)):
            process.stdin.write(image.tobytes())
            if n % (fps * 60) == 0:
                print(f"{n / total:.0%}", flush=True)
    finally:
        process.stdin.close()
        process.wait()
    if process.returncode:
        raise SystemExit(process.returncode)


def sheet(shots: list, labels: list[str], out: Path) -> None:
    """Anh tong hop khung hinh dau tien cua moi canh de duyet bo cuc."""
    for page in range(0, len(shots), 16):
        canvas = np.full((300 * 4, 480 * 4, 3), 30, np.uint8)
        for i, (image, crop, _) in enumerate(shots[page:page + 16]):
            x, y = (i % 4) * 480, (i // 4) * 300
            canvas[y:y + 270, x:x + 480] = cv2.resize(Shot(image, crop, True).frame(0), (480, 270),
                                                      interpolation=cv2.INTER_AREA)
            cv2.putText(canvas, labels[page + i][:52], (x + 4, y + 290), 0, 0.5, (0, 255, 255), 1)
        cv2.imencode(".jpg", canvas)[1].tofile(out.with_name(f"{out.stem}{page // 16}.jpg"))
