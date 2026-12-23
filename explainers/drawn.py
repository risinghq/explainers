"""What is drawn flat for the television: film titles and cards."""

import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

WIDTH, HEIGHT = 640, 480
ASSETS = Path(__file__).parent.parent / "assets"
FONT = str(ASSETS / "Anton-Regular.ttf")
PLAIN = str(ASSETS / "Barlow-SemiBold.ttf")
CREAM = (238, 226, 190)
GROUND = (22, 26, 34)


def title(text: str, subtitle: str = "", top: bool = False) -> Image.Image:
    """Letters shot through a camera: soft, uneven and eaten at the edges."""
    image = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    if text or subtitle:
        name, words = (Image.new("L", (WIDTH, HEIGHT), 0) for _ in range(2))
        at, anchor = ((52, 40), "lt") if top else ((52, HEIGHT - 42), "ld")
        font = ImageFont.truetype(FONT, 46)
        ImageDraw.Draw(name).text(at, text, font=font, fill=255, anchor=anchor)
        # A subtitle is read in a second, so its letters are whole.
        ImageDraw.Draw(words).multiline_text(
            (WIDTH / 2, HEIGHT - 36), subtitle, font=ImageFont.truetype(PLAIN, 37), fill=255,
            anchor="md", align="center", spacing=6,
        )  # fmt: skip
        mask = ImageChops.lighter(name, words)
        shade = mask.filter(ImageFilter.GaussianBlur(9)).point(lambda v: min(v * 2.6, 235))
        image.paste((8, 8, 10, 255), mask=shade)
        image.paste((*CREAM, 255), mask=ImageChops.lighter(worn(name, len(text)), words))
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
