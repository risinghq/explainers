"""Record what each voice says in a chapter as one take, then cut it into beats.

One take keeps the tone running across beats, and a changed line records only its own chapter again.
Needs ELEVENLABS_API_KEY.
"""

import base64
import hashlib
import json
import os
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from explainers.episode import Beat, Episode
from explainers.media import RATE, Sound, cache, ffmpeg, samples

API = "https://api.elevenlabs.io/v1/text-to-speech"
MODEL = "eleven_v3"
MARGIN = 0.06
FASTEST = 1.2  # a voice sped up more than this sounds hurried
SILENCE = 0.008  # the loudest sample in a pause of the voice
QUIET = 6  # hundredths of a second: longer than the stop inside a word


@dataclass(frozen=True)
class Take:
    """A beat's wav, with the silence around it trimmed, and the second of each shot's cue."""

    path: Path
    cues: tuple[float | None, ...]


def record(episode: Episode) -> list[Take | None]:
    """One take per beat, or None where a film speaks or nobody does."""
    folder = episode.out / "voice"
    folder.mkdir(parents=True, exist_ok=True)
    takes: list[Take | None] = [None] * len(episode.beats)
    for voice, spoken_by in parts(episode):
        lines = [f"[{beat.tone}] {beat.say}" if beat.tone else beat.say for _, beat in spoken_by]
        take, times = one_take(voice, " ".join(lines))
        cuts = opened(samples("-i", take), spans(lines, times))
        # The model keeps its own pace from take to take, so the narrator is brought to the
        # episode's. Whoever reads another person's words keeps their own.
        pace = sum(len(beat.say) for _, beat in spoken_by) / sum(end - start for start, end in cuts)
        tempo = min(max(episode.pace / pace, 1.0), FASTEST) if voice == episode.voice else 1.0
        first = 0
        for (number, beat), line, (start, end) in zip(spoken_by, lines, cuts, strict=True):
            path = folder / f"{number:02}.wav"
            ffmpeg("-ss", start, "-to", end, "-i", take, "-af", f"atempo={tempo:.3f}",
                   "-ar", 48000, "-ac", 2, path)  # fmt: skip
            spoken = times["character_start_times_seconds"][first + len(line) - len(beat.say) :]
            cues = tuple(None if at is None else (spoken[at] - start) / tempo for at in cued(beat))
            takes[number] = Take(path, cues)
            first += len(line) + 1
    return takes


def cued(beat: Beat) -> list[int | None]:
    """Where in the line each shot's cue begins, looked for after the cue before it."""
    found: list[int | None] = []
    after = 0
    for shot in beat.shots:
        if shot.cue:
            after = beat.say.index(shot.cue, after)
        found.append(after if shot.cue else None)
    return found


def parts(episode: Episode) -> list[tuple[str, list[tuple[int, Beat]]]]:
    """What each voice says in each chapter. A person without a voice is read by the narrator."""
    chapters: list[dict[str, list[tuple[int, Beat]]]] = []
    for number, beat in enumerate(episode.beats):
        if beat.chapter or not chapters:
            chapters.append({})
        if beat.say:
            reader = episode.people[beat.by].voice if beat.by else ""
            chapters[-1].setdefault(reader or episode.voice, []).append((number, beat))
    return [part for chapter in chapters for part in chapter.items()]


def spans(lines: list[str], times: dict[str, Any]) -> list[tuple[float, float]]:
    """When each line is spoken, from the times of its first and last characters.

    A tone in brackets is never spoken, so the line starts after it.
    """
    starts = times["character_start_times_seconds"]
    ends = times["character_end_times_seconds"]
    found, first = [], 0
    for line in lines:
        last = first + len(line) - 1
        said = first + (line.index("] ") + 2 if line.startswith("[") else 0)
        before = ends[first - 2] if first else 0.0
        found.append((max(starts[said] - MARGIN, before), ends[last] + MARGIN))
        first = last + 2
    return found


def opened(take: Sound, cuts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Move each start to where the sound begins: the model reports many words early or late."""
    step = RATE // 100
    peaks = np.abs(take[: len(take) // step * step]).reshape(-1, step * 2).max(axis=1)
    loud = peaks > SILENCE
    found, before = [], 0.0
    for start, end in cuts:
        at, first = int(start * 100), int(before * 100)
        while at > first and loud[max(at - QUIET, first) : at + 1].any():
            at -= 1
        while at < end * 100 and not loud[at : at + QUIET + 1].any():
            at += 1
        found.append((at / 100, end))
        before = end
    return found


def one_take(voice: str, text: str) -> tuple[Path, dict[str, Any]]:
    settings = {
        "stability": 0.5,
        "similarity_boost": 0.8,
    }
    asked = {"text": text, "model_id": MODEL, "voice_settings": settings}
    body = json.dumps(asked).encode()
    name = hashlib.sha256(voice.encode() + body).hexdigest()[:16]
    audio, times = cache() / f"{name}.mp3", cache() / f"{name}.json"
    if not times.exists():
        request = urllib.request.Request(
            f"{API}/{voice}/with-timestamps",
            data=body,
            headers={
                "xi-api-key": os.environ["ELEVENLABS_API_KEY"],
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(request, timeout=300) as answer:
            take = json.load(answer)
        audio.write_bytes(base64.b64decode(take["audio_base64"]))
        times.write_text(json.dumps(take["alignment"]), encoding="utf-8")
    return audio, json.loads(times.read_text(encoding="utf-8"))
