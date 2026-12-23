"""A patient's temperature sheet on a table, and the pencil that draws the line on it."""

import math
from pathlib import Path

import bpy
from atlas import TABLE, WIDE, folded, printed, relief
from mathutils import Vector
from parts import FPS, Camera, Set, add, bring, label, lamp, surface, turned

# Where the drawn form has its first and last day and its lines for 36 and 40 degrees, as shares
# of the sheet: `CHART` in `sheets.py`.
FIRST, LAST, COOL, HOT = 0.9 / 8.6, 7.9 / 8.6, 5.6 / 6.6, 1.6 / 6.6
DAYS = 7
# An example, half a day apart: a fever of four days that drops.
FEVER = (37.0, 39.2, 38.9, 39.6, 39.1, 39.7, 39.2, 39.5, 38.9, 37.3, 36.9, 36.7, 36.9, 36.7, 36.8)
FINE = 24  # points between two readings


def build(scene: bpy.types.Scene, models: Path, out: Path, shots: list[dict]) -> Set:
    bring(scene, models, "wooden_table_02")[0].scale = (1.5, 1.2, 1)
    picture = bpy.data.images.load(str(out / "chart.png"))
    tall = WIDE * picture.size[1] / picture.size[0]
    add(scene, "form", folded(tall), printed(picture)).location.z = TABLE + 0.001

    def on(spot: tuple[float, float]) -> Vector:
        x, y = (spot[0] - 0.5) * WIDE, (0.5 - spot[1]) * tall
        return Vector((x, y, TABLE + 0.0013 + relief(x, y, tall)))

    def reading(share: float) -> Vector:
        """The line after that share of the days."""
        at = share * (len(FEVER) - 1)
        k = min(int(at), len(FEVER) - 2)
        heat = FEVER[k] + (FEVER[k + 1] - FEVER[k]) * (at - k)
        # No hand draws a ruled line.
        heat += 0.025 * math.sin(at * 9.1) * math.sin(at * 3.7)
        down = COOL + (HOT - COOL) * (heat - 36) / 4
        return on((FIRST + (LAST - FIRST) * share, down))

    lamp(scene, (-0.75, 0.55, TABLE + 0.42), (0, 0, TABLE), (1.0, 0.66, 0.36), power=15, size=0.07)
    lamp(scene, (0.9, -0.7, TABLE + 0.9), (0, 0, TABLE), (0.35, 0.5, 1.0), power=5, size=0.9)

    steps = (len(FEVER) - 1) * FINE
    line = bpy.data.curves.new("line", "CURVE")
    line.dimensions, line.bevel_depth, line.bevel_resolution = "3D", 0.0011, 2
    path = line.splines.new("POLY")
    path.points.add(steps)
    for k, point in enumerate(path.points):
        point.co = (*reading(k / steps), 1)
    add(scene, "line", line, surface("ink", (0.45, 0.02, 0.015), 0.7))
    stick = pencil(scene)

    tags = {}
    for shot in shots:
        if shot["text"] and shot["text"] not in tags:
            tag = tags[shot["text"]] = label(scene, shot["text"], 0.011)
            tag.location = on(shot["spot"]) + Vector((0, 0, 0.001))
            tag.rotation_euler.z = math.radians(2)

    middle, drop = on((0.5, 0.5)), reading(4.6 / DAYS)
    cameras = {
        "form": Camera(middle + Vector((0.02, -0.33, 0.37)), middle, 44, 5.6),
        "line": Camera(drop + Vector((0.035, -0.17, 0.15)), drop + Vector((0.012, 0.012, 0)),
                       44, 5.6),
    }  # fmt: skip

    def pose(shot: dict, n: int) -> None:
        start, end = shot["level"]
        share = start + (end - start) * n / max(shot["frames"] - 1, 1)
        line.bevel_factor_end = share
        for part in (stick, *stick.children):
            part.hide_render = start == end
        second = n / FPS
        lean = Vector((0.55 + 0.03 * math.sin(second * 7), 0.45, 1))
        stick.location = reading(share) + Vector((0, 0, 0.0008))
        stick.rotation_euler = lean.to_track_quat("Z", "Y").to_euler()

    return Set(scene, cameras, pose, labels={t: [tag, *tag.children] for t, tag in tags.items()})


def pencil(scene: bpy.types.Scene) -> bpy.types.Object:
    """Its point is at the origin."""
    lead = surface("lead", (0.45, 0.02, 0.015), 0.5)
    stick = add(scene, "pencil", turned("lead", [(0.0002, 0), (0.0011, 0.005)], 12), lead)
    wood = turned("wood", [(0.0011, 0.005), (0.0036, 0.019)], 24)
    paint = turned("paint", [(0.0036, 0.019), (0.0036, 0.165), (0.0001, 0.166)], 6)
    add(scene, "wood", wood, surface("wood", (0.55, 0.33, 0.16), 0.7)).parent = stick
    add(scene, "paint", paint, surface("paint", (0.42, 0.02, 0.015), 0.3)).parent = stick
    return stick
