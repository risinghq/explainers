"""A printed map on a wooden table, pins that land on it, routes in pencil, and label tape."""

import math
import random
from collections.abc import Callable
from pathlib import Path

import bpy
from mathutils import Vector, noise
from parts import FPS, Camera, Set, add, bring, label, lamp, solid, surface, turned
from pencil import Line, drawing, hold, pencil

TABLE = 0.799
WIDE = 0.42
LANDS = 0.55  # seconds into the shot
RED, WHITE = (0.62, 0.02, 0.015), (0.80, 0.76, 0.66)
# Where a camera looks, as shares of the sheet, where it stands from there, its lens, and where
# its label lies and how tall that is.
VIEWS = {
    "country": ((0.42, 0.56), (0.04, -0.40, 0.45), 45, (0.24, 0.72), 0.017),
    "whole": ((0.53, 0.50), (0.03, -0.42, 0.56), 46, (0.27, 0.68), 0.017),
    "north": ((0.27, 0.15), (0.03, -0.24, 0.26), 45, (0.27, 0.152), 0.011),
    "border": ((0.215, 0.215), (0.03, -0.20, 0.17), 48, (0.20, 0.27), 0.0085),
    "caribbean": ((0.565, 0.305), (0.03, -0.18, 0.15), 48, (0.56, 0.36), 0.0085),
    "middle": ((0.37, 0.33), (0.03, -0.18, 0.15), 48, (0.31, 0.385), 0.0085),
    "river": ((0.66, 0.34), (0.03, -0.27, 0.27), 45, (0.80, 0.352), 0.0105),
    "amazon": ((0.80, 0.475), (0.03, -0.20, 0.14), 48, (0.79, 0.525), 0.0085),
}


def build(scene: bpy.types.Scene, models: Path, out: Path, shots: list[dict]) -> Set:
    bring(scene, models, "wooden_table_02")[0].scale = (1.5, 1.2, 1)
    picture = bpy.data.images.load(str(out / f"{shots[0]['set']}.png"))
    tall = WIDE * picture.size[1] / picture.size[0]
    chart = add(scene, "map", folded(tall), printed(picture))
    chart.location.z = TABLE + 0.001

    def on(spot: tuple[float, float]) -> Vector:
        """From a share of the sheet, right and down, to the table."""
        x, y = (spot[0] - 0.5) * WIDE, (0.5 - spot[1]) * tall
        return Vector((x, y, TABLE + 0.001 + relief(x, y, tall)))

    # Late sun from one side, so the folds and the pin throw long shadows.
    lamp(scene, (-0.75, 0.55, TABLE + 0.42), (0, 0, TABLE), (1.0, 0.66, 0.36), power=15, size=0.07)
    lamp(scene, (0.9, -0.7, TABLE + 0.9), (0, 0, TABLE), (0.35, 0.5, 1.0), power=5, size=0.9)

    cameras = {
        name: Camera(on(spot) + Vector(eye), on(spot) + Vector((0, 0.01, 0)), lens, 5.6)
        for name, (spot, eye, lens, _, _) in VIEWS.items()
    }
    heads = {}
    for shot in shots:
        for where, red, _ in stuck(shot):
            if (where, red) not in heads:
                heads[where, red] = pin(scene, RED if red else WHITE)
    lines = {}
    width = 0.0034 if shots[0]["set"] == "map" else 0.0026
    for shot in shots:
        for route in shot["routes"]:
            key = route["name"], route["maybe"]
            # Two ribbons in the same place hide each other.
            if key not in lines:
                lines[key] = Line(scene, traced(route["points"], on), width, dashed=route["maybe"])
    hand = pencil(scene) if lines else None
    tags = {}
    for shot in shots:
        if shot["text"] and shot["text"] not in tags:
            foot, height = (0, 0), 0.0085
            if not shot["spot"]:
                *_, foot, height = VIEWS[shot["camera"]]
            tag = tags[shot["text"]] = label(scene, shot["text"], height)
            place = on(shot["spot"]) + Vector((0.006, -0.031, 0)) if shot["spot"] else on(foot)
            # Stiff tape rests on the highest fold under it.
            under = [relief(place.x + v.co.x, place.y + v.co.y, tall) for v in tag.data.vertices]
            tag.location = (place.x, place.y, TABLE + 0.0014 + max(under))
            tag.rotation_euler.z = math.radians(3 if shot["spot"] else -2)

    def pose(shot: dict, n: int) -> None:
        if shot["spot"]:
            foot = on(shot["spot"])
            cameras["place"] = Camera(
                foot + Vector((0.03, -0.165, 0.10)), foot + Vector((0.004, -0.008, 0.008)), 58, 5.6
            )
        far, lifted = drawing(shot, n)
        mine = [lines[route["name"], route["maybe"]] for route in shot["routes"]]
        for line in lines.values():
            line.upto(0.0)
        for k, line in enumerate(mine):
            # One after another, as one hand draws them.
            line.upto(min(max(far * len(mine) - k, 0.0), 1.0))
        if hand:
            k = min(int(far * len(mine)), len(mine) - 1)
            tip = mine[k].at(far * len(mine) - k) if mine else None
            hold(hand, tip, n / FPS, lifted)
        for head in heads.values():
            for part in (head, *head.children):
                part.hide_render = True
        pins = stuck(shot)
        landing = [where for where, _, lands in pins if lands]
        # Many pins land one after another, and the last is in before the shot ends.
        apart = (shot["frames"] / FPS * 0.7 - LANDS) / max(len(landing) - 1, 1)
        for where, red, lands in pins:
            late = n / FPS - LANDS - apart * landing.index(where) if lands else math.inf
            heads[where, red].scale = [1.0 if shot["camera"] in ("place", "whole") else 0.62] * 3
            stick(heads[where, red], on(where), late)

    return Set(scene, cameras, pose, labels={t: [tag, *tag.children] for t, tag in tags.items()})


def stuck(shot: dict) -> list[tuple[tuple[float, float], bool, bool]]:
    """Each pin in the shot: where, whether it is red, and whether it lands or already stood."""
    return [(tuple(p["spot"]), p["red"], p["lands"]) for p in shot["pins"]]


def traced(points: list[list[float]], on: Callable[[tuple[float, float]], Vector]) -> list[Vector]:
    """The route on the paper, in steps short enough to follow its folds."""
    found = []
    for a, b in zip(points, points[1:], strict=False):
        steps = max(round(math.dist(a, b) * WIDE / 0.0012), 1)
        for k in range(steps):
            share = k / steps
            found.append(on((a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share)))
    found.append(on(tuple(points[-1])))
    return [point + Vector((0, 0, 0.0005)) for point in found]


def stick(head: bpy.types.Object, foot: Vector, late: float) -> None:
    """The pin, `late` seconds after it lands."""
    lean = Vector((0.22, 0.10, 1)).normalized()
    high = 0.16 * (late / 0.14) ** 2 if late < 0 else 0.0
    shake = 0.05 * math.exp(-late * 9) * math.sin(late * 55) if 0 < late < 2 else 0.0
    for part in (head, *head.children):
        part.hide_render = high > 1
    head.location = foot + lean * high
    head.rotation_euler = (lean + Vector((shake, 0, 0))).to_track_quat("Z", "Y").to_euler()


def relief(x: float, y: float, tall: float) -> float:
    """The sheet was folded in six and does not lie flat."""
    height = 0.0016 * (noise.noise(Vector((x * 9, y * 9, 3.1))) + 0.6)
    for at, way in ((x + WIDE / 6, 1), (x - WIDE / 6, -1), (y - 0.02, 1)):
        height += way * 0.0030 * math.exp(-abs(at) / 0.012)
    return max(height, 0.0)


def folded(tall: float) -> bpy.types.Mesh:
    across, up = 168, 224
    points, faces, spots = [], [], []
    for j in range(up + 1):
        for i in range(across + 1):
            x, y = (i / across - 0.5) * WIDE, (j / up - 0.5) * tall
            points.append((x, y, relief(x, y, tall)))
            spots.append((i / across, j / up))
    for j in range(up):
        for i in range(across):
            a = j * (across + 1) + i
            faces.append((a, a + 1, a + across + 2, a + across + 1))
    mesh = solid("map", points, faces)
    layer = mesh.uv_layers.new()
    for loop in mesh.loops:
        layer.data[loop.index].uv = spots[loop.vertex_index]
    return mesh


def printed(picture: bpy.types.Image) -> bpy.types.Material:
    material = surface("paper", (0.8, 0.7, 0.5), 0.75)
    nodes, links = material.node_tree.nodes, material.node_tree.links
    image = nodes.new("ShaderNodeTexImage")
    image.image = picture
    links.new(image.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
    fibre = nodes.new("ShaderNodeTexNoise")
    fibre.inputs["Scale"].default_value, fibre.inputs["Detail"].default_value = 900, 6
    links.new(nodes.new("ShaderNodeTexCoord").outputs["Object"], fibre.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.00012
    links.new(fibre.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs[0], nodes["Principled BSDF"].inputs["Normal"])
    return material


def pin(scene: bpy.types.Scene, colour: tuple[float, float, float]) -> bpy.types.Object:
    """Its point is at the origin."""
    steps = [math.pi * k / 16 for k in range(17)]
    ball = [(max(0.0036 * math.sin(a), 0.0001), 0.0215 - 0.0036 * math.cos(a)) for a in steps]
    plastic = surface("pin", colour, 0.16, coat_weight=0.6)
    head = add(scene, "pin", turned("pin", ball, 32), plastic)
    steel = surface("steel", (0.7, 0.7, 0.72), 0.22, metallic=1.0)
    needle = turned("needle", [(0.00005, -0.001), (0.0004, 0.003), (0.0004, 0.019)], 12)
    add(scene, "needle", needle, steel).parent = head
    dent = surface("dent", (0.02, 0.012, 0.008), 1.0)
    chance = random.Random(3)
    ring = [(0.0007 + 0.0001 * chance.random(), 0.0002), (0.00005, 0.0002)]
    add(scene, "hole", turned("hole", ring, 12), dent).parent = head
    return head
