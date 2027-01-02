"""The world feed's field goal: the tab of a two-point play, with the distance."""

import dataclasses

import numpy as np
import pytest

from athc.scorebug.bars import BARS, WORLD, bar_rows, draw_bar
from athc.scorebug.display import Display, FieldGoal, Play, Wind
from athc.scorebug.kick.parts import Canvas, Stage, Times
from athc.scorebug.kick.world import KICK, paint

DOWN = Display("Tennessee", 14, "Cincinnati", 7, 2, 597, 3, 3, 4, 9, 25, True)
# As wide as the plate, so that its places are those of the pictures.
FULL = 1475
TABS = {"away": slice(135, 489), "home": slice(490, 844)}
# The ends of a tab, beside its words.
PLAIN = np.r_[20:50, -50:-20]


def below(display: Display = DOWN, width: int = FULL) -> np.ndarray:
    """Return the bar without a field goal."""
    return np.asarray(draw_bar(BARS[WORLD], display, width, "modern"))


def painted(
    yards: int = 46,
    *,
    by_away: bool = True,
    display: Display = DOWN,
    width: int = FULL,
    since: float | None = 9,
    leaves: float | None = None,
) -> np.ndarray:
    """Return the bar with the tab on it, which is at rest unless told otherwise."""
    bar = below(display, width)
    field_goal = FieldGoal(by_away, yards)
    times = Times(since, leaves), Times()
    stage = Stage(
        *(BARS[WORLD], width, "modern", display, field_goal, Wind(0), *times, bar),
        room=0,
    )
    canvas = Canvas(stage, KICK)
    paint(canvas, stage)
    return canvas.done()


def above(picture: np.ndarray, width: int = FULL) -> np.ndarray:
    """Return what is above the bar."""
    return picture[: -bar_rows(BARS[WORLD], width)]


def has_same_bar(picture: np.ndarray) -> bool:
    """Tell whether the bar itself is as it was. An empty pixel can have any color."""
    bar = below()
    under = picture[-len(bar) :]
    seen = bar[..., 3] > 0
    return np.array_equal(under[..., 3], bar[..., 3]) and bool(
        (np.abs(under[seen].astype(int) - bar[seen]) <= 1).all()
    )


def is_plain_bar(picture: np.ndarray) -> bool:
    """Tell whether it is the bar as it was, with nothing above it."""
    return not above(picture).any() and has_same_bar(picture)


@pytest.mark.parametrize("by_away", [True, False])
def test_it_is_the_tab_of_a_two_point_play_with_other_words(by_away):
    side, other = ("away", "home") if by_away else ("home", "away")
    two_point = dataclasses.replace(
        DOWN, down=None, to_go=None, away_has_ball=by_away, play=Play.TWO_POINT
    )
    tab = above(painted(by_away=by_away))
    model = above(below(two_point))
    assert tab.shape == model.shape
    assert not tab[:, TABS[other]].any()
    ours, its = tab[:, TABS[side]], model[:, TABS[side]]
    assert np.abs(ours[:, PLAIN].astype(int) - its[:, PLAIN]).max() <= 1
    assert not np.array_equal(ours, its)


def test_it_says_how_far_it_is():
    assert not np.array_equal(painted(46), painted(47))


def test_it_rises_and_then_stays():
    assert is_plain_bar(painted(since=0))
    rows = [
        int(above(painted(since=picture / 30))[:, 200, 3].astype(bool).sum())
        for picture in range(1, 17)
    ]
    assert rows == sorted(rows)
    # Most of the way is done in a third of the time.
    assert rows[0] < 10 < 25 < rows[5]
    rest = painted(since=KICK.tab)
    assert np.array_equal(rest, painted())
    assert not np.array_equal(rest, painted(since=KICK.tab - 0.1))


def test_it_sinks_and_leaves_the_bar():
    assert np.array_equal(painted(leaves=0), painted())
    half = above(painted(leaves=KICK.tab_goes * 0.6))[:, 200, 3]
    assert 0 < half.astype(bool).sum() < len(half)
    assert is_plain_bar(painted(leaves=KICK.tab_goes))
    assert is_plain_bar(painted(leaves=9))


def test_the_bar_lies_on_it():
    assert all(has_same_bar(painted(since=picture / 30)) for picture in range(17))


@pytest.mark.parametrize("city", ["New Orleans", "Las Vegas", "Dallas", "Nowhere"])
def test_its_words_are_readable_on_any_team(city):
    display = dataclasses.replace(DOWN, away_name=city)
    tab = above(painted(display=display))[:, TABS["away"], :3].astype(int)
    ground = tab[:, PLAIN].max()
    assert tab[:, 60:-60].min(axis=2).max() > ground + 80


@pytest.mark.parametrize("width", [10, 300, 1920])
@pytest.mark.parametrize("by_away", [True, False])
def test_it_runs_at_any_width(width, by_away):
    rest = painted(width=width, by_away=by_away)
    assert above(rest, width).any()
    for yards in (18, 70):
        for picture in range(0, 18, 2):
            seconds = picture / 30
            shown = (
                painted(yards, by_away=by_away, width=width, since=seconds),
                painted(yards, by_away=by_away, width=width, leaves=seconds),
            )
            assert all(each.shape == rest.shape for each in shown)
