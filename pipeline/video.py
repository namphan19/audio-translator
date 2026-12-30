"""Dung video: tranh het ban quyen voi nhieu kieu canh + phu de tieng Viet.

`video.py JOB [--preview | --check]` hoac `video.py --fetch` (tai tranh theo assets/art_list.txt).
Ten rieng cua tung bai: JOB/art_list.txt (neu co) thay cho assets/art_list.txt.
Trong JOB/art_list.txt, dong "= <may chu dau doan>" gan cac tranh ben duoi vao doan loi doc do.
Mac dinh: moi tranh phu kin man hinh, moi dong mot canh (xem fullframe.py), chon vung cat bang "ten | cx cy w".
Dong "!classic" trong art_list.txt: dung kieu cu (wall, pan, detail, split, diptych).
Nhac nen (tuy chon): JOB/music_list.txt, moi dong mot ten file trong assets/music/, phat theo thu tu.
"""

import argparse
import difflib
import json
import os
import re
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ART_DIR = ROOT / "assets" / "art"
ART_LIST = ROOT / "assets" / "art_list.txt"
MUSIC_DIR = ROOT / "assets" / "music"
FONT_DIR = ROOT / "assets" / "fonts"  # font kem theo du an; Georgia cua Windows thieu 92 chu tieng Viet
for bin_dir in (ROOT / ".venv" / "Lib" / "site-packages" / "nvidia").glob("*/bin"):
    os.environ["PATH"] = f"{bin_dir}{os.pathsep}{os.environ['PATH']}"

FPS = 30
# nen bang GPU; them muc chat luong ngay sau (so nho = dep hon, file to hon). cq 24 ngang x264 crf 20
ENCODER = ("-c:v", "h264_nvenc", "-preset", "p6", "-rc", "vbr", "-b:v", "0", "-cq")
FADE = 0.6
SHOT_SECONDS = 25  # kieu cu
FULL_SECONDS = 14  # toan man hinh, khi danh sach khong chia doan
STYLES = ("wall", "pan", "detail", "split", "diptych")  # luan phien theo thu tu nay
PREVIEW_SECONDS = 60
CUE_CHARS = 70
MUSIC_DB = -23  # so voi moc -20 LUFS cua tung ban nhac; tang so (vd -13) de nhac to hon
CROSSFADE = 4
MUSIC_TAIL = 5  # nhac keo dai them sau khi het loi doc
UA = {"User-Agent": "generic-art-fetcher/1.0"}
ASS_HEAD = """[Script Info]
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


def slug(title: str) -> str:
    return title[1:] if title.startswith("@") else re.sub(r"\W+", "_", title.lower()).strip("_")


def titles(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [s.strip() for s in lines if s.strip() and not s.startswith("#")]


def get(url: str) -> bytes | None:
    for attempt in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
        except OSError as error:
            print("thu lai:", error, flush=True)
            time.sleep(20 * (attempt + 1))
    return None


def api(host: str, **params: str) -> dict:
    raw = get(f"https://{host}/w/api.php?" + urllib.parse.urlencode({"action": "query", "format": "json", **params}))
    if raw is None:
        raise SystemExit(f"Khong goi duoc API {host}")
    return json.loads(raw)["query"]


def fetch() -> None:
    """Chi giu anh Public domain / CC0 tren Wikimedia Commons. Goi cham de khong bi chan."""
    ART_DIR.mkdir(parents=True, exist_ok=True)
    for title in titles(ART_LIST):
        target = ART_DIR / f"{slug(title)}.jpg"
        if title.startswith("@") or target.exists():
            continue
        page = next(iter(api("en.wikipedia.org", titles=title, prop="pageimages", piprop="name",
                             redirects="1")["pages"].values()))
        time.sleep(3)
        if "pageimage" not in page:
            print("khong co anh:", title)
            continue
        data = api("commons.wikimedia.org", titles=f"File:{page['pageimage']}", prop="imageinfo",
                   iiprop="url|size|extmetadata", iiurlwidth="1920")
        info = next(iter(data["pages"].values())).get("imageinfo", [None])[0]
        lic = info and info["extmetadata"].get("LicenseShortName", {}).get("value")
        time.sleep(4)
        if lic not in ("Public domain", "CC0") or min(info["width"], info["height"]) < 700:
            print("bo qua:", title, lic)
            continue
        image = get(info.get("thumburl") or info["url"])
        if image:
            target.write_bytes(image)
            print("da tai:", title, "(xem lai anh truoc khi dung)", flush=True)
        time.sleep(4)


def ffmpeg(cwd: Path, *args: str) -> None:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True, cwd=cwd)


def burn(work: Path, name: str = "subs.ass") -> str:
    """Bo loc in phu de, dung font trong assets/fonts. Duong dan tuong doi de khoi vuong dau hai cham cua o dia."""
    return f"subtitles={name}:fontsdir={Path(os.path.relpath(FONT_DIR, work)).as_posix()}"


def norm(word: str) -> str:
    return re.sub(r"\W", "", word.lower())


def align(audio: Path, words: list[str]) -> list[tuple[str, float, float]]:
    """Chu lay tu ban dich, moc thoi gian lay tu Whisper."""
    from faster_whisper import WhisperModel

    model = WhisperModel("large-v3", device="cuda", compute_type="int8_float16")
    segments, _ = model.transcribe(str(audio), language="vi", word_timestamps=True,
                                   vad_filter=True, condition_on_previous_text=False)
    return fit_times(words, [w for s in segments for w in s.words])[0]


def fit_times(words: list[str], heard: list) -> tuple[list[tuple[str, float, float]], list[bool]]:
    """Gan moc thoi gian cua tu nghe duoc cho chu dung; tu khong khop thi chia deu khoang trong."""
    matcher = difflib.SequenceMatcher(None, [norm(w) for w in words],
                                      [norm(w.word) for w in heard], autojunk=False)
    times: list[tuple[float, float] | None] = [None] * len(words)
    for a, b, size in matcher.get_matching_blocks():
        for k in range(size):
            times[a + k] = (heard[b + k].start, heard[b + k].end)

    result: list[tuple[str, float, float]] = []
    i = 0
    while i < len(words):
        if times[i]:
            result.append((words[i], *times[i]))
            i += 1
            continue
        j = i  # chia deu khoang trong giua hai tu khop
        while j < len(words) and not times[j]:
            j += 1
        start = result[-1][2] if result else 0.0
        end = times[j][0] if j < len(words) else start + 0.25 * (j - i)
        step = max(end - start, 0.0) / (j - i)
        result += [(words[k], start + step * (k - i), start + step * (k - i + 1)) for k in range(i, j)]
        i = j
    return result, [t is not None for t in times]


def split_cue(words: list) -> list[list]:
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


def cues(words: list) -> list[tuple[str, float, float]]:
    out, sentence = [], []
    for item in words:
        sentence.append(item)
        if item[0].rstrip('"”').endswith((".", "?", "!", "…")) or item is words[-1]:
            out += [(" ".join(w for w, _, _ in c), c[0][1], c[-1][2]) for c in split_cue(sentence)]
            sentence = []
    starts = [s for _, s, _ in out[1:]] + [float("inf")]
    return [(t, s, min(e + 0.15, nxt)) for (t, s, e), nxt in zip(out, starts)]


def clock(t: float, sep: str, digits: int) -> str:
    unit = 10 ** digits
    n = round(t * unit)
    return f"{n // (3600 * unit):02}:{n // (60 * unit) % 60:02}:{n // unit % 60:02}{sep}{n % unit:0{digits}}"


def write_subtitles(work: Path, job: Path, items: list, title: str, preview: bool) -> None:
    events = [f"Dialogue: 1,0:00:00.50,0:00:05.50,Title,{{\\fad(800,800)}}{title}"] if title else []
    events += [f"Dialogue: 0,{clock(s, '.', 2)},{clock(e, '.', 2)},Sub,{t}" for t, s, e in items]
    (work / "subs.ass").write_text(ASS_HEAD + "\n".join(events) + "\n", encoding="utf-8")
    if not preview:
        srt = [f"{i}\n{clock(s, ',', 3)} --> {clock(e, ',', 3)}\n{t}\n" for i, (t, s, e) in enumerate(items, 1)]
        (job / "subtitles_vi.srt").write_text("\n".join(srt), encoding="utf-8")


def aspect(image: Path) -> float:
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=width,height", "-of", "csv=p=0", str(image)],
                           check=True, capture_output=True, text=True)
    width, height = map(int, probe.stdout.strip().split(",")[:2])
    return width / height


def plan(art: list[Path], shots: int, first: int = 0) -> list[tuple[str, list[Path]]]:
    """Gan kieu canh cho tung tranh. split/diptych chi hop tranh doc hoac gan vuong."""
    queue, result = list(art), []
    narrow = {image: aspect(image) < 1.1 for image in art}
    while queue and len(result) < shots:
        style = STYLES[(first + len(result)) % len(STYLES)]
        images = [queue.pop(0)]
        if style in ("split", "diptych") and not narrow[images[0]]:
            style = "pan" if style == "split" else "detail"
        if style == "diptych":
            partner = next((image for image in queue if narrow[image]), None)
            if partner:
                queue.remove(partner)
                images.append(partner)
            else:
                style = "wall"
        result.append((style, images))
    return result


def backdrop(brightness: float) -> str:
    return ("scale=3840:2160:force_original_aspect_ratio=increase,crop=3840:2160,scale=480:270,"
            f"gblur=sigma=10,eq=brightness={brightness}:saturation=0.7,scale=3840:2160")


def still(work: Path, style: str, images: list[Path], index: int) -> None:
    """Anh nen cua canh: 3840x2160 (rieng pan lon hon khung de con cho truot)."""
    if style == "pan":
        graph = "[0]scale=4416:2484:force_original_aspect_ratio=increase"
    elif style == "diptych":
        graph = (f"[0]split[a][b];[a]{backdrop(-0.22)}[bg];"
                 "[b]scale=1680:1700:force_original_aspect_ratio=decrease[l];"
                 "[1]scale=1680:1700:force_original_aspect_ratio=decrease[r];"
                 "[bg][l]overlay=1860-w:100+(1700-h)/2[t];[t][r]overlay=1980:100+(1700-h)/2")
    elif style == "split":
        x = "260" if index // len(STYLES) % 2 == 0 else "W-w-260"
        graph = (f"[0]split[a][b];[a]{backdrop(-0.28)}[bg];"
                 "[b]scale=2000:1800:force_original_aspect_ratio=decrease[fg];"
                 f"[bg][fg]overlay={x}:80+(1800-h)/2")
    else:
        graph = (f"[0]split[a][b];[a]{backdrop(-0.25)}[bg];"
                 "[b]scale=3600:1720:force_original_aspect_ratio=decrease[fg];"
                 "[bg][fg]overlay=(W-w)/2:100+(1720-h)/2")
    inputs = [arg for image in images for arg in ("-i", str(image))]
    ffmpeg(work, *inputs, "-filter_complex", graph, "-frames:v", "1", "still.png")


def clip(work: Path, index: int, style: str, images: list[Path], frames: int) -> str:
    """Mot canh: dung anh nen, chuyen dong theo kieu, mo vao/ra."""
    still(work, style, images, index)
    forward = index // len(STYLES) % 2 == 0
    ease = f"(0.5-0.5*cos(PI*n/{frames}))" if forward else f"(0.5+0.5*cos(PI*n/{frames}))"
    if style == "pan":  # tranh tran khung, luot doc theo tranh
        motion = (f"loop=loop={frames - 1}:size=1,"
                  f"crop=3840:2160:x='(iw-ow)*{ease}':y='(ih-oh)*{ease}',scale=1920:1080,setpts=N/{FPS}/TB")
    else:
        if style == "detail":  # can canh chi tiet roi lui ra toan canh
            t = f"clip((on/{frames}-0.2)/0.6,0,1)"
            z = f"2.4-1.4*(3*pow({t},2)-2*pow({t},3))"
            x, y = "(iw-iw/zoom)*0.5", "(ih-ih/zoom)*0.3"
        else:
            z = f"1+0.07*on/{frames}" if forward else f"1.07-0.07*on/{frames}"
            x, y = "iw/2-iw/zoom/2", "ih/2-ih/zoom/2"
        motion = f"zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s=1920x1080:fps={FPS}"
    out = f"{index:03}.mp4"
    ffmpeg(work, "-i", "still.png", "-vf",
           f"{motion},fade=t=in:d={FADE},fade=t=out:st={max(frames / FPS - FADE, 0):.3f}:d={FADE},format=yuv420p",
           "-frames:v", str(frames), "-r", str(FPS), *ENCODER, "16", out)
    return out


def seconds(path: Path) -> float:
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                            str(path)], check=True, capture_output=True, text=True)
    return float(probe.stdout)


def add_music(work: Path, voice: Path, listing: Path, duration: float) -> Path:
    """Can bang do to tung ban, noi bang crossfade, tron nho duoi giong doc."""
    tracks = [MUSIC_DIR / name for name in titles(listing)]
    missing = [t.name for t in tracks if not t.exists()]
    if missing or not tracks:
        raise SystemExit(f"Thieu nhac trong {MUSIC_DIR}: {missing or listing}")
    chosen, length = [], 0.0
    while length < duration:  # het danh sach thi lap lai
        track = tracks[len(chosen) % len(tracks)]
        chosen.append(track)
        length += seconds(track) - CROSSFADE
    inputs = [arg for track in chosen for arg in ("-i", str(track))]
    graph = [f"[{i + 1}:a]loudnorm=I=-20:TP=-2:LRA=7,aresample=48000,aformat=channel_layouts=stereo[m{i}]"
             for i in range(len(chosen))]
    bed = "m0"
    for i in range(1, len(chosen)):
        graph.append(f"[{bed}][m{i}]acrossfade=d={CROSSFADE}[x{i}]")
        bed = f"x{i}"
    graph.append(f"[{bed}]atrim=0:{duration:.2f},volume={MUSIC_DB}dB,afade=t=in:d=2,"
                 f"afade=t=out:st={duration - MUSIC_TAIL:.2f}:d={MUSIC_TAIL}[bed]")
    graph.append("[0:a]aresample=48000,aformat=channel_layouts=stereo,apad[voice]")
    graph.append("[voice][bed]amix=inputs=2:duration=shortest:normalize=0,alimiter=limit=0.95:level=false[out]")
    ffmpeg(work, "-i", str(voice), *inputs, "-filter_complex", ";".join(graph), "-map", "[out]", "mix.wav")
    return work / "mix.wav"


def script_words(job: Path) -> tuple[str, list[str]]:
    lines = (job / "script_vi.md").read_text(encoding="utf-8").splitlines()
    title = next((s[2:].strip() for s in lines if s.startswith("# ")), "")
    return title, " ".join(s for s in lines if s.strip() and not s.startswith(("#", "*("))).split()


def sections(listing: Path, words: list[str], crops: list | None = None) -> list[tuple[int, str, list[Path]]]:
    """Chia danh sach tranh theo cac dong "= <chu dau doan>": (vi tri tu, chu, tranh)."""
    spoken = [norm(w) for w in words]
    result: list[tuple[int, str, list[Path]]] = []
    missing = []
    for line in titles(listing):
        if line.startswith("!"):
            continue
        if line.startswith("="):
            phrase = [n for w in line[1:].split() if (n := norm(w))]
            after = result[-1][0] + 1 if result else 0
            at = next((i for i in range(after, len(spoken)) if spoken[i:i + len(phrase)] == phrase), None)
            if at is None or not phrase:
                raise SystemExit(f"Khong tim thay trong loi doc (hoac sai thu tu): {line}")
            result.append((at if result else 0, line[1:].strip(), []))
            continue
        line, _, crop = (part.strip() for part in line.partition("|"))
        image = ART_DIR / f"{slug(line)}.jpg"
        if not image.exists():
            missing.append(line)
            continue
        if not result:
            result.append((0, "", []))
        result[-1][2].append(image)
        if crops is not None:
            values = [float(v) for v in crop.split()]
            crops.append(tuple(values + [0.5, 0.5, 1.0][len(values):]))
    empty = [phrase for _, phrase, images in result if not images]
    anchored = any(phrase for _, phrase, _ in result)
    if anchored and (missing or empty):
        raise SystemExit(f"Thieu anh: {missing}; doan chua co tranh: {empty}")
    if not any(images for _, _, images in result):
        raise SystemExit("Chua co tranh. Chay: python dub.py art")
    return result


def is_full(listing: Path) -> bool:
    return "!classic" not in titles(listing)


def full_shots(parts: list, crops: list, begins: list[float], total: int) -> list[tuple[Path, tuple, int]]:
    """Moi tranh trong danh sach la mot canh; chia deu thoi gian cua doan."""
    shots, queue = [], iter(crops)
    for (_, _, images), begin, end in zip(parts, begins, begins[1:]):
        first, last = round(begin * FPS), min(round(end * FPS), total)
        picked = [(image, next(queue)) for image in images]
        if len(parts) == 1:  # danh sach khong chia doan (vd danh sach chung): lay vua du so canh
            picked = picked[:max(1, round((last - first) / FPS / FULL_SECONDS))]
        for k, (image, crop) in enumerate(picked):
            length = (last - first) * (k + 1) // len(picked) - (last - first) * k // len(picked)
            shots.append((image, crop, length))
    return shots


def check(job: Path) -> None:
    """In do dai uoc tinh moi canh theo so tu, khong can GPU."""
    job = job.resolve()
    words = script_words(job)[1]
    listing = job / "art_list.txt" if (job / "art_list.txt").exists() else ART_LIST
    crops: list = []
    parts = sections(listing, words, crops)
    audio = job / "narration.wav"
    total = seconds(audio) if audio.exists() else len(words) / 3.4
    ends = [at for at, _, _ in parts[1:]] + [len(words)]
    done = 0
    full = is_full(listing)
    for (at, phrase, images), end in zip(parts, ends):
        length = total * (end - at) / len(words)
        if full and len(parts) == 1:
            images = images[:max(1, round(length / FULL_SECONDS))]
        shots = images if full else plan(
            images, max(1, round(length / SHOT_SECONDS)) if not phrase else len(images), done)
        done += len(shots)
        each = length / len(shots)
        longest, shortest = (22, 8) if full else (45, 15)
        note = "  <- them tranh" if each > longest else "  <- bot tranh" if each < shortest else ""
        print(f"{int(total * at / len(words)) // 60:02}:{int(total * at / len(words)) % 60:02} "
              f"{len(images)} tranh, {len(shots)} canh x {each:.0f}s | {phrase}{note}")
    every = [image for _, _, images in parts for image in images]
    repeated = sorted({image.stem for image in every if every.count(image) > 1})
    if repeated:
        print("Tranh dung lap:", ", ".join(repeated))
    if full:  # xem truoc bo cuc cua tung canh
        from fullframe import sheet

        shots = [(image, crop, 1) for image, crop in zip(every, crops)]
        (job / "work").mkdir(exist_ok=True)
        sheet(shots, [f"{i + 1}. {image.stem}" for i, image in enumerate(every)], job / "work" / "framing.jpg")
        print(f"Xem bo cuc: {job / 'work'}/framing*.jpg")


def render(job: Path, preview: bool) -> None:
    job = job.resolve()
    work = job / "work" / "video"
    work.mkdir(parents=True, exist_ok=True)
    audio = job / "narration.wav"
    listing = job / "art_list.txt" if (job / "art_list.txt").exists() else ART_LIST
    if is_full(listing):
        render_full(job, work, listing, preview)
        return
    if preview:  # chi can preview.wav hoac doan dau cua narration.wav
        source = audio if audio.exists() else job / "preview.wav"
        audio = work / "head.wav"
        ffmpeg(work, "-i", str(source), "-t", str(PREVIEW_SECONDS), str(audio))
    duration = seconds(audio)

    title, words = script_words(job)
    timed = align(audio, words)
    starts = [start for _, start, _ in timed]  # moc cua moi tu, truoc khi cat cho preview
    if preview:
        timed = [w for w in timed if w[2] <= duration]
    write_subtitles(work, job, cues(timed), title, preview)

    if (job / "music_list.txt").exists():
        duration += MUSIC_TAIL
        audio = add_music(work, audio, job / "music_list.txt", duration)

    parts = sections(listing, words)
    total = round(duration * FPS)
    begins = [0.0 if at == 0 else starts[at] for at, _, _ in parts] + [duration]
    names = []
    for (_, phrase, images), begin, end in zip(parts, begins, begins[1:]):
        first, last = round(begin * FPS), min(round(end * FPS), total)
        if last - first < FPS:
            continue
        length = (last - first) / FPS
        count = max(1, round(length / (12 if preview else SHOT_SECONDS)))
        if phrase and not preview:
            count = len(images)  # doan co moc: dung het tranh da chon
        shots = plan(images, count, len(names))
        for k, (style, chosen) in enumerate(shots):
            frames = (last - first) * (k + 1) // len(shots) - (last - first) * k // len(shots)
            names.append(clip(work, len(names), style, chosen, frames))
            print(f"canh {len(names)} {style} tu {begin + k * length / len(shots):.0f}s: "
                  + " + ".join(image.stem for image in chosen), flush=True)
    (work / "clips.txt").write_text("".join(f"file '{n}'\n" for n in names), encoding="utf-8")

    out = job / ("preview.mp4" if preview else "video.mp4")
    ffmpeg(work, "-f", "concat", "-safe", "0", "-i", "clips.txt", "-i", str(audio), "-vf", burn(work),
           "-map", "0:v", "-map", "1:a", "-t", f"{duration:.2f}", *ENCODER, "24",
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out))
    print(f"xong: {out} ({duration:.0f}s)")


def render_full(job: Path, work: Path, listing: Path, preview: bool) -> None:
    """Moc thoi gian luon tinh tren ca bai, nen ban thu giong het doan dau ban day du."""
    from fullframe import render as draw

    audio = job / "narration.wav"
    if not audio.exists():
        raise SystemExit("Can narration.wav. Chay: python dub.py tts TEN")
    title, words = script_words(job)
    timed = align(audio, words)
    crops: list = []
    parts = sections(listing, words, crops)
    duration = seconds(audio)
    if (job / "music_list.txt").exists():
        duration += MUSIC_TAIL
        audio = add_music(work, audio, job / "music_list.txt", duration)
    begins = [0.0 if at == 0 else timed[at][1] for at, _, _ in parts] + [duration]
    shots = full_shots(parts, crops, begins, round(duration * FPS))
    if preview:
        duration = min(duration, PREVIEW_SECONDS)
        timed = [w for w in timed if w[2] <= duration]
    write_subtitles(work, job, cues(timed), title, preview)
    out = job / ("preview.mp4" if preview else "video.mp4")
    draw(work, shots, FPS, round(duration * FPS), audio, burn(work), (*ENCODER, "22"), out)
    print(f"xong: {out} ({duration:.0f}s, {len(shots)} canh)")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("job", type=Path, nargs="?")
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.fetch:
        fetch()
    elif args.job and args.check:
        check(args.job)
    elif args.job:
        render(args.job, args.preview)
    else:
        parser.error("can JOB hoac --fetch")


if __name__ == "__main__":
    main()
