"""NBC's flag: the circle, the arch or the name on a half, and the yellow half."""

import dataclasses
from functools import cache

import numpy as np
import pytest

from athc.scorebug.bars import BARS, bar_rows, draw_layers, under_flag
from athc.scorebug.display import Display, Penalty
from athc.scorebug.penalty.nbc import (
    ALONE_LETTERS,
    BAR_SPACE,
    FLAG,
    GOES_OVER,
    HALVES,
    LOW_LETTERS,
    LOW_ROOM,
    NAME_LETTERS,
    ROOMS,
    WORD_SPACE,
    _find_views,
    _set_words,
)
from athc.scorebug.penalty.parts import Stage, Times, text_width
from athc.scorebug.penalty.show import rows_above

NBC = BARS["nbc"]
# The width of the plate, so that a place on it is a pixel.
WIDTH = 962
LONG = 9.0
DOWN = Display(
    "Tennessee", 13, "Cincinnati", 21, 3, 514, 3, 2, 2, 7, 12, True, flag=True
)
PLAYER = Penalty("Holding", True, "Cashius", "Howell", "DE", 55)
TEAM = Penalty("Holding", True)
NAME = Penalty("Holding")
BOTH = pytest.mark.parametrize("away", [True, False], ids=["visitors", "home"])


def against(away: bool | None, penalty: Penalty = PLAYER) -> Penalty:
    return dataclasses.replace(penalty, against_away=away)


@cache
def draw(penalty: Penalty, width: int, down: Display) -> tuple[np.ndarray, Stage]:
    """Return the bar below the flag, and a stage at which nothing came yet."""
    layers = draw_layers(NBC, under_flag(NBC, down), width, "modern")
    picture = np.pad(layers.whole, ((rows_above(NBC, width), 0), (0, 0), (0, 0)))
    display = dataclasses.replace(down, penalty=penalty)
    stage = Stage(NBC, width, "modern", display, penalty, layers, None, Times(0))
    return picture, stage


def known(penalty: Penalty, seconds: float = LONG) -> Times:
    """Return the times of all that is known of a penalty, for so long."""
    return Times(
        LONG,
        seconds if penalty.name else None,
        None if penalty.against_away is None else seconds,
        seconds if penalty.first_name or penalty.last_name else None,
    )


def paint(
    times: Times, penalty: Penalty = PLAYER, width: int = WIDTH, down: Display = DOWN
) -> np.ndarray:
    picture, stage = draw(penalty, width, down)
    return FLAG.paint(picture, dataclasses.replace(stage, times=times))


def below(penalty: Penalty = PLAYER, width: int = WIDTH) -> np.ndarray:
    return draw(penalty, width, DOWN)[0]


def part(picture: np.ndarray, left: int, top: int, right: int, foot: int) -> np.ndarray:
    """Return the part of a picture between these places on the plate."""
    above = len(picture) - bar_rows(NBC, WIDTH)
    return picture[top + above : foot + above, left:right]


def seen(picture: np.ndarray) -> np.ndarray:
    """Return the colors as strong as they are solid, to compare two pictures."""
    return picture[..., :3] * (picture[..., 3:] / 255)


def yellow(picture: np.ndarray) -> float:
    """Return how yellow a part is on average."""
    colors = seen(picture)
    return float((colors[..., :2].min(axis=2) - colors[..., 2]).mean())


# The arch above the circle, the yellow on each half where the short arch does not reach,
# and the foot of each half.
ARCH = (300, -24, 660, -16)
LOW = {True: (150, 9, 190, 12), False: (772, 9, 812, 12)}
FOOT = {True: (20, 101, 280, 103), False: (682, 101, 942, 103)}


def test_the_flag_comes_into_the_circle_and_is_then_at_rest():
    assert np.array_equal(paint(Times(0), Penalty()), below(Penalty()))
    at_rest = paint(Times(FLAG.flag), Penalty())
    assert np.array_equal(at_rest, paint(Times(LONG), Penalty()))
    # Its top is yellow and the clocks stay as they are.
    top, clock = (470, 12, 492, 20), (440, 54, 522, 84)
    assert yellow(part(at_rest, *top)) > 150
    assert yellow(part(below(Penalty()), *top)) < 10
    assert np.array_equal(part(at_rest, *clock), part(below(Penalty()), *clock))


def test_there_is_a_flash_before_it_and_light_around_it_while_it_comes():
    flash = part(paint(Times(0.267), Penalty()), 440, 112, 520, 125)
    assert flash[..., :3].min() > 150
    beside = (400, -20, 440, 0)
    for seconds, is_lit in ((0.1, False), (0.55, True), (FLAG.flag, False)):
        light = part(paint(Times(seconds), Penalty()), *beside)
        assert (light[..., 3].max() > 20) == is_lit


def test_the_ring_runs_around_the_circle():
    # On its right, at its foot, on its left and at its top.
    places = ((551, 69), (480, 132), (409, 69), (480, 7))

    def lit(seconds: float) -> list[bool]:
        picture = paint(Times(seconds), Penalty())
        return [yellow(part(picture, x, y, x + 3, y + 3)) > 120 for x, y in places]

    assert lit(0.1) == [False] * 4
    assert lit(0.35)[1]
    assert lit(0.434)[2]
    assert lit(FLAG.flag) == [True] * 4


@BOTH
def test_a_name_and_a_team_stand_on_the_half_of_that_team(away: bool):
    picture = paint(known(TEAM), against(away, TEAM))
    assert yellow(part(picture, *LOW[away])) > 150
    assert yellow(part(picture, *FOOT[away])) > 100
    assert not part(picture, *LOW[not away])[..., 3].any()
    other = part(below(against(away, TEAM)), *FOOT[not away])
    assert np.array_equal(part(picture, *FOOT[not away]), other)
    assert not part(picture, *ARCH)[..., 3].any()


@BOTH
def test_with_a_player_it_is_in_an_arch_above_the_bar(away: bool):
    picture = paint(known(PLAYER), against(away))
    assert yellow(part(picture, *ARCH)) > 120
    assert yellow(part(picture, *FOOT[away])) > 100
    # The circle got smaller: its foot is further up, but for the line around it.
    assert not part(picture, 470, 137, 492, 140)[..., 3].any()
    assert part(below(), 470, 137, 492, 139)[..., 3].all()


def test_without_a_team_the_name_is_in_the_arch_and_no_half_is_yellow():
    for penalty in (NAME, against(None)):
        picture = paint(known(penalty), penalty)
        assert yellow(part(picture, *ARCH)) > 120
        for place in FOOT.values():
            assert np.array_equal(part(picture, *place), part(below(penalty), *place))


@BOTH
def test_a_team_without_a_name_still_gets_yellow(away: bool):
    penalty = Penalty(against_away=away)
    picture = paint(known(penalty), penalty)
    assert yellow(part(picture, *FOOT[away])) > 100
    assert not part(picture, *LOW[away])[..., 3].any()
    assert not part(picture, *ARCH)[..., 3].any()


def test_the_halves_mirror_each_other():
    alike = dataclasses.replace(
        DOWN, home_name="Tennessee", home_points=13, home_timeouts=3
    )
    # Away from the words and the logos, which are not mirrored.
    places = ((90, 31, 180, 37), (20, 99, 50, 104), (310, 86, 390, 94))
    visitors, home = (
        paint(known(TEAM), against(away, TEAM), down=alike) for away in (True, False)
    )
    for left, top, right, foot in places:
        one = yellow(part(visitors, left, top, right, foot))
        other = yellow(part(home, WIDTH - right, top, WIDTH - left, foot))
        assert one == pytest.approx(other, abs=6)


@pytest.mark.parametrize(
    "penalty", [PLAYER, TEAM, NAME], ids=["player", "team", "name"]
)
def test_all_is_at_rest_after_its_length(penalty: Penalty):
    assert FLAG.name == FLAG.team
    at_rest = paint(known(penalty), penalty)
    assert np.array_equal(paint(known(penalty, FLAG.name), penalty), at_rest)
    assert not np.array_equal(paint(known(penalty, 0.3), penalty), at_rest)


def test_a_player_who_comes_later_goes_over_to_the_arch():
    name_alone = paint(known(TEAM), TEAM)
    just_known = Times(LONG, LONG, LONG, 0.0)
    assert np.abs(seen(paint(just_known)) - seen(name_alone)).max() <= 2
    half_way = paint(Times(LONG, LONG, LONG, GOES_OVER / 2))
    for place in (ARCH, LOW[True]):
        assert 90 < part(half_way, *place)[..., 3].mean() < 170
    at_rest = paint(Times(LONG, LONG, LONG, FLAG.player))
    assert np.array_equal(at_rest, paint(known(PLAYER)))


def test_a_team_that_comes_later_takes_the_name_to_its_half():
    later = Times(LONG, LONG, GOES_OVER / 2)
    half_way = paint(later, TEAM)
    for place in (ARCH, LOW[True]):
        assert 90 < part(half_way, *place)[..., 3].mean() < 170
    at_rest = paint(Times(LONG, LONG, FLAG.team), TEAM)
    assert np.array_equal(at_rest, paint(known(TEAM), TEAM))


@pytest.mark.parametrize(
    ("penalty", "words"),
    [
        (PLAYER, ("HOLDING", "55", "HOWELL")),
        (Penalty("Holding", True, "", "Howell"), ("HOLDING", "", "HOWELL")),
        (Penalty("Holding", True, "Cashius", "", "", 55), ("HOLDING", "55", "CASHIUS")),
        (Penalty("Holding", None, "", "Howell", "", 0), ("HOLDING", "0", "HOWELL")),
        (Penalty("Holding", True, "", "", "DE", 55), ("HOLDING",)),
        (TEAM, ("HOLDING",)),
    ],
    ids=["all", "no number", "no last name", "number 0", "no name", "no player"],
)
def test_what_is_known_of_a_player_is_written(penalty: Penalty, words: tuple[str, ...]):
    _, stage = draw(penalty, WIDTH, DOWN)
    views = _find_views(dataclasses.replace(stage, times=known(penalty)))
    assert [view.words for view in views] == [words]


def test_a_missing_number_leaves_no_gap():
    places = _set_words(("HOLDING", "", "HOWELL"))
    (_, _, name), (last, _, start) = places.parts
    assert last == "HOWELL"
    assert places.bar is not None
    wide = text_width("HOLDING", NAME_LETTERS)
    assert places.bar == pytest.approx(name + wide + BAR_SPACE[0])
    assert start == pytest.approx(places.bar + BAR_SPACE[1])
    with_number = _set_words(("HOLDING", "55", "HOWELL")).parts
    assert with_number[2][2] > with_number[1][2] + WORD_SPACE
    # A name alone has no line beside it.
    assert _set_words(("HOLDING",)).bar is None


def find_fitting(room: float) -> str:
    """Return the longest name of a penalty that still fits in this room."""
    name = "I"
    while text_width(name + "I", ALONE_LETTERS) <= room:
        name += "I"
    return name


def test_a_name_that_just_fits_is_in_the_short_arch_and_a_longer_one_is_not():
    for room, half, longer_half in (
        (ROOMS[0], HALVES[0], HALVES[1]),
        (ROOMS[1], HALVES[1], HALVES[1]),
    ):
        name = find_fitting(room)
        fits, longer = _set_words((name,)), _set_words((name + "I",))
        assert (fits.half, longer.half) == (half, longer_half)
        assert fits.parts[0][1].height == ALONE_LETTERS.height
    assert longer.parts[0][1].height < ALONE_LETTERS.height
    # It is as wide as its room then.
    text, letters, start = longer.parts[0]
    assert start == pytest.approx(WIDTH / 2 - ROOMS[1] / 2)
    assert text_width(text, letters) == pytest.approx(ROOMS[1], rel=0.01)


def test_a_long_name_on_a_half_is_written_smaller():
    def rows(name: str) -> int:
        """Return how many rows have dark letters."""
        penalty = Penalty(name, True)
        words = part(paint(known(penalty), penalty), 150, 8, 405, 32)
        dark = (words[..., :3].max(axis=2) < 90) & (words[..., 3] > 200)
        return int(dark.any(axis=1).sum())

    long = "Illegal touching of a forward pass"
    assert text_width("DELAY OF GAME", LOW_LETTERS) < LOW_ROOM
    assert text_width(long.upper(), LOW_LETTERS) > LOW_ROOM
    assert rows("Delay of game") == rows("Holding") > rows(long) > 0


@pytest.mark.parametrize(
    "penalty",
    [PLAYER, TEAM, NAME, Penalty(against_away=False), Penalty()],
    ids=["player", "team", "name", "only a team", "only a flag"],
)
def test_nothing_is_left_after_it_went_away(penalty: Penalty):
    times = known(penalty)
    gone = paint(dataclasses.replace(times, leaves=FLAG.leaves), penalty)
    assert np.abs(seen(gone) - seen(below(penalty))).max() <= 1
    # Until it goes it is all there, and after that it gets less.
    starts = paint(dataclasses.replace(times, leaves=0.0), penalty)
    assert np.array_equal(starts, paint(times, penalty))
    going = paint(dataclasses.replace(times, leaves=0.3), penalty)
    assert yellow(going) < yellow(starts)


@pytest.mark.parametrize("seconds", [0.1, 0.27, 0.5])
def test_a_flag_that_goes_while_it_still_comes_leaves_nothing(seconds: float):
    gone = Times(seconds + FLAG.leaves, leaves=FLAG.leaves)
    picture = seen(paint(gone, Penalty()))
    assert np.abs(picture - seen(below(Penalty()))).max() <= 1


@pytest.mark.parametrize("width", [10, 11, 33, 1500])
@pytest.mark.parametrize(
    "penalty", [PLAYER, TEAM, NAME], ids=["player", "team", "name"]
)
def test_any_width_runs(penalty: Penalty, width: int):
    size = below(penalty, width).shape
    moments = (
        Times(0.0),
        Times(0.5),
        known(penalty, 0.3),
        known(penalty),
        dataclasses.replace(known(penalty), leaves=0.3),
    )
    for times in moments:
        assert paint(times, penalty, width).shape == size
