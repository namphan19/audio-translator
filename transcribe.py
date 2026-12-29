"""Phien am source.mp3 ra source.txt (co moc thoi gian) va source.srt."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# DLL CUDA cai qua pip (nvidia-cublas-cu12, nvidia-cudnn-cu12)
for bin_dir in (ROOT / ".venv" / "Lib" / "site-packages" / "nvidia").glob("*/bin"):
    os.environ["PATH"] = f"{bin_dir}{os.pathsep}{os.environ['PATH']}"

from faster_whisper import WhisperModel


def stamp(seconds: float, sep: str = ",") -> str:
    ms = round(seconds * 1000)
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02}{sep}{ms:03}"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    audio = ROOT / "source" / "source.mp3"
    model = WhisperModel("large-v3", device="cuda", compute_type="int8_float16")
    segments, info = model.transcribe(
        str(audio),
        beam_size=5,
        vad_filter=True,
        condition_on_previous_text=False,
    )
    print(f"language={info.language} p={info.language_probability:.2f}", flush=True)

    txt, srt = [], []
    for i, seg in enumerate(segments, 1):
        text = seg.text.strip()
        txt.append(f"[{stamp(seg.start, '.')[:8]}] {text}")
        srt.append(f"{i}\n{stamp(seg.start)} --> {stamp(seg.end)}\n{text}\n")
        if i % 50 == 0:
            print(f"{seg.end / info.duration:.0%}", flush=True)

    audio.with_suffix(".txt").write_text("\n".join(txt) + "\n", encoding="utf-8")
    audio.with_suffix(".srt").write_text("\n".join(srt), encoding="utf-8")
    print(f"done: {len(txt)} segments")


if __name__ == "__main__":
    main()
