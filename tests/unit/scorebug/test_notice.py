"""A notice, as it is drawn in the one window."""

import numpy as np
import pytest

from athc.scorebug import windows
from athc.scorebug.letters import ARIAL, measure
from athc.scorebug.notice import COLOR, FONT, LEAST_SIZE, MARGIN, OUTLINE, SIZE, Notice
from athc.scorebug.overlay import EDGE_COLOR
from athc.scorebug.picture import FIELD_TOP, Picture
from athc.scorebug.sheet import NOTICE as NOTICE_LAYER
from athc.scorebug.sheet import find_area
from athc.scorebug.windows import Rect
from tests.unit.scorebug.conftest import drawing_of

WINDOW = Rect(50, 40, 1300, 800)
TEXT = "Hidden during gameplay"


def place(notice: Notice) -> Rect:
    """Return where it shows on the screen."""
    return drawing_of(notice).place


def texts(notice: Notice) -> set[str]:
    return {each.text for each in notice.drawn}


def test_sits_at_the_top_left_of_the_field(notice):
    notice.show(TEXT, WINDOW, Picture(100, 100, 1.5))
    shown = place(notice)
    assert shown.left == WINDOW.left + 100 + round(MARGIN * 1.5)
    assert shown.top == WINDOW.top + 100 + round((FIELD_TOP + MARGIN) * 1.5)
    assert texts(notice) == {TEXT}
    assert notice.visible
    # On top of the score, and solid.
    assert notice.sheet.layers == {NOTICE_LAYER}
    assert notice.sheet.last[3] == 1.0


def test_looks_like_a_message_of_mpv_but_smaller(notice):
    # Theirs are 30 high on a video 720 high, which is 20 on the game.
    assert SIZE == 14
    # What mpv's "sans-serif" is on Windows, by its file.
    assert (FONT, COLOR, EDGE_COLOR) == (ARIAL, "#ffffff", "#000000")
    notice.show(TEXT, WINDOW, Picture(100, 100, 1.5))
    (letters,) = notice.drawn
    assert (letters.font, letters.size, letters.color) == ("arial.ttf", 21, COLOR)
    # A thin edge on every side, and room from the corner: as mpv has them for letters
    # 30 high, which is 1.65 and 16.
    assert letters.edge == 1
    assert (OUTLINE * 30, MARGIN / SIZE * 30) == (
        pytest.approx(1.65),
        pytest.approx(16),
    )
    picture = notice.sheet.last[0]
    solid = picture[picture[..., 3] == 255][:, :3]
    assert (solid == 255).all(axis=1).any()
    assert (solid == 0).all(axis=1).any()


def test_is_drawn_in_the_real_window_and_lets_clicks_through(sheet):
    notice, picture = Notice(sheet=sheet), Picture(100, 100, 1.5)
    try:
        # It has no window of its own.
        assert notice.handle == sheet.handle
        assert not hasattr(notice, "root")
        sheet.put(find_area(WINDOW, picture))
        notice.show(TEXT, WINDOW, picture)
        sheet.paint()
        sheet.root.update()
        left = WINDOW.left + 100 + round(MARGIN * 1.5) - sheet.area.left
        top = WINDOW.top + 100 + round((FIELD_TOP + MARGIN) * 1.5) - sheet.area.top
        alpha = sheet._surface.pixels[..., 3]
        inside = alpha[top : top + 40, left : left + 300]
        assert inside.max() == 255
        assert alpha.sum(dtype=np.int64) == inside.sum(dtype=np.int64)
        middle = sheet.area.left + left + 100, sheet.area.top + top + 12
        assert not windows.is_uncovered(notice.handle, *middle)
        notice.hide()
        sheet.paint()
        sheet.root.update()
        assert not alpha.any()
        assert sheet.root.winfo_viewable()
    finally:
        notice.close()
    assert windows.is_open(sheet.handle)


def test_follows_the_window_and_its_size(notice):
    notice.show(TEXT, WINDOW, Picture(100, 100, 1.5))
    before = place(notice)
    notice.show(TEXT, Rect(90, 70, 1300, 800), Picture(100, 100, 1.5))
    moved = place(notice)
    assert (moved.left - before.left, moved.top - before.top) == (40, 30)
    notice.show(TEXT, WINDOW, Picture(100, 100, 3))
    bigger = place(notice)
    further = round(MARGIN * 3) - round(MARGIN * 1.5)
    lower = round((FIELD_TOP + MARGIN) * 3) - round((FIELD_TOP + MARGIN) * 1.5)
    assert (bigger.left - before.left, bigger.top - before.top) == (further, lower)
    assert bigger.height > before.height
    assert bigger.width > before.width


def test_hides_and_shows_again(notice):
    notice.show(TEXT, WINDOW, Picture(100, 100, 1.5))
    notice.hide()
    assert not notice.visible
    assert notice.sheet.last is None
    notice.show(TEXT, WINDOW, Picture(100, 100, 1.5))
    assert notice.visible
    assert notice.sheet.last is not None


def test_hiding_twice_draws_nothing_once(notice, monkeypatch):
    notice.show(TEXT, WINDOW, Picture(100, 100, 1.5))
    drawn = []
    monkeypatch.setattr(notice.sheet, "draw", lambda *call: drawn.append(call))
    notice.hide()
    notice.hide()
    assert drawn == [(NOTICE_LAYER, None)]


def test_the_same_text_is_drawn_only_once(notice, monkeypatch):
    notice.show(TEXT, WINDOW, Picture(100, 100, 1.5))
    picture = notice.sheet.last[0]
    notice.show(TEXT, Rect(90, 70, 1300, 800), Picture(100, 100, 1.5))
    assert notice.sheet.last[0] is picture


@pytest.mark.parametrize("beyond", [-1, 0, 1])
def test_never_gets_too_small_to_read(notice, beyond):
    scale = (LEAST_SIZE + beyond) / SIZE
    notice.show(TEXT, WINDOW, Picture(100, 100, scale))
    assert notice.drawn[0].size == max(LEAST_SIZE + beyond, LEAST_SIZE)


def test_only_the_text_is_painted(notice):
    notice.show(TEXT, WINDOW, Picture(100, 100, 1.5))
    picture = notice.sheet.last[0]
    # See-through around the letters, on every side.
    for edge in (picture[0], picture[-1], picture[:, 0], picture[:, -1]):
        assert not edge[..., 3].any()
    assert (picture[..., 3] == 0).mean() > 0.3
    # Every letter fits, dark edges included.
    (letters,) = notice.drawn
    assert letters.x - letters.edge >= 0
    wide = measure(letters.font, letters.size, letters.text)
    assert letters.x + wide + letters.edge <= picture.shape[1]


def test_another_text_takes_the_place_of_the_last(notice):
    notice.show(TEXT, WINDOW, Picture(100, 100, 1.5))
    before = place(notice)
    shorter = "Show"
    notice.show(shorter, WINDOW, Picture(100, 100, 1.5))
    after = place(notice)
    assert texts(notice) == {shorter}
    assert after.width < before.width
    # It starts in the same corner.
    assert (after.left, after.top) == (before.left, before.top)
