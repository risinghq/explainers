"""What people left in the street and in the house: stones, steps, wires, crates, a table, a sink.

These things make a place that somebody lives in. They stay darker than the figures, and none of
them glows, because a light in this film always means something.
"""

import math
import random

import bpy
from night import DARK, PALE, PLAIN, plain
from parts import Place, add, solid, turned
from town import DOOR, FRONT, WINDOW

Corners = tuple[Place, Place]

KERB = -2.0  # where the pavement ends and the road begins
ACROSS = -12.0  # the fronts of the houses on the other side
BOTTLE = [(0.0, 0.0), (0.04, 0.0), (0.04, 0.15), (0.014, 0.21), (0.014, 0.27), (0.0, 0.27)]
JAR = [(0.0, 0.0), (0.06, 0.0), (0.07, 0.1), (0.05, 0.15), (0.055, 0.17), (0.0, 0.17)]
POT = [(0.0, 0.0), (0.12, 0.0), (0.15, 0.16), (0.16, 0.17), (0.14, 0.17), (0.0, 0.15)]
BUCKET = [(0.0, 0.0), (0.12, 0.0), (0.17, 0.3), (0.16, 0.3), (0.115, 0.03), (0.0, 0.03)]


def blocks(
    scene: bpy.types.Scene, name: str, boxes: list[Corners], material: bpy.types.Material
) -> bpy.types.Object:
    """Many boxes as one model, each from its low corner to its high one."""
    points, faces = [], []
    for (a, b, c), (d, e, f) in boxes:
        k = len(points)
        points += [(x, y, z) for z in (c, f) for x, y in ((a, b), (d, b), (d, e), (a, e))]
        faces += [(k + 3, k + 2, k + 1, k), (k + 4, k + 5, k + 6, k + 7), (k, k + 1, k + 5, k + 4),
                  (k + 1, k + 2, k + 6, k + 5), (k + 2, k + 3, k + 7, k + 6),
                  (k + 3, k, k + 4, k + 7)]  # fmt: skip
    return add(scene, name, solid(name, points, faces, smooth=False), material)


def round_things(
    scene: bpy.types.Scene,
    outline: list[tuple[float, float]],
    places: list[Place],
    material: bpy.types.Material,
    size: float = 1.0,
) -> None:
    """The same turned thing at each of the places."""
    for place in places:
        thing = add(scene, "round", turned("round", outline, around=20), material)
        thing.location, thing.scale = place, (size,) * 3


def lived_in(scene: bpy.types.Scene, start: float, end: float) -> None:
    """The street from one end of the houses to the other, and the square of the station."""
    chance = random.Random(1940)
    paved(scene, start, end + 26, chance)
    for k in range(round((end - start) / FRONT)):
        threshold(scene, start + k * FRONT)
    opposite(scene, start - 3 * FRONT, end - 3 * FRONT)
    # Every second house has a pole. None stands between a camera and a door or a barrel.
    wired(scene, [start + at for at in (-10.7, 3.3, 17.3, 31.3, 46.9, 60.0, 74.0)])
    goods(scene, start, chance)
    square(scene, end + 2)


def paved(scene: bpy.types.Scene, start: float, end: float, chance: random.Random) -> None:
    """Slabs on the pavement and round-worn stones on the road, all a little uneven."""
    long, deep = 1.15, 0.66
    slabs = [
        ((start + k * long, KERB + 0.02 + row * deep, -0.02),
         (start + (k + 1) * long - 0.025, KERB + (row + 1) * deep, 0.006 + chance.random() * 0.012))
        for k in range(int((end - start) / long)) for row in range(3)
    ]  # fmt: skip
    blocks(scene, "slabs", slabs, plain("paving", PLAIN * 1.4))

    stones, wide, tall = [], 0.42, 0.30
    for row in range(int((KERB - ACROSS - 2) / tall)):
        for k in range(int((end - start + 10) / wide)):
            x, y = start - 10 + (k + row % 2 / 2) * wide, ACROSS + 2 + row * tall
            top = -0.145 + chance.random() * 0.03
            stones.append(((x, y, -0.2), (x + wide - 0.05, y + tall - 0.05, top)))
    blocks(scene, "stones", stones, plain("stone", DARK * 1.5))


def threshold(scene: bpy.types.Scene, left: float) -> None:
    """What a front has besides its door and window: a step, a lantern, a pipe from the roof, the
    number of the house and the holes that air its room."""
    a, b, top = DOOR
    trim, iron = plain("trim", PLAIN * 1.5), plain("frame", PALE)
    blocks(scene, "step", [((left + a - 0.25, -0.42, 0), (left + b + 0.25, 0, 0.13))], trim)

    middle = left + b + 0.62
    lantern = [
        ((middle - 0.02, -0.34, 2.86), (middle + 0.02, 0, 2.9)),
        ((middle - 0.13, -0.45, 2.72), (middle + 0.13, -0.19, 2.77)),
        ((middle - 0.10, -0.42, 2.34), (middle + 0.10, -0.22, 2.37)),
    ]
    for x in (-0.10, 0.08):
        for y in (-0.42, -0.24):
            lantern.append(((middle + x, y, 2.37), (middle + x + 0.02, y + 0.02, 2.72)))
    blocks(scene, "lantern", lantern, iron)

    pipe = [((left + 0.16, -0.15, 0.25), (left + 0.26, -0.05, 4.6))]
    pipe += [((left + 0.13, -0.17, z), (left + 0.29, 0, z + 0.05)) for z in (0.9, 2.3, 3.7)]
    blocks(scene, "pipe", pipe, trim)

    low = WINDOW[3] + 0.42
    plate = [((left + (a + b) / 2 - 0.17, -0.13, top + 0.24),
              (left + (a + b) / 2 + 0.17, 0, top + 0.44))]  # fmt: skip
    plate += [((left + 4.45 + k * 0.17, -0.02, low), (left + 4.55 + k * 0.17, 0, low + 0.22))
              for k in range(6)]  # fmt: skip
    blocks(scene, "plate", plate, trim)


def opposite(scene: bpy.types.Scene, start: float, end: float) -> None:
    """Doors and shutters on the houses across the street."""
    frames, boards, y = [], [], ACROSS
    for k in range(round((end - start) / FRONT)):
        left = start + k * FRONT
        for a, low, b, high in ((1.0, 0.0, 2.3, 2.8), (3.3, 0.9, 4.4, 2.7), (5.2, 0.9, 6.3, 2.7)):
            frames.append(((left + a - 0.14, y, low), (left + b + 0.14, y + 0.08, high + 0.14)))
            count = 6
            for n in range(count):
                x = left + a + (b - a) * n / count
                boards.append(((x + 0.01, y, low + 0.02), (x + (b - a) / count - 0.01, y + 0.11,
                                                          high)))  # fmt: skip
    blocks(scene, "frames", frames, plain("trim", PLAIN * 1.5))
    blocks(scene, "boards", boards, plain("door", PLAIN * 0.8))


def wired(scene: bpy.types.Scene, along: list[float]) -> None:
    """Wooden poles on the kerb, and the wires that hang between them."""
    wood, y, high = plain("pole", PLAIN * 0.7), KERB + 0.25, 7.6
    pole = [(0.0, 0.0), (0.13, 0.0), (0.085, high), (0.0, high)]
    round_things(scene, pole, [(x, y, 0) for x in along], wood)

    hooks = [(-0.75, high - 0.5), (-0.35, high - 0.5), (0.35, high - 0.5), (0.75, high - 0.5),
             (-0.45, high - 1.1), (0.45, high - 1.1)]  # fmt: skip
    arms, cups = [], []
    for x in along:
        for z, half in ((high - 0.62, 0.9), (high - 1.22, 0.6)):
            arms.append(((x - 0.12, y - half, z), (x - 0.03, y + half, z + 0.1)))
        cups += [((x - 0.1, y + aside - 0.025, z - 0.02), (x - 0.05, y + aside + 0.025, z + 0.08))
                 for aside, z in hooks]  # fmt: skip
    blocks(scene, "arms", arms, wood)
    blocks(scene, "cups", cups, plain("frame", PALE))

    for before, after in zip(along, along[1:], strict=False):
        for n, (aside, z) in enumerate(hooks):
            start, end = ((x - 0.07, y + aside, z + 0.06) for x in (before, after))
            hanging(scene, start, end, 0.45 + 0.06 * n)


def hanging(scene: bpy.types.Scene, start: Place, end: Place, sag: float) -> None:
    """A wire or a rope between two points."""
    curve = bpy.data.curves.new("wire", "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", 0.012, 1
    line, steps = curve.splines.new("POLY"), 14
    line.points.add(steps)

    for k, point in enumerate(line.points):
        t = k / steps
        x, y, z = (a + (b - a) * t for a, b in zip(start, end, strict=True))
        point.co = (x, y, z - sag * 4 * t * (1 - t), 1)
    add(scene, "wire", curve, plain("wire", 0.02))


def goods(scene: bpy.types.Scene, start: float, chance: random.Random) -> None:
    """Crates, pots with plants and a handcart, against the fronts and never before a door."""
    for house, side in ((0, 3.0), (2, 6.0), (4, 2.85), (7, 6.0)):
        x = start + house * FRONT + side
        crate(scene, (x, -0.75, 0.01), 0.58)
        if house != 4:
            crate(scene, (x + 0.05, -0.72, 0.6), 0.46)

    pots = [(start + k * FRONT + 3.3 + 0.42 * n, -0.42, 0.01) for k in (1, 3, 5) for n in range(2)]
    pots += [(start + k * FRONT + 1.2 + n, -0.8, 4.73) for k in (1, 6) for n in range(5)]
    round_things(scene, POT, pots, plain("clay", 0.2), 1.25)
    for place in pots:
        plant(scene, place, chance)
    cart(scene, (start + 4 * FRONT + 0.4, -3.3, -0.14))


def crate(scene: bpy.types.Scene, place: Place, side: float) -> None:
    """Boards with gaps between them, around posts."""
    x, y, z = place
    board, gap, thick = side / 4, 0.02, 0.02
    boards = [((x + 0.03, y + 0.03, z), (x + side - 0.03, y + side - 0.03, z + side - 0.08))]
    for k in range(4):
        low, up = z + k * board, z + (k + 1) * board - gap
        boards.append(((x, y, low), (x + side, y + thick, up)))
        boards.append(((x, y, low), (x + thick, y + side, up)))
        boards.append(((x + side - thick, y, low), (x + side, y + side, up)))
    blocks(scene, "crate", boards, plain("crate", PLAIN * 1.3))


def plant(scene: bpy.types.Scene, foot: Place, chance: random.Random) -> None:
    """Long leaves that rise from a pot and bend out."""
    points, faces = [], []
    for k in range(15):
        turn, high = 2.4 * k, 0.28 + 0.3 * chance.random()
        out, wide = 0.12 + 0.2 * chance.random(), 0.028
        along, aside = (math.cos(turn), math.sin(turn)), (-math.sin(turn), math.cos(turn))
        first = len(points)
        for t, share in ((0.0, 0.5), (0.5, 1.0), (1.0, 0.05)):
            reach, z = out * t * t + 0.02, 0.2 + high * t * (1.35 - 0.45 * t)
            points += [(along[0] * reach + aside[0] * wide * share * s,
                        along[1] * reach + aside[1] * wide * share * s, z)
                       for s in (-1, 1)]  # fmt: skip
        faces += [(first + n, first + n + 1, first + n + 3, first + n + 2) for n in (0, 2)]
    thing = add(scene, "plant", solid("plant", points, faces), plain("leaf", PLAIN * 0.9))
    thing.location = foot


def cart(scene: bpy.types.Scene, place: Place) -> None:
    """A handcart with two wheels, that rests on its handles."""
    wood = plain("crate", PLAIN * 1.3)
    boards = [((0, k * 0.2, 0.62), (1.7, k * 0.2 + 0.18, 0.66)) for k in range(5)]
    boards += [((0, y, 0.66), (1.7, y + 0.03, 0.92)) for y in (0.0, 0.95)]
    boards += [((1.7, y, 0.56), (2.6, y + 0.05, 0.62)) for y in (0.05, 0.88)]
    boards.append(((0.8, -0.1, 0.42), (0.86, 1.08, 0.48)))
    body = blocks(scene, "cart", boards, wood)

    rim = [(0.44, -0.025), (0.48, -0.025), (0.48, 0.025), (0.44, 0.025), (0.44, -0.025)]
    for y in (-0.08, 1.06):
        wheel = add(scene, "wheel", turned("wheel", rim), plain("frame", PALE))
        spokes = [((-0.45, -0.02, -0.015), (0.45, 0.02, 0.015)),
                  ((-0.02, -0.45, -0.015), (0.02, 0.45, 0.015))]  # fmt: skip
        cross = blocks(scene, "spokes", spokes, wood)
        for part in (wheel, cross):
            part.location, part.rotation_euler, part.parent = (
                (0.83, y, 0.47),
                (math.pi / 2, 0, 0),
                body,
            )
    body.location, body.rotation_euler.z = place, 0.12


def square(scene: bpy.types.Scene, left: float) -> None:
    """Steps before the station, benches between its arches, and trunks that wait for a cart."""
    trim, wood = plain("trim", PLAIN * 1.5), plain("crate", PLAIN * 1.3)
    steps = [((left + 1.4, -0.75, 0), (left + 18.6, 0, 0.28)),
             ((left + 1.1, -1.1, 0), (left + 18.9, 0, 0.14))]  # fmt: skip
    blocks(scene, "steps", steps, trim)

    benches = []
    for x in (left + 6.1, left + 12.2):
        benches += [
            ((x, -0.62 + k * 0.13, 0.72), (x + 1.7, -0.52 + k * 0.13, 0.76)) for k in range(3)
        ]
        benches += [
            ((x, -0.2, 0.9 + k * 0.16), (x + 1.7, -0.17, 1.02 + k * 0.16)) for k in range(2)
        ]
        benches += [((x + a, -0.62, 0.28), (x + a + 0.06, -0.17, 0.72)) for a in (0.1, 1.54)]
    blocks(scene, "benches", benches, wood)

    trunks = [((0, 0, 0), (0.95, 0.5, 0.5)), ((0.1, 0.05, 0.5), (0.8, 0.45, 0.82)),
              ((1.1, 0.05, 0), (1.75, 0.5, 0.4))]  # fmt: skip
    bands = [((x, y - 0.01, z), (x + 0.05, y, up)) for x, y, z, up in
             ((0.15, 0, 0, 0.5), (0.72, 0, 0, 0.5), (0.25, 0.05, 0.5, 0.82), (0.6, 0.05, 0.5, 0.82),
              (1.25, 0.05, 0, 0.4), (1.55, 0.05, 0, 0.4))]  # fmt: skip
    for part in (blocks(scene, "trunks", trunks, wood),
                 blocks(scene, "bands", bands, plain("frame", PALE))):  # fmt: skip
        part.location = (left + 0.1, -1.7, 0.01)


def furniture(scene: bpy.types.Scene, door: float) -> None:
    """The room behind the door at `door`: it cooks at the back, eats on the right, and dries its
    clothes in the yard."""
    tiled(scene, door - 1.55, door + 5.05)
    kitchen(scene, door)
    dining(scene, (door + 3.3, 3.3, 0))
    yard(scene, door + 2.2)
    round_things(
        scene, BUCKET, [(door + 0.75, 5.5, 0), (door + 4.0, 7.9, 0)], plain("tin", 0.2), 1.15
    )


def tiled(scene: bpy.types.Scene, left: float, right: float) -> None:
    """Cement tiles of two tones."""
    side = 0.4
    tones: tuple[list[Corners], list[Corners]] = ([], [])
    for row in range(21):
        for k in range(math.ceil((right - left) / side)):
            x, y = left + k * side, 0.4 + row * side
            tones[(k + row) % 2].append(
                ((x, y, -0.02), (x + side - 0.008, y + side - 0.008, 0.005))
            )
    blocks(scene, "tiles", tones[0], plain("tile", PLAIN * 1.5))
    blocks(scene, "tiles", tones[1], plain("dark tile", PLAIN * 0.6))


def kitchen(scene: bpy.types.Scene, door: float) -> None:
    """A brick stove with its pots, two shelves above it, and a sink beside the back door."""
    brick, wood, iron = plain("brick", PLAIN), plain("crate", PLAIN * 1.3), plain("frame", PALE)
    x, y = door - 1.0, 8.05
    rows = [
        ((x + k * 0.26 + row % 2 * 0.13, y, row * 0.12), (x + k * 0.26 + row % 2 * 0.13 + 0.24,
                                                         y + 0.75, row * 0.12 + 0.105))
        for row in range(7) for k in range(9) if row > 4 or k not in (3, 4, 5)
    ]  # fmt: skip
    blocks(scene, "stove", rows, brick)
    round_things(scene, POT, [(x + 0.5, y + 0.4, 0.84), (x + 1.6, y + 0.4, 0.84)], iron, 1.3)

    shelves = [((x, y + 0.45, z), (x + 2.6, y + 0.73, z + 0.04)) for z in (1.65, 2.15)]
    blocks(scene, "shelves", shelves, wood)
    round_things(scene, BOTTLE, [(x + 0.2 + 0.17 * k, y + 0.6, 1.69) for k in range(6)], iron)
    round_things(
        scene, JAR, [(x + 1.5 + 0.24 * k, y + 0.6, 1.69) for k in range(4)], plain("clay", 0.2)
    )
    round_things(scene, JAR, [(x + 0.3 + 0.36 * k, y + 0.6, 2.19) for k in range(6)], iron, 1.2)

    a, b = door + 4.15, door + 4.95
    sink = [((a, 8.25, 0.72), (b, 8.33, 0.95)), ((a, 8.72, 0.72), (b, 8.8, 0.95)),
            ((a, 8.25, 0.72), (a + 0.08, 8.8, 0.95)), ((b - 0.08, 8.25, 0.72), (b, 8.8, 0.95)),
            ((a, 8.25, 0.68), (b, 8.8, 0.76)), ((a + 0.1, 8.4, 0), (b - 0.1, 8.75, 0.68)),
            ((a + 0.37, 8.74, 0.95), (a + 0.42, 8.79, 1.35)),
            ((a + 0.37, 8.5, 1.31), (a + 0.42, 8.79, 1.35)),
            ((a + 0.37, 8.5, 1.23), (a + 0.42, 8.55, 1.35))]  # fmt: skip
    blocks(scene, "sink", sink, iron)


def dining(scene: bpy.types.Scene, place: Place) -> None:
    """A table with what is left of a meal, and two chairs."""
    wood, pale = plain("crate", PLAIN * 1.3), plain("frame", PALE)
    top = [((0, k * 0.2, 0.72), (1.5, k * 0.2 + 0.19, 0.76)) for k in range(4)]
    legs = [((x, y, 0), (x + 0.07, y + 0.07, 0.72)) for x in (0.05, 1.38) for y in (0.03, 0.69)]
    table = blocks(scene, "table", top + legs, wood)
    table.location = place

    for aside, y, turn in ((0.55, -0.35, 0.15), (0.75, 1.15, math.pi - 0.3)):
        chair = [((-0.21, -0.21, 0.43), (0.21, 0.21, 0.47))]
        chair += [
            ((a, b, 0), (a + 0.04, b + 0.04, 0.43)) for a in (-0.2, 0.16) for b in (-0.2, 0.16)
        ]
        chair += [((a, -0.21, 0.47), (a + 0.04, -0.17, 0.95)) for a in (-0.2, 0.16)]
        chair += [((-0.2, -0.21, z), (0.2, -0.18, z + 0.08)) for z in (0.65, 0.85)]
        seat = blocks(scene, "chair", chair, wood)
        seat.location, seat.rotation_euler.z = (place[0] + aside, place[1] + y, 0), turn

    plate = [(0.0, 0.0), (0.07, 0.0), (0.12, 0.02), (0.11, 0.025), (0.0, 0.01)]
    x, y = place[0], place[1]
    round_things(scene, plate, [(x + 0.4, y + 0.25, 0.76), (x + 0.95, y + 0.55, 0.76)], pale)
    round_things(scene, BOTTLE, [(x + 0.7, y + 0.42, 0.76), (x + 1.25, y + 0.3, 0.76)], pale)


def yard(scene: bpy.types.Scene, left: float) -> None:
    """Shirts and sheets on a rope, seen through the back door."""
    hanging(scene, (left - 1.5, 10.6, 2.2), (left + 3.5, 10.6, 2.2), 0.12)
    cloths = [((left + a, 10.59, low), (left + b, 10.61, 2.1))
              for a, b, low in ((0.3, 1.0, 0.8), (1.15, 1.6, 1.4), (1.75, 2.6, 0.95))]  # fmt: skip
    blocks(scene, "cloths", cloths, plain("cloth on a rope", PALE * 0.7))
