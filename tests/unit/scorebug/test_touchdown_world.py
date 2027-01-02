"""The world feed's touchdown: a band over the bar, with the word, logo and nickname."""

import dataclasses

import numpy as np
import pytest

from athc.scorebug.bars import BARS, WORLD, bar_rows, draw_layers
from athc.scorebug.display import Display, Touchdown
from athc.scorebug.teams import Color
from athc.scorebug.touchdown.parts import Room, Scene
from athc.scorebug.touchdown.show import rows_beyond
from athc.scorebug.touchdown.world import (
    CLEAR,
    GRAPHIC,
    LASTS,
    READABLE,
    _find_contrast,
    _find_parts,
    paint,
)

BEFORE = Display("Carolina", 3, "Philadelphia", 0, 2, 488, 3, 3, 1, 10, 25, True)
AFTER = dataclasses.replace(BEFORE, away_points=9, down=None, to_go=None)
BLUE, GREEN = (18, 142, 216), (16, 85, 90)
SILVER = (165, 172, 175)


def scene_at(
    picture: float,
    *,
    by_away: bool = True,
    width: int = 1475,
    display: Display = AFTER,
    art: str = "modern",
    last: str = "",
) -> Scene:
    """Return the scene this many pictures of 30 a second after the start."""
    bar = BARS[WORLD]
    above, below = rows_beyond(bar, width)
    room = Room(width + 8, above + bar_rows(bar, width) + below, 4, above)
    old = draw_layers(bar, BEFORE, width, "modern").whole
    new = draw_layers(bar, display, width, "modern").whole
    touchdown = Touchdown(by_away, "", last)
    return Scene(
        bar, width, art, room, display, touchdown, old, new, seconds=picture / 30
    )


def only(scene: Scene, bar: np.ndarray) -> np.ndarray:
    """Return the scene's picture with nothing but a bar."""
    room = scene.room
    picture = np.zeros((room.rows, room.columns, 4), np.uint8)
    top = room.top + bar_rows(scene.bar, scene.width) - len(bar)
    picture[top : top + len(bar), 4 : 4 + bar.shape[1]] = bar
    return picture


def like(picture: np.ndarray, color: Color, most: int = 12) -> np.ndarray:
    """Return which pixels have about this color."""
    away = np.abs(picture[..., :3].astype(int) - color).max(axis=2)
    return (away <= most) & (picture[..., 3] > 250)


def sides(mask: np.ndarray) -> tuple[int, int]:
    """Return how much is free left and right of what a mask has."""
    columns = np.flatnonzero(mask.sum(axis=0) > 2)
    return int(columns[0]), int(mask.shape[1] - 1 - columns[-1])


def test_the_old_bar_is_alone_at_the_start_and_the_new_one_at_the_end():
    start, end = scene_at(0), scene_at(LASTS)
    assert GRAPHIC.lasts == pytest.approx(end.seconds)
    assert np.array_equal(paint(start), only(start, start.old))
    assert np.array_equal(paint(end), only(end, end.new))


def test_the_band_covers_the_bar_and_is_as_wide_as_the_picture():
    solid = paint(scene_at(20))[..., 3]
    assert (solid[2:-2] == 255).all()


@pytest.mark.parametrize(("by_away", "color"), [(True, BLUE), (False, GREEN)])
def test_touchdown_is_in_the_middle_in_the_teams_color(by_away, color):
    left, right = sides(like(paint(scene_at(25, by_away=by_away)), color))
    assert left > 100
    assert abs(left - right) < 30


def test_the_nickname_changes_its_color():
    # The team's color on the second one, and then white on the team's own.
    first = paint(scene_at(70, by_away=False))[:, 400:1100]
    then = paint(scene_at(100, by_away=False))[:, 400:1100]
    assert like(first, SILVER).sum() > like(first, GREEN).sum() > 5000
    assert like(then, (255, 255, 255)).sum() > 5000


def test_the_scorer_is_not_named():
    for picture in (20, 45, 100):
        named = paint(scene_at(picture, last="McCaffrey"))
        assert np.array_equal(named, paint(scene_at(picture)))


def test_a_long_name_stays_in_its_room():
    city = "San Francisco de los Altos"
    display = dataclasses.replace(AFTER, away_name=city)
    scene = scene_at(100, display=display)
    left, right = sides(like(paint(scene), (255, 255, 255)))
    # The room is 1300 of the 1920 pixels of TV.
    free = scene.room.columns * 310 / 1920
    assert min(left, right) >= free - 5
    assert max(left, right) <= free + 15


def test_a_team_without_a_logo_has_its_citys_name_sooner():
    display = dataclasses.replace(AFTER, away_name="Springfield")
    blank = scene_at(45, display=display)
    assert blank.emblem is None
    parts = _find_parts(blank)
    picture = paint(blank)
    assert like(picture, parts.other).mean() > 0.5
    assert like(picture, parts.color).sum() > 5000


@pytest.mark.parametrize("art", ["helmet", "classic", "modern"])
@pytest.mark.parametrize("city", ["Atlanta", "Las Vegas", "Buffalo", "Springfield"])
def test_what_is_written_can_be_read(city, art):
    display = dataclasses.replace(AFTER, away_name=city)
    parts = _find_parts(scene_at(1, display=display, art=art, width=300))
    assert _find_contrast(parts.color, parts.other) >= READABLE
    assert _find_contrast(parts.color, parts.ink) >= CLEAR


@pytest.mark.parametrize("width", [200, 1920])
def test_it_works_at_any_size(width):
    for picture in (1, 12, 32, 45, 74, 100, 140, 147):
        scene = scene_at(picture, width=width)
        assert paint(scene).shape == (scene.room.rows, scene.room.columns, 4)
