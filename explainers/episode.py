"""An episode file: its claims, its footage and its beats."""

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

FPS = 24


@dataclass(frozen=True)
class Claim:
    """`source` names it on the page of sources, in Spanish: who says it and in what year. `read` is
    the day a person found the quote in a scan or on a page that refuses programs."""

    title: str
    url: str
    quote: str
    source: str
    read: str = ""


@dataclass(frozen=True)
class Footage:
    title: str
    page: str
    file: str
    license: str
    source: str  # for the page of sources: its maker, or its archive, and its year
    # How bright its whites are shown: less if the scan burns out on the set, more if it is dark.
    white: float = 1.0


@dataclass(frozen=True)
class Paper:
    """A letter, a page or a photograph that lies on the table beside a map.

    `leaf` is the page of the PDF that shows and `pages` how many the original has, for the
    thickness of its pile. `wide` is its width in metres and `at` where its middle lies, from the
    middle of the map. `marks` are lines that a marker can draw over its words: left, right and the
    height of their foot, as shares of the sheet. With a fourth number, the height of their head,
    the pencil draws a ring around them. `over` is a sheet that lies on the pins of the map.
    `crop` keeps one part of a picture: its left, top, right and bottom, as shares. An account that
    exists only as a web page has no `file`: `words` are its paragraphs, which we set in type.
    """

    title: str
    page: str
    license: str
    source: str
    at: tuple[float, float]
    file: str = ""
    crop: tuple[float, ...] = ()
    words: tuple[str, ...] = ()
    leaf: int = 1
    pages: int = 1
    wide: float = 0.216
    turn: float = 0.0  # degrees
    photo: bool = False
    over: bool = False
    marks: dict[str, tuple[float, ...]] = field(default_factory=dict)


@dataclass(frozen=True)
class Shot:
    """A camera on a set. Both are in `stage/`.

    The camera cuts to a set and then moves from one of its shots to the next. What was put on a
    map or a chart stays there: pins, labels, papers and pencil lines. A shot that says `clear`
    finds the table empty again, so it must follow a shot on another set.

    `cue` is the word of the line on which the shot starts. Without one, the beat's shots share its
    time by `weight`.

    The television plays footage from a second of its source, and its text is the film's credit. The
    other sets show the text as a label. `place` is a longitude and latitude for the map's pin,
    or a day and a temperature for a label on the fever chart. `count` is how many candles burn. On
    a map, `free` and `back` name the places in `sheets.PLACES` where a white or a red pin lands:
    red is for the mosquito, and a `place` on the map of Peru gets a red one by itself. `routes`
    names lines in `sheets.ROUTES` that a pencil draws, dashed when the shot says `maybe`. With
    `boat`, a paper boat sails the shot's one route and draws it instead. `paper` looks at a paper,
    and `marks` highlights words on it. On boats and houses, `count` is how many stand there and
    `marked` how many get a pin. `level` is where something starts and ends: the water in the jar,
    as a share of full, or the line on the fever chart, as a share of the days. `push` is the share
    of the way to its subject that the camera travels, over the slow drift that it always has.
    `out` pulls the pins of places out and leaves their holes, `under` names red pins that were
    there without anyone seeing them, `off` takes papers and labels away, and `lit` leaves only the
    marked words of a paper in the light. `acts` names what happens on a set in the shot, and what
    has happened stays so.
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
    boat: bool = False
    paper: str = ""
    marks: tuple[str, ...] = ()
    cue: str = ""
    marked: int = 0
    level: tuple[float, float] | None = None
    push: float = 0.0
    acts: tuple[str, ...] = ()
    out: tuple[str, ...] = ()
    under: tuple[str, ...] = ()
    off: tuple[str, ...] = ()
    lit: bool = False
    weight: float = 1.0
    clear: bool = False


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
    is what the film says, in Spanish, when it speaks another language. `rest` is seconds in which
    nobody speaks and the music goes on, for a chapter's title or a pause.
    """

    shots: tuple[Shot, ...]
    say: str = ""
    plays: float = 0.0
    rest: float = 0.0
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
    papers: dict[str, Paper] = field(default_factory=dict)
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
        papers={k: Paper(**v) for k, v in raw.get("papers", {}).items()},
        music=Music(**raw["music"]) if "music" in raw else None,
    )
