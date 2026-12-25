"""The portrait of each person: a photograph, or a head in pencil whose face is left empty, on a
piece of paper with a torn white edge."""

import zlib
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from explainers import papers
from explainers.episode import Episode

HEADS = Path(__file__).parents[1] / "assets" / "heads"
TURNS = ("left", "right", "front")
SIZE = papers.PORTRAIT
EDGE = 46  # pixels of white paper around the picture
MARGIN = 26  # pixels outside of the paper, for its tears
GROUND = 0.12  # the tone behind a drawn head
# The strokes of a drawing: the tone under which they begin, their angle and how dark they are.
LAYERS = ((0.86, 52, 0.26), (0.62, 38, 0.40), (0.42, 64, 0.5), (0.20, -40, 0.5))

Tone = NDArray[np.float32]  # from 0, black, to 1, white


def portraits(episode: Episode) -> dict[str, Image.Image]:
    """People without a photograph take the heads in turn, so that two side by side differ."""
    made, unknown = {}, 0
    for key, person in episode.people.items():
        seed = zlib.crc32(key.encode())
        if person.portrait:
            face = papers.portrait(episode.papers[person.portrait]).convert("L")
            # Its whites stay under those of the torn edge.
            picture = ImageOps.autocontrast(face, cutoff=1).point([v * 0.84 for v in range(256)])
        else:
            picture = nobody(TURNS[unknown % len(TURNS)], seed)
            unknown += 1
        made[key] = torn(picture, seed)
    return made


def nobody(turn: str, seed: int) -> Image.Image:
    """A head drawn in pencil on a dark ground. Its face is bare paper."""
    clay = Image.open(HEADS / f"{turn}.png")
    there = np.asarray(clay.getchannel("A"), np.float32) / 255
    light = np.asarray(clay.convert("L"), np.float32) / 255
    front = Image.open(HEADS / f"{turn}-face.png").convert("L").filter(ImageFilter.MaxFilter(25))
    face = share(closed(front, 20))
    skin = share(closed(Image.fromarray(((light > 0.32) * 255).astype(np.uint8)), 2))

    # The edge of a head turns away from the light, so a pencil darkens it.
    edge = share(
        Image.fromarray((skin * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(26))
    )
    pale = 0.93 - 0.55 * np.clip(0.82 - edge, 0, 1)
    head = np.minimum(light**1.5, pale) * (1 - face) + pale * face
    coat = 0.05 + 1.3 * light
    tone = (head * skin + coat * (1 - skin)) * there + GROUND * (1 - there)
    return pencilled(tone.astype(np.float32), seed)


def share(picture: Image.Image) -> Tone:
    return np.asarray(picture, np.float32) / np.float32(255)


def closed(mask: Image.Image, soft: float) -> Image.Image:
    """A mask without its small holes, which are the eyes and the mouth."""
    small = mask.resize((mask.width // 5, mask.height // 5))
    filled = small.filter(ImageFilter.MaxFilter(11)).filter(ImageFilter.MinFilter(11))
    both = ImageChops.lighter(mask, filled.resize(mask.size))
    return both.filter(ImageFilter.GaussianBlur(soft))


def pencilled(tone: Tone, seed: int) -> Image.Image:
    """Layers of strokes, each in its own direction, on what is dark enough for the layer."""
    chance = np.random.default_rng(seed)
    high, wide = tone.shape
    paper = np.full(tone.shape, 0.93, np.float32) + chance.normal(0, 0.012, tone.shape)
    count = wide * high // 170

    for limit, angle, dark in LAYERS:
        at = chance.random((count, 2)) * (wide, high)
        spots = at.astype(int)
        marked = tone[spots[:, 1], spots[:, 0]] + chance.normal(0, 0.05, count) < limit
        way = np.array([np.cos(np.radians(angle)), -np.sin(np.radians(angle))])
        half = way * chance.uniform(12, 34, (count, 1)) + chance.normal(0, 1.5, (count, 2))
        ends = np.hstack([at - half, at + half])[marked]

        strokes = Image.new("L", (wide, high), 0)
        draw = ImageDraw.Draw(strokes)
        for line, weight in zip(ends.tolist(), chance.integers(90, 255, len(ends)), strict=True):
            draw.line(line, fill=int(weight), width=2)
        marks = share(strokes.filter(ImageFilter.GaussianBlur(0.8)))
        paper *= 1 - dark * marks * np.clip((limit + 0.07 - tone) / 0.05, 0, 1)

    # Under the strokes lies the grey of a thumb that rubbed the pencil in.
    paper *= 0.22 + 0.78 * np.clip(tone * 1.1, 0, 1)
    return Image.fromarray((np.clip(paper, 0, 1) * 255).astype(np.uint8))


def torn(picture: Image.Image, seed: int) -> Image.Image:
    """The picture on white paper whose edge was torn by hand. Around it, nothing."""
    chance = np.random.default_rng(seed)
    wide, high = SIZE
    sheet = Image.new("L", SIZE, 236)
    inside = (wide - 2 * (MARGIN + EDGE), high - 2 * (MARGIN + EDGE))
    window = Image.new("L", SIZE, 0)
    ImageDraw.Draw(window).polygon(ragged(MARGIN + EDGE, 5, chance), fill=255)
    larger = ImageOps.fit(picture, (inside[0] + 40, inside[1] + 40))
    placed = Image.new("L", SIZE, 236)
    placed.paste(larger, (MARGIN + EDGE - 20, MARGIN + EDGE - 20))
    sheet.paste(placed, (0, 0), window.filter(ImageFilter.GaussianBlur(1)))

    shape = Image.new("L", SIZE, 0)
    ImageDraw.Draw(shape).polygon(ragged(MARGIN, 13, chance), fill=255)
    whole = Image.merge("LA", (sheet, shape.filter(ImageFilter.GaussianBlur(1))))
    return whole.convert("RGBA")


def ragged(inset: int, depth: float, chance: np.random.Generator) -> list[tuple[float, float]]:
    """The four sides of a sheet, `inset` pixels in, that wander by about `depth` pixels."""
    wide, high = SIZE[0] - inset, SIZE[1] - inset
    corners = [(inset, inset), (wide, inset), (wide, high), (inset, high)]
    points = []
    for (a, b), (c, d) in zip(corners, [*corners[1:], corners[0]], strict=True):
        count = int(abs(c - a) + abs(d - b)) // 5
        off = np.zeros(count)
        for apart, size in ((34, 0.6), (7, 0.28), (1, 0.09)):
            knots = np.arange(0, count + apart, apart)
            off += np.interp(np.arange(count), knots, chance.normal(0, size, len(knots)))
        off = np.clip(off, -1.8, 1.8) * depth
        for k in range(count):
            share, side = k / count, off[k]
            x, y = a + (c - a) * share, b + (d - b) * share
            points.append((x, y + side) if b == d else (x + side, y))
    return points
