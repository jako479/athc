"""NBC's touchdown graphic: out of the circle, the word, the name, and the bar again."""

import dataclasses

import numpy as np
import pytest

from athc.scorebug.bars import BARS, bar_rows, draw_layers
from athc.scorebug.display import Display, Touchdown
from athc.scorebug.touchdown.nbc import GRAPHIC
from athc.scorebug.touchdown.parts import Room, Scene
from athc.scorebug.touchdown.show import rows_beyond

NBC = BARS["nbc"]
# As wide as the plate, so that its places are those of the pictures.
FULL = 962
BESIDE = 100
BEFORE = Display("Detroit", 10, "Minnesota", 7, 3, 654, 3, 3, 3, 2, 40, True)
LIONS = Touchdown(True, "Jahmyr", "Gibbs")
VIKINGS = Touchdown(False, "Justin", "Jefferson")
# While all of it stands still.
STILL = 3.0


def painted(
    seconds: float,
    touchdown: Touchdown = LIONS,
    *,
    before: Display = BEFORE,
    width: int = FULL,
) -> tuple[np.ndarray, Scene]:
    """Return the graphic at a moment, and what it is painted with."""
    points = "away_points" if touchdown.by_away else "home_points"
    after = dataclasses.replace(before, down=None, to_go=None, **{points: 16})
    above, below = rows_beyond(NBC, width)
    rows = above + bar_rows(NBC, width) + below
    old, new = (
        draw_layers(NBC, each, width, "modern").whole for each in (before, after)
    )
    room = Room(width + 2 * BESIDE, rows, BESIDE, above)
    scene = Scene(NBC, width, "modern", room, after, touchdown, old, new, seconds)
    return GRAPHIC.paint(scene), scene


def alone(scene: Scene, bar: np.ndarray) -> np.ndarray:
    """Return an empty picture with only this bar in it."""
    room = scene.room
    picture = np.zeros((room.rows, room.columns, 4), np.uint8)
    rows = slice(room.top, room.top + len(bar))
    picture[rows, room.left : room.left + scene.width] = bar
    return picture


def seen(picture: np.ndarray) -> np.ndarray:
    """Return the picture on black, where hidden colors do not count."""
    return picture[..., :3] * (picture[..., 3:] / 255)


def name_of(touchdown: Touchdown, before: Display = BEFORE) -> np.ndarray:
    """Return which pixels above the word are the white of a name."""
    picture, scene = painted(STILL, touchdown, before=before)
    above = picture[: scene.room.top - 12].astype(int)
    return (above[..., :3].min(axis=2) > 235) & (above[..., 3] > 250)


def test_it_goes_from_the_old_bar_to_the_new_one():
    start, scene = painted(0)
    assert np.abs(seen(start) - seen(alone(scene, scene.old))).max() <= 3
    end, scene = painted(GRAPHIC.lasts)
    assert np.abs(seen(end) - seen(alone(scene, scene.new))).max() <= 3
    # It begins and ends without a jump, but for a few pixels around the circle.
    for bar, seconds in ((start, 0.001), (end, GRAPHIC.lasts - 0.001)):
        near, _ = painted(seconds)
        other = np.abs(seen(near) - seen(bar)).max(axis=2) > 12
        assert other.sum() < 150


@pytest.mark.parametrize(
    ("touchdown", "strongest", "weakest"), [(LIONS, 2, 0), (VIKINGS, 0, 2)]
)
def test_the_word_is_in_a_color_of_the_team(touchdown, strongest, weakest):
    picture, scene = painted(STILL, touchdown)
    # The word goes from a little above the bar to its foot.
    word = picture[scene.room.top : scene.room.top + 98, BESIDE + 180 : BESIDE + 775]
    word = word.astype(int)
    colored = word[..., strongest] - word[..., weakest] > 120
    assert 0.4 < (colored & (word[..., 3] > 250)).mean() < 0.8
    # The bar is gone on both sides of it.
    assert not picture[:, : BESIDE + 120].any()
    assert not picture[:, BESIDE + 840 :].any()


def test_a_name_that_is_too_long_stays_in_its_room():
    long = Touchdown(True, "Bartholomew", "Featherstonehaugh-Smith")
    columns = [np.flatnonzero(name_of(each).any(axis=0)) for each in (LIONS, long)]
    assert len(columns[0])
    middle = BESIDE + 477.5
    for each in columns:
        assert middle - 305 < each[0] < each[-1] < middle + 305


@pytest.mark.parametrize("city", ["Detroit", "Nowhere"])
def test_a_team_without_a_logo_and_a_touchdown_without_a_name(city):
    before = dataclasses.replace(BEFORE, away_name=city)
    assert name_of(Touchdown(True, last_name="Gibbs"), before).sum() > 1000
    nameless = Touchdown(True)
    assert name_of(nameless, before).sum() < 200
    picture, scene = painted(STILL, nameless, before=before)
    # Only a logo is above the word then.
    assert picture[: scene.room.top - 20].any() == (city == "Detroit")


def test_an_accent_stays_clear_of_the_first_name_and_the_edge():
    shown = name_of(Touchdown(True, "JOSÉ", "NÚÑEZ"))
    assert not shown[:3].any()
    rows = np.flatnonzero(shown.any(axis=1))
    plain = np.flatnonzero(name_of(Touchdown(True, "JOSE", "NUNEZ")).any(axis=1))
    # The first name makes way for the accents of the last one.
    assert rows[0] < plain[0] - 15


@pytest.mark.parametrize("width", [150, 1209])
def test_it_runs_at_any_width(width):
    for part in range(0, 60, 4):
        seconds = part / 59 * GRAPHIC.lasts
        for touchdown in (LIONS, VIKINGS):
            picture, scene = painted(seconds, touchdown, width=width)
            assert picture.shape == (scene.room.rows, scene.room.columns, 4)
