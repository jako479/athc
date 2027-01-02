"""NBC's field goal tab beside its bar, and its dome with the wind above the clock."""

import dataclasses

import numpy as np
import pytest

from athc.scorebug.bars import BARS, bar_rows, draw_bar
from athc.scorebug.display import Display, FieldGoal, Wind
from athc.scorebug.kick.nbc import KICK, paint
from athc.scorebug.kick.parts import Canvas, Stage, Times

DOWN = Display("Detroit", 14, "Kansas City", 7, 2, 603, 3, 2, 4, 6, 8, True)
# As wide as the plate, so that its places are those of the pictures.
FULL = 962
NBC = BARS["nbc"]
ROWS = bar_rows(NBC, FULL)
# The room that the bar has beside it at its usual size.
USUAL = 283
REST = Times(9)
NONE = Times()
# Rows and columns of the bar itself: some of its rows below the edge line, the circle
# with the clocks, and the dome above it.
LOW = slice(-100, -45)
CIRCLE = slice(400, 563)
DOME = slice(199, 764)


def below(display: Display = DOWN, width: int = FULL) -> np.ndarray:
    """Return the bar without any of it."""
    return np.asarray(draw_bar(NBC, display, width, "modern"))


def painted(
    tab: Times = NONE,
    blows: Times = NONE,
    *,
    by_away: bool = True,
    yards: int = 46,
    speed: int = 12,
    display: Display = DOWN,
    width: int = FULL,
    room: float = KICK.reach,
) -> np.ndarray:
    """Return the bar with the tab and the wind, by how long each has been there."""
    stage = Stage(
        NBC,
        width,
        "modern",
        display,
        FieldGoal(by_away, yards),
        Wind(speed),
        tab,
        blows,
        below(display, width),
        room,
    )
    canvas = Canvas(stage, KICK)
    paint(canvas, stage)
    return canvas.done()


def parts(picture: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return what is left of the bar, the bar with what is above it, and the rest."""
    left = (picture.shape[1] - FULL) // 2
    return picture[:, :left], picture[:, left : left + FULL], picture[:, left + FULL :]


def solid(picture: np.ndarray) -> np.ndarray:
    return picture[..., 3] > 200


def text_rows(part: np.ndarray, ink: tuple[int, int, int]) -> int:
    """Return how high what is written in about this color is."""
    far = np.abs(part[..., :3].astype(int) - ink).max(axis=2)
    return int(((far < 30) & solid(part)).sum(axis=1).astype(bool).sum())


@pytest.mark.parametrize(
    ("tab", "blows"),
    [
        (Times(0), NONE),
        (NONE, Times(0)),
        (Times(9, KICK.tab_goes), NONE),
        (NONE, Times(9, KICK.wind_goes)),
        (Times(9, KICK.tab_goes), Times(9, KICK.wind_goes)),
    ],
)
@pytest.mark.parametrize("room", [0, USUAL, KICK.reach])
def test_the_bar_is_as_it_was_before_and_after(tab, blows, room):
    shown = painted(tab, blows, room=room)
    beside = (shown.shape[1] - FULL) // 2
    plain = np.zeros_like(shown)
    plain[-ROWS:, beside : beside + FULL] = below()
    visible = (shown[..., 3] > 0) | (plain[..., 3] > 0)
    assert np.abs(shown.astype(int) - plain)[visible].max() <= 1


@pytest.mark.parametrize("by_away", [True, False])
@pytest.mark.parametrize("room", [USUAL, KICK.reach])
def test_the_tab_is_beside_the_team_that_kicks_in_its_color(by_away, room):
    left, bar, right = parts(painted(Times(KICK.tab), by_away=by_away, room=room))
    tab, other = (left, right) if by_away else (right, left)
    assert solid(tab).any(axis=0).mean() > 0.95
    assert not other[..., 3].any()
    red, _, blue = tab[LOW][solid(tab[LOW])][:, :3].mean(axis=0)
    assert (blue > red) == by_away
    # Only the clocks are smaller on the bar itself, and nothing is above it.
    assert not bar[:-ROWS, CIRCLE.stop :].any()
    assert np.array_equal(bar[LOW, 110 : CIRCLE.start], below()[LOW, 110:400])


def test_it_stays_as_it_is_once_it_has_come():
    for room in (0, USUAL):
        rest = painted(Times(KICK.tab), Times(KICK.wind), room=room)
        assert np.array_equal(rest, painted(REST, REST, room=room))
        before = painted(Times(KICK.tab - 0.3), Times(KICK.wind), room=room)
        assert (rest != before).any()


def test_the_text_gets_smaller_with_less_room():
    sizes = []
    for room in (KICK.reach, USUAL, 215):
        left, _, _ = parts(painted(REST, room=room))
        sizes.append(text_rows(left[LOW], (222, 241, 252)))
    assert sizes[0] > sizes[1] > sizes[2] > 15


@pytest.mark.parametrize("by_away", [True, False])
@pytest.mark.parametrize("room", [0, 100])
def test_without_room_it_is_above_the_outer_part_of_the_half(by_away, room):
    left, bar, right = parts(painted(REST, REST, by_away=by_away, room=room))
    assert not left[..., 3].any()
    assert not right[..., 3].any()
    above = bar[:-ROWS]
    ends = above[:, : DOME.start - 1], above[:, DOME.stop + 1 :]
    assert solid(ends[0]).mean() > 0.3 if by_away else not ends[0][..., 3].any()
    assert solid(ends[1]).mean() > 0.3 if not by_away else not ends[1][..., 3].any()
    # It is where it is with or without the wind.
    alone = parts(painted(REST, by_away=by_away, room=room))[1][:-ROWS]
    columns = slice(0, DOME.start - 1) if by_away else slice(DOME.stop + 1, None)
    assert np.array_equal(alone[:, columns], above[:, columns])


def test_the_tab_spreads_from_the_logo_outward():
    _, _, right = parts(painted(Times(16 / 30), by_away=False))
    there = right[-90:-50, :, 3].astype(float).mean(axis=0)
    assert there[10:110].mean() > 2 * there[190:290].mean() > 0


@pytest.mark.parametrize(
    "team", ["New England", "Cincinnati", "New Orleans", "Nowhere"]
)
def test_the_distance_can_be_read_on_every_team(team):
    display = dataclasses.replace(DOWN, home_name=team)
    _, _, right = parts(painted(REST, by_away=False, display=display))
    text = right[-90:-55, 20:310, :3].astype(float).mean(axis=2)
    dark, light = np.percentile(text, [3, 97])
    assert light - dark > 90


def test_the_wind_is_above_the_clocks():
    plain = below()
    left, bar, right = parts(painted(blows=Times(KICK.wind)))
    assert not left[..., 3].any()
    assert not right[..., 3].any()
    above = bar[: -ROWS + 20]
    assert solid(above[:, DOME]).mean() > 0.7
    assert not above[:-20, : DOME.start - 1].any()
    assert not above[:-20, DOME.stop + 1 :].any()
    assert np.array_equal(bar[LOW, CIRCLE.stop :], plain[LOW, CIRCLE.stop :])
    assert (bar[LOW, CIRCLE] != plain[LOW, CIRCLE]).any()


def test_the_dome_opens_from_the_middle_and_goes_from_there():
    middle, end = slice(300, 400), slice(230, 260)
    opening = parts(painted(blows=Times(8.2 / 30)))[1][10:40]
    assert solid(opening[:, 420:540]).mean() > 0.9
    assert opening[:, end, 3].mean() < 60
    going = parts(painted(blows=Times(9, 12 / 30)))[1][10:40]
    assert going[:, middle, 3].mean() < 60 < going[:, end, 3].mean()


@pytest.mark.parametrize("width", [10, 400, 1920])
@pytest.mark.parametrize("room", [0, USUAL])
def test_it_runs_at_any_width(width, room):
    for picture in range(0, 30, 3):
        seconds = picture / 30
        for by_away, yards, speed in ((True, 18, 0), (False, 70, 99)):
            for times in (Times(seconds), Times(9, seconds)):
                shown = painted(
                    times,
                    times,
                    by_away=by_away,
                    yards=yards,
                    speed=speed,
                    width=width,
                    room=room,
                )
                assert shown.shape[1] >= width


@pytest.mark.parametrize("by_away", [True, False])
@pytest.mark.parametrize("width", [700, FULL, 1920])
def test_the_tab_above_the_bar_leaves_no_line_beyond_its_end(by_away, width):
    """The bar hides the foot of it, but for a bit beyond the bar's own end."""
    plain = below(width=width)
    edge = round(33 * width / FULL)
    empty = plain[edge:, :, 3] == 0
    # The circle in the middle is smaller meanwhile.
    empty[:, round(width * 0.3) : round(width * 0.7)] = False
    for picture in range(17, 29):
        going = Times(9, picture / 30)
        shown = painted(going, by_away=by_away, width=width, room=0)[-len(plain) :]
        assert not shown[edge:, :, 3][empty].any()
