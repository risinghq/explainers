"""A number as things to count: folded paper boats or houses on a table, some with a red pin."""

import math
import random
from pathlib import Path

import bpy
from atlas import RED, TABLE, pin, stick
from mathutils import Vector
from origami import boat, house
from parts import FPS, Camera, Set, add, bring, label, lamp

FIRST = 0.4  # seconds into the shot when the first pin lands
# How long each thing is, and how far apart the rows stand, in lengths.
SIZES = {"boats": (0.046, 1.25), "houses": (0.026, 1.85)}


def build(scene: bpy.types.Scene, models: Path, _out: Path, shots: list[dict]) -> Set:
    kind, count = shots[0]["set"], shots[0]["count"]
    bring(scene, models, "wooden_table_02")[0].scale = (1.5, 1.2, 1)
    (size, gap), chance = SIZES[kind], random.Random(count)
    thing = boat(size) if kind == "boats" else house(size)
    top = max(v.co.z for v in thing.vertices)
    wide = math.ceil(math.sqrt(count * 2))
    deep = math.ceil(count / wide)
    across, back = size * 1.35, size * gap
    tops = []
    for k in range(count):
        x = (k % wide - (wide - 1) / 2) * across + chance.uniform(-0.1, 0.1) * size
        y = ((deep - 1) / 2 - k // wide) * back + chance.uniform(-0.1, 0.1) * size
        one = add(scene, "paper", thing)
        one.location, one.rotation_euler.z = (x, y, TABLE), chance.uniform(-0.22, 0.22)
        tops.append(Vector((x, y, TABLE + top - 0.004)))
    heads = [pin(scene, RED) for _ in range(max(s["marked"] for s in shots))]
    # Scattered, as they were found, and not the first rows.
    found = chance.sample(tops, len(heads))

    lamp(scene, (-0.75, 0.55, TABLE + 0.5), (0, 0, TABLE), (1.0, 0.66, 0.36), power=17, size=0.09)
    lamp(scene, (0.9, -0.7, TABLE + 0.9), (0, 0, TABLE), (0.35, 0.5, 1.0), power=6, size=0.9)
    near = -deep * back / 2
    tags = {}
    for text in {s["text"] for s in shots if s["text"]}:
        tag = tags[text] = label(scene, text, 0.017)
        tag.location = (0, near - 0.026, TABLE + 0.001)
        tag.rotation_euler.z = math.radians(-1.5)

    def pose(shot: dict, n: int) -> None:
        apart = shot["frames"] / FPS * 0.6 / max(shot["marked"], 1)
        for k, (head, foot) in enumerate(zip(heads, found, strict=True)):
            if k < shot["marked"]:
                stick(head, foot, n / FPS - FIRST - k * apart)
            else:
                for part in (head, *head.children):
                    part.hide_render = True

    middle = Vector((0, -0.012, TABLE))
    far = wide * across
    cameras = {
        "all": Camera(middle + Vector((0.03, -far * 1.12, far * 0.94)), middle, 42, 8),
        "near": Camera(
            Vector((-far * 0.12, near - far * 0.28, TABLE + 0.10)),
            Vector((far * 0.06, near + back * 1.5, TABLE + 0.01)), 50, 5.6,
        ),
    }  # fmt: skip
    return Set(scene, cameras, pose, labels={t: [tag, *tag.children] for t, tag in tags.items()})
