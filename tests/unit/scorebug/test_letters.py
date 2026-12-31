"""Texts with a black edge, as the plain text style and the notices have them."""

import dataclasses

import numpy as np
import pytest
from PIL import Image

from athc.scorebug.letters import (
    ARIAL,
    BOLD,
    EDGE_COLOR,
    SEMIBOLD,
    Letters,
    find_line_height,
    measure,
    write,
)

WHITE = "#ffffff"


def draw(letters: Letters, width: int = 300, height: int = 60) -> np.ndarray:
    """Return a picture with this text alone: red, green, blue and alpha."""
    picture = Image.new("RGBA", (width, height))
    write(picture, letters)
    return np.asarray(picture)


def ink(picture: np.ndarray) -> tuple[int, int, int, int]:
    """Return the first and the last column and row with anything in them."""
    rows, columns = np.nonzero(picture[..., 3])
    return int(columns.min()), int(columns.max()), int(rows.min()), int(rows.max())


def test_the_fonts_are_windows_own_files():
    assert (SEMIBOLD, BOLD, ARIAL) == ("seguisb.ttf", "segoeuib.ttf", "arial.ttf")
    assert EDGE_COLOR == "#000000"
    # Bold is wider than semibold, at the same size.
    assert measure(BOLD, 40, "Denver") > measure(SEMIBOLD, 40, "Denver")


def test_see_through_where_nothing_is_written():
    picture = draw(Letters("Denver", 20, 30, "#f0f0f0", SEMIBOLD, 24, 2))
    alpha = picture[..., 3]
    left, right, top, bottom = ink(picture)
    assert (left, top) > (10, 5)
    assert right < 150
    assert bottom < 55
    # Solid where it is written, in its color and that of its edge.
    solid = {tuple(int(part) for part in each[:3]) for each in picture[alpha == 255]}
    assert {(240, 240, 240), (0, 0, 0)} <= solid
    # And gray in between, where a letter ends in the middle of a pixel.
    assert all(red == green == blue for red, green, blue in solid)


def test_the_edge_is_black_on_every_side():
    letters = Letters("H", 30, 30, WHITE, ARIAL, 40, 3)
    plain = draw(dataclasses.replace(letters, edge=0), 100)
    left, right, top, bottom = ink(plain)
    # No black at all without an edge.
    assert plain[plain[..., 3] == 255][:, :3].min() == 255
    edged = draw(letters, 100)
    # Three pixels further on each side.
    assert ink(edged) == (left - 3, right + 3, top - 3, bottom + 3)
    around = edged.copy()
    around[top : bottom + 1, left : right + 1] = 0
    assert around[..., 3].max() == 255
    assert around[..., :3].max() == 0
    # The letter itself lies on top, in its own color.
    middle = (top + bottom) // 2
    assert tuple(edged[middle, left + 2]) == (255, 255, 255, 255)
    assert tuple(edged[middle, left - 2]) == (0, 0, 0, 255)


@pytest.mark.parametrize(
    ("font", "size", "text"),
    [
        (SEMIBOLD, 20, "San Francisco"),
        (BOLD, 25, "28"),
        (SEMIBOLD, 17, "Q4  12:34    1st & 10"),
        (ARIAL, 21, "Hidden during gameplay"),
    ],
)
def test_a_text_is_as_wide_as_measured(font, size, text):
    wide = measure(font, size, text)
    picture = draw(Letters(text, 10, 30, WHITE, font, size, 0), wide + 40)
    left, right, _, _ = ink(picture)
    # It starts at its place and ends where the next one could start, but for the
    # little room that every letter has at its sides.
    assert 10 - 1 <= left <= 10 + size // 5
    assert wide - size // 3 <= right + 1 - 10 <= wide + 1


def test_the_middle_of_its_left_end_is_at_its_place():
    high = draw(Letters("Hg", 10, 20, WHITE, SEMIBOLD, 20, 0))
    low = draw(Letters("Hg", 10, 40, WHITE, SEMIBOLD, 20, 0))
    _, _, top, bottom = ink(high)
    assert top < 20 < bottom
    # As far above its place as below it, by its whole line.
    assert abs((top + bottom) / 2 - 20) <= 3
    assert np.array_equal(high[:40], low[20:])


def test_the_size_is_the_fonts_own_height_in_pixels():
    small, big = (find_line_height(SEMIBOLD, size) for size in (20, 40))
    assert 20 <= small <= 30
    assert big == pytest.approx(2 * small, abs=2)
    assert measure(SEMIBOLD, 40, "Denver") == pytest.approx(
        2 * measure(SEMIBOLD, 20, "Denver"), abs=2
    )
    assert measure(SEMIBOLD, 20, "") == 0
