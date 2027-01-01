"""The plain text style, as it is drawn in the one window."""

import numpy as np
import pytest

from athc.scorebug import windows
from athc.scorebug.display import OVERTIME, Display, Record
from athc.scorebug.letters import BOLD, SEMIBOLD, Letters, measure
from athc.scorebug.look import LEAST, MOST, USUAL, Look
from athc.scorebug.notice import Notice
from athc.scorebug.overlay import (
    EDGE_COLOR,
    FLAG_COLOR,
    HEIGHT,
    LEAST_HEIGHT,
    NAME_COLOR,
    POINTS_COLOR,
    TIMEOUTS,
    TOP,
    USED_COLOR,
    Overlay,
    clock_text,
)
from athc.scorebug.picture import ABOVE, ON, UNDER, Picture
from athc.scorebug.sheet import SCORE as SCORE_LAYER
from athc.scorebug.sheet import find_area
from athc.scorebug.windows import Rect
from tests.unit.scorebug.conftest import drawing_of

WINDOW = Rect(50, 40, 1300, 800)
SCORE = Display("Denver", 28, "Minnesota", 14)


def place(overlay: Overlay) -> Rect:
    """Return where it shows on the screen."""
    return drawing_of(overlay).place


def picture_of(overlay: Overlay) -> np.ndarray:
    """Return what it shows: red, green, blue and alpha of each pixel."""
    return drawing_of(overlay).picture


def second_line(overlay: Overlay) -> np.ndarray:
    """Return the part of its picture with the clock and the timeouts."""
    picture = picture_of(overlay)
    return picture[round(len(picture) * 0.6) :]


def find_shapes(picture: np.ndarray, *colors: str) -> list[tuple[str, int, int]]:
    """Return what is filled with one of these colors, from the left: its color, and
    the first and the last column of its inside.

    A pixel counts together with its four neighbors, so no edge of a letter does.
    """
    found = []
    for color in colors:
        wanted = tuple(int(color[at : at + 2], 16) for at in (1, 3, 5))
        same = (picture[..., :3] == wanted).all(axis=2) & (picture[..., 3] == 255)
        inside = (
            same[1:-1, 1:-1]
            & same[:-2, 1:-1]
            & same[2:, 1:-1]
            & same[1:-1, :-2]
            & same[1:-1, 2:]
        )
        columns = np.flatnonzero(inside.any(axis=0)) + 1
        for run in np.split(columns, np.flatnonzero(np.diff(columns) > 1) + 1):
            if run.size:
                found.append((color, int(run[0]), int(run[-1])))
    return sorted(found, key=lambda each: each[1])


def ends(letters: Letters) -> tuple[int, int]:
    """Return the columns where a text starts and ends, its dark edge included."""
    wide = measure(letters.font, letters.size, letters.text)
    return letters.x - letters.edge, letters.x + wide + letters.edge


def test_is_drawn_as_the_score(overlay):
    overlay.show(SCORE, WINDOW, Picture(100, 100, 1.5))
    assert overlay.visible
    assert overlay.sheet.layers == {SCORE_LAYER}
    assert picture_of(overlay).dtype == np.uint8
    assert picture_of(overlay).shape[2] == 4


def test_is_drawn_in_the_real_window_and_lets_clicks_through(sheet):
    overlay, picture = Overlay(sheet=sheet), Picture(100, 100, 1.5)
    try:
        # It has no window of its own.
        assert overlay.handle == sheet.handle
        assert not hasattr(overlay, "root")
        sheet.put(find_area(WINDOW, picture))
        overlay.show(SCORE, WINDOW, picture)
        sheet.paint()
        sheet.root.update()
        shown = overlay.area(SCORE, WINDOW, picture)
        left, top = shown.left - sheet.area.left, shown.top - sheet.area.top
        alpha = sheet._surface.pixels[..., 3]
        inside = alpha[top : top + shown.height, left : left + shown.width]
        assert inside.max() == 255
        assert alpha.sum() == inside.sum()
        middle = shown.left + shown.width // 2, shown.top + shown.height // 2
        assert not windows.is_uncovered(overlay.handle, *middle)
        # See-through as a whole, it is at the same place.
        solid = tuple(np.argwhere(inside == 255)[0])
        for opacity, wanted in ((0.98, 250), (0.5, 128), (0.0, 0), (1.0, 255)):
            overlay.show(SCORE, WINDOW, picture, None, opacity)
            sheet.paint()
            assert inside[solid] == wanted
            assert alpha.sum() == inside.sum()
    finally:
        overlay.close()


def test_follows_the_window_and_its_size(overlay):
    overlay.show(SCORE, WINDOW, Picture(100, 100, 1.5))
    before = place(overlay)
    overlay.show(SCORE, Rect(90, 70, 1300, 800), Picture(100, 100, 1.5))
    moved = place(overlay)
    assert (moved.left - before.left, moved.top - before.top) == (40, 30)
    overlay.show(SCORE, WINDOW, Picture(100, 100, 2))
    assert place(overlay).height > before.height


def test_hides_and_shows_again(overlay):
    overlay.show(SCORE, WINDOW, Picture(100, 100, 1.5))
    overlay.hide()
    assert not overlay.visible
    assert overlay.sheet.last is None
    overlay.show(SCORE, WINDOW, Picture(100, 100, 1.5))
    assert overlay.visible
    assert overlay.sheet.last is not None


def test_hiding_twice_draws_nothing_once(overlay, monkeypatch):
    overlay.show(SCORE, WINDOW, Picture(100, 100, 1.5))
    drawn = []
    monkeypatch.setattr(overlay.sheet, "draw", lambda *call: drawn.append(call))
    overlay.hide()
    # Not again: by then a bar may be drawn in its place.
    overlay.hide()
    assert drawn == [(SCORE_LAYER, None)]


def test_can_be_see_through(overlay):
    plain = Picture(100, 100, 1.5)
    overlay.show(SCORE, WINDOW, plain)
    shown, picture = place(overlay), picture_of(overlay)
    for opacity in (0.98, 0.5, 0.0, 1.0):
        overlay.show(SCORE, WINDOW, plain, None, opacity)
        assert place(overlay) == shown
        # The same picture, which the window then shows this solid.
        assert overlay.sheet.last[0] is picture
        assert overlay.sheet.last[3] == opacity


def test_another_opacity_is_drawn_only_when_it_changes(overlay):
    plain = Picture(100, 100, 1.5)
    overlay.show(SCORE, WINDOW, plain)
    for opacity in (1.0, 0.98, 0.98, 0.5, 1.0, 1.0):
        overlay.show(SCORE, WINDOW, plain, None, opacity)
    # Solid unless something else is asked for.
    overlay.show(SCORE, WINDOW, plain)
    assert [opacity for *_, opacity in overlay.sheet.draws][1:] == [0.98, 0.5, 1.0]


def test_sits_at_the_bottom_of_the_picture(overlay):
    overlay.show(SCORE, WINDOW, Picture(100, 100, 1.5))
    shown = place(overlay)
    assert shown.top == WINDOW.top + 100 + round(TOP * 1.5)
    assert shown.height == round(HEIGHT * 1.5)


@pytest.mark.parametrize("beyond", [-1, 0, 1])
def test_never_gets_too_small_to_see(overlay, beyond):
    scale = (LEAST_HEIGHT + beyond) / HEIGHT
    overlay.show(SCORE, WINDOW, Picture(100, 100, scale))
    assert place(overlay).height == max(LEAST_HEIGHT + beyond, LEAST_HEIGHT)


@pytest.mark.parametrize("beyond", [-1, 0, 1])
def test_is_cut_off_only_where_it_goes_too_far(overlay, beyond):
    plain = Picture(100, 100, 1)
    overlay.show(SCORE, WINDOW, plain)
    whole = place(overlay)
    end = whole.left + whole.width - WINDOW.left - 100
    overlay.show(SCORE, WINDOW, plain, end + beyond)
    cut = place(overlay)
    assert cut.width == whole.width + min(beyond, 0)
    assert (cut.left, cut.top, cut.height) == (whole.left, whole.top, whole.height)


def test_loses_its_end_and_gets_it_back(overlay):
    picture = Picture(100, 100, 1.5)
    overlay.show(SCORE, WINDOW, picture)
    whole, written, texts = place(overlay), picture_of(overlay), overlay.drawn
    overlay.show(SCORE, WINDOW, picture, 375)
    cut = place(overlay)
    assert cut.left == whole.left
    assert cut.left + cut.width == WINDOW.left + 100 + round(375 * 1.5)
    # The text stays where it was, and only its end is gone.
    assert np.array_equal(picture_of(overlay), written[:, : cut.width])
    assert overlay.drawn is texts
    overlay.show(SCORE, WINDOW, picture)
    assert place(overlay) == whole


# Where the picture starts below its title bar and where it ends, at a scale of 1.25.
STARTS, ENDS = round(40 + 100 + 21 * 1.25), round(40 + 100 + 480 * 1.25)


@pytest.mark.parametrize("size", [LEAST, USUAL, MOST])
@pytest.mark.parametrize("edge", [ABOVE, UNDER])
def test_sits_right_beside_the_picture(overlay, edge, size):
    how = WINDOW, Picture(100, 100, 1.25)
    overlay.change(Look(size=size).share, edge)
    overlay.show(SCORE, *how)
    shown = place(overlay)
    needs = overlay.needs(*how, edge)
    if edge == ABOVE:
        assert shown.top + shown.height == STARTS
    else:
        assert shown.top == ENDS
    assert needs == shown


@pytest.mark.parametrize("edge", [ABOVE, UNDER])
def test_tells_the_room_it_needs_before_it_is_there(overlay, edge):
    how = WINDOW, Picture(100, 100, 1.25)
    overlay.show(SCORE, *how)
    needs = overlay.needs(*how, edge)
    # Asking moves nothing.
    assert overlay.area(SCORE, *how) == place(overlay)
    overlay.move_to(edge)
    assert overlay.area(SCORE, *how) == needs


def test_needs_room_in_height_before_anything_is_drawn(overlay):
    needs = overlay.needs(WINDOW, Picture(100, 100, 1.25), UNDER)
    assert (needs.top, needs.height) == (ENDS, round(HEIGHT * 1.25))
    # Its width is not known yet, but it is not nothing.
    assert needs.width >= 1


def test_goes_from_place_to_place_without_drawing_again(overlay, monkeypatch):
    how = SCORE, WINDOW, Picture(100, 100, 1.25)
    overlay.show(*how)
    before, drawn = place(overlay), []
    monkeypatch.setattr(overlay, "_draw", lambda *call: drawn.append(call))
    tops = []
    for edge in (UNDER, ABOVE, ON):
        overlay.move_to(edge)
        overlay.show(*how)
        tops.append(place(overlay).top)
    assert drawn == []
    assert tops[1] < tops[2] < tops[0]
    assert place(overlay) == before


def test_has_its_fonts_sizes_and_colors(overlay):
    display = Display("Denver", 28, "Minnesota", 14, 4, 754)
    overlay.show(display, WINDOW, Picture(100, 100, 1.5))
    # It is 84 pixels high there, and its first line 50.
    assert [
        (each.text, each.font, each.size, each.color) for each in overlay.drawn
    ] == [
        ("Denver", SEMIBOLD, 30, NAME_COLOR),
        ("28", BOLD, 38, POINTS_COLOR),
        ("Minnesota", SEMIBOLD, 30, NAME_COLOR),
        ("14", BOLD, 38, POINTS_COLOR),
        ("Q4  12:34", SEMIBOLD, 25, NAME_COLOR),
    ]
    assert {each.edge for each in overlay.drawn} == {3}
    # The first line in the middle of its height, from the left.
    first = overlay.drawn[:4]
    assert [each.y for each in first] == [25] * 4
    assert [each.x for each in first] == sorted(each.x for each in first)


@pytest.mark.parametrize(
    ("size", "edge", "cut_at"), [(0.5, ON, 375), (1, ABOVE, None), (1, UNDER, 375)]
)
def test_tells_the_rectangle_it_takes(overlay, size, edge, cut_at):
    how = SCORE, WINDOW, Picture(100, 100, 1.5), cut_at
    overlay.change(size, edge)
    told = overlay.area(*how)
    overlay.show(*how)
    assert place(overlay) == told
    # Another window must not cover any of it.
    assert overlay.body_area(*how) == told


def test_closing_it_leaves_the_window_and_what_else_is_drawn_in_it(sheet):
    picture = Picture(100, 100, 1.5)
    text, notice = Overlay(sheet=sheet), Notice(sheet=sheet)
    sheet.put(find_area(WINDOW, picture))
    text.show(SCORE, WINDOW, picture)
    notice.show("Closed", WINDOW, picture)
    sheet.paint()
    both = int(sheet._surface.pixels[..., 3].sum(dtype=np.int64))
    text.hide()
    text.close()
    sheet.paint()
    sheet.root.update()
    assert windows.is_open(sheet.handle)
    assert sheet.root.winfo_viewable()
    # The notice is still there.
    assert 0 < sheet._surface.pixels[..., 3].sum(dtype=np.int64) < both
    notice.hide()
    notice.close()
    sheet.paint()
    assert not sheet._surface.pixels.any()
    assert windows.is_open(sheet.handle)


def test_only_the_text_is_painted(overlay):
    overlay.show(SCORE, WINDOW, Picture(100, 100, 1.5))
    picture = picture_of(overlay)
    # See-through around it and between its letters.
    assert not picture[:, 0, 3].any()
    assert not picture[:, -1, 3].any()
    assert (picture[..., 3] == 0).mean() > 0.5
    # Every letter fits, dark edges included.
    for each in overlay.drawn:
        left, right = ends(each)
        assert left >= 0
        assert right <= picture.shape[1]


@pytest.mark.parametrize(
    ("quarter", "seconds_left", "text"),
    [
        (4, 106, "Q4  1:46"),
        (1, 0, "Q1  0:00"),
        (None, 59, "0:59"),
        (3, None, "Q3"),
    ],
)
def test_clock_shows_what_is_known(quarter, seconds_left, text):
    display = Display("Denver", 28, "Minnesota", 14, quarter, seconds_left)
    assert clock_text(display) == text


def test_clock_says_ot_in_overtime():
    display = Display("Washington", 24, "Green Bay", 24, OVERTIME, 888)
    assert clock_text(display) == "OT  14:48"


@pytest.mark.parametrize("left", [0, 1, TIMEOUTS, None])
def test_shows_a_dot_for_each_timeout(overlay, left):
    # The other team's timeouts are not known here.
    display = Display("Denver", 28, "Minnesota", 14, 4, 5, None, left)
    overlay.show(display, WINDOW, Picture(100, 100, 1.5))
    dots = find_shapes(second_line(overlay), POINTS_COLOR, USED_COLOR)
    colors = [color for color, *_ in dots]
    if left is None:
        assert colors == []
    else:
        assert colors == [POINTS_COLOR] * left + [USED_COLOR] * (TIMEOUTS - left)
        # They fit, dark edges included.
        picture = picture_of(overlay)
        assert dots[-1][2] < picture.shape[1] - 1
        assert not picture[:, -1, 3].any()
        assert not picture[-1, :, 3].any()


def test_a_dot_has_a_dark_edge(overlay):
    display = Display("Denver", 28, "Minnesota", 14, 4, 5, 3, 3)
    overlay.show(display, WINDOW, Picture(100, 100, 1.5))
    lower = second_line(overlay)
    dots = find_shapes(lower, POINTS_COLOR)
    (_, first, end), (_, _, last) = dots[0], dots[-1]
    column = lower[:, (first + end) // 2, :3]
    rows = np.flatnonzero((column == (255, 213, 74)).all(axis=1))
    middle = int(rows[len(rows) // 2])
    # Black right beside the first and the last one, and see-through beyond.
    for beside, beyond in ((first - 3, first - 6), (last + 3, last + 6)):
        assert tuple(lower[middle, beside]) == (0, 0, 0, 255)
        assert lower[middle, beyond, 3] == 0


@pytest.mark.parametrize(("to_go", "text"), [(0, "3rd Down"), (None, "")])
def test_the_down_can_come_without_the_distance(to_go, text):
    display = Display("A", 0, "B", 0, down=3, to_go=to_go, down_alone=True)
    assert display.down_text == text


@pytest.mark.parametrize(
    ("record", "text"),
    [(Record(0, 0), "0-0"), (Record(9, 2), "9-2"), (Record(7, 6, 1), "7-6-1")],
)
def test_a_record_reads_as_the_game_writes_it(record, text):
    assert str(record) == text


def test_a_penalty_is_black_on_yellow(overlay):
    display = Display("Miami", 0, "Denver", 7, 4, 754, 3, 3, 2, 7, flag=True)
    assert display.down_text == "FLAG"
    overlay.show(display, WINDOW, Picture(100, 100, 1.5))
    ((color, box_left, box_right),) = find_shapes(second_line(overlay), FLAG_COLOR)
    assert color == FLAG_COLOR
    texts = {each.text: each for each in overlay.drawn}
    flag = texts["FLAG"]
    # Black, and without an edge of its own.
    assert (flag.color, flag.edge) == (EDGE_COLOR, 0)
    left, right = ends(flag)
    assert box_left < left
    assert right < box_right
    # The clock beside it stays as it is, and clear of the box.
    clock = texts["Q4  12:34    "]
    assert clock.x > 0
    assert clock.x + measure(clock.font, clock.size, "Q4  12:34") < box_left


@pytest.mark.parametrize(
    ("down", "to_go", "text"),
    [(1, 10, "1st & 10"), (4, 0, "4th & Goal"), (3, None, "")],
)
def test_shows_the_down_and_distance(overlay, down, to_go, text):
    # Short names, so the second line is the wider one.
    display = Display("Miami", 0, "Denver", 7, 4, 754, 3, 3, down, to_go)
    assert display.down_text == text
    overlay.show(display, WINDOW, Picture(100, 100, 1.5))
    lines = {each.text for each in overlay.drawn}
    assert ("Q4  12:34" + ("    " + text if text else "")) in lines
    for each in overlay.drawn:
        left, right = ends(each)
        assert left >= 0
        assert right <= picture_of(overlay).shape[1]
    # The timeouts stay clear of the text between them.
    (second,) = (each for each in overlay.drawn if each.text.startswith("Q4"))
    dots = find_shapes(second_line(overlay), POINTS_COLOR, USED_COLOR)
    assert len(dots) == 2 * TIMEOUTS
    text_left, text_right = ends(second)
    assert dots[TIMEOUTS - 1][2] + second.edge <= text_left
    assert dots[TIMEOUTS][1] - second.edge >= text_right


def test_the_plain_text_has_no_animation(overlay):
    assert overlay.is_changing is False
