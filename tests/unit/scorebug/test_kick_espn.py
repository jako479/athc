"""ESPN's field goal tab: it grows up white, turns dark, and goes the same way."""

import dataclasses

import numpy as np
import pytest

from athc.scorebug.bars import BARS, bar_rows, draw_bar, find_scale
from athc.scorebug.display import Display, FieldGoal, Play, Wind
from athc.scorebug.kick.espn import AWAY_LEFT, HOME_LEFT, KICK, RISE, WIDTH, paint
from athc.scorebug.kick.parts import Canvas, Stage, Times

ESPN = "espn"
DOWN = Display("Cincinnati", 14, "Washington", 7, 2, 597, 3, 3, 4, 4, 25, True)
# As wide as the plate, so that its places are those of the pictures.
FULL = 984
# The places inside each tab, without its edges.
TABS = {
    True: slice(AWAY_LEFT + 8, AWAY_LEFT + WIDTH - 8),
    False: slice(HOME_LEFT + 8, HOME_LEFT + WIDTH - 8),
}
# How many rows are free under the words, and a column of a tab beside them.
FREE = 8
BESIDE_WORDS = 30


def below(display: Display = DOWN, width: int = FULL) -> np.ndarray:
    """Return the bar without the tab, with the rows above it that the tab needs."""
    canvas = Canvas(stage_of(Times(), display, width=width), KICK)
    canvas.lay_bar()
    return canvas.done()


def stage_of(
    tab: Times,
    display: Display = DOWN,
    *,
    by_away: bool = True,
    yards: int = 46,
    width: int = FULL,
) -> Stage:
    """Return what the tab is painted with."""
    bar = BARS[ESPN]
    now = np.asarray(draw_bar(bar, display, width, "modern"))
    field_goal = FieldGoal(by_away, yards)
    return Stage(
        bar, width, "modern", display, field_goal, Wind(0), tab, Times(), now, room=0
    )


def painted(
    display: Display = DOWN,
    *,
    since: float = 9,
    leaves: float | None = None,
    **how,
) -> np.ndarray:
    """Return the bar with the tab on it, which is at rest unless told otherwise."""
    stage = stage_of(Times(since, leaves), display, **how)
    canvas = Canvas(stage, KICK)
    paint(canvas, stage)
    return canvas.done()


def tab_of(picture: np.ndarray, by_away: bool = True) -> np.ndarray:
    """Return what is above a team, without the edges."""
    return picture[: -bar_rows(BARS[ESPN], FULL), TABS[by_away]]


def rows_up(picture: np.ndarray) -> int:
    """Return how many rows above the bar have something in them."""
    return int((tab_of(picture)[..., 3] > 128).any(axis=1).sum())


@pytest.mark.parametrize("by_away", [True, False])
def test_it_comes_and_stays_above_the_team_that_kicks(by_away):
    plain = below()
    assert np.array_equal(painted(since=0, by_away=by_away), plain)
    rest = painted(since=KICK.tab, by_away=by_away)
    assert np.array_equal(rest, painted(since=60, by_away=by_away))
    assert (rest != painted(since=KICK.tab - 0.1, by_away=by_away)).any()
    assert (tab_of(rest, by_away)[..., 3] == 255).all()
    assert not tab_of(rest, not by_away).any()
    # The bar under it is as it was.
    rows = bar_rows(BARS[ESPN], FULL)
    assert np.array_equal(rest[-rows:], plain[-rows:])


@pytest.mark.parametrize("width", [FULL, 1209])
@pytest.mark.parametrize("by_away", [True, False])
def test_it_looks_as_the_tab_of_a_two_point_play(by_away, width):
    two = dataclasses.replace(
        DOWN, down=None, to_go=None, play=Play.TWO_POINT, away_has_ball=by_away
    )
    other = np.asarray(draw_bar(BARS[ESPN], two, width, "modern"))
    rest = painted(by_away=by_away, width=width)
    assert rest.shape == other.shape
    scale = find_scale(BARS[ESPN], width)
    left = round((AWAY_LEFT if by_away else HOME_LEFT) * scale)
    ours, theirs = (
        each[: -bar_rows(BARS[ESPN], width), left : left + round(WIDTH * scale)]
        for each in (rest, other)
    )
    beside = slice(0, round(45 * scale))
    assert np.array_equal(ours[:, beside], theirs[:, beside])
    # The words are as high, as white, and around the same middle.
    shown = [each[..., :3].min(axis=2) > 200 for each in (ours, theirs)]
    rows, columns = (
        [np.flatnonzero(each.any(axis=axis)) for each in shown] for axis in (1, 0)
    )
    assert np.allclose([rows[0][0], rows[0][-1]], [rows[1][0], rows[1][-1]], atol=1)
    middles = [(each[0] + each[-1]) / 2 for each in columns]
    assert middles[0] == pytest.approx(middles[1], abs=2)


def test_it_grows_up_white_and_then_turns_dark():
    heights = [rows_up(painted(since=part / 30)) for part in range(11)]
    assert heights == sorted(heights)
    assert heights[0] == 0
    assert heights[-1] == RISE
    grown = tab_of(painted(since=4 / 30))[-FREE:, BESIDE_WORDS]
    assert (grown[:, :3] == 248).all()
    shades = [
        int(tab_of(painted(since=part / 30))[RISE // 2, BESIDE_WORDS, 0])
        for part in range(8, 17)
    ]
    assert shades == sorted(shades, reverse=True)
    assert shades[-1] < 30


def test_it_goes_white_back_into_the_bar():
    after = dataclasses.replace(DOWN, down=None, to_go=None, play=Play.KICKOFF)
    assert np.array_equal(painted(leaves=0), painted())
    white = tab_of(painted(leaves=5 / 30))
    assert (white[RISE // 2, :, :3] == 248).all()
    heights = [rows_up(painted(leaves=part / 30)) for part in range(10)]
    assert heights == sorted(heights, reverse=True)
    assert heights[-1] < RISE / 2
    gone = painted(after, leaves=KICK.tab_goes)
    assert np.array_equal(gone, below(after))


def test_the_distance_is_in_its_words():
    assert (tab_of(painted(yards=18)) != tab_of(painted(yards=70))).any()


@pytest.mark.parametrize("name", ["Las Vegas", "New Orleans", "Nobody"])
def test_it_stays_readable_over_a_light_team(name):
    light = dataclasses.replace(DOWN, away_name=name)
    tab = tab_of(painted(light))
    assert tab[11:31, BESIDE_WORDS, :3].max() < 60
    assert (tab[..., :3].min(axis=2) > 240).sum() > 500


@pytest.mark.parametrize("width", [10, 300, 1920])
def test_it_runs_at_any_width(width):
    shape = below(width=width).shape
    for part in range(0, 18, 2):
        for by_away, yards in ((True, 18), (False, 70)):
            how = {"by_away": by_away, "yards": yards, "width": width}
            assert painted(since=part / 30, **how).shape == shape
            assert painted(leaves=part / 30, **how).shape == shape
