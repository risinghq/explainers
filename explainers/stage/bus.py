"""A bus of the late thirties: a truck's bonnet and a wooden body, as they ran on the coast of Peru.

It is built around its own origin, the middle of its front on the ground, and faces left.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass

import bpy
from cutouts import cut, oval, stand
from parts import Place, add, solid, turned
from staged import DARK, PALE, PLAIN, RED, block, glowing, plain, ramp, shining, trail

LONG, HALF = 7.4, 1.02  # its length, and half its width
CAB = 1.75  # where the body begins, behind the bonnet
FLOOR, SILL, HEAD, ROOF = 0.55, 1.42, 2.12, 2.46
WHEELS = (1.0, 5.75)
TYRE = 0.46

ROAD = -0.16
FAR = 62.0  # metres away that the bus is when its shot starts
STOPS = 0.62  # the share of its act at which it stands still
AHEAD: Place = (1.0, 0.86, 0.58)


@dataclass(frozen=True)
class Bus:
    """The bus on its way, with the red line that it leaves behind."""

    parts: list[bpy.types.Object]
    body: bpy.types.Object
    lamps: list[bpy.types.Object]
    carried: bpy.types.Object
    path: Callable[[float], Place]
    line: Callable[[float], None]

    def show(self, share: float | None) -> None:
        """It drives in, slows down and stops, and then what it carried glows. Without a share it
        is not there."""
        for part in self.parts:
            part.hide_render = share is None
        if share is None:
            self.line(math.inf)
            return

        left = FAR * (1 - min(share / STOPS, 1.0)) ** 2
        x, y, z = self.path(left)
        behind = self.path(left + LONG)
        self.body.location = (x, y, z)
        self.body.rotation_euler.z = math.atan2(behind[1] - y, behind[0] - x)
        self.line(left + LONG)

        stopped = ramp((share - STOPS) / 0.2)
        for lamp in self.lamps:
            lamp.data.energy = 1500 * (1 - 0.6 * stopped)
        self.carried.data.energy = 6 + 160 * stopped


def bus(scene: bpy.types.Scene, stop: tuple[float, float]) -> Bus:
    """`stop` is where the middle of its front comes to rest."""
    body = add(scene, "bus", solid("bus", [], []))
    parts = [*coach(scene), *bonnet(scene), *wheels(scene)]
    lamps = headlights(scene, parts)
    carried = shining(scene, "carried", RED, 0.0, (4.6, 0, 1.75))
    for part in (*parts, *lamps, carried):
        part.parent = body

    def path(left: float) -> Place:
        """Where its front is, `left` metres before the stop. It draws in from the road's middle."""
        return stop[0] + left, stop[1] - 2.2 * ramp((left - 3) / 26), ROAD

    return Bus([*parts, *lamps, carried], body, lamps, carried, path, wake(scene, path))


def wake(scene: bpy.types.Scene, path: Callable[[float], Place]) -> Callable[[float], None]:
    """The red line on the road. It ends at the back of the bus, `left` metres before the stop."""
    start, end, steps = FAR + 40.0, LONG, 120
    way = [path(start + (end - start) * k / steps) for k in range(steps + 1)]
    line = trail(scene, [(x, y, ROAD + 0.05) for x, y, _ in way], RED, wide=0.10, strength=0.9)

    def drawn(left: float) -> None:
        line.show(0.0, (start - left) / (start - end) if left < start else 0.0)

    return drawn


def shell(
    scene: bpy.types.Scene,
    corners: tuple[float, float, float],
    round_by: float,
    rings: list[tuple[float, float]],
    material: bpy.types.Material,
) -> bpy.types.Object:
    """A box with round corners, seen from above, that goes up through `rings` of (inset, height).
    `corners` are its left end, its right end and half its width."""
    left, right, half = corners
    turns = 6
    points = []
    for inset, z in rings:
        radius = max(round_by - inset, 0.01)
        for middle_x, middle_y, first in (
            (right - inset - radius, half - inset - radius, 0.0),
            (left + inset + radius, half - inset - radius, 0.5),
            (left + inset + radius, -half + inset + radius, 1.0),
            (right - inset - radius, -half + inset + radius, 1.5),
        ):
            for k in range(turns + 1):
                a = math.pi * (first + 0.5 * k / turns)
                points.append((middle_x + radius * math.cos(a), middle_y + radius * math.sin(a), z))

    around = 4 * (turns + 1)
    faces: list[tuple[int, ...]] = [
        (i * around + k, i * around + (k + 1) % around,
         (i + 1) * around + (k + 1) % around, (i + 1) * around + k)
        for i in range(len(rings) - 1) for k in range(around)
    ]  # fmt: skip
    faces.append(tuple(reversed(range(around))))
    faces.append(tuple(range(len(points) - around, len(points))))

    mesh = solid("shell", points, faces)
    mesh.set_sharp_from_angle(angle=math.radians(35))
    return add(scene, "shell", mesh, material)


def domed(low: float, high: float, inset: float) -> list[tuple[float, float]]:
    """Rings from a straight side to a flat top, over a quarter of an oval."""
    turns = (math.pi / 2 * k / 7 for k in range(8))
    return [(inset * (1 - math.cos(a)), low + (high - low) * math.sin(a)) for a in turns]


def coach(scene: bpy.types.Scene) -> list[bpy.types.Object]:
    """The body: a side up to the windows, posts between them, a round roof and its rack."""
    paint, light = plain("bus", PLAIN * 1.7), plain("bus roof", PLAIN * 2.6)
    iron, seat = plain("frame", PALE), plain("seat", DARK)
    ends = (CAB, LONG, HALF)
    parts = [
        shell(scene, ends, 0.22, [(0.06, FLOOR - 0.12), (0.0, FLOOR), (0.0, SILL)], paint),
        shell(scene, (CAB - 0.02, LONG + 0.02, HALF + 0.02), 0.24,
              [(0.0, SILL - 0.05), (0.0, SILL)], light),
        shell(scene, (CAB - 0.12, LONG + 0.04, HALF + 0.05), 0.28,
              [(0.06, HEAD), (0.0, HEAD + 0.03), *domed(HEAD + 0.09, ROOF, 0.55)], light),
    ]  # fmt: skip

    along = [CAB + 0.06 + (LONG - CAB - 0.2) * k / 6 for k in range(7)]
    for side in (-1, 1):
        y = side * (HALF - 0.05)
        parts += [block(scene, (x, y - 0.035, SILL), (x + 0.08, y + 0.035, HEAD + 0.02), paint)
                  for x in along]  # fmt: skip
    for x in (CAB + 0.02, LONG - 0.1):
        parts += [block(scene, (x, y - 0.03, SILL), (x + 0.06, y + 0.03, HEAD + 0.02), paint)
                  for y in (-0.72, 0.0, 0.72)]  # fmt: skip

    parts += [block(scene, (x, y - 0.4, SILL - 0.2), (x + 0.1, y + 0.4, SILL + 0.22), seat)
              for x in (3.0, 3.95, 4.9, 5.85, 6.6) for y in (-0.5, 0.5)]  # fmt: skip

    low, high = ROOF - 0.12, ROOF + 0.14
    for y in (-0.62, 0.62):
        parts.append(block(scene, (2.7, y - 0.015, high), (6.9, y + 0.015, high + 0.03), iron))
        parts += [block(scene, (x, y - 0.012, low), (x + 0.024, y + 0.012, high), iron)
                  for x in (2.75, 4.1, 5.45, 6.85)]  # fmt: skip
    return parts


def bonnet(scene: bpy.types.Scene) -> list[bpy.types.Object]:
    """The engine under its cover, the grille, the bumper, and the fenders over the wheels."""
    paint, iron = plain("bus", PLAIN * 1.7), plain("frame", PALE)
    dark = plain("seat", DARK)
    parts = [
        shell(scene, (0.30, CAB + 0.1, 0.46), 0.14, [(0.0, 0.5), *domed(1.05, 1.42, 0.34)], paint),
        shell(scene, (0.22, 0.34, 0.40), 0.05, [(0.0, 0.55), *domed(1.05, 1.36, 0.05)], iron),
        block(scene, (0.205, -0.33, 0.62), (0.23, 0.33, 1.26), dark),
        shell(scene, (-0.02, 0.07, 0.98), 0.04, [(0.0, 0.42), (0.0, 0.56)], iron),
        shell(scene, (0.1, LONG - 0.1, 0.42), 0.05, [(0.0, 0.36), (0.0, 0.56)], dark),
    ]
    parts += [block(scene, (0.19, y - 0.012, 0.62), (0.215, y + 0.012, 1.26), iron)
              for y in (-0.24, -0.16, -0.08, 0.0, 0.08, 0.16, 0.24)]  # fmt: skip

    for side in (-1, 1):
        parts.append(fender(scene, WHEELS[0], side * 0.79, 0.44, paint))
        parts.append(fender(scene, WHEELS[1], side * (HALF + 0.05), 0.16, paint))
        near, far = sorted((side * 0.8, side * (HALF + 0.03)))
        parts.append(block(scene, (1.5, near, 0.38), (WHEELS[1] - 0.6, far, 0.44), dark))
    return parts


def fender(
    scene: bpy.types.Scene, x: float, y: float, wide: float, material: bpy.types.Material
) -> bpy.types.Object:
    """A strip bent over a wheel, longer behind than before it."""
    turns = [math.radians(-8 + 186 * k / 24) for k in range(25)]
    outer = [(0.62 * math.cos(a), 0.62 * math.sin(a)) for a in turns]
    inner = [(0.57 * math.cos(a), 0.57 * math.sin(a)) for a in reversed(turns)]
    strip = cut(scene, "fender", [[*outer, *inner]], material, wide)
    strip.data.bevel_depth = 0.018
    return stand(strip, (x, y, TYRE))


def wheels(scene: bpy.types.Scene) -> list[bpy.types.Object]:
    rubber, iron = plain("tyre", DARK * 0.6), plain("frame", PALE)
    outline = [
        (0.27, -0.10),
        (0.40, -0.11),
        (TYRE, -0.07),
        (TYRE, 0.07),
        (0.40, 0.11),
        (0.27, 0.10),
    ]
    disc = [(0.0, -0.05), (0.09, -0.05), (0.11, -0.01), (0.24, 0.02), (0.28, -0.07), (0.28, 0.07)]
    parts = []

    for x in WHEELS:
        for side in (-1, 1):
            y = side * (0.84 if x == WHEELS[0] else HALF - 0.04)
            tyre = add(scene, "tyre", turned("tyre", outline), rubber)
            hub = add(scene, "hub", turned("hub", disc), iron)
            for part in (tyre, hub):
                part.location = (x, y, TYRE)
                part.rotation_euler.x = -side * math.pi / 2
            parts += [tyre, hub]

    # The body has no holes for the back wheels, so a dark disc stands for each.
    for side in (-1, 1):
        arch = cut(scene, "arch", [oval((0, 0), 0.57, 0.57)], rubber, 0.02)
        parts.append(stand(arch, (WHEELS[1], side * (HALF + 0.004), TYRE)))
    return parts


def headlights(scene: bpy.types.Scene, parts: list[bpy.types.Object]) -> list[bpy.types.Object]:
    """Two round lamps on the front fenders. Returns the light that they throw on the road."""
    cup = [(0.0, 0.20), (0.07, 0.18), (0.12, 0.10), (0.14, 0.0), (0.125, -0.01)]
    glass, iron = glowing("headlight", AHEAD, 1.6), plain("frame", PALE)
    lamps = []

    for y in (-0.62, 0.62):
        shade = add(scene, "lamp", turned("lamp", cup), iron)
        lens = add(
            scene, "lens", turned("lens", [(0.0, -0.02), (0.08, -0.012), (0.125, 0.0)]), glass
        )
        for part in (shade, lens):
            part.location, part.rotation_euler.y = (0.34, y, 1.12), math.pi / 2
        parts += [shade, lens]

        light = bpy.data.lights.new("headlight", "SPOT")
        light.color, light.shadow_soft_size = AHEAD, 0.08
        light.spot_size, light.spot_blend = math.radians(56), 0.9
        beam = add(scene, "headlight", light)
        # A spot shines down its own axis. This turns it forward and a little to the road.
        beam.location, beam.rotation_euler = (0.18, y, 1.12), (0, math.radians(82), 0)
        lamps.append(beam)
    return lamps
