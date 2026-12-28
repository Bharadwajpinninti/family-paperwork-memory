"""Turns a photo or PDF into text. Everything runs on this computer."""

from pathlib import Path

import numpy as np
import pypdfium2 as pdfium
import pytesseract
from PIL import Image, ImageFilter, ImageOps

IMAGE_TYPES = {".png", ".jpg", ".jpeg"}
ALLOWED_TYPES = IMAGE_TYPES | {".pdf"}
MAX_PDF_PAGES = 5
MIN_TEXT_LENGTH = 40  # fewer letters than this means the PDF is only a picture

# A damaged or hostile file could claim to be enormous. Refuse it.
Image.MAX_IMAGE_PIXELS = 60_000_000

# Homebrew's folder is missing from PATH when the app is opened from Finder.
if Path("/opt/homebrew/bin/tesseract").exists():
    pytesseract.pytesseract.tesseract_cmd = "/opt/homebrew/bin/tesseract"


def page_scale(page, wanted: float) -> float:
    """Shrink very large PDF pages, so that one file can't fill the memory."""
    return min(wanted, 5000 / max(page.get_size()))


def load_pages(path: Path) -> list[Image.Image]:
    """Return each page of the file as a picture."""
    if path.suffix.lower() in IMAGE_TYPES:
        with Image.open(path) as image:
            # Phones store rotation as a note in the file. Apply it.
            return [ImageOps.exif_transpose(image).convert("RGB")]
    with pdfium.PdfDocument(path) as pdf:
        count = min(len(pdf), MAX_PDF_PAGES)
        pages = [pdf[i] for i in range(count)]
        return [page.render(scale=page_scale(page, 300 / 72)).to_pil().convert("RGB")
                for page in pages]


def straighten(grey: Image.Image) -> Image.Image:
    """Turn a slightly tilted photo so that the lines of text are level.

    When text is level, rows of pixels are either mostly ink or mostly empty, so
    neighbouring rows differ the most. We try small angles and keep the best.
    """
    small = grey.resize((600, max(1, round(grey.height * 600 / grey.width))))
    ink = ImageOps.invert(small)

    def levelness(angle: float) -> float:
        rows = np.asarray(ink.rotate(angle, fillcolor=0), dtype=float).sum(axis=1)
        return float((np.diff(rows) ** 2).sum())

    best = max((step / 2 for step in range(-10, 11)), key=levelness)
    return grey if best == 0 else grey.rotate(
        best, expand=True, fillcolor=255, resample=Image.Resampling.BICUBIC)


def clean_image(image: Image.Image) -> Image.Image:
    """Make a photo easier to read: large enough, no shadows, level, less noise."""
    grey = ImageOps.grayscale(image)
    if grey.width < 1800:
        grey = grey.resize((1800, round(grey.height * 1800 / grey.width)),
                           Image.Resampling.LANCZOS)
    # Estimate the paper's brightness everywhere (letters are thin, so they vanish
    # when shrunk and blurred), then divide by it. Shadows disappear.
    small = (max(1, grey.width // 8), max(1, grey.height // 8))
    paper = grey.resize(small).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(8))
    light = np.asarray(paper.resize(grey.size), dtype=float)
    flat = np.asarray(grey, dtype=float) / np.maximum(light, 1) * 255
    even = ImageOps.autocontrast(Image.fromarray(flat.clip(0, 255).astype("uint8")), cutoff=1)
    return straighten(even.filter(ImageFilter.MedianFilter(3)))


def ocr_image(image: Image.Image, clean: bool = True) -> str:
    # psm 6 reads the page as one block, so a label on the left stays on the same
    # line as its value on the right.
    return pytesseract.image_to_string(
        clean_image(image) if clean else image, lang="eng", config="--psm 6"
    )


def read_text(path: Path) -> str:
    """Return the words in a photo or PDF."""
    suffix = path.suffix.lower()
    if suffix not in ALLOWED_TYPES:
        raise ValueError(f"Unsupported file type: {suffix or 'none'}")
    if suffix == ".pdf":
        # Many e-bills already contain real text, which is better than OCR.
        with pdfium.PdfDocument(path) as pdf:
            count = min(len(pdf), MAX_PDF_PAGES)
            text = "\n".join(pdf[i].get_textpage().get_text_range() for i in range(count))
        if len(text.strip()) >= MIN_TEXT_LENGTH:
            return text.replace("\r\n", "\n")
    return "\n".join(ocr_image(page) for page in load_pages(path))
