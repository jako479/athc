"""The world feed's flag: yellow in the down's box, and the penalty's name on a tab."""

import dataclasses

import numpy as np
import pytest

from athc.scorebug.bars import BARS, WORLD, WORLD_PNFL, bar_rows, draw_layers
from athc.scorebug.display import Display, Penalty, Play
from athc.scorebug.penalty.parts import Stage, Times, text_width
from athc.scorebug.penalty.show import rows_above
from athc.scorebug.penalty.world import (
    FLAG,
    MARGIN,
    ONE_HIGH,
    ONE_LINE,
    TWO_HIGH,
    break_name,
    paint,
)

DOWN = Display("Tennessee", 14, "Cincinnati", 7, 2, 597, 3, 3, 1, 10, 25, True)
NEXT = dataclasses.replace(DOWN, down=2, to_go=15)
TWO_POINT = dataclasses.replace(DOWN, down=None, to_go=None, play=Play.TWO_POINT)
# As wide as the plate, so that its places are those of the pictures.
FULL = 1475
TABS = {"away": slice(135, 489), "home": slice(490, 844)}
BOX = slice(1158, 1475)
OFFSIDE = Penalty("Offside", True)


def below(display: Display, width: int = FULL, style: str = WORLD) -> np.ndarray:
    """Return the bar without the flag, with the rows above it that the flag needs."""
    bar = BARS[style]
    whole = draw_layers(bar, display, width, "modern").whole
    missing = bar_rows(bar, width) + rows_above(bar, width) - len(whole)
    return np.pad(whole, ((missing, 0), (0, 0), (0, 0)))


def painted(
    penalty: Penalty | None = None,
    display: Display = DOWN,
    *,
    width: int = FULL,
    style: str = WORLD,
    flag: float = 9,
    name: float | None = 9,
    leaves: float | None = None,
) -> np.ndarray:
    """Return the bar with the flag on it, which is at rest unless told otherwise."""
    bar = BARS[style]
    penalty = penalty or Penalty()
    layers = draw_layers(bar, display, width, "modern")
    times = Times(flag, name, leaves=leaves)
    stage = Stage(bar, width, "modern", display, penalty, layers, None, times)
    return paint(below(display, width, style), stage)


def yellow(picture: np.ndarray) -> np.ndarray:
    """Return which pixels are yellow."""
    red, green, blue, solid = np.moveaxis(picture.astype(int), 2, 0)
    return (red > 150) & (green > 120) & (blue < 100) & (solid > 200)


def tab_of(picture: np.ndarray, side: str) -> np.ndarray:
    """Return what is above a team."""
    return picture[: -bar_rows(BARS[WORLD], FULL), TABS[side]]


def rows_of_letters(tab: np.ndarray) -> np.ndarray:
    """Return the rows of a tab that have something written on them."""
    inner = tab[:, 20:-20]
    dark = (inner[..., :3].max(axis=2) < 90) & (inner[..., 3] > 200)
    return np.flatnonzero(dark.any(axis=1))


@pytest.mark.parametrize("style", [WORLD, WORLD_PNFL])
def test_the_flag_comes_in_the_downs_box(style):
    plain = below(DOWN, style=style)
    assert np.array_equal(painted(style=style, flag=0, name=None), plain)
    rest = painted(style=style, flag=FLAG.flag, name=None)
    assert np.array_equal(rest, painted(style=style, name=None))
    assert (rest != painted(style=style, flag=FLAG.flag - 0.1, name=None)).any()
    box = rest[-60:-20, BOX]
    assert yellow(box).mean() > 0.8
    # The down is gone, and nothing else has changed.
    assert not (box[..., :3].min(axis=2) > 150).any()
    assert np.array_equal(rest[:, : BOX.start], plain[:, : BOX.start])


def test_a_down_is_pushed_out_ahead_of_its_box_and_a_week_with_it():
    week = dataclasses.replace(DOWN, down=None, to_go=None, week=4)

    def white_starts(display: Display) -> int:
        box = painted(display=display, flag=4 / 30, name=None)[-60:-20, BOX]
        return int(np.flatnonzero((box[..., :3].min(axis=2) > 200).any(axis=0))[0])

    def was(display: Display) -> int:
        box = below(display)[-60:-20, BOX]
        return int(np.flatnonzero((box[..., :3].min(axis=2) > 200).any(axis=0))[0])

    assert white_starts(DOWN) - was(DOWN) == pytest.approx(55, abs=1)
    assert white_starts(week) - was(week) == pytest.approx(10, abs=1)


@pytest.mark.parametrize(("side", "against_away"), [("away", True), ("home", False)])
def test_the_name_is_above_the_guilty_team(side, against_away):
    other = "home" if against_away else "away"
    penalty = Penalty("Offside", against_away)
    assert not painted(penalty, name=None)[: -bar_rows(BARS[WORLD], FULL)].any()
    shown = painted(penalty, name=FLAG.name)
    assert np.array_equal(shown, painted(penalty))
    assert yellow(tab_of(shown, side)[-30:]).mean() > 0.7
    assert not tab_of(shown, other).any()


def test_the_words_are_not_mirrored():
    away, home = (
        tab_of(painted(Penalty("Holding", is_away)), side)
        for side, is_away in (("away", True), ("home", False))
    )
    assert np.array_equal(away[:, 5:-5], home[:, 5:-5])


@pytest.mark.parametrize("penalty", [Penalty("Offside"), Penalty(against_away=True)])
def test_there_is_no_tab_without_a_team_or_a_name(penalty):
    assert np.array_equal(painted(penalty), painted())


def test_a_player_is_not_shown():
    player = Penalty("Offside", True, "Will", "Levis", "QB", 8)
    assert np.array_equal(painted(player), painted(OFFSIDE))


@pytest.mark.parametrize(
    ("name", "lines"),
    [
        ("", ()),
        ("Offside", ("OFFSIDE",)),
        ("False start", ("FALSE", "START")),
        ("Illegal use of hands", ("ILLEGAL USE", "OF HANDS")),
        ("Ineligible man downfield", ("INELIGIBLE MAN", "DOWNFIELD")),
    ],
)
def test_a_name_of_more_than_one_word_has_two_lines(name, lines):
    assert break_name(name) == lines


def test_the_tab_is_higher_for_two_lines():
    one, two = (
        int(yellow(tab_of(painted(Penalty(name, True)), "away")).any(axis=1).sum())
        for name in ("Offside", "False start")
    )
    assert one == pytest.approx(ONE_HIGH, abs=1)
    assert two == pytest.approx(TWO_HIGH, abs=1)


def test_only_a_name_that_is_too_long_is_smaller():
    room = TABS["away"].stop - TABS["away"].start - 2 * MARGIN
    fits = "H"
    while text_width(fits + "H", ONE_LINE) <= room:
        fits += "H"
    sizes = [
        len(rows_of_letters(tab_of(painted(Penalty(name, True)), "away")))
        for name in ("HH", fits, fits + "HHH")
    ]
    assert sizes[0] == sizes[1] > sizes[2]


def test_it_goes_away_and_leaves_the_next_down():
    plain = below(NEXT)
    started = painted(OFFSIDE, NEXT, leaves=0)
    assert np.array_equal(started, painted(OFFSIDE, NEXT))
    # Halfway the next down is on the left, and what is left of the flag on the right.
    half = painted(OFFSIDE, NEXT, leaves=10 / 30)[-60:-20, BOX]
    assert not yellow(half[:, :200]).any()
    assert yellow(half[:, 230:]).mean() > 0.5
    assert np.array_equal(painted(OFFSIDE, NEXT, leaves=FLAG.leaves), plain)


def test_the_tab_of_a_two_point_play_stays_beside_it():
    plain = below(TWO_POINT)
    assert tab_of(plain, "away").any()
    shown = painted(Penalty("Offside", False), TWO_POINT)
    assert np.array_equal(tab_of(shown, "away"), tab_of(plain, "away"))
    assert yellow(tab_of(shown, "home")[-30:]).mean() > 0.7


@pytest.mark.parametrize("width", [10, 480, 1500])
def test_it_runs_at_any_width(width):
    for part in range(0, 30, 3):
        seconds = part / 30
        for penalty in (OFFSIDE, Penalty("Illegal use of hands", False)):
            coming = painted(penalty, width=width, flag=seconds, name=seconds)
            going = painted(penalty, NEXT, width=width, leaves=seconds)
            assert coming.shape == going.shape == below(DOWN, width).shape
