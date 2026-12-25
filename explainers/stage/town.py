"""Buildings of an old street on the north coast of Peru, in metres, as plain dark models.

High walls, tall doors with two leaves, and windows down to the knee behind a cage of iron bars.
"""

import math
from dataclasses import dataclass

import bpy
from cutouts import arched, box, cut, oval, stand
from night import DARK, PALE, PLAIN, WARM, Shine, block, glowing, pane, plain
from parts import Place, add, turned

FRONT = 7.0  # metres of street for each house
DEEP = 9.0
WALL = 0.4
DOOR = (1.0, 2.5, 3.1)  # its left edge, its right edge and its top
WINDOW = (4.1, 0.75, 5.7, 3.2)  # left, low, right, high


@dataclass(frozen=True)
class House:
    door: float  # the middle of its door
    leaves: tuple[bpy.types.Object, bpy.types.Object]
    window: Shine

    def open(self, share: float) -> None:
        """Both leaves turn into the house."""
        for leaf, side in zip(self.leaves, (1, -1), strict=True):
            leaf.rotation_euler.z = side * math.radians(82) * share


def house(scene: bpy.types.Scene, left: float, high: float, *, balcony: bool, yard: bool) -> House:
    """`yard` opens a second door at the back, and the night falls in through it."""
    wall = plain("wall", PLAIN)
    a, b, top = DOOR
    upper = [box(x, 5.3, x + 1.2, 7.4) for x in (1.2, 4.3)] if balcony else []
    holes = [box(a, 0, b, top), box(*WINDOW), *upper]
    outline = box(0, 0, FRONT, high)
    stand(cut(scene, "front", [outline, *holes], wall, WALL), (left, WALL / 2, 0))

    back = [box(4.4, 0, 5.6, 2.3)] if yard else []
    stand(cut(scene, "back", [outline, *back], wall, WALL), (left, DEEP, 0))
    for x in (left, left + FRONT - 0.2):
        block(scene, (x, WALL, 0), (x + 0.2, DEEP, high), wall)
    block(scene, (left, WALL, high - 0.7), (left + FRONT, DEEP, high - 0.5), wall)

    trimmed(scene, left, high)
    for one in (box(*WINDOW), *upper):
        framed(scene, left, one[0][0], one[0][1], one[2][0], one[2][1])
    framed(scene, left, a, 0.0, b, top)
    caged(scene, left)
    if balcony:
        railed(scene, left)

    leaves = tuple(leaf(scene, left + hinge, side, (b - a) / 2, top)
                   for hinge, side in ((a, 1), (b, -1)))  # fmt: skip
    lit = pane(scene, box(*WINDOW), (left, WALL - 0.05, 0), 16.0)
    # Unlit, a window shows the dark of the room and not the fog.
    shut = cut(scene, "shut", [box(*WINDOW)], plain("shut", 0.015), 0.01)
    stand(shut, (left, WALL, 0))
    return House(left + (a + b) / 2, leaves, lit)


def trimmed(scene: bpy.types.Scene, left: float, high: float) -> None:
    """A cornice along the roof and a plinth along the pavement."""
    trim = plain("trim", PLAIN * 1.5)
    for low, up, out in ((high - 0.35, high - 0.2, 0.22), (high - 0.2, high, 0.32)):
        block(scene, (left, -out, low), (left + FRONT, 0, up), trim)
    for start, end in ((0, DOOR[0] - 0.18), (DOOR[1] + 0.18, FRONT)):
        block(scene, (left + start, -0.07, 0), (left + end, 0, 0.55), trim)


def framed(
    scene: bpy.types.Scene, left: float, a: float, low: float, b: float, high: float
) -> None:
    wide, frame = 0.16, plain("frame", PALE)
    edge = box(a - wide, low - (wide if low else 0), b + wide, high + wide)
    stand(cut(scene, "frame", [edge, box(a, low, b, high)], frame, 0.10), (left, -0.05, 0))


def caged(scene: bpy.types.Scene, left: float) -> None:
    """The bars stand a hand's width out from the wall, on a sill and under a small roof."""
    a, low, b, high = WINDOW
    iron, out = plain("frame", PALE), 0.34
    block(scene, (left + a - 0.2, -out - 0.05, low - 0.16), (left + b + 0.2, 0, low), iron)
    block(scene, (left + a - 0.2, -out - 0.05, high), (left + b + 0.2, 0, high + 0.12), iron)

    count = 9
    for k in range(count):
        x = left + a + (b - a) * k / (count - 1)
        block(scene, (x - 0.014, -out, low), (x + 0.014, -out + 0.028, high), iron)
    middle = (low + high) / 2
    block(scene, (left + a, -out, middle), (left + b, -out + 0.03, middle + 0.05), iron)


def railed(scene: bpy.types.Scene, left: float) -> None:
    """A balcony along the upper floor."""
    wood, iron = plain("trim", PLAIN * 1.5), plain("frame", PALE)
    block(scene, (left + 0.6, -1.1, 4.55), (left + 6.4, 0, 4.72), wood)
    block(scene, (left + 0.6, -1.1, 5.55), (left + 6.4, -1.03, 5.63), wood)
    for k in range(24):
        x = left + 0.62 + 5.72 * k / 23
        block(scene, (x, -1.08, 4.72), (x + 0.03, -1.05, 5.55), iron)
    for x in (left + 0.6, left + 6.28):
        block(scene, (x, -1.1, 4.72), (x + 0.12, -0.98, 7.9), wood)
    block(scene, (left + 0.4, -1.3, 7.9), (left + 6.6, 0, 8.02), wood)


def leaf(
    scene: bpy.types.Scene, hinge: float, side: int, wide: float, high: float
) -> bpy.types.Object:
    """One half of a door, which turns on its outer edge. `side` is where the other half is."""
    near, far = sorted((0.0, side * (wide - 0.01)))
    door = block(scene, (near, 0, 0.02), (far, 0.06, high), plain("door", PLAIN * 0.8))
    door.location = (hinge, 0.12, 0)
    for low, up in ((0.25, 1.25), (1.45, 2.85)):
        panel = block(scene, (near + 0.13, -0.02, low), (far - 0.13, 0, up), plain("trim", 0.165))
        panel.parent = door
    return door


def surroundings(scene: bpy.types.Scene, start: float, end: float) -> None:
    """The road and its kerbs, the roofs across the street, and more roofs behind."""
    road, paving = plain("road", DARK), plain("paving", PLAIN * 1.4)
    wall = plain("wall", PLAIN)
    block(scene, (-400, -400, -0.3), (400, 400, -0.16), road)
    for near, far in ((-2.0, 60.0), (-60.0, -10.0)):
        block(scene, (start - 60, near, -0.2), (end + 60, far, 0.0), paving)

    for k in range(-3, 14):
        x, high = start + k * FRONT, 4.4 + (k * 7 % 5) * 0.3
        block(scene, (x, 12 + k % 3, 0), (x + FRONT - 0.05, 24, high + 0.8 + k % 2), wall)
        if x < end - 3 * FRONT:  # from there on, the square of the station is open
            block(scene, (x, -21, 0), (x + FRONT - 0.05, -12, high - 0.8), wall)
            block(scene, (x, -12.2, high - 0.8), (x + FRONT - 0.05, -12, high - 0.4), wall)


def station(scene: bpy.types.Scene, left: float) -> None:
    """The railway station: a hall with three arches, a gable and a clock."""
    wall, trim, wide = plain("wall", PLAIN), plain("trim", PLAIN * 1.5), 20.0
    outline = [(0, 0), (wide, 0), (wide, 6.4), (13.6, 6.4), (10, 9.4), (6.4, 6.4), (0, 6.4)]
    arches = [arched(x, 0, x + 3.4, 4.9) for x in (2.2, 8.3, 14.4)]
    clock = oval((10, 7.4), 0.72, 0.72)
    stand(cut(scene, "station", [outline, *arches, clock], wall, 0.6), (left, 0.3, 0))

    for x, low, right, high in [(2.2, 0, 5.6, 4.9), (8.3, 0, 11.7, 4.9), (14.4, 0, 17.8, 4.9)]:
        ring = [arched(x - 0.2, low, right + 0.2, high + 0.2), arched(x, low, right, high)]
        stand(cut(scene, "arch", ring, plain("frame", PALE), 0.12), (left, -0.06, 0))
    face = [oval((10, 7.4), 0.9, 0.9), clock]
    stand(cut(scene, "clock", face, plain("frame", PALE), 0.12), (left, -0.06, 0))
    stand(cut(scene, "dial", [clock], glowing("dial", WARM, 0.55), 0.01), (left, 0.3, 0))

    block(scene, (left - 0.2, -0.3, 6.2), (left + 6.4, 0, 6.5), trim)
    block(scene, (left + 13.6, -0.3, 6.2), (left + wide + 0.2, 0, 6.5), trim)
    block(scene, (left, 4.0, 0), (left + wide, 12, 6.2), wall)
    for x in (left, left + wide - 0.3):
        block(scene, (x, 0.5, 0), (x + 0.3, 4, 6.2), wall)


def bus(scene: bpy.types.Scene, front: float, side: float) -> None:
    """A small bus of the thirties that faces left. `side` is the edge that the camera sees."""
    paint, dark, wide = plain("bus", PLAIN * 2.2), plain("road", DARK), 2.1
    outline = [(0, 0.45), (6.6, 0.45), (6.6, 2.35), (6.3, 2.6), (1.7, 2.6), (1.35, 1.62),
               (0.2, 1.45), (0, 1.2)]  # fmt: skip
    panes = [box(x, 1.65, x + 0.72, 2.3) for x in (1.85, 2.75, 3.65, 4.55, 5.45)]
    body = [outline, *panes]
    stand(cut(scene, "bus", body, paint, wide), (front, side + wide / 2, -0.16))

    for x in (1.0, 5.4):
        for y in (side + 0.05, side + wide - 0.05):
            tyre = cut(scene, "tyre", [oval((x, 0.45), 0.45, 0.45)], dark, 0.24)
            stand(tyre, (front, y, -0.16))
            hub = cut(scene, "hub", [oval((x, 0.45), 0.2, 0.2)], plain("frame", PALE), 0.02)
            stand(hub, (front, y - 0.13, -0.16))


def belongings(scene: bpy.types.Scene, door: float) -> Place:
    """All that holds water in a house. Returns where the water of the barrel is."""
    clay, (x, y) = plain("clay", 0.2), (door + 1.55, 4.3)
    water = barrel(scene, x, y)

    jar = [(0.0, 0.0), (0.14, 0.0), (0.27, 0.3), (0.25, 0.52), (0.13, 0.68), (0.16, 0.76)]
    for at, size in (((x + 1.3, y + 1.4, 0), 1.25), ((x + 1.9, y + 0.7, 0), 0.9)):
        pot = add(scene, "jar", turned("jar", jar), clay)
        pot.location, pot.scale = at, (size,) * 3

    ring = [(0.31 + 0.11 * math.cos(a), 0.12 + 0.11 * math.sin(a))
            for a in (2 * math.pi * k / 16 for k in range(17))]  # fmt: skip
    tyre = add(scene, "tyre", turned("tyre", ring), plain("bus", PLAIN * 2.2))
    tyre.location, tyre.rotation_euler = (door - 0.9, 6.9, 0.1), (math.radians(72), 0, 0.3)
    return water


def barrel(scene: bpy.types.Scene, x: float, y: float) -> Place:
    """Returns where its water is."""
    staves = [(0.0, 0.0), (0.29, 0.0), (0.36, 0.2), (0.38, 0.38), (0.36, 0.56), (0.31, 0.74),
              (0.27, 0.74), (0.31, 0.5), (0.0, 0.5)]  # fmt: skip
    body = add(scene, "barrel", turned("barrel", staves), plain("bus", PLAIN * 2.2))
    body.location = (x, y, 0)
    for z in (0.16, 0.5):
        hoop = [(0.36, z), (0.385, z), (0.385, z + 0.05), (0.36, z + 0.05)]
        add(scene, "hoop", turned("hoop", hoop), plain("frame", PALE)).location = (x, y, 0)
    return x, y, 0.6
