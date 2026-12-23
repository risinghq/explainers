"""The tape: everything the television shows, as 4:3 frames, and the sound under it."""

import json
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path

from PIL import Image

from explainers import drawn
from explainers.drawn import HEIGHT, WIDTH
from explainers.episode import FPS, Beat, Episode, Shot
from explainers.media import download, duration, ffmpeg

# Colour bleeds sideways, the picture never sits quite still, and there is snow on everything.
WORN = (
    f"format=yuv444p,chromashift=cbh=3:crh=-3,gblur=sigma=2.2:planes=6,scale={WIDTH + 12}:-2,"
    f"crop={WIDTH}:{HEIGHT}:x='6+1.5*sin(n*1.9)+random(0)*1.5':y='4+random(1)*1.5',"
    "noise=alls=16:allf=t"
)
STATIC = 4  # frames of static when the channel changes between film and graphics


def build(episode: Episode, voices: list[Path]) -> Path:
    """Write out/tape/00001.jpg on, out/shots.json and out/sound.wav."""
    tape = episode.out / "tape"
    shutil.rmtree(tape, ignore_errors=True)
    tape.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as work:
        record(episode, voices, tape, Path(work))
    return tape


def record(episode: Episode, voices: list[Path], tape: Path, work: Path) -> None:
    films = {key: download(footage) for key, footage in episode.media.items()}
    view, shots, sound, first, drew = drawn.COUNTRY_VIEW, [], [], 1, False
    for b, (beat, voice) in enumerate(zip(episode.beats, voices, strict=True)):
        counts = split(beat, duration(voice))
        switches = []
        for s, (shot, count) in enumerate(zip(beat.shots, counts, strict=True)):
            folder = work / f"{b:02}-{s:02}"
            folder.mkdir()
            film = films.get(shot.media)
            if film:
                footage(film, shot, count, folder)
            else:
                images, view = graphics(shot, view, count)
                for n, image in enumerate(images, 1):
                    image.save(folder / f"{n:05}.png")
            changed = first > 1 and drew != (film is None)
            develop(folder, tape, first, STATIC if changed else 0)
            if changed:
                switches.append(sum(counts[:s]) / FPS)
            shots.append({"first": first, "frames": count, "camera": shot.camera,
                          "name": f"{b + 1}.{s + 1}", "switch": changed})  # fmt: skip
            first, drew = first + count, film is None
        sound.append(beat_sound(beat, voice, counts, films, switches, work / f"{b:02}.wav"))
    (episode.out / "shots.json").write_text(json.dumps(shots, indent=1), encoding="utf-8")
    listing = work / "sound.txt"
    listing.write_text("".join(f"file '{p.name}'\n" for p in sound), encoding="utf-8")
    ffmpeg("-f", "concat", "-i", listing, "-c", "copy", episode.out / "sound.wav")


def split(beat: Beat, voice: float) -> list[int]:
    """Share the beat's frames by weight, so picture and sound end together."""
    frames = round((voice + beat.hold) * FPS)
    total = sum(s.weight for s in beat.shots)
    edges, passed = [0], 0.0
    for shot in beat.shots:
        passed += shot.weight
        edges.append(round(frames * passed / total))
    return [b - a for a, b in zip(edges, edges[1:], strict=False)]


def footage(film: Path, shot: Shot, count: int, folder: Path) -> None:
    title = folder / "title.png"
    drawn.lettering(shot.text).save(title)
    # The scan has a dark edge.
    graph = (
        f"[0:v]fps={FPS},crop=iw*0.95:ih*0.95,scale={WIDTH}:{HEIGHT}:flags=lanczos[p];"
        "[p][1:v]overlay=0:0,format=rgb24"
    )
    ffmpeg("-ss", shot.at, "-t", count / FPS + 0.3, "-i", film, "-i", title,
           "-filter_complex", graph, "-frames:v", count, folder / "%05d.png")  # fmt: skip


def graphics(shot: Shot, view: drawn.View, count: int) -> tuple[Iterator[Image.Image], drawn.View]:
    if not shot.map:
        return drawn.card(shot.text, count), view
    end = drawn.View(shot.place, drawn.CLOSE) if shot.place else drawn.COUNTRY_VIEW
    return drawn.travel(shot.text, view, end, count), end


def develop(folder: Path, tape: Path, first: int, static: int) -> None:
    look = f"[0:v]{WORN}[p]"
    if static:
        look = (
            f"[0:v]{WORN}[c];nullsrc=s={WIDTH}x{HEIGHT}:r={FPS},"
            "geq=lum='random(1)*255':cb=128:cr=128[n];"
            f"[c][n]overlay=enable='lt(n,{static})':shortest=1[p]"
        )
    ffmpeg("-framerate", FPS, "-i", folder / "%05d.png", "-filter_complex", look, "-map", "[p]",
           "-start_number", first, "-q:v", 2, tape / "%05d.jpg")  # fmt: skip


def beat_sound(
    beat: Beat,
    voice: Path,
    counts: list[int],
    films: dict[str, Path],
    switches: list[float],
    target: Path,
) -> Path:
    """The voice over the film's own soundtrack, played through a small speaker."""
    inputs: list[object] = ["-i", voice]
    parts = []
    for n, (shot, count) in enumerate(zip(beat.shots, counts, strict=True), 1):
        length = count / FPS
        if shot.media:
            inputs += ["-ss", shot.at, "-t", length, "-i", films[shot.media]]
        else:
            inputs += ["-f", "lavfi", "-t", length, "-i", "anoisesrc=c=brown:a=0.05"]
        parts.append(
            f"[{n}:a]aformat=sample_rates=48000:channel_layouts=stereo,highpass=f=300,"
            f"lowpass=f=3400,volume=0.35,apad,atrim=0:{length}[a{n}]"
        )
    for n, at in enumerate(switches):
        parts.append(
            f"anoisesrc=c=white:a=0.12:d={STATIC / FPS}:r=48000,"
            f"aformat=channel_layouts=stereo,adelay={round(at * 1000)}:all=1,apad[s{n}]"
        )
    bursts = "".join(f"[s{n}]" for n in range(len(switches)))
    joined = "".join(f"[a{n}]" for n in range(1, len(counts) + 1))
    total = sum(counts) / FPS
    graph = ";".join([
        *parts,
        f"{joined}concat=n={len(counts)}:v=0:a=1[set]",
        "[0:a]apad,asplit[voice][key]",
        "[set][key]sidechaincompress=threshold=0.02:ratio=6:attack=15:release=350[low]",
        f"[voice][low]{bursts}amix=inputs={2 + len(switches)}:normalize=0[mix]",
    ])  # fmt: skip
    ffmpeg(*inputs, "-filter_complex", graph, "-map", "[mix]", "-t", total,
           "-ar", 48000, "-ac", 2, target)  # fmt: skip
    return target
