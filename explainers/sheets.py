"""What is printed on paper before a set lights it: the maps and the fever chart."""

import json
from collections.abc import Callable
from dataclasses import dataclass

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from explainers.drawn import ASSETS, clouds

SERIF, ITALIC = str(ASSETS / "OldStandard-Regular.ttf"), str(ASSETS / "OldStandard-Italic.ttf")
INK, PAPER, SEA = (58, 40, 28), (222, 202, 160), (186, 190, 168)
SHADED, FAINT = (214, 150, 104), (150, 132, 104)

Project = Callable[[float, float], tuple[float, float]]


@dataclass(frozen=True)
class Sheet:
    """What a sheet shows from edge to edge: degrees of the Earth, or days and temperatures."""

    west: float
    east: float
    south: float
    north: float

    def spot(self, place: tuple[float, float]) -> tuple[float, float]:
        """Where a place falls on the sheet, as shares right and down."""
        right = (place[0] - self.west) / (self.east - self.west)
        return right, (self.north - place[1]) / (self.north - self.south)


@dataclass(frozen=True)
class Map(Sheet):
    degree: int  # pixels
    borders: str
    step: int  # degrees between the lines of the grid
    shaded: tuple[str, ...]
    names: tuple[tuple[str, tuple[float, float], int], ...]
    seas: tuple[tuple[str, tuple[float, float]], ...]
    # Each town's name goes on the side where it stays inside the country.
    towns: tuple[tuple[str, tuple[float, float], str], ...] = ()


PERU = Map(
    *(-84.0, -66.0, -20.5, 2.5),
    degree=150,
    borders="south-america",
    step=5,
    shaded=("PER",),
    names=(
        ("PERÚ", (-75.3, -10.4), 190),
        ("ECUADOR", (-78.5, -1.3), 62),
        ("COLOMBIA", (-72.6, 0.9), 78),
        ("BRASIL", (-68.8, -6.6), 100),
        ("BOLIVIA", (-67.6, -14.4), 62),
        ("CHILE", (-69.3, -19.6), 50),
    ),
    seas=(("Océano\nPacífico", (-81.3, -9.6)),),
    towns=(
        ("Piura", (-80.63, -5.19), "right"),
        ("Iquitos", (-73.25, -3.75), "right"),
        ("Lima", (-77.03, -12.05), "right"),
        ("Pucallpa", (-74.55, -8.38), "left"),
    ),
)
AMERICAS = Map(
    *(-120.0, -32.0, -58.0, 50.0),
    degree=40,
    borders="americas",
    step=10,
    shaded=(),
    names=(
        ("ESTADOS UNIDOS", (-98.5, 40.0), 118),
        ("MÉXICO", (-103.0, 25.6), 70),
        ("BRASIL", (-52.5, -10.5), 130),
        ("PERÚ", (-75.0, -11.4), 50),
        ("COLOMBIA", (-73.0, 3.6), 40),
        ("VENEZUELA", (-65.6, 7.2), 36),
        ("BOLIVIA", (-64.6, -18.2), 44),
        ("ARGENTINA", (-65.3, -35.0), 62),
        ("CUBA", (-78.3, 23.9), 34),
        ("JAMAICA", (-77.3, 16.7), 26),
        ("HAITÍ", (-74.4, 21.9), 26),
        ("REP. DOMINICANA", (-65.2, 20.7), 26),
        ("PUERTO RICO", (-65.3, 16.9), 26),
        ("MARTINICA", (-57.0, 14.7), 26),
        ("TRINIDAD", (-57.4, 10.8), 26),
        ("HONDURAS", (-82.4, 18.5), 26),
        ("EL SALVADOR", (-92.8, 12.0), 26),
        ("PANAMÁ", (-80.6, 6.2), 26),
    ),
    seas=(("Océano\nPacífico", (-104.0, -12.0)), ("Océano\nAtlántico", (-48.0, 26.0))),
)
# Where each country's pin goes on the map of the Americas.
PLACES = {
    "Belice": (-88.7, 17.3),
    "Bolivia": (-64.8, -14.6),
    "Brasil": (-48.5, -1.45),  # Belém, where the mosquito was found again
    "Chile": (-70.9, -31.0),
    "Costa Rica": (-84.1, 9.9),
    "Ecuador": (-78.6, -1.2),
    "El Salvador": (-88.9, 13.6),
    "Guatemala": (-91.0, 15.4),
    "Guayana Francesa": (-53.0, 3.9),
    "Honduras": (-86.4, 15.0),
    "Nicaragua": (-85.2, 12.6),
    "México": (-99.6, 20.6),
    "Panamá": (-80.6, 8.4),
    "Paraguay": (-58.2, -23.2),
    "Perú": (-75.2, -7.4),
    "Uruguay": (-56.0, -32.8),
}
CHART = Sheet(-0.9, 7.7, 35.0, 41.6)


def printed_map(area: Map) -> Image.Image:
    size = (
        round((area.east - area.west) * area.degree),
        round((area.north - area.south) * area.degree),
    )
    borders = json.loads((ASSETS / f"{area.borders}.json").read_text(encoding="utf-8"))
    at = scaled(area, size)
    image = Image.new("RGB", size, SEA)
    draw = ImageDraw.Draw(image)
    rings = [(c, [at(p[0], p[1]) for p in r]) for c in borders for r in borders[c]]
    rings.sort(key=lambda r: r[0] in area.shaded)
    # Pale bands of shallow water follow the coast.
    for width, tone in ((150, (194, 196, 172)), (90, (203, 202, 176)), (40, (212, 208, 178))):
        for _, ring in rings:
            draw.line([*ring, ring[0]], fill=tone, width=width, joint="curve")
    for code, ring in rings:
        draw.polygon(ring, fill=SHADED if code in area.shaded else PAPER)
    for code, ring in rings:
        width = 9 if code in area.shaded else 5
        draw.line([*ring, ring[0]], fill=INK, width=width, joint="curve")
    graticule(draw, area, size)
    for name, (x, y), points in area.names:
        font = ImageFont.truetype(SERIF, points)
        draw.text(at(x, y), " ".join(name), font=font, fill=INK, anchor="mm")
    for sea, (x, y) in area.seas:
        draw.multiline_text(at(x, y), sea, font=ImageFont.truetype(ITALIC, 96),
                            fill=(84, 96, 92), anchor="mm", align="center")  # fmt: skip
    for town, (x, y), side in area.towns:
        cx, cy = at(x, y)
        draw.ellipse((cx - 11, cy - 11, cx + 11, cy + 11), fill=PAPER, outline=INK, width=5)
        edge, anchor = (cx + 24, "lm") if side == "right" else (cx - 24, "rm")
        draw.text((edge, cy), town, font=ImageFont.truetype(SERIF, 58), fill=INK, anchor=anchor)
    return aged(image)


def fever_chart() -> Image.Image:
    """An empty hospital form. The set draws the patient's line on it."""
    size = (3000, 2200)
    at = scaled(CHART, size)
    figures, small = ImageFont.truetype(SERIF, 92), ImageFont.truetype(ITALIC, 84)
    image = Image.new("RGB", size, (228, 216, 184))
    draw = ImageDraw.Draw(image)
    for k in range(21):
        rule(draw, at(0, 36 + k / 5), at(7, 36 + k / 5), whole=k % 5 == 0)
    for k in range(29):
        rule(draw, at(k / 4, 36), at(k / 4, 40), whole=k % 4 == 0)
    for degrees in range(36, 41):
        draw.text(at(-0.12, degrees), f"{degrees}°", font=figures, fill=INK, anchor="rm")
    for day in range(1, 8):
        draw.text(at(day - 0.5, 35.75), str(day), font=figures, fill=INK, anchor="mm")
    heading = ImageFont.truetype(SERIF, 140)
    draw.text(at(3.5, 41.0), "HOJA DE TEMPERATURA", font=heading, fill=INK, anchor="mm")
    draw.text(at(0, 40.35), "Paciente: ejemplo", font=small, fill=INK, anchor="lm")
    draw.text(at(3.5, 35.35), "Días de enfermedad", font=small, fill=INK, anchor="mm")
    framed(draw, size)
    return aged(image)


def scaled(sheet: Sheet, size: tuple[int, int]) -> Project:
    def at(x: float, y: float) -> tuple[float, float]:
        right, down = sheet.spot((x, y))
        return right * size[0], down * size[1]

    return at


def graticule(draw: ImageDraw.ImageDraw, area: Map, size: tuple[int, int]) -> None:
    figures, at, step = ImageFont.truetype(SERIF, 44), scaled(area, size), area.step
    for x in range(int(area.west // step + 1) * step, int(area.east), step):
        rule(draw, at(x, area.north), at(x, area.south))
        draw.text((at(x, 0)[0] + 10, 84), f"{-x}°", font=figures, fill=INK, anchor="lm")
    for y in range(int(area.south // step + 1) * step, int(area.north), step):
        rule(draw, at(area.west, y), at(area.east, y))
        draw.text((66, at(0, y)[1] - 28), f"{abs(y)}°", font=figures, fill=INK, anchor="lm")
    framed(draw, size)


def rule(
    draw: ImageDraw.ImageDraw,
    start: tuple[float, float],
    end: tuple[float, float],
    *,
    whole: bool = False,
) -> None:
    draw.line([start, end], fill=INK if whole else FAINT, width=5 if whole else 2)


def framed(draw: ImageDraw.ImageDraw, size: tuple[int, int]) -> None:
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
