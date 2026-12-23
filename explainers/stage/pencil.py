"""A coloured pencil and the line it leaves: wax caught on the tooth of the paper."""

import math

import bpy
from mathutils import Vector
from parts import FPS, add, solid, surface, turned

RED = (0.50, 0.012, 0.012)
DASH = 0.010  # metres from one dash to the next


class Line:
    """A line along points on the paper. `upto` shows it as far as a share of its length."""

    def __init__(
        self, scene: bpy.types.Scene, points: list[Vector], width: float, *, dashed: bool = False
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
            side *= 1 + 0.22 * math.sin(self.passed[k] * 310) * math.sin(self.passed[k] * 97)
            edges += [point - side, point + side]
            spots += [(self.passed[k], 0.0), (self.passed[k], 1.0)]
            if k:
                faces.append((2 * k - 2, 2 * k, 2 * k + 1, 2 * k - 1))
        mesh = solid("line", edges, faces)
        layer = mesh.uv_layers.new()
        for loop in mesh.loops:
            layer.data[loop.index].uv = spots[loop.vertex_index]
        material, self.drawn = wax(dashed)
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


def wax(dashed: bool) -> tuple[bpy.types.Material, bpy.types.NodeSocket]:
    """Opaque where the paper's grain took the colour, and only as far as it was drawn."""
    material = surface("wax", RED, 0.8)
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
    links.new(seen, nodes["Principled BSDF"].inputs["Alpha"])
    return material, drawn


def pencil(scene: bpy.types.Scene) -> bpy.types.Object:
    """Its point is at the origin."""
    lead = surface("lead", RED, 0.5)
    stick = add(scene, "pencil", turned("lead", [(0.0004, 0), (0.0011, 0.004)], 12), lead)
    wood = turned("wood", [(0.0011, 0.004), (0.0036, 0.019)], 24)
    paint = turned("paint", [(0.0036, 0.019), (0.0036, 0.165), (0.0001, 0.166)], 6)
    add(scene, "wood", wood, surface("wood", (0.55, 0.33, 0.16), 0.7)).parent = stick
    add(scene, "paint", paint, surface("paint", RED, 0.3)).parent = stick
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
