"""A number as things to count: folded paper boats or houses on a table, some with a red pin."""

import math
import random
from dataclasses import dataclass
from pathlib import Path

import bpy
from atlas import RED, pin, pull, stick
from mathutils import Vector
from origami import boat, house
from parts import FPS, TABLE, Camera, Set, add, daylight, label, table

FIRST = 0.4  # seconds into the shot when the first pin lands
# How long each thing is, and how far apart the rows stand, in lengths.
SIZES = {"boats": (0.046, 1.25), "houses": (0.026, 1.85)}
LEAST = 0.30  # metres that the camera frames, so a label fits beside a few things


@dataclass(frozen=True)
class Crowd:
    """The things of one count, their pins and labels, and the cameras that frame them."""

    things: list[bpy.types.Object]
    heads: list[bpy.types.Object]
    found: list[Vector]
    tags: dict[str, bpy.types.Object]
    cameras: dict[str, Camera]


def build(scene: bpy.types.Scene, models: Path, _out: Path, shots: list[dict]) -> Set:
    table(scene, models)
    daylight(scene, 26)
    counts = dict.fromkeys(s["count"] for s in shots)
    crowds = {n: gathered(scene, [s for s in shots if s["count"] == n]) for n in counts}

    def pose(shot: dict, n: int) -> None:
        for count, crowd in crowds.items():
            here = count == shot["count"]
            for thing in crowd.things:
                thing.hide_render = not here
            stand(crowd, shot, n, shot["marked"] if here else 0)

    return Set(
        scene,
        {},
        pose,
        labels={
            text: [tag, *tag.children]
            for crowd in crowds.values()
            for text, tag in crowd.tags.items()
        },
        follow=lambda shot: crowds[shot["count"]].cameras[shot["camera"]],
    )


def stand(crowd: Crowd, shot: dict, n: int, marked: int) -> None:
    """The pins land one after another."""
    apart = shot["frames"] / FPS * 0.6 / max(marked, 1)
    if "out" in shot["acts"]:
        # They come out as they went in, one after another.
        for k, (head, foot) in enumerate(zip(crowd.heads, crowd.found, strict=True)):
            pull(head, foot, n / FPS - FIRST - k * apart if k < marked else math.inf)
        return
    for k, (head, foot) in enumerate(zip(crowd.heads, crowd.found, strict=True)):
        if k < marked:
            stick(head, foot, n / FPS - FIRST - k * apart)
        else:
            for part in (head, *head.children):
                part.hide_render = True


def gathered(scene: bpy.types.Scene, shots: list[dict]) -> Crowd:
    kind, count = shots[0]["set"], shots[0]["count"]
    (size, gap), chance = SIZES[kind], random.Random(count)
    thing = boat(size) if kind == "boats" else house(size)
    top = max(v.co.z for v in thing.vertices)

    wide = math.ceil(math.sqrt(count * 2))
    deep = math.ceil(count / wide)
    across, back = size * 1.35, size * gap
    things, tops = [], []
    for k in range(count):
        x = (k % wide - (wide - 1) / 2) * across + chance.uniform(-0.1, 0.1) * size
        y = ((deep - 1) / 2 - k // wide) * back + chance.uniform(-0.1, 0.1) * size
        one = add(scene, "paper", thing)
        one.location, one.rotation_euler.z = (x, y, TABLE), chance.uniform(-0.22, 0.22)
        things.append(one)
        tops.append(Vector((x, y, TABLE + top - 0.004)))

    heads = [pin(scene, RED) for _ in range(max(s["marked"] for s in shots))]
    # Scattered, as they were found, and not the first rows.
    found = chance.sample(tops, len(heads))

    near = -deep * back / 2
    tags = {}
    for text in {s["text"] for s in shots if s["text"]}:
        tag = tags[text] = label(scene, text, 0.017)
        tag.location = (0, near - 0.026, TABLE + 0.001)
        tag.rotation_euler.z = math.radians(-1.5)

    middle = Vector((0, -0.012, TABLE))
    far = max(wide * across, LEAST)
    # A big crowd is seen from higher up, or the end of the table shows behind it.
    back_off, up = (1.12, 0.94) if count <= 100 else (0.74, 1.26)
    cameras = {
        "all": Camera(middle + Vector((0.03, -far * back_off, far * up)), middle, 42, 8),
        "near": Camera(
            Vector((-far * 0.12, near - far * 0.28, TABLE + 0.10)),
            Vector((far * 0.06, near + back * 1.5, TABLE + 0.01)), 50, 5.6,
        ),
    }  # fmt: skip
    return Crowd(things, heads, found, tags, cameras)
