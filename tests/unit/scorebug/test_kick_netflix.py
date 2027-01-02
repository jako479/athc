"""Netflix's field goal tab: a box beside the bar with the distance, and the kicker."""

import dataclasses

import numpy as np
import pytest

from athc.scorebug.bars import BARS, bar_rows, draw_bar
from athc.scorebug.colors import to_lab
from athc.scorebug.display import Display, FieldGoal, Wind
from athc.scorebug.kick.netflix import (
    END,
    FAR,
    FOOT,
    KICK,
    LEAST_GAP,
    LEAST_TEXT,
    NAME,
    NAME_NARROWEST,
    NAME_WIDE,
    PILL_TOP,
    TEXT,
    TEXT_WIDE,
    TOP,
    find_colors,
    find_fit,
    find_name,
    narrow,
    paint,
)
from athc.scorebug.kick.parts import Canvas, Stage, Times
from athc.scorebug.penalty.parts import text_width

DOWN = Display("Buffalo", 10, "Denver", 9, 4, 788, 4, 18, 3, 3, 8, True)
BAR = BARS["netflix"]
# As wide as the plate, so that its places are those of the pictures.
FULL = 886
# How much is free beside the bar at its usual size, and where there is none.
USUAL, NONE = 264, 0


def make_stage(
    display: Display = DOWN,
    *,
    by_away: bool = True,
    last_name: str = "Bass",
    yards: int = 39,
    since: float | None = 9,
    leaves: float | None = None,
    room: float = KICK.reach,
    width: int = FULL,
) -> Stage:
    """Return what a tab is painted with, which is at rest unless told otherwise."""
    return Stage(
        BAR,
        width,
        "modern",
        display,
        FieldGoal(by_away, yards, "Tyler", last_name),
        Wind(0),
        Times(since, leaves),
        Times(),
        np.asarray(draw_bar(BAR, display, width, "modern")),
        room,
    )


def painted(display: Display = DOWN, **how) -> np.ndarray:
    """Return the bar with the tab."""
    stage = make_stage(display, **how)
    canvas = Canvas(stage, KICK)
    paint(canvas, stage)
    return canvas.done()


def plain(**how) -> np.ndarray:
    """Return the same without a tab."""
    how["since"] = None
    return painted(**how)


def side_of(picture: np.ndarray, by_away: bool) -> np.ndarray:
    """Return what is beside the bar on a team's side."""
    beside = (picture.shape[1] - FULL) // 2
    return picture[:, :beside] if by_away else picture[:, beside + FULL :]


def box_of(picture: np.ndarray) -> tuple[int, int, int, int]:
    """Return the first and the last column, and row, of what is solid there."""
    solid = picture[..., 3] > 240
    columns, rows = np.flatnonzero(solid.any(axis=0)), np.flatnonzero(solid.any(axis=1))
    return columns[0], columns[-1], rows[0], rows[-1]


def contrast(one: tuple[int, int, int], other: tuple[int, int, int]) -> float:
    """Return how much lighter one color is than the other."""
    return abs(float(to_lab(one)[0] - to_lab(other)[0]))


@pytest.mark.parametrize("room", [KICK.reach, USUAL, NONE])
@pytest.mark.parametrize("by_away", [True, False])
def test_it_comes_stays_and_goes(by_away, room):
    how = {"by_away": by_away, "room": room}
    bar = plain(**how)
    assert np.array_equal(painted(since=0, **how), bar)
    rest = painted(since=KICK.tab, **how)
    assert np.array_equal(rest, painted(since=60, **how))
    assert (rest != painted(since=KICK.tab / 2, **how)).any()
    assert np.array_equal(painted(leaves=0, **how), rest)
    assert np.array_equal(painted(leaves=KICK.tab_goes, **how), bar)


@pytest.mark.parametrize("by_away", [True, False])
def test_it_is_beside_the_team_that_kicks(by_away):
    picture = painted(by_away=by_away)
    shown = side_of(picture, by_away)
    assert not side_of(picture, not by_away).any()
    left, right, top, foot = box_of(shown)
    assert right - left == pytest.approx(FAR - 28, abs=2)
    above = len(picture) - bar_rows(BAR, FULL)
    assert (top - above, foot - above) == pytest.approx((PILL_TOP, FOOT), abs=2)
    # The Bills' red, or the Broncos' navy.
    red, _, blue, _ = shown[above + 66, left + 20 : right - 20].mean(axis=0)
    assert (red > 100 > blue) if by_away else (blue > 40 > red)


def test_it_grows_out_of_the_bar():
    wide = [
        int((side_of(painted(since=step / 30), True)[..., 3] > 20).any(axis=0).sum())
        for step in range(1, 14, 2)
    ]
    assert wide == sorted(wide)
    assert wide[0] < 80
    assert wide[-1] > 340


def test_a_kicker_who_is_not_known_has_no_pill():
    shown = side_of(painted(last_name=""), True)
    above = len(shown) - bar_rows(BAR, FULL)
    assert not (shown[: above + int(TOP) - 2, :, 3] > 100).any()


@pytest.mark.parametrize(
    ("first", "last", "name"),
    [
        ("Tyler", "Bass", "T. BASS"),
        ("", "Bass", "BASS"),
        ("Tyler", "", ""),
        ("", "", ""),
        ("Ka'imi", "St. Brown", "K. ST. BROWN"),
    ],
)
def test_the_kicker_has_one_letter_of_his_first_name(first, last, name):
    assert find_name(first, last) == name


def test_a_long_name_is_narrower_and_only_then_smaller():
    def fit(name: str) -> tuple[float, float]:
        letters = narrow(name, NAME, NAME_WIDE, NAME_NARROWEST)
        assert text_width(name, letters) <= NAME_WIDE + 0.5
        return letters.height, letters.width

    assert fit("T. BASS") == (NAME.height, NAME.width)
    height, width = fit("C. BOSWELL")
    assert height == NAME.height
    assert width < NAME.width
    assert fit("S. " + "W" * 30)[0] < NAME.height


def test_with_less_room_it_gets_smaller_but_never_leaves_the_picture():
    fits = {room: find_fit(room) for room in range(NONE, int(KICK.reach) + 1)}
    beside = {room: fit for room, fit in fits.items() if not fit.is_above}
    for room, fit in beside.items():
        assert fit.far <= room - END
        assert fit.gap >= LEAST_GAP
        assert fit.text_wide >= LEAST_TEXT * TEXT_WIDE
    for name in ("gap", "far", "text_wide"):
        values = [getattr(fit, name) for fit in beside.values()]
        assert values == sorted(values)
    assert USUAL in beside
    assert fits[NONE].is_above


def test_every_distance_fits_in_its_box():
    for room in (KICK.reach, USUAL):
        fit = find_fit(room)
        for yards in range(18, 71):
            text = f"{yards} YD ATTEMPT"
            letters = narrow(text, TEXT, fit.text_wide, 100)
            assert text_width(text, letters) <= fit.text_wide + 0.5


@pytest.mark.parametrize("by_away", [True, False])
def test_without_room_it_is_above_the_team_that_kicks(by_away):
    picture = painted(by_away=by_away, room=NONE)
    assert picture.shape[1] == FULL
    above = picture[: len(picture) - bar_rows(BAR, FULL)]
    left, right, _, _ = box_of(above)
    assert right < FULL / 2 if by_away else left > FULL / 2


@pytest.mark.parametrize(
    "city",
    ["New Orleans", "Tennessee", "Pittsburgh", "Las Vegas", "Green Bay", "Nowhere"],
)
def test_any_team_can_be_read(city):
    display = dataclasses.replace(DOWN, away_name=city)
    colors = find_colors(make_stage(display))
    assert contrast(colors.box, (240, 236, 230)) > 40
    assert contrast(colors.pill, colors.name) > 35
    assert contrast(colors.pill, colors.box) > 8


def test_the_pill_has_the_color_that_the_box_does_not_have():
    # The Bills are red on Netflix, which is the second one of their two colors.
    bills = find_colors(make_stage())
    assert bills.box[0] > 150
    assert bills.pill[2] > 150 > bills.pill[0]
    broncos = find_colors(make_stage(by_away=False))
    assert broncos.pill[0] > 200


@pytest.mark.parametrize("width", [10, 1920])
@pytest.mark.parametrize("room", [KICK.reach, USUAL, NONE])
def test_it_runs_at_any_width(width, room):
    for part in range(0, 26, 3):
        for by_away in (True, False):
            how = {"by_away": by_away, "width": width, "room": room}
            coming = painted(since=part / 30, **how)
            going = painted(leaves=part / 30, **how)
            assert coming.shape == going.shape == plain(**how).shape
