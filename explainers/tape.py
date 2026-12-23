"""What the sets need before the camera rolls: the shot list, the tape, the sheets and the sound."""

import json
import shutil
import tempfile
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from explainers import drawn, sheets
from explainers.broadcast import received
from explainers.drawn import HEIGHT, WIDTH
from explainers.episode import FPS, Beat, Episode, Shot
from explainers.media import cache, download, duration, ffmpeg, loudness

SPEECH = -16.0  # LUFS
STATIC = 4  # frames of static when the television goes from film to a card


def build(episode: Episode, voices: list[Path]) -> None:
    """Write out/shots.json, out/tape/00001.jpg on, the printed sheets and out/sound.wav."""
    tape = episode.out / "tape"
    shutil.rmtree(tape, ignore_errors=True)
    tape.mkdir(parents=True)
    films = {key: download(footage) for key, footage in episode.media.items()}
    counts = [split(b, duration(v)) for b, v in zip(episode.beats, voices, strict=True)]
    shots = planned(episode, counts)
    (episode.out / "shots.json").write_text(json.dumps(shots, indent=1), encoding="utf-8")
    printed = {
        "map": lambda: sheets.printed_map(sheets.PERU),
        "continent": lambda: sheets.printed_map(sheets.AMERICAS),
        "chart": sheets.fever_chart,
    }
    for name in printed.keys() & {s["set"] for s in shots}:
        printed[str(name)]().save(episode.out / f"{name}.png")
    with tempfile.TemporaryDirectory() as work:
        listed = [shot for beat in episode.beats for shot in beat.shots]
        for shot, plan in zip(listed, shots, strict=True):
            if shot.set == "tv":
                white = episode.media[shot.media].white if shot.media else 1.0
                develop(shot, plan, films, white, tape, Path(work))
        mix(episode, voices, counts, films, shots, Path(work))


def planned(episode: Episode, counts: list[list[int]]) -> list[dict[str, object]]:
    shots: list[dict[str, object]] = []
    first, before = 1, None
    standing: dict[str, bool] = {}  # the pinned places, and whether each pin is red
    for b, beat in enumerate(episode.beats):
        for s, shot in enumerate(beat.shots):
            landing = dict.fromkeys(shot.free, False) | dict.fromkeys(shot.back, True)
            standing |= landing
            sheet = sheets.CHART if shot.set == "chart" else sheets.PERU
            on_air = before is not None and before.set == shot.set == "tv"
            shots.append({
                "name": f"{b + 1}.{s + 1}", "set": shot.set, "camera": shot.camera,
                "push": shot.push, "first": first, "frames": counts[b][s], "text": shot.text,
                "spot": sheet.spot(shot.place) if shot.place else None, "count": shot.count,
                "pins": [{"spot": sheets.AMERICAS.spot(sheets.PLACES[place]), "red": red,
                          "lands": place in landing} for place, red in standing.items()],
                "level": shot.level,
                "switch": on_air and bool(before and before.media) != bool(shot.media),
            })  # fmt: skip
            first += counts[b][s]
            before = shot
    return shots


def split(beat: Beat, voice: float) -> list[int]:
    """Share the beat's frames by weight, so picture and sound end together."""
    frames = round((voice + beat.hold) * FPS)
    total = sum(s.weight for s in beat.shots)
    edges, passed = [0], 0.0
    for shot in beat.shots:
        passed += shot.weight
        edges.append(round(frames * passed / total))
    return [b - a for a, b in zip(edges, edges[1:], strict=False)]


def develop(
    shot: Shot,
    plan: dict[str, object],
    films: dict[str, Path],
    white: float,
    tape: Path,
    work: Path,
) -> None:
    first, count, switch = int(str(plan["first"])), int(str(plan["frames"])), plan["switch"]
    if shot.media:
        pictures = footage(films[shot.media], shot, white, count, work / str(first))
    else:
        pictures = iter([drawn.card(shot.text)] * count)

    def keep(item: tuple[int, Image.Image]) -> None:
        n, picture = item
        static = max(1 - n / STATIC, 0.0) if switch else 0.0
        seen = received(np.asarray(picture), first + n, static=static)
        Image.fromarray(seen).save(tape / f"{first + n:05}.jpg", quality=95)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(keep, enumerate(pictures)))


def footage(
    film: Path, shot: Shot, white: float, count: int, folder: Path
) -> Iterator[Image.Image]:
    folder.mkdir()
    # The scan has a dark edge.
    look = f"fps={FPS},crop=iw*0.95:ih*0.95,scale={WIDTH}:{HEIGHT}:flags=lanczos,format=rgb24"
    if white < 1:
        look += f",curves=all='0/0.02 0.5/{0.42 * white:.3f} 1/{white}'"
    ffmpeg("-ss", shot.at, "-t", count / FPS + 0.3, "-i", film, "-vf", look, "-frames:v", count,
           folder / "%05d.png")  # fmt: skip
    letters = drawn.title(shot.text)
    for path in sorted(folder.glob("*.png")):
        with Image.open(path) as picture:
            picture.paste(letters, mask=letters)
            yield picture


def mix(
    episode: Episode,
    voices: list[Path],
    counts: list[list[int]],
    films: dict[str, Path],
    shots: list[dict[str, object]],
    work: Path,
) -> None:
    """The beats end to end, with the music under the voice."""
    parts, switches = [], iter(shots)
    for b, (beat, voice) in enumerate(zip(episode.beats, voices, strict=True)):
        bursts = [
            sum(counts[b][:s]) / FPS
            for s, plan in enumerate(next(switches) for _ in beat.shots)
            if plan["switch"]
        ]
        parts.append(beat_sound(beat, voice, counts[b], films, bursts, work / f"{b:02}.wav"))
    listing = work / "sound.txt"
    listing.write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
    target, music = episode.out / "sound.wav", episode.music
    if not music:
        ffmpeg("-f", "concat", "-i", listing, "-c", "copy", target)
        return
    track = cache() / "music" / music.file
    if not track.exists():
        raise SystemExit(f"download {music.title!r} from {music.page} to {track}")
    total = sum(map(sum, counts)) / FPS
    speech = ("-f", "concat", "-i", listing)
    tune = ("-stream_loop", -1, "-ss", music.at, "-t", total, "-i", track)
    # Voices and tracks arrive at any level, so each is brought to its own from what it measures.
    raise_speech = SPEECH - loudness(*speech)
    raise_tune = SPEECH - music.under - loudness(*tune)
    graph = (
        f"[0:a]volume={raise_speech:.2f}dB,asplit[said][key];"
        f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={raise_tune:.2f}dB,"
        f"afade=in:d=0.6,afade=out:st={total - 0.9}:d=0.9[tune];"
        "[tune][key]sidechaincompress=threshold=0.05:ratio=3:attack=30:release=500[under];"
        "[said][under]amix=inputs=2:normalize=0,alimiter=limit=0.84:level=0[mix]"
    )
    ffmpeg(*speech, *tune, "-filter_complex", graph, "-map", "[mix]", "-t", total, target)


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
            inputs += ["-f", "lavfi", "-t", length, "-i", "anoisesrc=c=brown:a=0.02"]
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
