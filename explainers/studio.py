"""The set: an old television in a dark room, playing the tape. Runs inside Blender.

    blender -b --factory-startup --python studio.py -- EPISODE_OUT MODELS TARGET draft|look|final

`look` films the middle frame of each shot at final quality. Frames that exist are kept, so a
stopped render goes on where it was.
"""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

TABLE = 0.799
# The glass of Television_01, in metres from its foot.
LEFT, RIGHT, BOTTOM, TOP = -0.248, 0.118, 0.1215, 0.399
SCREEN = Vector(((LEFT + RIGHT) / 2, -0.19, TABLE + (BOTTOM + TOP) / 2))

# Where the camera starts and ends, what it looks at (both from the screen's centre), its lens.
CAMERAS = {
    "room": ((0.5, -1.65, 0.14), (0.32, -1.3, 0.07), (0.09, 0, -0.02), (0.08, 0, -0.01), 42),
    "screen": ((0.05, -1.02, 0.01), (0.02, -0.86, 0.0), (0.02, 0, 0), (0.0, 0, 0), 50),
    "tight": ((-0.05, -0.62, 0.02), (-0.02, -0.52, 0.0), (0, 0, 0), (0, 0, 0), 50),
    "macro": ((-0.1, -0.42, -0.04), (0.02, -0.36, 0.0), (-0.03, 0, -0.01), (0.01, 0, 0), 52),
    "side": ((-0.72, -0.74, 0.12), (-0.58, -0.72, 0.08), (0.02, 0, 0), (0.02, 0, 0), 45),
}


def main() -> None:
    args = sys.argv[sys.argv.index("--") + 1 :]
    episode, models, target = (Path(a) for a in args[:3])
    quality = args[3]
    shots = json.loads((episode / "shots.json").read_text(encoding="utf-8"))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    television = bring(models, "Television_01")
    television.location.z = TABLE
    bring(models, "wooden_table_02").scale = (1.5, 1.2, 1)
    hide_brand()
    tape, lines = glass(television)
    room()
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    settings(scene, draft=quality == "draft")

    target.mkdir(parents=True, exist_ok=True)
    for shot in shots:
        for n in [shot["frames"] // 2] if quality == "look" else range(shot["frames"]):
            frame = shot["first"] + n
            path = target / f"{frame:05}.jpg"
            if path.exists():
                continue
            tape.filepath = str(episode / "tape" / f"{frame:05}.jpg")
            tape.reload()
            aim(camera, shot["camera"], n / max(shot["frames"] - 1, 1), frame)
            # Seen from afar the lines would beat against the pixels of the render.
            lines.default_value = {"macro": 0.55, "tight": 0.3}.get(shot["camera"], 0.0)
            scene.cycles.seed = frame
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)


def bring(models: Path, name: str) -> bpy.types.Object:
    with bpy.data.libraries.load(str(models / f"{name}.blend")) as (_, wanted):
        wanted.objects = [name]
    bpy.context.scene.collection.objects.link(wanted.objects[0])
    return wanted.objects[0]


def hide_brand() -> None:
    """The model carries a name that a real company also uses."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.213, -0.1895, TABLE + 0.4115))
    plate = bpy.context.object
    plate.scale = (0.122, 0.004, 0.03)
    plate.data.materials.append(surface("plate", (0.02, 0.018, 0.016), 0.45))


def glass(television: bpy.types.Object) -> tuple[bpy.types.Image, bpy.types.NodeSocket]:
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
    mesh = bpy.data.meshes.new("glass")
    mesh.from_pydata(points, [], faces)
    layer = mesh.uv_layers.new()
    for loop in mesh.loops:
        layer.data[loop.index].uv = spots[loop.vertex_index]
    mesh.shade_smooth()
    sheet = bpy.data.objects.new("glass", mesh)
    bpy.context.scene.collection.objects.link(sheet)

    material = bpy.data.materials.new("glass")
    mesh.materials.append(material)
    nodes, links = material.node_tree.nodes, material.node_tree.links
    shader = nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (0.01, 0.012, 0.011, 1)
    shader.inputs["Roughness"].default_value = 0.12
    shader.inputs["Emission Strength"].default_value = 1.7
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
    wave = maths("SINE", maths("MULTIPLY", v, 240 * 2 * math.pi), 0)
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
        phase = maths("ADD", maths("MULTIPLY", u, 320 * 2 * math.pi), n * 2 * math.pi / 3)
        band = maths("ADD", maths("MULTIPLY", maths("SINE", phase, 0), 0.5), 0.5)
        level = maths("SUBTRACT", 1.0, maths("MULTIPLY", band, depth))
        links.new(maths("MULTIPLY", level, lit), stripes.inputs[channel])
    product = nodes.new("ShaderNodeVectorMath")
    product.operation = "MULTIPLY"
    links.new(picture.outputs["Color"], product.inputs[0])
    links.new(stripes.outputs[0], product.inputs[1])
    links.new(product.outputs[0], shader.inputs["Emission Color"])
    return image, depth


def room() -> None:
    bpy.ops.mesh.primitive_plane_add(size=6, location=(0, 0.75, 1.5), rotation=(math.pi / 2, 0, 0))
    bpy.context.object.data.materials.append(surface("wall", (0.16, 0.12, 0.085), 0.85))
    lamp("lamp", (1.15, -0.25, 1.5), (1.0, 0.55, 0.25), power=16, size=0.25)
    lamp("window", (-1.8, -1.7, 1.9), (0.35, 0.5, 1.0), power=38, size=1.2)


def lamp(
    name: str,
    place: tuple[float, float, float],
    colour: tuple[float, float, float],
    *,
    power: float,
    size: float,
) -> None:
    light = bpy.data.lights.new(name, "AREA")
    light.energy, light.color, light.size = power, colour, size
    source = bpy.data.objects.new(name, light)
    source.location = place
    source.rotation_euler = (SCREEN - Vector(place)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(source)


def surface(name: str, colour: tuple[float, float, float], rough: float) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*colour, 1)
    shader.inputs["Roughness"].default_value = rough
    return material


def aim(camera: bpy.types.Object, name: str, t: float, frame: int) -> None:
    start, end, look_start, look_end, lens = CAMERAS[name]
    second = frame / 24
    distance = Vector(start).length
    # A hand holds the camera, so it is never quite still.
    sway = Vector((
        math.sin(second * 1.7) + 0.5 * math.sin(second * 3.9 + 1),
        0,
        math.sin(second * 2.3 + 2) + 0.4 * math.sin(second * 5.1),
    ))  # fmt: skip
    eye = SCREEN + Vector(start).lerp(Vector(end), t) + sway * 0.0022 * distance
    look = SCREEN + Vector(look_start).lerp(Vector(look_end), t)
    camera.location = eye
    camera.rotation_euler = (look - eye).to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = lens
    camera.data.clip_start = 0.01
    camera.data.dof.use_dof = True
    camera.data.dof.focus_distance = (look - eye).length
    camera.data.dof.aperture_fstop = 5.6 if name == "macro" else 2.8


def settings(scene: bpy.types.Scene, *, draft: bool) -> None:
    render = scene.render
    render.resolution_x, render.resolution_y = (640, 360) if draft else (1920, 1080)
    render.image_settings.media_type = "IMAGE"
    render.image_settings.file_format = "JPEG"
    render.image_settings.quality = 96
    render.use_persistent_data = True
    render.engine = "CYCLES"
    scene.cycles.samples = 8 if draft else 48
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.view_settings.look = "AgX - Medium High Contrast"
    cards = bpy.context.preferences.addons["cycles"].preferences
    cards.compute_device_type = "OPTIX"
    cards.refresh_devices()
    for device in cards.devices:
        device.use = device.type == "OPTIX"
    scene.cycles.device = "GPU"
    scene.cycles.denoiser = "OPTIX"


main()
