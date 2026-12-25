"""Letters, reports and photographs, made ready to lie on a table."""

import pypdfium2
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

from explainers.episode import Paper
from explainers.media import download
from explainers.sheets import INK, ITALIC, SERIF, aged

ACROSS = 1800  # pixels
PORTRAIT = (950, 1250)
SHEET = (236, 225, 198)
BED = 0.016  # the share of a scan's width at each edge that is not paper


def printed(paper: Paper) -> Image.Image:
    """A scan is black on pure white, so a letter gets the tone and the stains of old paper."""
    if paper.words:
        return aged(typeset(paper))
    path = download(paper, "paper")
    if path.read_bytes()[:4] == b"%PDF":
        page = pypdfium2.PdfDocument(path)[paper.leaf - 1]
        image: Image.Image = page.render(scale=ACROSS / page.get_width()).to_pil().convert("RGB")
    else:
        with Image.open(path) as file:
            image = file.convert("RGB")
    if paper.crop:
        left, top, right, bottom = paper.crop
        wide, high = image.size
        image = image.crop(
            (round(left * wide), round(top * high), round(right * wide), round(bottom * high))
        )
    if paper.photo:
        return image
    # Pencil and worn ribbons scan as grey on grey, which nobody reads by lamplight.
    grey = ImageOps.autocontrast(image.convert("L"), cutoff=(1, 45))
    # Around the page, an archive's scan shows the black bed of the scanner.
    ImageDraw.Draw(grey).rectangle((0, 0, *grey.size), outline=255, width=round(BED * grey.width))
    ink = grey.convert("RGB")
    return aged(ImageChops.multiply(ink, Image.new("RGB", image.size, SHEET)))


def portrait(paper: Paper) -> Image.Image:
    """A photograph at the shape of a portrait card. What is too tall loses its foot."""
    return ImageOps.fit(printed(paper), PORTRAIT, centering=(0.5, 0.0))


def typeset(paper: Paper) -> Image.Image:
    """An account that only a web page holds, set in our letters under the name of who wrote it."""
    image = Image.new("RGB", (ACROSS, round(ACROSS * 1.414)), SHEET)
    draw = ImageDraw.Draw(image)
    body, name = ImageFont.truetype(SERIF, 66), ImageFont.truetype(ITALIC, 58)
    edge, down = 190, 200

    draw.text((edge, down), paper.source, font=name, fill=INK)
    down += 110
    draw.line([(edge, down), (ACROSS - edge, down)], fill=INK, width=3)
    down += 90
    for paragraph in paper.words:
        for line in wrapped(paragraph, body, ACROSS - 2 * edge):
            draw.text((edge, down), line, font=body, fill=INK)
            down += 96
        down += 64
    if down > image.height:
        raise SystemExit(f"{paper.title!r} has more words than its sheet holds")
    return image


def wrapped(text: str, font: ImageFont.FreeTypeFont, wide: int) -> list[str]:
    lines = [""]
    for word in text.split():
        longer = f"{lines[-1]} {word}".strip()
        if font.getlength(longer) <= wide:
            lines[-1] = longer
        else:
            lines.append(word)
    return lines
