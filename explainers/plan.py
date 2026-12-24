"""The shot list that the sets film: when each shot starts and what lies on its set by then."""

from dataclasses import dataclass, field

from explainers import sheets
from explainers.episode import FPS, Beat, Episode, Shot

Spot = tuple[float, float]
Plan = dict[str, object]

SHEETS = {"chart": sheets.CHART, "continent": sheets.AMERICAS}
EARLY = 0.12  # seconds before its word that a shot starts


@dataclass
class Table:
    """What was put on a set so far. A shot adds to it or clears it whole."""

    pins: dict[Spot, bool] = field(default_factory=dict)  # whether each is red
    routes: dict[str, bool] = field(default_factory=dict)  # whether each is dashed
    labels: dict[object, list[str]] = field(default_factory=dict)  # by place, from the top down
    boats: dict[str, float] = field(default_factory=dict)  # how far each sailed on its route
    papers: list[str] = field(default_factory=list)
    marks: list[tuple[str, str]] = field(default_factory=list)


def planned(episode: Episode, counts: list[list[int]]) -> list[Plan]:
    shots: list[Plan] = []
    tables: dict[str, Table] = {}
    first, still, frames = 1, 0, 0
    before: Shot | None = None
    for b, beat in enumerate(episode.beats):
        for s, shot in enumerate(beat.shots):
            stays = before is not None and before.set == shot.set
            held = stays and before is not None and view(before) == view(shot)
            still = still + frames if held else 0
            moves = stays and not held
            frames = counts[b][s]
            # On the television the camera has nothing to reach, so it takes the whole shot.
            travel = frames / FPS if shot.set == "tv" else min(0.8 * frames / FPS, 3.2)
            if shot.clear:
                tables[shot.set] = Table()
            table = tables.setdefault(shot.set, Table())
            slides = bool(shot.paper) and shot.paper not in table.papers
            shots.append({
                "name": f"{b + 1}.{s + 1}", "set": shot.set, "camera": shot.camera,
                "push": shot.push, "first": first, "frames": frames, "text": shot.text,
                "count": shot.count, "marked": shot.marked, "level": shot.level, "still": still,
                "travel": travel, "source": source(episode, beat, shot),
                # What a shot adds waits until the camera is nearly there and its paper lies still.
                "wait": min(max(0.6 * travel if moves else 0.25, 0.9 if slides else 0.0),
                            0.4 * frames / FPS),
                "switch": stays and shot.set == "tv" and before is not None
                          and bool(before.media) != bool(shot.media),
                **added(episode, table, shot, held),
            })  # fmt: skip
            first += frames
            before = shot
    return shots


def source(episode: Episode, beat: Beat, shot: Shot) -> str:
    """What the screen credits: the thing in the picture, or else whoever says what is told."""
    if shot.paper:
        return episode.papers[shot.paper].source
    if shot.media:
        return episode.media[shot.media].source
    return " · ".join(dict.fromkeys(episode.claims[c].source for c in beat.claims))


def view(shot: Shot) -> tuple[object, ...]:
    """What the camera looks at. While it stays the same, the camera only drifts."""
    if shot.paper:
        return shot.paper, shot.marks
    return shot.camera, shot.place if shot.camera == "place" else None


def added(episode: Episode, table: Table, shot: Shot, held: bool) -> Plan:
    """What the shot puts on its table, and what already lay there."""
    sheet = SHEETS.get(shot.set, sheets.PERU)
    spot = sheet.spot(shot.place) if shot.place else None
    landing = {sheet.spot(sheets.PLACES[p]): False for p in shot.free}
    landing |= {sheet.spot(sheets.PLACES[p]): True for p in shot.back}
    if spot and shot.set == "map" and spot not in table.pins:
        landing[spot] = True
    table.pins |= landing

    drawn = [name for name in shot.routes if table.routes.get(name) != shot.maybe]
    table.routes |= dict.fromkeys(drawn, shot.maybe)

    where = spot or shot.camera
    lie = table.labels.get(where, [])
    stuck = bool(shot.text) and shot.text not in lie
    if stuck:
        # A label may not vanish while the camera looks at it, so the next one goes under it.
        table.labels[where] = [*(lie if held else []), shot.text]

    slides = bool(shot.paper) and shot.paper not in table.papers
    if slides:
        table.papers.append(shot.paper)
    ruled = [(shot.paper, m) for m in shot.marks if (shot.paper, m) not in table.marks]
    table.marks += ruled

    if shot.boat:
        table.boats[shot.boat] = shot.sails[1]
    return {
        "spot": spot,
        "pins": [{"spot": p, "red": red, "new": p in landing} for p, red in table.pins.items()],
        "routes": [
            {"name": name, "maybe": maybe, "new": name in drawn,
             "points": [sheet.spot((p[0], p[1])) for p in sheets.ROUTES[name]]}
            for name, maybe in table.routes.items()
        ],
        "labels": [
            {"text": text, "row": row, "new": stuck and at == where and text == shot.text}
            for at, texts in table.labels.items()
            for row, text in enumerate(texts)
        ],
        "boats": [
            {"route": name, "sails": shot.sails if name == shot.boat else (end, end)}
            for name, end in table.boats.items()
        ],
        "paper": shot.paper,
        "marks": shot.marks,
        "papers": [lying(episode, name, slides and name == shot.paper) for name in table.papers],
        "ruled": [
            {"paper": paper, "mark": mark, "line": episode.papers[paper].marks[mark],
             "new": (paper, mark) in ruled}
            for paper, mark in table.marks
        ],
    }  # fmt: skip


def lying(episode: Episode, name: str, slides: bool) -> Plan:
    paper = episode.papers[name]
    return {
        "name": name, "picture": f"paper-{name}.png", "wide": paper.wide, "at": paper.at,
        "turn": paper.turn, "photo": paper.photo, "new": slides,
    }  # fmt: skip


def split(beat: Beat, sound: float, cues: tuple[float | None, ...]) -> list[int]:
    """The frames of each shot, so that picture and sound end together.

    A shot with a cue starts on its word. The others share the time between by weight.
    """
    frames = round((sound + beat.hold) * FPS)
    fixed = {0: 0, len(beat.shots): frames}
    for k, cue in enumerate(cues):
        if k and cue is not None:
            fixed[k] = min(max(round((cue - EARLY) * FPS), 1), frames - 1)
    edges = []
    for a, b in zip(sorted(fixed), sorted(fixed)[1:], strict=False):
        weights = [shot.weight for shot in beat.shots[a:b]]
        for k in range(b - a):
            share = sum(weights[:k]) / sum(weights)
            edges.append(round(fixed[a] + (fixed[b] - fixed[a]) * share))
    edges.append(frames)
    return [b - a for a, b in zip(edges, edges[1:], strict=False)]
