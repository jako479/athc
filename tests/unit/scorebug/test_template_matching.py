"""Putting words together from the game's own letters, and finding them in a picture."""

import numpy as np
import pytest

from athc.scorebug.picture import Image
from athc.scorebug.video.template_matching import (
    BLURS,
    Font,
    assemble,
    has_templates,
    lay_out,
    likeness,
    measure,
)


def on_gray(page: Image, height: int, width: int) -> Image:
    """Return a gray area of this size with a page of 0 to 1 drawn into it."""
    area = np.full((height, width), 60, np.float32)
    part = area[2 : 2 + page.shape[0], 3 : 3 + page.shape[1]]
    part += 150 * page[: part.shape[0], : part.shape[1]]
    return area.astype(np.uint8)


@pytest.mark.parametrize(
    ("font", "text", "there"),
    [
        (Font.SCOREBOARD, "St. Louis", True),
        (Font.SCOREBOARD, "Montréal", False),
        # The stadium screen has no small letters.
        (Font.CITY, "ST. LOUIS", True),
        (Font.CITY, "St. Louis", False),
        (Font.NICKNAME, "49ERS", True),
        (Font.BOX, "receive or kick?", True),
    ],
)
def test_knows_which_letters_have_a_template(font, text, there):
    assert has_templates(font, text) is there


def test_measures_a_line():
    assert measure(Font.BOX, "Atlanta chooses to") == 130
    assert measure(Font.BOX, "PITTSBURGH: Denver") == 132


def test_a_word_has_no_empty_columns_at_its_ends():
    for font in Font:
        word = assemble(font, " ST. LOUIS ")
        assert word.dtype == np.float32
        assert (word.min(), word.max()) == (0, 1)
        assert word[:, 0].any()
        assert word[:, -1].any()


def test_spacing_moves_each_letter_further():
    close, wide = (assemble(Font.CITY, "DENVER", spacing) for spacing in (0, 4))
    # There are five letters before the last one.
    assert wide.shape[1] - close.shape[1] == 5 * 4
    first = assemble(Font.CITY, "D")
    assert np.array_equal(wide[:, : first.shape[1]], first)


def test_a_word_is_laid_out_with_empty_room_around_it():
    word = np.ones((5, 10), np.float32)
    for pages, left in ((lay_out(word, 21), 5), (lay_out(word, 21, left=3), 3)):
        assert len(pages) == len(BLURS)
        assert {page.shape for page in pages} == {(9, 21)}
        lit = pages[0] > 0.5
        assert np.flatnonzero(lit.any(axis=0)).tolist() == list(range(left, left + 10))
        assert np.flatnonzero(lit.any(axis=1)).tolist() == [2, 3, 4, 5, 6]


@pytest.mark.parametrize("left", [None, 3])
def test_what_does_not_fit_on_the_right_is_cut_off(left):
    word = np.zeros((5, 30), np.float32)
    word[:, 0] = 1
    pages = lay_out(word, 21, left)
    assert {page.shape for page in pages} == {(9, 21)}
    assert int(pages[0].max(axis=0).argmax()) == (left or 0)


@pytest.mark.parametrize("blur", range(len(BLURS)))
@pytest.mark.parametrize("font", Font)
def test_a_name_is_like_itself(font, blur):
    pages = lay_out(assemble(font, "DENVER"), 150)
    assert likeness(on_gray(pages[blur], 45, 160), pages) >= 0.95


@pytest.mark.parametrize(
    ("shown", "other"), [("Tampa Bay", "Tampa"), ("Tampa", "Tampa Bay")]
)
def test_a_name_is_not_taken_for_a_longer_or_a_shorter_one(shown, other):
    pages = {
        name: lay_out(assemble(Font.SCOREBOARD, name), 103, left=3)
        for name in (shown, other)
    }
    area = on_gray(pages[shown][0], 24, 112)
    assert likeness(area, pages[shown]) > likeness(area, pages[other])


@pytest.mark.parametrize("gray", [0, 100, 255])
@pytest.mark.parametrize("font", Font)
def test_an_even_area_is_like_no_name(font, gray):
    area = np.full((46, 300), gray, np.uint8)
    for name in ("DENVER", "SAN FRANCISCO"):
        assert likeness(area, lay_out(assemble(font, name), 260)) < 0.3


@pytest.mark.parametrize(
    ("height", "width", "fits"), [(9, 21, True), (8, 21, False), (9, 20, False)]
)
def test_a_template_must_fit_into_the_area(height, width, fits):
    word = np.eye(5, 10, dtype=np.float32)
    pages = lay_out(word, 21)
    found = likeness(np.zeros((height, width), np.uint8), pages)
    assert (found > -1) is fits
    assert found == -1 or fits
