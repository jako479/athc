"""Netflix's touchdown graphic: a sign that turns over from TOUCHDOWN to the scorer."""

import dataclasses

import numpy as np
import pytest

from athc.scorebug.bars import BARS, bar_rows, draw_bar
from athc.scorebug.colors import to_lab
from athc.scorebug.display import Display, Touchdown
from athc.scorebug.touchdown.netflix import (
    GRAPHIC,
    MIDDLE,
    RATE,
    TURNS_OVER,
    find_colors,
    paint,
)
from athc.scorebug.touchdown.parts import Room, Scene
from athc.scorebug.touchdown.show import rows_beyond

BAR = BARS["netflix"]
BEFORE = Display("San Francisco", 3, "Detroit", 0, 2, 490, 3, 3, 1, 10, 25, True)
AFTER = dataclasses.replace(BEFORE, away_points=9, down=None, to_go=None)
# As wide as the plate, so that its places are those of the pictures.
FULL = 886
BESIDE = 264
# In the pictures of a broadcast: TOUCHDOWN is at rest, and the scorer is.
WORD, SCORER = 50, 120
# The sign, and the part of it in which there is only the name, without the logo.
SIGN = slice(MIDDLE - 530, MIDDLE + 530)
NAME = slice(MIDDLE - 500, MIDDLE + 155)


def scene(
    picture: float,
    first: str = "",
    last: str = "",
    *,
    by_away: bool = True,
    width: int = FULL,
    beside: int = BESIDE,
    away: str = "San Francisco",
) -> Scene:
    """Return what the graphic is painted with at one picture of a broadcast."""
    before, after = (
        dataclasses.replace(each, away_name=away) for each in (BEFORE, AFTER)
    )
    old, new = (
        np.asarray(draw_bar(BAR, each, width, "modern")) for each in (before, after)
    )
    above, below = rows_beyond(BAR, width)
    rows = above + bar_rows(BAR, width) + below
    room = Room(width + 2 * beside, rows, beside, above)
    touchdown = Touchdown(by_away, first, last)
    return Scene(BAR, width, "modern", room, after, touchdown, old, new, picture / RATE)


def white_in(picture: np.ndarray, part: slice) -> tuple[np.ndarray, np.ndarray]:
    """Return the rows and the columns of the plate with white inside the sign."""
    above, _ = rows_beyond(BAR, FULL)
    first = above - 85
    shown = picture[first : above + 62, BESIDE + part.start : BESIDE + part.stop]
    there = (shown[..., :3].min(axis=2) > 205) & (shown[..., 3] > 240)
    return (
        np.flatnonzero(there.any(axis=1)) + first - above,
        np.flatnonzero(there.any(axis=0)) + part.start,
    )


def test_it_goes_from_the_old_bar_to_the_new_one():
    start, end = scene(0), scene(GRAPHIC.lasts * RATE)
    for each, bar in ((start, start.old), (end, end.new)):
        shown = paint(each)
        place = slice(each.room.top, each.room.top + len(bar))
        columns = slice(BESIDE, BESIDE + FULL)
        solid = bar[..., 3] > 200
        there = shown[place, columns].astype(int)
        assert np.abs(there - bar)[solid].max() <= 1
        shown[place, columns] = 0
        assert not shown.any()


def test_the_bar_opens_from_its_middle():
    there = scene(2)
    shown = paint(there)[there.room.top + 50, BESIDE : BESIDE + FULL, 3]
    # The plate's own ends are empty.
    gone = np.flatnonzero(shown[20:-20] < 128) + 20
    assert gone[0] == pytest.approx(MIDDLE - 210, abs=4)
    assert gone[-1] == pytest.approx(MIDDLE + 210, abs=4)


@pytest.mark.parametrize(("by_away", "strongest"), [(True, 0), (False, 2)])
def test_the_word_stands_in_the_middle_of_a_sign_in_the_teams_color(by_away, strongest):
    there = scene(WORD, by_away=by_away)
    shown = paint(there)
    _, columns = white_in(shown, slice(MIDDLE - 440, MIDDLE + 440))
    assert (columns[0] + columns[-1]) / 2 == pytest.approx(MIDDLE, abs=25)
    assert np.ptp(columns) == pytest.approx(800, abs=25)
    # At the right of the word there is only the sign.
    right = BESIDE + MIDDLE
    empty = shown[there.room.top - 20 : there.room.top + 10, right + 450 : right + 500]
    assert empty[..., 3].min() == 255
    assert empty[..., :3].mean(axis=(0, 1)).argmax() == strongest


def test_the_sign_turns_over_only_if_the_scorer_is_known():
    word = white_in(paint(scene(SCORER)), NAME)[1]
    before = white_in(paint(scene(TURNS_OVER[0][0], "Deebo", "Samuel")), NAME)[1]
    name = white_in(paint(scene(SCORER, "Deebo", "Samuel")), NAME)[1]
    assert np.ptp(word) == pytest.approx(np.ptp(before), abs=3)
    assert name[-1] < MIDDLE < word[-1]


def test_one_name_alone_is_as_large_as_a_last_name():
    alone, _ = white_in(paint(scene(SCORER, "", "Kittle")), NAME)
    same, _ = white_in(paint(scene(SCORER, "Kittle", "")), NAME)
    both, _ = white_in(paint(scene(SCORER, "George", "Kittle")), NAME)
    assert np.array_equal(alone, same)
    assert np.ptp(alone) < np.ptp(both)
    assert alone[-1] < both[-1]


def test_an_accent_does_not_touch_the_first_name():
    rows, _ = white_in(paint(scene(SCORER, "José", "Núñez")), NAME)
    assert np.diff(rows).max() > 1


def test_a_name_that_is_too_long_stays_in_its_room():
    name = "Bartholomew", "Featherstonehaugh-Smythe"
    _, columns = white_in(paint(scene(SCORER, *name)), NAME)
    assert columns[-1] < MIDDLE + 150
    _, columns = white_in(paint(scene(SCORER, *name, away="Nowhere")), SIGN)
    assert columns[-1] < MIDDLE + 515


@pytest.mark.parametrize(
    "team", ["Nowhere", "Las Vegas", "New Orleans", "Dallas", "Houston", "Buffalo"]
)
def test_white_letters_and_the_edge_can_be_seen_on_every_sign(team):
    colors = find_colors(scene(0, away=team))
    sign, edge = to_lab(colors.sign), to_lab(colors.edge)
    assert sign[0] < 50
    assert np.linalg.norm(sign - edge) > 30


@pytest.mark.parametrize("beside", [0, 40])
def test_a_bar_as_wide_as_the_picture_has_a_smaller_sign(beside):
    """Otherwise the logo at its left end is cut off."""
    # The light around the sign reaches the sides, but it is never solid there.
    for name in ("", "McCaffrey"):
        shown = paint(scene(SCORER, "", name, beside=beside))
        assert shown[:, [0, -1], 3].max() < 200


@pytest.mark.parametrize(
    ("width", "beside"), [(10, 3), (200, 60), (1209, 355), (1920, 0)]
)
def test_it_runs_at_any_width(width, beside):
    for picture in [*range(0, 36, 3), *range(58, 80, 4), 120, 158, 161, 168]:
        scorers = ("", "", "Nowhere"), ("Amon-Ra", "St. Brown", "Dallas")
        for first, last, away in scorers:
            there = scene(picture, first, last, width=width, beside=beside, away=away)
            assert paint(there).shape == (there.room.rows, there.room.columns, 4)
