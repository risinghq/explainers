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
    holes: list[Spot] = field(default_factory=list)
    routes: dict[str, bool] = field(default_factory=dict)  # whether each is dashed
    labels: dict[object, list[str]] = field(default_factory=dict)  # by place, from the top down
    boats: list[str] = field(default_factory=list)  # the route that each sailed
    papers: list[str] = field(default_factory=list)
    marks: list[tuple[str, str]] = field(default_factory=list)
    acts: list[str] = field(default_factory=list)


def planned(episode: Episode, counts: list[list[int]]) -> list[Plan]:
    shots: list[Plan] = []
    tables: dict[str, Table] = {}
    first, still, frames = 1, 0, 0
    before: Shot | None = None
    lay = ""

    for b, beat in enumerate(episode.beats):
        for s, shot in enumerate(beat.shots):
            lies = subject(beat, shot)
            enters = before is not None and (before.camera, shot.camera) == ("door", "room")
            stays = before is not None and before.set == shot.set and (lay == lies or enters)
            held = stays and before is not None and view(before) == view(shot)
            still = still + frames if held else 0
            moves = stays and not held
            frames = counts[b][s]
            # On the television the camera has nothing to reach, so it takes the whole shot.
            travel = frames / FPS if shot.set == "tv" else min(0.8 * frames / FPS, 3.2)

            if shot.clear or (shot.set == "cards" and not stays):
                tables[shot.set] = Table()
            table = tables.setdefault(shot.set, Table())
            slides = bool(shot.paper) and shot.paper not in table.papers[-1:]
            shots.append({
                "name": f"{b + 1}.{s + 1}", "set": shot.set, "camera": shot.camera,
                "push": shot.push, "first": first, "frames": frames, "text": shot.text,
                "count": shot.count, "marked": shot.marked, "level": shot.level, "still": still,
                "travel": travel, "cut": not stays, "part": shot.part or (0.0, 1.0),
                # What a shot adds waits until the camera is nearly there and its paper lies still.
                "wait": min(max(0.6 * travel if moves else 0.25, 0.9 if slides else 0.0),
                            0.4 * frames / FPS),
                **(carded(episode, beat, shot, frames) if shot.set == "cards" else {}),
                **added(episode, table, shot, held, slides),
            })  # fmt: skip

            first += frames
            before, lay = shot, lies
            clear_away(tables[shot.set], shot)
    return shots


def subject(beat: Beat, shot: Shot) -> str:
    """What the camera cannot leave without a cut: the one card that lies there, or a room."""
    if shot.set == "cards":
        return shot.person or beat.by or shot.camera
    return "room" if shot.camera == "room" else ""


def clear_away(table: Table, shot: Shot) -> None:
    """What a shot took away is gone for the next one."""
    for place in shot.out:
        table.pins.pop(SHEETS.get(shot.set, sheets.PERU).spot(sheets.PLACES[place]), None)
    table.papers = [name for name in table.papers if name not in shot.off]
    table.marks = [mark for mark in table.marks if mark[0] not in shot.off]
    for at, texts in table.labels.items():
        table.labels[at] = [text for text in texts if text not in shot.off]


def view(shot: Shot) -> tuple[object, ...]:
    """What the camera looks at. While it stays the same, the camera only drifts."""
    if shot.paper:
        return shot.paper, shot.marks
    return shot.camera, shot.place if shot.camera in ("place", "hole") else None


def carded(episode: Episode, beat: Beat, shot: Shot, frames: int) -> Plan:
    """The portrait that lies on the cards, what its person says, and when their voice ends."""
    key = shot.person or beat.by
    if not key:
        return {"person": None, "quote": "", "said": 1.0}
    person = episode.people[key]
    return {
        "person": {"name": person.name, "picture": f"person-{key}.png" if person.portrait else ""},
        "quote": beat.say if beat.by else "",
        "said": 1 - beat.hold * FPS / frames,
    }


def added(episode: Episode, table: Table, shot: Shot, held: bool, slides: bool) -> Plan:
    """What the shot puts on its table, and what already lay there."""
    sheet = SHEETS.get(shot.set, sheets.PERU)
    spot = sheet.spot(shot.place) if shot.place else None
    landing = {sheet.spot(sheets.PLACES[p]): False for p in shot.free}
    landing |= {sheet.spot(sheets.PLACES[p]): True for p in shot.back}
    pinned = shot.set == "map" and shot.camera != "hole"  # that camera looks at what a pin left
    if spot and pinned and spot not in landing and spot not in table.pins:
        landing[spot] = True
    pulled = [sheet.spot(sheets.PLACES[p]) for p in shot.out]
    # A pin that stands is not put in again.
    landing = {at: red for at, red in landing.items() if at not in table.pins}
    table.pins |= landing

    drawn = [name for name in shot.routes if table.routes.get(name) != shot.maybe]
    table.routes |= dict.fromkeys(drawn, shot.maybe)

    where = spot or shot.camera
    lie = table.labels.get(where, [])
    stuck = bool(shot.text) and shot.text not in lie
    if stuck:
        # A label may not vanish while the camera looks at it, so the next one goes under it.
        table.labels[where] = [*(lie if held else []), shot.text]

    if slides:
        # One that lies lower in the pile is taken out of it.
        table.papers = [*(name for name in table.papers if name != shot.paper), shot.paper]
    drawn_over = () if shot.lit else shot.marks
    ruled = [(shot.paper, m) for m in drawn_over if (shot.paper, m) not in table.marks]
    table.marks += ruled

    # An inspector who has seen one stretch of the street goes on with the next.
    acted = [act for act in shot.acts if act not in table.acts or shot.part]
    table.acts += [act for act in acted if act not in table.acts]

    sailing = shot.routes if shot.boat else ()
    table.boats += sailing
    holes = [{"spot": p, "new": p in pulled} for p in dict.fromkeys([*table.holes, *pulled])]
    table.holes += [p for p in pulled if p not in table.holes]
    return {
        "spot": spot,
        "pins": [
            {"spot": p, "red": red, "new": p in landing, "out": p in pulled}
            for p, red in table.pins.items()
        ],
        "holes": holes,
        "off": shot.off,
        "lit": shot.marks if shot.lit else (),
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
        "boats": [{"route": name, "new": name in sailing} for name in table.boats],
        "acts": {act: act in acted for act in table.acts},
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
        "name": name, "picture": f"paper-{name}.png", "wide": paper.wide, "turn": paper.turn,
        "photo": paper.photo, "pages": paper.pages, "marks": paper.marks, "report": paper.page,
        "new": slides,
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
