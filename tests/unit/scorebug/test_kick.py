"""When the field goal tab and the wind are on a bar, and where that is drawn."""

import dataclasses
from collections.abc import Callable, Iterator
from types import SimpleNamespace

import numpy as np
import pytest

from athc.scorebug import bar_overlay
from athc.scorebug.bar_overlay import BarOverlay
from athc.scorebug.bars import BARS, bar_rows, draw_bar
from athc.scorebug.display import Display, FieldGoal, Touchdown, Wind
from athc.scorebug.kick.parts import Canvas, Kick, Stage
from athc.scorebug.kick.show import KICKS
from athc.scorebug.penalty.show import FLAGS
from athc.scorebug.picture import GAME_WIDTH, Picture
from athc.scorebug.windows import Rect
from tests.unit.scorebug.conftest import Drawing, drawing_of

WINDOW = Rect(50, 40, 1300, 800)
PLACE = Picture(100, 100, 1.25)
DOWN = Display("Carolina", 3, "Philadelphia", 0, 2, 490, 3, 3, 4, 6, 8, True)
TRIED = dataclasses.replace(DOWN, field_goal=FieldGoal(True, 46))
WINDY = dataclasses.replace(DOWN, wind=Wind(12, "SW"))
BOTH = dataclasses.replace(TRIED, wind=Wind(12, "SW"))
COMES, GOES = 0.5, 0.25
PLAIN = Kick(lambda *_: None, 40, 30, COMES, GOES, wind=COMES, wind_goes=GOES)


@pytest.fixture
def stages(monkeypatch) -> list[Stage]:
    """What a plain tab in the place of ESPN's was painted with."""
    seen: list[Stage] = []

    def paint(canvas: Canvas, stage: Stage) -> None:
        seen.append(stage)
        canvas.picture[:] = 255
        canvas.lay_bar()

    monkeypatch.setitem(KICKS, "espn", dataclasses.replace(PLAIN, paint=paint))
    return seen


@pytest.fixture
def bar() -> Iterator[BarOverlay]:
    bar = BarOverlay("espn", "modern", sheet=Drawing())
    yield bar
    bar.close()


@pytest.fixture
def show(bar, stages, monkeypatch) -> Callable[..., np.ndarray]:
    """Shows a score this long after the start, and returns what is then drawn."""
    clock = SimpleNamespace(now=0.0)
    time = SimpleNamespace(monotonic=lambda: 1000 + clock.now)
    monkeypatch.setattr(bar_overlay, "time", time)

    def show(display: Display, at: float, place: Picture = PLACE, **how) -> np.ndarray:
        clock.now = at
        bar.show(display, WINDOW, place, **how)
        return drawing_of(bar).picture

    return show


def drawn(display: Display = DOWN) -> np.ndarray:
    """Return the bar as it is without any of it."""
    bar = BARS["espn"]
    return np.asarray(draw_bar(bar, display, round(bar.width * PLACE.scale), "modern"))


def test_the_tab_comes_stays_and_goes(bar, show, stages):
    show(DOWN, 0)
    show(TRIED, 1)
    assert bar.is_changing
    show(TRIED, 1.25)
    rest = show(TRIED, 1 + COMES)
    assert not bar.is_changing
    assert show(TRIED, 60) is rest
    assert [stage.tab.since for stage in stages] == [0, 0.25, COMES]
    show(DOWN, 61)
    show(DOWN, 61.125)
    assert [stage.tab.leaves for stage in stages[3:]] == [0, 0.125]
    assert np.array_equal(show(DOWN, 61 + GOES), drawn())
    assert not bar.is_changing


def test_one_that_is_over_too_soon_comes_in_first(show, stages):
    show(DOWN, 0)
    show(TRIED, 1)
    show(DOWN, 1.25)
    show(DOWN, 1.625)
    assert [stage.tab.leaves for stage in stages] == [None, None, 0.125]


def test_it_is_just_there_on_a_bar_that_was_away(bar, show):
    first = show(TRIED, 0)
    assert not bar.is_changing
    assert show(TRIED, 1) is first


def test_the_bar_stays_where_it_was(bar, show):
    show(DOWN, 0)
    plain = drawing_of(bar).place
    picture = show(TRIED, 1)
    place = drawing_of(bar).place
    above, beside = len(picture) - len(drawn()), plain.left - place.left
    assert above == plain.top - place.top > 0
    assert beside == (picture.shape[1] - plain.width) // 2 > 0
    assert np.array_equal(picture[above + 20, beside + 200], drawn()[20, 200])


@pytest.mark.parametrize("size", [1.0, GAME_WIDTH / BARS["espn"].width])
def test_nothing_is_beside_the_picture(bar, show, size):
    bar.change("espn", "modern", size)
    show(DOWN, 0)
    show(TRIED, 1)
    place = drawing_of(bar).place
    left = WINDOW.left + PLACE.left
    assert left - 1 <= place.left
    assert place.left + place.width <= left + GAME_WIDTH * PLACE.scale + 1


@pytest.mark.parametrize(("size", "cut_at"), [(1.0, 300), (0.25, 360)])
def test_it_is_cut_off_at_the_same_place_as_the_bar(bar, show, size, cut_at):
    """In the middle of the bar, and right of a small one."""
    bar.change("espn", "modern", size)
    show(DOWN, 0, cut_at=cut_at)
    show(TRIED, 1, cut_at=cut_at)
    place = drawing_of(bar).place
    assert place.left + place.width <= WINDOW.left + PLACE.left + cut_at * PLACE.scale


@pytest.mark.parametrize("display", [TRIED, WINDY, BOTH])
def test_the_area_has_what_is_above_the_bar(bar, show, display):
    plain = bar.area(DOWN, WINDOW, PLACE)
    show(DOWN, 0)
    assert len(show(display, 1)) == bar.area(display, WINDOW, PLACE).height
    assert bar.area(display, WINDOW, PLACE).height > plain.height
    assert plain.height == bar_rows(bar.bar, plain.width)


def test_a_flag_takes_its_place(bar, show, stages):
    show(DOWN, 0)
    show(BOTH, 1)
    show(dataclasses.replace(BOTH, flag=True), 2)
    assert (stages[-1].tab.leaves, stages[-1].blows.leaves) == (0, 0)


def test_it_waits_until_a_flag_is_gone(bar, show, stages):
    flagged = dataclasses.replace(TRIED, flag=True)
    show(flagged, 0)
    show(flagged, 5)
    show(TRIED, 6)
    assert not stages
    shown = 6.0
    while not stages:
        assert bar.is_changing
        shown += 0.0625
        show(TRIED, shown)
    assert stages[0].tab.since == 0
    assert shown == pytest.approx(6 + FLAGS["espn"].leaves, abs=0.07)


def test_it_is_gone_at_once_where_a_flag_needs_its_place(show, stages, monkeypatch):
    kick = dataclasses.replace(KICKS["espn"], makes_way=True)
    monkeypatch.setitem(KICKS, "espn", kick)
    show(DOWN, 0)
    show(TRIED, 1)
    show(dataclasses.replace(TRIED, flag=True), 2)
    assert len(stages) == 1


def test_it_does_not_come_back_after_a_touchdown(bar, show, stages):
    show(DOWN, 0)
    show(TRIED, 1)
    scored = dataclasses.replace(DOWN, touchdown=Touchdown(True))
    show(scored, 2)
    seen = len(stages)
    show(scored, 60)
    assert len(stages) == seen


def test_without_a_distance_there_is_no_tab(show, stages):
    show(DOWN, 0)
    show(dataclasses.replace(DOWN, field_goal=FieldGoal(True)), 1)
    assert not stages


def test_a_network_without_wind_never_shows_it(show, stages, monkeypatch):
    never = dataclasses.replace(KICKS["espn"], wind=0, wind_goes=0)
    monkeypatch.setitem(KICKS, "espn", never)
    show(DOWN, 0)
    show(WINDY, 1)
    assert not stages


def test_the_tab_waits_for_the_wind_in_its_place(bar, show, stages, monkeypatch):
    kick = dataclasses.replace(KICKS["espn"], wind_first=2.0)
    monkeypatch.setitem(KICKS, "espn", kick)
    show(DOWN, 0)
    show(BOTH, 1)
    last = 1 + COMES + 2.0
    show(BOTH, last - 0.125)
    assert bar.is_changing
    assert (stages[-1].tab.since, stages[-1].blows.leaves) == (None, None)
    show(BOTH, last)
    assert stages[-1].blows.leaves == 0
    show(BOTH, last + GOES)
    assert (stages[-1].tab.since, stages[-1].blows.since) == (0, None)
    show(BOTH, 60)
    assert stages[-1].blows.since is None


def test_the_wind_waits_for_a_tab_that_goes(bar, show, stages, monkeypatch):
    kick = dataclasses.replace(KICKS["espn"], wind_first=2.0)
    monkeypatch.setitem(KICKS, "espn", kick)
    show(DOWN, 0)
    show(TRIED, 1)
    show(WINDY, 2)
    assert (stages[-1].tab.leaves, stages[-1].blows.since) == (0, None)
    assert bar.is_changing
    show(WINDY, 2 + GOES)
    assert (stages[-1].tab.since, stages[-1].blows.since) == (None, 0)


def test_a_wind_at_rest_is_not_painted_again_while_the_tab_waits(
    bar, show, stages, monkeypatch
):
    kick = dataclasses.replace(KICKS["espn"], wind_first=2.0)
    monkeypatch.setitem(KICKS, "espn", kick)
    show(DOWN, 0)
    show(BOTH, 1)
    rest = show(BOTH, 2)
    seen = len(stages)
    assert show(BOTH, 2.5) is rest
    assert len(stages) == seen
    assert bar.is_changing


def test_both_are_there_at_once_where_there_is_room(show, stages):
    show(DOWN, 0)
    show(BOTH, 1)
    assert (stages[-1].tab.since, stages[-1].blows.since) == (0, 0)


@pytest.mark.parametrize("style", KICKS)
def test_new_points_come_while_the_tab_goes(style, monkeypatch):
    clock = SimpleNamespace(now=0.0)
    time = SimpleNamespace(monotonic=lambda: clock.now)
    monkeypatch.setattr(bar_overlay, "time", time)
    good = dataclasses.replace(DOWN, away_points=6, down=None, to_go=None)
    bar, place = BarOverlay(style, "modern", sheet=Drawing()), PLACE
    screen = Rect(0, 0, 1920, 1080)

    def at(now: float, display: Display) -> np.ndarray:
        clock.now = now
        bar.show(display, screen, place)
        return drawing_of(bar).picture

    at(0, DOWN)
    at(1, TRIED)
    rest = at(20, TRIED)
    # The tab is still above the bar then, if it was.
    assert len(at(21, good)) == len(rest)
    last = rest
    for step in range(4, 200, 4):
        last = at(21 + step / 30, good)
    plain = draw_bar(
        BARS[style], good, round(BARS[style].width * place.scale), "modern"
    )
    assert np.array_equal(last, np.asarray(plain))
    assert not bar.is_changing
    bar.close()
