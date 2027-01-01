"""The score bar, as it is drawn in the one window."""

import dataclasses
from collections.abc import Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from types import SimpleNamespace

import numpy as np
import pytest

from athc.scorebug import bar_overlay, bars, windows
from athc.scorebug.bar_overlay import LEAST_WIDTH, BarOverlay
from athc.scorebug.bars import (
    BARS,
    FLAG_YELLOW,
    draw_bar,
    draw_layers,
    lay_on_ground,
)
from athc.scorebug.changes import Change, Scene, pick
from athc.scorebug.display import Display, Play
from athc.scorebug.look import LEAST, MOST, Look
from athc.scorebug.picture import ABOVE, ON, PLACES, UNDER, Picture
from athc.scorebug.sheet import SCORE as SCORE_LAYER
from athc.scorebug.sheet import find_area
from athc.scorebug.windows import Rect
from tests.unit.scorebug.conftest import NETWORKS, Drawing, drawing_of

WINDOW = Rect(50, 40, 1300, 800)
PLACE = Picture(100, 100, 1.25)
SCORE = Display("Denver", 28, "Minnesota", 14)
# Where the picture starts below its title bar and where it ends, on the screen.
STARTS, ENDS = round(40 + 100 + 21 * 1.25), round(40 + 100 + 480 * 1.25)
# How much of a bar's height hangs over the picture, if any does: above it and under it.
HANGS = {
    # Above it only the foot of the circle does, clear of the results of a play.
    "nbc": (4 / 140, 33 / 140),
    "prime": (13 / 99, 7 / 99),
    "netflix": (23 / 112, 6 / 112),
    "world": (1 / 74, 0),
}


@pytest.fixture
def bar() -> Iterator[BarOverlay]:
    bar = BarOverlay("cbs", "helmet", sheet=Drawing())
    yield bar
    bar.close()


def area(bar: BarOverlay) -> Rect:
    """Return where the bar shows on the screen."""
    return drawing_of(bar).place


def test_sits_at_its_place(bar):
    bar.show(SCORE, WINDOW, PLACE)
    shown = area(bar)
    assert shown.width == round(354.5 * 1.25)
    middle = WINDOW.left + 100 + bar.bar.center_x * 1.25
    assert shown.left + shown.width / 2 == pytest.approx(middle, abs=1)
    bottom = WINDOW.top + 100 + bar.bar.bottom * 1.25
    assert shown.top + shown.height == pytest.approx(bottom, abs=1)
    assert bar.visible
    assert bar.sheet.layers == {SCORE_LAYER}


def test_is_drawn_in_the_real_window_and_lets_clicks_through(sheet):
    bar = BarOverlay("cbs", "helmet", sheet=sheet)
    try:
        # It has no window of its own.
        assert bar.handle == sheet.handle
        assert not hasattr(bar, "root")
        sheet.put(find_area(WINDOW, PLACE))
        bar.show(SCORE, WINDOW, PLACE)
        sheet.paint()
        sheet.root.update()
        shown = bar.area(SCORE, WINDOW, PLACE)
        left, top = shown.left - sheet.area.left, shown.top - sheet.area.top
        alpha = sheet._surface.pixels[..., 3]
        inside = alpha[top : top + shown.height, left : left + shown.width]
        assert inside[shown.height // 2, shown.width // 2] == 255
        assert alpha.sum() == inside.sum()
        point = shown.left + shown.width // 2, shown.top + shown.height // 2
        assert not windows.is_uncovered(bar.handle, *point)
        # See-through, it is at the same place.
        bar.show(SCORE, WINDOW, PLACE, None, 0.5)
        sheet.paint()
        assert inside[shown.height // 2, shown.width // 2] == pytest.approx(128, abs=1)
        assert alpha.sum() == inside.sum()
    finally:
        bar.close()


def test_hiding_draws_nothing_and_keeps_the_window(sheet):
    bar = BarOverlay("cbs", "helmet", sheet=sheet)
    try:
        sheet.put(find_area(WINDOW, PLACE))
        bar.show(SCORE, WINDOW, PLACE)
        sheet.paint()
        assert sheet._surface.pixels.any()
        bar.hide()
        assert not bar.visible
        sheet.paint()
        sheet.root.update()
        assert not sheet._surface.pixels.any()
        assert sheet.root.winfo_viewable()
    finally:
        bar.close()
    # Closing it leaves the window to the others that are drawn in it.
    assert windows.is_open(sheet.handle)


def test_hiding_twice_draws_nothing_once(bar, monkeypatch):
    bar.show(SCORE, WINDOW, PLACE)
    drawn = []
    monkeypatch.setattr(bar.sheet, "draw", lambda *call: drawn.append(call))
    bar.hide()
    # Not again: by then the plain text may be drawn in its place.
    bar.hide()
    assert drawn == [(SCORE_LAYER, None)]


@pytest.fixture
def painted(bar) -> list:
    """What is painted: each picture with its left and its top edge on the screen, and
    how solid it is."""
    return bar.sheet.draws


@pytest.mark.parametrize("size", [LEAST, MOST])
@pytest.mark.parametrize("edge", [ABOVE, UNDER])
@pytest.mark.parametrize("style", NETWORKS)
def test_its_straight_edge_lies_on_the_edge_of_the_picture(
    bar, painted, style, edge, size
):
    display = dataclasses.replace(SCORE, down=1, to_go=10, away_has_ball=True)
    bar.change(style, "helmet", Look(style, size).share, edge)
    bar.show(display, WINDOW, PLACE)
    ((picture, _, top, _),) = painted
    height, width = picture.shape[:2]
    # FOX alone stays 2 pixels away from the picture, and every other bar lies on it.
    apart = BARS[style].apart
    assert apart == (2 if style == "fox" else 0)
    # The rows of the bar that are over the picture.
    over = top + height + apart - STARTS if edge == ABOVE else ENDS + apart - top
    share = HANGS.get(style, (0, 0))[edge == UNDER]
    assert over == pytest.approx(share * height, abs=1)
    if (style, edge) == ("nbc", ABOVE):
        return  # only its circle and its box for the down are there
    # The one right beside it is solid from end to end, but for round corners.
    beside = STARTS - apart - 1 - top if edge == ABOVE else ENDS + apart - top
    columns = np.arange(round(width * 0.1), round(width * 0.9))
    assert picture[beside, columns, 3].min() >= 128


@pytest.mark.parametrize("away_has_ball", [True, False])
def test_of_nbc_only_its_circle_lies_on_the_picture(bar, painted, away_has_ball):
    display = dataclasses.replace(SCORE, down=1, to_go=10, away_has_ball=away_has_ball)
    bar.change("nbc", "helmet", 1, UNDER)
    bar.show(display, WINDOW, PLACE)
    picture, _, top, _ = painted[-1]
    # Not the row right at the edge, which may be on either side.
    over = picture[: ENDS - top - 1, :, 3] > 128
    assert over.any()
    seen = np.flatnonzero(over.any(axis=0)) / picture.shape[1]
    assert seen.min() > 0.4
    assert seen.max() < 0.6
    # Above the picture the box for the down ends right on its edge, without a gap.
    bar.change("nbc", "helmet", 1, ABOVE)
    bar.show(display, WINDOW, PLACE)
    picture, _, top, _ = painted[-1]
    column = round(picture.shape[1] * (0.25 if away_has_ball else 0.75))
    assert picture[STARTS - top - 1, column, 3] > 128
    assert picture[STARTS - top + 1 :, column, 3].max() < 16
    # Not the row right at the edge, which may be on either side.
    over = picture[STARTS - top + 1 :, :, 3] > 16
    seen = np.flatnonzero(over.any(axis=0)) / picture.shape[1]
    assert seen.min() > 0.4
    assert seen.max() < 0.6


@pytest.mark.parametrize("edge", [ABOVE, UNDER])
@pytest.mark.parametrize("style", NETWORKS)
def test_tells_the_room_it_needs_beside_the_picture(bar, style, edge):
    kick = dataclasses.replace(SCORE, away_has_ball=True, play=Play.EXTRA_POINT)
    # Asked before it is there.
    bar.change(style, "helmet", 1.0)
    needs = bar.needs(WINDOW, PLACE, edge)
    bar.move_to(edge)
    bar.show(kick, WINDOW, PLACE)
    shown = area(bar)
    assert (needs.left, needs.width) == (shown.left, shown.width)
    apart = BARS[style].apart
    if edge == ABOVE:
        assert needs.top == shown.top
        assert needs.top + needs.height == STARTS - apart
    else:
        assert needs.top == ENDS + apart
        assert needs.top + needs.height == shown.top + shown.height


def test_middle_is_inside_the_bar(bar):
    bar.show(SCORE, WINDOW, PLACE)
    shown = area(bar)
    x = WINDOW.left + 100 + bar.middle[0] * 1.25
    y = WINDOW.top + 100 + bar.middle[1] * 1.25
    assert shown.left < x < shown.left + shown.width
    assert shown.top < y < shown.top + shown.height


def test_goes_from_place_to_place_without_drawing_again(bar, painted, monkeypatch):
    drawn = []

    def draw(*call):
        drawn.append(call)
        return draw_layers(*call)

    monkeypatch.setattr(bar_overlay, "draw_layers", draw)
    bar.change("nbc", "helmet", 1)
    for edge in (ON, ON, UNDER, UNDER, ABOVE, ON):
        bar.move_to(edge)
        bar.show(SCORE, WINDOW, PLACE)
    assert len(drawn) == 1
    # Painted only where it was not yet, and always the same.
    (on, _, on_top, _), (under, _, under_top, _) = painted[:2]
    (above, _, above_top, _), back = painted[2:]
    assert above_top < on_top < under_top
    assert np.array_equal(on, under)
    assert np.array_equal(on, above)
    assert np.array_equal(on, back[0])
    assert back[1:] == painted[0][1:]


def test_a_new_place_does_not_end_the_change_of_the_down(bar, frames):
    bar.change("nbc", "helmet", 1)
    frames.show(FIRST, 0)
    frames.show(SECOND, 0)
    bar.move_to(UNDER)
    assert is_like(frames.show(SECOND, 0.2), changing("nbc", FIRST, SECOND, 0.2))


def test_fox_has_its_field_only_beside_the_picture(bar, painted):
    bar.change("fox", "helmet", 1)
    width = round(BARS["fox"].width * PLACE.scale)
    plain = np.asarray(draw_bar(BARS["fox"], SCORE, width))
    for edge in (ON, UNDER, ABOVE, ON):
        bar.move_to(edge)
        for _ in range(2):
            bar.show(SCORE, WINDOW, PLACE)
    # Once at each place.
    on, under, above, back = (picture for picture, *_ in painted)
    assert np.array_equal(on, plain)
    assert np.array_equal(back, plain)
    for laid in (under, above):
        assert (laid[..., 3] == 255).all()
        assert np.array_equal(laid, lay_on_ground(BARS["fox"], plain))


@pytest.mark.parametrize("edge", [ABOVE, UNDER])
def test_fox_keeps_its_field_with_every_new_down(bar, frames, edge):
    bar.change("fox", "helmet", 1, edge)
    flagged = dataclasses.replace(FIRST, flag=True)
    two_point = dataclasses.replace(FIRST, down=None, to_go=None, play=Play.TWO_POINT)
    start = 0.0
    seen = [frames.show(FIRST, 0)]
    for after in (SECOND, flagged, two_point, FIRST):
        for at in (0, 0.1, 0.3, 0.6, 1.5):
            seen.append(frames.show(after, start + at))
        start += 2
    assert all((picture[..., 3] == 255).all() for picture in seen)
    field = lay_on_ground(BARS["fox"], np.zeros_like(seen[0]))
    assert all((picture[0, 0] == field[0, 0]).all() for picture in seen)
    # The box still changes as it does on the picture.
    wanted = lay_on_ground(BARS["fox"], changing("fox", FIRST, SECOND, 0.1))
    assert is_like(seen[2], wanted)


@pytest.mark.parametrize("style", [style for style in NETWORKS if style != "fox"])
def test_no_other_style_changes_beside_the_picture(bar, painted, style):
    bar.change(style, "helmet", 1)
    for edge in PLACES:
        bar.move_to(edge)
        bar.show(SCORE, WINDOW, PLACE)
    assert len(painted) == 3
    assert all(np.array_equal(each[0], painted[0][0]) for each in painted)


def test_follows_the_window(bar):
    bar.show(SCORE, WINDOW, PLACE)
    before = area(bar)
    bar.show(SCORE, Rect(90, 70, 1300, 800), PLACE)
    after = area(bar)
    assert (after.left - before.left, after.top - before.top) == (40, 30)
    assert (after.width, after.height) == (before.width, before.height)


def test_paints_only_what_changed(bar, painted):
    bar.show(SCORE, WINDOW, PLACE)
    bar.show(SCORE, WINDOW, PLACE)
    assert len(painted) == 1
    bar.show(Display("Denver", 28, "Minnesota", 17), WINDOW, PLACE)
    assert len(painted) == 2
    bar.hide()
    bar.hide()
    bar.show(SCORE, WINDOW, PLACE)
    assert len(painted) == 3


def test_another_opacity_is_painted_without_drawing_again(bar, painted, monkeypatch):
    drawn = []

    def draw(*call):
        drawn.append(call)
        return draw_layers(*call)

    monkeypatch.setattr(bar_overlay, "draw_layers", draw)
    new = Display("Denver", 31, "Minnesota", 14)
    for opacity in (1.0, 1.0, 0.98, 0.98, 0.0, 1.0):
        bar.show(new, WINDOW, PLACE, None, opacity)
    assert [call[3] for call in painted] == [1.0, 0.98, 0.0, 1.0]
    assert len({call[1:3] for call in painted}) == 1
    assert len(drawn) == 1
    # Solid unless something else is asked for.
    bar.show(new, WINDOW, PLACE)
    assert len(painted) == 4


def test_a_see_through_bar_is_at_the_same_place(bar):
    bar.show(SCORE, WINDOW, PLACE)
    before = area(bar)
    bar.show(SCORE, WINDOW, PLACE, None, 0.5)
    assert area(bar) == before
    assert bar.sheet.last[3] == 0.5


def test_tries_again_after_a_failure(bar, painted, monkeypatch):
    bar.show(SCORE, WINDOW, PLACE)
    assert len(painted) == 1

    def fail(*_):
        raise OSError

    # A drawing that failed must not leave the old score standing.
    new = Display("Denver", 35, "Minnesota", 14)
    with monkeypatch.context() as broken:
        broken.setattr(bar_overlay, "draw_layers", fail)
        for _ in range(2):
            with pytest.raises(OSError):
                bar.show(new, WINDOW, PLACE)
    bar.show(new, WINDOW, PLACE)
    assert len(painted) == 2
    assert np.array_equal(painted[-1][0], drawn("cbs", new))


def test_hides(bar):
    bar.show(SCORE, WINDOW, PLACE)
    assert bar.visible
    bar.hide()
    assert not bar.visible
    assert bar.sheet.last is None


@pytest.mark.parametrize(("size", "width"), [(0.25, 88.625), (1.0, 354.5), (3.0, 616)])
def test_size_never_outgrows_the_game(size, width):
    bar = BarOverlay("cbs", "helmet", size, sheet=Drawing())
    try:
        assert bar.width == width
        bar.show(SCORE, WINDOW, Picture(0, 0, 2))
        shown = area(bar)
        assert shown.width == round(width * 2)
        assert shown.top + shown.height == WINDOW.top + round(bar.bar.bottom * 2)
    finally:
        bar.close()


@pytest.mark.parametrize("beyond", [-1, 0, 1])
def test_never_gets_too_small_to_draw(bar, beyond):
    scale = (LEAST_WIDTH + beyond) / bar.width
    bar.show(SCORE, WINDOW, Picture(100, 100, scale))
    assert area(bar).width == max(LEAST_WIDTH + beyond, LEAST_WIDTH)


@pytest.mark.parametrize("style", ["espn", "world"])
@pytest.mark.parametrize("edge", PLACES)
def test_a_tab_above_the_bar_leaves_the_bar_where_it_is(bar, style, edge):
    kick = dataclasses.replace(SCORE, away_has_ball=True, play=Play.EXTRA_POINT)
    bar.change(style, "helmet", 1.0, edge)
    bar.show(kick, WINDOW, PLACE)
    before = area(bar)
    bar.show(dataclasses.replace(kick, play=Play.TWO_POINT), WINDOW, PLACE)
    after = area(bar)
    # Higher by the tab, which is all above the bar: its other edges stay.
    assert after.height > before.height
    assert after.top + after.height == before.top + before.height
    assert (after.left, after.width) == (before.left, before.width)


@pytest.mark.parametrize("beyond", [-1, 0, 1])
def test_is_cut_off_only_where_it_goes_too_far(bar, beyond):
    plain = Picture(100, 100, 1)
    bar.show(SCORE, WINDOW, plain)
    whole = area(bar)
    end = whole.left + whole.width - WINDOW.left - 100
    bar.show(SCORE, WINDOW, plain, end + beyond)
    cut = area(bar)
    assert cut.width == whole.width + min(beyond, 0)
    assert (cut.left, cut.top, cut.height) == (whole.left, whole.top, whole.height)


def test_loses_its_end_and_gets_it_back(bar, painted):
    bar.change("cbs", "helmet", 1)
    bar.show(SCORE, WINDOW, PLACE)
    for _ in range(2):
        bar.show(SCORE, WINDOW, PLACE, 375)
    bar.show(SCORE, WINDOW, PLACE)
    # Painted again only when the end goes and when it is back.
    (whole, *place), (cut, *cut_place), (back, *_) = painted
    assert cut_place == place
    assert place[0] + cut.shape[1] == WINDOW.left + 100 + round(375 * 1.25)
    assert np.array_equal(cut, whole[:, : cut.shape[1]])
    assert np.array_equal(back, whole)


@pytest.mark.parametrize(
    ("style", "play", "edge", "cut_at"),
    [
        *(
            (style, Play.NORMAL, edge, None)
            for style in ("fox", "nbc")
            for edge in PLACES
        ),
        # On ESPN and the World League, a two-point play has a tab above the bar.
        *(
            (style, Play.TWO_POINT, edge, None)
            for style in ("espn", "world")
            for edge in PLACES
        ),
        ("fox", Play.NORMAL, ON, 375),
        ("espn", Play.TWO_POINT, ABOVE, 375),
        ("espn", Play.TWO_POINT, UNDER, 375),
    ],
)
def test_tells_the_rectangle_it_takes(bar, style, play, edge, cut_at):
    display = dataclasses.replace(SCORE, away_has_ball=True, play=play)
    how = display, WINDOW, PLACE, cut_at
    bar.change(style, "helmet", 0.9, edge)
    told = bar.area(*how)
    bar.show(*how)
    assert area(bar) == told
    # Asked again, nothing changes.
    assert bar.area(*how) == told


GAME_WINDOW, OTHER_WINDOW, DESKTOP = 7, 8, 9


@pytest.fixture
def is_covered(bar, monkeypatch):
    """Tell whether another window at this place, in front of all, hides the score."""
    covers = []

    def find(point):
        def has(rect) -> bool:
            return (
                rect.left <= point.x < rect.left + rect.width
                and rect.top <= point.y < rect.top + rect.height
            )

        if has(covers[-1]):
            return OTHER_WINDOW
        return GAME_WINDOW if has(WINDOW) else DESKTOP

    def go_through(look, _):
        for handle in (OTHER_WINDOW, GAME_WINDOW, DESKTOP):
            if not look(handle, 0):
                break

    monkeypatch.setattr(windows, "get_rect", lambda _: WINDOW)
    monkeypatch.setattr(windows.user32, "WindowFromPoint", find)
    monkeypatch.setattr(windows.user32, "GetAncestor", lambda handle, _: handle)
    monkeypatch.setattr(windows.user32, "EnumWindows", go_through)

    def ask(display, cover: Rect) -> bool:
        covers.append(cover)
        body = bar.body_area(display, WINDOW, PLACE)
        if bar.edge == ON:
            return not windows.is_clear(GAME_WINDOW, body, WINDOW)
        return not windows.is_free(GAME_WINDOW, body)

    return ask


# Its plate is 962 x 140 pixels. The main bar goes from row 33 to row 104.
@pytest.mark.parametrize("edge", PLACES)
def test_only_the_main_bar_of_nbc_must_not_be_covered(bar, is_covered, edge):
    display = dataclasses.replace(SCORE, down=1, to_go=10, away_has_ball=True)
    bar.change("nbc", "helmet", 1, edge)
    whole = bar.area(display, WINDOW, PLACE)
    left, width, right = whole.left, whole.width, whole.left + whole.width
    high = whole.height / 140
    upper, lower = whole.top + round(33 * high), whole.top + round(104 * high)
    # The top of the circle, which is all there is up there, and its bottom together
    # with the piece that has the down.
    assert not is_covered(display, Rect(left, whole.top, width, upper - whole.top - 1))
    bottom = whole.top + whole.height
    assert not is_covered(display, Rect(left, lower + 1, width, bottom - lower - 1))
    # Each corner of the main bar, and its middle.
    for x in (left, right - 1):
        assert is_covered(display, Rect(x, upper - 2, 1, 5))
        assert is_covered(display, Rect(x, lower - 3, 1, 5))
    middle = (upper + lower) // 2
    assert is_covered(display, Rect(left + width // 2 - 1, middle - 2, 3, 5))
    assert not is_covered(display, Rect(left + width // 4, upper, 5, lower - upper))


@pytest.mark.parametrize("edge", PLACES)
def test_the_whole_rectangle_of_the_others_must_not_be_covered(bar, edge):
    display = dataclasses.replace(SCORE, down=1, to_go=10, away_has_ball=True)
    bar.change("prime", "helmet", 1, edge)
    how = display, WINDOW, PLACE, 375 if edge == ON else None
    assert bar.body_area(*how) == bar.area(*how)


@pytest.mark.parametrize("style", ["espn", "world"])
@pytest.mark.parametrize("edge", PLACES)
def test_a_tab_may_be_covered_only_above_the_picture(bar, is_covered, style, edge):
    # There it can lie on the taskbar or on another screen.
    kick = dataclasses.replace(SCORE, away_has_ball=True, play=Play.EXTRA_POINT)
    two_point = dataclasses.replace(kick, play=Play.TWO_POINT)
    bar.change(style, "helmet", 1, edge)
    plain = bar.area(kick, WINDOW, PLACE)
    whole = bar.area(two_point, WINDOW, PLACE)
    tab = plain.top - whole.top
    assert tab > 5
    is_above = edge == ABOVE
    cover = Rect(whole.left, whole.top, whole.width, tab)
    assert is_covered(two_point, cover) is not is_above
    assert bar.body_area(two_point, WINDOW, PLACE) == (plain if is_above else whole)
    # The bar itself always counts.
    assert is_covered(two_point, Rect(plain.left, plain.top + plain.height - 1, 1, 1))


def test_changes_to_another_bar_and_size(bar):
    bar.show(SCORE, WINDOW, PLACE)
    bar.change("fox", "helmet", 0.5)
    bar.show(SCORE, WINDOW, PLACE)
    assert area(bar).width == round(BARS["fox"].width * 0.5 * 1.25)
    bar.change("cbs", "helmet", 1)
    bar.show(SCORE, WINDOW, PLACE)
    assert area(bar).width == round(BARS["cbs"].width * 1.25)


FIRST = dataclasses.replace(SCORE, down=1, to_go=10, away_has_ball=True, play_clock=30)
SECOND = dataclasses.replace(FIRST, down=2, to_go=7)


class AtOnce:
    """A worker that does everything right away."""

    def submit(self, do, *how) -> Future:
        done = Future()
        done.set_result(do(*how))
        return done


class Fails:
    """A worker that cannot draw anything."""

    def submit(self, *_) -> Future:
        failed = Future()
        failed.set_exception(OSError())
        return failed


class Later:
    """A worker that only starts when a test tells it to."""

    def __init__(self) -> None:
        self.waiting = []

    def submit(self, do, *how) -> Future:
        done = Future()
        self.waiting.append((done, do, how))
        return done

    def work(self) -> None:
        for done, do, how in self.waiting:
            if done.set_running_or_notify_cancel():
                done.set_result(do(*how))
        self.waiting.clear()


class Frames:
    """What is painted, at times that only a test changes."""

    def __init__(self, bar: BarOverlay) -> None:
        self.bar, self.now = bar, 1000.0

    @property
    def painted(self) -> list[np.ndarray]:
        return [picture for picture, *_ in drawing_of(self.bar).draws]

    @property
    def opacities(self) -> list[float]:
        return [opacity for *_, opacity in drawing_of(self.bar).draws]

    def show(self, display, at=None, place=PLACE, **how) -> np.ndarray:
        """Return what is on the screen this long after the start."""
        if at is not None:
            self.now = 1000.0 + at
        self.bar.show(display, WINDOW, place, **how)
        return drawing_of(self.bar).picture


@pytest.fixture
def frames(bar, monkeypatch) -> Frames:
    frames = Frames(bar)
    monkeypatch.setattr(bar, "worker", AtOnce())
    monkeypatch.setattr(
        bar_overlay, "time", SimpleNamespace(monotonic=lambda: frames.now)
    )
    return frames


def drawn(style, display, place=PLACE) -> np.ndarray:
    """Return a bar as it is without a change."""
    bar = BARS[style]
    return np.asarray(draw_bar(bar, display, round(bar.width * place.scale)))


def find_change(style, before, after) -> Change:
    change = pick(BARS[style], before, after)
    assert change is not None
    return change


def changing(style, before, after, at) -> np.ndarray:
    """Return a bar this long after it started to change."""
    bar = BARS[style]
    width = round(bar.width * PLACE.scale)
    old, new = (draw_layers(bar, each, width) for each in (before, after))
    scene = Scene(bar, width, "helmet", before, after, old, new, new.whole)
    return find_change(style, before, after).paint(scene, at)


def is_like(one: np.ndarray, other: np.ndarray) -> bool:
    return one.shape == other.shape and np.abs(one.astype(int) - other).max() <= 1


THIRD = dataclasses.replace(FIRST, down=3, to_go=5)
ALONE = dataclasses.replace(THIRD, down_alone=True)
FLAGGED = dataclasses.replace(FIRST, flag=True)
TWO_POINT = dataclasses.replace(FIRST, down=None, to_go=None, play=Play.TWO_POINT)
KICKOFF = dataclasses.replace(TWO_POINT, play=Play.KICKOFF)
# The ball of the other team: on some networks, the box moves to its side as well.
TURNED = dataclasses.replace(FIRST, away_has_ball=False)
CHANGING = [
    (style, after)
    for style in NETWORKS
    for after in (SECOND, TURNED)
    if pick(BARS[style], FIRST, after) is not None
]


@pytest.mark.parametrize(("style", "after"), CHANGING)
def test_a_new_down_runs_its_networks_change(bar, frames, style, after):
    bar.change(style, "helmet", 1)
    change = find_change(style, FIRST, after)
    assert np.array_equal(frames.show(FIRST, 0), drawn(style, FIRST))
    # Right after the moment that the old text is gone, as times are not that exact.
    gone = change.gone + 0.001
    for at in (0, change.gone / 2, gone, change.readable, change.lasts - 0.001):
        shown = frames.show(after, at)
        assert is_like(shown, changing(style, FIRST, after, at))
    for at in (change.lasts + 0.001, 5):
        assert np.array_equal(frames.show(after, at), drawn(style, after))


def test_espn_goes_from_its_logo_to_a_down(bar, frames):
    bar.change("espn", "helmet", 1)
    change = find_change("espn", KICKOFF, SECOND)
    assert np.array_equal(frames.show(KICKOFF, 0), drawn("espn", KICKOFF))
    frames.show(SECOND, 0)
    ticked, third, turned = (
        dataclasses.replace(each, play_clock=29)
        for each in (SECOND, THIRD, dataclasses.replace(SECOND, away_has_ball=False))
    )
    # A clock goes on, and another text comes while the logo is still there.
    for display, at in ((ticked, 0.1), (third, change.gone - 0.05)):
        shown = frames.show(display, at)
        assert is_like(shown, changing("espn", KICKOFF, display, at))
    # The ball goes over only after it, and then as for any new down.
    late = change.lasts - 0.001
    assert is_like(frames.show(turned, late), changing("espn", KICKOFF, third, late))
    start = change.lasts + 0.001
    for at in (0, 0.3):
        shown = frames.show(turned, start + at)
        assert is_like(shown, changing("espn", third, turned, at))
    assert np.array_equal(frames.show(turned, 5), drawn("espn", turned))


def test_the_newest_text_comes_while_the_old_one_is_there(bar, frames):
    bar.change("world", "helmet", 1)
    change = find_change("world", FIRST, SECOND)
    frames.show(FIRST, 0)
    frames.show(SECOND, 0)
    # Only what comes next is another.
    for at in (change.gone - 0.05, change.gone + 0.05, change.readable):
        assert is_like(frames.show(THIRD, at), changing("world", FIRST, THIRD, at))
    end = frames.show(THIRD, change.lasts + 0.001)
    assert np.array_equal(end, drawn("world", THIRD))


@pytest.mark.parametrize("beyond", [0.001, 0.1])
def test_a_text_after_that_waits_for_the_end(bar, frames, beyond):
    bar.change("world", "helmet", 1)
    change = find_change("world", FIRST, SECOND)
    frames.show(FIRST, 0)
    frames.show(SECOND, 0)
    at = change.gone + beyond
    fourth = dataclasses.replace(SECOND, down=4)
    # Two of them: it goes straight to the newest.
    assert is_like(frames.show(THIRD, at), changing("world", FIRST, SECOND, at))
    late = change.lasts - 0.01
    assert is_like(frames.show(fourth, late), changing("world", FIRST, SECOND, late))
    start = change.lasts + 0.01
    assert is_like(frames.show(fourth, start), drawn("world", SECOND))
    shown = frames.show(fourth, start + change.gone)
    assert is_like(shown, changing("world", SECOND, fourth, change.gone))
    end = frames.show(fourth, start + change.lasts + 0.001)
    assert np.array_equal(end, drawn("world", fourth))


def test_a_text_that_waits_is_drawn_before_the_end(bar, frames, monkeypatch):
    bar.change("world", "helmet", 1)
    bar.worker = worker = Later()
    change = find_change("world", FIRST, SECOND)
    frames.show(FIRST, 0)
    frames.show(SECOND, 0)
    frames.show(THIRD, change.gone + 0.01)
    assert len(worker.waiting) == 1
    # It is drawn only once.
    frames.show(THIRD, change.gone + 0.02)
    assert len(worker.waiting) == 1
    worker.work()
    # So nothing has to wait for a drawing at the end.
    wanted = changing("world", SECOND, THIRD, change.gone)
    with monkeypatch.context() as patch:
        patch.setattr(bar_overlay, "draw_layers", None)
        frames.show(THIRD, change.lasts)
        shown = frames.show(THIRD, change.lasts + change.gone)
    assert is_like(shown, wanted)
    assert not worker.waiting


def test_a_text_that_waits_with_an_older_clock_is_drawn_again(bar, frames):
    bar.change("world", "helmet", 1)
    bar.worker = worker = Later()
    change = find_change("world", FIRST, SECOND)
    frames.show(FIRST, 0)
    frames.show(SECOND, 0)
    frames.show(THIRD, change.gone + 0.01)
    # A clock goes on while the text is being drawn, and once more at the very end.
    ticked, last = (dataclasses.replace(THIRD, play_clock=now) for now in (29, 28))
    frames.show(ticked, change.gone + 0.02)
    worker.work()
    frames.show(ticked, change.gone + 0.03)
    worker.work()
    frames.show(last, change.lasts)
    shown = frames.show(last, change.lasts + change.gone)
    second = dataclasses.replace(SECOND, play_clock=28)
    assert is_like(shown, changing("world", second, last, change.gone))
    worker.work()
    assert np.array_equal(frames.show(last, 5), drawn("world", last))


def test_a_text_that_is_drawn_too_late_waits_for_the_end(bar, frames):
    bar.change("world", "helmet", 1)
    bar.worker = worker = Later()
    change = find_change("world", FIRST, SECOND)
    frames.show(FIRST, 0)
    frames.show(SECOND, 0)
    frames.show(THIRD, change.gone - 0.01)
    worker.work()
    # The old text is gone meanwhile.
    for at in (change.gone, change.gone + 0.1, change.lasts - 0.001):
        assert is_like(frames.show(THIRD, at), changing("world", FIRST, SECOND, at))
        worker.work()
    frames.show(THIRD, change.lasts)
    shown = frames.show(THIRD, change.lasts + change.gone)
    assert is_like(shown, changing("world", SECOND, THIRD, change.gone))


def test_a_text_that_is_not_wanted_any_more_never_comes(bar, frames):
    bar.change("world", "helmet", 1)
    bar.worker = worker = Later()
    change = find_change("world", FIRST, SECOND)
    frames.show(FIRST, 0)
    frames.show(SECOND, 0)
    frames.show(THIRD, 0.1)
    frames.show(SECOND, 0.12)
    worker.work()
    for at in (0.14, change.gone + 0.1, change.lasts - 0.001):
        assert is_like(frames.show(SECOND, at), changing("world", FIRST, SECOND, at))
        worker.work()
    # Nor does another change follow.
    assert np.array_equal(frames.show(SECOND, change.lasts), drawn("world", SECOND))


def test_the_clocks_go_on_while_a_text_waits(bar, frames):
    bar.change("world", "helmet", 1)
    frames.show(FIRST, 0)
    frames.show(SECOND, 0)
    waits, ticked = (dataclasses.replace(each, play_clock=9) for each in (THIRD, FIRST))
    now = dataclasses.replace(SECOND, play_clock=9)
    assert is_like(frames.show(waits, 0.4), changing("world", ticked, now, 0.4))


def test_another_kind_of_change_waits_too(bar, frames):
    bar.change("prime", "helmet", 1)
    change = find_change("prime", FIRST, ALONE)
    frames.show(FIRST, 0)
    frames.show(ALONE, 0)
    for at in (0.05, change.gone, change.lasts - 0.001):
        assert is_like(frames.show(THIRD, at), changing("prime", FIRST, ALONE, at))
    frames.show(THIRD, change.lasts + 0.001)
    assert np.array_equal(frames.show(THIRD, 5), drawn("prime", THIRD))


def yellows(picture: np.ndarray) -> int:
    """Return how many pixels have the yellow of a penalty."""
    differs = np.abs(picture[..., :3].astype(int) - FLAG_YELLOW).max(axis=2)
    return int((differs < 9).sum())


@pytest.mark.parametrize("style", NETWORKS)
def test_a_penalty_is_there_at_once(bar, frames, style):
    bar.change(style, "helmet", 1)
    frames.show(FIRST, 0)
    assert np.array_equal(frames.show(FLAGGED, 0.1), drawn(style, FLAGGED))
    # Also in the middle of another change.
    frames.show(FIRST, 1)
    frames.show(FIRST, 5)
    for at in (0.1, 0.45):
        frames.show(SECOND, 5)
        frames.show(SECOND, 5 + at)
        shown = frames.show(FLAGGED, 5 + at + 0.01)
        assert np.array_equal(shown, drawn(style, FLAGGED))
        bar.hide()
        frames.show(FIRST, 5)
    # Its own box goes with its text.
    bar.hide()
    assert yellows(frames.show(FLAGGED, 0)) > 50
    change = pick(BARS[style], FLAGGED, SECOND)
    frames.show(SECOND, 0)
    assert not yellows(frames.show(SECOND, change.gone + 0.001 if change else 0))
    assert np.array_equal(frames.show(SECOND, 5), drawn(style, SECOND))


def test_nothing_is_painted_once_the_box_is_done(bar, frames):
    bar.change("world", "helmet", 1)
    frames.show(FIRST, 0)
    frames.show(SECOND, 0)
    frames.show(SECOND, 2)
    count = len(frames.painted)
    frames.show(SECOND, 3)
    assert len(frames.painted) == count


def test_only_the_box_changes_so(frames):
    frames.show(FIRST, 0)
    later = dataclasses.replace(FIRST, seconds_left=100, play_clock=29, away_points=31)
    assert np.array_equal(frames.show(later, 0), drawn("cbs", later))


@pytest.mark.parametrize(("style", "after"), CHANGING)
def test_a_clock_goes_on_without_a_stop(bar, frames, monkeypatch, style, after):
    bar.change(style, "helmet", 1)
    worker, drawings = Later(), []

    def draw(*how):
        drawings.append(how)
        return draw_layers(*how)

    monkeypatch.setattr(bar, "worker", worker)
    frames.show(FIRST, 0)
    frames.show(after, 0)
    monkeypatch.setattr(bar_overlay, "draw_layers", draw)
    ticked, before = (
        dataclasses.replace(each, play_clock=29, seconds_left=100)
        for each in (after, FIRST)
    )
    # The animation goes on, with the clock as it was.
    for at in (0.1, 0.115, 0.13):
        bar.area(ticked, WINDOW, PLACE)
        bar.body_area(ticked, WINDOW, PLACE)
        assert is_like(frames.show(ticked, at), changing(style, FIRST, after, at))
    assert not drawings
    # Asked for only once.
    assert len(worker.waiting) == 1
    worker.work()
    assert is_like(frames.show(ticked, 0.145), changing(style, before, ticked, 0.145))
    assert not worker.waiting
    frames.show(ticked, 5)
    assert np.array_equal(frames.show(ticked, 5), drawn(style, ticked))
    # Without a change it is drawn right away.
    again = dataclasses.replace(ticked, play_clock=28)
    assert np.array_equal(frames.show(again, 5), drawn(style, again))
    assert not worker.waiting


def test_a_record_that_comes_during_a_change_is_just_there(bar, frames):
    change = find_change("cbs", FIRST, SECOND)
    frames.show(FIRST, 0)
    frames.show(SECOND, 0)
    records = {"away_record": "8-5", "home_record": "10-3-1"}
    before, after = (dataclasses.replace(each, **records) for each in (FIRST, SECOND))
    # In the next picture, and the change goes on from where it is.
    for at in (change.gone / 2, change.readable):
        shown = frames.show(after, at)
        assert is_like(shown, changing("cbs", before, after, at))
        assert not is_like(shown, changing("cbs", FIRST, SECOND, at))
    frames.show(after, change.lasts + 0.001)
    assert not bar.is_changing
    assert np.array_equal(frames.show(after, 5), drawn("cbs", after))


def test_a_clock_that_is_still_being_drawn_at_the_end_is_there(bar, frames):
    bar.change("world", "helmet", 1)
    bar.worker = Later()
    frames.show(FIRST, 0)
    frames.show(SECOND, 0)
    ticked = dataclasses.replace(SECOND, play_clock=29)
    frames.show(ticked, 0.59)
    assert np.array_equal(frames.show(ticked, 0.7), drawn("world", ticked))


def test_a_clock_at_the_very_end_is_drawn_only_once(bar, frames):
    bar.change("world", "helmet", 1)
    bar.worker = worker = Later()
    change = find_change("world", FIRST, SECOND)
    frames.show(FIRST, 0)
    frames.show(SECOND, 0)
    ticked = dataclasses.replace(SECOND, play_clock=29)
    assert np.array_equal(frames.show(ticked, change.lasts), drawn("world", ticked))
    assert not worker.waiting


def test_a_waiting_text_that_cannot_be_drawn_is_told_and_tried_again(
    bar, frames, monkeypatch
):
    bar.change("world", "helmet", 1)
    change = find_change("world", FIRST, SECOND)
    frames.show(FIRST, 0)
    frames.show(SECOND, 0)
    monkeypatch.setattr(bar, "worker", Fails())
    frames.show(THIRD, change.gone + 0.01)
    with pytest.raises(OSError):
        frames.show(THIRD, change.lasts)
    monkeypatch.setattr(bar, "worker", AtOnce())
    frames.show(THIRD, change.lasts + 0.01)
    assert np.array_equal(frames.show(THIRD, 5), drawn("world", THIRD))


# Which clocks are in the part of the old bar that still shows.
@pytest.mark.parametrize(
    ("style", "clock", "bars_drawn"),
    [
        ("fox", "seconds_left", 1),
        ("fox", "play_clock", 2),
        ("nbc", "seconds_left", 1),
        ("nbc", "play_clock", 1),
        ("nbc", "away_points", 2),
        ("netflix", "seconds_left", 2),
        ("espn", "seconds_left", 1),
    ],
)
def test_the_old_bar_is_drawn_again_only_if_it_shows(
    bar, frames, monkeypatch, style, clock, bars_drawn
):
    bar.change(style, "helmet", 1)
    frames.show(FIRST, 0)
    frames.show(TURNED, 0)
    count = []

    def draw(*how):
        count.append(how)
        return draw_layers(*how)

    monkeypatch.setattr(bar_overlay, "draw_layers", draw)
    ticked = dataclasses.replace(TURNED, **{clock: 9})
    frames.show(ticked, 0.1)
    assert len(count) == bars_drawn
    before = dataclasses.replace(FIRST, **{clock: 9})
    shown = frames.show(ticked, 0.12)
    assert is_like(shown, changing(style, before, ticked, 0.12))


@pytest.mark.parametrize("after", [SECOND, TURNED, KICKOFF])
@pytest.mark.parametrize("style", ["fox", "nbc", "world", "prime", "espn", "netflix"])
def test_no_letter_is_drawn_once_a_change_runs(bar, frames, monkeypatch, style, after):
    """It would make a step late. Only CBS moves its letters one by one."""
    bar.change(style, "helmet", 1)
    frames.show(FIRST, 0)
    frames.show(after, 0)
    monkeypatch.setattr(bars, "_font", None)
    for step in range(30):
        frames.show(after, step / 20)


def test_a_drawing_that_fails_behind_a_change_is_told_and_tried_again(
    bar, frames, monkeypatch
):
    bar.change("world", "helmet", 1)
    frames.show(FIRST, 0)
    frames.show(SECOND, 0)
    ticked = dataclasses.replace(SECOND, play_clock=29)
    monkeypatch.setattr(bar, "worker", Fails())
    with pytest.raises(OSError):
        for at in (0.1, 0.115):
            frames.show(ticked, at)
    monkeypatch.setattr(bar, "worker", AtOnce())
    before = dataclasses.replace(FIRST, play_clock=29)
    assert is_like(frames.show(ticked, 0.13), changing("world", before, ticked, 0.13))


def test_draws_in_the_background_for_real(bar, frames, monkeypatch):
    bar.change("world", "helmet", 1)
    with ThreadPoolExecutor(max_workers=1) as worker:
        monkeypatch.setattr(bar, "worker", worker)
        frames.show(FIRST, 0)
        frames.show(SECOND, 0)
        ticked = dataclasses.replace(SECOND, play_clock=29)
        frames.show(ticked, 0.1)
        worker.submit(int).result(timeout=10)  # once all before it is done
        before = dataclasses.replace(FIRST, play_clock=29)
        shown = frames.show(ticked, 0.2)
    assert is_like(shown, changing("world", before, ticked, 0.2))


# The ball of nobody, on two downs.
LOOSE, LOOSE_THIRD = (
    dataclasses.replace(each, away_has_ball=None) for each in (SECOND, THIRD)
)
ALL = [
    *(FIRST, SECOND, TURNED, FLAGGED, ALONE, THIRD, KICKOFF, FIRST, TWO_POINT, SECOND),
    # Every other way for the ball to go.
    *(KICKOFF, TURNED, FIRST, LOOSE, SECOND, LOOSE_THIRD, LOOSE, TURNED, SECOND),
]


@pytest.mark.parametrize("width", [LEAST_WIDTH, LEAST_WIDTH + 1])
@pytest.mark.parametrize("style", BARS)
def test_runs_at_every_size(bar, frames, style, width):
    bar.change(style, "helmet", 1)
    place = Picture(100, 100, width / bar.width)
    for number, display in enumerate(ALL):
        for step in range(15):
            shown = frames.show(display, 2 * number + step / 10, place)
            assert shown.shape[1] == width
    assert np.array_equal(frames.painted[-1], drawn(style, ALL[-1], place))


@pytest.mark.parametrize(("style", "after"), [("fox", TURNED), ("espn", TWO_POINT)])
def test_stays_cut_off_and_see_through_during_a_change(bar, frames, style, after):
    bar.change(style, "helmet", 1)
    how = {"cut_at": 375, "opacity": 0.6}
    whole = frames.show(FIRST, 0)
    cut = frames.show(FIRST, 0, **how).shape[1]
    assert cut < whole.shape[1]
    for step in range(15):
        shown = frames.show(after, step / 10, **how)
        assert shown.shape[1] == cut
        assert frames.opacities[-1] == 0.6


@pytest.mark.parametrize(
    ("style", "back_at"),
    [*((style, 0.05) for style in NETWORKS), ("fox", 0.3), ("fox", 0.7)],
)
def test_the_ball_goes_over_and_back(bar, frames, style, back_at):
    bar.change(style, "helmet", 1)
    frames.show(FIRST, 0)
    frames.show(TURNED, 0)
    frames.show(TURNED, back_at)
    for step in range(30):
        frames.show(SECOND, back_at + step / 10)
    assert np.array_equal(frames.painted[-1], drawn(style, SECOND))


def test_the_clock_in_a_box_that_closes_goes_on(bar, frames):
    bar.change("fox", "helmet", 1)
    frames.show(FIRST, 0)
    # Another play clock comes with the ball, and one more a little later.
    turned, later = (
        dataclasses.replace(TURNED, play_clock=number) for number in (40, 39)
    )
    for now, at in ((turned, 0), (later, 0.15)):
        before = dataclasses.replace(FIRST, play_clock=now.play_clock)
        shown = frames.show(now, at)
        assert is_like(shown, changing("fox", before, now, at))


def test_tells_whether_a_change_runs(bar, frames):
    assert not bar.is_changing
    bar.show(FIRST, WINDOW, PLACE)
    assert not bar.is_changing
    bar.show(SECOND, WINDOW, PLACE)
    assert bar.is_changing
    lasts = bar._run.change.lasts
    frames.now += lasts - 0.0001
    bar.show(SECOND, WINDOW, PLACE)
    assert bar.is_changing
    # Until its end is drawn.
    frames.now += 0.0002
    assert bar.is_changing
    bar.show(SECOND, WINDOW, PLACE)
    assert not bar.is_changing
    # One that is hidden has none.
    bar.show(FIRST, WINDOW, PLACE)
    assert bar.is_changing
    bar.hide()
    assert not bar.is_changing


def test_a_down_that_comes_while_it_is_hidden_is_just_there(bar, frames):
    frames.show(FIRST, 0)
    bar.hide()
    assert np.array_equal(frames.show(SECOND, 0), drawn("cbs", SECOND))
    # Nor does a change go on that was under way.
    frames.show(FIRST, 0)
    bar.hide()
    assert np.array_equal(frames.show(FIRST, 0.01), drawn("cbs", FIRST))


def test_another_size_or_style_has_the_new_down_at_once(bar, frames):
    larger = Picture(100, 100, 1.5)
    bar.change("world", "helmet", 1)
    frames.show(FIRST, 0)
    assert np.array_equal(
        frames.show(SECOND, 0, larger), drawn("world", SECOND, larger)
    )
    # Also in the middle of a change.
    frames.show(FIRST, 0, larger)
    assert np.array_equal(frames.show(FIRST, 0.1), drawn("world", FIRST))
    frames.show(SECOND, 0.1)
    bar.change("espn", "helmet", 1)
    assert np.array_equal(frames.show(FIRST, 0.2), drawn("espn", FIRST))


@pytest.mark.parametrize("style", ["espn", "world"])
def test_a_tab_above_the_bar_never_moves_the_bar_during_a_change(bar, frames, style):
    bar.change(style, "helmet", 1)
    frames.show(FIRST, 0)
    before = area(bar)
    high = len(drawn(style, TWO_POINT))
    for at in (0, 0.1, 0.3, 1):
        # The tab itself is there at once.
        assert len(frames.show(TWO_POINT, at)) == high > before.height
        after = area(bar)
        assert after == bar.area(TWO_POINT, WINDOW, PLACE)
        assert after.top + after.height == before.top + before.height
    for at in (1, 1.1, 5):
        frames.show(FIRST, at)
        assert area(bar) == before


def test_ends_its_worker_for_good():
    # And nothing else: the window is not its own, and has no way to be closed here.
    bar = BarOverlay("cbs", "helmet", sheet=Drawing())
    bar.close()
    assert not bar.visible
    with pytest.raises(RuntimeError):
        bar.worker.submit(int)
