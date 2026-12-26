"""Makes the inspector: a clothed MakeHuman body in each of four poses, one plain mesh per pose.

    blender -b --python explainers/stage/people.py -- CLOTHES assets/people.blend

It is run by hand, when a pose changes. Blender needs the MPFB extension, and CLOTHES is the folder
`clothes` of MakeHuman's system assets. The film only reads the file that this makes.

A pose gives each limb the way that it points, as (forward, to their left, up), and each part of the
trunk the angle that it leans forward, and the angle that it turns to their left. The film shows the
mesh as one flat shape, so a pose is good when its outline alone tells what the person does.
"""

import importlib
import math
import sys
from pathlib import Path

import addon_utils
import bpy
from mathutils import Matrix, Quaternion, Vector

LEFT = Vector((1, 0, 0))
UP = Vector((0, 0, 1))
FINGERS = ("index", "middle", "ring", "pinky")
CURL = 20.0  # degrees that each joint of a finger closes

# Metres that the cloth stands off the body. The clothes that we have fit like today's.
SHIRT, WAIST, HEM = 0.022, 0.016, 0.042

POSES = {
    "walk": {
        "pelvis": (6, 8), "spine_01": (7, 4), "spine_02": (9, -4), "spine_03": (11, -10),
        "neck_01": (14, 0), "head": (8, 0),
        "thigh_l": (0.52, 0.04, -0.85), "calf_l": (0.40, 0.02, -0.92), "foot_l": (0.95, 0.1, 0.02),
        "ball_l": (0.95, 0.1, 0.2),
        "thigh_r": (-0.26, -0.03, -0.96), "calf_r": (-0.58, 0, -0.81),
        "foot_r": (0.66, -0.1, -0.75), "ball_r": (1, -0.1, -0.05),
        "upperarm_r": (0.42, -0.14, -0.9), "lowerarm_r": (0.80, 0.12, -0.58),
        "hand_r": (0.8, 0.1, -0.6),
        "upperarm_l": (-0.42, 0.2, -0.88), "lowerarm_l": (-0.12, 0.12, -0.98),
        "hand_l": (0.05, 0.05, -1),
    },
    "door": {
        "pelvis": (0, 0), "spine_01": (1, 0), "spine_02": (2, 2), "spine_03": (4, 5),
        "neck_01": (10, 4), "head": (6, 6),
        "thigh_l": (0.05, 0.09, -1), "calf_l": (-0.04, 0.03, -1), "foot_l": (0.9, 0.3, -0.36),
        "thigh_r": (0.12, -0.08, -1), "calf_r": (-0.06, -0.03, -1), "foot_r": (0.95, -0.2, -0.36),
        "upperarm_r": (0.72, -0.16, -0.62), "lowerarm_r": (0.80, 0.05, 0.58),
        "hand_r": (0.85, 0.1, 0.5),
        "upperarm_l": (-0.06, 0.18, -0.98), "lowerarm_l": (0.14, 0.12, -0.98),
        "hand_l": (0.15, 0.02, -1),
    },
    "search": {
        "pelvis": (38, 0), "spine_01": (52, 0), "spine_02": (66, 0), "spine_03": (80, 0),
        "neck_01": (92, 0), "head": (100, 0),
        "thigh_l": (0.30, 0.10, -0.95), "calf_l": (0.12, 0.02, -0.99), "foot_l": (0.95, 0.2, -0.3),
        "thigh_r": (0.10, -0.10, -0.99), "calf_r": (-0.24, -0.04, -0.97),
        "foot_r": (0.92, -0.25, -0.38),
        "upperarm_l": (0.30, 0.22, -0.93), "lowerarm_l": (0.42, -0.22, -0.88),
        "hand_l": (0.5, -0.1, -0.86),
        "upperarm_r": (0.22, -0.24, -0.95), "lowerarm_r": (0.55, 0.2, -0.80),
        "hand_r": (0.7, 0.1, -0.7),
    },
    "reach": {
        "pelvis": (30, 0), "spine_01": (44, -3), "spine_02": (58, -7), "spine_03": (72, -12),
        "neck_01": (82, -8), "head": (84, -4),
        "thigh_l": (0.10, 0.12, -0.98), "calf_l": (-0.10, 0.03, -0.99),
        "foot_l": (0.94, 0.25, -0.3),
        "thigh_r": (0.26, -0.10, -0.96), "calf_r": (0.02, -0.03, -1), "foot_r": (0.95, -0.2, -0.3),
        "upperarm_l": (0.46, 0.10, -0.88), "lowerarm_l": (0.62, 0.0, -0.78),
        "hand_l": (0.7, 0, -0.7),
        "upperarm_r": (-0.62, -0.30, -0.42), "lowerarm_r": (-0.25, 0.05, -0.96),
        "hand_r": (0.0, 0.1, -1),
    },
}  # fmt: skip


def main() -> None:
    assets, out = (Path(a) for a in sys.argv[sys.argv.index("--") + 1 :])
    addon_utils.enable("bl_ext.user_default.mpfb", default_set=True)
    services = importlib.import_module("bl_ext.user_default.mpfb.services")

    body = person(services)
    rig = services.HumanService.add_builtin_rig(body, "game_engine")
    for name in ("male_casualsuit01", "shoes04"):
        file = assets / name / f"{name}.mhclo"
        services.HumanService.add_mhclo_asset(str(file), body, subdiv_levels=0)
    parts = [thing for thing in rig.children_recursive if thing.type == "MESH"]
    for part in parts:
        if "suit" in part.name:
            loosen(part, rig.data.bones["spine_01"].head_local.z)
    crown = max(v.co.z for v in worn(body))

    meshes = {bake(name, rig, parts, crown) for name in POSES}
    bpy.data.libraries.write(str(out), meshes, compress=True, fake_user=True)
    print("DONE", {m.name: len(m.vertices) for m in meshes})


def person(services: object) -> bpy.types.Object:
    look = services.TargetService.get_default_macro_info_dict()
    look.update(gender=1.0, age=0.55, muscle=0.5, weight=0.45, height=0.5, proportions=0.6)
    return services.HumanService.create_human(macro_detail_dict=look)


def loosen(suit: bpy.types.Object, waist: float) -> None:
    """The suit is one piece: what is below the waist, and is not a sleeve, is the trousers. They
    widen to the hem."""
    ease = suit.data.attributes.new("ease", "FLOAT", "POINT")
    for point, kept in zip(suit.data.vertices, ease.data, strict=True):
        at = suit.matrix_world @ point.co
        if at.z < waist and abs(at.x) < 0.27:
            kept.value = HEM + (WAIST - HEM) * at.z / waist
        else:
            kept.value = SHIRT


def worn(body: bpy.types.Object) -> list:
    """The points of the skin, without those that only help to fit clothes."""
    group = body.vertex_groups["body"].index
    return [v for v in body.data.vertices if any(g.group == group for g in v.groups)]


def bake(name: str, rig: bpy.types.Object, parts: list, crown: float) -> bpy.types.Mesh:
    """The whole figure in one pose, that faces +x with its lowest point at 0."""
    strike(rig, POSES[name])
    bpy.context.view_layer.update()
    seen = bpy.context.evaluated_depsgraph_get()

    points, faces = [], []
    for part in parts:
        mesh = bpy.data.meshes.new_from_object(part.evaluated_get(seen), depsgraph=seen)
        gather(points, faces, mesh, part.matrix_world)
    moved = rig.pose.bones["head"].matrix @ rig.data.bones["head"].matrix_local.inverted()
    gather(points, faces, helmet(crown), rig.matrix_world @ moved)

    turn = Matrix.Rotation(math.radians(90), 4, "Z")
    low = Vector((0, 0, min(p.z for p in points)))
    whole = bpy.data.meshes.new(name)
    whole.from_pydata([turn @ (p - low) for p in points], [], faces)
    return whole


def gather(points: list, faces: list, mesh: bpy.types.Mesh, place: Matrix) -> None:
    """Adds a mesh to the points and faces of the whole. Loose cloth stands off by its `ease`."""
    first = len(points)
    ease = mesh.attributes.get("ease")
    off = [kept.value for kept in ease.data] if ease else [0.0] * len(mesh.vertices)
    points += [place @ (v.co + v.normal * e) for v, e in zip(mesh.vertices, off, strict=True)]
    faces += [[first + k for k in face.vertices] for face in mesh.polygons]


def strike(rig: bpy.types.Object, pose: dict) -> None:
    """Turns each bone from the way it points at rest, parents first."""
    turns = {}
    for bone in rig.data.bones:  # Blender lists a parent before its children.
        before = turns[bone.parent.name] if bone.parent else Quaternion()
        now = turned(bone, pose.get(bone.name), before)
        if bone.name.startswith(FINGERS):
            now = before @ Quaternion(curl(rig.data.bones, bone.name[-1]), math.radians(CURL))
        turns[bone.name] = now

        rest = bone.matrix_local.to_quaternion()
        posed = rig.pose.bones[bone.name]
        posed.rotation_mode = "QUATERNION"
        posed.rotation_quaternion = rest.inverted() @ before.inverted() @ now @ rest


def curl(bones: bpy.types.ArmatureBones, side: str) -> Vector:
    """The axis that the fingers of a hand close round: at rest they are a little closed."""
    ends = [bones[f"middle_0{k}_{side}"] for k in (1, 3)]
    ways = [bone.tail_local - bone.head_local for bone in ends]
    return ways[0].cross(ways[1]).normalized()


def turned(bone: bpy.types.Bone, aim: tuple | None, before: Quaternion) -> Quaternion:
    if not aim:
        return before
    if len(aim) == 2:
        lean, turn = (math.radians(a) for a in aim)
        return Quaternion(LEFT, lean) @ Quaternion(UP, turn)
    forward, left, up = aim
    points = before @ (bone.tail_local - bone.head_local)
    return points.rotation_difference(Vector((left, -forward, up))) @ before


def helmet(crown: float) -> bpy.types.Mesh:
    """A sun helmet, longer than it is wide, with a brim that falls at the back and the front."""
    outline = [(0, 0.035), (0.03, 0.034), (0.07, 0.022), (0.098, -0.008), (0.112, -0.05),
               (0.116, -0.085), (0.13, -0.095), (0.165, -0.115), (0.163, -0.121), (0.125, -0.102),
               (0.108, -0.09)]  # fmt: skip
    around = 40
    points = []
    for radius, height in outline:
        for k in range(around):
            a = 2 * math.pi * k / around
            fall = 0.5 * max(radius - 0.12, 0) * math.sin(a) ** 2
            points.append((radius * 0.86 * math.cos(a), radius * 1.06 * math.sin(a) - 0.005,
                           crown + height - fall))  # fmt: skip
    faces = [
        (i * around + k, i * around + (k + 1) % around,
         (i + 1) * around + (k + 1) % around, (i + 1) * around + k)
        for i in range(len(outline) - 1) for k in range(around)
    ]  # fmt: skip
    mesh = bpy.data.meshes.new("helmet")
    mesh.from_pydata(points, [], faces)
    return mesh


if __name__ == "__main__":
    main()
