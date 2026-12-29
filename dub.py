"""Audio tieng Anh -> video tieng Viet. Chay: python dub.py <lenh> [ten_bai] [tuy chon]

  setup                               tao .venv va .venv-tts (chi can mot lan)
  new TEN --audio A.mp3 --voice V.mp3  tao jobs/TEN/
  stt TEN                             transcript.txt + transcript.srt
  (dich transcript thanh jobs/TEN/script_vi.md)
  ref TEN [--start S --end E]         cat giong mau -> ref.wav + ref.txt
  tts TEN [--preview]                 preview.wav hoac narration.wav
  art                                 tai them tranh theo assets/art_list.txt
  artcheck TEN                        kiem tra tranh theo doan, do dai moi canh
  video TEN [--preview]               preview.mp4 hoac video.mp4
  shorts VIDEO [--plan parts] [--check] [--only 01]
                                      short doc 9:16 vao video916/ (xem pipeline/shorts.py)
  status TEN                          xem da xong buoc nao
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENVS = {"stt": ".venv", "tts": ".venv-tts"}


def python_of(venv: str) -> str:
    path = ROOT / venv / "Scripts" / "python.exe"
    if not path.exists():
        raise SystemExit(f"Chua co {venv}. Chay: python dub.py setup")
    return str(path)


def run(venv: str, script: str, *args: str) -> None:
    code = subprocess.run([python_of(venv), "-X", "utf8", "-W", "ignore",
                           str(ROOT / "pipeline" / script), *args]).returncode
    if code:
        raise SystemExit(code)


def setup() -> None:
    for name, venv in VENVS.items():
        if not (ROOT / venv).exists():
            subprocess.run([sys.executable, "-m", "venv", str(ROOT / venv)], check=True)
        subprocess.run([python_of(venv), "-m", "pip", "install", "-r",
                        str(ROOT / "pipeline" / f"requirements-{name}.txt"),
                        "--extra-index-url", "https://download.pytorch.org/whl/cu128"], check=True)


def new(job: Path, audio: str, voice: str) -> None:
    job.mkdir(parents=True, exist_ok=True)
    for source, stem in ((Path(audio), "input"), (Path(voice), "voice")):
        target = job / (stem + source.suffix.lower())
        if target.exists():
            raise SystemExit(f"Da co {target}, khong ghi de")
        shutil.copy2(source, target)
    print(f"Da tao {job}")


def status(job: Path) -> None:
    for name in ("transcript.txt", "script_vi.md", "ref.wav", "preview.wav",
                 "narration.wav", "preview.mp4", "video.mp4"):
        print("x" if (job / name).exists() else " ", name)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["setup", "new", "stt", "ref", "tts", "art", "artcheck", "video", "shorts", "status"])
    parser.add_argument("name", nargs="?")
    parser.add_argument("--audio")
    parser.add_argument("--voice")
    parser.add_argument("--start", type=float)
    parser.add_argument("--end", type=float)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--only", default="", help="shorts: chi dung short co ten bat dau bang chuoi nay")
    parser.add_argument("--plan", default="shorts", help="shorts: ten file ke hoach .md trong video916/TEN/")
    parser.add_argument("--check", action="store_true", help="shorts: xem truoc khung hinh, khong dung video")
    args = parser.parse_args()

    if args.command == "setup":
        return setup()
    if args.command == "art":
        return run(".venv", "video.py", "--fetch")
    if not args.name:
        parser.error("thieu ten bai")
    if args.command == "shorts":
        return run(".venv", "shorts.py", args.name, "--only", args.only, "--plan", args.plan,
                   *(["--check"] if args.check else []))
    job = ROOT / "jobs" / args.name
    if args.command == "new":
        if not (args.audio and args.voice):
            parser.error("new can --audio va --voice")
        return new(job, args.audio, args.voice)
    if not job.is_dir():
        parser.error(f"khong co {job}")

    flags = ["--preview"] if args.preview else []
    if args.command == "status":
        status(job)
    elif args.command == "stt":
        run(".venv", "stt.py", "transcribe", str(job))
    elif args.command == "ref":
        span = []
        if args.start is not None and args.end is not None:
            span = ["--start", str(args.start), "--end", str(args.end)]
        run(".venv", "stt.py", "ref", str(job), *span)
    elif args.command == "artcheck":
        run(".venv", "video.py", str(job), "--check")
    elif args.command == "tts":
        run(".venv-tts", "tts.py", str(job), *flags)
    else:
        run(".venv", "video.py", str(job), *flags)


if __name__ == "__main__":
    main()
