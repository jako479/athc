"""FOX's touchdown graphic: the logo, the word letter by letter, and the name's tag."""

import dataclasses

import numpy as np
import pytest

from athc.scorebug.bars import BARS, bar_rows, draw_bar, lay_on_ground
from athc.scorebug.display import Display, Touchdown
from athc.scorebug.touchdown.fox import (
    ENDS,
    GROUND_TOP,
    NAME_FOOT,
    NAME_ROOM,
    RATE,
    STARTS,
    TAG_LEFT,
    TAG_OPENS,
    WORD_MIDDLE,
    paint,
)
from athc.scorebug.touchdown.parts import Room, Scene
from athc.scorebug.touchdown.show import rows_beyond

BAR = BARS["fox"]
BEFORE = Display("Kansas City", 3, "Cincinnati", 0, 2, 490, 3, 3, 1, 10, 25, True)
AFTER = dataclasses.replace(BEFORE, away_points=9, down=None, to_go=None)
# The bar has this width where a pixel of the picture is one of TV.
FULL, PICTURE = 1163, 1920
# In the pictures of a broadcast: the logo is an outline, and all is at rest.
OUTLINE, REST = 22, 100


def scene(
    picture: float,
    first: str = "",
    last: str = "",
    *,
    by_away: bool = True,
    width: int = FULL,
    columns: int = PICTURE,
    away: str = "Kansas City",
    on_field: bool = False,
) -> Scene:
    """Return what the graphic is painted with at one picture of a broadcast."""
    old, new = (
        np.asarray(
            draw_bar(BAR, dataclasses.replace(each, away_name=away), width, "modern")
        )
        for each in (BEFORE, AFTER)
    )
    if on_field:
        old, new = lay_on_ground(BAR, old), lay_on_ground(BAR, new)
    above, below = rows_beyond(BAR, width)
    rows = above + bar_rows(BAR, width) + below
    room = Room(columns, rows, (columns - width) // 2, above)
    display = dataclasses.replace(AFTER, away_name=away)
    touchdown = Touchdown(by_away, first, last)
    seconds = (picture - STARTS) / RATE
    return Scene(BAR, width, "modern", room, display, touchdown, old, new, seconds)


def name_of(picture: np.ndarray) -> np.ndarray:
    """Return the columns in which something white is where the name stands."""
    foot = len(picture) + NAME_FOOT
    part = picture[foot - 30 : foot - 8, TAG_LEFT:]
    white = (part[..., :3].min(axis=2) > 225) & (part[..., 3] > 240)
    return np.flatnonzero(white.any(axis=0)) + TAG_LEFT


def word_of(picture: np.ndarray) -> np.ndarray:
    """Return the pixels of the row through the middle of the word."""
    return picture[round(len(picture) + WORD_MIDDLE)].astype(int)


def test_it_goes_from_the_old_bar_to_the_new_one():
    for picture, which in ((STARTS, "old"), (ENDS, "new")):
        there = scene(picture)
        bar, shown = getattr(there, which), paint(there)
        room = there.room
        columns = slice(room.left, room.left + FULL)
        solid = bar[..., 3] > 200
        part = shown[room.top :, columns].astype(int)
        assert np.abs(part - bar)[solid].max() <= 1
        shown[room.top :, columns] = 0
        assert not shown.any()


@pytest.mark.parametrize("on_field", [False, True])
def test_only_the_logo_of_the_team_that_scored_turns_into_an_outline(on_field):
    there = scene(OUTLINE, on_field=on_field)
    room, shown = there.room, paint(there)
    part = shown[room.top :, room.left : room.left + FULL].astype(int)
    changed = np.abs(part - there.old).max(axis=2) > 40
    assert changed[:, : FULL // 4].sum() > 2000
    assert not changed[:, FULL // 2 :].any()
    # There is no hole in the field behind the bar.
    assert (part[..., 3].min() == 255) == on_field


@pytest.mark.parametrize(
    ("by_away", "color"), [(True, (223, 22, 53)), (False, (243, 77, 19))]
)
def test_the_word_is_in_the_color_of_the_team(by_away, color):
    row = word_of(paint(scene(REST, by_away=by_away)))
    most = row[:, :3].max(axis=1)
    # It is a little darker there than on the bar, but of the same kind.
    shares = row[:, :3] / most[:, None].clip(1)
    far = np.abs(shares - np.array(color) / max(color)).max(axis=1)
    there = np.flatnonzero((far < 0.06) & (most > 150))
    assert len(there) > 500
    assert there[0] < 400
    assert 1600 < there[-1] < PICTURE


@pytest.mark.parametrize("team", ["Nowhere", "Las Vegas", "New Orleans", "Houston"])
def test_every_team_is_lighter_than_the_ground(team):
    row = word_of(paint(scene(REST, away=team)))
    bright = (row[:, :3].min(axis=1) > 180).sum()
    assert bright > 100
    # The left stroke of the H, in the color itself.
    assert row[925, :3].max() > 60


def test_the_letters_come_one_by_one():
    ends = []
    for picture in (42, 45, 48, 51):
        shown = paint(scene(picture))
        # Just above the ground.
        row = shown[len(shown) + GROUND_TOP - 8, :, 3]
        ends.append(np.flatnonzero(row > 200)[-1])
    assert ends == sorted(ends)
    assert ends[0] < 700 < ends[-1]


def test_the_name_is_in_its_tag_and_without_one_there_is_none():
    named = name_of(paint(scene(REST, "Travis", "Kelce")))
    alone = name_of(paint(scene(REST, "", "Kelce")))
    assert named[0] == pytest.approx(alone[0], abs=8)
    assert named[-1] > alone[-1] + 100
    assert not name_of(paint(scene(REST))).size
    opening = name_of(paint(scene(TAG_OPENS[2][0], "Travis", "Kelce")))
    assert opening[-1] < named[-1] - 150


def test_a_name_that_is_too_long_stays_in_its_room():
    last = "Featherstonehaugh-Smythe-Wellington-Jones"
    long = name_of(paint(scene(REST, "Bartholomew", last)))
    assert TAG_LEFT + NAME_ROOM * 0.95 < long[-1] < TAG_LEFT + NAME_ROOM + 20


@pytest.mark.parametrize("width", [FULL, PICTURE])
def test_all_of_the_word_is_in_the_picture(width):
    """The bar can be as wide as the picture."""
    for picture in (56, REST, 158):
        row = word_of(paint(scene(picture, width=width)))
        bright = np.flatnonzero(row[:, :3].min(axis=1) > 180)
        assert bright[-1] < PICTURE - 100


@pytest.mark.parametrize(("width", "columns"), [(10, 16), (600, 1920), (1920, 1920)])
def test_it_runs_at_any_width(width, columns):
    scorers = ("", "", "Nowhere"), ("José", "Núñez", "Dallas")
    for first, last, away in scorers:
        for picture in range(STARTS, ENDS + 1, 5):
            size = {"width": width, "columns": columns}
            there = scene(picture, first, last, away=away, **size)
            assert paint(there).shape == (there.room.rows, columns, 4)
