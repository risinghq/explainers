"""A jar of standing water, lit from behind, with mosquito larvae in it.

An Aedes larva hangs head down from the surface and breathes through a tube at its tail. It dives in
a string of S-shaped jerks and floats back up.
"""

import math
import random

import bpy
from mathutils import Vector
from parts import FPS, Camera, Set, add, lamp, solid, surface, turned

RADIUS, WALL, SURFACE = 0.042, 0.0025, 0.082
LENGTH = 0.0085
RINGS, AROUND = 40, 10


def build(scene: bpy.types.Scene, *_: object) -> Set:
    table = surface("bench", (0.02, 0.014, 0.01), 0.35)
    # The bench stops behind the jar, so that light also comes through the water from below.
    add(scene, "bench", solid("bench", [(-2, -2, 0), (2, -2, 0), (2, 0.07, 0), (-2, 0.07, 0)],
                              [(0, 1, 2, 3)]), table)  # fmt: skip
    r, w = RADIUS, WALL
    glass = clear("jar glass", (0.93, 0.98, 0.95), 1.5)
    add(scene, "jar", turned("jar", [
        (0.0001, 0.0), (r - 0.004, 0.0), (r, 0.004), (r, 0.098), (r - 0.004, 0.106),
        (r - 0.004, 0.116), (r - 0.005, 0.118), (r - 0.004 - w, 0.116), (r - 0.004 - w, 0.106),
        (r - w, 0.097), (r - w, 0.007), (r - w - 0.003, 0.004), (0.0001, 0.004),
    ], 96), glass)  # fmt: skip
    # The water runs into the glass: a gap of air between them would turn the light back.
    inside = r - w + 0.0003
    # It climbs the wall a little.
    water = add(scene, "water", turned("water", [
        (0.0001, 0.0045), (inside - 0.003, 0.0045), (inside, 0.0075), (inside, SURFACE + 0.0014),
        (inside - 0.0012, SURFACE + 0.0003), (inside - 0.004, SURFACE), (0.0001, SURFACE),
    ], 96), clear("water", (0.96, 0.92, 0.80), 1.33))  # fmt: skip

    backdrop(scene)
    fill = lamp(scene, (-0.4, -0.1, 0.35), (0, 0, 0.05), (0.4, 0.6, 1.0), power=1.6, size=0.25)
    fill.visible_transmission = fill.visible_glossy = False

    chance = random.Random(7)
    body = skin()
    larvae = [Larva(scene, chance, body, k, hanging(chance, k)) for k in range(26)]
    adrift = crumbs(scene, chance)
    oil = film(scene, inside - 0.0006)
    laid = eggs(scene)
    still = [c for v in water.data.vertices for c in v.co]

    def pose(shot: dict, n: int) -> None:
        """A shot that gives the water a level shows the eggs, before anything hatches."""
        level = shot["level"]
        for thing in (*adrift, *(larva.body for larva in larvae)):
            thing.hide_render = bool(level)
        laid.hide_render = not level

        start, end = level or (1.0, 1.0)
        rise = (start + (end - start) * n / max(shot["frames"] - 1, 1) - 1) * SURFACE
        # The rings of its foot stay on the bottom.
        water.data.vertices.foreach_set("co", [
            c + rise if k % 3 == 2 and c > 0.01 else c for k, c in enumerate(still)
        ])  # fmt: skip
        water.data.update()

        # `oil` spreads over the water, and what breathes there sinks.
        poured = -math.inf
        if "oil" in shot["acts"]:
            poured = n / FPS - shot["wait"] if shot["acts"]["oil"] else math.inf
        spread = min(max(poured / 2.0, 0.0), 1.0)
        oil.hide_render = spread <= 0
        oil.scale = (max(spread, 0.01) ** 0.6, max(spread, 0.01) ** 0.6, 1)

        second = (shot["first"] + n) / FPS
        for k, larva in enumerate(larvae):
            sunk = min(max((poured - 1.6 - 0.11 * (k * 7 % 26)) / 2.6, 0.0), 1.0)
            larva.move(second, sunk * sunk * (3 - 2 * sunk), 0.006)

    return Set(
        scene,
        {
            "jar": Camera((0.03, -0.30, 0.085), (0, 0, 0.058), 60, 5.6),
            "larvae": Camera((0.004, -0.125, 0.066), (0.002, -0.012, 0.0755), 70, 11),
            "eggs": Camera((0.012, -0.118, 0.094), (0.001, -0.0395, 0.0855), 80, 11),
        },
        pose,
        bounces=14,
    )


def film(scene: bpy.types.Scene, radius: float) -> bpy.types.Object:
    """Petroleum on the water: thin, brown and shiny."""
    skin = [(0.0001, 0.0), (radius * 0.98, 0.0), (radius, 0.0006), (radius * 0.98, 0.0013),
            (0.0001, 0.0013)]  # fmt: skip
    oil = add(scene, "oil", turned("oil", skin, 96), clear("oil", (0.55, 0.30, 0.10), 1.44))
    oil.location.z = SURFACE + 0.0002
    return oil


def backdrop(scene: bpy.types.Scene) -> None:
    """A glowing sheet with no edge in sight: the water bends an edge into a shape of its own."""
    material = bpy.data.materials.new("backdrop")
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()

    ball = nodes.new("ShaderNodeTexGradient")
    ball.gradient_type = "SPHERICAL"
    links.new(nodes.new("ShaderNodeTexCoord").outputs["Object"], ball.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "EASE"
    ramp.color_ramp.elements[0].color = (0.010, 0.006, 0.004, 1)
    ramp.color_ramp.elements[1].color = (1.0, 0.66, 0.30, 1)
    ramp.color_ramp.elements.new(0.6).color = (0.30, 0.13, 0.04, 1)
    links.new(ball.outputs["Fac"], ramp.inputs[0])

    glow = nodes.new("ShaderNodeEmission")
    glow.inputs["Strength"].default_value = 0.6
    links.new(ramp.outputs[0], glow.inputs["Color"])
    links.new(glow.outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs[0])

    corners = [(-4, 0, -4), (4, 0, -4), (4, 0, 4), (-4, 0, 4)]
    sheet = add(scene, "backdrop", solid("backdrop", corners, [(0, 1, 2, 3)]), material)
    # The gradient reaches one unit from the middle.
    sheet.location, sheet.scale = (0.0, 0.6, 0.06), (0.7, 0.7, 0.7)


def clear(name: str, colour: tuple[float, float, float], ior: float) -> bpy.types.Material:
    """Glass that lets light through to what is inside it: Cycles has no cheap caustics."""
    material = bpy.data.materials.new(name)
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    glass, through = nodes.new("ShaderNodeBsdfGlass"), nodes.new("ShaderNodeBsdfTransparent")
    glass.inputs["Color"].default_value = through.inputs["Color"].default_value = (*colour, 1)
    glass.inputs["Roughness"].default_value = 0.0
    glass.inputs["IOR"].default_value = ior
    mix, path = nodes.new("ShaderNodeMixShader"), nodes.new("ShaderNodeLightPath")
    links.new(path.outputs["Is Shadow Ray"], mix.inputs[0])
    links.new(glass.outputs[0], mix.inputs[1])
    links.new(through.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs[0])
    return material


def skin() -> bpy.types.Material:
    material = surface("larva", (0.3, 0.2, 0.1), 0.35)
    nodes, links = material.node_tree.nodes, material.node_tree.links
    shader = nodes["Principled BSDF"]
    shader.inputs["Transmission Weight"].default_value = 0.35
    along = nodes.new("ShaderNodeAttribute")
    along.attribute_name = "along"
    ramp = nodes.new("ShaderNodeValToRGB")
    for at, tone in ((0.0, 0.03), (0.12, 0.16), (0.72, 0.22), (0.88, 0.1), (1.0, 0.03)):
        stop = ramp.color_ramp.elements.new(at)
        stop.color = (tone * 1.5, tone, tone * 0.5, 1)
    links.new(along.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs[0], shader.inputs["Base Color"])
    return material


def thickness(s: float) -> float:
    """Half the width along the body, from the breathing tube to the head."""
    if s < 0.11:
        return 0.017
    if s < 0.7:
        segment = abs(math.sin(math.pi * (s - 0.11) / 0.59 * 8))
        return 0.036 + 0.016 * (s - 0.11) / 0.59 + 0.008 * segment
    if s < 0.86:
        return 0.05 + 0.03 * math.sin(math.pi * (s - 0.7) / 0.16)
    if s < 0.885:
        return 0.03
    return 0.052 * math.sqrt(max(1 - ((s - 0.94) / 0.062) ** 2, 0.02))


def hanging(chance: random.Random, number: int) -> Vector:
    """Where a larva hangs in the jar. The first few are where the close camera looks."""
    far, turn = 0.034 * math.sqrt(chance.random()), chance.uniform(0, 2 * math.pi)
    if number < 7:
        return Vector((-0.017 + 0.0056 * number, chance.uniform(-0.022, -0.006), SURFACE))
    return Vector((far * math.cos(turn), far * math.sin(turn), SURFACE))


class Larva:
    """It hangs by its tail from `root`. `deep` is how much of its usual dive the water allows."""

    def __init__(self, scene: bpy.types.Scene, chance: random.Random, body: bpy.types.Material,
                 number: int, root: Vector, deep: float = 1.0) -> None:  # fmt: skip
        self.root = root
        self.heading = chance.uniform(0, 2 * math.pi)
        self.tilt = chance.uniform(0.15, 0.6)
        self.size = LENGTH * chance.uniform(0.7, 1.1)
        self.phase = chance.uniform(0, 5)
        self.period = chance.uniform(2.6, 5.0)
        self.diver = number % 3 == 1
        self.depth = chance.uniform(0.012, 0.05) * deep

        faces = [
            (i * AROUND + k, i * AROUND + (k + 1) % AROUND,
             (i + 1) * AROUND + (k + 1) % AROUND, (i + 1) * AROUND + k)
            for i in range(RINGS - 1) for k in range(AROUND)
        ]  # fmt: skip
        first = RINGS * AROUND
        self.hairs = [(i, side) for i in range(6, RINGS - 1, 3) for side in (-1, 1)]
        faces += [(first + 3 * h, first + 3 * h + 1, first + 3 * h + 2)
                  for h in range(len(self.hairs))]  # fmt: skip

        self.mesh = solid("larva", self.points(0.0), faces)
        along = self.mesh.attributes.new("along", "FLOAT", "POINT")
        values = [i / (RINGS - 1) for i in range(RINGS) for _ in range(AROUND)]
        along.data.foreach_set("value", values + [0.4] * (3 * len(self.hairs)))
        self.body = add(scene, "larva", self.mesh, body)

    def move(self, second: float, sunk: float = 0.0, bottom: float = 0.0) -> None:
        """`sunk` goes from 0, alive, to 1, dead on the bottom."""
        points = self.points(second, sunk, bottom)
        self.mesh.vertices.foreach_set("co", [c for p in points for c in p])
        self.mesh.update()

    def points(self, second: float, sunk: float = 0.0, bottom: float = 0.0) -> list[Vector]:
        alive = 1 - min(sunk * 4, 1.0)
        cycle = ((second + self.phase) % self.period) / self.period
        burst = math.sin(math.pi * min(cycle / 0.3, 1.0)) * alive
        down = 0.0
        if self.diver:
            down = self.depth * (min(cycle / 0.3, 1.0) if cycle < 0.3 else 1 - (cycle - 0.3) / 0.7)
        down += (self.root.z - bottom - 0.001 - down) * sunk

        root = self.root + Vector((0.002 * math.sin(second * 0.9 + self.phase), 0, -down))
        side = Vector((math.cos(self.heading), math.sin(self.heading), 0))
        depth = Vector((-side.y, side.x, 0))
        here, step, spine, widths = root, self.size / (RINGS - 1), [], []
        for i in range(RINGS):
            s = i / (RINGS - 1)
            sway = 0.12 * math.sin(second * 1.6 + self.phase + 2 * s) * alive
            bend = self.tilt + (1.5 - self.tilt) * sunk + sway
            bend += (0.25 + 1.5 * s) * burst * math.sin(2 * math.pi * (s * 0.9 - second * 3.1))
            ahead = side * math.sin(bend) - Vector((0, 0, math.cos(bend)))
            spine.append((here, ahead.cross(depth), ahead))
            widths.append(thickness(s) * self.size)
            here = here + ahead * step

        points = [
            centre + (out * math.cos(a) + depth * math.sin(a)) * width
            for (centre, out, _), width in zip(spine, widths, strict=True)
            for a in (2 * math.pi * k / AROUND for k in range(AROUND))
        ]
        for i, way in self.hairs:
            centre, out, ahead = spine[i]
            foot = centre + out * way * widths[i] * 0.9
            tip = foot + (out * way * 0.055 - ahead * 0.02) * self.size
            points += [foot, foot + ahead * 0.004 * self.size, tip]
        return points


def eggs(scene: bpy.types.Scene) -> bpy.types.Object:
    """Stuck to the inside of the glass, a little above the water."""
    chance = random.Random(5)
    points, faces = [], []
    rings, around, long, thick = 9, 8, 0.00048, 0.00015

    for _ in range(46):
        turn = -math.pi / 2 + chance.gauss(0.02, 0.13)
        out = Vector((math.cos(turn), math.sin(turn), 0))
        middle = out * (RADIUS - WALL - thick) + Vector(
            (0, 0, SURFACE + min(max(chance.gauss(0.0050, 0.0016), 0.0022), 0.0090))
        )
        side, lean = out.cross(Vector((0, 0, 1))), chance.uniform(0, math.pi)
        along = side * math.cos(lean) + Vector((0, 0, math.sin(lean)))
        across, first = along.cross(out), len(points)

        for i in range(rings):
            bow = math.pi * (0.03 + 0.94 * i / (rings - 1))
            for k in range(around):
                a = 2 * math.pi * k / around
                ring = (across * math.cos(a) + out * math.sin(a)) * thick * math.sin(bow)
                points.append(middle + along * long * math.cos(bow) + ring)
        faces += [
            (first + i * around + k, first + i * around + (k + 1) % around,
             first + (i + 1) * around + (k + 1) % around, first + (i + 1) * around + k)
            for i in range(rings - 1) for k in range(around)
        ]  # fmt: skip

    shell = surface("egg", (0.012, 0.009, 0.007), 0.3)
    return add(scene, "eggs", solid("eggs", points, faces), shell)


def crumbs(scene: bpy.types.Scene, chance: random.Random) -> list[bpy.types.Object]:
    """Bits of leaf and dirt, on the bottom and adrift. Returns those adrift."""
    dirt = surface("dirt", (0.05, 0.03, 0.012), 0.9)
    adrift = []
    for k in range(260):
        far, turn = 0.036 * math.sqrt(chance.random()), chance.uniform(0, 2 * math.pi)
        high = 0.0052 if k < 200 else chance.uniform(0.01, SURFACE - 0.004)
        size = chance.uniform(0.0003, 0.0011) * (1 if k < 200 else 0.3)
        corners = [
            (far * math.cos(turn) + chance.uniform(-size, size),
             far * math.sin(turn) + chance.uniform(-size, size),
             high + chance.uniform(0, size))
            for _ in range(4)
        ]  # fmt: skip
        bit = solid("crumb", corners, [(0, 1, 2), (0, 2, 3), (0, 1, 3)])
        crumb = add(scene, "crumb", bit, dirt)
        if k >= 200:
            adrift.append(crumb)
    return adrift
