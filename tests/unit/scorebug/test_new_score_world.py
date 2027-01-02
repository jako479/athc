"""The world feed's new score: the old points roll out, and the new ones roll in."""

import numpy as np
import pytest

from athc.scorebug.bars import BARS, WORLD, bar_rows, draw_layers
from athc.scorebug.display import Display
from athc.scorebug.new_score.show import NewScore
from athc.scorebug.new_score.world import LASTS, NEW_COMES, OLD_GONE

# As wide as the plate, so that its places are those of the pictures.
FULL = 1475
# The places of the points, without the arrow beside them.
POINTS = {True: slice(413, 489), False: slice(768, 843)}
TEAMS = pytest.mark.parametrize("is_away", [True, False])


def display(points: int, is_away: bool) -> Display:
    away, home = (points, 7) if is_away else (7, points)
    return Display("Tennessee", away, "Cincinnati", home, 2, 597, away_has_ball=is_away)


def bar(points: int, is_away: bool, width: int = FULL) -> np.ndarray:
    """Return the bar at rest."""
    return draw_layers(BARS[WORLD], display(points, is_away), width, "modern").whole


def painted(
    old: int, new: int, is_away: bool, seconds: float, width: int = FULL
) -> np.ndarray:
    """Return the bar this long after a score."""
    before, after = display(old, is_away), display(new, is_away)
    change = NewScore(BARS[WORLD], width, "modern", before, after, is_away)
    now = bar(new, is_away, width)
    change.paint(now, 0)
    return change.paint(now, seconds)


def rows_of_digits(picture: np.ndarray, is_away: bool) -> np.ndarray:
    """Return the rows that have some of the points, which are white."""
    place = picture[:, POINTS[is_away], :3]
    return np.flatnonzero((place.min(axis=2) > 200).any(axis=1))


@TEAMS
@pytest.mark.parametrize(("old", "new"), [(3, 9), (9, 10), (14, 17), (99, 102)])
def test_it_goes_from_the_old_points_to_the_new_ones(old, new, is_away):
    started = painted(old, new, is_away, 0).astype(int)
    assert np.abs(started - bar(old, is_away)).max() <= 1
    assert np.array_equal(painted(old, new, is_away, LASTS), bar(new, is_away))
    # Just before its end it is there already, so that nothing jumps.
    ending = painted(old, new, is_away, LASTS - 1e-6).astype(int)
    assert np.abs(ending - bar(new, is_away)).max() <= 1


@TEAMS
def test_the_points_roll_up(is_away):
    rest = rows_of_digits(bar(3, is_away), is_away)
    out = rows_of_digits(painted(3, 9, is_away, 6 / 30), is_away)
    assert out[0] < 3
    assert out[-1] == pytest.approx(rest[-1] - 27, abs=1)
    for seconds in (OLD_GONE, NEW_COMES):
        assert not len(rows_of_digits(painted(3, 9, is_away, seconds), is_away))
    coming = rows_of_digits(painted(3, 9, is_away, 19 / 30), is_away)
    assert coming[0] == pytest.approx(rest[0] + 23, abs=1)
    assert coming[-1] >= bar_rows(BARS[WORLD], FULL) - 4


@TEAMS
def test_nothing_else_changes(is_away):
    plain = bar(13, is_away)
    for seconds in (0.1, 0.4, 0.7):
        other = (painted(7, 13, is_away, seconds) != plain).any(axis=(0, 2))
        changed = np.flatnonzero(other)
        assert changed[0] >= POINTS[is_away].start
        assert changed[-1] < POINTS[is_away].stop


@TEAMS
def test_it_runs_on_a_tiny_bar(is_away):
    for seconds in (0, 0.1, 0.4, 0.7, LASTS):
        shape = painted(99, 102, is_away, seconds, width=10).shape
        assert shape == bar(102, is_away, 10).shape
