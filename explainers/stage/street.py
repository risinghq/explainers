"""A street of Trujillo in 1940, at night, and the inside of one of its houses.

An inspector stands at one door after another, and a window lights up in each house they have seen.
Where the larvae are, the light is red. A red trail is the way that they came.
"""

from collections.abc import Callable
from pathlib import Path

import bpy
from night import (
    RED,
    WARM,
    WHITE,
    Figure,
    Tag,
    dark,
    figure,
    glowing,
    ramp,
    shining,
    tag,
    trail,
)
from parts import FPS, Camera, Place, Set, add, turned
from props import furniture, lived_in
from town import FRONT, House, barrel, belongings, bus, house, station, surroundings

HOUSES = 8
START = -HOUSES * FRONT / 2
END = -START
ENTERED = 3  # the house that the camera goes into
BALCONIES = (1, 6)
FOUND = (5, 6, 7)  # the houses beside the station
SEARCHED = 6  # the house with the barrel that the inspector looks into
BUS = (34.0, -5.6)  # its front, and the side of it that the camera sees

INSIDE = START + ENTERED * FRONT + 1.75  # the middle of the door that the camera goes through
CAMERAS = {
    "street": Camera((-13, -11, 4.6), (9, 0, 2.7), 28, 16, 0),
    "station": Camera((9, -18, 6.0), (24, 0, 2.9), 28, 16, -5),
    "arrival": Camera((25, -17, 4.6), (39, -4, 2.2), 28, 16, 0),
    "door": Camera((INSIDE - 3.4, -9.0, 3.2), (INSIDE + 0.9, 0, 1.7), 30, 16, 0),
    "room": Camera((INSIDE - 0.1, 1.0, 2.75), (INSIDE + 1.5, 4.9, 0.75), 23, 16, 0),
}
# What the tag of each camera points at, and the height of its letters.
NAMED: dict[str, tuple[Place, float]] = {
    "street": ((START + 5 * FRONT, -1.6, 5.0), 0.62),
    "station": ((31.5, -0.6, 6.5), 0.56),
    "arrival": ((BUS[0] + 3.0, BUS[1], 2.5), 0.62),
    "door": ((INSIDE, -0.6, 3.2), 0.3),
}


def build(scene: bpy.types.Scene, _models: Path, _out: Path, shots: list[dict]) -> Set:
    dark(scene)
    surroundings(scene, START, END)
    houses = [
        house(scene, START + k * FRONT, 8.4 if k in BALCONIES else 4.9 + (k * 3 % 4) * 0.2,
              balcony=k in BALCONIES, yard=k == ENTERED)
        for k in range(HOUSES)
    ]  # fmt: skip
    station(scene, END + 2)
    bus(scene, *BUS)
    lived_in(scene, START, END)

    callers = [caller(scene, k, one) for k, one in enumerate(houses)]
    finder = finding(scene, houses[SEARCHED].door + 1.9)
    enters = entry(scene)
    arrived = road(scene)
    inside = room(scene)
    tags = named(scene, shots)

    def pose(shot: dict, n: int) -> None:
        acts, second = shot["acts"], n / FPS
        share = n / max(shot["frames"] - 1, 1)
        found = progress(acts, "found", share)

        visit(houses, callers, shot, share)
        enters(shot, share)
        reveal(houses, found)
        finder.show(ramp(found * 3))
        arrived(progress(acts, "bus", share))
        # From the street, nobody is seen in the room before the camera is through the door.
        late = second - shot["wait"] if shot["camera"] == "room" else 0.0
        inside(late, "larvae" in acts)
        name(tags, shot, second)

    return Set(scene, CAMERAS, pose, bounces=3)


def progress(acts: dict, act: str, share: float) -> float:
    """How far an act is: it runs over its own shot, and later shots find it done."""
    if act not in acts:
        return 0.0
    return min(share * 1.15, 1.0) if acts[act] else 1.0


def caller(scene: bpy.types.Scene, k: int, one: House) -> Figure:
    """The inspector at the door of a house, or on the way to it. They stand in profile to the
    cameras, because from behind the outline of a person tells nothing."""
    if k % 2:
        place, pose, turn = (one.door + 0.35, -0.75, 0), "door", 125
    else:
        place, pose, turn = (one.door + 0.5, -1.5, 0), "walk", 120
    return figure(scene, pose, place, turn=turn, power=50)


def finding(scene: bpy.types.Scene, x: float) -> Figure:
    """The inspector with a hand in a barrel that stands against the front of a house."""
    barrel(scene, x - 0.64, -1.2)
    return figure(scene, "reach", (x, -1.2, 0), turn=180, power=50)


def visit(houses: list[House], callers: list[Figure], shot: dict, share: float) -> None:
    """At each house the inspector fades in, the door opens, they are gone, and a window lights."""
    acts, (start, end) = shot["acts"], shot.get("part", (0.0, 1.0))
    seen = (start + (end - start) * progress(acts, "visit", share)) * HOUSES
    seen = seen if "visit" in acts else 0.0

    for k, (one, person) in enumerate(zip(houses, callers, strict=True)):
        at = seen - k
        # Whoever is over the barrel of a house is not also shown on the way to its door.
        calls = acts.get("visit") and not ("found" in acts and k == SEARCHED)
        here = ramp(at / 0.2) * (1 - ramp((at - 0.55) / 0.2)) if calls else 0.0
        person.show(here)
        one.open(ramp((at - 0.45) / 0.35))
        one.window.show(WARM, ramp((at - 0.75) / 0.25))


def entry(scene: bpy.types.Scene) -> Callable[[dict, float], None]:
    """A short white line that slips through the door, where the inspector went in."""
    way = [(INSIDE - 0.1 + 0.9 * t * t, -0.7 + 4.2 * t, 1.15 + 0.25 * t * (1 - t))
           for t in (k / 24 for k in range(25))]  # fmt: skip
    line = trail(scene, way, WHITE, wide=0.035, strength=2.0)

    def enters(shot: dict, share: float) -> None:
        shown = shot["camera"] == "door" and shot["acts"].get("visit")
        at = (progress(shot["acts"], "visit", share) - 0.55) / 0.4 if shown else 0.0
        line.show(ramp(at * 1.4 - 0.4), ramp(at * 1.4))

    return enters


def reveal(houses: list[House], found: float) -> None:
    """The windows of the houses with larvae turn red, one after another."""
    for order, k in enumerate(FOUND):
        red = ramp(found * (len(FOUND) + 0.5) - order)
        if red:
            houses[k].window.show(RED, red)


def road(scene: bpy.types.Scene) -> Callable[[float], None]:
    """The way into the town, that ends at the bus with something red inside."""
    front, side = BUS
    way = []
    for k in range(41):
        share = k / 40
        aside = 2.6 * ramp(1 - share) - 1.0  # it swings in from the middle of the road
        way.append((front + 6.7 + 55 * (1 - share), side - aside, -0.08))
    line = trail(scene, way, RED, wide=0.12, strength=2.4)
    carried = shining(scene, "carried", RED, 0.0, (front + 3.6, side + 1.0, 1.9))

    def arrived(share: float) -> None:
        line.show(0.0, ramp(share / 0.7))
        carried.data.energy = 60 * ramp((share - 0.6) / 0.3)

    return arrived


def room(scene: bpy.types.Scene) -> Callable[[float, bool], None]:
    """The inspector over the barrel, seen from above the door. When there are larvae, the water is
    red."""
    x, y, z = belongings(scene, INSIDE)
    furniture(scene, INSIDE)
    looker = figure(scene, "search", (x - 0.72, y, 0), turn=10, power=45)
    shining(scene, "ceiling", (0.92, 1.0, 0.94), 90.0, (INSIDE + 1.6, 5.6, 3.6))
    shining(scene, "yard", (0.92, 1.0, 0.94), 140.0, (INSIDE + 3.2, 10.0, 3.2))

    surface = turned("water", [(0.0, z), (0.30, z)])
    water = add(scene, "water", surface, glowing("water", RED, 2.2))
    water.location = (x, y, 0)
    glow = shining(scene, "larvae", RED, 0.0, (x, y, z + 0.35))

    def inside(second: float, larvae: bool) -> None:
        looker.show(ramp((second - 0.3) / 0.7))
        red = ramp((second - 0.9) / 0.9) if larvae else 0.0
        water.hide_render = red <= 0
        glow.data.energy = 14 * red

    return inside


def named(scene: bpy.types.Scene, shots: list[dict]) -> dict[str, Tag]:
    """A tag for each text, at the place that its camera looks at."""
    return {
        shot["text"]: tag(
            scene, shot["text"], *NAMED[shot["camera"]], rise=1.6, eye=CAMERAS[shot["camera"]].eye
        )
        for shot in shots
        if shot["text"]
    }


def name(tags: dict[str, Tag], shot: dict, second: float) -> None:
    """A tag draws itself in its own shot, and is gone after it."""
    for text, one in tags.items():
        one.show((second - shot["wait"]) / 1.3 if text == shot["text"] else 0.0)
