"""People and things cut from one sheet of card, that stand on their lower edge.

A person has no face and one colour, so nobody takes them for a likeness. Red stays with the
mosquito.
"""

import math
from dataclasses import dataclass

import bpy
from parts import Place, add, fibrous, surface

Point = tuple[float, float]
Outline = list[Point]

THICK = 0.0007
WHITE: Place = (0.80, 0.76, 0.68)
BLUE: Place = (0.10, 0.27, 0.50)


@dataclass(frozen=True)
class Person:
    """A cut-out whose parts turn on their joints: the legs at the hip, the arm at the shoulder."""

    body: bpy.types.Object
    legs: tuple[bpy.types.Object, bpy.types.Object]
    arm: bpy.types.Object

    def parts(self) -> list[bpy.types.Object]:
        return [self.body, *self.body.children_recursive]

    def step(self, stride: float) -> None:
        """`stride` counts steps. Between whole steps the legs are apart."""
        swing = math.radians(24) * math.sin(math.pi * stride)
        self.legs[0].rotation_euler.z, self.legs[1].rotation_euler.z = swing, -swing


def card(name: str, colour: Place) -> bpy.types.Material:
    """One sheet of coloured card, shared by everything cut from it."""
    known = bpy.data.materials.get(name)
    if known:
        return known
    material = surface(name, colour, 0.85)
    fibrous(material)
    return material


def cut(
    scene: bpy.types.Scene,
    name: str,
    outlines: list[Outline],
    material: bpy.types.Material,
    thick: float = THICK,
) -> bpy.types.Object:
    """A flat piece. Every outline after the first is a hole in it."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions, curve.fill_mode = "2D", "BOTH"
    curve.extrude = thick / 2

    for outline in outlines:
        line = curve.splines.new("POLY")
        line.points.add(len(outline) - 1)
        for point, (x, y) in zip(line.points, outline, strict=True):
            point.co = (x, y, 0, 1)
        line.use_cyclic_u = True

    return add(scene, name, curve, material)


def stand(thing: bpy.types.Object, place: Place, turn: float = 0.0) -> bpy.types.Object:
    """Upright on the table, with its face to the camera."""
    thing.location = place
    thing.rotation_euler = (math.pi / 2, 0, math.radians(turn))
    return thing


def box(left: float, low: float, right: float, high: float) -> Outline:
    return [(left, low), (right, low), (right, high), (left, high)]


def oval(middle: Point, across: float, up: float, points: int = 40) -> Outline:
    turns = (2 * math.pi * k / points for k in range(points))
    return [(middle[0] + across * math.cos(a), middle[1] + up * math.sin(a)) for a in turns]


def arched(left: float, low: float, right: float, high: float) -> Outline:
    """A door or a window with a round top."""
    middle, half = (left + right) / 2, (right - left) / 2
    turns = (math.pi * k / 16 for k in range(17))
    top = [(middle + half * math.cos(a), high - half + half * math.sin(a)) for a in turns]
    return [(left, low), (right, low), *top]


def limb(start: Point, end: Point, wide: float, narrow: float) -> Outline:
    """A strip with round ends, `wide` at its start and `narrow` at its end."""
    along = math.atan2(end[1] - start[1], end[0] - start[0])

    def cap(middle: Point, radius: float, first: float) -> Outline:
        turns = (first + math.pi * k / 10 for k in range(11))
        return [(middle[0] + radius * math.cos(a), middle[1] + radius * math.sin(a)) for a in turns]

    return [*cap(end, narrow, along - math.pi / 2), *cap(start, wide, along + math.pi / 2)]


def person(
    scene: bpy.types.Scene, colour: str, tall: float, *, hat: bool = False, bent: bool = False
) -> Person:
    """Someone seen from the side, looking right. `bent` leans over to look into something."""
    material = card(colour, {"white": WHITE, "blue": BLUE}[colour])
    lean = 0.62 if bent else 0.05

    def along(up: float, out: float = 0.0) -> Point:
        """A point of the upper body: `up` from the hip, `out` in front of the spine."""
        x = up * math.sin(lean) + out * math.cos(lean)
        return x * tall, (0.48 + up * math.cos(lean) - out * math.sin(lean)) * tall

    def piece(outline: Outline, joint: Point = (0, 0)) -> bpy.types.Object:
        moved = [(x - joint[0], y - joint[1]) for x, y in outline]
        thing = cut(scene, "person", [moved], material)
        thing.location = (*joint, 0)
        return thing

    coat = [along(-0.10, -0.085), along(-0.12, 0.10), along(0.10, 0.075), along(0.30, 0.085),
            along(0.36, 0.03), along(0.36, -0.05), along(0.28, -0.085),
            along(0.08, -0.07)]  # fmt: skip
    body = piece(coat)
    head = [piece(oval(along(0.445, 0.02), 0.052 * tall, 0.064 * tall))]
    head.append(piece(limb(along(0.34, -0.005), along(0.42, 0.01), 0.032 * tall, 0.03 * tall)))
    if hat:
        brim = limb(along(0.485, -0.075), along(0.475, 0.115), 0.010 * tall, 0.008 * tall)
        head.append(piece(brim))
        head.append(piece([along(0.485, -0.045), along(0.482, 0.075), along(0.555, 0.06),
                           along(0.565, 0.015), along(0.555, -0.035)]))  # fmt: skip

    hip = (0.0, 0.46 * tall)
    legs = []
    for _ in range(2):
        leg = piece(limb(hip, (0.0, 0.035 * tall), 0.058 * tall, 0.030 * tall), hip)
        shoe = cut(scene, "person", [limb((0, 0), (0.075 * tall, -0.008 * tall),
                                          0.026 * tall, 0.018 * tall)], material)  # fmt: skip
        shoe.location, shoe.parent = (0, -0.43 * tall, 0), leg
        legs.append(leg)

    shoulder = along(0.30, 0.0)
    hand = (shoulder[0] + 0.24 * tall, shoulder[1] - 0.20 * tall)
    arm = piece(limb(shoulder, hand, 0.036 * tall, 0.022 * tall), shoulder)

    for thing in (*head, *legs, arm):
        thing.parent = body
    # Pieces in one plane would flicker where they overlap.
    for k, thing in enumerate(head):
        thing.location.z = THICK * (0.3 * k - 0.6)
    # The near leg and the arm lie on the coat, as separate pieces of card would.
    arm.location.z, legs[0].location.z, legs[1].location.z = THICK * 1.5, THICK, -THICK
    return Person(body, (legs[0], legs[1]), arm)
