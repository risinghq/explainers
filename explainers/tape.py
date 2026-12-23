"""What the sets need before the camera rolls: the shot list, the tape, the sheets and the sound."""

import json
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from itertools import groupby
from pathlib import Path

import numpy as np
from PIL import Image

from explainers import drawn, sheets
from explainers.broadcast import received
from explainers.drawn import HEIGHT, WIDTH
from explainers.episode import FPS, Beat, Episode, Music, Shot
from explainers.media import RATE, Sound, cache, download, duration, ffmpeg, loudness, samples

SPEECH = -16.0  # LUFS
UNDER = 24.0  # how far below the narrator a film murmurs, in loudness units
FADE = 0.25  # seconds
MURMUR = "highpass=f=180,lowpass=f=1100"
CLIP = "highpass=f=120,lowpass=f=7000"
STATIC = 4  # frames of static when the television goes from film to a card


def build(episode: Episode, voices: list[Path | None]) -> None:
    """Write out/shots.json, out/tape/00001.jpg on, the printed sheets and out/sound.wav."""
    tape = episode.out / "tape"
    shutil.rmtree(tape, ignore_errors=True)
    tape.mkdir(parents=True)
    films = {key: download(footage) for key, footage in episode.media.items()}
    counts = [
        split(b, duration(v) if v else b.plays) for b, v in zip(episode.beats, voices, strict=True)
    ]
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
        listed = [(beat, shot) for beat in episode.beats for shot in beat.shots]
        for (beat, shot), plan in zip(listed, shots, strict=True):
            if shot.set == "tv":
                white = episode.media[shot.media].white if shot.media else 1.0
                # A film that speaks has its credit above and its words below.
                letters = drawn.title(shot.text, beat.subtitle, top=beat.plays > 0)
                develop(shot, plan, films, white, letters, tape, Path(work))
        mix(episode, voices, counts, films, shots, Path(work))


def labelled(shot: Shot, before: Shot | None, standing: list[dict[str, object]]) -> None:
    """Keep the labels that lie on a set while the camera stays on it, and add the shot's own."""
    # What was stuck on the fever chart stays there. On the other sets a label belongs to its shot.
    if before is None or before.set != shot.set:
        standing.clear()
    elif shot.set != "chart":
        standing[:] = [tag for tag in standing if tag["text"] == shot.text]
    for tag in standing:
        tag["lands"] = None
    if shot.text and all(tag["text"] != shot.text for tag in standing):
        # The pin of a place goes in first.
        standing.append({"text": shot.text, "lands": 0.85 if shot.place else 0.45})


def planned(episode: Episode, counts: list[list[int]]) -> list[dict[str, object]]:
    shots: list[dict[str, object]] = []
    first, before = 1, None
    pins: dict[str, dict[tuple[float, float], bool]] = {}  # on each map, and whether each is red
    labels: list[dict[str, object]] = []
    for b, beat in enumerate(episode.beats):
        for s, shot in enumerate(beat.shots):
            sheet = {"chart": sheets.CHART, "continent": sheets.AMERICAS}.get(shot.set, sheets.PERU)
            stuck = pins.setdefault(shot.set, {})
            landing = {sheet.spot(sheets.PLACES[p]): False for p in shot.free}
            landing |= {sheet.spot(sheets.PLACES[p]): True for p in shot.back}
            if shot.place and shot.set == "map" and sheet.spot(shot.place) not in stuck:
                landing[sheet.spot(shot.place)] = True
            stuck |= landing
            labelled(shot, before, labels)
            on_air = before is not None and before.set == shot.set == "tv"
            shots.append({
                "name": f"{b + 1}.{s + 1}", "set": shot.set, "camera": shot.camera,
                "push": shot.push, "first": first, "frames": counts[b][s], "text": shot.text,
                "labels": [dict(tag) for tag in labels],
                "spot": sheet.spot(shot.place) if shot.place else None,
                "count": shot.count, "marked": shot.marked,
                "pins": [{"spot": spot, "red": red, "lands": spot in landing}
                         for spot, red in stuck.items()],
                "routes": [{"name": name, "maybe": shot.maybe,
                            "points": [sheet.spot((p[0], p[1])) for p in sheets.ROUTES[name]]}
                           for name in shot.routes],
                "level": shot.level,
                "switch": on_air and bool(before and before.media) != bool(shot.media),
            })  # fmt: skip
            first += counts[b][s]
            before = shot
    return shots


def split(beat: Beat, sound: float) -> list[int]:
    """Share the beat's frames by weight, so picture and sound end together."""
    frames = round((sound + beat.hold) * FPS)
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
    letters: Image.Image,
    tape: Path,
    work: Path,
) -> None:
    first, count, switch = int(str(plan["first"])), int(str(plan["frames"])), plan["switch"]
    if shot.media:
        pictures = footage(films[shot.media], shot.at, white, letters, count, work / str(first))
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
    film: Path, at: float, white: float, letters: Image.Image, count: int, folder: Path
) -> Iterator[Image.Image]:
    folder.mkdir()
    # The middle of a wide picture fills the television. The scan has a dark edge.
    wide = "min(iw\\,ih*4/3/sar)"
    look = f"fps={FPS},crop={wide}*0.95:ih*0.95,scale={WIDTH}:{HEIGHT}:flags=lanczos,format=rgb24"
    if white < 1:
        look += f",curves=all='0/0.02 0.5/{0.42 * white:.3f} 1/{white}'"
    elif white > 1:
        look += f",lutrgb=r=val*{white}:g=val*{white}:b=val*{white}"
    ffmpeg("-ss", at, "-t", count / FPS + 0.3, "-i", film, "-vf", look, "-frames:v", count,
           folder / "%05d.png")  # fmt: skip
    for path in sorted(folder.glob("*.png")):
        with Image.open(path) as picture:
            picture.paste(letters, mask=letters)
            yield picture


def mix(
    episode: Episode,
    voices: list[Path | None],
    counts: list[list[int]],
    films: dict[str, Path],
    shots: list[dict[str, object]],
    work: Path,
) -> None:
    """What is said, over the hum of the room and the music.

    A film is said when its beat plays it, with no music. Under the narrator it is a murmur behind
    a wall, because two voices at once cannot be followed.
    """
    total = sum(map(sum, counts))
    said, room = (np.zeros((round(total / FPS * RATE), 2), "f4") for _ in range(2))
    levels = {key: loudness("-i", film) for key, film in films.items()}
    voice = np.concatenate([samples("-i", v) for v in voices if v])
    raise_voice = SPEECH - measured(voice, work)
    plans, start = iter(shots), 0
    for beat, path, frames in zip(episode.beats, voices, counts, strict=True):
        if path:
            lay(said, samples("-i", path) * gain(raise_voice), start)
        elif beat.plays:
            speaks = beat.shots[0]
            clip = excerpt(films[speaks.media], speaks.at, beat.plays, CLIP)
            lay(said, clip * gain(SPEECH - measured(clip, work)), start)
        for shot, count in zip(beat.shots, frames, strict=True):
            if shot.media and not beat.plays:
                # Each excerpt fades over its neighbours, so no sound stops at a cut.
                clip = excerpt(films[shot.media], shot.at, count / FPS, MURMUR, spill=FADE)
                lay(room, clip * gain(SPEECH - UNDER - levels[shot.media]), start - FADE * FPS)
            if next(plans)["switch"]:
                snow = np.random.default_rng(start).normal(0, 0.03, (RATE * STATIC // FPS, 2))
                lay(room, faded(snow.astype("f4"), 0.02), start)
            start += count
    tune = np.zeros_like(said)
    if episode.music:
        accompany(tune, episode, counts, episode.music)
    for sound, name in ((said, "said"), (room, "room"), (tune, "tune")):
        keep(sound, work / f"{name}.wav")
    seconds = total / FPS
    graph = (
        "[0:a]asplit[said][key];"
        f"[2:a]afade=in:d=0.6,afade=out:st={seconds - 0.9}:d=0.9[tune];"
        "[tune][key]sidechaincompress=threshold=0.05:ratio=3:attack=30:release=500[under];"
        "[said][1:a][under]amix=inputs=3:normalize=0,alimiter=limit=0.84:level=0[mix]"
    )
    inputs = [part for name in ("said", "room", "tune") for part in ("-i", work / f"{name}.wav")]
    ffmpeg(*inputs, "-filter_complex", graph, "-map", "[mix]", "-t", seconds,
           episode.out / "sound.wav")  # fmt: skip


def accompany(tune: Sound, episode: Episode, counts: list[list[int]], music: Music) -> None:
    """Lay the music under the narrator. It stops while a film speaks, then goes on from there."""
    track = cache() / "music" / music.file
    if not track.exists():
        raise SystemExit(f"download {music.title!r} from {music.page} to {track}")
    stretches = [
        (plays, sum(sum(frames) for _, frames in group))
        for plays, group in groupby(
            zip(episode.beats, counts, strict=True), key=lambda item: item[0].plays > 0
        )
    ]
    needed = sum(frames for plays, frames in stretches if not plays) / FPS + FADE
    source = ("-stream_loop", -1, "-ss", music.at, "-t", needed, "-i", track)
    # Tracks arrive at any level, so each is brought to its own from what it measures.
    played = samples(*source) * gain(SPEECH - music.under - loudness(*source))
    spill = round(FADE * RATE)
    start = heard = 0
    for plays, frames in stretches:
        if not plays:
            first = max(round(heard / FPS * RATE) - spill, 0)
            clip = faded(played[first : round((heard + frames) / FPS * RATE) + spill], 2 * FADE)
            lay(tune, clip, start - min(FADE * FPS, heard))
            heard += frames
        start += frames


def excerpt(film: Path, at: float, seconds: float, tone: str, spill: float = 0.0) -> Sound:
    """The film's sound from a second on, with `spill` more at both ends, fading in and out."""
    early = min(spill, at)
    source = ("-ss", at - early, "-t", early + seconds + spill, "-i", film, "-af", tone)
    clip = faded(samples(*source), max(2 * spill, 0.12))
    missing = np.zeros((round((spill - early) * RATE), 2), "f4")
    return np.concatenate([missing, clip])


def faded(clip: Sound, seconds: float) -> Sound:
    steps = min(round(seconds * RATE), len(clip) // 2)
    ramp = np.sin(np.linspace(0, np.pi / 2, steps, dtype="f4"))[:, None]
    clip = clip.copy()
    clip[:steps] *= ramp
    clip[len(clip) - steps :] *= ramp[::-1]
    return clip


def lay(track: Sound, clip: Sound, frame: float) -> None:
    """Add a sound to the track from a frame on, without what falls off either end."""
    at = round(frame / FPS * RATE)
    clip = clip[max(-at, 0) :]
    at = max(at, 0)
    room = track[at : at + len(clip)]
    room += clip[: len(room)]


def gain(decibels: float) -> float:
    return float(10 ** (decibels / 20))


def measured(clip: Sound, work: Path) -> float:
    path = work / "measured.wav"
    keep(clip, path)
    return loudness("-i", path)


def keep(clip: Sound, path: Path) -> None:
    form = ("-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "-")
    command = ["ffmpeg", "-v", "error", "-y", *form, "-c:a", "pcm_f32le", str(path)]
    subprocess.run(command, input=clip.astype("f4").tobytes(), check=True)
