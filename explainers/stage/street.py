"""A street of card at night, and the inside of one of its houses.

An inspector goes from door to door, and a window lights up in each house they have seen. Where the
larvae are, the light is red.
"""

import random
from dataclasses import dataclass
from pathlib import Path

import bpy
from cutouts import Person, arched, box, card, cut, limb, oval, person, stand
from parts import FPS, Camera, Place, Set, add, label, lamp, solid

HOUSES = 8
WIDE = 0.105  # metres of front for each house
TALL = 0.055  # a person
FRONT = -0.030  # where people walk, in front of the houses
INDOORS = 0.72  # the share of a visit at which the inspector enters and the light comes on
FOUND = (5, 6, 7)  # the houses beside the station
ROOM: Place = (0.0, 3.0, 0.0)  # the room stands far behind the street, out of its sight

LAMPLIGHT: Place = (1.0, 0.62, 0.26)
RED: Place = (1.0, 0.03, 0.02)
SKY: Place = (0.10, 0.20, 0.42)
WALLS: tuple[Place, ...] = (
    (0.34, 0.25, 0.17), (0.22, 0.27, 0.28), (0.40, 0.31, 0.18), (0.30, 0.19, 0.15),
)  # fmt: skip


@dataclass(frozen=True)
class House:
    door: float  # the middle of its door
    lit: bpy.types.Object
    red: bpy.types.Object


@dataclass(frozen=True)
class Room:
    looker: Person
    light: bpy.types.Object  # in the hand of the looker
    larvae: list[bpy.types.Object]  # all that shows only when larvae are found


def build(scene: bpy.types.Scene, _models: Path, _out: Path, shots: list[dict]) -> Set:
    ground(scene, (0, 1.4, 0), (0.055, 0.050, 0.046))
    lamp(scene, (-0.7, -0.7, 0.9), (0, 0, 0.04), (0.60, 0.74, 1.0), power=8.0, size=0.5)
    houses = [house(scene, k) for k in range(HOUSES)]
    behind(scene)
    night(scene)
    station(scene)
    bus = vehicle(scene)
    walker = person(scene, "blue", TALL, hat=True)
    lantern = carried(scene, walker)
    inside = room(scene)

    tags = {}
    for text in dict.fromkeys(s["text"] for s in shots if s["text"]):
        tag = tags[text] = label(scene, text, 0.013)
        tag.location = (0.02, -0.115, 0.001)

    def pose(shot: dict, n: int) -> None:
        acts, second = shot["acts"], n / FPS
        share = n / max(shot["frames"] - 1, 1)
        start, end = shot.get("part", (0.0, 1.0))  # of the street, in this shot
        seen = (start + (end - start) * progress(acts, "visit", share)) * HOUSES
        seen = seen if "visit" in acts else 0.0
        found = progress(acts, "found", share) * len(FOUND)

        for k, one in enumerate(houses):
            red = k in FOUND and FOUND.index(k) < found
            one.red.hide_render = not red
            one.lit.hide_render = red or seen < k + INDOORS
        walk(walker, houses, seen, walking="visit" in acts and acts["visit"])
        lantern.hide_render = walker.body.hide_render

        came = eased((second - 0.3) / 4.6) if acts.get("bus") else float("bus" in acts)
        for thing in (bus, *bus.children):
            thing.hide_render = came <= 0
        stand(bus, (0.72 - 0.33 * came, FRONT - 0.035, 0.0))

        look_in(inside, 9.0 if "larvae" in acts else second)
        for thing in inside.larvae:
            thing.hide_render = "larvae" not in acts

    return Set(
        scene,
        {
            "street": Camera((-0.20, -0.55, 0.070), (0.16, 0.0, 0.080), 38, 8),
            "arrival": Camera((0.08, -0.62, 0.075), (0.36, 0.0, 0.078), 40, 5.6),
            "door": Camera((-0.34, -0.25, 0.055), (-0.20, 0.0, 0.042), 42, 4.0),
            "station": Camera((0.28, -0.52, 0.09), (0.33, 0.0, 0.062), 40, 5.6),
            "room": Camera(
                (ROOM[0] - 0.02, ROOM[1] - 0.30, 0.085), (ROOM[0], ROOM[1], 0.040), 42, 5.6
            ),
        },
        pose,
        labels={text: [tag, *tag.children] for text, tag in tags.items()},
    )


def progress(acts: dict, act: str, share: float) -> float:
    """How far an act is: it runs over its own shot, and later shots find it done."""
    if act not in acts:
        return 0.0
    return min(share * 1.15, 1.0) if acts[act] else 1.0


def eased(share: float) -> float:
    """Quick at first and slow at the end, from 0 to 1."""
    return 1 - (1 - min(max(share, 0.0), 1.0)) ** 2


def ground(scene: bpy.types.Scene, middle: Place, colour: Place) -> None:
    half = 2.6
    corners = [(-half, -half, 0), (half, -half, 0), (half, half, 0), (-half, half, 0)]
    floor = add(scene, "ground", solid("ground", corners, [(0, 1, 2, 3)], smooth=False),
                card("ground", colour))  # fmt: skip
    floor.location = middle


def glow(name: str, colour: Place, strength: float) -> bpy.types.Material:
    known = bpy.data.materials.get(name)
    if known:
        return known
    material = bpy.data.materials.new(name)
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (0, 0, 0, 1)
    shader.inputs["Emission Color"].default_value = (*colour, 1)
    shader.inputs["Emission Strength"].default_value = strength
    return material


def house(scene: bpy.types.Scene, k: int) -> House:
    """One floor, a tall door and a window with bars, as in the old streets of the north coast."""
    chance = random.Random(k + 3)
    left = (k - HOUSES / 2) * WIDE - 0.05
    high = 0.092 + chance.uniform(-0.008, 0.014)
    wall = card(f"wall-{k % len(WALLS)}", WALLS[k % len(WALLS)])
    door = arched(0.016, 0.0, 0.040, 0.064)
    window = box(0.058, 0.024, 0.090, 0.064)
    front = cut(scene, "front", [box(0, 0, WIDE - 0.002, high), door, window], wall)
    stand(front, (left, 0, 0))

    trim = card("trim", (0.50, 0.44, 0.34))
    cornice = cut(scene, "cornice", [box(-0.001, high - 0.008, WIDE - 0.001, high - 0.002)], trim)
    stand(cornice, (left, -0.0014, 0))
    for bar in range(5):
        x = 0.061 + bar * 0.0065
        stand(cut(scene, "bar", [box(x, 0.022, x + 0.0009, 0.066)], trim), (left, -0.0012, 0))

    def light(name: str, colour: Place, strength: float) -> bpy.types.Object:
        shine = cut(scene, name, [box(0.010, 0.001, 0.096, 0.072)], glow(name, colour, strength))
        return stand(shine, (left, 0.012, 0))

    return House(left + 0.028, light("lamplight", LAMPLIGHT, 1.0), light("red", RED, 1.3))


def behind(scene: bpy.types.Scene) -> None:
    """More of the town, only as shapes against the dark."""
    chance = random.Random(8)
    for row in range(1, 4):
        dark = card(f"far-{row}", (0.050 / row, 0.056 / row, 0.066 / row))
        x = -1.1
        while x < 1.1:
            wide = chance.uniform(0.07, 0.15)
            high = 0.10 + 0.028 * row + chance.uniform(-0.01, 0.02)
            stand(cut(scene, "far", [box(0, 0, wide, high)], dark), (x, 0.10 * row, 0))
            x += wide


def night(scene: bpy.types.Scene) -> None:
    """A blue sky with a moon behind the town, and a pavement in front of it."""
    sky = cut(scene, "sky", [box(-2.6, 0, 2.6, 1.4)], glow("sky", SKY, 0.10))
    stand(sky, (0, 0.50, 0))
    moon = cut(scene, "moon", [oval((0, 0), 0.026, 0.026)], glow("moon", (0.90, 0.86, 0.70), 0.7))
    stand(moon, (0.78, 0.48, 0.31))

    paving = card("paving", (0.16, 0.145, 0.125))
    cut(scene, "pavement", [box(-1.6, -0.050, 1.6, 0.012)], paving, 0.0006)


def station(scene: bpy.types.Scene) -> None:
    """The railway station at the end of the street: three arches, a gable and a clock."""
    wall, left = card("station", (0.46, 0.38, 0.27)), (HOUSES / 2) * WIDE - 0.04
    outline = [(0, 0), (0.21, 0), (0.21, 0.105), (0.145, 0.105), (0.105, 0.142), (0.065, 0.105),
               (0, 0.105)]  # fmt: skip
    arches = [arched(x, 0, x + 0.040, 0.075) for x in (0.022, 0.085, 0.148)]
    clock = oval((0.105, 0.115), 0.0105, 0.0105)
    stand(cut(scene, "station", [outline, *arches, clock], wall), (left, 0, 0))

    shine = glow("station light", LAMPLIGHT, 0.9)
    stand(cut(scene, "station light", [box(0.01, 0.001, 0.20, 0.080)], shine), (left, 0.012, 0))
    stand(cut(scene, "station clock", [box(0.092, 0.102, 0.118, 0.127)], shine), (left, 0.012, 0))


def vehicle(scene: bpy.types.Scene) -> bpy.types.Object:
    """A bus of the thirties, seen from the side. It drives to the left."""
    paint = card("bus", (0.70, 0.64, 0.46))
    outline = [(0, 0.012), (0.115, 0.012), (0.115, 0.046), (0.110, 0.053), (0.030, 0.053),
               (0.024, 0.036), (0.004, 0.033), (0, 0.027)]  # fmt: skip
    panes = [box(x, 0.034, x + 0.013, 0.047) for x in (0.032, 0.049, 0.066, 0.083, 0.097)]
    bus = cut(scene, "bus", [outline, *panes], paint, 0.001)
    for x in (0.022, 0.092):
        rings = [oval((x, 0.010), 0.010, 0.010), oval((x, 0.010), 0.004, 0.004)]
        wheel = cut(scene, "wheel", rings, card("tyre", (0.02, 0.02, 0.02)), 0.002)
        wheel.location.z, wheel.parent = 0.0015, bus

    front = cut(scene, "headlight", [oval((0.004, 0.024), 0.0035, 0.0035)],
                glow("headlight", LAMPLIGHT, 3.0))  # fmt: skip
    front.location.z, front.parent = 0.0015, bus
    # One light for the road ahead, and one for the side that the camera sees.
    for place, strength in (((-0.030, 0.022, 0.004), 0.05), ((0.050, 0.075, 0.070), 0.16)):
        light = bpy.data.lights.new("bus light", "POINT")
        light.energy, light.color, light.shadow_soft_size = strength, LAMPLIGHT, 0.010
        source = add(scene, "bus light", light)
        source.location, source.parent = place, bus

    bus.scale = (1.3, 1.3, 1.3)  # a head taller than the people beside it
    return bus


def carried(scene: bpy.types.Scene, holder: Person) -> bpy.types.Object:
    """The light in the hand of the inspector."""
    light = bpy.data.lights.new("lantern", "POINT")
    light.energy, light.color, light.shadow_soft_size = 0.045, LAMPLIGHT, 0.004
    lantern = add(scene, "lantern", light)
    lantern.parent = holder.body
    lantern.location = (0.32 * TALL, 0.52 * TALL, 0.012)
    return lantern


def walk(walker: Person, houses: list[House], seen: float, *, walking: bool) -> None:
    """From one door to the next. While they are inside a house, nobody is in the street."""
    k, share = min(int(seen), HOUSES - 1), seen % 1.0
    outside = walking and share < INDOORS and seen < HOUSES
    for part in walker.parts():
        part.hide_render = not outside
    if not outside:
        return

    start = houses[k - 1].door if k else houses[0].door - WIDE
    x = start + (houses[k].door - start) * share / INDOORS
    stand(walker.body, (x, FRONT * min(1.0, (INDOORS - share) * 6 + 0.2), 0))
    walker.step(share / INDOORS * 5)


def look_in(inside: Room, second: float) -> None:
    """The inspector steps up to the barrel, and then holds the light over it."""
    x, y, _ = ROOM
    near, reach = eased(second / 2.0), eased((second - 1.6) / 1.6)
    stand(inside.looker.body, (x - 0.095 + 0.045 * near, y - 0.012, 0))
    inside.looker.step(0.3 + 2 * (1 - near))
    inside.looker.arm.rotation_euler.z = 0.9 * (reach - 1)
    inside.light.location = (x - 0.045 + 0.022 * near + 0.035 * reach, y - 0.022,
                             0.050 + 0.025 * reach)  # fmt: skip


def room(scene: bpy.types.Scene) -> Room:
    """Inside a house: all that could hold water."""
    x, y, _ = ROOM
    paper = card("inside", (0.30, 0.25, 0.19))
    window = box(-0.075, 0.060, -0.035, 0.098)
    stand(cut(scene, "back wall", [box(-0.24, 0, 0.24, 0.17), window], paper), (x, y + 0.09, 0))
    outdoors = cut(scene, "outdoors", [box(-0.09, 0.05, -0.02, 0.11)], glow("sky", SKY, 0.10))
    stand(outdoors, (x, y + 0.10, 0))
    lamp(scene, (x - 0.35, y - 0.35, 0.40), (x, y, 0.03), (0.60, 0.74, 1.0), power=1.0, size=0.25)

    wood, clay = card("wood", (0.23, 0.13, 0.07)), card("clay", (0.42, 0.19, 0.10))
    green, dark = card("leaf", (0.10, 0.19, 0.09)), card("tyre", (0.02, 0.02, 0.02))
    hoop = card("hoop", (0.09, 0.09, 0.10))

    barrel = [(0.0, 0), (0.044, 0), (0.049, 0.018), (0.049, 0.036), (0.044, 0.054), (0, 0.054),
              (-0.005, 0.036), (-0.005, 0.018)]  # fmt: skip
    opened = box(0.005, 0.018, 0.039, 0.037)
    stand(cut(scene, "barrel", [barrel, opened], wood), (x + 0.012, y, 0))
    water = cut(
        scene, "water", [box(0.002, 0.016, 0.042, 0.034)], card("water", (0.05, 0.13, 0.17))
    )
    stand(water, (x + 0.012, y + 0.003, 0))
    for z in (0.012, 0.039):
        band = cut(scene, "hoop", [box(-0.004, z, 0.048, z + 0.004)], hoop)
        stand(band, (x + 0.012, y - 0.001, 0))

    stand(cut(scene, "pot", [[(0.006, 0), (0.030, 0), (0.036, 0.030), (0, 0.030)]], clay),
          (x - 0.135, y + 0.030, 0))  # fmt: skip
    for lean in (-0.024, -0.012, 0.0, 0.012, 0.024):
        leaf = limb((0.018, 0.028), (0.018 + lean, 0.068 - abs(lean) * 0.5), 0.0016, 0.0040)
        stand(cut(scene, "leaf", [leaf], green), (x - 0.135, y + 0.032 + lean * 0.05, 0))
    wheel = [oval((0, 0.027), 0.027, 0.027), oval((0, 0.027), 0.014, 0.014)]
    stand(cut(scene, "tyre", wheel, dark, 0.004), (x + 0.120, y + 0.030, 0))

    looker = person(scene, "blue", 0.092, hat=True, bent=True)
    hand = bpy.data.lights.new("hand light", "POINT")
    hand.energy, hand.color, hand.shadow_soft_size = 0.16, LAMPLIGHT, 0.004
    held = add(scene, "hand light", hand)

    shine = bpy.data.lights.new("red light", "POINT")
    shine.energy, shine.color, shine.shadow_soft_size = 0.05, RED, 0.008
    source = add(scene, "red light", shine)
    source.location = (x + 0.034, y - 0.012, 0.030)
    surfaced = [source]
    chance = random.Random(4)
    for _ in range(9):
        at = (x + chance.uniform(0.020, 0.047), y + 0.0015, chance.uniform(0.020, 0.030))
        wriggle = limb((0, 0), (0.0022, chance.uniform(0.002, 0.005)), 0.0008, 0.0004)
        surfaced.append(stand(cut(scene, "larva", [wriggle], glow("larva", RED, 1.6)), at))
    return Room(looker, held, surfaced)
