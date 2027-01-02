"""CBS's field goal tab and its strip with the wind."""

import dataclasses
from typing import Any

import numpy as np
import pytest

from athc.scorebug.bars import BARS, bar_rows, draw_layers, paint_sides
from athc.scorebug.display import Display, FieldGoal, Wind
from athc.scorebug.kick.cbs import KICK, TAB_DARKER
from athc.scorebug.kick.parts import Canvas, Stage, Times

FOURTH = Display("Tennessee", 14, "Cincinnati", 7, 2, 597, 4, 6, 1, 10, 25, True)
# As wide as the plate, so that its places are those of the pictures.
FULL = 814
SIDES = {"away": slice(3, 260), "home": slice(555, 811)}
WINDY = Wind(12, "SW")
GONE = Times()
REST = Times(9)


def plain(display: Display = FOURTH, width: int = FULL) -> np.ndarray:
    """Return the bar without any of it, with the rows above it that it needs."""
    bar = BARS["cbs"]
    whole = draw_layers(bar, display, width, "modern").whole
    return Canvas(stage_of(whole, display, width), KICK).fit(whole).astype(np.uint8)


def stage_of(whole: np.ndarray, display: Display, width: int, **own) -> Stage:
    """Return a stage on which nothing is, but for what is told."""
    stage = Stage(
        BARS["cbs"],
        width,
        "modern",
        display,
        FieldGoal(True, 46),
        WINDY,
        GONE,
        GONE,
        whole,
        room=0,
    )
    return dataclasses.replace(stage, **own)


def painted(display: Display = FOURTH, width: int = FULL, **own) -> np.ndarray:
    """Return the bar with what the stage is told to have on it."""
    whole = draw_layers(BARS["cbs"], display, width, "modern").whole
    stage = stage_of(whole, display, width, **own)
    canvas = Canvas(stage, KICK)
    KICK.paint(canvas, stage)
    return canvas.done()


def above(picture: np.ndarray, width: int = FULL) -> np.ndarray:
    """Return what is above the bar."""
    return picture[: -bar_rows(BARS["cbs"], width)]


@pytest.mark.parametrize("part", ["tab", "blows"])
def test_it_comes_out_of_the_bar_and_goes_back_into_it(part):
    def at(times: Times) -> np.ndarray:
        how: dict[str, Any] = {part: times}
        return painted(**how)

    comes = {"tab": KICK.tab, "blows": KICK.wind}[part]
    goes = {"tab": KICK.tab_goes, "blows": KICK.wind_goes}[part]
    assert np.array_equal(at(Times(0)), plain())
    rest = at(Times(comes))
    assert np.array_equal(rest, at(REST))
    assert (rest != at(Times(comes - 0.05))).any()
    assert np.array_equal(rest, at(Times(9, 0)))
    # It gets lower and lower, and is never above its place.
    rows = [
        int((above(at(Times(9, goes * share)))[..., 3] > 0).any(1).sum())
        for share in (0, 0.4, 0.7, 0.9)
    ]
    assert rows == sorted(rows, reverse=True)
    assert rows[0] > rows[-1] > 0
    assert np.array_equal(at(Times(9 + goes, goes)), plain())


@pytest.mark.parametrize(("side", "by_away"), [("away", True), ("home", False)])
def test_the_tab_is_above_the_team_that_kicks_in_its_color(side, by_away):
    shown = above(painted(tab=REST, field_goal=FieldGoal(by_away, 46)))
    other = "home" if by_away else "away"
    assert not shown[:, SIDES[other]].any()
    tab = shown[-30:, SIDES[side]]
    assert tab[..., 3].min() > 150
    paint = paint_sides(BARS["cbs"], FOURTH, "modern")[0 if by_away else 1]
    wanted = [each * TAB_DARKER for each in paint.color]
    assert np.median(tab[..., :3], axis=(0, 1)) == pytest.approx(wanted, abs=2)


def test_the_letters_come_after_the_empty_tab():
    def brightest(since: float) -> int:
        tab = above(painted(tab=Times(since)))[-20:, SIDES["away"]]
        return int(tab[..., :3].min(axis=2).max())

    empty, weak, strong, rest = (brightest(each / 30) for each in (4, 8, 11, 15))
    assert empty < weak < strong < rest
    assert rest > 240


@pytest.mark.parametrize("yards", [18, 70])
def test_each_distance_has_room(yards):
    tab = above(painted(tab=REST, field_goal=FieldGoal(True, yards)))[-30:, :260]
    used = np.flatnonzero((tab[..., :3].min(axis=2) > 200).any(axis=0))
    assert used[0] > 15
    assert used[-1] < 245


@pytest.mark.parametrize(
    ("name", "is_dark"), [("Kansas City", True), ("Tennessee", False), ("", False)]
)
def test_a_light_team_has_dark_letters(name, is_dark):
    display = dataclasses.replace(FOURTH, away_name=name, home_name="Denver")
    tab = above(painted(display, tab=REST))[-32:-8, SIDES["away"]]
    light = tab[..., :3].mean(axis=2)
    ground = float(np.median(light))
    furthest = light.flat[np.argmax(np.abs(light - ground))]
    assert (furthest < ground) == is_dark
    assert abs(furthest - ground) > 90


def test_the_wind_is_on_a_strip_above_both_teams():
    shown = above(painted(blows=REST))
    assert (shown[-45:, 20:790, 3] > 200).all()
    calm = above(painted(blows=REST, wind=Wind(12)))
    assert (calm != shown).any()
    # It is alone on the strip, in its middle.
    written = np.flatnonzero((shown[-35:-15, :, :3].min(axis=2) > 200).any(axis=0))
    left, right = written[0], FULL - 1 - written[-1]
    assert left > 250
    assert left == pytest.approx(right, abs=3)


def test_the_tab_lies_on_a_strip_that_is_still_there():
    strip, tab = above(painted(blows=REST)), above(painted(tab=REST))
    both = above(painted(tab=REST, blows=REST))
    assert np.array_equal(both[:, 300:], strip[:, 300:])
    assert np.array_equal(both[:10, 20:250], strip[:10, 20:250])
    letters = tab[-30:, 20:250, :3].min(axis=2) > 240
    assert (both[-30:, 20:250, :3].min(axis=2)[letters] > 235).all()
    assert (both[-30:, 20:250, 3] >= tab[-30:, 20:250, 3]).all()


def test_chevrons_in_the_teams_colors_run_outward_before_the_words():
    ground = above(painted(blows=REST))[-45:, 20:400].astype(int)

    def blue(picture: int) -> np.ndarray:
        strip = above(painted(blows=Times(picture / 30)))[-25:, 20:400].astype(int)
        return np.flatnonzero((strip[..., 2] - strip[..., 0] > 80).any(axis=0))

    early, late = blue(6), blue(12)
    assert len(early) > 20
    assert late[0] < early[0]
    assert late[-1] < early[-1]
    assert not (ground[..., 2] - ground[..., 0] > 80).any()


@pytest.mark.parametrize("wind", [Wind(0), Wind(99, "WSW")])
@pytest.mark.parametrize("width", [10, 1107, 1920])
def test_it_runs_at_any_width(width, wind):
    size = plain(width=width).shape
    for part in range(0, 31, 6):
        times = Times(part / 30), Times(9, part / 60)
        for each in times:
            kicks = FieldGoal(part % 4 == 0, 18 + part)
            tab = painted(width=width, tab=each, field_goal=kicks)
            strip = painted(width=width, blows=each, wind=wind)
            assert tab.shape == strip.shape == size
