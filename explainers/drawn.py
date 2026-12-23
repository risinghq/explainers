"""Graphics as an old broadcast computer would draw them: few pixels, hard edges."""

import json
import math
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 640, 480
COARSE = 2  # screen pixels to one drawn pixel
ASSETS = Path(__file__).parent.parent / "assets"
FONT = str(ASSETS / "Anton-Regular.ttf")
YELLOW = (250, 196, 40)
GROUND = (12, 20, 48)
LAND = (34, 52, 92)
COUNTRY = "PER"
CLOSE = 60.0


@dataclass(frozen=True)
class View:
    centre: tuple[float, float]
    scale: float  # pixels to a degree


# Peru sits right of the middle, clear of the label.
COUNTRY_VIEW = View((-79.0, -9.0), 21.0)

Borders = dict[str, list[list[list[float]]]]


def lettering(text: str) -> Image.Image:
    """A label in the lower left, inside the part of the picture a tube shows."""
    image = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    if text:
        draw = ImageDraw.Draw(image)
        font = ImageFont.truetype(FONT, 58)
        left, top, right, bottom = draw.textbbox((52, HEIGHT - 72), text, font=font, anchor="ld")
        draw.rectangle((left - 12, top - 10, right + 12, bottom + 10), fill=GROUND)
        draw.text((52, HEIGHT - 72), text, font=font, fill=YELLOW, anchor="ld")
    return image


def card(text: str, frames: int) -> Iterator[Image.Image]:
    image = Image.new("RGB", (WIDTH, HEIGHT), GROUND)
    draw = ImageDraw.Draw(image)
    size = 200
    font = ImageFont.truetype(FONT, size)
    while draw.multiline_textbbox((0, 0), text, font=font)[2] > WIDTH - 110:
        size -= 4
        font = ImageFont.truetype(FONT, size)
    middle = (WIDTH / 2, HEIGHT / 2)
    draw.multiline_text(middle, text, font=font, fill=YELLOW, anchor="mm", align="center")
    for _ in range(frames):
        yield image


def travel(text: str, start: View, end: View, frames: int) -> Iterator[Image.Image]:
    """Move the map from one view to the next. It starts where the last map stopped."""
    borders: Borders = json.loads((ASSETS / "south-america.json").read_text(encoding="utf-8"))
    letters = lettering(text)
    marked = end.centre if end != COUNTRY_VIEW else None
    for n in range(frames):
        # The machine redraws every third frame.
        t = ease(min(n // 3 * 3 / (frames * 0.6), 1))
        view = View(
            (mix(start.centre[0], end.centre[0], t), mix(start.centre[1], end.centre[1], t)),
            start.scale * (end.scale / start.scale) ** t,
        )
        image = chart(borders, view, marked, blink=n % 12 < 7)
        image.paste(letters, mask=letters)
        yield image


def chart(
    borders: Borders, view: View, marked: tuple[float, float] | None, *, blink: bool
) -> Image.Image:
    width, height = WIDTH // COARSE, HEIGHT // COARSE
    image = Image.new("RGB", (width, height), GROUND)
    draw = ImageDraw.Draw(image)
    scale = view.scale / COARSE

    def at(x: float, y: float) -> tuple[float, float]:
        return width / 2 + (x - view.centre[0]) * scale, height / 2 - (y - view.centre[1]) * scale

    for code in sorted(borders, key=lambda c: c == COUNTRY):
        for ring in borders[code]:
            line = [at(p[0], p[1]) for p in ring]
            if code == COUNTRY:
                draw.polygon(line, fill=(128, 48, 30))
                draw.line(line, fill=YELLOW, width=2)
            else:
                draw.polygon(line, fill=LAND, outline=(60, 84, 130))
    if marked and blink:
        x, y = at(*marked)
        draw.rectangle((x - 4, y - 4, x + 4, y + 4), fill=(255, 60, 40), outline=(255, 255, 255))
    return image.resize((WIDTH, HEIGHT), Image.Resampling.NEAREST)


def mix(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def ease(t: float) -> float:
    return (1 - math.cos(math.pi * t)) / 2
