"""Letters, reports and photographs that slide onto the table beside a map and stay there."""

import math
from pathlib import Path

import bpy
from mathutils import Matrix, Vector, noise
from parts import Camera, add, printed, solid

LANDS = 0.75  # seconds from the edge of the table to its place
ACROSS, UP = 72, 96


class Paper:
    """A sheet at rest. `on` finds a spot on it, given as shares right and down."""

    def __init__(
        self, scene: bpy.types.Scene, plan: dict, out: Path, table: float, seed: int
    ) -> None:
        picture = bpy.data.images.load(str(out / plan["picture"]))
        self.wide = plan["wide"]
        self.tall = self.wide * picture.size[1] / picture.size[0]
        # A letter came folded in three. A photograph was never folded.
        self.seed, self.folds = seed, 0 if plan["photo"] else 2
        self.rest = Matrix.Translation((*plan["at"], table)) @ Matrix.Rotation(
            math.radians(plan["turn"]), 4, "Z"
        )
        self.thing = add(scene, "paper", self.mesh(), printed(picture))
        self.thing.data.materials[0].node_tree.nodes["Principled BSDF"].inputs[
            "Roughness"
        ].default_value = 0.32 if plan["photo"] else 0.8

    def height(self, x: float, y: float) -> float:
        """It has been folded and handled, and one corner has never gone flat again."""
        lift = 0.0012 * (noise.noise(Vector((x * 11, y * 11, self.seed))) + 0.5)
        for k in range(self.folds):
            at = y - self.tall * (0.5 - (k + 1) / (self.folds + 1))
            lift += (-1) ** k * 0.0022 * math.exp(-abs(at) / 0.010)
        corner = (x / self.wide + 0.5) * (0.5 - y / self.tall)
        return max(lift, 0.0) + 0.010 * max(corner - 0.72, 0.0) ** 2 / 0.08 + 0.0006

    def mesh(self) -> bpy.types.Mesh:
        points, faces, spots = [], [], []
        for j in range(UP + 1):
            for i in range(ACROSS + 1):
                x, y = (i / ACROSS - 0.5) * self.wide, (j / UP - 0.5) * self.tall
                points.append((x, y, self.height(x, y)))
                spots.append((i / ACROSS, j / UP))
        for j in range(UP):
            for i in range(ACROSS):
                a = j * (ACROSS + 1) + i
                faces.append((a, a + 1, a + ACROSS + 2, a + ACROSS + 1))
        mesh = solid("paper", points, faces)
        layer = mesh.uv_layers.new()
        for loop in mesh.loops:
            layer.data[loop.index].uv = spots[loop.vertex_index]
        return mesh

    def on(self, spot: tuple[float, float]) -> Vector:
        x, y = (spot[0] - 0.5) * self.wide, (0.5 - spot[1]) * self.tall
        return self.rest @ Vector((x, y, self.height(x, y)))

    def put(self, late: float | None) -> None:
        """`late` seconds after a hand let it go, or at rest."""
        share = 1.0 if late is None else min(max(late / LANDS, 0.0), 1.0)
        left = (1 - share) ** 3
        self.thing.hide_render = share <= 0
        self.thing.matrix_world = (
            Matrix.Translation((0.55 * left, -0.30 * left, 0.02 * left))
            @ self.rest
            @ Matrix.Rotation(-0.5 * left, 4, "Z")
        )

    def camera(self, marks: list[list[float]]) -> Camera:
        """The whole sheet, or the lines that the pencil underlines."""
        if marks:
            left, right = min(m[0] for m in marks), max(m[1] for m in marks)
            top, low = min(m[2] for m in marks), max(m[2] for m in marks)
            middle = (left + right) / 2, (top + low) / 2
            # Not so near that the letters of the scan turn to dots.
            seen = max((right - left) * self.wide * 1.3, (low - top) * self.tall * 2.6, 0.12)
        else:
            middle, seen = (0.5, 0.5), max(self.wide * 1.5, self.tall * 1.9)
        look, far = self.on(middle), seen * 50 / 36
        return Camera(look + Vector((0.08 * far, -0.50 * far, 0.86 * far)), look, 50, 13)

    def ruled(self, mark: list[float]) -> list[Vector]:
        """The points of a line drawn under some words, by a hand and not by a ruler."""
        left, right, y = mark
        steps = max(round((right - left) * self.wide / 0.0015), 2)
        found = []
        for k in range(steps + 1):
            share = k / steps
            # It wavers below the words only: above, it would strike them out.
            slip = 0.0024 + 0.0009 * math.sin(share * 5 + y * 40) + 0.0003 * math.sin(share * 17)
            spot = (left + (right - left) * share, y + slip)
            found.append(self.on(spot) + Vector((0, 0, 0.0004)))
        return found
