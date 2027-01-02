"""ESPN's touchdown: the bar gets narrow beside a box with TOUCHDOWN and the scorer."""

import dataclasses

import numpy as np
import pytest

from athc.scorebug.bars import BARS, bar_rows, draw_layers
from athc.scorebug.colors import to_lab
from athc.scorebug.display import Display, Touchdown
from athc.scorebug.teams import Color
from athc.scorebug.touchdown.espn import (
    BACK,
    CLOSES,
    LASTS,
    READABLE,
    ROLL,
    _darken,
    paint,
)
from athc.scorebug.touchdown.parts import Room, Scene
from athc.scorebug.touchdown.show import rows_beyond

BEFORE = Display("Detroit", 3, "Chicago", 0, 2, 488, 3, 3, 1, 10, 25, True)
AFTER = dataclasses.replace(
    BEFORE, away_points=9, down=None, to_go=None, away_has_ball=None
)
USUAL, LARGEST, GAME = 1209, 1920, 1920
BLUE, RED = (0, 118, 182), (151, 35, 63)
# When TOUCHDOWN has come, when the name has, and when the team's color runs through.
WORD_IS_THERE, NAME_IS_THERE, IN_COLOR = ROLL - 20, ROLL + 50, 24


def scene_at(
    picture: float,
    first: str = "",
    last: str = "",
    *,
    by_away: bool = True,
    width: int = USUAL,
    columns: int = GAME,
    display: Display = AFTER,
    before: Display = BEFORE,
) -> Scene:
    """Return the scene this many pictures of 30 a second after the start."""
    bar = BARS["espn"]
    above, below = rows_beyond(bar, width)
    rows = above + bar_rows(bar, width) + below
    room = Room(columns, rows, (columns - width) // 2, above)
    old = draw_layers(bar, before, width, "modern").whole
    new = draw_layers(bar, display, width, "modern").whole
    touchdown = Touchdown(by_away, first, last)
    return Scene(
        bar, width, "modern", room, display, touchdown, old, new, seconds=picture / 30
    )


def only(scene: Scene, bar: np.ndarray) -> np.ndarray:
    """Return the scene's picture with nothing but a bar."""
    room = scene.room
    picture = np.zeros((room.rows, room.columns, 4), np.uint8)
    picture[room.top :, room.left :][: len(bar), : bar.shape[1]] = bar
    return picture


def like(picture: np.ndarray, color: Color, most: int = 25) -> np.ndarray:
    """Return which pixels have about this color."""
    away = np.abs(picture[..., :3].astype(int) - color).max(axis=2)
    return (away <= most) & (picture[..., 3] > 250)


def text_ends(last: str, **how) -> tuple[int, int]:
    """Return the first and the last column of a name in the box of the visitors."""
    named = paint(scene_at(NAME_IS_THERE, "", last, **how))
    # No letter but a thin one in the middle, to have all of the box without the name.
    plain = paint(scene_at(NAME_IS_THERE, "", ".", **how))
    other = np.abs(named.astype(int) - plain).max(axis=2) > 60
    columns = np.flatnonzero(other.any(axis=0))
    return int(columns[0]), int(columns[-1])


@pytest.mark.parametrize("width", [USUAL, LARGEST])
def test_the_old_bar_is_alone_at_the_start_and_the_new_one_at_the_end(width):
    start, end = scene_at(0, width=width), scene_at(LASTS, width=width)
    assert np.array_equal(paint(start), only(start, start.old))
    assert np.array_equal(paint(end), only(end, end.new))


@pytest.mark.parametrize("width", [873, USUAL])
@pytest.mark.parametrize("picture", [0.001, LASTS - 0.001])
def test_the_bar_that_moves_looks_like_the_one_that_stands(picture, width):
    """Nothing jumps when the finished bar takes over, as a logo or a record would."""
    display = dataclasses.replace(
        AFTER, away_name="Cincinnati", away_record="11-2", home_record="7-6-1"
    )
    before = dataclasses.replace(
        BEFORE, away_name="Cincinnati", away_record="11-2", home_record="7-6-1"
    )
    scene = scene_at(picture, display=display, before=before, width=width)
    bar = scene.old if picture < 1 else scene.new
    away = np.abs(paint(scene).astype(int) - only(scene, bar))
    # Without the soft edge of the bar itself, where a color means little.
    edge = slice(scene.room.left + 2, scene.room.left + width - 2)
    assert (away[scene.room.top :, edge].max(axis=-1) > 60).sum() < 20


@pytest.mark.parametrize(("by_away", "color"), [(True, BLUE), (False, RED)])
def test_the_word_has_the_teams_color_beside_the_narrow_bar(by_away, color):
    picture = paint(scene_at(IN_COLOR, by_away=by_away))
    columns = np.flatnonzero(like(picture, color).sum(axis=0) > 30)
    assert len(columns) > 100
    # The bar is on the other side, and nothing of it is where the box is.
    assert (columns.mean() < GAME / 2) == by_away
    top = like(picture, (255, 255, 255))[:, :GAME]
    assert (np.flatnonzero(top.sum(axis=0) > 90).mean() < GAME / 2) == by_away


def test_only_the_team_that_scored_gets_new_points():
    """The narrow bar starts with the old ones."""
    early, late = (paint(scene_at(picture)) for picture in (45, WORD_IS_THERE))
    bar = slice(1290, 1860)
    changed = np.abs(early[:, bar].astype(int) - late[:, bar]).max(axis=(0, 2)) > 60
    columns = np.flatnonzero(changed)
    assert len(columns) > 20
    assert columns[-1] < 200


def test_the_name_takes_the_place_of_the_word():
    for picture, same in ((WORD_IS_THERE, True), (NAME_IS_THERE, False)):
        named = paint(scene_at(picture, "Jahmyr", "Gibbs"))
        assert np.array_equal(named, paint(scene_at(picture))) == same
    # Without a name the word stays until the box closes.
    stays = paint(scene_at(CLOSES - 1))
    assert np.array_equal(stays, paint(scene_at(WORD_IS_THERE)))


def test_one_name_alone_has_no_tab():
    both, alone, first = (
        paint(scene_at(NAME_IS_THERE, *name))
        for name in (("Jahmyr", "Gibbs"), ("", "Gibbs"), ("Gibbs", ""))
    )
    assert np.array_equal(alone, first)
    # These rows are above the box.
    assert both[:80, ..., 3].max() > 200
    assert alone[:80, ..., 3].max() == 0


@pytest.mark.parametrize("width", [USUAL, LARGEST])
def test_a_long_name_stays_between_the_logos(width):
    start, end = text_ends("Featherstonehaugh-McCaffrey", width=width)
    assert start > 220
    assert end < 1060


def test_a_letter_with_an_accent_stays_below_the_edge_of_the_box():
    plain, accented = (
        paint(scene_at(NAME_IS_THERE, "", last)) for last in (".", "ÑÚÉ")
    )
    other = np.abs(accented.astype(int) - plain).max(axis=2) > 100
    rows = np.flatnonzero(other.any(axis=1))
    box = np.flatnonzero(plain[:, 600, 3] > 200)[0]
    assert rows[0] > box + 3


@pytest.mark.parametrize("by_away", [True, False])
def test_all_of_it_fits_beside_the_largest_bar(by_away):
    picture = paint(scene_at(NAME_IS_THERE, "A", "B", by_away=by_away, width=LARGEST))
    there = np.flatnonzero(picture[..., 3].max(axis=0) > 20)
    assert there[0] > 10
    assert there[-1] < GAME - 11


def test_the_box_is_gone_before_the_bar_moves_far():
    picture = paint(scene_at(BACK + 4, "Jahmyr", "Gibbs"))
    assert picture[:, :800, 3].max() == 0


def test_a_team_without_a_logo_has_the_word_in_the_middle_of_the_box():
    display = dataclasses.replace(AFTER, away_name="Springfield")
    scene = scene_at(WORD_IS_THERE, display=display)
    assert scene.emblem is None
    picture = paint(scene)
    # Above the box there is only the word.
    box = np.flatnonzero(picture[-20, :1275, 3] > 200)
    word = np.flatnonzero(picture[: scene.room.top - 20, :1275, 3].max(axis=0) > 200)
    left, right = word[0] - box[0], box[-1] - word[-1]
    assert abs(left - right) < 12


@pytest.mark.parametrize("color", [(255, 255, 255), (255, 182, 18), (0, 0, 0)])
def test_white_can_be_read_on_the_tab(color):
    assert to_lab(_darken(color))[0] <= READABLE


@pytest.mark.parametrize(
    ("width", "columns"), [(10, 16), (11, 18), (200, 318), (1920, 1920)]
)
def test_it_works_at_any_size(width, columns):
    for picture in (1, 7, 15, 20, 26, 40, 53, 101, 106, 120, 182, 185, 192, 205, 220):
        scene = scene_at(
            picture, "Christian", "McCaffrey", width=width, columns=columns
        )
        assert paint(scene).shape == (scene.room.rows, columns, 4)
