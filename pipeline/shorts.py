"""Cat video ngang thanh cac short doc 1080x1920.

`shorts.py VIDEO` lan dau: phien am -> video916/TEN/transcript.txt. Sau do viet video916/TEN/shorts.md:

    ## 01_ten_file
    title: Tieu de hien o dau short
    at: 95-130              (khoang giay trong video goc, lay du rong 1-2 giay)
    music: gnossienne1.ogg  (tuy chon; nhieu ban cach nhau dau phay, phat noi tiep)
    > the_scream            (tranh trong assets/art, dung cho loi ben duoi)
    Loi doc da sua chinh ta, dung nhu trong audio.
    > las_meninas 0.2 0.6   (khung doc truot tu 20% den 60% be ngang tranh)
    > the_night_watch fit   (hien tron tranh tren nen mo)

`shorts.py VIDEO` lan sau: dung tat ca. `--plan parts` doc parts.md thay cho shorts.md (vd ban day du chia phan). `--only 01` chi dung short co ten bat dau bang 01.
`--check` khong dung video: kiem tra loi, do dai canh, tranh lap, cho bi sot, va ve check_<plan>.jpg
de xem tieu de co de len mat nguoi khong.
Video jobs/TEN/video.mp4 thi ket qua nam o video916/TEN/.
Tieng lay tu video goc; hinh dung lai tu tranh goc; phu de lay chu tu shorts.md, moc thoi gian tu Whisper.
"""

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from video import ART_DIR, ENCODER, FPS, MUSIC_DIR, ROOT, burn, clock, ffmpeg, fit_times, seconds

OUT = ROOT / "video916"
INVENTED = re.compile(r"subscribe|ghiền mì gõ|la la school|cảm ơn các bạn đã theo dõi|đăng ký kênh", re.I)
PHRASE_CHARS = 20
CROSSFADE = 4  # giay, giua hai ban nhac
MUSIC_DB = -20  # so voi moc -20 LUFS cua ban nhac
LEAD, TAIL = 0.12, 0.6  # giay giu truoc tu dau va sau tu cuoi
WORKERS = 3  # so short dung cung luc
SHOT_WORKERS = 8  # so canh dung cung luc, tinh chung moi short
HIGHLIGHT = "&H4FD8FF&"  # vang, thu tu BGR
# chua cho nut bam cua TikTok/Reels/Shorts: tren ~200 px, duoi ~400 px, phai ~120 px
ASS_HEAD = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV
Style: Sub,Arial,84,&H00FFFFFF,&H00000000,&H80000000,1,1,6,2,2,120,120,470
Style: Title,Lora,66,&H00E8F0F5,&H00000000,&H80000000,1,1,4,2,8,110,110,210

[Events]
Format: Layer, Start, End, Style, Text
"""


def transcribe(video: Path, home: Path) -> None:
    from stt import whisper

    segments, _ = whisper().transcribe(str(video), language="vi", word_timestamps=True, vad_filter=True,
                                       condition_on_previous_text=False)
    words, lines = [], []
    for seg in segments:
        words += [[w.word.strip(), round(w.start, 2), round(w.end, 2)] for w in seg.words]
        lines.append(f"[{seg.start:.1f}] {seg.text.strip()}")
        if INVENTED.search(seg.text):
            print(f"CANH BAO {seg.start:.0f}-{seg.end:.0f}s: co the la cau Whisper bia, che mat loi that: {seg.text.strip()}")
    (home / "words.json").write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
    (home / "transcript.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def read_plan(path: Path) -> list[dict]:
    shorts: list[dict] = []
    for line in filter(None, map(str.strip, path.read_text(encoding="utf-8").splitlines())):
        if line.startswith("## "):
            shorts.append({"name": line[3:].strip(), "words": [], "shots": []})
        elif not shorts or line.startswith("#"):
            continue
        elif field := re.match(r"(title|at|music):\s*(.+)", line):
            shorts[-1][field[1]] = field[2]
        elif line.startswith(">"):
            name, *how = line[1:].split()
            shorts[-1]["shots"].append((len(shorts[-1]["words"]), name, how))
        else:
            shorts[-1]["words"] += line.split()
    for s in shorts:
        problems = [f"thieu {key}" for key in ("title", "at", "words", "shots") if not s.get(key)]
        problems += [f"khong co tranh {n}" for _, n, _ in s["shots"] if not (ART_DIR / f"{n}.jpg").exists()]
        s["music"] = [MUSIC_DIR / name.strip() for name in s.get("music", "").split(",") if name.strip()]
        problems += [f"khong co nhac {track.name}" for track in s["music"] if not track.exists()]
        if problems:
            raise SystemExit(f"{s['name']}: {'; '.join(problems)}")
    return shorts


def locate(short: dict, heard: list[list]) -> tuple[float, float, list]:
    """Moc cat (giay trong video goc) va thoi gian tung tu tinh tu moc cat."""
    low, high = map(float, short["at"].split("-"))
    near = [SimpleNamespace(word=w, start=s, end=e) for w, s, e in heard if low <= s <= high]
    timed, matched = fit_times(short["words"], near)
    ratio = sum(matched) / len(matched)
    if ratio < 0.8 or True not in matched[:4] or True not in matched[-4:]:
        raise SystemExit(f"{short['name']}: loi trong ke hoach khong khop audio ({ratio:.0%} tu khop, "
                         "can khop ca o dau va cuoi). Xem lai `at:` va loi doc.")
    # vai tu o hai dau bi nghe sai: lay moc cua tu nghe duoc o cung vi tri
    lead, trail = matched.index(True), matched[::-1].index(True)
    head = next(i for i, w in enumerate(near) if w.start == timed[lead][1])
    foot = next(i for i, w in enumerate(near) if w.end == timed[-1 - trail][2])
    if head < lead or foot + trail >= len(near):
        raise SystemExit(f"{short['name']}: `at:` hep qua, noi rong them 1-2 giay")
    for k in range(lead):
        timed[k] = (timed[k][0], near[head - lead + k].start, near[head - lead + k].end)
    for k in range(1, trail + 1):
        timed[-1 - trail + k] = (timed[-1 - trail + k][0], near[foot + k].start, near[foot + k].end)
    first, last = timed[0][1], timed[-1][2]
    before = max((e for _, _, e in heard if e <= first + 0.01), default=0.0)
    after = min((s for _, s, _ in heard if s >= last - 0.01), default=last + TAIL)
    begin, end = max(first - LEAD, before, 0.0), min(last + TAIL, max(after - 0.05, last))
    print(f"{short['name']}: {begin:.2f}-{end:.2f} ({end - begin:.0f}s), {ratio:.0%} tu khop", flush=True)
    return begin, end, [(w, s - begin, e - begin) for w, s, e in timed]


def phrases(words: list) -> list[list]:
    result: list[list] = [[]]
    for item in words:
        if result[-1] and len(" ".join(w for w, _, _ in result[-1])) + len(item[0]) >= PHRASE_CHARS:
            result.append([])
        result[-1].append(item)
        if item[0].endswith((".", ",", "?", "!", ":", "…")):
            result.append([])
    return [p for p in result if p]


def subtitles(path: Path, title: str, words: list, length: float) -> None:
    """Tung cum ngan, tu dang doc duoc to mau."""
    events = [f"Dialogue: 1,{clock(0, '.', 2)},{clock(length, '.', 2)},Title,{title}"]
    groups = phrases(words)
    for i, group in enumerate(groups):
        limit = groups[i + 1][0][1] if i + 1 < len(groups) else length
        for k, (_, start, _) in enumerate(group):
            end = group[k + 1][1] if k + 1 < len(group) else min(group[-1][2] + 0.25, limit)
            if end <= start:
                continue
            text = " ".join(f"{{\\c{HIGHLIGHT}}}{w}{{\\c&HFFFFFF&}}" if j == k else w
                            for j, (w, _, _) in enumerate(group))
            events.append(f"Dialogue: 0,{clock(start, '.', 2)},{clock(end, '.', 2)},Sub,{text}")
    path.write_text(ASS_HEAD + "\n".join(events) + "\n", encoding="utf-8")


def shot(work: Path, index: int, art: Path, how: list[str], frames: int, out: str = "") -> str:
    """Dung o do phan giai gap doi roi thu nho de chuyen dong muot."""
    ease = f"(0.5-0.5*cos(PI*n/{frames}))"
    if how == ["fit"]:
        graph = ("split[a][b];[a]scale=2160:3840:force_original_aspect_ratio=increase,crop=2160:3840,"
                 "scale=270:480,gblur=sigma=12,eq=brightness=-0.2:saturation=0.7,scale=2160:3840[bg];"
                 "[b]scale=2040:2000:force_original_aspect_ratio=decrease[fg];"
                 "[bg][fg]overlay=(W-w)/2:840+(2000-h)/2,scale=2214:3936")
        left, right = 0.5, 0.5
    else:
        graph = "scale=2334:4148:force_original_aspect_ratio=increase"
        left, right = map(float, how) if how else (0.3, 0.7)
    down = ease if index % 2 == 0 else f"(1-{ease})"
    graph += (f",setsar=1,loop=loop={frames - 1}:size=1,crop=2160:3840:x='(iw-ow)*({left}+({right}-{left})*{ease})'"
              f":y='(ih-oh)*{down}',scale=1080:1920,setpts=N/{FPS}/TB,format=yuv420p")
    out = out or f"{index:02}.mp4"
    ffmpeg(work, "-i", str(art), "-filter_complex", graph, "-frames:v", str(frames), "-r", str(FPS),
           *ENCODER, "16", out)
    return out


def check(home: Path, plan: str, shorts: list[dict], cuts: list) -> None:
    """Bang khung hinh giua moi canh, co san tieu de va phu de."""
    work = home / "work" / f"check_{plan}"
    work.mkdir(parents=True, exist_ok=True)
    for old in work.glob("*.png"):
        old.unlink()
    jobs = []
    for short, (begin, end, words) in zip(shorts, cuts):
        starts = [0.0] + [words[at][1] for at, _, _ in short["shots"][1:]] + [end - begin]
        names = [name for _, name, _ in short["shots"]]
        repeated = sorted({n for n in names if names.count(n) > 1})
        print(f"{short['name']}: {len(names)} canh" + (f", LAP TRANH: {', '.join(repeated)}" if repeated else ""))
        for (_, name, how), a, b in zip(short["shots"], starts, starts[1:]):
            if not 4 <= b - a <= 16:
                print(f"  canh {name} dai {b - a:.0f}s (nen 5-15s)")
            jobs.append((len(jobs), short["title"], name, how))
    for (one, (_, end, _)), (two, (begin, _, _)) in zip(zip(shorts, cuts), list(zip(shorts, cuts))[1:]):
        if begin - end > 1:
            print(f"  giua {one['name']} va {two['name']} bo {begin - end:.0f}s cua video goc")

    def frame(job: tuple) -> None:
        index, title, name, how = job
        subtitles(work / f"{index:03}.ass", title, [("Phụ", 0, 1), ("đề", 1, 2)], 2)
        # canh dai 2 khung: khung thu hai nam dung giua chuyen dong
        clip = shot(work, index, ART_DIR / f"{name}.jpg", how, 2, f"check{index:03}.mp4")
        ffmpeg(work, "-i", clip, "-vf", f"select=eq(n\\,1),{burn(work, f'{index:03}.ass')},scale=180:-2", "-frames:v", "1", f"{index:03}.png")
        (work / clip).unlink()

    with ThreadPoolExecutor(SHOT_WORKERS) as pool:
        list(pool.map(frame, jobs))
    columns = 12
    ffmpeg(work, "-i", "%03d.png", "-vf", f"tile={columns}x{-(-len(jobs) // columns)}:padding=4",
           "-frames:v", "1", "-q:v", "3", str(home / f"check_{plan}.jpg"))
    print(f"xong: {home / f'check_{plan}.jpg'} (thu tu canh: trai sang phai, tren xuong duoi)")


def build(video: Path, home: Path, shot_pool: ThreadPoolExecutor, short: dict,
          cut: tuple[float, float, list]) -> None:
    begin, end, words = cut
    work = home / "work" / short["name"]
    work.mkdir(parents=True, exist_ok=True)
    total = round((end - begin) * FPS)
    length = total / FPS

    marks = [0] + [round(words[at][1] * FPS) for at, _, _ in short["shots"][1:]] + [total]
    jobs = [shot_pool.submit(shot, work, i, ART_DIR / f"{name}.jpg", how, b - a)
            for i, ((_, name, how), a, b) in enumerate(zip(short["shots"], marks, marks[1:]))]
    names = [job.result() for job in jobs]
    (work / "clips.txt").write_text("".join(f"file '{n}'\n" for n in names), encoding="utf-8")
    subtitles(work / "subs.ass", short["title"], words, length)

    inputs = ["-f", "concat", "-safe", "0", "-i", "clips.txt", "-ss", f"{begin:.3f}", "-t", f"{length:.3f}",
              "-i", str(video)]
    # toi dan o tren va duoi cho de doc chu
    graph = [f"color=black:s=1080x1920:r={FPS},format=rgba,trim=end_frame=1,"
             "geq=r=0:g=0:b=0:a='130*pow(clip(1-Y/620,0,1),0.8)+105*clip((Y-1050)/500,0,1)'[shade]",
             f"[0:v][shade]overlay=format=auto,{burn(work)},format=yuv420p[v]",
             f"[1:a]aresample=48000,aformat=channel_layouts=stereo,afade=t=in:d=0.03,"
             f"afade=t=out:st={length - 0.15:.3f}:d=0.15[voice]"]
    mix = "[voice]"
    if short["music"]:
        chosen, covered = [], 0.0
        while covered < length:  # het danh sach thi lap lai
            chosen.append(short["music"][len(chosen) % len(short["music"])])
            covered += seconds(chosen[-1]) - CROSSFADE
        for i, track in enumerate(chosen):
            inputs += ["-i", str(track)]
            graph.append(f"[{i + 2}:a]loudnorm=I=-20:TP=-2:LRA=7,aresample=48000,"
                         f"aformat=channel_layouts=stereo[m{i}]")
        bed = "m0"
        for i in range(1, len(chosen)):
            graph.append(f"[{bed}][m{i}]acrossfade=d={CROSSFADE}[x{i}]")
            bed = f"x{i}"
        graph.append(f"[{bed}]atrim=0:{length:.3f},volume={MUSIC_DB}dB,afade=t=in:d=0.5,"
                     f"afade=t=out:st={length - 1:.3f}:d=1[bed]")
        graph.append("[voice][bed]amix=inputs=2:duration=first:normalize=0[mix]")
        mix = "[mix]"
    graph.append(f"{mix}loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]")
    out = home / f"{short['name']}.mp4"
    ffmpeg(work, *inputs, "-filter_complex", ";".join(graph), "-map", "[v]", "-map", "[a]", "-t", f"{length:.3f}",
           *ENCODER, "21", "-c:a", "aac", "-b:a", "192k",
           "-movflags", "+faststart", str(out))
    print(f"xong: {out} ({seconds(out):.0f}s)", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("video", type=Path)
    parser.add_argument("--only", default="")
    parser.add_argument("--plan", default="shorts")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    video = args.video.resolve()
    if not video.is_file():
        raise SystemExit(f"Khong co {video}")
    home = OUT / (video.parent.name if video.stem == "video" else video.stem)
    home.mkdir(parents=True, exist_ok=True)
    if not (home / "words.json").exists():
        transcribe(video, home)
    plan = home / f"{args.plan}.md"
    if not plan.exists():
        print(f"Doc {home / 'transcript.txt'}, chon doan va viet {plan}, roi chay lai lenh nay.")
        return
    shorts = [s for s in read_plan(plan) if s["name"].startswith(args.only)]
    if not shorts:
        raise SystemExit(f"Khong co short nao ten bat dau bang {args.only!r}")
    heard = json.loads((home / "words.json").read_text(encoding="utf-8"))
    cuts = [locate(s, heard) for s in shorts]
    if args.check:
        return check(home, args.plan, shorts, cuts)
    with ThreadPoolExecutor(SHOT_WORKERS) as shot_pool, ThreadPoolExecutor(WORKERS) as pool:
        list(pool.map(lambda pair: build(video, home, shot_pool, *pair), zip(shorts, cuts)))


if __name__ == "__main__":
    main()
