"""Prime's new score: stripes cut the old points away and uncover the new ones."""

import dataclasses

import numpy as np
import pytest

from athc.scorebug.bars import BARS, PRIME, Part, SideLook, draw_layers
from athc.scorebug.display import Display
from athc.scorebug.new_score.parts import Stage
from athc.scorebug.new_score.prime import NEW_SCORE, paint

BEFORE = Display("Tennessee", 14, "Cincinnati", 7, 2, 597, 3, 3, 1, 10, 25, True)
# As wide as the plate, so that its places are those of the pictures.
FULL = 893
# Where the points are, and all that can change on a side.
POINTS = {True: slice(185, 282), False: slice(611, 708)}
SIDES = {True: slice(151, 313), False: slice(580, 742)}


def scored(points: int, is_away: bool, before: Display = BEFORE) -> Display:
    """Return the score after one of the teams got so many points."""
    if is_away:
        return dataclasses.replace(before, away_points=before.away_points + points)
    return dataclasses.replace(before, home_points=before.home_points + points)


def whole(display: Display, width: int = FULL) -> np.ndarray:
    """Return the bar with a score at rest."""
    return draw_layers(BARS[PRIME], display, width, "modern").whole


def painted(
    picture: float,
    points: int = 3,
    is_away: bool = False,
    before: Display = BEFORE,
    width: int = FULL,
) -> np.ndarray:
    """Return the bar at a picture of the change, of 30 a second."""
    bar, after = BARS[PRIME], scored(points, is_away, before)
    hidden = SideLook(hides=frozenset({Part.POINTS}))
    looks = (hidden, None) if is_away else (None, hidden)
    bare = draw_layers(bar, after, width, "modern", looks).whole
    bares = {frozenset({Part.POINTS}): bare}
    now = whole(after, width)
    stage = Stage(bar, width, "modern", before, after, is_away, picture / 30, bares)
    return paint(now, stage)


def white(picture: np.ndarray, is_away: bool) -> np.ndarray:
    """Return which pixels of the ground of the points are written on."""
    return picture[18:76, POINTS[is_away], :3].min(axis=2) > 150


@pytest.mark.parametrize("is_away", [True, False])
@pytest.mark.parametrize("points", [1, 2, 3, 6, 8])
def test_it_goes_from_the_old_points_to_the_new_ones(points, is_away):
    ends = round(NEW_SCORE.lasts(points) * 30)
    first, last = (painted(each, points, is_away) for each in (0, ends))
    assert np.abs(first.astype(int) - whole(BEFORE)).max() <= 1
    after = whole(scored(points, is_away))
    assert np.abs(last.astype(int) - after).max() <= 1
    # Halfway there is some of the new points only.
    half = white(painted(19 if points < 6 else 24, points, is_away), is_away)
    assert 0 < half.sum() < white(after, is_away).sum()


@pytest.mark.parametrize("is_away", [True, False])
def test_only_the_ground_of_the_points_changes(is_away):
    after = whole(scored(3, is_away))
    for picture in range(0, 44, 4):
        changed = (painted(picture, 3, is_away) != after).any(axis=(0, 2))
        changed[SIDES[is_away]] = False
        assert not changed.any()


def test_the_stripes_are_mirrored_for_the_visitors():
    # Both teams have the same points, so that only the stripes differ.
    even = dataclasses.replace(BEFORE, away_points=0, home_points=0)
    lean = {}
    for is_away in (True, False):
        here = white(painted(3, 3, is_away, even), is_away)
        there = white(whole(even), is_away)
        rows, columns = np.nonzero(there & ~here)
        lean[is_away] = np.polyfit(rows, columns, 1)[0]
    assert lean[True] > 0 > lean[False]


def test_the_new_points_of_a_touchdown_come_later():
    def is_bare(points: int) -> bool:
        return not white(painted(16, points), False)[:, 20:].any()

    assert is_bare(6)
    assert not is_bare(3)


@pytest.mark.parametrize("width", [10, 443, 1500])
@pytest.mark.parametrize(("old", "points"), [(9, 1), (99, 3)])
def test_it_runs_at_any_width_and_with_any_points(width, old, points):
    before = dataclasses.replace(BEFORE, away_points=old, home_points=old)
    for is_away in (True, False):
        shape = whole(scored(points, is_away, before), width).shape
        for picture in range(0, 45, 11):
            assert painted(picture, points, is_away, before, width).shape == shape
