"""An episode file: its claims, its footage and its beats."""

import tomllib
from dataclasses import dataclass
from pathlib import Path

FPS = 24


@dataclass(frozen=True)
class Claim:
    title: str
    url: str
    quote: str


@dataclass(frozen=True)
class Footage:
    title: str
    page: str
    file: str
    license: str


@dataclass(frozen=True)
class Shot:
    """What the television shows: footage from a second of its source, a map, or else a card.

    `place` is a longitude and latitude the map travels to. `camera` names a move in studio.py.
    """

    media: str = ""
    at: float = 0.0
    map: bool = False
    place: tuple[float, float] | None = None
    text: str = ""
    weight: float = 1.0
    camera: str = "screen"


@dataclass(frozen=True)
class Beat:
    say: str
    shots: tuple[Shot, ...]
    claims: tuple[str, ...] = ()
    opinion: bool = False
    hold: float = 0.15


@dataclass(frozen=True)
class Episode:
    folder: Path
    question: str
    voice: str
    speed: float
    claims: dict[str, Claim]
    media: dict[str, Footage]
    beats: tuple[Beat, ...]

    @property
    def out(self) -> Path:
        return self.folder / "out"


def load(folder: Path) -> Episode:
    raw = tomllib.loads((folder / "episode.toml").read_text(encoding="utf-8"))
    beats = tuple(
        Beat(**{**b, "shots": tuple(Shot(**s) for s in b["shots"])}) for b in raw["beats"]
    )
    return Episode(
        folder=folder,
        question=raw["question"],
        voice=raw["voice"],
        speed=raw.get("speed", 1.0),
        claims={k: Claim(**v) for k, v in raw["claims"].items()},
        media={k: Footage(**v) for k, v in raw["media"].items()},
        beats=beats,
    )
