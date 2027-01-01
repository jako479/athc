"""Netflix's flag: the gold in the clock's box, and the strip above the bar."""

import dataclasses

import numpy as np
import pytest

from athc.scorebug.bars import BARS, bar_rows, draw_layers, under_flag
from athc.scorebug.display import Display, Penalty
from athc.scorebug.penalty import netflix
from athc.scorebug.penalty.netflix import FLAG, LETTERS_ROOM
from athc.scorebug.penalty.parts import Stage, Times
from athc.scorebug.penalty.show import rows_above

BAR = BARS["netflix"]
WIDTH = 886
THIRD = Display(
    "Tennessee", 3, "Cincinnati", 10, 2, 534, 3, 3, 3, 7, 25, True, flag=True
)
FIRST = dataclasses.replace(THIRD, down=1, to_go=10)
HOLDING = Penalty("Holding", True, "Sam", "Howell", "QB", 14)
# All of it is there.
REST = Times(9, 9, 9, 9)
AWAY, HOME = slice(0, WIDTH // 2), slice(WIDTH // 2, WIDTH)


def find_stage(
    times: Times,
    penalty: Penalty | None = None,
    display: Display = THIRD,
    width: int = WIDTH,
) -> tuple[np.ndarray, Stage]:
    """Return a bar with the rows that the flag needs above it, and what it gets."""
    layers = draw_layers(BAR, under_flag(BAR, display), width, "modern")
    bare = np.pad(layers.whole, ((rows_above(BAR, width), 0), (0, 0), (0, 0)))
    penalty = penalty or Penalty()
    return bare, Stage(BAR, width, "modern", display, penalty, layers, None, times)


def paint(times: Times, penalty: Penalty | None = None, **how) -> np.ndarray:
    return FLAG.paint(*find_stage(times, penalty, **how))


def strip_of(picture: np.ndarray) -> np.ndarray:
    """Return the rows of the strip, as light as they are solid."""
    rows = len(picture) - bar_rows(BAR, picture.shape[1])
    part = picture[:rows].astype(float)
    return part[..., :3] * part[..., 3:] / 255


def has_letters(part: np.ndarray) -> bool:
    return bool(((part[..., 0] > 200) & (part[..., 2] < 90)).sum() > 50)


def gold_of(picture: np.ndarray, columns: slice) -> float:
    """Return how gold the clock's box is at its foot, below the digits."""
    part = picture[-112 + 80 : -112 + 84, columns, :3].astype(float)
    return float((part[..., 0] + part[..., 1]).mean() / 2 - part[..., 2].mean())


LEFT, RIGHT = slice(330, 375), slice(515, 555)


def test_nothing_is_there_at_first():
    bare, stage = find_stage(Times(0))
    assert np.array_equal(FLAG.paint(bare, stage), bare)


def test_flag_lights_the_whole_box_and_rests():
    there = paint(Times(FLAG.flag))
    assert gold_of(there, LEFT) > 80
    assert gold_of(there, RIGHT) > 80
    assert np.array_equal(there, paint(Times(9)))
    assert not np.array_equal(there, paint(Times(FLAG.flag - 0.2)))


def test_old_down_rolls_away():
    down = np.s_[-112 + 15 : -112 + 37, 330:560, :3]
    with_it, without = paint(Times(0.1)), paint(Times(0.35))
    longer = dataclasses.replace(THIRD, to_go=77)
    assert not np.array_equal(with_it[down], paint(Times(0.1), display=longer)[down])
    assert np.array_equal(without[down], paint(Times(0.35), display=longer)[down])


@pytest.mark.parametrize("against_away", [True, False])
def test_only_the_guilty_side_stays_gold(against_away):
    there = paint(Times(9, None, FLAG.team), Penalty(against_away=against_away))
    own, other = (LEFT, RIGHT) if against_away else (RIGHT, LEFT)
    assert gold_of(there, own) > 80
    assert abs(gold_of(there, other)) < 10
    assert not has_letters(strip_of(there))
    later = paint(Times(9, None, 9), Penalty(against_away=against_away))
    assert np.array_equal(there, later)


@pytest.mark.parametrize("against_away", [True, False])
@pytest.mark.parametrize("player", [None, 9.0])
def test_strip_is_over_the_guilty_team(against_away, player):
    penalty = dataclasses.replace(HOLDING, against_away=against_away)
    strip = strip_of(paint(Times(9, 9, 9, player), penalty))
    own, other = (AWAY, HOME) if against_away else (HOME, AWAY)
    assert has_letters(strip[:, own])
    assert not has_letters(strip[:, other])


def test_name_and_player_rest_from_their_lengths_on():
    rest = paint(REST, HOLDING)
    named = Times(9, FLAG.name, 9, FLAG.name)
    assert np.array_equal(paint(named, HOLDING), rest)
    later = Times(9, 9, 9, FLAG.player)
    assert np.array_equal(paint(later, HOLDING), rest)


def test_later_player_fades_in_beside_the_penalty():
    # In the name of the penalty, and in that of the player.
    title, name = np.s_[12:30, 10:125], np.s_[12:30, 260:380]
    alone, half, rest = (
        strip_of(paint(Times(9, 9, 9, player), HOLDING)) for player in (None, 0.1, 9)
    )
    # The strip itself may get a trace darker behind a longer text.
    assert np.abs(alone[title] - rest[title]).max() < 3
    assert np.abs(half[title] - rest[title]).max() < 3
    light = [float(each[name].mean()) for each in (alone, half, rest)]
    assert light[0] < light[1] < light[2]


def say(penalty: Penalty, with_player: bool = True) -> list[str]:
    return [word.text for word in netflix._compose(penalty, with_player).words]


@pytest.mark.parametrize(
    ("missing", "player"),
    [
        ({}, ["QB", "|", "14", "S. HOWELL"]),
        ({"first_name": ""}, ["QB", "|", "14", "HOWELL"]),
        ({"last_name": ""}, ["QB", "|", "14", "SAM"]),
        ({"position": ""}, ["14", "S. HOWELL"]),
        ({"number": None}, ["QB", "S. HOWELL"]),
        ({"number": 0}, ["QB", "|", "0", "S. HOWELL"]),
        ({"position": "", "number": None}, ["S. HOWELL"]),
    ],
)
def test_what_is_missing_is_left_out(missing, player):
    visitors = dataclasses.replace(HOLDING, **missing)
    assert say(visitors) == ["HOLDING", "-", *player]
    home = dataclasses.replace(visitors, against_away=False)
    assert say(home) == [*player, "-", "HOLDING"]


def test_penalty_without_a_player_has_no_dash():
    assert say(Penalty("Delay of game", True)) == ["DELAY OF GAME"]
    assert say(HOLDING, with_player=False) == ["HOLDING"]


def test_only_what_does_not_fit_is_smaller(monkeypatch):
    compose = netflix._compose.__wrapped__
    full = compose(HOLDING, True)
    assert full.size == 1
    monkeypatch.setattr(netflix, "LETTERS_ROOM", full.wide)
    assert compose(HOLDING, True).size == 1
    monkeypatch.setattr(netflix, "LETTERS_ROOM", full.wide - 1)
    smaller = compose(HOLDING, True)
    assert smaller.size < 1
    assert smaller.wide == pytest.approx(full.wide - 1)


@pytest.mark.parametrize("against_away", [True, False])
def test_long_names_stay_in_their_room(against_away):
    penalty = Penalty(
        "Illegal use of hands to the face", against_away, "T.", "Houshmandzadeh" * 2
    )
    strip = strip_of(paint(REST, penalty))
    beyond = WIDTH - LETTERS_ROOM - 20
    far = strip[:, -beyond:] if against_away else strip[:, :beyond]
    assert has_letters(strip)
    assert not has_letters(far)


@pytest.mark.parametrize("against_away", [None, True, False])
def test_nothing_is_left_in_the_end(against_away):
    penalty = dataclasses.replace(HOLDING, against_away=against_away)
    times = dataclasses.replace(REST, leaves=FLAG.leaves)
    if against_away is None:
        times = Times(9, leaves=FLAG.leaves)
    bare, stage = find_stage(times, penalty, FIRST)
    assert np.array_equal(FLAG.paint(bare, stage), bare)


def test_strip_closes_on_the_way_out():
    leaving = strip_of(paint(dataclasses.replace(REST, leaves=0.15), HOLDING))
    open_ = strip_of(paint(REST, HOLDING))
    # Its upper edge is further down.
    assert open_[4:8, 20:300].mean() > 20
    assert leaving[4:8, 20:300].mean() < 1
    gone = strip_of(paint(dataclasses.replace(REST, leaves=0.26), HOLDING))
    assert not gone.any()


def test_clocks_go_on_in_the_gold():
    clock = np.s_[-112 + 50 : -112 + 80, 390:500, :3]
    later = dataclasses.replace(THIRD, seconds_left=533)
    now, then = paint(Times(9)), paint(Times(9), display=later)
    assert not np.array_equal(now[clock], then[clock])
    # The digits keep their own color.
    assert now[clock].max() >= 235


@pytest.mark.parametrize(("left", "is_red"), [(7, True), (8, False)])
def test_last_seconds_keep_their_red_box(left, is_red):
    late = dataclasses.replace(THIRD, play_clock=left)
    # Between its edge and the digits.
    red, green, _ = paint(Times(9), display=late)[-112 + 54, 530, :3].tolist()
    assert (red > 120 and green < 30) is is_red


@pytest.mark.parametrize("width", [10, 1500])
@pytest.mark.parametrize(
    "times",
    [
        Times(0.3),
        Times(9),
        Times(9, 0.5, 0.5, 0.5),
        Times(9, 9, 9, 0.1),
        Times(9, 9, 9, 9, 0.1),
    ],
)
def test_any_width(width, times):
    bare, stage = find_stage(times, HOLDING, width=width)
    assert FLAG.paint(bare, stage).shape == bare.shape
