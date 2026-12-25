"""Flat pieces cut from an outline: cards, the walls of a model, and still figures."""

import math

import bpy
from parts import Place, add, fibrous, surface

Point = tuple[float, float]
Outline = list[Point]

THICK = 0.0007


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


def stand(thing: bpy.types.Object, place: Place) -> bpy.types.Object:
    """Upright, with its face to the camera."""
    thing.location = place
    thing.rotation_euler = (math.pi / 2, 0, 0)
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
