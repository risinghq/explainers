"""What the sets share: imported models, materials, lights, printed labels and the camera."""

import math
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

import bpy
from mathutils import Quaternion, Vector

ASSETS = Path(__file__).parents[2] / "assets"
FPS = 24
TABLE = 0.799  # the height of the table's top

Place = tuple[float, float, float]


@dataclass(frozen=True)
class Camera:
    eye: Place
    look: Place
    lens: float
    stop: float = 4.0
    roll: float = 0.0  # degrees that it leans to one side


@dataclass
class Set:
    """A scene, where its cameras stand, and what moves in it."""

    scene: bpy.types.Scene
    cameras: dict[str, Camera]
    pose: Callable[[dict, int], None]
    bounces: int = 4
    labels: dict[str, list[bpy.types.Object]] = field(default_factory=dict)
    # The camera of a shot that looks at a place or a paper, and not from a standing camera.
    follow: Callable[[dict], Camera | None] = lambda _: None
    rise: float = 0.0  # how high the camera climbs on its way, as a share of the way

    def camera(self, shot: dict) -> Camera:
        return self.follow(shot) or self.cameras[shot["camera"]]


def bring(scene: bpy.types.Scene, models: Path, name: str) -> list[bpy.types.Object]:
    with bpy.data.libraries.load(str(models / f"{name}.blend")) as (there, wanted):
        wanted.objects = [o for o in there.objects if o.startswith(name)]
    for thing in wanted.objects:
        scene.collection.objects.link(thing)
    return wanted.objects


def add(
    scene: bpy.types.Scene,
    name: str,
    data: bpy.types.ID,
    material: bpy.types.Material | None = None,
) -> bpy.types.Object:
    thing = bpy.data.objects.new(name, data)
    if material:
        data.materials.append(material)
    scene.collection.objects.link(thing)
    return thing


def solid(name: str, points: list, faces: list, *, smooth: bool = True) -> bpy.types.Mesh:
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    if smooth:
        mesh.shade_smooth()
    return mesh


def turned(name: str, outline: list[tuple[float, float]], around: int = 48) -> bpy.types.Mesh:
    """A solid of revolution from (radius, height) points."""
    points = [
        (r * math.cos(a), r * math.sin(a), z)
        for r, z in outline
        for a in (2 * math.pi * k / around for k in range(around))
    ]
    faces = [
        (i * around + k, i * around + (k + 1) % around,
         (i + 1) * around + (k + 1) % around, (i + 1) * around + k)
        for i in range(len(outline) - 1)
        for k in range(around)
    ]  # fmt: skip
    mesh = solid(name, points, faces)
    # Smoothed over a corner, a straight glass wall would bend light like a lens.
    mesh.set_sharp_from_angle(angle=math.radians(35))
    return mesh


def surface(name: str, colour: Place, rough: float, **inputs: object) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*colour, 1)
    shader.inputs["Roughness"].default_value = rough
    for key, value in inputs.items():
        shader.inputs[key.replace("_", " ").title()].default_value = value
    return material


def printed(picture: bpy.types.Image) -> bpy.types.Material:
    """Paper with a picture on it."""
    material = surface("paper", (0.8, 0.7, 0.5), 0.75)
    nodes, links = material.node_tree.nodes, material.node_tree.links
    image = nodes.new("ShaderNodeTexImage")
    image.image = picture
    links.new(image.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
    fibrous(material)
    return material


def fibrous(material: bpy.types.Material) -> None:
    """The grain that paper shows from close by."""
    nodes, links = material.node_tree.nodes, material.node_tree.links
    fibre = nodes.new("ShaderNodeTexNoise")
    fibre.inputs["Scale"].default_value, fibre.inputs["Detail"].default_value = 900, 6
    links.new(nodes.new("ShaderNodeTexCoord").outputs["Object"], fibre.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.00012
    links.new(fibre.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs[0], nodes["Principled BSDF"].inputs["Normal"])


def roughen(material: bpy.types.Material, scale: float, depth: float) -> None:
    """Uneven height and tone, so a flat colour stops looking like plastic."""
    nodes, links = material.node_tree.nodes, material.node_tree.links
    shader = nodes["Principled BSDF"]
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 8
    links.new(nodes.new("ShaderNodeTexCoord").outputs["Object"], noise.inputs["Vector"])

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = depth
    links.new(noise.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs[0], shader.inputs["Normal"])

    tone = nodes.new("ShaderNodeHueSaturation")
    tone.inputs["Color"].default_value = shader.inputs["Base Color"].default_value
    spread = nodes.new("ShaderNodeMapRange")
    spread.inputs["From Min"].default_value, spread.inputs["From Max"].default_value = 0.3, 0.7
    spread.inputs["To Min"].default_value, spread.inputs["To Max"].default_value = 0.45, 1.3
    links.new(noise.outputs[0], spread.inputs["Value"])
    links.new(spread.outputs[0], tone.inputs["Value"])
    links.new(tone.outputs[0], shader.inputs["Base Color"])


def lamp(
    scene: bpy.types.Scene, place: Place, target: Place, colour: Place, *, power: float, size: float
) -> bpy.types.Object:
    light = bpy.data.lights.new("lamp", "AREA")
    light.energy, light.color, light.size = power, colour, size
    source = add(scene, "lamp", light)
    source.location = place
    source.rotation_euler = (Vector(target) - Vector(place)).to_track_quat("-Z", "Y").to_euler()
    return source


def table(scene: bpy.types.Scene, models: Path) -> None:
    """The table that every set stands on: old brown wood, too dull to compete with a paper."""
    top = bring(scene, models, "wooden_table_02")[0]
    top.scale = (1.5, 1.2, 1)
    material = top.data.materials[0]
    nodes, links = material.node_tree.nodes, material.node_tree.links
    shader = nodes["Principled BSDF"]
    stain = nodes.new("ShaderNodeHueSaturation")
    stain.inputs["Hue"].default_value = 0.53  # away from purple
    stain.inputs["Saturation"].default_value = 0.62
    stain.inputs["Value"].default_value = 0.50
    links.new(shader.inputs["Base Color"].links[0].from_socket, stain.inputs["Color"])
    links.new(stain.outputs[0], shader.inputs["Base Color"])
    worn = nodes.new("ShaderNodeMapRange")
    worn.inputs["To Min"].default_value, worn.inputs["To Max"].default_value = 0.42, 0.85
    links.new(shader.inputs["Roughness"].links[0].from_socket, worn.inputs["Value"])
    links.new(worn.outputs[0], shader.inputs["Roughness"])


def daylight(scene: bpy.types.Scene, power: float) -> None:
    """A window on the left: nearly white light, shadows with a soft edge, and a dim room."""
    middle = (0, 0, TABLE)
    lamp(scene, (-1.05, 0.70, TABLE + 0.75), middle, (1.0, 0.86, 0.70), power=power, size=0.22)
    lamp(scene, (0.9, -0.7, TABLE + 0.9), middle, (0.72, 0.82, 1.0), power=power * 0.4, size=1.2)


def label(scene: bpy.types.Scene, text: str, height: float = 0.009) -> bpy.types.Object:
    """Embossed label tape lying on its back, centred: white letters pressed into black plastic."""
    pitch, long = height * 0.62, height * 0.62 * (len(text) + 1.6)
    tape = bpy.data.materials.get("tape") or surface("tape", (0.022, 0.022, 0.026), 0.28)
    white = bpy.data.materials.get("pressed") or surface("pressed", (0.78, 0.74, 0.68), 0.6)

    half, tall, thick = long / 2, height / 2, height * 0.03
    # A strip never lies quite flat: both ends lift, past the last letter.
    curl = max(6, len(text) * 0.8)
    steps = 40
    spine = [-half + long * k / steps for k in range(steps + 1)]
    points = [
        (x, y, thick + height * 0.12 * abs(x / half) ** curl) for x in spine for y in (-tall, tall)
    ]
    faces = [(2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1) for k in range(steps)]
    # Smooth shading would round the thin edges, and a line of glare would cross the letters.
    strip = add(scene, "tape", solid("tape", points, faces, smooth=False), tape)
    strip.modifiers.new("thick", "SOLIDIFY").thickness = thick

    font = bpy.data.fonts.load(str(ASSETS / "Barlow-SemiBold.ttf"), check_existing=True)
    for k, letter in enumerate(text):
        if letter == " ":
            continue
        curve = bpy.data.curves.new("letter", "FONT")
        curve.body, curve.font, curve.size = letter, font, height * 0.82
        curve.align_x, curve.align_y = "CENTER", "CENTER"
        curve.extrude, curve.bevel_depth = height * 0.035, height * 0.012
        thing = add(scene, "letter", curve, white)
        # The wheel stamps each letter a little off.
        slip = math.sin(k * 12.9898 + len(text)) * 0.5
        thing.location = ((k + 0.8) * pitch - half + pitch / 2,
                          height * 0.02 * slip, thick * 1.5)  # fmt: skip
        thing.rotation_euler.z = 0.03 * slip
        thing.parent = strip

    return strip


def arrive(things: list[bpy.types.Object], shown: bool, lands: float | None, n: int) -> None:
    """A label drops into its place `lands` seconds into the shot, or already lies there."""
    late = n / FPS - lands if lands is not None else math.inf
    for thing in things:
        thing.hide_render = not shown or late < -0.25
    strip = things[0]
    if "rest" not in strip:
        strip["rest"], strip["turn"] = strip.location.z, strip.rotation_euler.y
    high = min(-late / 0.2, 1.3) ** 2 if late < 0 else 0.0
    strip.location.z = strip["rest"] + 0.10 * high
    strip.rotation_euler.y = strip["turn"] + 0.35 * high


def leave(things: list[bpy.types.Object], late: float) -> None:
    """A label comes unstuck from its left end `late` seconds ago, and goes up."""
    share = min(max(late / 1.2, 0.0), 1.0)
    for thing in things:
        thing.hide_render = share >= 1
    strip = things[0]
    strip.location.z = strip["rest"] + 0.16 * share**3
    strip.rotation_euler.y = strip["turn"] + 0.9 * share * (2 - share)


def creep(camera: Camera, push: float) -> Camera:
    """The camera moved that share of the way to its subject."""
    eye = Vector(camera.eye).lerp(Vector(camera.look), push)
    return replace(camera, eye=tuple(eye))


def travel(start: Camera, end: Camera, share: float, rise: float) -> Camera:
    """The camera on its way from one place to the next, slow at both ends."""
    s = share**3 * (share * (share * 6 - 15) + 10)
    eye = Vector(start.eye).lerp(Vector(end.eye), s)
    far = (Vector(end.look) - Vector(start.look)).length
    eye.z += rise * far * math.sin(math.pi * s) ** 2
    look = Vector(start.look).lerp(Vector(end.look), s)
    lens, stop, roll = (
        a + (b - a) * s
        for a, b in ((start.lens, end.lens), (start.stop, end.stop), (start.roll, end.roll))
    )
    return Camera(tuple(eye), tuple(look), lens, stop, roll)


def aim(view: bpy.types.Object, camera: Camera) -> None:
    look, eye = Vector(camera.look), Vector(camera.eye)
    view.location = eye
    lean = Quaternion((0, 0, 1), math.radians(camera.roll))
    view.rotation_euler = ((look - eye).to_track_quat("-Z", "Y") @ lean).to_euler()
    view.data.lens = camera.lens
    view.data.clip_start = 0.005
    view.data.dof.use_dof = True
    view.data.dof.focus_distance = (look - eye).length
    view.data.dof.aperture_fstop = camera.stop
