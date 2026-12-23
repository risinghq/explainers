"""Pictures drawn frame by frame: lettering, slow-moving cards and the map."""

import json
import math
from collections.abc import Iterator
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 1920, 1080
ASSETS = Path(__file__).parent.parent / "assets"
FONT = str(ASSETS / "Anton-Regular.ttf")
YELLOW = (245, 190, 40)
BLACK = (10, 10, 10)
COUNTRY = "PER"
CENTRE = (-75.0, -9.3)
WIDE, CLOSE = 48.0, 120.0  # pixels per degree


def lettering(text: str, *, centred: bool = False) -> Image.Image:
    image = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    if not text:
        return image
    draw = ImageDraw.Draw(image)
    size = 300 if centred else 130
    font = ImageFont.truetype(FONT, size)
    while draw.textlength(text, font=font) > WIDTH - 240:
        size -= 6
        font = ImageFont.truetype(FONT, size)
    if centred:
        draw.text((WIDTH / 2, HEIGHT / 2), text, font=font, fill=YELLOW, anchor="mm")
    else:
        x, y = 110, HEIGHT - 90
        draw.text((x + 4, y + 5), text, font=font, fill=(0, 0, 0, 170), anchor="ld")
        draw.text((x, y), text, font=font, fill=YELLOW, anchor="ld")
    return image


def card(text: str, frames: int) -> Iterator[Image.Image]:
    """One line on black that drifts towards the viewer."""
    still = Image.new("RGB", (WIDTH, HEIGHT), BLACK)
    letters = lettering(text, centred=True)
    still.paste(letters, mask=letters)
    for n in range(frames):
        z = 1 / (1 + 0.06 * n / frames)
        shift = (WIDTH * (1 - z) / 2, HEIGHT * (1 - z) / 2)
        yield still.transform(
            still.size,
            Image.Transform.AFFINE,
            (z, 0, shift[0], 0, z, shift[1]),
            Image.Resampling.BICUBIC,
        )


def travel(text: str, place: tuple[float, float] | None, frames: int) -> Iterator[Image.Image]:
    """The country, or a push from the country to a marked place."""
    borders: dict[str, list[list[list[float]]]] = json.loads(
        (ASSETS / "south-america.json").read_text(encoding="utf-8")
    )
    letters = lettering(text)
    for n in range(frames):
        t = n / max(frames - 1, 1)
        if place:
            move = ease(min(t / 0.7, 1))
            centre = (mix(CENTRE[0], place[0], move), mix(CENTRE[1], place[1], move))
            scale = WIDE * (CLOSE / WIDE) ** move
        else:
            centre, scale = CENTRE, WIDE * (1 + 0.05 * t)
        frame = chart(borders, centre, scale, place, pulse=n / 24)
        frame.paste(letters, mask=letters)
        yield frame


def chart(
    borders: dict[str, list[list[list[float]]]],
    centre: tuple[float, float],
    scale: float,
    place: tuple[float, float] | None,
    pulse: float,
) -> Image.Image:
    big = Image.new("RGB", (WIDTH * 2, HEIGHT * 2), BLACK)
    draw = ImageDraw.Draw(big)

    def at(point: tuple[float, float]) -> tuple[float, float]:
        x = WIDTH + (point[0] - centre[0]) * scale * 2
        y = HEIGHT - (point[1] - centre[1]) * scale * 2
        return x, y

    for code in sorted(borders, key=lambda c: c == COUNTRY):
        for ring in borders[code]:
            line = [at((p[0], p[1])) for p in ring]
            if code == COUNTRY:
                draw.polygon(line, fill=(58, 47, 18))
                draw.line(line, fill=YELLOW, width=6, joint="curve")
            else:
                draw.polygon(line, fill=(26, 26, 26))
                draw.line(line, fill=(44, 44, 44), width=3)
    if place:
        x, y = at(place)
        ring_size = 30 + 90 * (pulse % 1)
        fade = 1 - pulse % 1
        colour = tuple(round(mix(b, c, fade)) for b, c in zip((58, 47, 18), YELLOW, strict=True))
        draw.ellipse(
            (x - ring_size, y - ring_size, x + ring_size, y + ring_size), outline=colour, width=6
        )
        draw.ellipse((x - 24, y - 24, x + 24, y + 24), fill=YELLOW)
    return big.resize((WIDTH, HEIGHT), Image.Resampling.BOX)


def mix(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def ease(t: float) -> float:
    return (1 - math.cos(math.pi * t)) / 2
