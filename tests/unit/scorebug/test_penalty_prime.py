"""Prime's flag, its penalty and the guilty player."""

from dataclasses import replace

import numpy as np
import pytest

from athc.scorebug.bars import BARS, Layers, draw_layers
from athc.scorebug.display import Display, Penalty, Play
from athc.scorebug.penalty import prime
from athc.scorebug.penalty.parts import Stage, Times, text_width
from athc.scorebug.penalty.show import rows_above

WIDTH = 893
DOWN = Display("Tennessee", 10, "Cincinnati", 21, 3, 156, down=3, to_go=7)
HOLDING = Penalty("Holding", True, "Sam", "Howell", "QB", 14)
FLAG = prime.FLAG
UP = Times(FLAG.flag)
ALL = Times(5, FLAG.name, FLAG.team, FLAG.name)


def below(
    style: str = "prime", width: int = WIDTH, display: Display = DOWN
) -> tuple[np.ndarray, Layers]:
    """Return the bar under the flag, with the rows above it."""
    layers = draw_layers(BARS[style], display, width, "modern")
    above = rows_above(BARS[style], width)
    return np.pad(layers.whole, ((above, 0), (0, 0), (0, 0))), layers


def paint(
    times: Times,
    penalty: Penalty | None = None,
    style: str = "prime",
    width: int = WIDTH,
    display: Display = DOWN,
) -> np.ndarray:
    picture, layers = below(style, width, display)
    penalty = penalty or Penalty()
    bar = BARS[style]
    display = replace(display, flag=True, penalty=penalty)
    stage = Stage(bar, width, "modern", display, penalty, layers, None, times)
    return FLAG.paint(picture, stage).astype(int)


def part(picture: np.ndarray, x0: int, y0: int, x1: int, y1: int) -> np.ndarray:
    """Return the pixels between these places on the plate."""
    above = len(picture) - len(below()[1].empty)
    return picture[y0 + above : y1 + above, x0:x1]


def tab(picture: np.ndarray, away: bool) -> np.ndarray:
    """Return what is above one half of the bar."""
    return part(picture, *((0, -48, 446, -2) if away else (447, -48, 893, -2)))


def lines(picture: np.ndarray) -> tuple[bool, bool]:
    """Tell whether the visitors' and the home team's lower line is gold."""

    def is_gold(x: int) -> bool:
        red, _, blue = part(picture, x, 88, x + 2, 90)[..., :3].mean((0, 1))
        return bool(red > 200 and blue < 90)

    return is_gold(100), is_gold(791)


@pytest.mark.parametrize("style", ["prime", "prime_pnfl"])
def test_flag_comes_in(style):
    picture = below(style)[0]
    assert (paint(Times(0), style=style) == picture).all()
    first = paint(Times(1 / 30), style=style)
    assert (first != picture).any()
    # Only the box and the mark beside it change at first.
    assert (part(first, 0, 60, WIDTH, 99) == part(picture, 0, 60, WIDTH, 99)).all()
    rest = paint(UP, style=style)
    assert (rest == paint(Times(60), style=style)).all()
    # The middle of the box is yellow, and the mark is gold.
    red, green, blue = part(rest, 560, 40, 570, 45)[..., :3].mean((0, 1))
    assert red > green > 2 * blue
    mark = part(rest, 312, 16, 366, 46)[..., :3].reshape(-1, 3)
    light = mark[mark.max(1) > 200]
    assert len(light) > 100
    assert (light[:, 2] < 90).all()


def test_flag_is_wiped_over_the_old_down():
    half = paint(Times(0.2))
    picture = below()[0]
    # The shield is in the left part of the box, and the right end is still as it was.
    assert (part(half, 430, 20, 450, 40) != part(picture, 430, 20, 450, 40)).any()
    assert (part(half, 587, 10, 590, 14) == part(picture, 587, 10, 590, 14)).all()


def test_lines_run_from_the_middle():
    early, late = paint(Times(0.45)), paint(UP)
    assert lines(early) == (False, False)
    assert lines(late) == (True, True)
    near = part(early, 560, 86, 562, 87)
    assert (near[..., 0] > near[..., 2] + 60).all()


@pytest.mark.parametrize("away", [True, False])
def test_penalty_is_above_the_guilty_team(away):
    penalty = Penalty("Holding", away)
    picture = paint(Times(5, FLAG.name, FLAG.team), penalty)
    assert tab(picture, away)[..., 3].max() == 255
    assert not tab(picture, not away).any()
    assert lines(picture) == (away, not away)
    assert (picture == paint(Times(60, 50, 50), penalty)).all()


def test_both_teams_are_mirrored():
    home, away = (
        paint(Times(5, 5, 5), Penalty("Holding", side)) for side in (False, True)
    )
    solid = tab(away, True)[..., 3] > 128
    mirrored = tab(home, False)[:, ::-1, 3] > 128
    assert (solid != mirrored).mean() < 0.01
    # But not the words.
    assert (tab(away, True) != tab(home, False)[:, ::-1]).any()


def test_team_alone_is_highlighted():
    picture = paint(Times(5, team=5), Penalty(against_away=False))
    assert lines(picture) == (False, True)
    assert not picture[: rows_above(BARS["prime"], WIDTH)].any()


def test_player_comes_later():
    alone = paint(Times(5, 4, 4), HOLDING)
    half = paint(Times(5, 4, 4, FLAG.player / 2), HOLDING)
    there = paint(Times(5, 4, 4, FLAG.player), HOLDING)
    assert (there == paint(Times(5, 4, 4, 3), HOLDING)).all()
    assert (tab(half, True) != tab(alone, True)).any()
    assert (tab(half, True) != tab(there, True)).any()
    # Nothing but the text goes over.
    assert (half[..., 3] == there[..., 3]).all()
    # One who is known together with the penalty rises with it.
    rising = Times(5, 0.4, 0.4, 0.4)
    later = replace(rising, player=0.2)
    assert (paint(rising, HOLDING) == paint(later, HOLDING)).all()


@pytest.mark.parametrize(
    ("penalty", "texts"),
    [
        (HOLDING, ("14", "HOWELL")),
        (replace(HOLDING, number=0), ("0", "HOWELL")),
        (replace(HOLDING, number=None), ("", "HOWELL")),
        (replace(HOLDING, first_name="", position=""), ("14", "HOWELL")),
        (replace(HOLDING, last_name=""), ("14", "SAM")),
    ],
)
def test_what_is_known_of_the_player(penalty, texts):
    _, layers = below()
    bar = BARS["prime"]
    stage = Stage(bar, WIDTH, "modern", DOWN, penalty, layers, None, ALL)
    assert prime.player_says(stage) == texts


def test_player_without_a_number_has_no_line():
    row = prime._player(1, "", "HOWELL", True)
    assert len(row) == 1
    middle = row[0].left + row[0].pixels.shape[1] / 2
    assert middle == pytest.approx(2 * prime.MIDDLE - prime.PLAYER_PLACE[0], abs=1.5)


def test_long_names_get_smaller():
    letters = prime.NAME_LETTERS
    fits = "I" * int(prime.ROOM / text_width("I" * 10, letters) * 10)
    while text_width(fits, letters) > prime.ROOM:
        fits = fits[1:]
    longer = fits + "I" * 3

    def size(name: str) -> tuple[int, int]:
        shape = prime._name(1, name, prime.NAME_PLACE, False).pixels[..., 3] > 128
        return int(shape.any(1).sum()), int(shape.any(0).sum())

    assert size(fits)[0] == size("I")[0]
    assert size(longer)[0] < size(fits)[0]
    assert size(longer)[1] <= prime.ROOM


def test_long_player_gets_smaller():
    def size(name: str) -> tuple[int, int]:
        row = prime._player(1, "14", name, False)
        right = row[-1].left + row[-1].pixels.shape[1]
        return len(row[-1].pixels), right - row[0].left

    assert size("HOWELL")[0] == size("WARD")[0]
    high, wide = size("WOLFESCHLEGELSTEINHAUSEN JR.")
    assert high < size("WARD")[0]
    assert wide <= prime.ROOM + high


def test_all_goes_away():
    picture = below()[0]
    assert (paint(replace(ALL, leaves=0), HOLDING) == paint(ALL, HOLDING)).all()
    half = paint(replace(ALL, leaves=0.35), HOLDING)
    # The middle of the next down shows before the rest of it.
    assert (part(half, 440, 10, 480, 50) == part(picture, 440, 10, 480, 50)).all()
    assert (half != picture).any()
    almost = paint(replace(ALL, leaves=FLAG.leaves - 0.001), HOLDING)
    assert np.abs(almost - picture).mean() < 1
    assert (paint(replace(ALL, leaves=FLAG.leaves), HOLDING) == picture).all()


def test_banner_is_covered_too():
    kickoff = replace(DOWN, down=None, to_go=None, play=Play.KICKOFF)
    picture = below(display=kickoff)[0]
    rest = paint(UP, display=kickoff)
    # The mark is there again in its place, as over a down.
    place = 312, 14, 366, 46
    assert (part(rest, *place) != part(picture, *place)).any()
    assert np.abs(part(rest, *place) - part(paint(UP), *place)).max() <= 1
    gone = paint(replace(UP, leaves=FLAG.leaves), display=kickoff)
    assert (gone == picture).all()


@pytest.mark.parametrize("width", [10, 97, 1500])
@pytest.mark.parametrize("away", [True, False])
def test_any_width(width, away):
    penalty = replace(HOLDING, against_away=away)
    picture = below(width=width)[0]
    for times in (Times(0.1), UP, Times(5, 0.3, 0.3, 0.1), replace(ALL, leaves=0.3)):
        painted = paint(times, penalty, width=width)
        assert painted.shape == picture.shape
        assert (painted != picture).any()
    gone = paint(replace(ALL, leaves=FLAG.leaves), penalty, width=width)
    assert (gone == picture).all()
