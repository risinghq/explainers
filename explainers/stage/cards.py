"""What lies on a black cloth: portraits with the names of their people, the words that one of them
says, a strip of years, or the title of a chapter on label tape."""

import math
from dataclasses import dataclass
from pathlib import Path

import bpy
from cutouts import box, card, cut
from parts import ASSETS, FPS, Camera, Place, Set, add, label, lamp, printed, solid

FACE = (-0.115, 0.0)  # the middle of the portrait
SIZE = (0.114, 0.150)
APART = 0.098  # metres between the middles of portraits, which overlap a little
FALLS = 0.45  # seconds that a portrait takes to come down
NAME = 0.0072  # the height of the letters on a plate
LINE = 0.0165  # from one line of a quote to the next
ACROSS = 0.205  # metres that a line of a quote may take
YEARS = range(1958, 1991)
UNWATCHED = range(1965, 1972)
NAMED = (1964, 1972, 1990)
TITLE = 0.020  # the height of a chapter's tape

UNREAD: Place = (0.085, 0.080, 0.072)
READ: Place = (0.86, 0.84, 0.79)

Strip = dict[int, tuple[bpy.types.Object, bpy.types.Object]]


@dataclass(frozen=True)
class Portrait:
    """Someone's picture, and the plate on it where their name is typed."""

    sheet: bpy.types.Object
    plate: list[bpy.types.Object]
    words: bpy.types.Object
    name: str
    lies: float  # its height over the cloth

    def show(self, second: float | None) -> None:
        """`second` counts from when the portrait lands. Without one it is not there."""
        here = second is not None and second > -FALLS
        for thing in (self.sheet, *self.plate, self.words):
            thing.hide_render = not here
        if second is None:
            return

        left = min(max(-second / FALLS, 0.0), 1.0)
        self.sheet.location.z = self.lies + 0.22 * left**2
        typed = max(0, math.ceil(len(self.name) * min((second - 0.15) / 0.7, 1.0)))
        self.words.data.body = self.name[:typed]


@dataclass(frozen=True)
class Quote:
    words: list[bpy.types.Object]
    unread: bpy.types.Material
    read: bpy.types.Material


def build(scene: bpy.types.Scene, _models: Path, out: Path, shots: list[dict]) -> Set:
    cloth(scene)
    people = {s["name"]: gathered(scene, out, s["people"]) for s in shots}
    quotes = {s["name"]: quote(scene, f"«{s['quote']}»") for s in shots if s["quote"]}
    strip, tags = years(scene) if any(s["camera"] == "years" for s in shots) else ({}, [])
    titles = {s["text"]: label(scene, s["text"], TITLE) for s in shots if s["text"]}

    def pose(shot: dict, n: int) -> None:
        share = n / shot["frames"]
        for name, portraits in people.items():
            for k, one in enumerate(portraits):
                # The first already lies there when the shot starts.
                one.show(n / FPS - k * 0.9 if name == shot["name"] else None)
        for name, one in quotes.items():
            read(one, share / shot["said"] if name == shot["name"] else None)

        here = shot["camera"] == "years"
        for thing in (*tags, *(mark for _, mark in strip.values())):
            thing.hide_render = not here
        for year, (square, _) in strip.items():
            square.hide_render = not (here and share >= turn(year, shot["level"]))

    return Set(
        scene,
        {
            "person": Camera((-0.006, -0.16, 0.64), (-0.006, -0.004, 0.0), 55, 8),
            "face": Camera((FACE[0], -0.12, 0.40), (FACE[0], -0.006, 0.0), 50, 8),
            "group": Camera((0, -0.13, 0.46), (0, -0.006, 0.0), 50, 8),
            "years": Camera((0.0, -0.24, 0.74), (0.0, -0.012, 0.0), 46, 8),
            "title": Camera((0.05, -0.30, 0.44), (0.0, 0.0, 0.0), 50, 8),
        },
        pose,
        labels={text: [tag, *tag.children] for text, tag in titles.items()},
    )


def cloth(scene: bpy.types.Scene) -> None:
    ground = solid("cloth", [(-2, -2, 0), (2, -2, 0), (2, 2, 0), (-2, 2, 0)], [(0, 1, 2, 3)])
    add(scene, "cloth", ground, card("cloth", (0.010, 0.010, 0.0095)))
    # Far enough back that no label tape mirrors it into the camera.
    lamp(scene, (-0.45, 0.75, 0.70), (0, 0, 0), (1.0, 0.97, 0.90), power=11.0, size=0.18)


def turn(year: int, level: list[float] | None) -> float:
    """The share of the shot at which the card of a year comes. Those before `level` lie there."""
    first, last = level or (YEARS[0], YEARS[-1])
    return 0.7 * (year - first) / (last - first + 1) if year <= last else math.inf


def gathered(scene: bpy.types.Scene, out: Path, people: list[dict]) -> list[Portrait]:
    """One portrait lies beside the words of its person. Several lie in the middle, and each lies
    over the one before it."""
    if len(people) == 1:
        return [portrait(scene, out, people[0], (*FACE, 0.003), 0.02)]

    middle = (len(people) - 1) / 2
    return [
        portrait(scene, out, who, ((k - middle) * APART, 0.007 * (-1) ** k, 0.003 + 0.007 * k),
                 0.035 * (-1) ** k)
        for k, who in enumerate(people)
    ]  # fmt: skip


def portrait(scene: bpy.types.Scene, out: Path, who: dict, place: Place, lean: float) -> Portrait:
    """A picture with a torn edge, and a black plate with a white frame across its foot."""
    sheet = picture(scene, out / who["picture"], *SIZE)
    sheet.location, sheet.rotation_euler.z = place, lean

    font = bpy.data.fonts.load(str(ASSETS / "Barlow-SemiBold.ttf"), check_existing=True)
    letters = bpy.data.curves.new("name", "FONT")
    letters.body, letters.font, letters.size = who["name"], font, NAME
    letters.space_character = 1.12
    words = add(scene, "name", letters, card("typed", READ))
    bpy.context.view_layer.update()

    wide, tall = words.dimensions.x + NAME * 1.5, NAME * 1.9
    rim = 0.0011
    outer = box(-wide / 2 - rim, -tall / 2 - rim, wide / 2 + rim, tall / 2 + rim)
    plate = [
        cut(scene, "frame of a name", [outer], card("typed", READ), 0.0006),
        cut(scene, "plate", [box(-wide / 2, -tall / 2, wide / 2, tall / 2)],
            card("plate", (0.006, 0.006, 0.006)), 0.0006),
    ]  # fmt: skip

    low = -SIZE[1] / 2 + 0.010
    for part, at in zip(plate, ((0, low, 0.0012), (0, low, 0.0016)), strict=True):
        part.location, part.parent = at, sheet
    words.location, words.parent = (-wide / 2 + NAME * 0.75, low - NAME * 0.34, 0.0021), sheet
    return Portrait(sheet, plate, words, who["name"], place[2])


def picture(scene: bpy.types.Scene, file: Path, wide: float, tall: float) -> bpy.types.Object:
    """A flat print. Where its file is clear, there is no paper."""
    x, y = wide / 2, tall / 2
    mesh = solid("picture", [(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0)], [(0, 1, 2, 3)])
    layer = mesh.uv_layers.new()
    for loop, spot in zip(layer.data, [(0, 0), (1, 0), (1, 1), (0, 1)], strict=True):
        loop.uv = spot

    material = printed(bpy.data.images.load(str(file)))
    nodes = material.node_tree.nodes
    paper = next(node for node in nodes if node.type == "TEX_IMAGE")
    material.node_tree.links.new(paper.outputs["Alpha"], nodes["Principled BSDF"].inputs["Alpha"])
    return add(scene, "picture", mesh, material)


def quote(scene: bpy.types.Scene, text: str) -> Quote:
    """Each word is its own object, so it can light up when the voice reaches it."""
    font = bpy.data.fonts.load(str(ASSETS / "OldStandard-Regular.ttf"), check_existing=True)
    unread, lit = card("unread", UNREAD), card("read", READ)
    words, lines, x = [], 0, 0.0

    for word in text.split():
        curve = bpy.data.curves.new("word", "FONT")
        curve.body, curve.font, curve.size, curve.extrude = word, font, 0.0125, 0.0002
        thing = add(scene, "word", curve, unread)
        bpy.context.view_layer.update()
        wide = thing.dimensions.x
        if x + wide > ACROSS:
            x, lines = 0.0, lines + 1
        thing.location = (-0.045 + x, -lines * LINE, 0.0006)
        x += wide + 0.0042
        words.append(thing)

    for thing in words:
        thing.location.y += lines * LINE / 2 - 0.004
        thing.material_slots[0].link = "OBJECT"
    return Quote(words, unread, lit)


def read(one: Quote, share: float | None) -> None:
    """Light the words up to `share` of the time that the voice takes, or hide them all."""
    letters = sum(len(word.data.body) for word in one.words)
    done = 0 if share is None else share * letters
    passed = 0
    for word in one.words:
        word.hide_render = share is None
        word.material_slots[0].material = one.read if passed < done else one.unread
        passed += len(word.data.body)


def years(scene: bpy.types.Scene) -> tuple[Strip, list[bpy.types.Object]]:
    """A strip of card for each year in which somebody looked, and an empty place for the rest."""
    paper, trace = card("year", (0.80, 0.68, 0.44)), card("trace", (0.16, 0.15, 0.13))
    apart, side, tall = 0.0148, 0.0122, 0.070
    strip, tags = {}, []

    for k, year in enumerate(YEARS):
        x = (k - (len(YEARS) - 1) / 2) * apart
        edge, end, line = side / 2, tall / 2, 0.0006
        rim = [box(-edge, -end, edge, end), box(line - edge, line - end, edge - line, end - line)]
        mark = cut(scene, "place", rim, trace, 0.0003)
        square = cut(scene, "year", [box(-edge, -end, edge, end)], paper, 0.0012)
        mark.location, square.location = (x, 0, 0.0003), (x, 0, 0.0008)
        square.rotation_euler.z = 0.012 * (k % 3 - 1)
        if year in UNWATCHED:
            square.scale = (0, 0, 0)
        strip[year] = (square, mark)
        if year in NAMED:
            tag = label(scene, str(year), 0.018)
            tag.location, tag.parent = (0, -0.053, 0), mark
            tags.extend([tag, *tag.children])
    return strip, tags
