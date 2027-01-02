"""When a touchdown's graphic takes the place of the bar, and where it is."""

import dataclasses
from collections.abc import Callable, Iterator
from types import SimpleNamespace

import numpy as np
import pytest

from athc.scorebug import bar_overlay
from athc.scorebug.bar_overlay import BarOverlay
from athc.scorebug.bars import BARS, draw_bar
from athc.scorebug.display import Display, Touchdown
from athc.scorebug.look import MOST, Look
from athc.scorebug.picture import ABOVE, GAME_WIDTH, ON, UNDER, Picture
from athc.scorebug.sheet import find_area
from athc.scorebug.touchdown.parts import Canvas, Graphic, Scene
from athc.scorebug.touchdown.show import GRAPHICS, rows_beyond
from athc.scorebug.windows import Rect
from tests.unit.scorebug.conftest import Drawing, drawing_of

WINDOW = Rect(50, 40, 1300, 800)
PLACE = Picture(100, 100, 1.25)
BEFORE = Display("Carolina", 3, "Philadelphia", 0, 2, 490, 3, 3, 1, 10, 25, True)
AFTER = dataclasses.replace(
    BEFORE, away_points=9, down=None, to_go=None, away_has_ball=None
)
SCORED = dataclasses.replace(AFTER, touchdown=Touchdown(True))
# What the bar comes back with: its points only change then.
BACK = dataclasses.replace(AFTER, away_points=3)
LASTS = 4.0


class AtOnce:
    """Draws right away."""

    def submit(self, do, /, *how):
        return SimpleNamespace(
            done=lambda: True, result=lambda: do(*how), cancel=lambda: False
        )


@pytest.fixture
def scenes(monkeypatch) -> list[Scene]:
    """What a plain graphic in the place of the World feed's was painted with."""
    seen: list[Scene] = []

    def paint(scene: Scene) -> np.ndarray:
        seen.append(scene)
        canvas = Canvas(scene)
        canvas.lay_bar(scene.old if scene.seconds < LASTS / 2 else scene.new)
        return canvas.done()

    graphic = Graphic(paint, lasts=LASTS, rise=50, sink=10)
    monkeypatch.setitem(GRAPHICS, "world", graphic)
    return seen


@pytest.fixture
def bar() -> Iterator[BarOverlay]:
    bar = BarOverlay("world", "modern", sheet=Drawing())
    yield bar
    bar.close()


@pytest.fixture
def show(bar, scenes, monkeypatch) -> Callable[..., np.ndarray]:
    """Shows a score this long after the start, and returns what is then drawn."""
    clock = SimpleNamespace(now=0.0)
    time = SimpleNamespace(monotonic=lambda: 1000 + clock.now)
    monkeypatch.setattr(bar_overlay, "time", time)
    monkeypatch.setattr(bar, "worker", AtOnce())

    def show(display: Display, at: float, place: Picture = PLACE, **how) -> np.ndarray:
        clock.now = at
        bar.show(display, WINDOW, place, **how)
        return drawing_of(bar).picture

    return show


def drawn(display: Display, place: Picture = PLACE) -> np.ndarray:
    """Return the bar as it is without a graphic."""
    bar = BARS["world"]
    width = round(bar.width * place.scale)
    return np.asarray(draw_bar(bar, display, width, "modern"))


def test_it_runs_once_and_then_the_bar_is_back(bar, show, scenes):
    show(BEFORE, 0)
    show(SCORED, 1)
    assert bar.is_changing
    show(SCORED, 1 + LASTS - 0.01)
    assert [round(scene.seconds, 2) for scene in scenes] == [0, LASTS - 0.01]
    assert np.array_equal(scenes[-1].old, drawn(BEFORE))
    assert np.array_equal(scenes[-1].new, drawn(BACK))
    first = show(SCORED, 1 + LASTS).astype(int)
    assert np.abs(first - drawn(BACK)).max() <= 2
    assert bar.is_changing
    assert np.array_equal(show(SCORED, 60), drawn(AFTER))
    assert not bar.is_changing
    assert len(scenes) == 2


def test_points_that_changed_in_the_graphic_are_there_after_it(
    bar, show, scenes, monkeypatch
):
    graphic = dataclasses.replace(GRAPHICS["world"], has_points=True)
    monkeypatch.setitem(GRAPHICS, "world", graphic)
    show(BEFORE, 0)
    show(SCORED, 1)
    show(SCORED, 2)
    assert np.array_equal(scenes[-1].new, drawn(AFTER))
    assert np.array_equal(show(SCORED, 1 + LASTS), drawn(AFTER))
    assert not bar.is_changing


def test_the_next_touchdown_has_one_too(show, scenes):
    show(BEFORE, 0)
    show(SCORED, 1)
    show(AFTER, 100)
    show(SCORED, 200)
    assert [scene.seconds for scene in scenes] == [0, 0]


def test_it_runs_to_its_end_and_takes_in_a_name(show, scenes):
    show(BEFORE, 0)
    show(SCORED, 1)
    named = Touchdown(True, "Tetairoa", "McMillan")
    show(dataclasses.replace(AFTER, touchdown=named), 2)
    show(AFTER, 3)
    assert [scene.touchdown for scene in scenes] == [Touchdown(True), named, named]
    assert scenes[-1].seconds == 2


def test_a_clock_goes_on_below_it(show, scenes):
    show(BEFORE, 0)
    show(SCORED, 1)
    later = dataclasses.replace(SCORED, play_clock=20)
    show(later, 2)
    show(later, 3)
    wanted = dataclasses.replace(BACK, play_clock=20)
    assert np.array_equal(scenes[-1].new, drawn(wanted))


def test_none_comes_on_a_bar_that_was_not_there(bar, show, scenes):
    assert np.array_equal(show(SCORED, 0), drawn(AFTER))
    show(SCORED, 1)
    assert not scenes
    # One that runs is over if the bar goes away or gets another size.
    show(AFTER, 2)
    show(SCORED, 3)
    bar.hide()
    assert np.array_equal(show(SCORED, 3.5), drawn(AFTER))
    show(AFTER, 4)
    show(SCORED, 5)
    larger = Picture(100, 100, 1.3)
    assert np.array_equal(show(SCORED, 5.5, larger), drawn(AFTER, larger))
    assert len(scenes) == 2


def test_every_network_has_one():
    assert set(GRAPHICS) == {bar.plate for bar in BARS.values()}


def test_a_bar_beside_the_picture_keeps_its_field(bar, show, scenes, monkeypatch):
    monkeypatch.setitem(GRAPHICS, "fox", GRAPHICS["world"])
    bar.change("fox", "modern", 1, UNDER)
    before = show(BEFORE, 0)
    show(SCORED, 1)
    show(SCORED, 2)
    assert np.array_equal(scenes[-1].old, before)
    after = show(SCORED, 1 + LASTS)
    assert np.array_equal(scenes[-1].new, after)


@pytest.mark.parametrize("edge", [ABOVE, ON, UNDER])
def test_it_is_as_wide_as_the_picture_and_the_bar_stays_in_place(bar, show, edge):
    bar.change("world", "modern", 1, edge)
    show(BEFORE, 0)
    before = drawing_of(bar).place
    picture = show(SCORED, 1)
    place = drawing_of(bar).place
    assert place.left == WINDOW.left + PLACE.left
    assert place.width == round(GAME_WIDTH * PLACE.scale)
    above, below = rows_beyond(bar.bar, before.width)
    assert above > 0
    assert below > 0
    assert place.top == before.top - above
    assert place.height == before.height + above + below
    left = before.left - place.left
    part = picture[above : above + before.height, left : left + before.width]
    assert np.abs(part.astype(int) - drawn(BEFORE)).max() <= 1


def test_nothing_of_it_is_beyond_the_edge_of_another_window(show):
    show(BEFORE, 0)
    assert show(SCORED, 1, cut_at=300).shape[1] == round(300 * PLACE.scale)


def test_its_time_starts_with_its_first_picture(bar, show, scenes, monkeypatch):
    """That one takes long to draw, and the next ones would be skipped."""
    show(BEFORE, 0)
    paint = GRAPHICS["world"].paint

    def paint_slowly(scene: Scene) -> np.ndarray:
        if not scenes:
            later = bar_overlay.time.monotonic() + 0.1
            time = SimpleNamespace(monotonic=lambda: later)
            monkeypatch.setattr(bar_overlay, "time", time)
        return paint(scene)

    slow = dataclasses.replace(GRAPHICS["world"], paint=paint_slowly)
    monkeypatch.setitem(GRAPHICS, "world", slow)
    show(SCORED, 1)
    show(SCORED, 1)
    assert [scene.seconds for scene in scenes] == [0, 0]


@pytest.mark.parametrize("style", ["nbc", "prime"])
@pytest.mark.parametrize("edge", [ABOVE, UNDER])
def test_the_window_has_room_for_it(bar, show, style, edge):
    bar.change(style, "modern", Look(style, MOST).share, edge)
    show(BEFORE, 0)
    show(SCORED, 1)
    place, room = drawing_of(bar).place, find_area(WINDOW, PLACE)
    assert room.top <= place.top
    assert place.top + place.height <= room.top + room.height
