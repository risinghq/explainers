"""One burning candle on a dark floor for each one counted."""

import math
import random

import bpy
from parts import FPS, Camera, Set, add, label, lamp, roughen, solid, surface, turned

SPREAD = 0.038  # metres, the distance the spiral keeps between neighbours
GOLDEN = math.pi * (3 - math.sqrt(5))


def build(scene: bpy.types.Scene, _models: object, _out: object, shots: list[dict]) -> Set:
    count = shots[0]["count"]
    chance = random.Random(count)
    floor = surface("floor", (0.03, 0.027, 0.025), 0.42)
    roughen(floor, 5.0, 0.004)
    add(scene, "floor", solid("floor", [(-6, -6, 0), (6, -6, 0), (6, 6, 0), (-6, 6, 0)],
                              [(0, 1, 2, 3)]), floor)  # fmt: skip
    wax, fire = melting(), burning()
    heights = [0.028, 0.038, 0.05, 0.062, 0.075, 0.09]
    bodies = [candle(h, k) for k, h in enumerate(heights)]
    for body in bodies:
        body.materials.append(wax)
    wick = turned("wick", [(0.0007, -0.003), (0.0006, 0.006), (0.0001, 0.0065)], 6)
    wick.materials.append(surface("wick", (0.01, 0.008, 0.006), 0.9))
    flame = turned("flame", [
        (0.0002, 0.0), (0.0024, 0.0025), (0.0034, 0.006), (0.0030, 0.011), (0.0017, 0.017),
        (0.0006, 0.022), (0.0001, 0.025),
    ], 10)  # fmt: skip
    flame.materials.append(fire)

    flames = []
    for k in range(count):
        far, turn = SPREAD * math.sqrt(k + 0.5), k * GOLDEN
        which = chance.randrange(len(heights))
        x = far * math.cos(turn) + chance.uniform(-0.004, 0.004)
        y = far * math.sin(turn) + chance.uniform(-0.004, 0.004)
        body = add(scene, "candle", bodies[which])
        body.location = (x, y, heights[which])
        body.rotation_euler.z = chance.uniform(0, 6)
        add(scene, "wick", wick).location = body.location
        light = add(scene, "flame", flame)
        light.location = (x, y, heights[which] + 0.0045)
        flames.append((light, chance.uniform(0, 100), chance.uniform(0.8, 1.2)))
    edge = SPREAD * math.sqrt(count)

    tags = {}
    for text in {s["text"] for s in shots if s["text"]}:
        tags[text] = tag = label(scene, text, 0.062)
        tag.location = (0, -edge - 0.13, 0.03)
        tag.rotation_euler.x = math.radians(38)
        # The flames stand behind the label, so it needs a light of its own.
        front = (0.25, -edge - 0.75, 0.55)
        light = lamp(scene, front, tag.location, (1.0, 0.6, 0.3), power=4, size=0.2)
        # Its reflection would strike the text through.
        light.visible_glossy = False

    def pose(shot: dict, n: int) -> None:
        second = (shot["first"] + n) / FPS
        for light, phase, size in flames:
            t = second + phase
            tall = 1 + 0.13 * math.sin(t * 7.3) * math.sin(t * 2.1) + 0.06 * math.sin(t * 19)
            light.scale = (size * (2 - tall), size * (2 - tall), size * tall)
            light.rotation_euler = (0.10 * math.sin(t * 3.7), 0.10 * math.sin(t * 2.9 + 1), 0)

    return Set(
        scene,
        {
            "one": Camera((0.02, -edge - 0.30, 0.10), (0.0, -edge + 0.03, 0.075), 80, 4),
            "all": Camera((0.0, -edge - 1.25, 0.95), (0.0, -0.20, 0.0), 40, 8),
        },
        pose,
        labels={text: [tag, *tag.children] for text, tag in tags.items()},
    )


def candle(height: float, seed: int) -> bpy.types.Mesh:
    """The rim sags to one side. The top is at zero, so the glow hangs from the flame."""
    r = 0.0105
    mesh = turned("candle", [
        (0.0001, -0.0025), (r * 0.6, -0.002), (r * 0.86, 0.001), (r, 0.0), (r * 1.03, -0.004),
        (r, -0.012), (r * 1.02, -height * 0.7), (r * 1.25, -height + 0.002), (r * 1.4, -height),
    ], 20)  # fmt: skip
    for point in mesh.vertices:
        if point.co.z > -0.003:
            point.co.z += 0.0014 * math.sin(math.atan2(point.co.y, point.co.x) + seed)
    return mesh


def melting() -> bpy.types.Material:
    """Wax carries the light of its own flame down from the top."""
    material = surface("wax", (0.72, 0.6, 0.42), 0.45)
    nodes, links = material.node_tree.nodes, material.node_tree.links
    shader = nodes["Principled BSDF"]
    shader.inputs["Emission Color"].default_value = (1.0, 0.32, 0.07, 1)
    split = nodes.new("ShaderNodeSeparateXYZ")
    links.new(nodes.new("ShaderNodeTexCoord").outputs["Object"], split.inputs[0])
    fade = nodes.new("ShaderNodeMapRange")
    fade.interpolation_type = "SMOOTHERSTEP"
    fade.inputs["From Min"].default_value, fade.inputs["From Max"].default_value = -0.03, 0.003
    fade.inputs["To Min"].default_value, fade.inputs["To Max"].default_value = 0.0, 0.3
    links.new(split.outputs["Z"], fade.inputs["Value"])
    links.new(fade.outputs[0], shader.inputs["Emission Strength"])
    return material


def burning() -> bpy.types.Material:
    material = bpy.data.materials.new("flame")
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    split = nodes.new("ShaderNodeSeparateXYZ")
    links.new(nodes.new("ShaderNodeTexCoord").outputs["Generated"], split.inputs[0])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.05, 0.08, 0.3, 1)
    ramp.color_ramp.elements[1].color = (1.0, 0.30, 0.05, 1)
    for at, colour in ((0.22, (1.0, 0.42, 0.10, 1)), (0.5, (1.0, 0.62, 0.24, 1))):
        ramp.color_ramp.elements.new(at).color = colour
    links.new(split.outputs["Z"], ramp.inputs[0])
    glow = nodes.new("ShaderNodeEmission")
    glow.inputs["Strength"].default_value = 9
    links.new(ramp.outputs[0], glow.inputs["Color"])
    links.new(glow.outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs[0])
    return material
