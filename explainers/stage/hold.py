"""A river boat of paper at a dock. Its near side comes off, and its hold has a floor of planks with
water under it, where larvae live.

`cut` takes the near side off, `open` lifts the planks, `tube` pours larvicide under them, `slip`
lays the certificate on the boat, and `leaves` lets the boat go. `bare` is a dock without
certificates.
"""

import math
import random
from pathlib import Path

import bpy
from jar import Larva, clear, skin
from mathutils import Vector
from parts import (
    ASSETS,
    FPS,
    TABLE,
    Camera,
    Place,
    Set,
    add,
    daylight,
    fibrous,
    roughen,
    solid,
    surface,
    table,
    turned,
)

LONG, BEAM, HIGH = 0.36, 0.062, 0.074
FLOOR, WATER, BOTTOM = 0.040, 0.027, 0.0022
CARD = 0.0018  # how thick the hull is
PLANK = 0.0215  # along the boat
LIFTED = range(5, 12)  # the planks that come up, from the stern
TUBE = 0.030  # where the tube goes in, along the boat
DOCK, DOCK_TOP = -0.215, 0.046  # its edge, and its height
SLIP = (0.078, 0.046)
LARVAE = 24

# Seconds that each act takes.
CUTS, LIFTS, LOWERS, SINKS, CARRIES, SAILS = 1.4, 0.7, 1.1, 2.4, 1.3, 4.0


def build(scene: bpy.types.Scene, models: Path, _out: Path, _shots: list[dict]) -> Set:
    table(scene, models)
    daylight(scene, 24)
    dock(scene)

    ship, near = holder(scene, "ship"), holder(scene, "near side")
    near.parent = ship
    planks = half(scene, ship, 1)
    half(scene, near, -1)
    cargo(scene, ship)
    bilge(scene, ship)
    larvae = brood(scene, ship)

    tube = pipe(scene)
    tube.parent = ship
    slip = certificate(scene)

    def pose(shot: dict, n: int) -> None:
        def since(act: str) -> float:
            """Seconds since it began: below 0 if it did not, and endless if it is long done."""
            if act not in shot["acts"]:
                return -math.inf
            return n / FPS - shot["wait"] if shot["acts"][act] else math.inf

        off = eased(since("cut") / CUTS)
        near.location = (-0.03 * off, -0.10 * off, 0.42 * off**2)
        for part in near.children_recursive:
            part.hide_render = off >= 1

        for k, plank in enumerate(planks[i] for i in LIFTED):
            up = eased((since("open") - 0.16 * k) / LIFTS)
            plank.rotation_euler.x = -math.radians(97 + 3 * math.sin(k * 5)) * up

        poured = since("tube")
        pulled = eased((poured - LOWERS - SINKS) / LOWERS)
        lowered = eased(poured / LOWERS) - pulled
        tube.location = (TUBE, 0.020, FLOOR + 0.16 * (1 - lowered))
        for part in (tube, *tube.children):
            part.hide_render = poured < 0 or pulled >= 1
        second = (shot["first"] + n) / FPS
        for k, larva in enumerate(larvae):
            # The larvicide reaches the near ones first.
            reached = poured - LOWERS - 9 * abs(larva.root.x - TUBE) - 0.05 * (k % 5)
            larva.move(second, eased(reached / SINKS), BOTTOM + keel(larva.root.x))

        gone = max(since("leaves") / SAILS, 0.0)
        ship.location = (0.9 * min(gone, 2.0) ** 2, 0, TABLE)
        ship.rotation_euler = (
            0.02 * math.sin(gone * 14) * min(gone * 4, 1),
            -0.03 * min(gone, 1),
            0,
        )
        carried(slip, eased(since("slip") / CARRIES), ship.location)
        for part in (slip, *slip.children):
            part.hide_render = "bare" in shot["acts"]

    middle = Vector((-0.012, 0, TABLE))
    cameras = {
        "ship": Camera(middle + Vector((-0.04, -0.46, 0.37)), middle + Vector((0, 0, 0.03)), 42, 8),
        "hold": Camera((0.045, -0.225, TABLE + 0.118), (0.022, 0.012, TABLE + 0.028), 48, 9),
        "water": Camera((0.050, -0.150, TABLE + 0.050), (0.030, 0.0, TABLE + 0.022), 55, 11),
        "dock": Camera((-0.225, -0.23, TABLE + 0.23), (-0.235, 0.0, TABLE + 0.048), 48, 8),
    }  # fmt: skip
    return Set(scene, cameras, pose, bounces=12)


def eased(share: float) -> float:
    share = min(max(share, 0.0), 1.0)
    return share * share * (3 - 2 * share)


def holder(scene: bpy.types.Scene, name: str) -> bpy.types.Object:
    return add(scene, name, None)


def keel(x: float) -> float:
    """The hull is flat below and rises to its bow, on +X."""
    return 0.034 * max(2 * x / LONG - 0.45, 0) ** 2 / 0.55**2


def rim(x: float) -> float:
    return HIGH + 0.020 * max(2 * x / LONG, 0) ** 2 + 0.004 * max(-2 * x / LONG, 0) ** 2


def half_beam(x: float, z: float) -> float:
    """How far the hull reaches to one side at a height."""
    u = 2 * x / LONG
    widest = BEAM * (1 - max(u, 0) ** 2.6 - 0.22 * max(-u, 0) ** 4)
    share = min(max((z - keel(x)) / (rim(x) - keel(x)), 0.0), 1.0)
    return max(widest, 0.0) * math.sqrt(1 - (1 - min(share / 0.4, 1)) ** 2) * (0.90 + 0.10 * share)


def half(scene: bpy.types.Scene, holds: bpy.types.Object, side: int) -> list[bpy.types.Object]:
    """One side of the boat, cut along its middle: hull, roof and floor. Returns the planks."""
    paper = surface("hull", (0.78, 0.64, 0.43), 0.85)
    fibrous(paper)
    blue = surface("roof", (0.13, 0.17, 0.22), 0.8)
    wood = surface("plank", (0.30, 0.17, 0.08), 0.7)
    roughen(wood, 60, 0.0003)

    along, up = 64, 16
    points, faces = [], []
    for i in range(along + 1):
        x = (i / along - 0.5) * LONG
        for k in range(up + 1):
            z = keel(x) + (rim(x) - keel(x)) * (k / up) ** 1.6
            points.append((x, side * half_beam(x, z), z))
    row = up + 1
    faces = [(i * row + k, i * row + k + 1, (i + 1) * row + k + 1, (i + 1) * row + k)
             for i in range(along) for k in range(up)]  # fmt: skip
    points.append((-LONG / 2, 0, rim(-LONG / 2)))
    faces.append((*range(row), len(points) - 1))
    hull = add(scene, "hull", solid("hull", points, faces), paper)
    hull.modifiers.new("thick", "SOLIDIFY").thickness = CARD * side
    hull.parent = holds

    # The roof stands over the stern on posts, and the hold is open to the sky.
    stern, fore, top = -LONG * 0.47, -LONG * 0.10, HIGH + 0.050
    bow = [(stern, 0, top + 0.009), (fore, 0, top + 0.009),
           (fore, side * BEAM * 1.05, top), (stern, side * BEAM * 1.05, top)]  # fmt: skip
    roof = add(scene, "roof", solid("roof", bow, [(0, 1, 2, 3)], smooth=False), blue)
    roof.modifiers.new("thick", "SOLIDIFY").thickness = 0.0012
    roof.parent = holds
    for x in (stern + 0.012, (stern + fore) / 2, fore - 0.006):
        foot = rim(x) - 0.004
        post = box(scene, (0.003, 0.003, top - foot), paper)
        post.location = (x, side * (half_beam(x, foot) - 0.002), (top + foot) / 2)
        post.parent = holds

    planks = []
    for k in range(int(LONG * 0.86 / PLANK)):
        x = -LONG * 0.485 + PLANK * (k + 0.5)
        reach = min(half_beam(x - PLANK / 2, FLOOR), half_beam(x + PLANK / 2, FLOOR)) - CARD
        # It turns on its far end, so that is its origin.
        plank = box(scene, (PLANK - 0.0012, reach, 0.0022), wood, (0, -side * reach / 2, 0))
        plank.location = (x, side * reach, FLOOR)
        plank.parent = holds
        planks.append(plank)
    return planks


def box(
    scene: bpy.types.Scene, size: Place, material: bpy.types.Material, middle: Place = (0, 0, 0)
) -> bpy.types.Object:
    corners = [
        tuple(m + s * way for m, s, way in zip(middle, size, ways, strict=True))
        for ways in [(x, y, z) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)]
    ]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return add(scene, "box", solid("box", corners, faces, smooth=False), material)


def cargo(scene: bpy.types.Scene, ship: bpy.types.Object) -> None:
    """Crates under the roof and at the bow, clear of the planks that lift."""
    card = surface("crate", (0.42, 0.29, 0.16), 0.85)
    roughen(card, 70, 0.0003)
    for x, y, size, turn in (
        (-0.140, 0.024, 0.026, 0.1), (-0.108, 0.028, 0.022, -0.2), (-0.138, 0.026, 0.018, 0.4),
        (0.106, 0.016, 0.018, 0.2),
    ):  # fmt: skip
        crate = box(scene, (size, size, size), card)
        stacked = 0.026 if size == 0.018 and x < 0 else 0.0
        crate.location = (x, y, FLOOR + 0.0013 + stacked + size / 2)
        crate.rotation_euler.z = turn
        crate.parent = ship


def bilge(scene: bpy.types.Scene, ship: bpy.types.Object) -> None:
    """The water under the floor. Its cut face is flat, like cast resin."""
    along, up = 60, 12
    points, faces = [], []
    ends = [x for x in (k * 0.001 for k in range(180)) if keel(x) < WATER - 0.004]
    start, end = -LONG / 2 + CARD, max(ends)

    for i in range(along + 1):
        x = start + (end - start) * i / along
        low = keel(x) + CARD * 0.8
        ring = []
        for k in range(up + 1):
            z = low + (WATER - low) * k / up
            # It runs into the hull: a gap of air between them would show as a bright line.
            ring.append((x, max(half_beam(x, z) - CARD * 0.7, 0.0008), z))
        points += [*ring, (x, 0.0006, WATER), (x, 0.0006, low)]

    row = up + 3
    faces = [
        (a + k, a + (k + 1) % row, a + row + (k + 1) % row, a + row + k)
        for a in range(0, along * row, row)
        for k in range(row)
    ]
    faces += [tuple(range(row)), tuple(along * row + k for k in reversed(range(row)))]

    mesh = solid("bilge", points, faces, smooth=False)
    add(scene, "bilge", mesh, clear("bilge", (0.66, 0.68, 0.58), 1.33)).parent = ship


def brood(scene: bpy.types.Scene, ship: bpy.types.Object) -> list[Larva]:
    chance, body = random.Random(11), skin()
    larvae = []
    for k in range(LARVAE):
        x = -0.045 + 0.130 * (k + chance.random()) / LARVAE
        # Most hang near the cut, where the camera sees them.
        root = Vector((x, 0.004 + 0.034 * chance.random() ** 1.8, WATER - 0.0002))
        larva = Larva(scene, chance, body, k, root, deep=0.2)
        larva.body.parent = ship
        larvae.append(larva)
    return larvae


def pipe(scene: bpy.types.Scene) -> bpy.types.Object:
    """A tube with a funnel. Its foot is 2 cm under its origin, in the water."""
    brass = surface("brass", (0.62, 0.42, 0.16), 0.3, metallic=1.0)
    outline = [(0.0022, -0.020), (0.0022, 0.050), (0.0100, 0.066), (0.0106, 0.066),
               (0.0032, 0.049), (0.0030, -0.020)]  # fmt: skip
    return add(scene, "tube", turned("tube", outline, 32), brass)


def dock(scene: bpy.types.Scene) -> None:
    wood = surface("dock", (0.20, 0.125, 0.07), 0.75)
    roughen(wood, 50, 0.0004)
    for k in range(7):
        board = box(scene, (0.0225, 0.17, 0.005), wood)
        board.location = (DOCK - 0.012 - 0.0245 * k, 0.012 + 0.002 * math.sin(k * 7),
                          TABLE + DOCK_TOP - 0.0025)  # fmt: skip
        board.rotation_euler.z = 0.012 * math.sin(k * 3)
    for x in (DOCK - 0.012, DOCK - 0.150):
        for y in (-0.055, 0.080):
            post = add(scene, "post", turned("post", [
                (0.0001, 0.0), (0.005, 0.0), (0.005, DOCK_TOP + 0.014), (0.0001, DOCK_TOP + 0.015),
            ], 20), wood)  # fmt: skip
            post.location = (x, y, TABLE)


def certificate(scene: bpy.types.Scene) -> bpy.types.Object:
    """A slip with only the words that the report quotes."""
    wide, deep = SLIP
    steps = 16
    points = [
        ((i / steps - 0.5) * wide, y * deep, 0.0018 * (2 * i / steps - 1) ** 10)
        for i in range(steps + 1) for y in (-0.5, 0.5)
    ]  # fmt: skip
    faces = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(steps)]
    paper = surface("slip", (0.80, 0.74, 0.60), 0.8)
    slip = add(scene, "slip", solid("slip", points, faces), paper)
    slip.modifiers.new("thick", "SOLIDIFY").thickness = 0.0004

    ink = surface("ink", (0.02, 0.018, 0.02), 0.7)
    font = bpy.data.fonts.load(str(ASSETS / "OldStandard-Regular.ttf"), check_existing=True)
    for text, y in (("Patente de Protección", 0.006), ("anti-stegómyca", -0.007)):
        curve = bpy.data.curves.new("words", "FONT")
        curve.body, curve.font, curve.size = text, font, 0.0070
        curve.extrude = 0.0001
        curve.align_x, curve.align_y = "CENTER", "CENTER"
        words = add(scene, "words", curve, ink)
        words.location = (0, y, 0.0003)
        words.parent = slip
    return slip


def carried(slip: bpy.types.Object, share: float, ship: Vector) -> None:
    """From the dock to the edge of the boat's roof, where it hangs. Then it goes with the boat."""
    here = Vector((DOCK - 0.050, -0.018, TABLE + DOCK_TOP + 0.0006))
    there = ship + Vector((-LONG * 0.285, -0.004, HIGH + 0.036))
    slip.location = here.lerp(there, share) + Vector((0, 0, 0.05 * math.sin(math.pi * share)))
    slip.rotation_euler = (1.3 * share, 0.12 * math.sin(math.pi * share), 0.07 * (1 - share))
