"""What is drawn flat before a set shows it: film titles, cards and the printed map."""

import json
import random
from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

WIDTH, HEIGHT = 640, 480
ASSETS = Path(__file__).parent.parent / "assets"
FONT = str(ASSETS / "Anton-Regular.ttf")
SERIF, ITALIC = str(ASSETS / "OldStandard-Regular.ttf"), str(ASSETS / "OldStandard-Italic.ttf")
CREAM = (238, 226, 190)
GROUND = (22, 26, 34)

# The map's sheet, in degrees, and its pixels to a degree.
WEST, EAST, SOUTH, NORTH, DEGREE = -84.0, -66.0, -20.5, 2.5, 150
COUNTRY = "PER"
INK, PAPER, SEA = (58, 40, 28), (222, 202, 160), (186, 190, 168)
FAINT = (150, 132, 104)
NAMES = (
    ("PERÚ", (-75.3, -10.4), 190),
    ("ECUADOR", (-78.5, -1.3), 62),
    ("COLOMBIA", (-72.6, 0.9), 78),
    ("BRASIL", (-68.8, -6.6), 100),
    ("BOLIVIA", (-67.6, -14.4), 62),
    ("CHILE", (-69.3, -19.6), 50),
)
# Each town's name goes on the side where it stays inside the country.
TOWNS = (
    ("Iquitos", (-73.25, -3.75), "right"),
    ("Lima", (-77.03, -12.05), "right"),
    ("Pucallpa", (-74.55, -8.38), "left"),
)

Project = Callable[[float, float], tuple[float, float]]


def title(text: str) -> Image.Image:
    """Letters shot through a camera: soft, uneven and eaten at the edges."""
    image = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    if text:
        mask = Image.new("L", (WIDTH, HEIGHT), 0)
        font = ImageFont.truetype(FONT, 62)
        ImageDraw.Draw(mask).text((52, HEIGHT - 56), text, font=font, fill=255, anchor="ld")
        shade = mask.filter(ImageFilter.GaussianBlur(9)).point(lambda v: min(v * 2.6, 235))
        image.paste((8, 8, 10, 255), mask=shade)
        image.paste((*CREAM, 255), mask=worn(mask, len(text)))
    return image


def card(text: str) -> Image.Image:
    size = 200
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    font = ImageFont.truetype(FONT, size)
    while probe.multiline_textbbox((0, 0), text, font=font)[2] > WIDTH - 130:
        size -= 4
        font = ImageFont.truetype(FONT, size)
    mask = Image.new("L", (WIDTH, HEIGHT), 0)
    middle = (WIDTH / 2, HEIGHT / 2)
    ImageDraw.Draw(mask).multiline_text(
        middle, text, font=font, fill=255, anchor="mm", align="center"
    )
    image = Image.new("RGB", (WIDTH, HEIGHT), GROUND)
    image.paste(CREAM, mask=worn(mask, len(text)))
    return image


def worn(mask: Image.Image, seed: int) -> Image.Image:
    """Ink that did not take everywhere, and corners that rounded off."""
    soft = mask.filter(ImageFilter.GaussianBlur(2.2))
    blotches = clouds(mask.size, 5, seed).point(lambda v: 96 + v // 4)
    shape = ImageChops.subtract(soft, blotches).point(lambda v: min(v * 7, 255))
    patches = clouds(mask.size, 24, seed + 1).point(lambda v: 150 + v * 105 // 255)
    return ImageChops.multiply(shape, patches).filter(ImageFilter.GaussianBlur(0.8))


def clouds(size: tuple[int, int], grain: int, seed: int) -> Image.Image:
    """Smooth random tone in patches about `grain` pixels wide."""
    small = (size[0] // grain + 2, size[1] // grain + 2)
    noise = Image.frombytes("L", small, random.Random(seed).randbytes(small[0] * small[1]))
    return noise.resize(size, Image.Resampling.BICUBIC)


def spot(place: tuple[float, float]) -> tuple[float, float]:
    """Where a longitude and latitude fall on the sheet, as shares right and down."""
    return (place[0] - WEST) / (EAST - WEST), (NORTH - place[1]) / (NORTH - SOUTH)


def printed_map() -> Image.Image:
    size = (round((EAST - WEST) * DEGREE), round((NORTH - SOUTH) * DEGREE))
    borders = json.loads((ASSETS / "south-america.json").read_text(encoding="utf-8"))

    def at(x: float, y: float) -> tuple[float, float]:
        right, down = spot((x, y))
        return right * size[0], down * size[1]

    image = Image.new("RGB", size, SEA)
    draw = ImageDraw.Draw(image)
    rings = [(c, [at(p[0], p[1]) for p in r]) for c in borders for r in borders[c]]
    rings.sort(key=lambda r: r[0] == COUNTRY)
    # Pale bands of shallow water follow the coast.
    for width, tone in ((150, (194, 196, 172)), (90, (203, 202, 176)), (40, (212, 208, 178))):
        for _, ring in rings:
            draw.line([*ring, ring[0]], fill=tone, width=width, joint="curve")
    for code, ring in rings:
        draw.polygon(ring, fill=(214, 150, 104) if code == COUNTRY else PAPER)
    for code, ring in rings:
        draw.line([*ring, ring[0]], fill=INK, width=9 if code == COUNTRY else 5, joint="curve")
    graticule(draw, size, at)
    for name, (x, y), points in NAMES:
        font = ImageFont.truetype(SERIF, points)
        draw.text(at(x, y), " ".join(name), font=font, fill=INK, anchor="mm")
    draw.multiline_text(at(-81.3, -9.6), "Océano\nPacífico", font=ImageFont.truetype(ITALIC, 96),
                        fill=(84, 96, 92), anchor="mm", align="center")  # fmt: skip
    for town, (x, y), side in TOWNS:
        cx, cy = at(x, y)
        draw.ellipse((cx - 11, cy - 11, cx + 11, cy + 11), fill=PAPER, outline=INK, width=5)
        edge, anchor = (cx + 24, "lm") if side == "right" else (cx - 24, "rm")
        draw.text((edge, cy), town, font=ImageFont.truetype(SERIF, 58), fill=INK, anchor=anchor)
    return aged(image)


def graticule(draw: ImageDraw.ImageDraw, size: tuple[int, int], at: Project) -> None:
    figures = ImageFont.truetype(SERIF, 44)
    for x in range(-80, int(EAST), 5):
        draw.line([at(x, NORTH), at(x, SOUTH)], fill=FAINT, width=2)
        draw.text((at(x, 0)[0] + 10, 84), f"{-x}°", font=figures, fill=INK, anchor="lm")
    for y in range(-20, 5, 5):
        draw.line([at(WEST, y), at(EAST, y)], fill=FAINT, width=2)
        draw.text((66, at(0, y)[1] - 28), f"{abs(y)}°", font=figures, fill=INK, anchor="lm")
    for edge, width in ((34, 8), (50, 2)):
        frame = (edge, edge, size[0] - edge, size[1] - edge)
        draw.rectangle(frame, outline=INK, width=width)


def aged(image: Image.Image) -> Image.Image:
    """Yellowed unevenly, spotted, and printed a hair out of register."""
    red, green, blue = image.split()
    shifted = (ImageChops.offset(red, 2, 1), green, ImageChops.offset(blue, -2, 0))
    image = Image.merge("RGB", shifted)
    for grain, least, seed in ((620, 205, 1), (70, 232, 2), (6, 226, 3)):
        tone = clouds(image.size, grain, seed)
        tone = tone.point([least + v * (255 - least) // 255 for v in range(256)])
        stain = Image.merge("RGB", (tone, tone, tone.point([v * 247 // 255 for v in range(256)])))
        image = ImageChops.multiply(image, stain)
    return image.filter(ImageFilter.GaussianBlur(0.9))
