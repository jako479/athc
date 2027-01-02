"""ESPN's new score: a glowing "+3" grows between the old points and the new ones."""

import dataclasses

import numpy as np
import pytest

from athc.scorebug.bars import BARS, draw_layers
from athc.scorebug.display import Display
from athc.scorebug.new_score.espn import (
    FOOT,
    GAIN_POPS,
    LASTS,
    LEFT,
    RIGHT,
    TOP,
)
from athc.scorebug.new_score.show import NewScore

BAR = BARS["espn"]
# As wide as the plate, so that its places are those of the pictures.
FULL = 984
TIED = Display("Tennessee", 7, "Cincinnati", 7, 2, 597, 3, 3, 1, 10, 25, True)


def scored(is_away: bool, points: int, old: int = 7) -> tuple[Display, Display]:
    """Return the score before and after a team got so many points."""
    side = "away_points" if is_away else "home_points"
    before = dataclasses.replace(TIED, **{side: old})
    return before, dataclasses.replace(TIED, **{side: old + points})


def drawn(display: Display, width: int = FULL) -> np.ndarray:
    """Return the bar at rest."""
    return draw_layers(BAR, display, width, "modern").whole


def painted(
    change: tuple[Display, Display], is_away: bool, *times: float, width: int = FULL
) -> list[np.ndarray]:
    """Return the bar at these seconds of the change."""
    new, now = NewScore(BAR, width, "modern", *change, is_away), drawn(change[1], width)
    new.paint(now, 0)
    return [new.paint(now, seconds) for seconds in times]


def place(is_away: bool) -> tuple[slice, slice]:
    """Return where a team's points are."""
    middle = int((BAR.away if is_away else BAR.home).score.middle[0])
    return slice(TOP, FOOT), slice(middle + LEFT, middle + RIGHT)


def white(picture: np.ndarray, is_away: bool) -> np.ndarray:
    """Return which pixels of a team's points are as light as their ink."""
    return picture[place(is_away)][..., :3].min(axis=2) > 235


def differs(one: np.ndarray, other: np.ndarray) -> int:
    """Return how far apart two pictures are, at most."""
    return int(np.abs(one.astype(int) - other).max())


@pytest.mark.parametrize("is_away", [True, False])
@pytest.mark.parametrize(("old", "points"), [(7, 3), (9, 1), (99, 3)])
def test_it_goes_from_the_old_points_to_the_new_ones(is_away, old, points):
    change = scored(is_away, points, old)
    first, last = painted(change, is_away, 0, LASTS - 1e-6)
    # It is mixed a little differently from how the bar draws its texts.
    assert differs(first, drawn(change[0])) <= 1
    assert differs(last, drawn(change[1])) <= 1


@pytest.mark.parametrize("is_away", [True, False])
def test_the_gain_grows_between_them(is_away):
    change = scored(is_away, 3)
    small, large = (
        white(picture, is_away)
        for picture in painted(change, is_away, GAIN_POPS, 18 / 30)
    )
    wide, high = (np.ptp(np.flatnonzero(large.any(axis=axis))) + 1 for axis in (0, 1))
    # As wide as on TV, and nearly as high as the points.
    assert wide == pytest.approx(77, abs=2)
    assert high == pytest.approx(0.95 * 51, abs=2)
    assert np.ptp(np.flatnonzero(small.any(axis=0))) < 0.7 * wide
    # The plus is there, left of where any digit of the old points was.
    assert large[:, :30].any()
    assert not white(drawn(change[0]), is_away)[:, :30].any()


def test_the_gain_glows_only_while_it_grows():
    change = scored(True, 3)
    now = drawn(change[1])
    early, late = painted(change, True, GAIN_POPS, 21 / 30)
    # Three pixels under the foot of the digit, which goes down as it grows.
    assert int(early[68, 313, 0]) - now[78, 313, 0] > 20
    assert differs(late[78, 313], now[78, 313]) <= 1


@pytest.mark.parametrize("is_away", [True, False])
def test_all_else_stays(is_away):
    change = scored(is_away, 6)
    now = drawn(change[1])
    for picture in painted(change, is_away, 0.1, 0.4, 0.7, 1):
        assert (picture[place(is_away)] != now[place(is_away)]).any()
        picture[place(is_away)] = now[place(is_away)]
        assert np.array_equal(picture, now)


@pytest.mark.parametrize("width", [1, 10, 1500])
def test_it_runs_at_any_width(width):
    for is_away in (True, False):
        change = scored(is_away, 8, 92)
        times = [part / 10 for part in range(18)]
        for picture in painted(change, is_away, *times, width=width):
            assert picture.shape == drawn(change[1], width).shape
