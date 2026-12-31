"""Capturing a real window on the real desktop."""

import time
import tkinter as tk
from itertools import cycle
from types import SimpleNamespace

import numpy as np

from athc.scorebug import windows
from athc.scorebug.display import Display
from athc.scorebug.overlay import CENTER_X, TOP, Overlay
from athc.scorebug.picture import Picture
from athc.scorebug.sheet import find_area
from athc.scorebug.video.watcher import Watcher

TITLE = "score overlay capture test"


class Recorder(Watcher):
    last = np.zeros((1, 1, 4), np.uint8)

    def take(self, frame):
        self.last = frame.copy()
        return super().take(frame)


def test_the_score_bug_is_on_the_screen_but_never_in_the_capture(sheet):
    window = tk.Toplevel(sheet.root, background="#00ff00")
    window.title(TITLE)
    window.geometry("420x160+40+40")
    window.attributes("-topmost", True)
    ticker = tk.Frame(window, height=2)
    ticker.pack(side="bottom", fill="x")
    shades = cycle(("#00ff00", "#00e000"))
    watcher, overlay = Recorder(), Overlay(sheet=sheet)
    score = Display("Denver", 7, "Miami", 3)
    try:
        sheet.root.update()
        handle = windows.user32.GetAncestor(window.winfo_id(), 2)
        assert windows.is_open(handle)
        rect = windows.get_rect(handle)
        assert rect is not None
        picture = Picture(205 - CENTER_X, 60 - TOP, 1)
        sheet.put(find_area(rect, picture))
        overlay.show(score, rect, picture)
        sheet.paint()
        sheet.root.lift()
        watcher.start(handle)
        deadline = time.monotonic() + 10
        while watcher.frames < 3 and time.monotonic() < deadline:
            # A still window sends no frames, so keep it changing at the bottom.
            ticker.configure(background=next(shades))
            sheet.root.update()
            time.sleep(0.03)
        assert sheet.root.winfo_viewable()
        shown = overlay.area(score, rect, picture)
        x, y = shown.left - rect.left, shown.top - rect.top
        width, height = shown.width, shown.height
        behind = watcher.last[y : y + height, x : x + width, :3]
        assert behind.shape == (height, width, 3)
        assert (behind == (0, 255, 0)).all()
        # Though it is drawn right there.
        left, top = shown.left - sheet.area.left, shown.top - sheet.area.top
        drawn = sheet._surface.pixels[top : top + height, left : left + width, 3]
        assert drawn.max() == 255
    finally:
        watcher.stop()
        overlay.close()
        window.destroy()


def test_knows_the_program_of_a_window(sheet):
    assert windows.get_program(sheet.handle).lower().startswith("python")
    assert windows.get_program(0) == ""


def test_a_program_that_keeps_its_name_to_itself_has_none(monkeypatch):
    closed = []
    refuses = SimpleNamespace(
        OpenProcess=lambda *_: 5,
        QueryFullProcessImageNameW=lambda *_: 0,
        CloseHandle=closed.append,
    )
    monkeypatch.setattr(windows, "kernel32", refuses)
    assert windows.get_program(0) == ""
    assert closed == [5]


def test_lists_only_the_windows_that_can_be_seen(sheet):
    window = tk.Toplevel(sheet.root)
    try:
        window.title(TITLE)
        window.geometry("200x100+40+40")
        window.update()
        handle = windows.user32.GetAncestor(window.winfo_id(), 2)
        assert windows.get_title(handle) == TITLE
        assert handle in windows.list_windows()
        assert windows.get_rect(handle) is not None
        window.iconify()
        window.update()
        assert handle not in windows.list_windows()
        assert windows.get_rect(handle) is None
        assert windows.is_open(handle)
    finally:
        window.destroy()
    sheet.root.update()
    assert not windows.is_open(handle)
    assert windows.get_rect(handle) is None
    assert windows.get_title(handle) == ""


def test_asks_windows_for_real_pixels(monkeypatch):
    asked = []
    screen = SimpleNamespace(SetProcessDpiAwarenessContext=asked.append)
    monkeypatch.setattr(windows, "user32", screen)
    windows.use_real_pixels()
    assert [each.value for each in asked] == [
        windows.wintypes.HANDLE(windows.PER_MONITOR_AWARE_V2).value
    ]
