"""One house in Trujillo in 1940, across the street from the station, seen by someone inside it.

It is morning. The room has no light but what comes in through its door and its window. The
inspector opens the same door month after month, and each time a jar full of water stands between
them and us.
"""

import math
from collections.abc import Callable
from pathlib import Path

import bpy
from bus import STOPS, bus
from parts import FPS, Camera, Place, Set, add, surface, turned
from props import BOTTLE, BUCKET, blocks, round_things, square, wired
from staged import PALE, RED, Tag, figure, glowing, morning, plain, ramp, shining, tag
from town import station
from worn import floor, jar, mud_wall, plank, pole

STREET = -12.0  # the outer face of the house, which looks towards +y
THICK = 0.55
INNER = STREET - THICK
LEFT, RIGHT, BACK = 35.6, 43.4, -19.9
HIGH = 3.5

DOOR = (37.5, 0.0, 38.75, 2.45)  # left, low, right, high
WINDOW = (40.55, 0.8, 42.05, 2.6)
JAR: Place = (40.75, -15.9, 0.0)
MOUTH = 0.92  # the height of its edge

CAMERAS = {
    "room": Camera((40.9, -18.7, 1.52), (39.4, -12, 1.25), 25, 11, 0),
    # Low enough for the water to mirror the window.
    "jar": Camera((40.52, -16.75, 1.29), (40.8, -15.85, 0.87), 34, 8, 0),
    "threshold": Camera((38.3, -13.15, 1.56), (37.9, -4.5, 1.62), 27, 11, 0),
    "arrival": Camera((38.3, -12.45, 1.56), (39.1, -4.5, 1.5), 27, 11, 0),
}
BUS = (34.2, -4.6)  # where the middle of its front stops, seen from the door
NAMED: dict[str, tuple[Place, float, float]] = {
    "room": ((38.6, -13.2, 2.25), 0.085, 0.4),
    "threshold": ((35.0, -1.5, 2.9), 0.25, 0.7),
    "arrival": ((41.95, -4.9, 0.0), 0.16, 0.5),
}
VISITS = 3  # months that differ in light and in what lies about
OPENS = 1.3  # seconds that the door takes


def build(scene: bpy.types.Scene, _models: Path, _out: Path, shots: list[dict]) -> Set:
    sun = morning(scene, [DOOR, WINDOW], STREET)
    shell(scene)
    street(scene)
    kept(scene)

    opens = door(scene)
    visitor = figure(scene, "door", (37.8, STREET + 0.35, 0), turn=-62)
    red = water(scene)
    moved = belongings(scene)
    coach = bus(scene, BUS)
    names = named(scene, shots)

    def pose(shot: dict, n: int) -> None:
        acts, share = shot["acts"], n / max(shot["frames"] - 1, 1)
        sun(shot["visit"])
        moved(shot["visit"])

        # The door is open when a shot finds it so. A visit opens it on the inspector.
        opening = (n / FPS - shot["wait"]) / OPENS if acts.get("visit") else 1.0
        opens(ramp(opening) if "visit" in acts or "open" in acts else 0.0)
        visitor.show("visit" in acts)
        red(progress(acts, "larvae", share))
        coach.show(progress(acts, "bus", share) if "bus" in acts else None)

        # The name of what the bus brought waits until the bus stands there.
        since = (share - STOPS) * shot["frames"] / FPS if acts.get("bus") else n / FPS
        for text, one in names.items():
            one.show((since - shot["wait"]) / 1.3 if text == shot["text"] else 0.0)

    return Set(scene, CAMERAS, pose, bounces=6)


def progress(acts: dict, act: str, share: float) -> float:
    """How far an act is: it runs over its own shot, and later shots find it done."""
    if act not in acts:
        return 0.0
    return min(share * 1.15, 1.0) if acts[act] else 1.0


def shell(scene: bpy.types.Scene) -> None:
    """Four mud walls, a floor of bricks, and a roof of poles and cane."""
    front = mud_wall(scene, (LEFT, 0, RIGHT, HIGH + 0.4), THICK, [DOOR, WINDOW], 0.30, 1)
    front.location.y = INNER
    back = mud_wall(scene, (LEFT, 0, RIGHT, HIGH + 0.4), 0.4, [], 0.30, 2)
    back.location.y = BACK - 0.4
    for x, seed in ((LEFT, 3), (RIGHT + 0.45, 4)):
        side = mud_wall(scene, (BACK - 0.4, 0, STREET, HIGH + 0.4), 0.45, [], 0.30, seed)
        side.location.x, side.rotation_euler.z = x, math.radians(90)
    floor(scene, (LEFT, BACK), (RIGHT, STREET + 0.1))
    earth = ((LEFT - 1, BACK - 1, -0.3), (RIGHT + 1, STREET, -0.045))
    blocks(scene, "earth", [earth], plain("earth", 0.04))

    x, k = LEFT + 0.35, 0
    while x < RIGHT:
        slip = math.sin(k * 12.99) * 0.07
        pole(scene, (x + slip, BACK, HIGH - 0.1), (x - slip, STREET, HIGH - 0.02), 0.075, k)
        x, k = x + 0.62, k + 1
    canes = [
        ((LEFT, BACK + 0.06 * n, HIGH + 0.05 + 0.008 * math.sin(n * 4.1)),
         (RIGHT, BACK + 0.06 * n + 0.05, HIGH + 0.09 + 0.008 * math.sin(n * 4.1)))
        for n in range(int((STREET - BACK) / 0.06))
    ]  # fmt: skip
    blocks(scene, "cane", canes, plain("cane", 0.12))
    blocks(scene, "roof", [((LEFT, BACK - 0.4, HIGH + 0.12), (RIGHT, STREET, HIGH + 0.3))],
           plain("mud", 0.06))  # fmt: skip

    bars(scene)


def bars(scene: bpy.types.Scene) -> None:
    """Iron bars that stand in the window, each a little out of line, and its worn wooden sill."""
    left, low, right, high = WINDOW
    iron, y = plain("iron", 0.05), STREET - 0.12
    for k in range(8):
        x = left + 0.1 + (right - left - 0.2) * k / 7 + math.sin(k * 7.7) * 0.012
        rod = add(scene, "bar", turned("bar", [(0.011, low - 0.05), (0.011, high + 0.05)], 8), iron)
        rod.location, rod.rotation_euler.y = (x, y, 0), math.sin(k * 5.1) * 0.006
    blocks(scene, "crossbar", [((left, y - 0.015, 1.72), (right, y + 0.015, 1.75))], iron)

    sill = plank(scene, (left - 0.08, low - 0.02, right + 0.08, low + 0.03), 0.36, 0.13, 9)
    sill.location.y = INNER - 0.06


def door(scene: bpy.types.Scene) -> Callable[[float], None]:
    """A door of old planks on one side. Shut, it still lets lines of light in."""
    left, _, right, high = DOOR
    hinge = add(scene, "hinge", bpy.data.meshes.new("hinge"))
    hinge.location = (left + 0.02, INNER + 0.05, 0)

    wide, count = right - left - 0.04, 5
    for k in range(count):
        a, b = wide * k / count, wide * (k + 1) / count - 0.012
        low = 0.035 + 0.02 * abs(math.sin(k * 3.7))
        plank(scene, (a, low, b, high - 0.03), 0.035, 0.10, 20 + k).parent = hinge
    for z in (0.4, 1.95):
        batten = plank(scene, (0.03, z, wide - 0.05, z + 0.13), 0.03, 0.09, 30 + z)
        batten.location.y, batten.parent = -0.03, hinge

    for side in ((left - 0.12, 0, left + 0.01, high + 0.1), (right - 0.01, 0, right + 0.12, high)):
        plank(scene, side, 0.14, 0.12, side[0]).location.y = INNER + 0.08
    lintel = plank(scene, (left - 0.25, high - 0.01, right + 0.25, high + 0.15), 0.2, 0.10, 41)
    lintel.location.y = INNER - 0.02

    def opens(share: float) -> None:
        hinge.rotation_euler.z = -math.radians(5 + 88 * share)

    return opens


def street(scene: bpy.types.Scene) -> None:
    """What can be seen from the house: the road, the poles, and the station in the morning mist."""
    ground = [((-200, -10.0, -0.3), (300, 300, -0.16)), ((-200, STREET, -0.3), (300, -10.0, 0.0)),
              ((-200, -2.0, -0.3), (300, 0.4, 0.0))]  # fmt: skip
    blocks(scene, "ground", ground, plain("road", 0.13))
    station(scene, 30.0)
    square(scene, 30.0)
    wired(scene, [2.0, 17.5, 33.9, 48.0, 64.0])


def kept(scene: bpy.types.Scene) -> None:
    """What never moves: the jar that the story is about and its stand, a shelf, a bench."""
    jar(scene, JAR, MOUTH, 0.34, 0.19, 5)
    for k, (x, y) in enumerate(((-0.23, -0.2), (0.24, -0.17), (0.02, 0.26))):
        stone = turned("stone", [(0.0, -0.03), (0.11, -0.03), (0.13, 0.03), (0.08, 0.07)], 9)
        thing = add(scene, "stone", stone, plain("stone", 0.10))
        thing.location, thing.rotation_euler.z = (JAR[0] + x, JAR[1] + y, 0), k * 1.3
    jar(scene, (42.55, -13.6, 0), 0.74, 0.29, 0.15, 6)
    jar(scene, (42.95, -14.4, 0), 0.52, 0.22, 0.13, 7)

    shelf = plank(scene, (0, 1.62, 1.7, 1.66), 0.24, 0.12, 50)
    shelf.location, shelf.rotation_euler.z = (LEFT + 0.03, -14.0, 0), math.radians(-90)
    y = [-14.2, -14.33, -14.52, -14.61, -15.1, -15.42]
    round_things(scene, BOTTLE, [(LEFT + 0.14, at, 1.66) for at in y], plain("glass", 0.08))

    for x, z, seed in ((0, 0.42, 51), (0, 0.0, 52), (1.55, 0.0, 53)):
        size = (0, z, 1.7, z + 0.05) if z else (x + 0.05, 0, x + 0.11, 0.42)
        part = plank(scene, size, 0.3, 0.13, seed)
        part.location, part.rotation_euler.z = (LEFT + 0.1, -13.3, 0), math.radians(-88)


def belongings(scene: bpy.types.Scene) -> Callable[[int], None]:
    """What a family moves about: a chair, a bucket, a hat and a cloth on their pegs. Each month
    finds them somewhere else, so the same room is seen on another day."""
    seat = chair(scene)
    pail = add(scene, "pail", turned("pail", BUCKET, 24), plain("tin", 0.22))
    pail.scale = (1.15,) * 3
    cloth = hung(scene)

    chairs = [((39.75, -13.15), 2.9), ((37.0, -15.9), 0.7), ((39.4, -13.7), -2.3)]
    pails = [(39.55, -16.35), (42.2, -14.9), (41.75, -16.0)]
    cloths = [(39.35, 1.75), (40.05, 1.70), (39.6, 1.78)]

    def moved(month: int) -> None:
        k = min(month, VISITS - 1)
        seat.location, seat.rotation_euler.z = (*chairs[k][0], 0), chairs[k][1]
        pail.location = (*pails[k], 0)
        cloth.location = (cloths[k][0], INNER - 0.05, cloths[k][1])

    return moved


def chair(scene: bpy.types.Scene) -> bpy.types.Object:
    """A low chair of round sticks with a seat of straw."""
    seat = add(scene, "chair", bpy.data.meshes.new("chair"))
    legs = [(-0.2, -0.18, 0.44), (0.2, -0.18, 0.44), (-0.18, 0.18, 0.92), (0.18, 0.18, 0.92)]
    for k, (x, y, high) in enumerate(legs):
        lean = 0.05 if high > 0.5 else 0.0
        pole(scene, (x, y, 0), (x * 0.97, y + lean, high), 0.019, 60 + k).parent = seat

    rungs = [(0.2, 0.62), (0.215, 0.76), (0.23, 0.88), (-0.18, 0.2), (0.18, 0.2)]
    for k, (y, z) in enumerate(rungs):
        pole(scene, (-0.19, y, z), (0.19, y, z + 0.008 * (k % 2)), 0.014, 70 + k).parent = seat
    straw = [((-0.21, -0.2 + 0.027 * k, 0.425 + 0.004 * (k % 2)), (0.21, -0.175 + 0.027 * k, 0.45))
             for k in range(15)]  # fmt: skip
    blocks(scene, "straw", straw, plain("straw", 0.24)).parent = seat
    return seat


def hung(scene: bpy.types.Scene) -> bpy.types.Object:
    """A cloth on a nail: it falls in folds from one point."""
    points, faces, wide, long = [], [], 25, 16
    for j in range(long + 1):
        down = j / long
        for i in range(wide):
            across = i / (wide - 1) - 0.5
            fold = 0.035 * math.sin(across * 21 + 1.2 * down) * (0.3 + down)
            half = 0.07 + 0.36 * math.sqrt(down)
            points.append((across * half * 1.2, -0.05 + fold,
                           -0.72 * down - 0.13 * abs(across) * down))  # fmt: skip
    for j in range(long):
        for i in range(wide - 1):
            a = j * wide + i
            faces.append((a, a + 1, a + wide + 1, a + wide))
    mesh = bpy.data.meshes.new("cloth")
    mesh.from_pydata(points, [], faces)
    mesh.shade_smooth()
    return add(scene, "cloth", mesh, plain("cloth", PALE * 0.8))


def water(scene: bpy.types.Scene) -> Callable[[float], None]:
    """The water in the jar. It is dark, until there are larvae in it."""
    x, y, _ = JAR
    level = MOUTH * 0.95
    disc = turned("water", [(0.0, level), (0.172, level)])
    add(scene, "water", disc, surface("water", (0.01, 0.01, 0.01), 0.02)).location = (x, y, 0)

    living = larvae(scene, 0.16)
    living.location = (x, y, level + 0.002)
    glow = shining(scene, "larvae", RED, 0.0, (x, y, level + 0.05))
    glow.data.shadow_soft_size = 0.03
    glow.visible_glossy = False  # or the water shows a lamp
    strength = living.active_material.node_tree.nodes["Emission"].inputs["Strength"]

    def red(share: float) -> None:
        living.hide_render = share <= 0
        strength.default_value = 1.6 * ramp(share)
        glow.data.energy = 1.6 * ramp(share)

    return red


def larvae(scene: bpy.types.Scene, wide: float) -> bpy.types.Object:
    """Larvae that hang under the surface, each a short bent line, all over a round mouth."""
    curve = bpy.data.curves.new("larvae", "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", 0.0014, 1
    for k in range(46):
        # The golden angle spreads them without rows, and the sines break its pattern.
        away = wide * math.sqrt((k + 0.5) / 46) * (0.93 + 0.07 * math.sin(k * 5.3))
        about, turn = k * 2.39996 + 0.3 * math.sin(k * 3.1), k * 1.9
        bend, long = 0.9 * math.sin(k * 7.7), 0.013 + 0.005 * math.sin(k * 2.7)

        line = curve.splines.new("POLY")
        line.points.add(6)
        px, py = away * math.cos(about), away * math.sin(about)
        for step, point in enumerate(line.points):
            point.co, point.radius = (px, py, 0, 1), 1.5 - step * 0.17
            heading = turn + bend * step / 3
            px, py = px + long / 6 * math.cos(heading), py + long / 6 * math.sin(heading)
    return add(scene, "larvae", curve, glowing("larvae", RED, 1.6))


def named(scene: bpy.types.Scene, shots: list[dict]) -> dict[str, Tag]:
    """A tag for each text, on what its camera looks at."""
    tags = {}
    for shot in shots:
        if shot["text"]:
            foot, high, rise = NAMED[shot["camera"]]
            tags[shot["text"]] = tag(
                scene, shot["text"], foot, high, rise=rise, eye=CAMERAS[shot["camera"]].eye
            )
    return tags
