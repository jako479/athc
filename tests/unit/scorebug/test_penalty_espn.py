"""ESPN's flag, the strip on top of its bar, and the colors of the two teams."""

from dataclasses import replace

import numpy as np
import pytest

from athc.scorebug.bars import BARS, draw_layers
from athc.scorebug.display import Display, Penalty, Play
from athc.scorebug.penalty import espn
from athc.scorebug.penalty.parts import Stage, Times, text_width
from athc.scorebug.penalty.show import rows_above

BAR = BARS["espn"]
FLAG = espn.FLAG
# As wide as its plate, so that its pixels are those of the plate.
WIDTH = 984
DOWN = Display(
    "Tennessee", 10, "Cincinnati", 21, 3, 156, down=3, to_go=7, away_has_ball=False
)
KICK = replace(DOWN, down=None, to_go=None, play=Play.KICKOFF)
TRY = replace(DOWN, down=None, to_go=None, play=Play.TWO_POINT)
HOLDING = Penalty("Holding", True, "Sam", "Howell", "QB", 14)
UP = Times(FLAG.flag)
ALL = Times(5, FLAG.name, FLAG.name, FLAG.name)


def bar_below(display: Display = DOWN, width: int = WIDTH) -> np.ndarray:
    """Return the bar without a flag, with the rows above it."""
    whole = draw_layers(BAR, display, width, "modern").whole
    rows = len(draw_layers(BAR, DOWN, width, "modern").whole) + rows_above(BAR, width)
    return np.pad(whole, ((max(rows - len(whole), 0), 0), (0, 0), (0, 0)))


def paint(
    times: Times,
    penalty: Penalty | None = None,
    display: Display = DOWN,
    width: int = WIDTH,
) -> np.ndarray:
    penalty = penalty or Penalty()
    looks = (None, None)
    if penalty.against_away is not None:
        looks = FLAG.guilty, FLAG.other
        looks = looks if penalty.against_away else (FLAG.other, FLAG.guilty)
    stage = Stage(
        BAR,
        width,
        "modern",
        replace(display, flag=True, penalty=penalty),
        penalty,
        draw_layers(BAR, display, width, "modern"),
        draw_layers(BAR, display, width, "modern", looks).empty,
        times,
    )
    return FLAG.paint(bar_below(display, width), stage).astype(int)


def part(picture: np.ndarray, x0: int, y0: int, x1: int, y1: int) -> np.ndarray:
    """Return the pixels between these places on the plate."""
    return picture[y0 + len(picture) - 107 : y1 + len(picture) - 107, x0:x1]


def color(picture: np.ndarray, *place: int) -> tuple[float, float, float]:
    """Return the average color of a place on the plate."""
    red, green, blue = part(picture, *place)[..., :3].mean((0, 1))
    return red, green, blue


def is_yellow(picture: np.ndarray, *place: int) -> bool:
    red, green, blue = color(picture, *place)
    return red > 100 and green > 0.85 * red and blue < 0.3 * red


def is_gray(picture: np.ndarray, *place: int) -> bool:
    shades = color(picture, *place)
    return max(shades) - min(shades) < 6


def strip(picture: np.ndarray) -> np.ndarray:
    """Return what is above the bar."""
    return part(picture, 0, -39, WIDTH, -1)


def words(
    penalty: Penalty, display: Display = DOWN, has_team=True, has_player=True
) -> list[list[str]]:
    """Return the words on the strip, in the groups with an arrow between them."""
    groups = espn._pick_words(display, penalty, has_team, has_player)
    return [[text for _, text in group] for group in groups]


@pytest.mark.parametrize("display", [DOWN, KICK])
def test_flag_comes_in(display):
    assert (paint(Times(0), display=display) == bar_below(display)).all()
    assert (paint(Times(0.033), display=display) != bar_below(display)).any()
    rest = paint(UP, display=display)
    assert (rest == paint(Times(60), display=display)).all()
    # The box is yellow, but for the word in its middle.
    assert is_yellow(rest, 390, 12, 440, 36)
    assert is_yellow(rest, 545, 12, 595, 36)
    assert part(rest, 455, 14, 529, 32)[..., :3].max(axis=2).min() < 20
    # Nothing is above the bar yet.
    assert not strip(rest)[..., 3].any()


def test_yellow_comes_down_from_the_top():
    half, below = paint(Times(0.133)), bar_below()
    # The box was orange, which has much less green than yellow.
    upper, lower = (390, 10, 440, 18), (390, 28, 440, 32)
    assert color(half, *upper)[1] > color(below, *upper)[1] + 40
    assert color(half, *lower)[1] < color(below, *lower)[1]


@pytest.mark.parametrize("against_away", [True, False])
def test_ends_show_the_guilty_team(against_away):
    penalty = Penalty(against_away=against_away)
    away, home = (8, 30, 14, 60), (969, 30, 975, 60)
    guilty, other = (away, home) if against_away else (home, away)
    before = paint(UP, penalty)
    assert not is_yellow(before, *guilty)
    assert not is_gray(before, *other)
    picture = paint(Times(5, team=FLAG.team), penalty)
    assert is_yellow(picture, *guilty)
    assert is_gray(picture, *other)
    assert (picture == paint(Times(60, team=55), penalty)).all()
    # The scores, the clock and the flag stay as they are.
    for place in ((250, 20, 340, 75), (625, 20, 710, 75), (375, 45, 608, 98)):
        assert np.abs(part(picture, *place) - part(before, *place)).max() < 40
    assert (part(picture, 380, 10, 600, 98) == part(before, 380, 10, 600, 98)).all()
    # Without a name there is no strip.
    assert not strip(picture)[..., 3].any()


def test_nothing_changes_at_the_ends_without_a_team():
    picture = paint(Times(5, name=FLAG.name), Penalty("Holding"))
    below = bar_below()
    assert (part(picture, 0, 8, 280, 107) == part(below, 0, 8, 280, 107)).all()
    assert strip(picture)[..., 3].any()


def test_strip_rises_white_and_then_shows_its_words():
    name = Penalty("Holding")
    assert not strip(paint(Times(5, name=0), name))[..., 3].any()
    rising = strip(paint(Times(5, name=0.1), name))[:, 100:900]
    assert not rising[:12, :, 3].any()
    assert rising[18:, :, :3].min() > 225
    rest = strip(paint(Times(5, name=espn.STRIP_AFTER), name))
    # Black beside the words, which are white.
    assert rest[8:24, 100:300, :3].max() < 10
    assert rest[8:24, 400:580, :3].min(axis=2).max() > 245
    assert (rest == strip(paint(Times(60, name=55), name))).all()


def test_guilty_team_goes_before_the_strip():
    first = Times(5, name=espn.STRIP_AFTER, team=espn.STRIP_AFTER)
    assert not strip(paint(first, HOLDING))[..., 3].any()
    assert strip(paint(Times(5, name=0.6, team=0.6), HOLDING))[..., 3].any()
    # If the team was known long ago, the strip comes at once.
    assert strip(paint(Times(5, name=0.1, team=3), HOLDING))[..., 3].any()
    # So it does if the team gets known only after the name.
    assert strip(paint(Times(5, name=0.1, team=0.05), HOLDING))[..., 3].any()


@pytest.mark.parametrize(
    ("known", "expected"),
    [
        ({}, [["HOLDING"], ["TITANS"], ["14", "SAM HOWELL"]]),
        ({"against_away": False}, [["HOLDING"], ["BENGALS"], ["14", "SAM HOWELL"]]),
        ({"against_away": None}, [["HOLDING"], ["14", "SAM HOWELL"]]),
        ({"number": None}, [["HOLDING"], ["TITANS"], ["SAM HOWELL"]]),
        ({"number": 0}, [["HOLDING"], ["TITANS"], ["0", "SAM HOWELL"]]),
        ({"first_name": ""}, [["HOLDING"], ["TITANS"], ["14", "HOWELL"]]),
        ({"last_name": ""}, [["HOLDING"], ["TITANS"], ["14", "SAM"]]),
        ({"first_name": "", "last_name": ""}, [["HOLDING"], ["TITANS"]]),
    ],
)
def test_what_is_not_known_is_left_out(known, expected):
    assert words(replace(HOLDING, **known)) == expected


def test_a_team_without_a_nickname_is_left_out():
    display = replace(DOWN, away_name="Nowhere")
    assert words(HOLDING, display) == [["HOLDING"], ["14", "SAM HOWELL"]]


def test_words_get_smaller_only_if_they_are_too_long():
    def name(letters: int) -> tuple[espn.Group, ...]:
        return (((espn.PENALTY, "H" * letters),),)

    def height_and_width(letters: int) -> tuple[int, float]:
        (patch,) = espn._write_words(1, name(letters))
        there = np.flatnonzero(patch.pixels[..., 3].max(axis=1) > 200)
        return len(there), patch.pixels.shape[1]

    most = next(
        letters
        for letters in range(2, 200)
        if text_width("H" * (letters + 1), espn.PENALTY.letters) > espn.WORDS_ROOM
    )
    usual, _ = height_and_width(2)
    assert height_and_width(most)[0] == usual
    smaller, width = height_and_width(most + 20)
    assert smaller < usual
    assert width <= espn.WORDS_ROOM + usual
    assert espn._write_words(1, name(most))[0].left > espn.STRIP_LEFT


def test_a_player_who_gets_known_later_fades_in():
    without = Times(5, name=3, team=3)
    nobody = replace(HOLDING, first_name="", last_name="", number=None)
    first = paint(replace(without, player=0), HOLDING)
    assert (first == paint(without, nobody)).all()
    rest = paint(ALL, HOLDING)
    assert (paint(replace(without, player=FLAG.player), HOLDING) == rest).all()
    half = strip(paint(replace(without, player=0.1), HOLDING)).astype(int)
    assert (half != strip(first)).any()
    assert (half != strip(rest)).any()


def test_a_team_that_gets_known_later_comes_to_the_words():
    late = Times(5, name=3, team=0)
    alone = Penalty("Holding")
    first = strip(paint(late, replace(HOLDING, last_name="", first_name="")))
    assert (first == strip(paint(Times(5, name=3), alone))).all()


@pytest.mark.parametrize("display", [DOWN, KICK, TRY])
def test_all_of_it_goes_away(display):
    below = bar_below(display)
    going, gone = (replace(ALL, leaves=leaves) for leaves in (0.2, FLAG.leaves))
    assert (paint(going, HOLDING, display) != below).any()
    assert (paint(gone, HOLDING, display) == below).all()


def test_strip_gets_white_and_sinks():
    white = strip(paint(Times(5.14, 3.14, 3.14, 3.14, 0.14), HOLDING))
    assert white[10:, 100:900, :3].min() > 225
    low = strip(paint(Times(5.267, 3.267, 3.267, 3.267, 0.267), HOLDING))
    assert not low[:20, :, 3].any()
    assert low[30:, 100:900, :3].min() > 225


def test_what_was_not_there_never_comes_while_the_flag_goes():
    late = Times(1.1, name=0.05, team=0.05, player=0.05, leaves=0.1)
    nothing = Times(1.1, leaves=0.1)
    assert (paint(late, HOLDING) == paint(nothing, HOLDING)).all()


@pytest.mark.parametrize("width", [10, 480, 1500])
@pytest.mark.parametrize("display", [DOWN, KICK, TRY])
def test_any_width(width, display):
    rising, going = Times(5, 0.6, 0.6, 0.6), replace(ALL, leaves=0.2)
    for times in (Times(0.1), UP, rising, ALL, going):
        picture = paint(times, HOLDING, display, width)
        assert picture.shape == bar_below(display, width).shape
