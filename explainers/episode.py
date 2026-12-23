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
    # How bright its whites are shown: less if the scan burns out on the set, more if it is dark.
    white: float = 1.0


@dataclass(frozen=True)
class Shot:
    """A camera on a set. Both are in `stage/`.

    The television plays footage from a second of its source, or else a card with the text. The
    other sets show the text as a label. `place` is a longitude and latitude for the map's pin,
    or a day and a temperature for a label on the fever chart. `count` is how many candles burn. On
    the continent, `free` and `back` name the places in `sheets.PLACES` where a white or a red pin
    lands, and it stays for the rest of the episode. `routes` names lines in `sheets.ROUTES` that a
    pencil draws, dashed when the shot says `maybe`. On boats and houses, `count` is how many stand
    there and `marked` how many get a pin. `level` is where something starts and ends: the
    water in the jar, as a share of full, the line on the fever chart, as a share of the days, or a
    route, as a share of its length.
    `push` is the share of the way to its subject that the camera travels: leave it at 0 unless the
    line asks for it.
    """

    set: str = "tv"
    camera: str = "screen"
    media: str = ""
    at: float = 0.0
    text: str = ""
    place: tuple[float, float] | None = None
    count: int = 0
    free: tuple[str, ...] = ()
    back: tuple[str, ...] = ()
    routes: tuple[str, ...] = ()
    maybe: bool = False
    marked: int = 0
    level: tuple[float, float] | None = None
    push: float = 0.0
    weight: float = 1.0


@dataclass(frozen=True)
class Music:
    """A track that may be used but not handed on, so the file stays in the cache."""

    title: str
    page: str
    license: str
    file: str
    at: float = 0.0
    under: float = 12.0  # how far below the narration it sits, in loudness units


@dataclass(frozen=True)
class Beat:
    """A line of the narrator, or `plays` seconds in which the first shot's film speaks instead.

    `tone` tells the voice how to say the line, in English, as an actor would be told. `subtitle`
    is what the film says, in Spanish, when it speaks another language.
    """

    shots: tuple[Shot, ...]
    say: str = ""
    plays: float = 0.0
    subtitle: str = ""
    tone: str = ""
    claims: tuple[str, ...] = ()
    opinion: bool = False
    hold: float = 0.15
    chapter: bool = False  # starts a new take of the voice


@dataclass(frozen=True)
class Episode:
    folder: Path
    question: str
    voice: str
    pace: float  # characters spoken in a second
    claims: dict[str, Claim]
    media: dict[str, Footage]
    beats: tuple[Beat, ...]
    music: Music | None = None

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
        pace=raw["pace"],
        claims={k: Claim(**v) for k, v in raw["claims"].items()},
        media={k: Footage(**v) for k, v in raw["media"].items()},
        beats=beats,
        music=Music(**raw["music"]) if "music" in raw else None,
    )
