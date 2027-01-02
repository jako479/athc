"""NBC's new score: the old one blinks and rolls up through the numbers between."""

import dataclasses

import numpy as np
import pytest

from athc.scorebug.bars import BARS, draw_layers
from athc.scorebug.display import Display
from athc.scorebug.new_score.nbc import lasts
from athc.scorebug.new_score.show import NewScore

# As wide as the plate, so that its places are those of the pictures.
FULL = 962
PICTURE = 1 / 30
# Where the points are, without what is above and below them.
POINTS = {True: slice(308, 404), False: slice(561, 657)}
ROWS = slice(33, 96)
# The digits at rest.
DIGITS = slice(42, 86)


def display(away: int, home: int) -> Display:
    """Return the score of a game."""
    return Display("Detroit", away, "Minnesota", home, 1, 652, 3, 3, 1, 10, 25, True)


def bar_of(score: Display, width: int = FULL) -> np.ndarray:
    """Return the bar at rest."""
    return draw_layers(BARS["nbc"], score, width, "modern").whole


def changing(
    before: Display,
    after: Display,
    pictures: float,
    *,
    is_away: bool,
    width: int = FULL,
) -> np.ndarray:
    """Return the bar this many pictures after the last one with the old score."""
    change = NewScore(BARS["nbc"], width, "modern", before, after, is_away)
    now = bar_of(after, width)
    change.paint(now, 0)
    return change.paint(now, pictures * PICTURE)


def scored(
    old: int, new: int, pictures: float, *, is_away: bool = True, width: int = FULL
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return the bar on its way, the one before and the one after."""
    before, after = (
        display(points, 17) if is_away else display(17, points) for points in (old, new)
    )
    shown = changing(before, after, pictures, is_away=is_away, width=width)
    return shown, bar_of(before, width), bar_of(after, width)


def is_same(one: np.ndarray, other: np.ndarray) -> bool:
    """Tell whether two pictures are the same but for how they were rounded."""
    return bool(np.abs(one.astype(int) - other).max() <= 1)


@pytest.mark.parametrize("is_away", [True, False])
@pytest.mark.parametrize(("old", "new"), [(3, 6), (9, 10), (17, 23), (99, 101)])
def test_it_goes_from_the_old_score_to_the_new_one(old, new, is_away):
    first, before, _ = scored(old, new, 0, is_away=is_away)
    assert is_same(first, before)
    last, _, after = scored(old, new, lasts(new - old) / PICTURE, is_away=is_away)
    assert is_same(last, after)


@pytest.mark.parametrize("is_away", [True, False])
def test_only_the_place_of_the_points_changes(is_away):
    for pictures in (1, 15, 18.5, 22):
        shown, _, after = scored(24, 27, pictures, is_away=is_away)
        assert not is_same(shown, after)
        shown[ROWS, POINTS[is_away]] = after[ROWS, POINTS[is_away]]
        assert np.array_equal(shown, after)


def test_the_old_score_blinks():
    light = [
        int(scored(17, 20, pictures)[0][DIGITS, POINTS[True], 0].max())
        for pictures in range(7)
    ]
    assert max(light[1::2]) < 130 < 180 < min(light[::2])


def test_the_numbers_between_roll_by():
    # A whole number of them has come by at these times of the roll.
    for pictures, between in ((18 - 19 / 30, 1), (19 - 2 / 53, 2)):
        shown, *_ = scored(24, 27, pictures)
        there = bar_of(display(24 + between, 17))
        place = ROWS, POINTS[True], slice(0, 3)
        assert np.abs(shown[place].astype(int) - there[place]).mean() < 4


@pytest.mark.parametrize("points", range(1, 9))
def test_it_rolls_a_little_too_far_and_comes_back(points):
    _, _, after = scored(10, 10 + points, 0)
    for pictures, is_there in ((lasts(points) * 30 - 8, False), (99, True)):
        shown, *_ = scored(10, 10 + points, pictures)
        assert is_same(shown, after) == is_there


@pytest.mark.parametrize("is_away", [True, False])
def test_the_ground_is_that_of_the_moment(is_away):
    # A new down that comes meanwhile still shows the ground of the old one.
    before, after = (
        display(points, 17) if is_away else display(17, points) for points in (3, 6)
    )
    change = NewScore(BARS["nbc"], FULL, "modern", before, after, is_away)
    old, now = (
        bar_of(dataclasses.replace(score, away_has_ball=False))
        for score in (before, after)
    )
    assert not is_same(now, bar_of(after))
    change.paint(now, 0)
    # After it blinked and before it rolls.
    shown = change.paint(now, 8 * PICTURE).astype(int)
    assert np.abs(shown - old).max() <= 10


@pytest.mark.parametrize("width", [10, 1500])
def test_it_runs_at_any_width(width):
    for pictures in range(0, 42, 3):
        shown, _, after = scored(17, 23, pictures, width=width)
        assert shown.shape == after.shape
