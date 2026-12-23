"""Letters, reports and photographs, made ready to lie on a table."""

import pypdfium2
from PIL import Image, ImageChops, ImageOps

from explainers.episode import Paper
from explainers.media import download
from explainers.sheets import aged

ACROSS = 1800  # pixels
SHEET = (236, 225, 198)


def printed(paper: Paper) -> Image.Image:
    """A scan is black on pure white, so a letter gets the tone and the stains of old paper."""
    path = download(paper, "paper")
    if path.read_bytes()[:4] == b"%PDF":
        page = pypdfium2.PdfDocument(path)[paper.leaf - 1]
        image: Image.Image = page.render(scale=ACROSS / page.get_width()).to_pil().convert("RGB")
    else:
        with Image.open(path) as file:
            image = file.convert("RGB")
    if paper.photo:
        return image
    # Pencil and worn ribbons scan as grey on grey, which nobody reads by lamplight.
    ink = ImageOps.autocontrast(image.convert("L"), cutoff=(1, 45)).convert("RGB")
    return aged(ImageChops.multiply(ink, Image.new("RGB", image.size, SHEET)))
