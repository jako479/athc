"""FOX's flag, the penalty and the player in it, and the ground of the guilty team."""

from functools import cache

import numpy as np
import pytest

from athc.scorebug.bars import BARS, Layers, draw_layers, under_flag
from athc.scorebug.changes import at
from athc.scorebug.display import Display, Penalty
from athc.scorebug.penalty import fox
from athc.scorebug.penalty.fox import FLAG
from athc.scorebug.penalty.parts import Stage, Times

BAR = BARS["fox"]
# As wide as its plate, so that places on the plate are pixels.
WIDE = 871
HOLDING = Penalty("Holding", True)
PLAYER = Penalty("Holding", True, "Sam", "Howell", "QB", 14)
# Long after all of it came, between two runs of the arrows.
REST = Times(flag=7.5, name=5, team=4.6, player=2.8)
# The columns behind each team's score, the rows of the ground and those of the strip.
AWAY, HOME = slice(200, 360), slice(512, 672)
GROUND, STRIP = slice(60, 140), slice(146, 166)


def score(penalty: Penalty | None, away_has_ball: bool | None = True) -> Display:
    return Display(
        "Tennessee",
        13,
        "Cincinnati",
        20,
        quarter=3,
        seconds_left=490,
        away_timeouts=3,
        home_timeouts=2,
        away_has_ball=away_has_ball,
        flag=True,
        penalty=penalty,
    )


@cache
def below(width: int = WIDE) -> Layers:
    """Return the bar under the flag."""
    return draw_layers(BAR, under_flag(BAR, score(None)), width, "modern")


def paint(
    times: Times,
    penalty: Penalty | None = None,
    away_has_ball: bool | None = True,
    width: int = WIDE,
) -> np.ndarray:
    layers, display = below(width), score(penalty, away_has_ball)
    known = penalty or Penalty()
    stage = Stage(BAR, width, "modern", display, known, layers, None, times)
    return FLAG.paint(layers.whole, stage)


def changed(one: np.ndarray, other: np.ndarray) -> np.ndarray:
    """Return which pixels look different: an empty one has no color to see."""
    seen = (one[..., 3] > 0) | (other[..., 3] > 0)
    return (one != other).any(axis=2) & seen


def differs(
    one: np.ndarray,
    other: np.ndarray,
    rows: slice = slice(None),
    columns: slice = slice(None),
) -> bool:
    return bool(changed(one, other)[rows, columns].any())


def test_the_flag_grows_from_nothing_and_then_rests():
    assert not differs(paint(Times(0)), below().whole)
    half, whole = paint(Times(0.22)), paint(Times(FLAG.flag + 1))
    assert differs(half, below().whole)
    assert differs(half, whole)
    assert not differs(paint(Times(1.9)), whole)


def test_it_is_above_the_clock_and_nowhere_else():
    shown = changed(paint(Times(1.5)), below().whole)
    rows, columns = np.flatnonzero(shown.any(axis=1)), np.flatnonzero(shown.any(axis=0))
    assert (rows[0], rows[-1]) == (1, 44)
    assert (columns[0], columns[-1]) == (319, 554)


def test_arrows_run_outward_every_two_seconds():
    resting = paint(Times(1.5))
    assert differs(paint(Times(0.6)), resting)
    assert not differs(paint(Times(2.6)), paint(Times(0.6)))
    assert differs(paint(Times(0.8)), paint(Times(0.6)))


def test_no_arrows_run_once_the_penalty_is_named_or_the_flag_goes():
    named = [paint(Times(flag, name=5), HOLDING) for flag in (7.5, 8.6)]
    assert not differs(named[0], named[1])
    gone = [paint(Times(flag, leaves=0.1)) for flag in (7.5, 8.6)]
    assert not differs(gone[0], gone[1])


def test_the_name_makes_the_box_wide_and_then_all_rests():
    alone, named = paint(Times(7.5)), paint(Times(7.5, name=FLAG.name), HOLDING)
    assert not differs(alone, below().whole, slice(5, 40), slice(95, 310))
    assert differs(named, below().whole, slice(5, 40), slice(95, 310))
    assert not differs(named, paint(Times(7.5, name=9), HOLDING))


def test_the_player_takes_the_place_of_the_name():
    named = paint(Times(7.5, name=5), PLAYER)
    assert not differs(paint(Times(7.5, name=5, player=0), PLAYER), named)
    player = paint(Times(7.5, name=5, player=FLAG.player), PLAYER)
    assert differs(player, named)
    assert not differs(paint(Times(7.5, name=5, player=9), PLAYER), player)
    # Half way there is neither of them.
    between = paint(Times(7.5, name=5, player=0.367), PLAYER)
    assert between[5:40, 95:780, 0].min() > 200


@pytest.mark.parametrize("name", ["Holding", ""])
@pytest.mark.parametrize("away", [True, False])
def test_only_the_guilty_team_is_highlighted(away, name):
    times = Times(7.5, name=5 if name else None, team=FLAG.team)
    picture = paint(times, Penalty(name, away), away_has_ball=away)
    guilty, other = (AWAY, HOME) if away else (HOME, AWAY)
    for rows in (GROUND, STRIP):
        assert differs(picture, below().whole, rows, guilty)
        assert not differs(picture, below().whole, rows, other)


def test_the_highlight_is_as_wide_on_both_sides():
    shown = [
        (paint(Times(7.5, team=5), Penalty("", away), away)[139, :, 3] > 0)
        & (below().whole[139, :, 3] == 0)
        for away in (True, False)
    ]
    # The middle between the teams is at 436.5.
    assert np.flatnonzero(shown[0])[-1] == 363
    assert np.flatnonzero(shown[1])[0] == 509


def test_the_strip_is_only_there_for_the_team_with_the_ball():
    for away_has_ball, there in ((True, True), (None, True), (False, False)):
        picture = paint(Times(7.5, team=5), HOLDING, away_has_ball)
        assert differs(picture, below().whole, STRIP, AWAY) is there


def test_the_score_lies_on_the_highlight():
    solid = below().whole[48:, :, 3] == 255
    picture = paint(REST, PLAYER)
    assert (picture[48:][solid] == below().whole[48:][solid]).all()


def test_without_a_team_nothing_is_highlighted():
    picture = paint(Times(7.5, name=5), Penalty("Holding"))
    assert not differs(picture, below().whole, slice(48, None))


@pytest.mark.parametrize(
    ("known", "texts"),
    [
        (("Orlando", "Brown Jr.", "T", 75), ["75 T", "O. BROWN JR."]),
        (("", "Howell", "QB", 14), ["14 QB", "HOWELL"]),
        (("Sam", "", "QB", 14), ["14 QB", "SAM"]),
        (("Sam", "Howell", "", 14), ["14", "S. HOWELL"]),
        (("Sam", "Howell", "QB", None), ["QB", "S. HOWELL"]),
        (("Sam", "Howell", "QB", 0), ["0 QB", "S. HOWELL"]),
        (("", "Howell", "", None), ["HOWELL"]),
    ],
)
def test_what_is_not_known_of_a_player_is_left_out(known, texts):
    found = fox._name_player(Penalty("Holding", True, *known))
    assert [" ".join(text.words) for text in found] == texts
    # A line stands only between two texts.
    words = sum(len(text.words) for text in found)
    assert len(fox._write_texts(1, found)) == words + len(texts) - 1


def test_a_text_that_just_fits_is_full_size_and_a_wider_one_is_smaller(monkeypatch):
    texts = fox.FLAG_TEXT, fox._name_penalty(HOLDING)
    wide, _ = fox._measure(texts)
    for room, size in ((wide, 1), (wide - 1, (wide - 1) / wide)):
        fox._measure.cache_clear()
        monkeypatch.setattr(fox, "ROOM", room)
        assert fox._measure(texts)[1] == size
    fox._measure.cache_clear()


def test_a_long_name_waits_until_the_box_is_wide_enough():
    short, long = (
        (fox.FLAG_TEXT, fox._name_penalty(Penalty(name)))
        for name in ("Holding", "Unsportsmanlike conduct on the whole team")
    )
    assert fox._find_late(short) == 0
    late = fox._find_late(long)
    assert at(fox.WIDENS, fox.JUMPS + late) >= fox.ROOM / 2
    # And it is all there when a name has to be.
    assert fox.NAME_SHOWS[-1][0] + late <= FLAG.name


@pytest.mark.parametrize("penalty", [None, HOLDING, PLAYER])
def test_nothing_is_left_when_it_is_over(penalty):
    parts = {None: {}, HOLDING: {"name": 5, "team": 4.6}}.get(
        penalty, {"name": 5, "team": 4.6, "player": 2.8}
    )
    before = paint(Times(7.5, **parts, leaves=0), penalty)
    assert not differs(before, paint(Times(7.5, **parts), penalty))
    after = paint(Times(7.5, **parts, leaves=FLAG.leaves), penalty)
    assert not differs(after, below().whole)


@pytest.mark.parametrize("width", [10, 1500])
def test_it_is_painted_at_any_size(width):
    for seconds in np.linspace(0, 3, 31).tolist():
        coming = Times(seconds, seconds, seconds, seconds)
        going = Times(9, 9, 9, 9, seconds / 4)
        for times in (coming, going):
            assert paint(times, PLAYER, width=width).shape == below(width).whole.shape
