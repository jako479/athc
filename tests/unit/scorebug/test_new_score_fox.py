"""FOX's new score: a "+3" that grows and fades, and then the new points."""

import dataclasses

import numpy as np
import pytest

from athc.scorebug.bars import BARS, Part, SideLook, bar_rows, draw_layers
from athc.scorebug.display import Display
from athc.scorebug.new_score.fox import LASTS, NEW_SCORE, paint
from athc.scorebug.new_score.parts import POINTS, Stage, points_of

BEFORE = Display("Kansas City", 9, "Cincinnati", 10, 2, 113, 3, 2, 1, 10, 25, True)
# As wide as the plate, so that its places are those of the pictures.
FULL = 871
# Around the points of each team, without the clock, the logo and the timeouts.
PLACES = {True: slice(164, 363), False: slice(508, 707)}
ROWS = slice(43, 176)
DIGITS = slice(50, 142)
# When the "+3" is large, and nothing else is there but its glow.
GAINED_AT = 0.5


def scored(points: int, is_away: bool, before: Display = BEFORE) -> Display:
    """Return the score after this many points."""
    new = points_of(before, is_away) + points
    side = "away_points" if is_away else "home_points"
    return dataclasses.replace(before, **{side: new})


def drawn(display: Display, width: int = FULL) -> np.ndarray:
    return draw_layers(BARS["fox"], display, width, "modern").whole


def painted(
    after: Display,
    is_away: bool,
    seconds: float,
    *,
    before: Display = BEFORE,
    width: int = FULL,
) -> np.ndarray:
    """Return the bar with the score on its way."""
    bar = BARS["fox"]
    look = SideLook(hides=frozenset({Part.POINTS}))
    looks = (look, None) if is_away else (None, look)
    bare = draw_layers(bar, after, width, "modern", looks).whole
    stage = Stage(bar, width, "modern", before, after, is_away, seconds, {POINTS: bare})
    return paint(drawn(after, width), stage)


def seen(picture: np.ndarray, ground: int) -> np.ndarray:
    """Return a picture as it looks on a gray ground, as the bar is see-through."""
    solid = picture[..., 3:] / 255
    return picture[..., :3] * solid + ground * (1 - solid)


def looks_like(one: np.ndarray, other: np.ndarray) -> bool:
    """Tell whether two pictures look the same on any ground."""
    return all(
        np.abs(seen(one, ground) - seen(other, ground)).max() <= 2
        for ground in (0, 128, 255)
    )


def white_width(picture: np.ndarray) -> int:
    """Return how many columns where the visitors' points are have white in them."""
    # Without the tip of Kansas City's logo.
    part = picture[DIGITS, 205:363]
    white = (part[..., :3].min(axis=2) > 200) & (part[..., 3] > 200)
    return int(white.any(axis=0).sum())


@pytest.mark.parametrize("width", [200, FULL])
@pytest.mark.parametrize("is_away", [True, False])
@pytest.mark.parametrize("points", [1, 3, 6])
def test_it_goes_from_the_old_bar_to_the_new_one(points, is_away, width):
    after = scored(points, is_away)
    first = painted(after, is_away, 0, width=width)
    assert looks_like(first, drawn(BEFORE, width))
    last = painted(after, is_away, LASTS, width=width)
    assert looks_like(last, drawn(after, width))


@pytest.mark.parametrize("is_away", [True, False])
def test_only_the_place_of_the_points_changes(is_away):
    after = scored(3, is_away)
    now = drawn(after)
    shown = painted(after, is_away, GAINED_AT)
    changed = (shown != now).any(axis=2)
    assert changed[ROWS, PLACES[is_away]].any()
    changed[ROWS, PLACES[is_away]] = False
    assert not changed.any()


@pytest.mark.parametrize("is_away", [True, False])
def test_the_gained_points_are_there_and_not_the_score(is_away):
    # The score is another one, but the points gained are the same.
    other = dataclasses.replace(BEFORE, away_points=0, home_points=0)
    one = painted(scored(3, is_away), is_away, GAINED_AT)
    two = painted(scored(3, is_away, other), is_away, GAINED_AT, before=other)
    part = DIGITS, PLACES[is_away]
    solid = one[part][..., 3] > 230
    assert solid.any()
    # All but the faint ghost of the old points is alike.
    assert np.abs(one[part].astype(int) - two[part])[solid].max() < 30
    six = painted(scored(6, is_away), is_away, GAINED_AT)
    assert np.abs(one[part].astype(int) - six[part]).max() > 100


def test_the_gained_points_grow_and_go_before_the_new_ones_come():
    after = scored(3, True)
    widths = [white_width(painted(after, True, at)) for at in (0.2, 0.35, 0.5)]
    assert 0 < widths[0] < widths[1] < widths[2]
    assert white_width(painted(after, True, 0.7)) == 0


def test_it_glows_in_the_color_of_the_team():
    # Kansas City is red, and Seattle blue.
    for name, strongest in (("Kansas City", 0), ("Seattle", 2)):
        before = dataclasses.replace(BEFORE, away_name=name)
        after = scored(3, True, before)
        shown = painted(after, True, GAINED_AT, before=before).astype(int)
        # Right above the plus.
        glow = shown[66:70, 236:248]
        assert (glow[..., 3] > 30).all()
        assert (glow[..., :3].argmax(axis=2) == strongest).all()


@pytest.mark.parametrize("width", [10, 11, 60, 1200])
@pytest.mark.parametrize("old", [0, 9, 99])
def test_it_runs_at_any_width_and_score(width, old):
    before = dataclasses.replace(BEFORE, away_points=old, home_points=old)
    for is_away in (True, False):
        after = scored(3, is_away, before)
        for seconds in (0, 0.1, 0.3, 0.6, 0.7, 0.9, LASTS):
            shown = painted(after, is_away, seconds, before=before, width=width)
            assert shown.shape == (bar_rows(BARS["fox"], width), width, 4)
            assert shown.dtype == np.uint8


def test_every_score_takes_as_long():
    assert {NEW_SCORE.lasts(points) for points in range(1, 9)} == {LASTS}
