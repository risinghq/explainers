"""The look of a staged place: a dark room, a misty morning outside it, people as still dark shapes
against the light, trails that show the way something went, and name tags.

A person is an outline and no more, because no source says how they looked. Nobody walks. A door
opens on a figure that stands in its pose, and closes on it again.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass

import bpy
from cutouts import box, cut, stand
from mathutils import Matrix, Vector
from parts import ASSETS, Place, add, solid, surface

FOG: Place = (0.40, 0.41, 0.39)
CLEAR = 7.0  # metres that the camera sees before the mist begins
THICKNESS = 26.0  # metres of mist that hide about two thirds of a thing
SKY = 12.0  # watts of sky for each square metre of a door or a window
SUNS = ((34, 14), (37, -8), (32, 24))  # how high the sun of each visit stands, and how far aside

WHITE: Place = (0.86, 0.86, 0.82)
WARM: Place = (1.0, 0.76, 0.36)
RED: Place = (1.0, 0.025, 0.02)
SHAPE: Place = (0.006, 0.006, 0.006)  # a person who stands against the light

DARK, PLAIN, PALE = 0.05, 0.11, 0.42  # how much light the ground, the walls and the frames return


@dataclass(frozen=True)
class Figure:
    """Someone in one pose. A door or the dark between two shots brings them and takes them away."""

    thing: bpy.types.Object

    def show(self, there: bool) -> None:
        self.thing.hide_render = not there


@dataclass(frozen=True)
class Trail:
    """A glowing line that grows along the way something took."""

    thing: bpy.types.Object

    def show(self, start: float, end: float) -> None:
        curve = self.thing.data
        curve.bevel_factor_start, curve.bevel_factor_end = start, end
        self.thing.hide_render = end <= start


@dataclass(frozen=True)
class Tag:
    """A name in a thin frame, on a line that leads to what it names."""

    line: Trail
    plate: bpy.types.Object
    words: bpy.types.Object
    text: str

    def show(self, share: float) -> None:
        """The line draws itself and its frame, and then the letters are typed."""
        self.line.show(0.0, ramp(share / 0.6))
        self.plate.hide_render = share < 0.6

        typed = math.ceil(len(self.text) * ramp((share - 0.5) / 0.5))
        self.words.data.body = self.text[:typed]
        self.words.hide_render = typed == 0


def ramp(share: float) -> float:
    """From 0 to 1, slow at both ends."""
    share = min(max(share, 0.0), 1.0)
    return share * share * (3 - 2 * share)


def morning(
    scene: bpy.types.Scene, openings: list[tuple[float, float, float, float]], y: float
) -> Callable[[int], None]:
    """A low sun over a misty street. A room gets no light but what comes in through its `openings`
    (left, low, right, high) in the wall whose outer face is at `y`. Returns what sets the sun for
    a month."""
    scene.world = bpy.data.worlds.new("morning")
    background = scene.world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (*FOG, 1)

    light = bpy.data.lights.new("sun", "SUN")
    light.energy, light.color, light.angle = 3.2, (1.0, 0.90, 0.76), math.radians(1.5)
    sun = add(scene, "sun", light)

    for left, low, right, high in openings:
        # An eye in a dark room opens up. More sky comes in here than the street itself shows.
        wide, tall = right - left, high - low
        sky = bpy.data.lights.new("sky", "AREA")
        sky.shape, sky.size, sky.size_y = "RECTANGLE", wide, tall
        sky.energy, sky.color = SKY * wide * tall, (0.93, 0.98, 1.0)
        source = add(scene, "sky", sky)
        source.location = ((left + right) / 2, y, (low + high) / 2)
        source.rotation_euler.x = math.radians(-90)
        source.visible_camera = False

    def month(k: int) -> None:
        height, aside = SUNS[min(k, len(SUNS) - 1)]
        sun.rotation_euler = (math.radians(height - 90), 0, math.radians(aside))

    return month


def grained(name: str, tone: float, scale: float, depth_of: float) -> bpy.types.Material:
    """A plain model with a fine relief, such as mud that a hand has smoothed. Its tone is even:
    only light from the side shows the relief."""
    known = bpy.data.materials.get(name)
    if known:
        return known
    material = plain(name, tone)
    nodes, links = material.node_tree.nodes, material.node_tree.links

    noise, bump = nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeBump")
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = scale, 7
    links.new(nodes.new("ShaderNodeTexCoord").outputs["Object"], noise.inputs["Vector"])
    bump.inputs["Distance"].default_value = depth_of
    links.new(noise.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs[0], nodes["Principled BSDF"].inputs["Normal"])
    return material


def plain(name: str, tone: float) -> bpy.types.Material:
    """A smooth model without colour, that sinks into the mist."""
    known = bpy.data.materials.get(name)
    if known:
        return known
    material = surface(name, (tone, tone, tone * 0.95), 1.0)
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.1

    fog, mix = nodes.new("ShaderNodeEmission"), nodes.new("ShaderNodeMixShader")
    fog.inputs["Color"].default_value = (*FOG, 1)
    links.new(depth(material), mix.inputs[0])
    links.new(nodes["Principled BSDF"].outputs[0], mix.inputs[1])
    links.new(fog.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], nodes["Material Output"].inputs["Surface"])
    return material


def depth(material: bpy.types.Material) -> bpy.types.NodeSocket:
    """How much of the fog lies before a point, from 0 to 1. Light that bounces meets none."""
    nodes, links = material.node_tree.nodes, material.node_tree.links

    def maths(operation: str, first: bpy.types.NodeSocket, second: float) -> bpy.types.NodeSocket:
        node = nodes.new("ShaderNodeMath")
        node.operation = operation
        links.new(first, node.inputs[0])
        node.inputs[1].default_value = second
        return node.outputs[0]

    far = nodes.new("ShaderNodeCameraData").outputs["View Distance"]
    within = maths("MAXIMUM", maths("SUBTRACT", far, CLEAR), 0.0)
    left = maths("EXPONENT", maths("DIVIDE", within, -THICKNESS), 0.0)
    share = maths("MULTIPLY_ADD", left, -1.0)
    share.node.inputs[2].default_value = 1.0

    only = nodes.new("ShaderNodeMath")
    only.operation = "MULTIPLY"
    links.new(share, only.inputs[0])
    links.new(nodes.new("ShaderNodeLightPath").outputs["Is Camera Ray"], only.inputs[1])
    return only.outputs[0]


def glowing(name: str, colour: Place, strength: float = 1.0) -> bpy.types.Material:
    """Light of one even colour. The factor of its mix node hides it, from 0 to 1."""
    material = bpy.data.materials.new(name)
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()

    glow, mix = nodes.new("ShaderNodeEmission"), nodes.new("ShaderNodeMixShader")
    glow.inputs["Color"].default_value = (*colour, 1)
    glow.inputs["Strength"].default_value = strength
    mix.inputs[0].default_value = 1.0
    links.new(nodes.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1])
    links.new(glow.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs[0])
    return material


def block(
    scene: bpy.types.Scene, low: Place, high: Place, material: bpy.types.Material
) -> bpy.types.Object:
    """A box between two corners."""
    (a, b, c), (d, e, f) = low, high
    points = [(x, y, z) for z in (c, f) for x, y in ((a, b), (d, b), (d, e), (a, e))]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return add(scene, "block", solid("block", points, faces, smooth=False), material)


def shining(
    scene: bpy.types.Scene, name: str, colour: Place, power: float, place: Place
) -> bpy.types.Object:
    light = bpy.data.lights.new(name, "POINT")
    light.energy, light.color, light.shadow_soft_size = power, colour, 0.25
    source = add(scene, name, light)
    source.location = place
    return source


def figure(scene: bpy.types.Scene, pose: str, place: Place, *, turn: float) -> Figure:
    """A person from `people.blend`, with their feet at `place`, who faces right before the `turn`
    in degrees. They are one dark shape without shading, and they throw a shadow into the room."""
    with bpy.data.libraries.load(str(ASSETS / "people.blend")) as (_, wanted):
        wanted.meshes = [pose]
    thing = add(scene, "figure", wanted.meshes[0], glowing("figure", SHAPE))
    thing.location, thing.rotation_euler.z = place, math.radians(turn)
    return Figure(thing)


def trail(
    scene: bpy.types.Scene, points: list[Place], colour: Place, *, wide: float, strength: float
) -> Trail:
    curve = bpy.data.curves.new("trail", "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", wide / 2, 2
    curve.bevel_factor_mapping_start = curve.bevel_factor_mapping_end = "SPLINE"

    line = curve.splines.new("POLY")
    line.points.add(len(points) - 1)
    for point, place in zip(line.points, points, strict=True):
        point.co = (*place, 1)
    return Trail(add(scene, "trail", curve, glowing("trail", colour, strength)))


def tag(
    scene: bpy.types.Scene, text: str, foot: Place, high: float, *, rise: float, eye: Place
) -> Tag:
    """`foot` is the thing that it names, `high` the height of its letters. It turns most of the way
    to the `eye` of its camera, so that it reads and still stands in the place."""
    x, y, z = foot
    left, low = x + rise * 0.5, z + rise
    wide, tall = high * (0.72 * len(text) + 1.6), high * 2.1
    corners = [(left, low), (left + wide, low), (left + wide, low + tall), (left, low + tall)]
    way = [(x, y, z), *((a, y, b) for a, b in corners), (left, y, low)]
    line = trail(scene, way, WHITE, wide=high * 0.14, strength=0.95)

    behind = glowing("plate", (0.002, 0.002, 0.002))
    plate = cut(scene, "plate", [box(0, 0, wide, tall)], behind, 0.002)
    stand(plate, (left, y + 0.03, low))

    letters = bpy.data.curves.new("tag", "FONT")
    letters.font = bpy.data.fonts.load(str(ASSETS / "Barlow-SemiBold.ttf"), check_existing=True)
    letters.size, letters.space_character = high * 1.38, 1.22
    words = stand(add(scene, "tag", letters, glowing("letters", WHITE, 0.95)),
                  (left + high * 0.8, y, low + tall * 0.27))  # fmt: skip

    faces = 0.75 * math.atan2(eye[0] - x, y - eye[1])
    about = Matrix.Translation(foot) @ Matrix.Rotation(faces, 4, "Z")
    about @= Matrix.Translation(-Vector(foot))
    for part in (line.thing, plate, words):
        part.matrix_basis = about @ part.matrix_basis
        part.visible_diffuse = part.visible_shadow = False
    return Tag(line, plate, words, text)
