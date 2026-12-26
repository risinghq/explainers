"""Makes the models for the heads that stand for people whose face nobody knows.

    blender -b --python explainers/stage/heads.py -- CLOTHES assets/heads

It is run by hand, like `people.py`, and needs the same extension and clothes. Each head is two
grey pictures: the head as clay, and `NAME-face`, white where the face is. `portraits.py` draws the
first in pencil and leaves the face empty.
"""

import importlib
import math
import sys
from pathlib import Path

import addon_utils
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))

from people import person, strike, worn  # noqa: E402

SIZE = (950, 1250)
ARMS = {
    f"{part}_{side}": (0.03, sign * 0.12, -1)
    for part in ("upperarm", "lowerarm") for side, sign in (("l", 1), ("r", -1))
}  # fmt: skip
# How far each head turns to its left, and leans forward, in degrees.
HEADS = {"left": (24, 3), "front": (-6, 0), "right": (-28, 4)}


def main() -> None:
    assets, out = (Path(a) for a in sys.argv[sys.argv.index("--") + 1 :])
    out.mkdir(parents=True, exist_ok=True)
    addon_utils.enable("bl_ext.user_default.mpfb", default_set=True)
    services = importlib.import_module("bl_ext.user_default.mpfb.services")

    for other in [o for o in bpy.data.objects if o.type in ("MESH", "LIGHT", "CAMERA")]:
        bpy.data.objects.remove(other)
    body = person(services)
    rig = services.HumanService.add_builtin_rig(body, "game_engine")
    suit = assets / "male_elegantsuit01" / "male_elegantsuit01.mhclo"
    services.HumanService.add_mhclo_asset(str(suit), body, subdiv_levels=0)

    crown = max(v.co.z for v in worn(body))
    mark(body, crown)
    clay, blank = clayed(), masked()
    studio(crown)
    dressed = [thing for thing in rig.children_recursive if thing.type == "MESH" and thing != body]
    cloth = [(thing, list(thing.data.materials)) for thing in dressed]

    for name, (turn, lean) in HEADS.items():
        strike(rig, {**ARMS, "neck_01": (lean, turn * 0.4), "head": (lean, turn)})
        wear(body, [clay])
        for thing, own in cloth:
            wear(thing, own)
        photograph(out / f"{name}.png")

        for thing in (body, *dressed):
            wear(thing, [blank])
        photograph(out / f"{name}-face.png")
    print("DONE", list(HEADS))


def mark(body: bpy.types.Object, crown: float) -> None:
    """Keeps, as `face`, how much each point of the skin belongs to the face: the front of the head
    from under the brow's top to over the chin's edge. The ears and the jaw stay."""
    head = [v.co for v in worn(body) if v.co.z > crown - 0.20]
    middle = sum(co.y for co in head) / len(head)
    face = body.data.attributes.new("face", "FLOAT", "POINT")
    for point, kept in zip(body.data.vertices, face.data, strict=True):
        down, front = crown - point.co.z, middle - point.co.y
        inside = 0.055 < down < 0.215 and front > 0.025
        kept.value = float(inside)


def clayed() -> bpy.types.Material:
    material = bpy.data.materials.new("clay")
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (0.8, 0.8, 0.8, 1)
    shader.inputs["Roughness"].default_value = 0.9
    return material


def masked() -> bpy.types.Material:
    """White where `face` is one. What has no such points is black, and hides what is behind it."""
    material = bpy.data.materials.new("blank")
    nodes, links = material.node_tree.nodes, material.node_tree.links
    face, glow = nodes.new("ShaderNodeAttribute"), nodes.new("ShaderNodeEmission")
    face.attribute_name = "face"
    links.new(face.outputs["Fac"], glow.inputs["Strength"])
    links.new(glow.outputs[0], nodes["Material Output"].inputs["Surface"])
    return material


def wear(thing: bpy.types.Object, materials: list) -> None:
    thing.data.materials.clear()
    for material in materials:
        thing.data.materials.append(material)


def studio(crown: float) -> None:
    """A long lens before the head, a lamp high on one side, and a weak one on the other."""
    scene = bpy.context.scene
    middle = Vector((0, 0, crown - 0.17))
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(camera)
    scene.camera, camera.data.lens = camera, 145
    camera.location = middle + Vector((0, -2.0, 0.05))
    camera.rotation_euler = (math.radians(89), 0, 0)

    for place, power in (((-1.1, -1.0, 0.9), 34.0), ((1.4, -0.9, 0.2), 5.0)):
        light = bpy.data.lights.new("lamp", "AREA")
        light.energy, light.size = power, 0.5
        lamp = bpy.data.objects.new("lamp", light)
        scene.collection.objects.link(lamp)
        lamp.location = middle + Vector(place)
        lamp.rotation_euler = (-Vector(place)).to_track_quat("-Z", "Y").to_euler()

    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = SIZE
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"


def photograph(file: Path) -> None:
    bpy.context.scene.render.filepath = str(file)
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
