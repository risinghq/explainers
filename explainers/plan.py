"""The shot list that the sets film: when each shot starts and what lies on its set by then."""

from dataclasses import dataclass, field

from explainers import sheets
from explainers.episode import FPS, Beat, Episode, Shot

Spot = tuple[float, float]
Plan = dict[str, object]

SHEETS = {"chart": sheets.CHART, "continent": sheets.AMERICAS}
EARLY = 0.12  # seconds before its word that a shot starts
SETTLES = 4.0  # seconds that a shot needs for the camera to move and rest
SINKS, RISES = 0.35, 0.55  # seconds from a picture to the dark, and from the dark to the next one
DARKENED = 0.2  # the most of a short shot that either may take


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
    first = 1
    before: Shot | None = None
    lay = ""

    for b, beat in enumerate(episode.beats):
        for s, shot in enumerate(beat.shots):
            lies = subject(beat, shot)
            stays = before is not None and before.set == shot.set and lay == lies
            held = stays and before is not None and view(before) == view(shot)
            frames = counts[b][s]
            moves = stays and not held and frames >= SETTLES * FPS
            travel = min(0.7 * frames / FPS, 2.8)

            if shot.clear or (shot.set == "cards" and not stays):
                tables[shot.set] = Table()
            table = tables.setdefault(shot.set, Table())
            slides = bool(shot.paper) and shot.paper not in table.papers[-1:]
            shots.append({
                "name": f"{b + 1}.{s + 1}", "set": shot.set, "camera": shot.camera,
                "first": first, "frames": frames, "text": shot.text, "count": shot.count,
                "marked": shot.marked, "level": shot.level, "travel": travel,
                "cut": not (held or moves), "rises": 0.0, "sinks": 0.0,
                "visit": shot.visit,
                # What a shot adds waits until the camera is nearly there and its paper lies still.
                "wait": min(max(0.6 * travel if moves else 0.25, 0.9 if slides else 0.0),
                            0.4 * frames / FPS),
                **(carded(episode, beat, shot, frames) if shot.set == "cards" else {}),
                **added(episode, table, shot, held, slides),
            })  # fmt: skip

            first += frames
            before, lay = shot, lies
            clear_away(tables[shot.set], shot)
    joined(shots)
    return shots


def joined(shots: list[Plan]) -> None:
    """Where the camera cannot move on to the next shot, one place sinks into the dark and the next
    one rises out of it. Each shot gets the seconds that it takes to rise and to sink."""
    for before, shot in zip([None, *shots], [*shots, None], strict=True):
        if before and shot and not shot["cut"]:
            continue
        if before:
            before["sinks"] = min(SINKS, DARKENED * int(str(before["frames"])) / FPS)
        if shot:
            shot["rises"] = min(RISES, DARKENED * int(str(shot["frames"])) / FPS)


def subject(beat: Beat, shot: Shot) -> str:
    """What the camera cannot leave without a cut: the portraits that lie there, or a month."""
    if shot.set == "cards":
        return " ".join(shot.people) or beat.by or shot.camera
    if shot.set == "house":
        # The inspector stands in the door, so the camera cannot walk out through it.
        return "door" if shot.camera in ("threshold", "arrival") else f"visit {shot.visit}"
    return ""


def clear_away(table: Table, shot: Shot) -> None:
    """What a shot took away is gone for the next one."""
    for place in shot.out:
        table.pins.pop(SHEETS.get(shot.set, sheets.PERU).spot(sheets.PLACES[place]), None)
    table.papers = [name for name in table.papers if name not in shot.off]
    table.marks = [mark for mark in table.marks if mark[0] not in shot.off]
    for at, texts in table.labels.items():
        table.labels[at] = [text for text in texts if text not in shot.off]


def view(shot: Shot) -> tuple[object, ...]:
    """What the camera looks at. While it stays the same, the camera rests."""
    if shot.paper:
        return shot.paper, shot.marks
    return shot.camera, shot.place if shot.camera in ("place", "hole") else None


def carded(episode: Episode, beat: Beat, shot: Shot, frames: int) -> Plan:
    """The portraits that lie on the cards, what their person says, and when that voice ends."""
    shown = shot.people or ((beat.by,) if beat.by else ())
    return {
        "people": [{"name": episode.people[k].name, "picture": f"person-{k}.png"} for k in shown],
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

    # The inspector comes back every month. Everything else happens once.
    acted = [act for act in shot.acts if act not in table.acts or act == "visit"]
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
