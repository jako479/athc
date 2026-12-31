"""Texts with a black edge, to stand out on any background.

For the plain text style and the notices, which have Windows' own fonts.
"""

from dataclasses import dataclass
from functools import lru_cache
from math import ceil

from PIL import Image, ImageDraw, ImageFont

from athc.scorebug.bars import FONTS

# The files of Segoe UI Semibold, Segoe UI Bold and Arial.
SEMIBOLD, BOLD, ARIAL = "seguisb.ttf", "segoeuib.ttf", "arial.ttf"
EDGE_COLOR = "#000000"


@dataclass(frozen=True)
class Letters:
    """One text, with the middle of its left end at x, y in the picture's pixels."""

    text: str
    x: int
    y: int
    color: str
    font: str
    # The font's size in pixels.
    size: int
    # How thick its black edge is; none at 0.
    edge: int


# Every size of the video needs other fonts.
@lru_cache(maxsize=128)
def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONTS / name, size)


def measure(font: str, size: int, text: str) -> int:
    """Return how many pixels wide a text is, to where the next one could start."""
    return ceil(_font(font, size).getlength(text))


def find_line_height(font: str, size: int) -> int:
    """Return how many pixels high a line of this font is, whatever its letters."""
    return sum(_font(font, size).getmetrics())


def write(picture: Image.Image, letters: Letters) -> None:
    """Draw the text with its edge: eight black copies around it, then the text
    itself."""
    draw, font = ImageDraw.Draw(picture), _font(letters.font, letters.size)
    around = [
        (right * letters.edge, down * letters.edge, EDGE_COLOR)
        for right in (-1, 0, 1)
        for down in (-1, 0, 1)
        if (right or down) and letters.edge
    ]
    for right, down, color in [*around, (0, 0, letters.color)]:
        place = letters.x + right, letters.y + down
        draw.text(place, letters.text, font=font, fill=color, anchor="lm")
