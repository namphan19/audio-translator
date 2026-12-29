"""Dung video tu giong doc: tranh het ban quyen zoom cham + phu de tieng Viet.

python make_video.py --fetch   -> tai tranh vao video/art/
python make_video.py           -> video/source_vi.mp4 (va source/source_vi_viet.srt)
"""

import argparse
import difflib
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VIDEO = ROOT / "video"
ART_DIR = VIDEO / "art"
CLIPS = VIDEO / "clips"
AUDIO = ROOT / "source" / "source_vi.wav"
for bin_dir in (ROOT / ".venv" / "Lib" / "site-packages" / "nvidia").glob("*/bin"):
    os.environ["PATH"] = f"{bin_dir}{os.pathsep}{os.environ['PATH']}"

FPS = 30
FADE = 0.6
CUE_CHARS = 70
TITLE = "Carl Jung và Cái Bóng"
UA = {"User-Agent": "generic-art-fetcher/1.0"}

# Ten bai Wikipedia, xep theo mach noi dung. "@ten" = anh da co san trong video/art/.
ART = [
    "@wanderer", "@mask", "@narcissus", "@reason",
    "Arnolfini Portrait", "The Cardsharps", "The Fortune Teller (Caravaggio)",
    "The Cheat with the Ace of Diamonds", "The Ambassadors (Holbein)", "The Monk by the Sea",
    "The Nightmare", "The Desperate Man", "The Conjurer (painting)", "Netherlandish Proverbs",
    "The Night Watch", "Las Meninas", "The Taking of Christ (Caravaggio)",
    "The Return of the Prodigal Son (Rembrandt)", "Melencolia I", "Melancholy (Munch)",
    "The Scream", "At Eternity's Gate", "L'Absinthe", "The Card Players", "The Night Café",
    "Ophelia (painting)", "The Tower of Babel (Bruegel)",
    "The Blind Leading the Blind", "The Triumph of Death", "The Death of Socrates",
    "Oath of the Horatii", "The Third of May 1808",
    "Witches' Sabbath (The Great He-Goat)", "The Death of Marat",
    "The Fallen Angel (painting)", "The Raft of the Medusa", "The Sea of Ice",
    "Christ in the Storm on the Sea of Galilee", "Isle of the Dead (painting)",
    "Two Men Contemplating the Moon", "The Abbey in the Oakwood", "Hope (Watts)",
    "The Calling of St Matthew (Caravaggio)", "Saint Jerome Writing (Caravaggio, Rome)",
    "The Starry Night", "Wheatfield with Crows", "The Fighting Temeraire",
]


def slug(title: str) -> str:
    return title[1:] if title.startswith("@") else re.sub(r"\W+", "_", title.lower()).strip("_")


def get(url: str) -> bytes | None:
    for attempt in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
        except OSError as error:
            print("thu lai:", error, flush=True)
            time.sleep(20 * (attempt + 1))
    return None


def api(host: str, **params: str) -> dict:
    query = urllib.parse.urlencode({"action": "query", "format": "json", **params})
    raw = get(f"https://{host}/w/api.php?{query}")
    if raw is None:
        raise SystemExit(f"Khong goi duoc API {host}")
    return json.loads(raw)["query"]


def fetch() -> None:
    """Chi giu anh co giay phep Public domain / CC0 tren Wikimedia Commons."""
    ART_DIR.mkdir(parents=True, exist_ok=True)
    wanted = [t for t in ART if not t.startswith("@") and not (ART_DIR / f"{slug(t)}.jpg").exists()]
    files: dict[str, str] = {}
    for i in range(0, len(wanted), 40):
        batch = wanted[i:i + 40]
        data = api("en.wikipedia.org", titles="|".join(batch), prop="pageimages",
                   piprop="name", pilimit="50", redirects="1")
        renamed = {r["from"]: r["to"] for k in ("normalized", "redirects") for r in data.get(k, [])}
        images = {p["title"]: p.get("pageimage") for p in data["pages"].values()}
        for title in batch:
            final = title
            while final in renamed:
                final = renamed[final]
            if images.get(final):
                files[title] = images[final]
            else:
                print("khong co anh:", title)
        time.sleep(3)

    for title, name in files.items():
        data = api("commons.wikimedia.org", titles=f"File:{name}", prop="imageinfo",
                   iiprop="url|size|extmetadata", iiurlwidth="1920")
        info = next(iter(data["pages"].values())).get("imageinfo", [None])[0]
        license_name = info and info["extmetadata"].get("LicenseShortName", {}).get("value")
        if license_name not in ("Public domain", "CC0") or min(info["width"], info["height"]) < 700:
            print("bo qua:", title, license_name)
        else:
            time.sleep(4)
            image = get(info.get("thumburl") or info["url"])
            if image:
                (ART_DIR / f"{slug(title)}.jpg").write_bytes(image)
                print("da tai:", title, flush=True)
        time.sleep(4)


def ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True, cwd=VIDEO)


def script_words() -> list[str]:
    lines = (ROOT / "source" / "source_vi.md").read_text(encoding="utf-8").splitlines()
    return " ".join(s for s in lines if s.strip() and not s.startswith(("#", "*("))).split()


def norm(word: str) -> str:
    return re.sub(r"\W", "", word.lower())


def align() -> list[tuple[str, float, float]]:
    """Lay chu tu ban dich, lay moc thoi gian tu Whisper."""
    from faster_whisper import WhisperModel

    model = WhisperModel("large-v3", device="cuda", compute_type="int8_float16")
    segments, _ = model.transcribe(str(AUDIO), language="vi", word_timestamps=True,
                                   vad_filter=True, condition_on_previous_text=False)
    heard = [w for s in segments for w in s.words]
    words = script_words()
    matcher = difflib.SequenceMatcher(None, [norm(w) for w in words],
                                      [norm(w.word) for w in heard], autojunk=False)
    times: list[tuple[float, float] | None] = [None] * len(words)
    for a, b, size in matcher.get_matching_blocks():
        for k in range(size):
            times[a + k] = (heard[b + k].start, heard[b + k].end)

    # tu Whisper nghe khac ban dich: chia deu khoang trong giua hai tu khop
    result: list[tuple[str, float, float]] = []
    i = 0
    while i < len(words):
        if times[i]:
            result.append((words[i], *times[i]))
            i += 1
            continue
        j = i
        while j < len(words) and not times[j]:
            j += 1
        start = result[-1][2] if result else 0.0
        end = times[j][0] if j < len(words) else start + 0.25 * (j - i)
        step = max(end - start, 0.0) / (j - i)
        result += [(words[k], start + step * (k - i), start + step * (k - i + 1)) for k in range(i, j)]
        i = j
    return result


def split_cue(words: list[tuple[str, float, float]]) -> list[list[tuple[str, float, float]]]:
    """Chia cau dai thanh cac dong can nhau, uu tien ngat o dau cau va lien tu."""
    lengths = [len(w) + 1 for w, _, _ in words]
    total = sum(lengths)
    if total <= CUE_CHARS or len(words) < 2:
        return [words]
    linking = {"mà", "thì", "và", "vì", "nhưng", "để", "khi", "trong", "hơn", "đến", "rằng", "như"}

    def cost(i: int) -> float:
        score = abs(2 * sum(lengths[:i]) - total)
        if words[i - 1][0].endswith((",", ":", ";")):
            score -= 40
        elif words[i][0].lower() in linking:
            score -= 18
        return score

    cut = min(range(1, len(words)), key=cost)
    return split_cue(words[:cut]) + split_cue(words[cut:])


def cues(words: list[tuple[str, float, float]]) -> list[tuple[str, float, float]]:
    out, sentence = [], []
    for item in words:
        sentence.append(item)
        if item[0].rstrip('"”').endswith((".", "?", "!", "…")) or item is words[-1]:
            out += [(" ".join(w for w, _, _ in c), c[0][1], c[-1][2]) for c in split_cue(sentence)]
            sentence = []
    return out


def clock(t: float, sep: str, digits: int) -> str:
    unit = 10 ** digits
    n = round(t * unit)
    return f"{n // (3600 * unit):02}:{n // (60 * unit) % 60:02}:{n // unit % 60:02}{sep}{n % unit:0{digits}}"


def write_subtitles(items: list[tuple[str, float, float]]) -> None:
    starts = [s for _, s, _ in items[1:]] + [float("inf")]
    items = [(t, s, min(e + 0.15, nxt)) for (t, s, e), nxt in zip(items, starts)]
    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV
Style: Sub,Arial,50,&H00FFFFFF,&H00000000,&H80000000,0,1,3,1,2,200,200,60
Style: Title,Lora,96,&H00E8F0F5,&H00000000,&H80000000,0,1,3,2,8,100,100,90

[Events]
Format: Layer, Start, End, Style, Text
"""
    events = [f"Dialogue: 1,0:00:00.50,0:00:05.50,Title,{{\\fad(800,800)}}{TITLE}"]
    events += [f"Dialogue: 0,{clock(s, '.', 2)},{clock(e, '.', 2)},Sub,{t}" for t, s, e in items]
    (VIDEO / "subs.ass").write_text(head + "\n".join(events) + "\n", encoding="utf-8")
    srt = [f"{i}\n{clock(s, ',', 3)} --> {clock(e, ',', 3)}\n{t}\n" for i, (t, s, e) in enumerate(items, 1)]
    (ROOT / "source" / "source_vi_viet.srt").write_text("\n".join(srt), encoding="utf-8")


def clip(index: int, name: str, frames: int) -> str:
    """Mot canh: tranh nguyen ven, nen mo toi, zoom cham, mo vao/ra."""
    ffmpeg("-i", f"art/{name}.jpg", "-filter_complex",
           "[0]split[a][b];"
           "[a]scale=2560:1440:force_original_aspect_ratio=increase,crop=2560:1440,"
           "gblur=sigma=40,eq=brightness=-0.25:saturation=0.7[bg];"
           "[b]scale=2400:1147:force_original_aspect_ratio=decrease[fg];"
           # chua phan day cho phu de
           "[bg][fg]overlay=(W-w)/2:67+(1147-h)/2", "-frames:v", "1", "clips/still.png")
    zoom = f"1+0.08*on/{frames}" if index % 2 == 0 else f"1.08-0.08*on/{frames}"
    out = f"clips/{index:03}.mp4"
    ffmpeg("-i", "clips/still.png", "-vf",
           f"zoompan=z='{zoom}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={frames}:s=1920x1080:fps={FPS},"
           f"fade=t=in:d={FADE},fade=t=out:st={frames / FPS - FADE:.3f}:d={FADE},format=yuv420p",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", out)
    return out


def render() -> None:
    from_disk = [slug(t) for t in ART if (ART_DIR / f"{slug(t)}.jpg").exists()]
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                            "csv=p=0", str(AUDIO)], check=True, capture_output=True, text=True)
    duration = float(probe.stdout)
    total_frames = round(duration * FPS)
    CLIPS.mkdir(exist_ok=True)

    write_subtitles(cues(align()))
    print(f"phu de xong; {len(from_disk)} tranh", flush=True)

    names = []
    for i, name in enumerate(from_disk):
        frames = total_frames * (i + 1) // len(from_disk) - total_frames * i // len(from_disk)
        names.append(clip(i, name, frames))
        print(f"canh {i + 1}/{len(from_disk)}", flush=True)
    (VIDEO / "clips.txt").write_text("".join(f"file '{n}'\n" for n in names), encoding="utf-8")

    ffmpeg("-f", "concat", "-safe", "0", "-i", "clips.txt", "-i", str(AUDIO),
           "-vf", "subtitles=subs.ass:fontsdir=../assets/fonts", "-map", "0:v", "-map", "1:a", "-t", f"{duration:.2f}",
           "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "source_vi.mp4")
    print(f"done: video/source_vi.mp4 {duration:.0f}s")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch", action="store_true")
    if parser.parse_args().fetch:
        fetch()
    else:
        render()


if __name__ == "__main__":
    main()
