"""Prime's touchdown graphic: a shield and lines of light, the word and the name."""

import dataclasses

import numpy as np
import pytest

from athc.scorebug.bars import BARS, PRIME, bar_rows, draw_bar
from athc.scorebug.display import Display, Touchdown
from athc.scorebug.touchdown.parts import Room, Scene
from athc.scorebug.touchdown.prime import GRAPHIC, MIDDLE, RATE, find_light, paint
from athc.scorebug.touchdown.show import rows_beyond

BAR = BARS[PRIME]
BEFORE = Display("Pittsburgh", 3, "Detroit", 0, 2, 490, 3, 3, 1, 10, 25, True)
AFTER = dataclasses.replace(BEFORE, away_points=9, down=None, to_go=None)
# As wide as the plate, so that its places are those of the pictures.
FULL = 893
BESIDE = 260
# In the pictures of a broadcast: the lines of light are all there, and all is at rest.
LINES, REST = 20, 90


def scene(
    picture: float,
    first: str = "",
    last: str = "",
    *,
    by_away: bool = True,
    width: int = FULL,
    beside: int = BESIDE,
    away: str = "Pittsburgh",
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


def white(picture: np.ndarray) -> np.ndarray:
    """Return which pixels are as white as the texts."""
    return (picture[..., :3].min(axis=2) > 225) & (picture[..., 3] > 240)


def name_of(picture: np.ndarray) -> np.ndarray:
    """Return the columns in which something white is where the name stands."""
    above, _ = rows_beyond(BAR, FULL)
    return np.flatnonzero(white(picture[above - 110 : above - 75]).any(axis=0))


def word_of(picture: np.ndarray) -> np.ndarray:
    """Return the columns in which something white is where TOUCHDOWN stands."""
    above, _ = rows_beyond(BAR, FULL)
    return np.flatnonzero(white(picture[above - 25 : above + 85]).any(axis=0))


def test_it_goes_from_the_old_bar_to_the_new_one():
    start, end = scene(0), scene(GRAPHIC.lasts * RATE)
    for each, bar in ((start, start.old), (end, end.new)):
        shown = paint(each)
        place = slice(each.room.top, each.room.top + len(bar))
        columns = slice(BESIDE, BESIDE + FULL)
        solid = bar[..., 3] > 200
        there = shown[place, columns].astype(int)
        assert np.abs(there - bar)[solid].max() <= 1
        shown[place, columns] = 0
        assert not shown.any()


def test_the_word_stands_in_the_middle_and_the_name_above_it():
    shown = paint(scene(REST, "Darnell", "Washington"))
    for columns in (word_of(shown), name_of(shown)):
        middle = (columns[0] + columns[-1]) / 2 - BESIDE
        assert middle == pytest.approx(MIDDLE, abs=12)
    assert not name_of(paint(scene(REST, away="Nowhere"))).size


def test_the_name_lights_up_letter_by_letter():
    above, _ = rows_beyond(BAR, FULL)
    lit = [
        int(white(paint(scene(picture, "Roman", "Wilson")))[: above - 75].sum())
        for picture in (29, 34, 39, 46)
    ]
    assert lit[0] == 0
    assert lit == sorted(lit)
    assert lit[1] < lit[3] / 2


def test_a_name_that_is_too_long_stays_in_its_room():
    long = name_of(paint(scene(REST, "Bartholomew", "Featherstonehaugh-Smythe")))
    word = word_of(paint(scene(REST)))
    assert long[0] > word[0] and long[-1] < word[-1]


@pytest.mark.parametrize(
    ("by_away", "strongest"),
    # The Steelers' own color is black, so theirs is the gold; the Lions' is blue.
    [(True, 0), (False, 2)],
)
def test_the_lines_have_the_liveliest_color_of_the_team(by_away, strongest):
    there = scene(LINES, by_away=by_away)
    shown = paint(there)[-30:, :BESIDE].reshape(-1, 4)
    lines = shown[shown[:, 3] > 250][:, :3].mean(axis=0)
    assert lines.argmax() == strongest == int(np.argmax(find_light(there)))


@pytest.mark.parametrize("team", ["Nowhere", "Las Vegas", "New Orleans", "Dallas"])
def test_the_light_is_always_bright(team):
    assert max(find_light(scene(0, away=team))) >= 160


@pytest.mark.parametrize("beside", [0, 25])
def test_a_bar_as_wide_as_the_picture_has_smaller_texts(beside):
    """Otherwise TOUCHDOWN is cut off, which the largest bars have the least room for."""
    for picture in (40, REST, 112):
        shown = paint(scene(picture, "Christian", "McCaffrey", beside=beside))
        columns = word_of(shown)
        assert columns[0] > 5
        assert columns[-1] < shown.shape[1] - 6


@pytest.mark.parametrize(("width", "beside"), [(200, 60), (1209, 355), (1920, 0)])
def test_it_runs_at_any_width(width, beside):
    for picture in range(0, 144, 6):
        scorers = ("", "", "Nowhere"), ("Amon-Ra", "St. Brown", "Dallas")
        for first, last, away in scorers:
            there = scene(picture, first, last, width=width, beside=beside, away=away)
            assert paint(there).shape == (there.room.rows, there.room.columns, 4)
