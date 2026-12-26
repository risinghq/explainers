"""What a street and a house have besides walls: poles, wires, steps, benches, bottles, a bucket.

Each thing is there because the place would not work without it.
"""

import bpy
from parts import Place, add, solid, turned
from staged import PALE, PLAIN, plain

Corners = tuple[Place, Place]

KERB = -2.0  # where the pavement of the station ends and the road begins
BOTTLE = [(0.0, 0.0), (0.04, 0.0), (0.04, 0.15), (0.014, 0.21), (0.014, 0.27), (0.0, 0.27)]
BUCKET = [(0.0, 0.0), (0.12, 0.0), (0.17, 0.3), (0.16, 0.3), (0.115, 0.03), (0.0, 0.03)]


def blocks(
    scene: bpy.types.Scene, name: str, boxes: list[Corners], material: bpy.types.Material
) -> bpy.types.Object:
    """Many boxes as one model, each from its low corner to its high one."""
    points, faces = [], []
    for (a, b, c), (d, e, f) in boxes:
        k = len(points)
        points += [(x, y, z) for z in (c, f) for x, y in ((a, b), (d, b), (d, e), (a, e))]
        faces += [(k + 3, k + 2, k + 1, k), (k + 4, k + 5, k + 6, k + 7), (k, k + 1, k + 5, k + 4),
                  (k + 1, k + 2, k + 6, k + 5), (k + 2, k + 3, k + 7, k + 6),
                  (k + 3, k, k + 4, k + 7)]  # fmt: skip
    return add(scene, name, solid(name, points, faces, smooth=False), material)


def round_things(
    scene: bpy.types.Scene,
    outline: list[tuple[float, float]],
    places: list[Place],
    material: bpy.types.Material,
    size: float = 1.0,
) -> None:
    """The same turned thing at each of the places."""
    for place in places:
        thing = add(scene, "round", turned("round", outline, around=20), material)
        thing.location, thing.scale = place, (size,) * 3


def wired(scene: bpy.types.Scene, along: list[float]) -> None:
    """Wooden poles on the kerb, and the wires that hang between them."""
    wood, y, high = plain("pole", PLAIN * 0.7), KERB + 0.25, 7.6
    pole = [(0.0, 0.0), (0.13, 0.0), (0.085, high), (0.0, high)]
    round_things(scene, pole, [(x, y, 0) for x in along], wood)

    hooks = [(-0.75, high - 0.5), (-0.35, high - 0.5), (0.35, high - 0.5), (0.75, high - 0.5),
             (-0.45, high - 1.1), (0.45, high - 1.1)]  # fmt: skip
    arms, cups = [], []
    for x in along:
        for z, half in ((high - 0.62, 0.9), (high - 1.22, 0.6)):
            arms.append(((x - 0.12, y - half, z), (x - 0.03, y + half, z + 0.1)))
        cups += [((x - 0.1, y + aside - 0.025, z - 0.02), (x - 0.05, y + aside + 0.025, z + 0.08))
                 for aside, z in hooks]  # fmt: skip
    blocks(scene, "arms", arms, wood)
    blocks(scene, "cups", cups, plain("frame", PALE))

    for before, after in zip(along, along[1:], strict=False):
        for n, (aside, z) in enumerate(hooks):
            start, end = ((x - 0.07, y + aside, z + 0.06) for x in (before, after))
            hanging(scene, start, end, 0.45 + 0.06 * n)


def hanging(scene: bpy.types.Scene, start: Place, end: Place, sag: float) -> None:
    """A wire or a rope between two points."""
    curve = bpy.data.curves.new("wire", "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", 0.012, 1
    line, steps = curve.splines.new("POLY"), 14
    line.points.add(steps)

    for k, point in enumerate(line.points):
        t = k / steps
        x, y, z = (a + (b - a) * t for a, b in zip(start, end, strict=True))
        point.co = (x, y, z - sag * 4 * t * (1 - t), 1)
    add(scene, "wire", curve, plain("wire", 0.02))


def square(scene: bpy.types.Scene, left: float) -> None:
    """Steps before the station, and benches between its arches."""
    trim, wood = plain("trim", PLAIN * 1.5), plain("crate", PLAIN * 1.3)
    steps = [((left + 1.4, -0.75, 0), (left + 18.6, 0, 0.28)),
             ((left + 1.1, -1.1, 0), (left + 18.9, 0, 0.14))]  # fmt: skip
    blocks(scene, "steps", steps, trim)

    benches = []
    for x in (left + 6.1, left + 12.2):
        benches += [
            ((x, -0.62 + k * 0.13, 0.72), (x + 1.7, -0.52 + k * 0.13, 0.76)) for k in range(3)
        ]
        benches += [
            ((x, -0.2, 0.9 + k * 0.16), (x + 1.7, -0.17, 1.02 + k * 0.16)) for k in range(2)
        ]
        benches += [((x + a, -0.62, 0.28), (x + a + 0.06, -0.17, 0.72)) for a in (0.1, 1.54)]
    blocks(scene, "benches", benches, wood)
