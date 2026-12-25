"""What a hand writes with: a blue pencil for maps, a yellow marker for words, and their lines."""

import math

import bpy
from mathutils import Vector
from parts import FPS, add, solid, surface, turned

BLUE = (0.012, 0.045, 0.30)  # red belongs to the mosquito
INK = (1.0, 0.74, 0.06)
DASH = 0.010  # metres from one dash to the next


class Line:
    """A line along points on the paper. `upto` shows it as far as a share of its length."""

    def __init__(
        self,
        scene: bpy.types.Scene,
        points: list[Vector],
        width: float,
        *,
        dashed: bool = False,
        wet: bool = False,
    ) -> None:
        self.points = points
        self.passed = [0.0]
        for a, b in zip(points, points[1:], strict=False):
            self.passed.append(self.passed[-1] + (b - a).length)

        edges, faces, spots = [], [], []
        for k, point in enumerate(points):
            ahead = points[min(k + 1, len(points) - 1)] - points[max(k - 1, 0)]
            side = Vector((-ahead.y, ahead.x, 0)).normalized() * width / 2
            # The hand presses more in some places than in others.
            press = 0.05 if wet else 0.22
            side *= 1 + press * math.sin(self.passed[k] * 310) * math.sin(self.passed[k] * 97)
            edges += [point - side, point + side]
            spots += [(self.passed[k], 0.0), (self.passed[k], 1.0)]
            if k:
                faces.append((2 * k - 2, 2 * k, 2 * k + 1, 2 * k - 1))

        mesh = solid("line", edges, faces)
        layer = mesh.uv_layers.new()
        for loop in mesh.loops:
            layer.data[loop.index].uv = spots[loop.vertex_index]

        material, self.drawn = wax(dashed=dashed, wet=wet)
        self.thing = add(scene, "line", mesh, material)
        # A mark lies in the paper. Its ribbon must not cast a shadow on it.
        self.thing.visible_shadow = False

    def upto(self, share: float) -> None:
        self.thing.hide_render = share <= 0
        self.drawn.default_value = share * self.passed[-1]

    def at(self, share: float) -> Vector:
        far = min(max(share, 0.0), 1.0) * self.passed[-1]
        for k in range(1, len(self.points)):
            if self.passed[k] >= far:
                step = self.passed[k] - self.passed[k - 1] or 1.0
                part = (far - self.passed[k - 1]) / step
                return self.points[k - 1].lerp(self.points[k], part)
        return self.points[-1]


def wax(*, dashed: bool, wet: bool) -> tuple[bpy.types.Material, bpy.types.NodeSocket]:
    """Opaque where the paper's grain took the colour, and only as far as it was drawn. A `wet`
    line is a marker's."""
    material = surface("wax", BLUE, 0.8)
    nodes, links = material.node_tree.nodes, material.node_tree.links

    def maths(kind: str, *values: object) -> bpy.types.NodeSocket:
        node = nodes.new("ShaderNodeMath")
        node.operation = kind
        for socket, value in zip(node.inputs, values, strict=False):
            if isinstance(value, bpy.types.NodeSocket):
                links.new(value, socket)
            else:
                socket.default_value = value
        return node.outputs[0]

    place = nodes.new("ShaderNodeTexCoord")
    spot = nodes.new("ShaderNodeSeparateXYZ")
    links.new(place.outputs["UV"], spot.inputs[0])
    along, across = spot.outputs["X"], spot.outputs["Y"]
    drawn = nodes.new("ShaderNodeValue").outputs[0]
    grain = nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value, grain.inputs["Detail"].default_value = 2600, 3
    links.new(place.outputs["Object"], grain.inputs["Vector"])

    # Full in the middle and broken towards both edges.
    off = maths("ABSOLUTE", maths("SUBTRACT", maths("MULTIPLY", across, 2), 1))
    edge = maths("SUBTRACT", 1.0, maths("POWER", off, 3))
    took = maths("MULTIPLY", maths("SUBTRACT", grain.outputs[0], 0.36), 7)
    seen = maths("MULTIPLY", maths("MINIMUM", maths("MAXIMUM", took, 0.12), 0.92), edge)
    seen = maths("MULTIPLY", seen, maths("LESS_THAN", along, drawn))
    if dashed:
        part = maths("FRACT", maths("DIVIDE", along, DASH))
        seen = maths("MULTIPLY", seen, maths("LESS_THAN", part, 0.6))

    if wet:
        # Ink that light passes through: it colours the paper and leaves the letters black.
        flow = maths("ADD", maths("MULTIPLY", grain.outputs[0], 0.25), 0.80)
        soft = maths("MINIMUM", maths("MULTIPLY", edge, 2.5), 1.0)
        there = maths("MULTIPLY", maths("MULTIPLY", flow, soft), maths("LESS_THAN", along, drawn))
        tint = nodes.new("ShaderNodeMix")
        tint.data_type = "RGBA"
        links.new(there, tint.inputs["Factor"])
        tint.inputs[6].default_value, tint.inputs[7].default_value = (1, 1, 1, 1), (*INK, 1)
        clear = nodes.new("ShaderNodeBsdfTransparent")
        links.new(tint.outputs[2], clear.inputs["Color"])
        links.new(clear.outputs[0], nodes["Material Output"].inputs["Surface"])
        return material, drawn

    links.new(seen, nodes["Principled BSDF"].inputs["Alpha"])
    return material, drawn


def stroke(lines: list[Line], far: float) -> tuple[list[float], Vector]:
    """How much of each line is drawn after a share of the hand's whole way, and where its tip is.

    One hand draws them all, so it also has to cross the paper from each line to the next.
    """
    gaps = [(b.points[0] - a.points[-1]).length for a, b in zip(lines, lines[1:], strict=False)]
    # In the air it goes three times as fast.
    left = far * (sum(line.passed[-1] for line in lines) + sum(gaps) / 3)
    drawn = [0.0] * len(lines)
    for k, line in enumerate(lines):
        if left < line.passed[-1]:
            drawn[k] = left / line.passed[-1]
            return drawn, line.at(drawn[k])
        drawn[k] = 1.0
        left -= line.passed[-1]
        if k < len(gaps) and left < gaps[k] / 3:
            share = left / (gaps[k] / 3)
            eased = share * share * (3 - 2 * share)
            tip = line.points[-1].lerp(lines[k + 1].points[0], eased)
            tip.z += min(gaps[k] * 0.25, 0.02) * math.sin(math.pi * share)
            return drawn, tip
        if k < len(gaps):
            left -= gaps[k] / 3
    return drawn, lines[-1].points[-1]


def ringed(middle: Vector, wide: float, tall: float) -> list[Vector]:
    """A ring by hand around some words: it does not close where it began."""
    turns = [math.tau * (0.12 + 1.07 * k / 60) for k in range(61)]
    return [
        middle + Vector((wide * (1 + 0.0012 * k) * math.cos(a), tall * math.sin(a), 0))
        for k, a in enumerate(turns)
    ]


def marker(scene: bpy.types.Scene) -> bpy.types.Object:
    """A highlighter with a slanted felt tip. Its point is at the origin."""
    felt = surface("felt", (0.80, 0.62, 0.03), 0.7)
    stick = add(scene, "marker", turned("felt", [(0.0012, 0), (0.0020, 0.006)], 16), felt)
    neck = turned("neck", [(0.0022, 0.005), (0.0034, 0.014), (0.0056, 0.020)], 32)
    add(scene, "neck", neck, surface("neck", (0.03, 0.03, 0.032), 0.45)).parent = stick
    barrel = turned(
        "barrel", [(0.0060, 0.020), (0.0064, 0.045), (0.0064, 0.125), (0.001, 0.127)], 32
    )
    add(scene, "barrel", barrel, surface("barrel", (0.72, 0.52, 0.03), 0.38)).parent = stick
    return stick


def pencil(scene: bpy.types.Scene) -> bpy.types.Object:
    """Its point is at the origin."""
    lead = surface("lead", BLUE, 0.5)
    stick = add(scene, "pencil", turned("lead", [(0.0004, 0), (0.0011, 0.004)], 12), lead)
    wood = turned("wood", [(0.0011, 0.004), (0.0036, 0.019)], 24)
    paint = turned("paint", [(0.0036, 0.019), (0.0036, 0.165), (0.0001, 0.166)], 6)
    add(scene, "wood", wood, surface("wood", (0.55, 0.33, 0.16), 0.7)).parent = stick
    add(scene, "paint", paint, surface("paint", BLUE, 0.3)).parent = stick
    return stick


def hold(stick: bpy.types.Object, tip: Vector | None, second: float, lifted: float = 0.0) -> None:
    """The pencil at its point, `lifted` seconds from touching the paper, or out of the shot."""
    away = tip is None or lifted > 0.6
    for part in (stick, *stick.children):
        part.hide_render = away
    if away:
        return
    up = Vector((0.16, 0.05, 0.10)) * (lifted / 0.4) ** 2
    lean = Vector((0.62 + 0.03 * math.sin(second * 7), 0.30, 1))
    stick.location = tip + up
    stick.rotation_euler = lean.to_track_quat("Z", "Y").to_euler()


def drawing(shot: dict, n: int) -> tuple[float, float]:
    """How far the shot's line is at frame `n`, and how many seconds the pencil is from the paper.

    The hand comes down when the camera is there and is done before the shot ends.
    """
    start, end = shot["level"] or (0.0, 1.0)
    second, whole = n / FPS, shot["frames"] / FPS
    if start == end:
        return end, math.inf
    begin, done = shot["wait"], whole * 0.78
    part = min(max((second - begin) / (done - begin), 0.0), 1.0)
    return start + (end - start) * part, max(begin - second, second - done, 0.0)
