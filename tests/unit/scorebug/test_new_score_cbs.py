"""CBS's new score: light, "+3" and the team's name, and arrows beside the bar."""

import numpy as np
import pytest

from athc.scorebug.bars import BARS, bar_rows, draw_layers
from athc.scorebug.display import Display
from athc.scorebug.new_score.cbs import BEYOND, LASTS
from athc.scorebug.new_score.show import NewScore

CBS = "cbs"
# As wide as the plate, so that its places are those of the pictures.
FULL = 814
HALVES = {True: slice(0, 260), False: slice(554, FULL)}
# The places of the points, and of the logo or the name.
POINTS = {True: slice(145, 255), False: slice(557, 672)}
NAMES = {True: slice(8, 140), False: slice(676, 806)}
TEAMS = pytest.mark.parametrize("is_away", [True, False])


def display(points: int, is_away: bool) -> Display:
    away, home = (points, 7) if is_away else (7, points)
    return Display(
        "Tennessee",
        away,
        "Cincinnati",
        home,
        2,
        597,
        away_has_ball=is_away,
        # So long that it lies on the logo.
        away_record="10-11",
        home_record="10-11",
    )


def bar(points: int, is_away: bool, width: int = FULL, art: str = "modern"):
    """Return the bar at rest."""
    return draw_layers(BARS[CBS], display(points, is_away), width, art).whole


def start(
    old: int, new: int, is_away: bool, width: int = FULL, art: str = "modern"
) -> NewScore:
    """Return a change that has just begun."""
    before, after = display(old, is_away), display(new, is_away)
    change = NewScore(BARS[CBS], width, art, before, after, is_away)
    change.paint(bar(new, is_away, width, art), 0)
    return change


def painted(
    old: int, new: int, is_away: bool, seconds: float, width: int = FULL
) -> np.ndarray:
    """Return the bar this long after a score."""
    change = start(old, new, is_away, width)
    return change.paint(bar(new, is_away, width), seconds)


def white(picture: np.ndarray, columns: slice) -> np.ndarray:
    """Return which pixels above the timeouts are white."""
    return picture[:90, columns, :3].min(axis=2) > 235


@TEAMS
@pytest.mark.parametrize("art", ["modern", "classic", "helmet"])
@pytest.mark.parametrize(("old", "new"), [(3, 9), (9, 10), (99, 102)])
def test_it_goes_from_the_old_bar_to_the_new_one(old, new, art, is_away):
    now = bar(new, is_away, art=art)
    change = start(old, new, is_away, art=art)
    started = change.paint(now, 0).astype(int)
    assert np.abs(started - bar(old, is_away, art=art)).max() <= 2
    ending = change.paint(now, LASTS).astype(int)
    assert np.abs(ending - now).max() <= 2


@TEAMS
def test_what_was_scored_and_the_name_are_there_in_between(is_away):
    shown = painted(7, 10, is_away, 0.85)
    numbers = white(shown, POINTS[is_away]).any(axis=0)
    # The plus and the 3, with room between them.
    assert np.count_nonzero(np.diff(numbers.astype(int)) == 1) == 2
    # It is the same whatever the points were, as those are gone.
    assert np.array_equal(shown, painted(0, 3, is_away, 0.85))
    letters = np.flatnonzero(white(shown, NAMES[is_away]).any(axis=1))
    assert letters[0] == pytest.approx(28, abs=2)
    assert letters[-1] == pytest.approx(71, abs=2)


@TEAMS
def test_the_light_runs_outward_from_the_clock(is_away):
    plain, lit = bar(7, is_away), painted(7, 10, is_away, 0.1)
    row = (lit[5] != plain[5]).any(axis=1)
    near, far = (220, 20) if is_away else (594, 794)
    assert row[near]
    assert not row[far]
    assert lit[5, near].astype(int).sum() > plain[5, near].astype(int).sum()


@TEAMS
def test_nothing_else_changes(is_away):
    plain = bar(13, is_away)
    for seconds in (0.1, 0.4, 0.8, 1.2, 1.87):
        other = (painted(7, 13, is_away, seconds) != plain).any(axis=(0, 2))
        changed = np.flatnonzero(other)
        assert changed[0] >= HALVES[is_away].start
        assert changed[-1] < HALVES[is_away].stop


@TEAMS
def test_arrows_fly_beside_the_bar(is_away):
    change, now, rows = (
        start(7, 10, is_away),
        bar(10, is_away),
        bar_rows(BARS[CBS], 814),
    )
    there = {}
    for seconds in (0, 0.5, 1.07, LASTS):
        change.paint(now, seconds)
        beside = change.paint_beyond(rows)
        assert beside is not None
        assert beside.shape == (rows, BEYOND, 4)
        columns = np.flatnonzero(beside[rows // 2, :, 3])
        there[seconds] = BEYOND - 1 - columns[::-1] if is_away else columns
    assert not len(there[0])
    assert not len(there[LASTS])
    assert there[1.07][0] > there[0.5][-1]


@TEAMS
@pytest.mark.parametrize("width", [10, 300])
def test_it_runs_at_any_width(width, is_away):
    for seconds in np.arange(0, LASTS, 0.1):
        shape = painted(99, 102, is_away, float(seconds), width).shape
        assert shape == bar(102, is_away, width).shape
