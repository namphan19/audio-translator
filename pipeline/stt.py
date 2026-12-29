"""Phien am (Whisper large-v3): `transcribe JOB` hoac `ref JOB [--start S --end E]`."""

import argparse
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for bin_dir in (ROOT / ".venv" / "Lib" / "site-packages" / "nvidia").glob("*/bin"):
    os.environ["PATH"] = f"{bin_dir}{os.pathsep}{os.environ['PATH']}"

from faster_whisper import WhisperModel

END_MARKS = (".", "?", "!", "…")


def whisper() -> WhisperModel:
    return WhisperModel("large-v3", device="cuda", compute_type="int8_float16")


def find(job: Path, stem: str) -> Path:
    matches = sorted(p for p in job.glob(f"{stem}.*") if p.suffix != ".txt")
    if not matches:
        raise SystemExit(f"Khong thay {stem}.* trong {job}")
    return matches[0]


def stamp(seconds: float, sep: str = ",") -> str:
    ms = round(seconds * 1000)
    return f"{ms // 3_600_000:02}:{ms // 60_000 % 60:02}:{ms // 1000 % 60:02}{sep}{ms % 1000:03}"


def transcribe(job: Path) -> None:
    segments, info = whisper().transcribe(str(find(job, "input")), beam_size=5, vad_filter=True,
                                          condition_on_previous_text=False)
    print(f"ngon ngu={info.language} ({info.language_probability:.2f})", flush=True)
    txt, srt = [], []
    for i, seg in enumerate(segments, 1):
        text = seg.text.strip()
        txt.append(f"[{stamp(seg.start, '.')[:8]}] {text}")
        srt.append(f"{i}\n{stamp(seg.start)} --> {stamp(seg.end)}\n{text}\n")
        if i % 50 == 0:
            print(f"{seg.end / info.duration:.0%}", flush=True)
    (job / "transcript.txt").write_text("\n".join(txt) + "\n", encoding="utf-8")
    (job / "transcript.srt").write_text("\n".join(srt), encoding="utf-8")
    print(f"xong: {len(txt)} doan")


def pick_span(words: list) -> tuple[float, float] | None:
    """Doan 5-10 giay, bat dau va ket thuc tron cau."""
    starts = [0] + [i + 1 for i, w in enumerate(words[:-1]) if w.word.strip().endswith(END_MARKS)]
    for i in starts:
        for w in words[i:]:
            length = w.end - words[i].start
            if length > 10:
                break
            if length >= 5 and w.word.strip().endswith(END_MARKS):
                return words[i].start, w.end
    return None


def ref(job: Path, start: float | None, end: float | None) -> None:
    voice, model = find(job, "voice"), whisper()
    if start is None or end is None:
        segments, _ = model.transcribe(str(voice), word_timestamps=True, condition_on_previous_text=False)
        span = pick_span([w for s in segments for w in s.words])
        if not span:
            raise SystemExit("Khong tu chon duoc doan mau. Dung --start va --end.")
        start, end = max(span[0] - 0.15, 0), span[1] + 0.2
    out = job / "ref.wav"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", str(start), "-to", str(end),
                    "-i", str(voice), "-ac", "1", "-ar", "24000", str(out)], check=True)
    segments, _ = model.transcribe(str(out), condition_on_previous_text=False)
    text = " ".join(s.text.strip() for s in segments)
    (job / "ref.txt").write_text(text + "\n", encoding="utf-8")
    print(f"ref.wav {start:.2f}-{end:.2f}s\nref.txt (kiem tra dung tung chu): {text}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["transcribe", "ref"])
    parser.add_argument("job", type=Path)
    parser.add_argument("--start", type=float)
    parser.add_argument("--end", type=float)
    args = parser.parse_args()
    if args.mode == "transcribe":
        transcribe(args.job)
    else:
        ref(args.job, args.start, args.end)


if __name__ == "__main__":
    main()
