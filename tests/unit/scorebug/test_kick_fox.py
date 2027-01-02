"""FOX's field goal tab beside the down's box, and its wide tab for the wind."""

import dataclasses
from typing import Any

import numpy as np
import pytest

from athc.scorebug.bars import BARS, draw_bar, draw_layers, has_box
from athc.scorebug.colors import Paint
from athc.scorebug.display import Display, FieldGoal, Play, Wind
from athc.scorebug.kick import parts
from athc.scorebug.kick.fox import KICK, paint
from athc.scorebug.kick.parts import Canvas, Stage, Times

FOX = BARS["fox"]
DOWN = Display("Carolina", 14, "Chicago", 7, 2, 597, 3, 3, 4, 9, 25, True)
HOME_BALL = dataclasses.replace(DOWN, away_has_ball=False)
# As wide as the plate, so that its places are those of the pictures.
FULL = 871
# The rows of the two boxes without their soft edges, and where the tab is for each
# side. Between the boxes is a gap.
ROWS = slice(3, 38)
TABS = {True: slice(371, 501), False: slice(370, 500)}
BOXES = {True: slice(84, 363), False: slice(508, 787)}
WIDE = slice(86, 786)
# The rows above the letters of both boxes.
PLAIN = slice(1, 5)
# Under the timeouts.
STRIPS = {True: slice(260, 350), False: slice(520, 610)}
STRIP_ROWS = slice(164, 167)
RIGHT_TEAM = pytest.mark.parametrize("by_away", [True, False])


def painted(
    yards: int | None = 46,
    *,
    by_away: bool = True,
    wind: Wind | None = None,
    display: Display | None = None,
    width: int = FULL,
    since: float | None = 9,
    leaves: float | None = None,
) -> np.ndarray:
    """Return the bar with the tab, or with the wind. Both are at rest unless told
    otherwise, and the team that kicks has the ball."""
    display = display or (DOWN if by_away else HOME_BALL)
    bar = np.asarray(draw_bar(FOX, display, width, "modern"))
    assert KICK.without is not None
    bare = draw_layers(FOX, KICK.without(display), width, "modern").whole
    times = Times(since, leaves), Times()
    tab, blows = times if wind is None else times[::-1]
    stage = Stage(
        *(FOX, width, "modern", display, FieldGoal(by_away, yards)),
        *(wind or Wind(0), tab, blows, bar),
        room=0,
        bare=bare,
    )
    canvas = Canvas(stage, KICK)
    paint(canvas, stage)
    return canvas.done()


def bar_of(picture: np.ndarray, width: int = FULL) -> np.ndarray:
    """Return the bar without the rows above it."""
    return picture[-len(np.asarray(draw_bar(FOX, DOWN, width, "modern"))) :]


def is_plain_bar(picture: np.ndarray, display: Display = DOWN) -> bool:
    """Tell whether it is the bar as it was. An empty pixel can have any color."""
    plain = np.asarray(draw_bar(FOX, display, FULL, "modern")).astype(int)
    under, seen = bar_of(picture).astype(int), plain[..., 3] > 20
    same = np.abs(under[..., 3] - plain[..., 3]).max() <= 2
    same = same and np.abs(under[seen] - plain[seen]).max() <= 2
    return same and not picture[: -len(plain)].any()


def color_of(picture: np.ndarray, place: tuple[slice, slice]) -> np.ndarray:
    """Return the color of a part of the bar that is mostly solid."""
    part = bar_of(picture)[place]
    assert np.median(part[..., 3]) > 250
    return np.median(part[..., :3], axis=(0, 1))


@RIGHT_TEAM
def test_the_tab_is_beside_the_downs_box_in_its_color(by_away):
    picture = painted(by_away=by_away)
    tab = color_of(picture, (PLAIN, TABS[by_away]))
    assert np.abs(tab - color_of(picture, (PLAIN, BOXES[by_away]))).max() <= 3
    # Further down a high logo can be there.
    assert not bar_of(picture)[:20, BOXES[not by_away], 3].any()
    gap = slice(364, 366) if by_away else slice(505, 507)
    assert bar_of(picture)[ROWS, gap, 3].max() < 100


def test_it_says_how_far_it_is():
    texts = [bar_of(painted(yards))[:20, TABS[True]] for yards in (18, 70, None)]
    for one, other in ((0, 1), (1, 2), (2, 0)):
        assert not np.array_equal(texts[one], texts[other])
    feet = [bar_of(painted(yards))[22:38, TABS[True]] for yards in (18, None)]
    assert np.array_equal(feet[0], feet[1])


@RIGHT_TEAM
def test_it_slides_out_of_the_downs_box_and_stays(by_away):
    display = DOWN if by_away else HOME_BALL
    assert is_plain_bar(painted(by_away=by_away, since=0), display)
    wides = []
    for picture in range(21):
        row = bar_of(painted(by_away=by_away, since=picture / 30))[1, :, 3] > 200
        wides.append(int(row[364:507].sum()))
        # It starts at the box, on whichever side that is.
        near = row[368:380] if by_away else row[491:503]
        assert near.all() or picture < 2
    assert wides == sorted(wides)
    assert wides[-1] > 130
    rest = painted(by_away=by_away, since=KICK.tab)
    assert np.array_equal(rest, painted(by_away=by_away))


@RIGHT_TEAM
def test_it_goes_back_behind_the_downs_box(by_away):
    display = DOWN if by_away else HOME_BALL
    start = painted(by_away=by_away, leaves=0)
    assert np.array_equal(start, painted(by_away=by_away))
    # Its text goes first, and is gone before the box is.
    half = bar_of(painted(by_away=by_away, leaves=5 / 30))[ROWS, TABS[by_away]]
    assert np.ptp(half[:, 15:-15, :3].astype(int), axis=(0, 1)).max() <= 2
    over = painted(by_away=by_away, leaves=KICK.tab_goes)
    assert is_plain_bar(over, display)


@pytest.mark.parametrize("color", [(255, 255, 255), (255, 182, 18), (165, 172, 175)])
def test_the_text_is_dark_on_a_light_color(monkeypatch, color):
    monkeypatch.setattr(parts, "paint_sides", lambda *_: (Paint(color),) * 2)
    tab = bar_of(painted())[ROWS, TABS[True], :3]
    assert np.abs(tab.astype(int) - color).max(axis=2).min() <= 1
    assert tab.max(axis=2).min() < 50


def test_the_wind_takes_the_place_of_the_downs_box():
    picture = painted(wind=Wind(12, "SW"))
    wide = color_of(picture, (slice(0, 8), WIDE))
    assert np.abs(wide - (21, 40, 50)).max() <= 1
    texts = [
        bar_of(painted(wind=wind))[ROWS, WIDE]
        for wind in (Wind(0), Wind(99, "NNW"), Wind(12), Wind(12, "SW"))
    ]
    assert len({text.tobytes() for text in texts}) == len(texts)
    # The clock and the scores are as they were.
    plain = np.asarray(draw_bar(FOX, DOWN, FULL, "modern"))
    assert np.array_equal(bar_of(picture)[60:140], plain[60:140])


@RIGHT_TEAM
def test_a_strip_tells_who_has_the_ball_meanwhile(by_away):
    # In the color of the box that is away.
    box = color_of(painted(by_away=by_away), (PLAIN, BOXES[by_away]))
    picture = painted(by_away=by_away, wind=Wind(12))
    strip = color_of(picture, (STRIP_ROWS, STRIPS[by_away]))
    assert np.abs(strip - box).max() <= 3
    assert bar_of(picture)[STRIP_ROWS, STRIPS[not by_away], 3].max() < 100


def test_without_a_ball_there_is_no_strip():
    kickoff = dataclasses.replace(DOWN, down=None, to_go=None, play=Play.KICKOFF)
    picture = bar_of(painted(wind=Wind(12), display=kickoff))
    plain = np.asarray(draw_bar(FOX, kickoff, FULL, "modern"))
    assert np.array_equal(picture[60:], plain[60:])


@RIGHT_TEAM
def test_the_wind_grows_after_the_box_has_sunk(by_away):
    wind, display = Wind(12, "SW"), DOWN if by_away else HOME_BALL
    assert is_plain_bar(painted(by_away=by_away, wind=wind, since=0), display)
    sinks = bar_of(painted(by_away=by_away, wind=wind, since=5 / 30))
    assert not sinks[:28, BOXES[by_away], 3].any()
    assert (sinks[34, BOXES[by_away], 3] > 250).all()
    wides = [
        int((bar_of(painted(wind=wind, since=picture / 30))[41, :, 3] > 200).sum())
        for picture in range(10, 19)
    ]
    assert wides == sorted(wides)
    assert wides[0] < 600 < 700 <= wides[-1]
    rest = painted(wind=wind, since=KICK.wind)
    assert np.array_equal(rest, painted(wind=wind))


@RIGHT_TEAM
def test_the_wind_goes_and_the_box_comes_back(by_away):
    wind, display = Wind(12, "SW"), DOWN if by_away else HOME_BALL
    start = painted(by_away=by_away, wind=wind, leaves=0)
    assert np.array_equal(start, painted(by_away=by_away, wind=wind))
    half = bar_of(painted(by_away=by_away, wind=wind, leaves=8 / 30))
    assert (half[34, BOXES[by_away], 3] > 250).all()
    assert not half[:28, WIDE, 3].any()
    over = painted(by_away=by_away, wind=wind, leaves=KICK.wind_goes)
    assert is_plain_bar(over, display)


def test_the_bar_for_the_wind_has_no_box():
    assert KICK.without is not None
    two_point = dataclasses.replace(DOWN, down=None, to_go=None, play=Play.TWO_POINT)
    for display in (DOWN, HOME_BALL, two_point):
        assert has_box(FOX, display)
        assert not has_box(FOX, KICK.without(display))


@pytest.mark.parametrize("width", [10, 1500, 1920])
@pytest.mark.parametrize("wind", [None, Wind(99, "NNW")])
def test_it_runs_at_any_width(width, wind):
    for seconds in (0, 0.05, 0.2, 0.4, 0.6):
        for by_away in (True, False):
            hows: list[dict[str, Any]] = [{"since": seconds}, {"leaves": seconds}]
            for how in hows:
                picture = painted(70, by_away=by_away, wind=wind, width=width, **how)
                assert picture.shape[1] == width
