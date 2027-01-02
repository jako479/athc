"""Netflix's new score: it rolls downward, after FIELD GOAL if it was one."""

import dataclasses

import numpy as np
import pytest

from athc.scorebug.bars import BARS, bar_rows, draw_layers
from athc.scorebug.display import Display, Play
from athc.scorebug.new_score.netflix import LASTS, PICTURES, WORDS_LAST
from athc.scorebug.new_score.show import NewScore

BAR = BARS["netflix"]
BEFORE = Display(
    "Tennessee",
    9,
    "Cincinnati",
    9,
    2,
    597,
    3,
    3,
    play=Play.EXTRA_POINT,
    away_record="1-6",
    home_record="4-2",
)
# As wide as the plate, so that its places are those of the pictures.
FULL = 886
# The places of the points, and of all that the words take, with what is beside them.
POINTS = {True: slice(190, 292), False: slice(594, 696)}
SIDE = {True: slice(7, 292), False: slice(594, 879)}
# Between the upper edge and the timeouts.
ROWS = slice(12, 78)


def scored(points: int, is_away: bool) -> Display:
    """Return the display after this team scored."""
    name = "away_points" if is_away else "home_points"
    return dataclasses.replace(BEFORE, **{name: 9 + points})


def drawn(display: Display, width: int = FULL) -> np.ndarray:
    """Return the bar at rest."""
    return draw_layers(BAR, display, width, "modern").whole[-bar_rows(BAR, width) :]


def painted(points: int, is_away: bool, *pictures: float) -> list[np.ndarray]:
    """Return the bar so many pictures after the start of the change."""
    after = scored(points, is_away)
    new = NewScore(BAR, FULL, "modern", BEFORE, after, is_away)
    now = drawn(after)
    new.paint(now, 0)
    return [new.paint(now, picture / PICTURES) for picture in pictures]


def white(picture: np.ndarray, columns: slice) -> np.ndarray:
    """Return which pixels are as white as the points."""
    return picture[ROWS, columns, :3].min(axis=2) > 200


def length(points: int) -> int:
    """Return how many pictures the change has."""
    return WORDS_LAST if points == 3 else LASTS


@pytest.mark.parametrize("is_away", [True, False])
@pytest.mark.parametrize("points", [1, 3])
def test_it_goes_from_the_old_bar_to_the_new_one(points, is_away):
    last = length(points)
    first, middle, end = painted(points, is_away, 0, last / 2, last)
    assert np.array_equal(first, drawn(BEFORE))
    assert np.array_equal(end, drawn(scored(points, is_away)))
    # Only the side of the team that scored changes.
    changed = np.flatnonzero((middle != end).any(axis=(0, 2)))
    place = SIDE[is_away] if points == 3 else POINTS[is_away]
    assert place.start <= changed.min() < changed.max() < place.stop


@pytest.mark.parametrize("is_away", [True, False])
@pytest.mark.parametrize(("points", "picture"), [(1, 33), (2, 33), (6, 33), (3, 65)])
def test_the_points_of_the_score_are_there_between(points, picture, is_away):
    (shown,) = painted(points, is_away, picture)
    rows, columns = np.nonzero(white(shown, POINTS[is_away]))
    # Lower than the score, and with a plus that starts further out than one digit.
    assert rows.max() - rows.min() + 1 == pytest.approx(38, abs=2)
    assert columns.min() == pytest.approx(13, abs=2)
    # The record and the logo are back, or never went.
    beside = slice(20, 185) if is_away else slice(700, 860)
    assert np.array_equal(shown[:, beside], drawn(BEFORE)[:, beside])


@pytest.mark.parametrize("is_away", [True, False])
def test_only_a_field_goal_has_words(is_away):
    beside = slice(40, 190) if is_away else slice(696, 840)
    words, touchdown = (painted(points, is_away, 27)[0] for points in (3, 6))
    assert white(words, beside).mean() > 0.15
    assert np.array_equal(touchdown[:, beside], drawn(BEFORE)[:, beside])


def test_everything_rolls_downward():
    early, late = (
        np.nonzero(white(picture, POINTS[False]))[0].mean()
        for picture in painted(6, False, 2, 9)
    )
    assert late > early + 5
    # The new score comes from the top while "+6" leaves at the foot.
    (both,) = painted(6, False, 49)
    rows = np.asarray(white(both, POINTS[False]).any(axis=1))
    assert rows[0] and rows[-1] and not rows[30:45].any()


@pytest.mark.parametrize("width", [10, 1500])
def test_it_runs_at_any_width(width):
    for points in (1, 3):
        for is_away in (True, False):
            after = scored(points, is_away)
            new, now = (
                NewScore(BAR, width, "classic", BEFORE, after, is_away),
                drawn(after, width),
            )
            for picture in range(0, length(points) + 1, 7):
                shown = new.paint(now, picture / PICTURES)
                assert shown.shape == now.shape and shown.dtype == np.uint8
