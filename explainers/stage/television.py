"""An old television in a dark room, playing the tape."""

import math
from pathlib import Path

import bpy
from mathutils import Vector
from parts import Camera, Place, Set, add, bring, lamp, roughen, solid, surface

TABLE = 0.799
# The glass of Television_01, in metres from its foot.
LEFT, RIGHT, BOTTOM, TOP = -0.248, 0.118, 0.1215, 0.399
SCREEN = Vector(((LEFT + RIGHT) / 2, -0.19, TABLE + (BOTTOM + TOP) / 2))
LINES = 160  # fewer than a real tube has, so that they survive a 1080-line render


def seen(eye: Place, look: Place, lens: float) -> Camera:
    """A camera placed from the middle of the screen."""
    return Camera(tuple(SCREEN + Vector(eye)), tuple(SCREEN + Vector(look)), lens, 2.8)


CAMERAS = {
    "room": seen((0.42, -1.55, 0.12), (0.09, 0, -0.02), 42),
    "screen": seen((0.03, -0.92, 0.0), (0.01, 0, 0), 50),
    "tight": seen((-0.03, -0.56, 0.01), (0, 0, 0), 50),
    "side": seen((-0.62, -0.73, 0.09), (0.02, 0, 0), 45),
}


def build(scene: bpy.types.Scene, models: Path, out: Path, _shots: list[dict]) -> Set:
    television = bring(scene, models, "Television_01")[0]
    television.location.z = TABLE
    bring(scene, models, "wooden_table_02")[0].scale = (1.5, 1.2, 1)
    bpy.context.view_layer.update()
    hide_brand(scene)
    tape, gaps = glass(scene, television)
    wall = surface("wall", (0.17, 0.115, 0.075), 0.85)
    roughen(wall, 2.6, 0.012)
    corners = [(-3, 0.75, -1.5), (3, 0.75, -1.5), (3, 0.75, 4.5), (-3, 0.75, 4.5)]
    add(scene, "wall", solid("wall", corners, [(0, 1, 2, 3)]), wall)
    lamp(scene, (1.15, -0.25, 1.5), SCREEN, (1.0, 0.55, 0.25), power=16, size=0.25)
    lamp(scene, (-1.8, -1.7, 1.9), SCREEN, (0.35, 0.5, 1.0), power=38, size=1.2)

    def pose(shot: dict, n: int) -> None:
        # The gaps between the lines fade with distance, or they would beat against the pixels.
        tape.filepath = str(out / "tape" / f"{shot['first'] + n:05}.jpg")
        tape.reload()
        far = (scene.camera.location - SCREEN).length
        gaps.default_value = min(max(0.5 - 0.48 * (far - 0.56), 0.0), 0.5)

    return Set(scene, CAMERAS, pose)


def hide_brand(scene: bpy.types.Scene) -> None:
    """The model carries a name that a real company also uses."""
    x, y, z = 0.061, 0.002, 0.015
    corners = [(a, b, c) for a in (-x, x) for b in (-y, y) for c in (-z, z)]
    sides = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    plate = solid("plate", corners, sides, smooth=False)
    thing = add(scene, "plate", plate, surface("plate", (0.02, 0.018, 0.016), 0.45))
    thing.location = (0.213, -0.1895, TABLE + 0.4115)


def glass(
    scene: bpy.types.Scene, television: bpy.types.Object
) -> tuple[bpy.types.Image, bpy.types.NodeSocket]:
    """A sheet that follows the curve of the tube and glows with the tape."""
    across, up = 48, 36
    points, faces, spots = [], [], []
    for j in range(up + 1):
        for i in range(across + 1):
            x = LEFT + (RIGHT - LEFT) * i / across
            z = BOTTOM + (TOP - BOTTOM) * j / up
            hit, place, _, _ = television.ray_cast(Vector((x, -1, z)), Vector((0, 1, 0)))
            assert hit
            points.append((x, place.y - 0.002, z + TABLE))
            spots.append((i / across, j / up))
    for j in range(up):
        for i in range(across):
            a = j * (across + 1) + i
            faces.append((a, a + 1, a + across + 2, a + across + 1))
    mesh = solid("glass", points, faces)
    layer = mesh.uv_layers.new()
    for loop in mesh.loops:
        layer.data[loop.index].uv = spots[loop.vertex_index]

    material = surface("glass", (0.01, 0.012, 0.011), 0.12, emission_strength=1.7)
    add(scene, "glass", mesh, material)
    nodes, links = material.node_tree.nodes, material.node_tree.links
    shader = nodes["Principled BSDF"]
    picture = nodes.new("ShaderNodeTexImage")
    picture.image = image = bpy.data.images.new("tape", 640, 480)
    image.source = "FILE"

    def maths(kind: str, a: object, b: object) -> bpy.types.NodeSocket:
        node = nodes.new("ShaderNodeMath")
        node.operation = kind
        for socket, value in zip(node.inputs, (a, b), strict=False):
            if isinstance(value, bpy.types.NodeSocket):
                links.new(value, socket)
            else:
                socket.default_value = value
        return node.outputs[0]

    spot = nodes.new("ShaderNodeSeparateXYZ")
    links.new(nodes.new("ShaderNodeTexCoord").outputs["UV"], spot.inputs[0])
    u, v = spot.outputs["X"], spot.outputs["Y"]
    depth = nodes.new("ShaderNodeValue").outputs[0]
    wave = maths("SINE", maths("MULTIPLY", v, LINES * 2 * math.pi), 0)
    dark = maths("MULTIPLY", maths("ADD", maths("MULTIPLY", wave, 0.5), 0.5), depth)
    bright = maths("SUBTRACT", 1.0, dark)
    # The picture fades out before the edge of the tube, as an oval with square shoulders.
    far_u = maths("POWER", maths("ABSOLUTE", maths("SUBTRACT", maths("MULTIPLY", u, 2), 1), 0), 10)
    far_v = maths("POWER", maths("ABSOLUTE", maths("SUBTRACT", maths("MULTIPLY", v, 2), 1), 0), 10)
    edge = maths("MULTIPLY", maths("SUBTRACT", 1.0, maths("ADD", far_u, far_v)), 3.0)
    lit = maths("MULTIPLY", bright, maths("MINIMUM", maths("MAXIMUM", edge, 0.0), 1.0))
    # Red, green and blue stripes, seen only where the lines are.
    stripes = nodes.new("ShaderNodeCombineColor")
    for n, channel in enumerate(("Red", "Green", "Blue")):
        phase = maths("ADD", maths("MULTIPLY", u, LINES * 8 / 3 * math.pi), n * 2 * math.pi / 3)
        band = maths("ADD", maths("MULTIPLY", maths("SINE", phase, 0), 0.5), 0.5)
        level = maths("SUBTRACT", 1.0, maths("MULTIPLY", band, depth))
        links.new(maths("MULTIPLY", level, lit), stripes.inputs[channel])
    product = nodes.new("ShaderNodeVectorMath")
    product.operation = "MULTIPLY"
    links.new(picture.outputs["Color"], product.inputs[0])
    links.new(stripes.outputs[0], product.inputs[1])
    links.new(product.outputs[0], shader.inputs["Emission Color"])
    return image, depth
