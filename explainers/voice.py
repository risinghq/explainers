"""Record each chapter of the script as one take, then cut it into beats.

One take keeps the tone running across beats. Each take is asked for with the chapter before it as
context, so a changed line records its own chapter and the next one again. Needs ELEVENLABS_API_KEY.
"""

import base64
import hashlib
import json
import os
import urllib.request
from pathlib import Path
from typing import Any

from explainers.episode import Episode
from explainers.media import cache, ffmpeg

API = "https://api.elevenlabs.io/v1/text-to-speech"
MODEL = "eleven_multilingual_v2"
MARGIN = 0.06


def record(episode: Episode) -> list[Path]:
    """One wav per beat, with the silence around it trimmed."""
    folder = episode.out / "voice"
    folder.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    before = ""
    for lines in chapters(episode):
        text = " ".join(lines)
        take, times = one_take(episode, text, before)
        for start, end in spans(lines, times):
            path = folder / f"{len(paths):02}.wav"
            ffmpeg("-ss", start, "-to", end, "-i", take, "-ar", 48000, "-ac", 2, path)
            paths.append(path)
        before = text
    return paths


def chapters(episode: Episode) -> list[list[str]]:
    found: list[list[str]] = []
    for beat in episode.beats:
        if beat.chapter or not found:
            found.append([])
        found[-1].append(beat.say)
    return found


def spans(lines: list[str], times: dict[str, Any]) -> list[tuple[float, float]]:
    """When each line is spoken, from the times of its first and last characters."""
    starts = times["character_start_times_seconds"]
    ends = times["character_end_times_seconds"]
    found, first = [], 0
    for line in lines:
        last = first + len(line) - 1
        before = ends[first - 1] if first else 0.0
        found.append((max(starts[first] - MARGIN, before, 0.0), ends[last] + MARGIN))
        first = last + 2
    return found


def one_take(episode: Episode, text: str, before: str) -> tuple[Path, dict[str, Any]]:
    settings = {"stability": 0.4, "similarity_boost": 0.8, "style": 0.3, "speed": episode.speed}
    asked = {"text": text, "model_id": MODEL, "voice_settings": settings}
    if before:
        asked["previous_text"] = before
    body = json.dumps(asked).encode()
    name = hashlib.sha256(episode.voice.encode() + body).hexdigest()[:16]
    audio, times = cache() / f"{name}.mp3", cache() / f"{name}.json"
    if not times.exists():
        request = urllib.request.Request(
            f"{API}/{episode.voice}/with-timestamps",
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
