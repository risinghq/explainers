"""Letters, reports and photographs that slide onto the table beside a map and stay there."""

import math
import random
from pathlib import Path

import bpy
from mathutils import Matrix, Vector, noise
from parts import Camera, add, printed, solid, surface
from pencil import Line, ringed

LANDS = 0.75  # seconds from the edge of the table to its place
LEAF = 0.0002  # how much an old typed page adds to a pile, with the air under it
BUNDLE = 0.0006  # the pages under the first one are drawn three at a time
ACROSS, UP = 72, 96
PINS = 0.030  # how high a sheet lies that rests on pins, over the folds of the map
APART = 0.0042  # from a sheet to the one that was laid on it
LINE = 0.0052  # metres from the foot of a printed line to just over its head
SPOTS = 6  # how many lines of a page can stay in the light
DIM = 0.10


class Paper:
    """A sheet at rest. `on` finds a spot on it, given as shares right and down."""

    def __init__(
        self, scene: bpy.types.Scene, plan: dict, out: Path, table: float, seed: int
    ) -> None:
        picture = bpy.data.images.load(str(out / plan["picture"]))
        self.wide = plan["wide"]
        self.tall = self.wide * picture.size[1] / picture.size[0]
        # A letter came folded in three. A photograph was never folded.
        # A report of many pages lay flat in a folder.
        self.over, self.marks = plan["over"], plan["marks"]
        self.seed, self.folds = seed, 0 if plan["photo"] or plan["pages"] > 1 else 2
        self.at, self.report = plan["at"], plan["report"]
        self.thick = (plan["pages"] - 1) * LEAF
        self.flat = Matrix.Translation((*plan["at"], table)) @ Matrix.Rotation(
            math.radians(plan["turn"]), 4, "Z"
        )
        self.up, self.loose = 0.0, False
        self.drawn: list[Line] = []
        self.thing = add(scene, "paper", self.mesh(), printed(picture))
        self.thing.data.materials[0].node_tree.nodes["Principled BSDF"].inputs[
            "Roughness"
        ].default_value = 0.32 if plan["photo"] else 0.8
        self.lights, self.dimmed = shaded(self.thing.data.materials[0])
        self.pile = self.under(scene, self.thick)
        # It comes from its own side of the table, so it never crosses the map and its pins.
        self.side = math.copysign(1.0, plan["at"][0])

    @property
    def rest(self) -> Matrix:
        return Matrix.Translation((0, 0, self.up)) @ self.flat

    def settle(self, below: list["Paper"]) -> None:
        """Lie on the sheets that came before to the same place.

        A page whose report is already there was taken out of that pile, so it brings none.
        """
        near = [other for other in below if math.dist(other.at, self.at) < 0.10]
        self.loose = any(other.report == self.report for other in near)
        self.up = sum(APART + (0.0 if other.loose else other.thick) for other in near)
        self.up += 0.0 if self.loose else self.thick

    def show(self, seen: bool) -> None:
        self.thing.hide_render = not seen
        for bundle in self.pile:
            bundle.hide_render = self.loose or not seen
        if not seen:
            for line in self.drawn:
                line.upto(0.0)

    def carry(self, line: Line) -> None:
        """What is drawn on the sheet goes where the sheet goes."""
        self.drawn.append(line)
        line.thing.parent = self.thing
        line.thing.matrix_parent_inverse = self.flat.inverted()

    def height(self, x: float, y: float) -> float:
        """It has been folded and handled, and one corner has never gone flat again."""
        lift = 0.0012 * (noise.noise(Vector((x * 11, y * 11, self.seed))) + 0.5)
        for k in range(self.folds):
            at = y - self.tall * (0.5 - (k + 1) / (self.folds + 1))
            lift += (-1) ** k * 0.0022 * math.exp(-abs(at) / 0.010)
        corner = (x / self.wide + 0.5) * (0.5 - y / self.tall)
        lift = max(lift, 0.0) + 0.010 * max(corner - 0.72, 0.0) ** 2 / 0.08 + 0.0006
        if self.over:
            # Stiff paper stays almost flat on the pins, and only its edges hang a little.
            far = math.hypot(2 * x / self.wide, 2 * y / self.tall)
            lift += PINS - 0.006 * far**2
        return lift

    def under(self, scene: bpy.types.Scene, thick: float) -> list[bpy.types.Object]:
        """The other pages, in bundles that nobody squared up."""
        chance = random.Random(self.seed)
        count = round(thick / BUNDLE)
        pile = []

        for k in range(count):
            tone = chance.uniform(0.80, 1.0)
            paper = surface("page", (0.70 * tone, 0.63 * tone, 0.48 * tone), 0.85)
            x, y, half = self.wide / 2, self.tall / 2, BUNDLE * 0.42
            corners = [(a, b, c) for a in (-x, x) for b in (-y, y) for c in (-half, half)]
            sides = [
                (0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3),
            ]  # fmt: skip

            bundle = add(scene, "pages", solid("pages", corners, sides, smooth=False), paper)
            slip = [chance.gauss(0, 0.0022) for _ in range(2)]
            bundle.location = (*slip, -(k + 0.5) * BUNDLE)
            bundle.rotation_euler.z = math.radians(chance.gauss(0, 0.9))
            bundle.parent = self.thing
            pile.append(bundle)
        return pile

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
        self.show(share > 0)
        self.thing.matrix_world = (
            Matrix.Translation((0.55 * self.side * left, -0.30 * left, 0.02 * left))
            @ self.rest
            @ Matrix.Rotation(-0.5 * self.side * left, 4, "Z")
        )

    def lift(self, late: float) -> None:
        """A hand takes it away, up first and then to its own side."""
        share = max(late, 0.0) / 1.1
        self.show(share < 1.4)
        up, away = 0.10 * min(share, 1.4) ** 2, 0.42 * max(share - 0.25, 0.0) ** 2
        self.thing.matrix_world = (
            Matrix.Translation((self.side * away, -0.10 * away, up))
            @ self.rest
            @ Matrix.Rotation(-0.45 * self.side * min(share, 1.4), 4, "Y")
        )

    def shade(self, marks: list[list[float]], late: float) -> None:
        """Dim the page except the marked lines, over the second after `late` is 0."""
        self.dimmed.default_value = min(max(late / 0.9, 0.0), 1.0) if marks else 0.0
        for k, light in enumerate(self.lights):
            left, right, foot = marks[k][:3] if k < len(marks) else (2.0, 2.0, 2.0)
            tall = LINE / self.tall
            light["middle"].default_value = ((left + right) / 2, 1 - foot + tall * 0.42, 0)
            light["half"].default_value = ((right - left) / 2 + 0.008, tall * 0.62, 1)

    def camera(self, marks: list[list[float]]) -> Camera:
        """The whole sheet, or the lines that the marker runs over."""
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
        """The points of a line drawn over some words, by a hand and not by a ruler."""
        if len(mark) == 4:
            left, right, foot, head = mark
            middle = self.on(((left + right) / 2, (foot + head) / 2)) + Vector((0, 0, 0.0005))
            return ringed(middle, (right - left) / 2 * self.wide, (foot - head) / 2 * self.tall)
        left, right, y = mark
        steps = max(round((right - left) * self.wide / 0.0015), 2)
        found = []
        for k in range(steps + 1):
            share = k / steps
            # A mark gives the foot of the words, and the marker runs through their middle.
            slip = 0.0003 * math.sin(share * 5 + y * 40) - 0.0013
            spot = (left + (right - left) * share, y + slip / self.tall)
            found.append(self.on(spot) + Vector((0, 0, 0.0004)))
        return found


def shaded(material: bpy.types.Material) -> tuple[list[dict], bpy.types.NodeSocket]:
    """The page keeps its light in some boxes and loses it around them as far as a value says."""
    nodes, links = material.node_tree.nodes, material.node_tree.links
    shader = nodes["Principled BSDF"]
    ink = shader.inputs["Base Color"].links[0].from_socket
    place = nodes.new("ShaderNodeTexCoord").outputs["UV"]

    def vector(kind: str, a: bpy.types.NodeSocket) -> bpy.types.Node:
        node = nodes.new("ShaderNodeVectorMath")
        node.operation = kind
        links.new(a, node.inputs[0])
        return node

    def maths(
        kind: str, a: bpy.types.NodeSocket, b: bpy.types.NodeSocket | float
    ) -> bpy.types.Node:
        node = nodes.new("ShaderNodeMath")
        node.operation = kind
        links.new(a, node.inputs[0])
        if isinstance(b, bpy.types.NodeSocket):
            links.new(b, node.inputs[1])
        else:
            node.inputs[1].default_value = b
        return node

    lights, seen = [], None
    for _ in range(SPOTS):
        off = vector("SUBTRACT", place)
        size = vector("DIVIDE", vector("ABSOLUTE", off.outputs[0]).outputs[0])
        sides = nodes.new("ShaderNodeSeparateXYZ")
        links.new(size.outputs[0], sides.inputs[0])
        far = maths("MAXIMUM", sides.outputs[0], sides.outputs[1])
        inside = maths("LESS_THAN", far.outputs[0], 1.0).outputs[0]
        seen = maths("MAXIMUM", seen, inside).outputs[0] if seen else inside
        lights.append({"middle": off.inputs[1], "half": size.inputs[1]})

    dimmed = nodes.new("ShaderNodeValue").outputs[0]
    dimmed.default_value = 0.0
    dark = nodes.new("ShaderNodeMath")
    dark.operation = "SUBTRACT"
    dark.inputs[0].default_value = 1.0
    links.new(seen, dark.inputs[1])
    fade = maths("MULTIPLY", dark.outputs[0], dimmed)

    mix = nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    links.new(fade.outputs[0], mix.inputs["Factor"])
    links.new(ink, mix.inputs[6])
    shade = nodes.new("ShaderNodeHueSaturation")
    shade.inputs["Value"].default_value = DIM
    links.new(ink, shade.inputs["Color"])
    links.new(shade.outputs[0], mix.inputs[7])
    links.new(mix.outputs[2], shader.inputs["Base Color"])
    return lights, dimmed
