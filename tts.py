"""Doc source_vi.md bang giong mau voice/ref.wav (OmniVoice).

python tts.py --preview   -> preview.wav (doan mo dau)
python tts.py             -> source_vi.wav (ca bai)
"""

import argparse
import os
import re
import sys
from pathlib import Path

# khong cho transformers tu tai va chay kernel tu Hugging Face Hub
os.environ["USE_HUB_KERNELS"] = "NO"

import numpy as np
import soundfile as sf
import torch
from omnivoice import OmniVoice

ROOT = Path(__file__).resolve().parent
REF_TEXT = (
    "Không có con đường nào đi đến sự sáng tỏ mà không băng qua bóng tối. "
    "Không có sự chữa lành nào đến từ né tránh."
)
MAX_CHARS = 220
SENTENCE_GAP = 0.25  # giay
PARAGRAPH_GAP = 0.7


def load_paragraphs(path: Path) -> list[str]:
    """Bo tieu de markdown va ghi chu cua ban dich."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [s.strip() for s in lines if s.strip() and not s.startswith(("#", "*("))]


def chunk(paragraph: str) -> list[str]:
    """Gop cac cau lien nhau thanh doan toi da MAX_CHARS ky tu."""
    chunks: list[str] = []
    for sentence in re.split(r'(?<=[.!?…])["”]?\s+', paragraph):
        if chunks and len(chunks[-1]) + len(sentence) < MAX_CHARS:
            chunks[-1] += " " + sentence
        else:
            chunks.append(sentence)
    return chunks


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()

    paragraphs = load_paragraphs(ROOT / "source" / "source_vi.md")
    if args.preview:
        paragraphs = paragraphs[:1]
    out = ROOT / "source" / ("preview.wav" if args.preview else "source_vi.wav")

    torch.manual_seed(42)
    model = OmniVoice.from_pretrained(
        "k2-fsa/OmniVoice", device_map="cuda:0", dtype=torch.float16
    )
    prompt = model.create_voice_clone_prompt(
        ref_audio=str(ROOT / "voice" / "ref.wav"), ref_text=REF_TEXT
    )
    rate = model.sampling_rate

    pieces: list[np.ndarray] = []
    for p, paragraph in enumerate(paragraphs, 1):
        for text in chunk(paragraph):
            audio = model.generate(text=text, language="vi", voice_clone_prompt=prompt)[0]
            pieces += [audio, np.zeros(int(rate * SENTENCE_GAP), dtype=audio.dtype)]
        pieces.append(np.zeros(int(rate * (PARAGRAPH_GAP - SENTENCE_GAP)), dtype=np.float32))
        print(f"{p}/{len(paragraphs)}", flush=True)

    result = np.concatenate(pieces)
    sf.write(out, result, rate)
    print(f"done: {out.name} {len(result) / rate:.0f}s")


if __name__ == "__main__":
    main()
