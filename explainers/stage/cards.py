"""What lies on a dark cloth: a portrait card and the words of its person, a strip of years, or the
title of a chapter on label tape.

Someone without a picture gets a card with a blank head. We never draw a face that nobody knows.
"""

import math
from dataclasses import dataclass
from pathlib import Path

import bpy
from cutouts import box, card, cut, limb, oval
from parts import ASSETS, Camera, Place, Set, add, label, lamp, printed, solid

FACE = (-0.115, 0.0)  # the middle of the portrait
SIZE = (0.105, 0.135)
LINE = 0.0165  # from one line of a quote to the next
ACROSS = 0.205  # metres that a line of a quote may take
YEARS = range(1958, 1991)
UNWATCHED = range(1965, 1972)
NAMED = (1964, 1972, 1990)
TITLE = 0.020  # the height of a chapter's tape

UNREAD: Place = (0.085, 0.080, 0.072)
READ: Place = (0.86, 0.80, 0.68)


Strip = dict[int, tuple[bpy.types.Object, bpy.types.Object]]


@dataclass(frozen=True)
class Quote:
    words: list[bpy.types.Object]
    unread: bpy.types.Material
    read: bpy.types.Material


def build(scene: bpy.types.Scene, _models: Path, out: Path, shots: list[dict]) -> Set:
    cloth(scene)
    people = {s["name"]: portrait(scene, out, s["person"]) for s in shots if s["person"]}
    quotes = {s["name"]: quote(scene, f"«{s['quote']}»") for s in shots if s["quote"]}
    strip, tags = years(scene) if any(s["camera"] == "years" for s in shots) else ({}, [])
    titles = {s["text"]: label(scene, s["text"], TITLE) for s in shots if s["text"]}

    def pose(shot: dict, n: int) -> None:
        share = n / shot["frames"]
        for name, things in people.items():
            for thing in things:
                thing.hide_render = name != shot["name"]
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
            "years": Camera((0.0, -0.24, 0.74), (0.0, -0.012, 0.0), 46, 8),
            "title": Camera((0.05, -0.30, 0.44), (0.0, 0.0, 0.0), 50, 8),
        },
        pose,
        labels={text: [tag, *tag.children] for text, tag in titles.items()},
    )


def cloth(scene: bpy.types.Scene) -> None:
    ground = solid("cloth", [(-2, -2, 0), (2, -2, 0), (2, 2, 0), (-2, 2, 0)], [(0, 1, 2, 3)])
    add(scene, "cloth", ground, card("cloth", (0.020, 0.019, 0.018)))
    # Far enough back that no label tape mirrors it into the camera.
    lamp(scene, (-0.45, 0.75, 0.70), (0, 0, 0), (1.0, 0.86, 0.70), power=11.0, size=0.18)


def turn(year: int, level: list[float] | None) -> float:
    """The share of the shot at which the card of a year comes. Those before `level` lie there."""
    first, last = level or (YEARS[0], YEARS[-1])
    return 0.7 * (year - first) / (last - first + 1) if year <= last else math.inf


def portrait(scene: bpy.types.Scene, out: Path, who: dict) -> list[bpy.types.Object]:
    """The card of a person, with their picture or a blank head, and their name on tape."""
    wide, tall = SIZE
    x, y = FACE
    border = cut(scene, "card", [box(-wide / 2, -tall / 2, wide / 2, tall / 2)],
                 card("card", (0.78, 0.73, 0.62)), 0.0012)  # fmt: skip
    border.location, border.rotation_euler.z = (x, y, 0.001), 0.02
    inner = (wide - 0.010, tall - 0.010)

    if who.get("picture"):
        front = picture(scene, out / who["picture"], *inner)
        things = [front]
    else:
        things = blank(scene, *inner)
    for thing in things:
        thing.parent = border

    tag = label(scene, who["name"], 0.0085)
    tag.location, tag.rotation_euler.z = (x, y - tall / 2 + 0.001, 0.0032), -0.015
    return [border, *things, tag, *tag.children]


def blank(scene: bpy.types.Scene, wide: float, tall: float) -> list[bpy.types.Object]:
    ground = cut(scene, "ground", [box(-wide / 2, -tall / 2, wide / 2, tall / 2)],
                 card("ground of a portrait", (0.20, 0.18, 0.155)), 0.0004)  # fmt: skip
    ground.location.z = 0.0012

    pale = card("nobody", (0.66, 0.61, 0.52))
    low = -tall / 2
    shoulders = [(-0.040, low), (0.040, low), (0.037, low + 0.022), (0.026, low + 0.032),
                 (0.010, low + 0.038), (-0.010, low + 0.038), (-0.026, low + 0.032),
                 (-0.037, low + 0.022)]  # fmt: skip
    pieces = [
        cut(scene, "shoulders", [shoulders], card("coat", (0.40, 0.37, 0.32))),
        cut(scene, "neck", [limb((0, low + 0.030), (0, low + 0.050), 0.0105, 0.0095)], pale),
        cut(scene, "head", [oval((0, low + 0.073), 0.0205, 0.0265)], pale),
    ]
    for k, piece in enumerate(pieces):
        piece.location.z = 0.0020 + 0.0008 * k
    return [ground, *pieces]


def picture(scene: bpy.types.Scene, file: Path, wide: float, tall: float) -> bpy.types.Object:
    x, y = wide / 2, tall / 2
    mesh = solid("picture", [(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0)], [(0, 1, 2, 3)])
    layer = mesh.uv_layers.new()
    for loop, spot in zip(layer.data, [(0, 0), (1, 0), (1, 1), (0, 1)], strict=True):
        loop.uv = spot
    thing = add(scene, "picture", mesh, printed(bpy.data.images.load(str(file))))
    thing.location.z = 0.0014
    return thing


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
