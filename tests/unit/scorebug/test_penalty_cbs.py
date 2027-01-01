"""CBS's flag: the yellow box, the name's tab, the player's tab and the team's half."""

import dataclasses
from functools import cache

import numpy as np
import pytest

from athc.scorebug.bars import BARS, bar_rows, draw_layers, find_scale, under_flag
from athc.scorebug.display import Display, Penalty, Play
from athc.scorebug.penalty.cbs import (
    BOX,
    FLAG,
    HALF,
    NAME_LETTERS,
    NAME_ROOM,
    NAMES_END,
    NAMES_START,
    PLAYER_LETTERS,
    PLAYER_TAB,
    YELLOW,
    _light_up,
    _player_texts,
)
from athc.scorebug.penalty.parts import Patch, Stage, Times, text_width
from athc.scorebug.penalty.show import rows_above

CBS = BARS["cbs"]
# The width of the plate, so that a place on it is a pixel.
WIDTH = 814
LONG = 9.0
DOWN = Display(
    "Tennessee", 13, "Cincinnati", 21, 3, 514, 3, 2, 2, 7, 12, True, flag=True
)
PLAYER = Penalty("Holding", True, "Cashius", "Howell", "DE", 55)
BOTH = pytest.mark.parametrize("away", [True, False], ids=["visitors", "home"])


def against(away: bool | None, penalty: Penalty = PLAYER) -> Penalty:
    return dataclasses.replace(penalty, against_away=away)


@cache
def draw(penalty: Penalty, width: int, down: Display) -> tuple[np.ndarray, Stage]:
    """Return the bar below the flag, and a stage at which nothing came yet."""
    below = under_flag(CBS, down)
    layers = draw_layers(CBS, below, width, "modern")
    looks = (FLAG.guilty, FLAG.other)
    if not penalty.against_away:
        looks = (FLAG.other, FLAG.guilty)
    tinted = None
    if penalty.against_away is not None:
        tinted = draw_layers(CBS, below, width, "modern", looks).empty
    picture = np.pad(layers.whole, ((rows_above(CBS, width), 0), (0, 0), (0, 0)))
    display = dataclasses.replace(down, penalty=penalty)
    stage = Stage(CBS, width, "modern", display, penalty, layers, tinted, Times(0))
    return picture, stage


def paint(
    times: Times, penalty: Penalty = PLAYER, width: int = WIDTH, down: Display = DOWN
) -> np.ndarray:
    picture, stage = draw(penalty, width, down)
    return FLAG.paint(picture, dataclasses.replace(stage, times=times))


def below(
    penalty: Penalty = PLAYER, width: int = WIDTH, down: Display = DOWN
) -> np.ndarray:
    return draw(penalty, width, down)[0]


def above(picture: np.ndarray) -> np.ndarray:
    """Return the rows above the bar."""
    return picture[: len(picture) - bar_rows(CBS, picture.shape[1])]


def bar(picture: np.ndarray) -> np.ndarray:
    return picture[len(above(picture)) :]


def seen(picture: np.ndarray) -> np.ndarray:
    """Return the colors as strong as they are solid, to compare two pictures."""
    return picture[..., :3] * (picture[..., 3:] / 255)


def half(picture: np.ndarray, away: bool) -> np.ndarray:
    left, right = HALF
    return bar(picture)[:, slice(WIDTH - right, WIDTH - left) if away else slice(*HALF)]


def dark_rows(picture: np.ndarray) -> int:
    """Return how high the black text in the tab of the name is."""
    scale = find_scale(CBS, picture.shape[1])
    tab = above(picture)[:, round((BOX[0] + 9) * scale) : round((BOX[2] - 9) * scale)]
    rows = (tab[..., :3].max(axis=2) < 60) & (tab[..., 3] > 200)
    return int(rows.any(axis=1).sum())


def test_the_box_opens_from_the_middle_and_is_then_at_rest():
    assert np.array_equal(paint(Times(0)), below())
    middle, end = (30, 407), (30, BOX[0] + 20)
    opening = bar(paint(Times(0.3)))
    assert opening[end][2] > opening[end][0]
    at_rest = paint(Times(FLAG.flag))
    assert np.array_equal(at_rest, paint(Times(LONG)))
    for place in ((8, 407), (8, BOX[0] + 2), (54, BOX[2] - 2)):
        assert bar(at_rest)[place][:3].tolist() == pytest.approx(YELLOW, abs=1)
    assert bar(opening)[middle][0] > 150
    # Only the box is painted.
    assert np.array_equal(bar(at_rest)[59:], bar(below())[59:])


def test_the_old_down_fades_before_the_box_opens_over_it():
    box = np.s_[10:45, 280:370]

    def lightest(seconds: float) -> float:
        return float(np.percentile(bar(paint(Times(seconds)))[box][..., 0], 99))

    assert lightest(0.001) > lightest(0.1) > lightest(0.2) > lightest(0.3)


def test_the_logo_of_the_network_stays_until_the_box_opens():
    kickoff = dataclasses.replace(DOWN, down=None, to_go=None, play=Play.KICKOFF)
    assert np.array_equal(paint(Times(0.15), down=kickoff), below(down=kickoff))
    assert not np.array_equal(paint(Times(0.3), down=kickoff), below(down=kickoff))


@BOTH
def test_each_part_comes_by_itself_and_then_rests(away):
    penalty = against(away)
    flag = paint(Times(LONG), penalty)
    assert not above(flag).any()
    steps = [flag]
    for name, lasts in (
        ("name", FLAG.name),
        ("team", FLAG.team),
        ("player", FLAG.player),
    ):
        known = dict.fromkeys(("name", "team", "player")[: len(steps) - 1], LONG)
        before = paint(Times(LONG, **known, **{name: 1e-9}), penalty)
        after = paint(Times(LONG, **known, **{name: lasts}), penalty)
        assert seen(before) == pytest.approx(seen(steps[-1]), abs=1)
        assert not np.array_equal(after, before)
        rest = paint(Times(LONG, **known, **{name: LONG}), penalty)
        assert np.array_equal(after, rest)
        steps.append(after)
    named, tinted, whole = steps[1:]
    # The name is over the box, and the player over the half of his team only.
    assert above(named)[:, BOX[0] + 1 : BOX[2]].any(axis=2).any(axis=0).all()
    assert not above(named)[:, : BOX[0] - 1].any()
    assert not above(named)[:, BOX[2] + 2 :].any()
    assert np.array_equal(half(tinted, not away), half(below(penalty), not away))
    assert half(tinted, away)[30, 10, :3].tolist() == pytest.approx(YELLOW, abs=12)
    beside = above(whole)[:, BOX[2] + 2 :], above(whole)[:, : BOX[0] - 1]
    assert beside[away].any()
    assert not beside[not away].any()


@BOTH
def test_the_half_of_the_team_is_wiped_from_the_middle_outward(away):
    wiping = half(paint(Times(LONG, LONG, 0.1), against(away)), away)
    changed = (wiping != half(below(against(away)), away)).any(axis=2).any(axis=0)
    inner, outer = (changed[-5:], changed[:5]) if away else (changed[:5], changed[-5:])
    assert inner.all()
    assert not outer.any()


def test_light_makes_a_color_yellow_and_leaves_white_as_it_is():
    blue, white, black = (71, 152, 210), (252, 252, 252), (15, 15, 15)
    planes = [
        np.array(each, np.float32) for each in zip(blue, white, black, strict=True)
    ]
    lit = np.array(_light_up(planes, np.full(3, 0.8, np.float32))).T
    assert lit[0][2] < 60 < 240 < lit[0][0]
    assert lit[1] == pytest.approx(white, abs=3)
    assert lit[2][0] > lit[2][1] > 180 > 20 > lit[2][2]


def test_a_player_without_a_known_team_has_no_tab():
    penalty = against(None)
    named = paint(Times(LONG, LONG), penalty)
    assert np.array_equal(paint(Times(LONG, LONG, None, LONG), penalty), named)


def places(patches: list[Patch]) -> list[tuple[int, int, float]]:
    """Return in which columns and around which row each text is."""
    found = []
    for patch in patches:
        rows = np.flatnonzero(patch.pixels[..., 3].max(axis=1) > 128) + patch.top
        columns = np.flatnonzero(patch.pixels[..., 3].max(axis=0) > 128) + patch.left
        found.append((columns[0], columns[-1] + 1, (rows[0] + rows[-1]) / 2))
    return found


@BOTH
def test_what_is_not_known_of_a_player_leaves_no_gap(away):
    def find(**unknown) -> list[tuple[int, int, float]]:
        penalty = dataclasses.replace(against(away), **unknown)
        return places(_player_texts(1, penalty))

    def outer(place: tuple) -> float:
        """Return how far the text stays away from the end of the tab."""
        end = PLAYER_TAB[2]
        return place[0] - (WIDTH - end) if away else end - place[1]

    first, last, position, number = find()
    assert first[2] < last[2]
    assert position[2] < number[2]
    # Without a position and a number the name is at the end of the tab.
    alone = find(position="", number=None)
    assert len(alone) == 2
    assert outer(alone[1]) < outer(last) - 30
    # A single line is in the middle between two.
    middle = (first[2] + last[2]) / 2
    for unknown, which in (
        ({"first_name": ""}, 0),
        ({"position": ""}, 2),
        ({"number": None}, 2),
    ):
        texts = find(**unknown)
        assert len(texts) == 3
        assert texts[which][2] == pytest.approx(middle, abs=1.5)


@BOTH
def test_the_end_of_the_tab_is_only_lighter_below_a_position_or_number(away):
    def shades(**unknown) -> int:
        penalty = dataclasses.replace(against(away), **unknown)
        tab = above(paint(Times(LONG, LONG, LONG, LONG), penalty))
        columns = slice(20, BOX[0] - 2) if away else slice(BOX[2] + 2, 794)
        # Between the texts and the bar.
        return len(np.unique(tab[-4, columns], axis=0))

    assert shades() == shades(number=None) == shades(position="") == 2
    assert shades(position="", number=None) == 1


def longest(start: str, room: float, letters) -> str:
    """Return this text with as many letters more as there is room for."""
    while text_width(start + "I", letters) <= room:
        start += "I"
    return start


def test_a_name_that_just_fits_is_as_large_as_a_short_one():
    fits = longest("HOLDING", NAME_ROOM, NAME_LETTERS)
    heights = [
        dark_rows(paint(Times(LONG, LONG), Penalty(name), width=1500))
        for name in ("HIDING", fits, fits + "I", fits + "ING THE PASSER")
    ]
    assert heights[0] == heights[1] >= heights[2] > heights[3]


def test_a_long_name_of_a_player_gets_smaller_and_stays_on_his_tab():
    fits = longest("HOWELL", NAMES_END - NAMES_START, PLAYER_LETTERS)

    def find(last_name: str) -> Patch:
        return _player_texts(4, Penalty("Holding", False, "", last_name, "DE", 55))[0]

    for name in (fits, fits + "I", fits + "-SMITH"):
        (start, _, _), *_ = places([find(name)])
        assert start >= 4 * NAMES_START - 4
    heights = [len(find(name).pixels) for name in ("HIL", fits, fits + "-SMITH")]
    assert heights[0] == heights[1] > heights[2]


def test_texts_are_upper_case():
    small = dataclasses.replace(against(False), position="de")
    texts = _player_texts(1, small), _player_texts(1, against(False))
    for one, other in zip(*texts, strict=True):
        assert np.array_equal(one.pixels, other.pixels)


@BOTH
@pytest.mark.parametrize("known", [Times(LONG), Times(LONG, LONG, LONG, LONG)])
def test_all_of_it_goes_and_uncovers_the_next_down(away, known):
    penalty = against(away)

    def leave(seconds: float) -> np.ndarray:
        return paint(dataclasses.replace(known, leaves=seconds), penalty)

    assert seen(leave(1e-9)) == pytest.approx(seen(paint(known, penalty)), abs=1)
    # The box closes from its ends.
    closing = bar(leave(0.4))
    assert np.array_equal(closing[30, BOX[0] + 10], bar(below())[30, BOX[0] + 10])
    assert closing[8, 407][0] > 200
    assert np.array_equal(leave(FLAG.leaves), below(penalty))
    small = dataclasses.replace(known, leaves=FLAG.leaves)
    assert np.array_equal(paint(small, penalty, 100), below(penalty, 100))


def test_a_tab_that_goes_while_it_rises_is_never_higher_than_it_was():
    def top(picture: np.ndarray) -> int:
        rows = above(picture)[..., 3].any(axis=1)
        return int(rows.sum())

    was = top(paint(Times(LONG, 0.05)))
    for seconds in (0.01, 0.1, 0.2, 0.3):
        higher = top(paint(Times(LONG, 0.05 + seconds)))
        now = top(paint(Times(LONG, 0.05 + seconds, leaves=seconds)))
        assert now <= higher
    assert was > 0


@BOTH
@pytest.mark.parametrize("width", [10, 1500])
def test_it_is_drawn_at_any_width(width, away):
    penalty = against(away)
    for seconds in (0.05, 0.25, 0.5, 1, 2):
        for times in (
            Times(seconds),
            Times(LONG, seconds, seconds, seconds),
            Times(LONG, LONG, LONG, LONG, seconds),
        ):
            picture = paint(times, penalty, width)
            assert picture.shape == below(penalty, width).shape
            assert picture.dtype == np.uint8
