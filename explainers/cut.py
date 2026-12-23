"""Render an episode: guide voice, graded footage, cards and maps."""

import asyncio
import hashlib
import os
import subprocess
import urllib.request
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import edge_tts
from PIL import Image

from explainers import drawn
from explainers.drawn import HEIGHT, WIDTH
from explainers.episode import Beat, Episode, Footage, Shot

FPS = 24
# Drop the dark film edge, fill 16:9 from the upper part of a 4:3 frame, where the faces are, then
# give all film one look.
GRADE = (
    f"fps={FPS},crop=iw*0.95:ih*0.95,scale={WIDTH}:-2:flags=lanczos,"
    f"crop={WIDTH}:{HEIGHT}:0:(ih-oh)*0.35,"
    "eq=contrast=1.08:saturation=1.12,"
    "curves=r='0/0.03 0.5/0.52 1/0.98':b='0/0.05 0.5/0.47 1/0.9',"
    "vignette=PI/5,noise=alls=5:allf=t,setsar=1"
)
GPU = ("-c:v", "h264_nvenc", "-preset", "p6", "-rc", "vbr", "-cq", 21, "-b:v", 0,
       "-maxrate", "20M", "-bufsize", "40M")  # fmt: skip
CPU = ("-c:v", "libx264", "-preset", "veryfast", "-crf", 18, "-threads", 2,
       "-maxrate", "20M", "-bufsize", "40M")  # fmt: skip


def render(episode: Episode) -> Path:
    out = episode.folder / "out"
    out.mkdir(exist_ok=True)
    films = {key: download(footage) for key, footage in episode.media.items()}
    voices = asyncio.run(narrate(episode))
    encoder = GPU if has_gpu() else CPU
    print(f"encoder: {encoder[1]}")
    jobs: list[tuple[Shot, int, Path]] = []
    sound: list[Path] = []
    for b, (beat, voice) in enumerate(zip(episode.beats, voices, strict=True)):
        frames = shot_frames(beat, duration(voice))
        padded = out / f"{b:02}.wav"
        ffmpeg("-i", voice, "-af", "apad", "-t", sum(frames) / FPS, padded)
        sound.append(padded)
        for s, (shot, count) in enumerate(zip(beat.shots, frames, strict=True)):
            jobs.append((shot, count, out / f"{b:02}-{s:02}.mp4"))
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda job: picture(films.get(job[0].media), *job, encoder=encoder), jobs))
    video = join([path for _, _, path in jobs], out / "picture.mp4")
    audio = join(sound, out / "voice.wav")
    final = out / "cut.mp4"
    loud = "loudnorm=I=-14:TP=-1.5:LRA=11"
    ffmpeg("-i", video, "-i", audio, "-c:v", "copy", "-af", loud, "-ar", 48000,
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", final)  # fmt: skip
    return final


def shot_frames(beat: Beat, voice: float) -> list[int]:
    """Split the beat by weight, in whole frames, so picture and sound end together."""
    frames = round((voice + beat.hold) * FPS)
    total = sum(s.weight for s in beat.shots)
    edges, passed = [0], 0.0
    for shot in beat.shots:
        passed += shot.weight
        edges.append(round(frames * passed / total))
    return [b - a for a, b in zip(edges, edges[1:], strict=False)]


def picture(
    film: Path | None, shot: Shot, frames: int, target: Path, *, encoder: tuple[object, ...]
) -> None:
    finish = ("-map", "[v]", "-an", "-frames:v", frames, "-r", FPS, *encoder, target)
    if film:
        title = target.with_suffix(".png")
        drawn.lettering(shot.text).save(title)
        graph = f"[0:v]{GRADE}[p];[p][1:v]overlay=0:0,format=yuv420p[v]"
        ffmpeg("-ss", shot.at, "-t", frames / FPS + 0.2, "-i", film, "-i", title,
               "-filter_complex", graph, *finish)  # fmt: skip
        return
    if shot.map:
        images = drawn.travel(shot.text, shot.place, frames)
    else:
        images = drawn.card(shot.text, frames)
    draw(images, "-filter_complex", "[0:v]noise=alls=4:allf=t,format=yuv420p[v]", *finish)


def draw(images: Iterable[Image.Image], *args: object) -> None:
    source = ("-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}", "-r", FPS)
    command = ["ffmpeg", "-v", "error", "-y", *map(str, (*source, "-i", "-", *args))]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as process:
        assert process.stdin
        for image in images:
            process.stdin.write(image.tobytes())
        process.stdin.close()
        if process.wait():
            raise subprocess.CalledProcessError(process.returncode, command)


async def narrate(episode: Episode) -> list[Path]:
    async def one(beat: Beat) -> Path:
        name = hashlib.sha256(f"{episode.voice}|{beat.say}".encode()).hexdigest()[:16]
        path = cache() / f"{name}.wav"
        if not path.exists():
            raw = path.with_suffix(".mp3")
            await edge_tts.Communicate(beat.say, episode.voice).save(str(raw))
            # The service pads each line with silence. The beat's own `hold` sets the pause.
            edge = "silenceremove=start_periods=1:start_threshold=-45dB,areverse"
            part = path.with_suffix(".part.wav")
            ffmpeg("-i", raw, "-af", f"{edge},{edge}", "-ar", 48000, "-ac", 2, part)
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


def has_gpu() -> bool:
    """ffmpeg lists NVENC on machines with no NVIDIA card, so encode a second to find out."""
    test = ["-f", "lavfi", "-i", "testsrc2=s=1280x720:d=1", "-c:v", "h264_nvenc", "-f", "null", "-"]
    return subprocess.run(["ffmpeg", "-nostdin", *test], capture_output=True).returncode == 0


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
