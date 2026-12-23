"""Render an episode: guide voice, graded footage, type and black cards."""

import asyncio
import hashlib
import os
import subprocess
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import edge_tts
from PIL import Image, ImageDraw, ImageFont

from explainers.episode import Beat, Episode, Footage, Shot

WIDTH, HEIGHT, FPS = 1920, 1080, 24
FONT = Path(__file__).parent.parent / "assets" / "Anton-Regular.ttf"
YELLOW = (245, 190, 40, 255)
# Fill 16:9 from the upper part of a 4:3 frame, where the faces are, then one look for all film.
GRADE = (
    f"fps={FPS},scale={WIDTH}:-2:flags=lanczos,crop={WIDTH}:{HEIGHT}:0:(ih-oh)*0.35,"
    "eq=contrast=1.08:saturation=1.12,"
    "curves=r='0/0.03 0.5/0.52 1/0.98':b='0/0.05 0.5/0.47 1/0.9',"
    "vignette=PI/5,noise=alls=7:allf=t,setsar=1,format=yuv420p"
)


def render(episode: Episode) -> Path:
    out = episode.folder / "out"
    out.mkdir(exist_ok=True)
    films = {key: download(footage) for key, footage in episode.media.items()}
    voices = asyncio.run(narrate(episode))
    jobs: list[tuple[Shot, float, Path]] = []
    sound: list[Path] = []
    for b, (beat, voice) in enumerate(zip(episode.beats, voices, strict=True)):
        lengths = shot_lengths(beat, duration(voice))
        padded = out / f"{b:02}.wav"
        ffmpeg("-i", voice, "-af", "apad", "-t", sum(lengths), "-ar", 48000, "-ac", 2, padded)
        sound.append(padded)
        for s, (shot, length) in enumerate(zip(beat.shots, lengths, strict=True)):
            jobs.append((shot, length, out / f"{b:02}-{s:02}.mp4"))
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda job: picture(films.get(job[0].media), *job), jobs))
    video = join([path for _, _, path in jobs], out / "picture.mp4")
    audio = join(sound, out / "voice.wav")
    final = out / "cut.mp4"
    loud = "loudnorm=I=-14:TP=-1.5:LRA=11"
    ffmpeg("-i", video, "-i", audio, "-c:v", "copy", "-af", loud, "-ar", 48000,
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", final)  # fmt: skip
    return final


def shot_lengths(beat: Beat, voice: float) -> list[float]:
    """Split the beat by weight, in whole frames, so picture and sound end together."""
    frames = round((voice + beat.hold) * FPS)
    total = sum(s.weight for s in beat.shots)
    edges, passed = [0], 0.0
    for shot in beat.shots:
        passed += shot.weight
        edges.append(round(frames * passed / total))
    return [(b - a) / FPS for a, b in zip(edges, edges[1:], strict=False)]


def picture(film: Path | None, shot: Shot, length: float, target: Path) -> None:
    title = target.with_suffix(".png")
    lettering(shot.text, centred=film is None).save(title)
    if film:
        source = ["-ss", shot.at, "-t", length + 0.2, "-i", film]
        look = GRADE
    else:
        source = ["-f", "lavfi", "-i", f"color=0x0a0a0a:s={WIDTH}x{HEIGHT}:r={FPS}"]
        look = "noise=alls=5:allf=t,format=yuv420p"
    graph = f"[0:v]{look}[p];[p][1:v]overlay=0:0,format=yuv420p[v]"
    ffmpeg(*source, "-i", title, "-filter_complex", graph, "-map", "[v]", "-an",
           "-frames:v", round(length * FPS), "-r", FPS,
           "-c:v", "libx264", "-crf", 17, "-preset", "veryfast", "-threads", 2, target)  # fmt: skip


def lettering(text: str, *, centred: bool) -> Image.Image:
    image = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    if not text:
        return image
    draw = ImageDraw.Draw(image)
    size = 250 if centred else 120
    font = ImageFont.truetype(str(FONT), size)
    while draw.multiline_textbbox((0, 0), text, font=font)[2] > WIDTH - 240:
        size -= 6
        font = ImageFont.truetype(str(FONT), size)
    if centred:
        at, anchor = (WIDTH / 2, HEIGHT / 2), "mm"
    else:
        at, anchor = (110, HEIGHT - 90), "ld"
        draw.multiline_text((at[0] + 4, at[1] + 5), text, font=font, fill=(0, 0, 0, 170),
                            anchor=anchor)  # fmt: skip
    draw.multiline_text(at, text, font=font, fill=YELLOW, anchor=anchor, align="center")
    return image


async def narrate(episode: Episode) -> list[Path]:
    async def one(beat: Beat) -> Path:
        name = hashlib.sha256(f"{episode.voice}|{beat.say}".encode()).hexdigest()[:16]
        path = cache() / f"{name}.mp3"
        if not path.exists():
            part = path.with_suffix(".part")
            await edge_tts.Communicate(beat.say, episode.voice).save(str(part))
            part.replace(path)
        return path

    return list(await asyncio.gather(*(one(b) for b in episode.beats)))


def download(footage: Footage) -> Path:
    path = cache() / (hashlib.sha256(footage.file.encode()).hexdigest()[:16] + ".mp4")
    if not path.exists():
        part = path.with_suffix(".part")
        urllib.request.urlretrieve(footage.file, part)
        part.replace(path)
    return path


def cache() -> Path:
    base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "explainers"
    base.mkdir(parents=True, exist_ok=True)
    return base


def duration(path: Path) -> float:
    answer = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
        check=True, capture_output=True, text=True,
    )  # fmt: skip
    return float(answer.stdout)


def join(parts: list[Path], target: Path) -> Path:
    listing = target.with_suffix(".txt")
    listing.write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
    ffmpeg("-f", "concat", "-i", listing, "-c", "copy", target)
    return target


def ffmpeg(*args: object) -> None:
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *map(str, args)], check=True)
