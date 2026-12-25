"""What is printed on paper before a set lights it: the maps and the fever chart."""

import json
import math
from collections.abc import Callable
from dataclasses import dataclass

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from explainers.drawn import ASSETS, clouds

SERIF, ITALIC = str(ASSETS / "OldStandard-Regular.ttf"), str(ASSETS / "OldStandard-Italic.ttf")
INK, PAPER, SEA = (58, 40, 28), (222, 202, 160), (186, 190, 168)
SHADED, FAINT, WATER = (214, 150, 104), (150, 132, 104), (96, 122, 124)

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
        ("Tumbes", (-80.45, -3.57), "right"),
        ("Tingo María", (-75.99, -9.30), "right"),
        ("Chanchamayo", (-75.32, -11.05), "right"),
        ("Pucallpa", (-74.55, -8.38), "left"),
        ("Yurimaguas", (-76.11, -5.90), "right"),
        ("Moyobamba", (-76.97, -6.03), "left"),
        ("Tarapoto", (-76.36, -6.49), "right"),
        ("Trujillo", (-79.03, -8.11), "right"),
        ("Paita", (-81.11, -5.09), "left"),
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
        ("JAMAICA", (-77.3, 16.6), 34),
        ("HAITÍ", (-74.4, 22.0), 34),
        ("REP. DOMINICANA", (-64.6, 20.8), 34),
        ("PUERTO RICO", (-66.0, 16.8), 34),
        ("MARTINICA", (-56.0, 14.7), 34),
        ("TRINIDAD", (-56.6, 10.8), 34),
        ("HONDURAS", (-78.6, 14.6), 34),
        ("EL SALVADOR", (-93.8, 11.8), 34),
        ("PANAMÁ", (-80.6, 6.0), 34),
    ),
    seas=(("Océano\nPacífico", (-104.0, -12.0)), ("Océano\nAtlántico", (-48.0, 26.0))),
)
# Where a pin goes on the maps.
PLACES = {
    "Iquitos": (-73.25, -3.75),
    "Pucallpa": (-74.55, -8.38),
    "Yurimaguas": (-76.11, -5.90),
    "Moyobamba": (-76.97, -6.03),
    "Tarapoto": (-76.36, -6.49),
    "Lima": (-77.03, -12.05),
    "Trujillo": (-79.03, -8.11),
    "La Habana": (-82.37, 23.13),
    "Puerto Rico": (-66.4, 18.2),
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
RIVERS: dict[str, list[list[list[float]]]] = json.loads(
    (ASSETS / "rivers.json").read_text(encoding="utf-8")
)


def course(river: str, start: tuple[float, float], end: tuple[float, float]) -> list[list[float]]:
    """The river between the points of its course nearest to two places."""
    line = RIVERS[river][0]
    a, b = (min(range(len(line)), key=lambda k: math.dist(line[k], p)) for p in (start, end))
    return line[a : b + 1] if a <= b else line[b : a + 1][::-1]


def ring(east: float, north: float, wide: float, tall: float) -> list[list[float]]:
    """A loop by hand around a place: it does not close where it began."""
    turns = [math.tau * (k / 40 * 1.06 + 0.2) for k in range(41)]
    return [
        [east + (wide + 0.012 * k * wide / 4) * math.cos(a), north + tall * math.sin(a)]
        for k, a in enumerate(turns)
    ]


IQUITOS, PUCALLPA, BELEM = PLACES["Iquitos"], PLACES["Pucallpa"], PLACES["Brasil"]
DOWN = course("Amazonas", IQUITOS, (-52.71, -1.58))
# A boat to Belém passes behind the island of Marajó.
TO_BELEM = [*DOWN, [-51.6, -1.45], [-50.6, -1.75], [-49.4, -1.75], list(BELEM)]
# What a pencil draws on a map, in the direction it draws it.
ROUTES = {
    "a-belem": TO_BELEM,
    "a-iquitos": TO_BELEM[::-1],
    "amazonas-peru": [p for p in DOWN if p[0] < -66.3],
    "ucayali": [
        *course("Ucayali", PUCALLPA, (-73.49, -4.44)),
        *course("Amazonas", (-73.49, -4.44), IQUITOS),
    ],
    "carretera": [
        [-75.99, -9.30], [-76.2, -10.0], [-76.25, -10.7], [-76.4, -11.5], list(PLACES["Lima"]),
    ],
    "avion": [
        list(IQUITOS), [-74.5, -5.6], [-75.6, -7.7], [-76.5, -9.9], list(PLACES["Lima"]),
    ],
    "muestras": [
        list(PLACES["Moyobamba"]), [-77.5, -7.6], [-77.7, -9.6], list(PLACES["Lima"]),
    ],
    "helicoptero": [
        list(PLACES["Tarapoto"]), [-76.55, -6.18], [-76.78, -6.02], list(PLACES["Moyobamba"]),
    ],
    "caribe-belem": [
        [-61.2, 11.2], [-58.2, 9.2], [-54.4, 7.4], [-50.8, 5.2], [-48.2, 2.0], [-47.6, 0.2],
        list(BELEM),
    ],
    "frontera": [
        [-117.1, 32.5], [-114.8, 32.5], [-111.1, 31.3], [-108.2, 31.3], [-108.2, 31.8],
        [-106.5, 31.8], [-104.9, 30.6], [-103.2, 29.0], [-102.4, 29.8], [-101.4, 29.8],
        [-100.3, 28.3], [-99.5, 27.5], [-99.1, 26.4], [-97.2, 25.9],
    ],
    "jamaica": ring(-77.3, 18.1, 1.7, 0.9),
    "haiti": ring(-72.9, 18.9, 1.5, 1.4),
    "dominicana": ring(-70.1, 18.8, 1.8, 1.4),
    "martinica": ring(-61.0, 14.65, 0.8, 0.9),
}  # fmt: skip
CHART = Sheet(-0.9, 7.7, 35.0, 41.6)
WEEKS = Sheet(-0.6, 12.6, -1.4, 7.4)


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
    for branches in RIVERS.values():
        for river in branches:
            draw.line([at(p[0], p[1]) for p in river], fill=WATER, width=area.degree // 22,
                      joint="curve")  # fmt: skip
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


def week_form() -> Image.Image:
    """An empty form with a column for each week. The set makes a mark on it for each patient."""
    size = (3300, 2200)
    at = scaled(WEEKS, size)
    small = ImageFont.truetype(SERIF, 66)
    image = Image.new("RGB", size, (228, 216, 184))
    draw = ImageDraw.Draw(image)

    for k in range(13):
        rule(draw, at(k, 0), at(k, 5.7), whole=k in (0, 12))
    for k in range(11):
        rule(draw, at(0, 0.57 * k), at(12, 0.57 * k), whole=k in (0, 10))
    # The Sundays from 25 March to 10 June 1990.
    months = ("mar", "abr", "abr", "abr", "abr", "abr", "may", "may", "may", "may", "jun", "jun")
    days = (25, 1, 8, 15, 22, 29, 6, 13, 20, 27, 3, 10)
    for k, (day, month) in enumerate(zip(days, months, strict=True)):
        draw.text(at(k + 0.5, -0.28), f"{day} {month}", font=small, fill=INK, anchor="mm")

    heading = ImageFont.truetype(SERIF, 120)
    draw.text(at(6, 6.75), "PACIENTES POR SEMANA", font=heading, fill=INK, anchor="mm")
    note = ImageFont.truetype(ITALIC, 76)
    draw.text(at(6, 6.12), "Iquitos, 1990. Cada marca es un paciente",
              font=note, fill=INK, anchor="mm")  # fmt: skip
    draw.text(at(6, -0.85), "Semana que empieza el", font=note, fill=INK, anchor="mm")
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
