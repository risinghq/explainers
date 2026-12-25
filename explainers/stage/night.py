"""The look of a staged place at night: plain dark models in fog, people as still white shapes,
trails that show the way something went, and name tags.

A person is an outline and no more, because no source says how they looked. Nobody walks. A figure
fades in where a source puts a person, holds its pose and fades out.
"""

import math
from dataclasses import dataclass

import bpy
from cutouts import Outline, box, cut, stand
from mathutils import Matrix, Vector
from parts import ASSETS, Place, add, solid, surface

FOG: Place = (0.0235, 0.0250, 0.0225)
CLEAR = 9.0  # metres that the camera sees before the fog begins
THICKNESS = 46.0  # metres of fog that hide about two thirds of a thing

WHITE: Place = (0.86, 0.86, 0.82)
WARM: Place = (1.0, 0.76, 0.36)
RED: Place = (1.0, 0.025, 0.02)

DARK, PLAIN, PALE = 0.05, 0.11, 0.42  # how much light the ground, the walls and the frames return


@dataclass(frozen=True)
class Figure:
    """Someone in one pose, and the light that falls from them on the place."""

    thing: bpy.types.Object
    seen: bpy.types.NodeSocket
    light: bpy.types.Object
    power: float

    def show(self, share: float) -> None:
        self.seen.default_value = share
        self.light.data.energy = self.power * share
        for part in (self.thing, self.light):
            part.hide_render = share <= 0


@dataclass(frozen=True)
class Shine:
    """A surface that glows, such as a window, and the light that it throws."""

    thing: bpy.types.Object
    glow: bpy.types.Node
    light: bpy.types.Object
    power: float

    def show(self, colour: Place, share: float) -> None:
        self.glow.inputs["Color"].default_value = (*colour, 1)
        self.glow.inputs["Strength"].default_value = share
        self.light.data.color, self.light.data.energy = colour, self.power * share
        for part in (self.thing, self.light):
            part.hide_render = share <= 0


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


def dark(scene: bpy.types.Scene) -> None:
    """Fog without end, and a moon just strong enough to show what stands in the street."""
    scene.world = bpy.data.worlds.new("night")
    background = scene.world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (*FOG, 1)

    moon = bpy.data.lights.new("moon", "SUN")
    moon.energy, moon.color, moon.angle = 1.5, (0.92, 1.0, 0.94), 0.4
    add(scene, "moon", moon).rotation_euler = (math.radians(48), 0, math.radians(-38))


def plain(name: str, tone: float) -> bpy.types.Material:
    """A model without colour, a little worn, that sinks into the fog."""
    known = bpy.data.materials.get(name)
    if known:
        return known
    material = surface(name, (tone, tone, tone * 0.95), 1.0)
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.1
    worn(material)

    fog, mix = nodes.new("ShaderNodeEmission"), nodes.new("ShaderNodeMixShader")
    fog.inputs["Color"].default_value = (*FOG, 1)
    links.new(depth(material), mix.inputs[0])
    links.new(nodes["Principled BSDF"].outputs[0], mix.inputs[1])
    links.new(fog.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], nodes["Material Output"].inputs["Surface"])
    return material


def worn(material: bpy.types.Material) -> None:
    """Old plaster and wood: patches of an uneven tone. They lie in the world's own measure, so
    that two pieces side by side do not repeat them."""
    nodes, links = material.node_tree.nodes, material.node_tree.links
    shade = nodes["Principled BSDF"].inputs["Base Color"]
    patches, spread = nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeMapRange")
    patches.inputs["Scale"].default_value, patches.inputs["Detail"].default_value = 1.1, 9
    patches.inputs["Roughness"].default_value = 0.62
    links.new(nodes.new("ShaderNodeNewGeometry").outputs["Position"], patches.inputs["Vector"])
    for key, value in (("From Min", 0.3), ("From Max", 0.7), ("To Min", 0.55), ("To Max", 1.4)):
        spread.inputs[key].default_value = value
    links.new(patches.outputs[0], spread.inputs["Value"])

    tone = nodes.new("ShaderNodeHueSaturation")
    tone.inputs["Color"].default_value = shade.default_value
    links.new(spread.outputs[0], tone.inputs["Value"])
    links.new(tone.outputs[0], shade)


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


def figure(scene: bpy.types.Scene, pose: str, place: Place, *, turn: float, power: float) -> Figure:
    """A person from `people.blend`, with their feet at `place`, who faces right before the `turn`
    in degrees. Their light has the `power` to show the wall and the ground beside them."""
    with bpy.data.libraries.load(str(ASSETS / "people.blend")) as (_, wanted):
        wanted.meshes = [pose]
    material, seen = shape("figure")
    thing = add(scene, "figure", wanted.meshes[0], material)
    thing.location, thing.rotation_euler.z = place, math.radians(turn)
    thing.visible_diffuse = thing.visible_shadow = False

    light = shining(scene, "body", WHITE, power, (place[0], place[1], place[2] + 1.3))
    return Figure(thing, seen, light, power)


def shape(name: str) -> tuple[bpy.types.Material, bpy.types.NodeSocket]:
    """One flat white without any shading, and the input that shows it, from 0 to 1.

    Only the first surface that a ray meets is there. Otherwise a half-shown body lets its far arm
    and the inside of its helmet through."""
    material = glowing(name, WHITE, 0.95)
    nodes, links = material.node_tree.nodes, material.node_tree.links
    mix = nodes["Mix Shader"]

    first, share = nodes.new("ShaderNodeMath"), nodes.new("ShaderNodeMath")
    first.operation, first.inputs[1].default_value = "LESS_THAN", 0.5
    links.new(nodes.new("ShaderNodeLightPath").outputs["Transparent Depth"], first.inputs[0])
    share.operation = "MULTIPLY"
    links.new(first.outputs[0], share.inputs[0])
    links.new(share.outputs[0], mix.inputs[0])
    return material, share.inputs[1]


def pane(scene: bpy.types.Scene, outline: Outline, place: Place, power: float) -> Shine:
    """A window with light behind it, that falls on the pavement."""
    material = glowing("pane", WARM)
    thing = stand(cut(scene, "pane", [outline], material, 0.004), place)
    thing.visible_diffuse = False

    middle = sum(x for x, _ in outline) / len(outline)
    light = shining(scene, "pane light", WARM, power, (place[0] + middle, place[1] - 1.1, 1.5))
    return Shine(thing, material.node_tree.nodes["Emission"], light, power)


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
