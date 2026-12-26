"""A form with a column for each week, where a pencil makes one mark for each patient."""

import math
from pathlib import Path

import bpy
from atlas import WIDE, folded, relief
from mathutils import Vector
from parts import FPS, TABLE, Camera, Set, add, daylight, printed, table
from pencil import Line, hold, pencil

# The patients of the clinic in Iquitos, from the week of 25 March 1990.
PATIENTS = (7, 2, 0, 1, 11, 23, 50, 43, 31, 20, 19, 13)
# Where the drawn form has its columns and its foot, as shares: `WEEKS` in `sheets.py`.
FIRST, LAST, FOOT, HEAD = 0.6 / 13.2, 12.6 / 13.2, 7.4 / 8.8, 1.7 / 8.8
ROW = 5  # marks side by side
ROWS = 10


def build(scene: bpy.types.Scene, models: Path, out: Path, _shots: list[dict]) -> Set:
    table(scene, models)
    daylight(scene, 24)
    picture = bpy.data.images.load(str(out / "weeks.png"))
    tall = WIDE * picture.size[1] / picture.size[0]
    add(scene, "form", folded(tall), printed(picture)).location.z = TABLE + 0.001

    def on(right: float, down: float) -> Vector:
        x, y = (right - 0.5) * WIDE, (0.5 - down) * tall
        return Vector((x, y, TABLE + 0.0015 + relief(x, y, tall)))

    column, row = (LAST - FIRST) / len(PATIENTS), (FOOT - HEAD) / ROWS

    def mark(week: int, k: int) -> list[Vector]:
        """A short upright stroke. No two are the same."""
        slip = math.sin(week * 37 + k * 12.9898)
        right = FIRST + column * (week + 0.18 + 0.16 * (k % ROW) + 0.018 * slip)
        foot = FOOT - row * (k // ROW + 0.16 + 0.04 * math.sin(k * 5.1 + week))
        long = row * (0.66 + 0.07 * slip)
        return [on(right + 0.10 * column * slip * s, foot - long * (1 - s)) for s in SHARES]

    weeks = [
        [Line(scene, mark(week, k), 0.0013) for k in range(count)]
        for week, count in enumerate(PATIENTS)
    ]
    stick = pencil(scene)

    def view(week: float, high: float, far: float) -> Camera:
        look = on(FIRST + column * week, FOOT - row * high)
        return Camera(look + Vector((0.02, -0.66 * far, 0.75 * far)), look, 45, 7)

    cameras = {
        "start": view(2.0, 1.0, 0.20),
        "empty": view(2.6, 0.6, 0.17),
        "peak": view(6.0, 4.2, 0.36),
        "form": view(6.0, 5.2, 0.66),
    }

    def pose(shot: dict, n: int) -> None:
        start, end = shot["level"]
        second, whole = n / FPS, shot["frames"] / FPS
        share = min(max((second - shot["wait"]) / (whole * 0.9 - shot["wait"]), 0.0), 1.0)
        # Each week takes the same time, so an empty one is a wait.
        now, tip = start + (end - start) * share, None
        for week, lines in enumerate(weeks):
            made = min(max(now - week, 0.0), 1.0) * len(lines)
            for k, line in enumerate(lines):
                line.upto(min(max(made - k, 0.0), 1.0))
            if 0 < made < len(lines) and end > start:
                tip = lines[int(made)].at(made % 1)
        hold(stick, tip, second)

    return Set(scene, cameras, pose)


SHARES = [k / 6 for k in range(7)]
