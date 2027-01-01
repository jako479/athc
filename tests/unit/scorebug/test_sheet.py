"""The one see-through window that everything is drawn in, on the real desktop."""

import dataclasses
import subprocess
import sys
from collections.abc import Iterator

import numpy as np
import pytest

from athc.scorebug import sheet as sheets
from athc.scorebug import windows
from athc.scorebug.bar_overlay import BarOverlay
from athc.scorebug.bars import BARS
from athc.scorebug.display import Display, Play
from athc.scorebug.letters import SEMIBOLD, measure
from athc.scorebug.look import BASIC, MOST, STYLES, Look
from athc.scorebug.overlay import Overlay
from athc.scorebug.picture import ABOVE, GAME_WIDTH, UNDER, Picture
from athc.scorebug.sheet import (
    NOTICE,
    ROOM_BESIDE,
    SCORE,
    Sheet,
    find_area,
    find_room_above,
    find_room_under,
)
from athc.scorebug.teams import CITIES
from athc.scorebug.windows import Rect

AREA = Rect(300, 200, 400, 300)
WINDOW = Rect(50, 40, 1300, 800)
# In a video, and in the game's own window, where the picture reaches out of it.
PLACES = [Picture(100, 100, 1.25), Picture(-3, -22, 1.04865, 478.4)]


@pytest.fixture
def fresh(sheet: Sheet) -> Iterator[Sheet]:
    """A sheet of its own, which is not on the screen yet."""
    fresh = Sheet(sheet.root)
    yield fresh
    fresh.close()


@pytest.fixture
def handed(monkeypatch) -> list[Rect | None]:
    """Stand in for Windows: the part that it was handed, each time; None for all."""
    handed = []

    def show(_surface, _handle, changed=None):
        handed.append(changed)
        return True

    monkeypatch.setattr(windows.Surface, "show", show)
    return handed


def solid(width: int, height: int, color=(10, 20, 30), alpha: int = 255) -> np.ndarray:
    """Return a picture of one color, as red, green, blue and alpha."""
    return np.full((height, width, 4), (*color, alpha), np.uint8)


def pixels(sheet: Sheet) -> np.ndarray:
    """Return what the sheet holds: blue, green, red and alpha of each pixel."""
    assert sheet._surface is not None
    return sheet._surface.pixels


def test_it_is_called_athc_scorebug_and_can_be_recorded(fresh):
    assert sheets.TITLE == "ATHC Scorebug"
    assert windows.get_title(fresh.handle) == "ATHC Scorebug"
    style = windows.user32.GetWindowLongW(fresh.handle, windows.GWL_EXSTYLE)
    # OBS leaves a tool window out of its list of windows.
    assert not style & windows.WS_EX_TOOLWINDOW
    # The mouse goes through, it never takes the focus, and it is always on top.
    for mark in (
        windows.WS_EX_TRANSPARENT,
        windows.WS_EX_LAYERED,
        windows.WS_EX_NOACTIVATE,
        windows.WS_EX_TOPMOST,
    ):
        assert style & mark


def test_it_comes_onto_the_screen_when_first_put_and_stays(fresh):
    fresh.root.update()
    assert fresh.area is None
    assert not fresh.root.winfo_viewable()
    fresh.put(AREA)
    fresh.root.update()
    assert fresh.root.winfo_viewable()
    assert windows.get_rect(fresh.handle) == AREA
    assert fresh.area == AREA
    fresh.draw(SCORE, solid(40, 10), 330, 220)
    fresh.paint()
    # With nothing left to show it is painted empty, and stays.
    for layer in (SCORE, NOTICE):
        fresh.draw(layer, None)
    fresh.paint()
    fresh.root.update()
    assert fresh.root.winfo_viewable()
    assert not pixels(fresh).any()
    assert windows.get_rect(fresh.handle) == AREA


def test_it_takes_no_click_and_no_focus(fresh):
    front = windows.user32.GetForegroundWindow()
    fresh.put(AREA)
    fresh.draw(SCORE, solid(400, 300), 300, 200)
    fresh.paint()
    fresh.root.update()
    assert windows.user32.GetForegroundWindow() == front
    assert not windows.is_uncovered(fresh.handle, 500, 350)


def test_only_what_changed_goes_to_windows(fresh, handed):
    fresh.put(AREA)
    handed.clear()
    picture = solid(40, 10)
    fresh.draw(SCORE, picture, 330, 220)
    fresh.paint()
    assert handed == [Rect(30, 20, 40, 10)]
    # Nothing changed.
    fresh.paint()
    fresh.draw(SCORE, picture, 330, 220)
    fresh.paint()
    # An equal picture in a new array is no change either.
    fresh.draw(SCORE, picture.copy(), 330, 220)
    fresh.paint()
    assert handed == [Rect(30, 20, 40, 10)]


def test_a_small_change_in_a_picture_hands_over_only_that_part(fresh, handed):
    fresh.put(AREA)
    picture = solid(40, 10)
    fresh.draw(SCORE, picture, 330, 220)
    fresh.paint()
    handed.clear()
    # As a clock that goes on by a second.
    changed = picture.copy()
    changed[2:5, 31:38] = (200, 200, 200, 255)
    fresh.draw(SCORE, changed, 330, 220)
    fresh.paint()
    assert handed == [Rect(30 + 31, 20 + 2, 7, 3)]
    assert tuple(pixels(fresh)[22, 61]) == (200, 200, 200, 255)
    assert tuple(pixels(fresh)[21, 61]) == (30, 20, 10, 255)


def test_colors_are_handed_over_as_windows_wants_them(fresh):
    fresh.put(AREA)
    # Red, green, blue and alpha go in: blue, green, red times alpha, and alpha, are
    # kept.
    fresh.draw(SCORE, solid(4, 4, (255, 100, 0), 128), 300, 200)
    fresh.paint()
    assert tuple(pixels(fresh)[0, 0]) == (0, 100 * 128 // 255, 128, 128)
    assert tuple(pixels(fresh)[4, 4]) == (0, 0, 0, 0)


def test_a_layer_that_goes_leaves_nothing_behind(fresh, handed):
    fresh.put(AREA)
    fresh.draw(SCORE, solid(40, 10), 330, 220)
    fresh.paint()
    assert pixels(fresh)[20:30, 30:70, 3].min() == 255
    handed.clear()
    fresh.draw(SCORE, None)
    fresh.paint()
    assert handed == [Rect(30, 20, 40, 10)]
    assert not pixels(fresh).any()


def test_a_layer_that_moves_leaves_nothing_behind(fresh, handed):
    fresh.put(AREA)
    picture = solid(40, 10)
    fresh.draw(SCORE, picture, 330, 220)
    fresh.paint()
    handed.clear()
    fresh.draw(SCORE, picture, 350, 225)
    fresh.paint()
    # The old place and the new one together.
    assert handed == [Rect(30, 20, 60, 15)]
    alpha = pixels(fresh)[..., 3]
    assert alpha[25:35, 50:90].min() == 255
    assert alpha.sum() == 255 * 40 * 10


def test_the_notice_lies_over_the_score(fresh):
    fresh.put(AREA)
    fresh.draw(SCORE, solid(40, 10, (255, 0, 0)), 330, 220)
    fresh.draw(NOTICE, solid(10, 10, (0, 0, 255)), 340, 220)
    fresh.paint()
    assert tuple(pixels(fresh)[25, 35]) == (0, 0, 255, 255)
    assert tuple(pixels(fresh)[25, 45]) == (255, 0, 0, 255)
    # Whichever is drawn first.
    fresh.draw(SCORE, solid(40, 10, (0, 255, 0)), 330, 220)
    fresh.paint()
    assert tuple(pixels(fresh)[25, 35]) == (0, 255, 0, 255)
    assert tuple(pixels(fresh)[25, 45]) == (255, 0, 0, 255)
    # A notice that is half see-through lets half of the score through.
    fresh.draw(NOTICE, solid(10, 10, (0, 0, 255), 128), 340, 220)
    fresh.paint()
    blue, green, red, alpha = (int(value) for value in pixels(fresh)[25, 45])
    assert (blue, red, alpha) == (128, 0, 255)
    assert green == pytest.approx(127, abs=1)


def test_each_layer_fades_alone(fresh, handed):
    fresh.put(AREA)
    score, notice = solid(40, 10), solid(40, 10)
    fresh.draw(SCORE, score, 330, 220, 0.5)
    fresh.draw(NOTICE, notice, 330, 260)
    fresh.paint()
    assert pixels(fresh)[25, 35, 3] == pytest.approx(128, abs=1)
    assert pixels(fresh)[25, 35, 0] == pytest.approx(30 * 128 / 255, abs=1)
    assert pixels(fresh)[65, 35, 3] == 255
    # Another opacity is a change, the same one is none.
    handed.clear()
    fresh.draw(SCORE, score, 330, 220, 0.5)
    fresh.paint()
    assert handed == []
    fresh.draw(SCORE, score, 330, 220, 0.0)
    fresh.paint()
    assert handed == [Rect(30, 20, 40, 10)]
    assert pixels(fresh)[25, 35, 3] == 0
    assert pixels(fresh)[65, 35, 3] == 255


def test_moving_does_not_paint(fresh, handed, monkeypatch):
    moved = []
    monkeypatch.setattr(windows, "move", lambda *call: moved.append(call))
    fresh.put(AREA)
    picture = solid(40, 10)
    fresh.draw(SCORE, picture, 330, 220)
    fresh.paint()
    handed.clear()
    fresh.put(Rect(340, 230, 400, 300))
    assert moved == [(fresh.handle, 340, 230)]
    # The picture went with its window.
    fresh.draw(SCORE, picture, 370, 250)
    fresh.paint()
    assert handed == []
    # The same place again moves nothing.
    fresh.put(Rect(340, 230, 400, 300))
    assert len(moved) == 1


def test_with_someone_to_tell_it_never_moves_by_itself(sheet, handed, monkeypatch):
    told, moved = [], []
    monkeypatch.setattr(windows, "move", lambda *call: moved.append(call))
    told_one = Sheet(sheet.root, told.append)
    try:
        told_one.put(AREA)
        assert told == [AREA]
        # The same place again is nothing to tell.
        told_one.put(AREA)
        assert told == [AREA]
        picture = solid(40, 10)
        told_one.draw(SCORE, picture, 330, 220)
        told_one.paint()
        handed.clear()
        # Another place, and another size.
        elsewhere, larger = Rect(340, 230, 400, 300), Rect(340, 230, 500, 380)
        told_one.put(elsewhere)
        told_one.draw(SCORE, picture, 370, 250)
        told_one.paint()
        assert handed == []
        told_one.put(larger)
        told_one.paint()
        assert handed == [None]
        assert told == [AREA, elsewhere, larger]
        assert moved == []
    finally:
        told_one.close()


def test_a_real_move_keeps_the_size_and_the_picture(fresh):
    fresh.put(AREA)
    fresh.draw(SCORE, solid(40, 10), 330, 220)
    fresh.paint()
    before = pixels(fresh).copy()
    fresh.put(Rect(340, 230, 400, 300))
    fresh.root.update()
    assert windows.get_rect(fresh.handle) == Rect(340, 230, 400, 300)
    assert np.array_equal(pixels(fresh), before)


def test_a_new_size_paints_everything_again(fresh, handed):
    fresh.put(AREA)
    picture = solid(40, 10)
    fresh.draw(SCORE, picture, 330, 220)
    fresh.paint()
    before = fresh._surface
    handed.clear()
    larger = Rect(300, 200, 500, 380)
    fresh.put(larger)
    fresh.draw(SCORE, picture, 330, 220)
    fresh.paint()
    # All of it, although the layer itself is as it was.
    assert handed == [None]
    assert fresh._surface is not before
    assert pixels(fresh).shape == (380, 500, 4)
    assert pixels(fresh)[20:30, 30:70, 3].min() == 255
    assert pixels(fresh)[..., 3].sum() == 255 * 40 * 10
    fresh.root.update()
    assert windows.get_rect(fresh.handle) == larger


def test_what_reaches_out_of_the_sheet_is_cut(fresh, handed):
    fresh.put(AREA)
    handed.clear()
    # Over the left and the upper edge, and over the right and the lower one.
    fresh.draw(SCORE, solid(40, 10), 280, 195)
    fresh.draw(NOTICE, solid(40, 10), 680, 495)
    fresh.paint()
    assert handed == [Rect(0, 0, 400, 300)]
    alpha = pixels(fresh)[..., 3]
    assert alpha[:5, :20].min() == 255
    assert alpha[295:, 380:].min() == 255
    assert alpha.sum() == 255 * (20 * 5 + 20 * 5)
    # Nothing of one that is all outside.
    handed.clear()
    fresh.draw(NOTICE, None)
    fresh.draw(SCORE, solid(40, 10), 100, 100)
    fresh.paint()
    assert not pixels(fresh).any()
    fresh.draw(SCORE, solid(40, 10), 100, 120)
    fresh.paint()
    assert handed == [Rect(0, 0, 400, 300)]


def test_nothing_is_drawn_before_it_has_a_place(fresh, handed):
    fresh.draw(SCORE, solid(40, 10), 330, 220)
    fresh.draw(SCORE, None)
    fresh.paint()
    assert handed == []
    assert fresh._surface is None


def test_a_refused_picture_is_handed_over_again(fresh, monkeypatch):
    answers, handed = iter([True, False, True]), []

    def show(_surface, _handle, changed=None):
        handed.append(changed)
        return next(answers)

    monkeypatch.setattr(windows.Surface, "show", show)
    fresh.put(AREA)
    fresh.draw(SCORE, solid(40, 10), 330, 220)
    for _ in range(3):
        fresh.paint()
    assert handed == [None, Rect(30, 20, 40, 10), Rect(30, 20, 40, 10)]


@pytest.mark.parametrize("is_first", [True, False])
def test_a_picture_that_windows_does_not_give_is_asked_for_again(
    fresh, monkeypatch, is_first
):
    def fail(*_):
        raise OSError("no picture")

    larger = Rect(300, 200, 500, 380)
    if not is_first:
        fresh.put(AREA)
        fresh.draw(SCORE, solid(40, 10), 330, 220)
        fresh.paint()
    with monkeypatch.context() as broken:
        broken.setattr(sheets, "Surface", fail)
        with pytest.raises(OSError):
            fresh.put(larger)
    # It is as before, with what it showed, and painting is no error.
    assert fresh.area == (None if is_first else AREA)
    fresh.paint()
    if not is_first:
        assert pixels(fresh).shape == (300, 400, 4)
        assert pixels(fresh)[20:30, 30:70, 3].min() == 255
    # The next time it works.
    fresh.put(larger)
    fresh.paint()
    fresh.root.update()
    assert fresh.area == larger
    assert pixels(fresh).shape == (380, 500, 4)
    assert windows.get_rect(fresh.handle) == larger


def test_a_sheet_taller_than_its_screen_keeps_its_size(fresh):
    # As over a video in full screen with the room under it: Tk, Windows and the
    # picture have to agree on the size.
    screen = windows.get_screen(0, 0)
    assert screen is not None
    area = Rect(screen.left, screen.top, screen.width + 10, screen.height + 300)
    fresh.put(area)
    low = area.top + area.height - 10
    fresh.draw(SCORE, solid(40, 10), area.left + 30, low)
    fresh.paint()
    fresh.root.update()
    assert windows.get_rect(fresh.handle) == area
    assert pixels(fresh).shape == (area.height, area.width, 4)
    assert pixels(fresh)[-10:, 30:70, 3].min() == 255
    assert not fresh._is_new
    # And moved, it is as large.
    fresh.put(Rect(area.left + 5, area.top + 5, area.width, area.height))
    fresh.root.update()
    moved = windows.get_rect(fresh.handle)
    assert moved == Rect(area.left + 5, area.top + 5, area.width, area.height)


@pytest.mark.parametrize("picture", PLACES)
def test_the_area_goes_with_the_picture(picture):
    area = find_area(WINDOW, picture)
    scale = picture.scale
    assert area.left == round(50 + picture.left - ROOM_BESIDE * scale)
    line = round(40 + picture.find_edge(ABOVE))
    assert area.top == line - find_room_above(scale)
    assert area.width == round((GAME_WIDTH + 2 * ROOM_BESIDE) * scale)
    # Its lower edge is where it was before it had room above.
    bottom = (
        round(40 + picture.top) + round(picture.end * scale) + find_room_under(scale)
    )
    assert area.top + area.height == bottom
    # It moves with the window, and keeps its size.
    moved = find_area(Rect(90, 70, 1300, 800), picture)
    assert moved == dataclasses.replace(area, left=area.left + 40, top=area.top + 30)


def longest_names() -> tuple[str, str]:
    """Return the two team names that are the longest when they are written."""
    *_, second, first = sorted(CITIES, key=lambda name: measure(SEMIBOLD, 100, name))
    return first, second


def test_the_longest_names_are_the_widest_ones_not_those_with_most_letters():
    assert longest_names() == ("San Francisco", "New England")


@pytest.mark.parametrize("picture", PLACES)
@pytest.mark.parametrize("style", STYLES)
def test_the_sheet_holds_every_style_under_the_picture(sheet, style, picture):
    size = Look(style, MOST).share
    if style == BASIC:
        away, home = longest_names()
        display = Display(away, 88, home, 88, down=4, to_go=10, away_has_ball=True)
        drawing = Overlay(size, sheet=sheet)
    else:
        display = Display("Denver", 28, "Minnesota", 14, down=1, to_go=10)
        drawing = BarOverlay(style, "helmet", size, sheet=sheet)
    try:
        drawing.move_to(UNDER)
        taken = drawing.area(display, WINDOW, picture)
    finally:
        drawing.close()
    area = find_area(WINDOW, picture)
    ends = round(WINDOW.top + picture.find_edge(UNDER))
    assert area.left <= taken.left
    assert taken.left + taken.width <= area.left + area.width
    assert area.top <= ends <= taken.top + taken.height <= area.top + area.height


TWO_POINT = Display(
    "Denver", 28, "Minnesota", 14, away_has_ball=True, play=Play.TWO_POINT
)


@pytest.mark.parametrize("picture", PLACES)
@pytest.mark.parametrize("is_two_point", [False, True])
@pytest.mark.parametrize("style", STYLES)
def test_the_sheet_holds_every_style_above_the_picture(
    sheet, style, is_two_point, picture
):
    size = Look(style, MOST).share
    if style == BASIC:
        away, home = longest_names()
        display = Display(away, 88, home, 88, down=4, to_go=10, away_has_ball=True)
        drawing = Overlay(size, sheet=sheet)
    else:
        display = Display("Denver", 28, "Minnesota", 14, down=1, to_go=10)
        # What a two-point play has above a bar is drawn in the window too.
        display = TWO_POINT if is_two_point else display
        drawing = BarOverlay(style, "helmet", size, sheet=sheet)
    try:
        drawing.move_to(ABOVE)
        taken = drawing.area(display, WINDOW, picture)
    finally:
        drawing.close()
    area = find_area(WINDOW, picture)
    starts = round(WINDOW.top + picture.find_edge(ABOVE))
    assert area.left <= taken.left
    assert taken.left + taken.width <= area.left + area.width
    assert area.top <= taken.top <= starts
    assert taken.top + taken.height <= area.top + area.height


def test_the_room_under_the_picture_is_that_of_the_tallest_style():
    # The widest and so the tallest of each style, and one pixel for the rounding.
    rooms = []
    for style in BARS:
        bar = BarOverlay.__new__(BarOverlay)
        bar.change(style, "helmet", Look(style, MOST).share)
        rooms.append(bar.needs(WINDOW, PLACES[0], UNDER).height)
    assert find_room_under(1.25) >= max(rooms) + 1
    assert find_room_under(1.25) < 2 * max(rooms)
    assert find_room_under(2.5) > find_room_under(1.25)


def test_the_room_above_the_picture_is_that_of_the_tallest_style():
    line = round(WINDOW.top + PLACES[0].find_edge(ABOVE))
    rooms = []
    for style in BARS:
        bar = BarOverlay.__new__(BarOverlay)
        bar.change(style, "helmet", Look(style, MOST).share)
        rooms.append(line - bar.needs(WINDOW, PLACES[0], ABOVE).top)
    assert find_room_above(1.25) >= max(rooms) + 1
    assert find_room_above(1.25) < 2 * max(rooms)
    assert find_room_above(2.5) > find_room_above(1.25)


@pytest.mark.parametrize("style", ["espn", "world"])
def test_the_room_above_holds_what_a_two_point_play_has_above_a_bar(monkeypatch, style):
    # This bar alone: FOX's bar and the plain text are taller than any bar with its tab.
    monkeypatch.setattr(sheets, "BARS", {style: BARS[style]})
    monkeypatch.setattr("athc.scorebug.overlay.find_height", lambda *_: 0)
    # And without the room that its flag needs.
    monkeypatch.setattr("athc.scorebug.penalty.show.rows_above", lambda *_: 0)
    picture = PLACES[0]
    line = round(WINDOW.top + picture.find_edge(ABOVE))
    bar = BarOverlay.__new__(BarOverlay)
    bar.change(style, "helmet", Look(style, MOST).share, ABOVE)
    plain = line - bar.needs(WINDOW, picture, ABOVE).top
    whole = line - bar.area(TWO_POINT, WINDOW, picture).top
    assert whole > plain
    # Worked out anew, as the room that is kept is that of all styles.
    assert find_room_above.__wrapped__(picture.scale) == whole + 1


@pytest.mark.parametrize("style", BARS)
def test_the_room_above_holds_what_a_flag_has_above_a_bar(monkeypatch, style):
    monkeypatch.setattr(sheets, "BARS", {style: BARS[style]})
    monkeypatch.setattr("athc.scorebug.overlay.find_height", lambda *_: 0)
    picture = PLACES[0]
    line = round(WINDOW.top + picture.find_edge(ABOVE))
    bar = BarOverlay.__new__(BarOverlay)
    bar.change(style, "helmet", Look(style, MOST).share, ABOVE)
    flagged = dataclasses.replace(TWO_POINT, flag=True)
    whole = line - bar.area(flagged, WINDOW, picture).top
    assert find_room_above.__wrapped__(picture.scale) >= whole + 1


def test_fox_is_the_tallest_above_and_keeps_its_two_pixels():
    line = round(WINDOW.top + PLACES[1].find_edge(ABOVE))
    bar = BarOverlay.__new__(BarOverlay)
    bar.change("fox", "helmet", Look("fox", MOST).share)
    needs = bar.needs(WINDOW, PLACES[1], ABOVE)
    assert needs.top + needs.height == line - 2
    assert find_room_above(PLACES[1].scale) == line - needs.top + 1


def test_real_pixels_on_a_screen_with_another_scaling():
    """Whatever the scaling of the screen, the window and what is drawn in it are at
    the real pixels they were given."""
    code = """
import numpy as np
from athc.scorebug import windows
from athc.scorebug.sheet import SCORE, Sheet
windows.use_real_pixels()
sheet = Sheet()
area = windows.Rect(2500, 300, 808, 636)
sheet.put(area)
sheet.draw(SCORE, np.full((10, 40, 4), 255, np.uint8), 2600, 400)
sheet.paint()
sheet.root.update()
rect = windows.get_rect(sheet.handle)
rows, columns = np.nonzero(sheet._surface.pixels[..., 3])
print(rect == area, rows.min(), rows.max(), columns.min(), columns.max(), flush=True)
sheet.close()
"""
    done = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60
    )
    assert done.stdout == "True 100 109 100 139\n", done.stderr
