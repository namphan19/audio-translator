"""Doc script_vi.md bang giong mau (OmniVoice). Luu tung doan de sua khong phai doc lai ca bai.

Tuy chon: JOB/pronounce.txt, moi dong `chu_viet=cach_doc`.
"""

import argparse
import hashlib
import os
import re
from pathlib import Path

# khong cho transformers tu tai va chay kernel tu Hugging Face Hub
os.environ["USE_HUB_KERNELS"] = "NO"

import numpy as np
import soundfile as sf
import torch
from omnivoice import OmniVoice

MAX_CHARS = 220
SENTENCE_GAP = 0.25  # giay
PARAGRAPH_GAP = 0.7


def load_paragraphs(job: Path) -> list[str]:
    lines = (job / "script_vi.md").read_text(encoding="utf-8").splitlines()
    return [s.strip() for s in lines if s.strip() and not s.startswith(("#", "*("))]


def respell(text: str, job: Path) -> str:
    table = job / "pronounce.txt"
    if table.exists():
        for line in table.read_text(encoding="utf-8").splitlines():
            if "=" in line:
                written, spoken = line.split("=", 1)
                text = re.sub(rf"\b{re.escape(written.strip())}\b", spoken.strip(), text)
    return text


def chunk(paragraph: str) -> list[str]:
    chunks: list[str] = []
    for sentence in re.split(r'(?<=[.!?…])["”]?\s+', paragraph):
        if chunks and len(chunks[-1]) + len(sentence) < MAX_CHARS:
            chunks[-1] += " " + sentence
        else:
            chunks.append(sentence)
    return chunks


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("job", type=Path)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    job = args.job

    paragraphs = load_paragraphs(job)[: 1 if args.preview else None]
    ref_text = (job / "ref.txt").read_text(encoding="utf-8").strip()
    voice_id = hashlib.sha1((job / "ref.wav").read_bytes() + ref_text.encode()).digest()
    cache = job / "work" / "tts"
    cache.mkdir(parents=True, exist_ok=True)

    torch.manual_seed(42)
    model = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map="cuda:0", dtype=torch.float16)
    prompt = model.create_voice_clone_prompt(ref_audio=str(job / "ref.wav"), ref_text=ref_text)
    rate = model.sampling_rate

    def speak(text: str) -> np.ndarray:
        path = cache / f"{hashlib.sha1(voice_id + text.encode()).hexdigest()}.wav"
        if not path.exists():
            audio = model.generate(text=text, language="vi", voice_clone_prompt=prompt)[0]
            sf.write(path, audio, rate)
        return sf.read(path, dtype="float32")[0]

    pieces: list[np.ndarray] = []
    for number, paragraph in enumerate(paragraphs, 1):
        for text in chunk(respell(paragraph, job)):
            pieces += [speak(text), np.zeros(int(rate * SENTENCE_GAP), dtype=np.float32)]
        pieces.append(np.zeros(int(rate * (PARAGRAPH_GAP - SENTENCE_GAP)), dtype=np.float32))
        print(f"{number}/{len(paragraphs)}", flush=True)

    out = job / ("preview.wav" if args.preview else "narration.wav")
    result = np.concatenate(pieces)
    sf.write(out, result, rate)
    print(f"xong: {out} ({len(result) / rate:.0f}s)")


if __name__ == "__main__":
    main()
