"""CBS's touchdown graphic: the neon word, the plate with the name, and the bar."""

import dataclasses

import numpy as np
import pytest

from athc.scorebug.bars import BARS, bar_rows, draw_bar
from athc.scorebug.colors import to_lab
from athc.scorebug.display import Display, Touchdown
from athc.scorebug.touchdown.cbs import GRAPHIC, LIGHTEST, RATE, find_glass, paint
from athc.scorebug.touchdown.parts import Room, Scene
from athc.scorebug.touchdown.show import rows_beyond

BAR = BARS["cbs"]
BEFORE = Display("Tennessee", 13, "Cincinnati", 21, 3, 467, 3, 3, 1, 0, 38, True)
AFTER = dataclasses.replace(BEFORE, away_points=19, down=None, to_go=None)
# As wide as the plate, in a picture as wide as the game's is beside it.
FULL, BESIDE = 814, 300
# In the pictures of a broadcast: the word is there by itself, and it is all lit with
# the name in front of it, and all is dark again.
WORD, LIT, DARK = 48, 70, 88


def scene(
    picture: float,
    first: str = "",
    last: str = "",
    *,
    by_away: bool = True,
    width: int = FULL,
    beside: int = BESIDE,
    away: str = "Tennessee",
) -> Scene:
    """Return what the graphic is painted with at one picture of a broadcast."""
    before, after = (
        dataclasses.replace(each, away_name=away) for each in (BEFORE, AFTER)
    )
    old, new = (
        np.asarray(draw_bar(BAR, each, width, "modern")) for each in (before, after)
    )
    above, below = rows_beyond(BAR, width)
    rows = above + bar_rows(BAR, width) + below
    room = Room(width + 2 * beside, rows, beside, above)
    touchdown = Touchdown(by_away, first, last)
    return Scene(BAR, width, "modern", room, after, touchdown, old, new, picture / RATE)


def near(picture: np.ndarray, color: tuple[int, int, int], most: int) -> np.ndarray:
    """Return which solid pixels have about this color."""
    away = np.abs(picture[..., :3].astype(int) - color).max(axis=2)
    return (away <= most) & (picture[..., 3] > 240)


def name_of(picture: np.ndarray) -> np.ndarray:
    """Return the columns in which something white is in the rows of the name."""
    # Its letters are between these parts of the picture's height.
    rows = slice(round(len(picture) * 0.64), round(len(picture) * 0.72))
    return np.flatnonzero(near(picture[rows], (255, 255, 255), 40).any(axis=0))


def test_it_goes_from_the_old_bar_to_the_new_one():
    start, end = scene(0), scene(GRAPHIC.lasts * RATE)
    for each, bar in ((start, start.old), (end, end.new)):
        shown = paint(each)
        place = slice(each.room.top, each.room.top + len(bar))
        columns = slice(BESIDE, BESIDE + FULL)
        solid = bar[..., 3] > 200
        there = shown[place, columns].astype(int)
        assert np.abs(there - bar)[solid].max() <= 2
        shown[place, columns] = 0
        assert not shown.any()


@pytest.mark.parametrize("by_away", [True, False])
def test_the_word_stands_in_the_middle_in_the_color_of_the_team(by_away):
    there = scene(WORD, by_away=by_away)
    shown = paint(there)
    # Above the bar, where the color at the foot does not reach.
    glass = near(shown[: there.room.top + 40], find_glass(there), 30)
    columns = np.flatnonzero(glass.any(axis=0))
    middle = BESIDE + FULL / 2
    assert (columns[0] + columns[-1]) / 2 == pytest.approx(middle, abs=12)
    assert columns[-1] - columns[0] > shown.shape[1] * 0.8


def test_the_word_lights_up_and_gets_dark_again():
    white = [
        int(near(paint(scene(picture)), (255, 255, 255), 25).sum())
        for picture in (WORD, 57, LIT, DARK)
    ]
    assert white[0] < white[1] < white[2]
    assert white[3] < white[1]


def test_the_plate_is_only_there_with_a_name():
    dark = [
        int(near(paint(scene(DARK, *name)), (12, 12, 12), 22).sum())
        for name in (("", ""), ("", "Pollard"), ("Tony", "Pollard"))
    ]
    assert dark[0] < dark[1] / 20
    assert dark[2] > dark[0] * 20


@pytest.mark.parametrize(
    "name",
    [
        ("Tony", "Pollard"),
        ("", "Pollard"),
        ("Bartholomew", "Featherstonehaugh-Smythe-Worthington"),
    ],
)
def test_a_name_stays_in_the_middle_of_its_plate(name):
    shown = paint(scene(DARK, *name))
    half = shown.shape[1] // 2
    # Without the letters of the word beside the plate, whose end is at 406 of 1920.
    reach = round(shown.shape[1] * 400 / 1920)
    columns = name_of(shown[:, half - reach : half + reach])
    assert columns[0] > 10 and columns[-1] < 2 * reach - 10
    assert (columns[0] + columns[-1]) / 2 == pytest.approx(reach, abs=6)


@pytest.mark.parametrize(
    "team", ["Nowhere", "Las Vegas", "New Orleans", "Dallas", "Indianapolis"]
)
def test_the_glass_is_never_as_light_as_its_light(team):
    there = scene(0, away=team)
    assert to_lab(find_glass(there))[0] <= LIGHTEST


@pytest.mark.parametrize("beside", [0, 25])
def test_a_bar_as_wide_as_the_picture_has_a_smaller_word(beside):
    """Otherwise TOUCHDOWN is cut off, which the largest bars have the least room for."""
    shown = paint(scene(LIT, "Christian", "McCaffrey", beside=beside))
    columns = np.flatnonzero(near(shown, (255, 255, 255), 25)[:-8].any(axis=0))
    assert columns[0] > 5
    assert columns[-1] < shown.shape[1] - 6


@pytest.mark.parametrize(
    ("width", "beside"), [(10, 4), (200, 74), (1105, 407), (1920, 0)]
)
def test_it_runs_at_any_width(width, beside):
    for picture in range(0, 182, 6):
        scorers = ("", "", "Nowhere"), ("Amon-Ra", "St. Brown", "Dallas")
        for first, last, away in scorers:
            there = scene(picture, first, last, width=width, beside=beside, away=away)
            assert paint(there).shape == (there.room.rows, there.room.columns, 4)
