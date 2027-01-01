"""Read known words by template matching: put each together from the game's own letters,
and see which one is most like the picture.

The templates are the pictures of the letters, in the game's own pixels: 640 x 480 for
the whole game.
"""

from collections.abc import Sequence
from enum import StrEnum
from functools import cache
from importlib.resources import files

import cv2
import numpy as np

from athc.scorebug.picture import Image

# Every word is tried nearly sharp and in two degrees of blur, for small players and bad
# streams.
BLURS = (0.5, 1.2, 2.0)
# Empty rows above and under a word that is laid out.
ROOM = 2


class Font(StrEnum):
    """The game's fonts, by where it uses them."""

    BOX = "box"  # the coin toss
    SCOREBOARD = "scoreboard"
    CITY = "city"  # the stadium screen's small words
    NICKNAME = "nickname"  # and its big ones


@cache
def _load_templates() -> dict[str, np.ndarray]:
    """Return each font's letters and their widths, by the names in the file."""
    path = files("athc.scorebug").joinpath("data", "templates.npz")
    with path.open("rb") as file, np.load(file, allow_pickle=False) as templates:
        return dict(templates)


@cache
def _load_letter(font: Font, letter: str) -> Image:
    """Return a letter's picture, from 0 for empty to 1."""
    picture = _load_templates()[f"{font} {ord(letter)}"].astype(np.float32)
    # The space has nothing in it.
    return picture / max(picture.max(), 1)


def _get_width(font: Font, letter: str) -> float:
    """Return how far the next letter is from this one; NaN if it has no template."""
    widths = _load_templates()[f"{font} widths"]
    return float(widths[ord(letter)]) if ord(letter) < len(widths) else np.nan


def has_templates(font: Font, text: str) -> bool:
    """Tell whether a font has every letter of a text."""
    return not np.isnan(measure(font, text))


def measure(font: Font, text: str) -> float:
    """Return how wide the game writes a text, in its own pixels."""
    return sum(_get_width(font, letter) for letter in text)


def assemble(font: Font, text: str, spacing: int = 0) -> Image:
    """Put a text together from its letters, without empty columns at its ends.

    The letters are this many pixels further apart than they are wide.
    """
    letters = [_load_letter(font, letter) for letter in text]
    height = max(letter.shape[0] for letter in letters)
    widest = max(letter.shape[1] for letter in letters)
    length = round(measure(font, text) + spacing * len(text)) + widest
    word = np.zeros((height, length), np.float32)
    start = 0.0
    for letter, picture in zip(text, letters, strict=True):
        x = round(start)
        part = word[: picture.shape[0], x : x + picture.shape[1]]
        # A letter can reach into the one before it, and must not darken it.
        np.maximum(part, picture, out=part)
        start += _get_width(font, letter) + spacing
    lit = np.flatnonzero(word.any(axis=0))
    return word[:, lit[0] : lit[-1] + 1]


def lay_out(word: Image, width: int, left: int | None = None) -> tuple[Image, ...]:
    """Return a word on an empty picture of this width, once for each of BLURS.

    It starts at this column, or is centered. What does not fit on the right is cut off.
    The empty room beside it counts too: it tells Tampa from Tampa Bay.
    """
    start = max((width - word.shape[1]) // 2, 0) if left is None else left
    page = np.zeros((word.shape[0] + 2 * ROOM, width), np.float32)
    shown = word[:, : width - start]
    page[ROOM : ROOM + shown.shape[0], start : start + shown.shape[1]] = shown
    return tuple(cv2.GaussianBlur(page, (0, 0), blur) for blur in BLURS)


@cache
def _make_noise(shape: tuple[int, int]) -> Image:
    """Return noise of one shade of gray, always the same for a size."""
    return np.random.default_rng(0).normal(0, 1, shape).astype(np.float32)


def likeness(area: Image, templates: Sequence[Image]) -> float:
    """Return how alike an area and the best of these templates are, from -1 to 1.

    Each may lie anywhere in the area. One that is larger than the area counts as -1.
    """
    # An even area would match anything by chance.
    noisy = area.astype(np.float32) + _make_noise((area.shape[0], area.shape[1]))
    return max(
        float(cv2.matchTemplate(noisy, template, cv2.TM_CCOEFF_NORMED).max())
        if template.shape[0] <= area.shape[0] and template.shape[1] <= area.shape[1]
        else -1.0
        for template in templates
    )
