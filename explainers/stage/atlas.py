"""A printed map on a wooden table, a pin that lands on a place, and label tape."""

import math
import random
from pathlib import Path

import bpy
from mathutils import Vector, noise
from parts import FPS, Camera, Set, add, bring, label, lamp, solid, surface, turned

TABLE = 0.799
WIDE = 0.42
LANDS = 0.55  # seconds into the shot


def build(scene: bpy.types.Scene, models: Path, out: Path, shots: list[dict]) -> Set:
    bring(scene, models, "wooden_table_02")[0].scale = (1.5, 1.2, 1)
    picture = bpy.data.images.load(str(out / "map.png"))
    tall = WIDE * picture.size[1] / picture.size[0]
    chart = add(scene, "map", folded(tall), printed(picture))
    chart.location.z = TABLE + 0.001

    def on(spot: tuple[float, float]) -> Vector:
        """From a share of the sheet, right and down, to the table."""
        x, y = (spot[0] - 0.5) * WIDE, (0.5 - spot[1]) * tall
        return Vector((x, y, TABLE + 0.001 + relief(x, y, tall)))

    # Late sun from one side, so the folds and the pin throw long shadows.
    lamp(scene, (-0.75, 0.55, TABLE + 0.42), (0, 0, TABLE), (1.0, 0.66, 0.36), power=9, size=0.07)
    lamp(scene, (0.9, -0.7, TABLE + 0.9), (0, 0, TABLE), (0.35, 0.5, 1.0), power=5, size=0.9)

    pinned = next((on(s["spot"]) for s in shots if s["spot"]), None)
    middle = on((0.46, 0.55))
    cameras = {
        "country": Camera(
            middle + Vector((0.04, -0.36, 0.40)), middle + Vector((0, 0.01, 0)), 45, 5.6
        )
    }
    head, tags = None, {}
    if pinned:
        head = pin(scene)
        cameras["place"] = Camera(
            pinned + Vector((0.03, -0.165, 0.10)), pinned + Vector((0.004, -0.008, 0.008)), 58, 5.6
        )
    for shot in shots:
        if shot["text"] and shot["text"] not in tags:
            tag = tags[shot["text"]] = label(scene, shot["text"], 0.0085 if shot["spot"] else 0.017)
            foot = pinned + Vector((-0.014, -0.034, 0)) if shot["spot"] else on((0.42, 0.80))
            tag.location = foot + Vector((0, 0, 0.0012))
            tag.rotation_euler.z = math.radians(3 if shot["spot"] else -2)

    def pose(shot: dict, n: int) -> None:
        if not head:
            return
        head.hide_render = not shot["spot"]
        late = n / FPS - LANDS
        lean = Vector((0.22, 0.10, 1)).normalized()
        high = 0.16 * min(late / 0.14, 0.0) ** 2 if late < 0 else 0.0
        shake = 0.05 * math.exp(-late * 9) * math.sin(late * 55) if late > 0 else 0.0
        head.location = pinned + lean * high
        head.rotation_euler = (lean + Vector((shake, 0, 0))).to_track_quat("Z", "Y").to_euler()

    return Set(scene, cameras, pose, labels={t: [tag, *tag.children] for t, tag in tags.items()})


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


def pin(scene: bpy.types.Scene) -> bpy.types.Object:
    """Its point is at the origin."""
    steps = [math.pi * k / 16 for k in range(17)]
    ball = [(max(0.0036 * math.sin(a), 0.0001), 0.0215 - 0.0036 * math.cos(a)) for a in steps]
    red = surface("pin", (0.62, 0.02, 0.015), 0.16, coat_weight=0.6)
    head = add(scene, "pin", turned("pin", ball, 32), red)
    steel = surface("steel", (0.7, 0.7, 0.72), 0.22, metallic=1.0)
    needle = turned("needle", [(0.00005, -0.001), (0.0004, 0.003), (0.0004, 0.019)], 12)
    add(scene, "needle", needle, steel).parent = head
    dent = surface("dent", (0.02, 0.012, 0.008), 1.0)
    chance = random.Random(3)
    ring = [(0.0007 + 0.0001 * chance.random(), 0.0002), (0.00005, 0.0002)]
    add(scene, "hole", turned("hole", ring, 12), dent).parent = head
    return head
