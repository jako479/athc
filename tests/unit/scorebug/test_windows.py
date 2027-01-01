"""Asking Windows about other programs' windows."""

import ctypes
import subprocess
import sys
import tkinter as tk
from ctypes import wintypes
from types import SimpleNamespace
from uuid import uuid4

import numpy as np
import pytest

from athc.scorebug import windows
from athc.scorebug.windows import Rect


@pytest.fixture
def pair(sheet):
    """Our window, and another one that lies above it and is always on top too."""
    other = tk.Toplevel(sheet.root)
    other.withdraw()
    other.update_idletasks()
    theirs = windows.user32.GetAncestor(other.winfo_id(), windows.GA_ROOT)
    put(sheet.handle, windows.HWND_TOPMOST)
    put(theirs, windows.HWND_TOPMOST)
    yield sheet.handle, theirs
    other.destroy()


def put(handle, where):
    """Put the window there in the order of all windows, without any other change."""
    assert windows.user32.SetWindowPos(handle, where, 0, 0, 0, 0, windows.ONLY_ORDER)


def order(*handles):
    """Return these windows from the topmost one down."""
    found = []

    def add(handle, _):
        if handle in handles:
            found.append(handle)
        return True

    windows.user32.EnumWindows(windows.ENUM_PROC(add), 0)
    return found


def test_comes_back_above_a_window_that_is_always_on_top(pair):
    ours, theirs = pair
    assert order(ours, theirs) == [theirs, ours]
    front = windows.user32.GetForegroundWindow()
    windows.keep_above(ours, theirs)
    assert order(ours, theirs) == [ours, theirs]
    # The keys still go where they went.
    assert windows.user32.GetForegroundWindow() == front


def test_moves_nothing_while_ours_is_above(monkeypatch, pair):
    ours, theirs = pair
    put(ours, windows.HWND_TOPMOST)
    assert order(ours, theirs) == [ours, theirs]
    moved = []
    monkeypatch.setattr(windows.user32, "SetWindowPos", lambda *a: moved.append(a))
    windows.keep_above(ours, theirs)
    assert moved == []


def test_a_window_that_is_gone_moves_nothing(monkeypatch, pair):
    moved = []
    monkeypatch.setattr(windows.user32, "SetWindowPos", lambda *a: moved.append(a))
    windows.keep_above(pair[0], 1)
    assert moved == []


def test_only_one_program_at_a_time_can_claim_a_name():
    name = f"scorebug-test-{uuid4()}"
    code = f"""
import os
from athc.scorebug import windows
print(windows.claim({name!r}), windows.claim({name!r}), flush=True)
input()
os._exit(3)
"""
    pipe = subprocess.PIPE
    command = [sys.executable, "-c", code]
    with subprocess.Popen(command, stdin=pipe, stdout=pipe, text=True) as other:
        assert other.stdout is not None
        assert other.stdout.readline() == "True False\n"
        assert not windows.claim(name)
        assert windows.claim(f"{name}-2")
        other.communicate("\n")
        assert other.returncode == 3
    # It is free again, even though the other one had no time to clean up.
    assert windows.claim(name)


def test_a_name_that_windows_does_not_give_away_is_taken(monkeypatch):
    # As from a scorebug that runs as administrator.
    monkeypatch.setattr(windows.kernel32, "CreateMutexW", lambda *_: None)
    assert not windows.claim("scorebug-test")


def test_only_a_closed_terminal_counts(monkeypatch):
    handlers, done = [], []

    def take(handler, is_new):
        assert is_new
        handlers.append(handler)
        return 1

    monkeypatch.setattr(windows.kernel32, "SetConsoleCtrlHandler", take)
    windows.on_terminal_closed(lambda: done.append(True))
    [handler] = handlers
    # Ctrl+C, Ctrl+Break, signing out and shutting down.
    for event in (0, 1, 3, 5, 6):
        assert not handler(event)
    assert done == []
    assert not handler(2)
    assert done == [True]


def test_a_window_is_in_front_together_with_its_program(monkeypatch, sheet):
    other = tk.Toplevel(sheet.root)
    try:
        sheet.root.update()
        ours = windows.user32.GetAncestor(sheet.root.winfo_id(), windows.GA_ROOT)
        also_ours = windows.user32.GetAncestor(other.winfo_id(), windows.GA_ROOT)
        assert ours != also_ours
        # The desktop belongs to Windows itself.
        not_ours = windows.user32.GetDesktopWindow()
        for front, expected in (
            (ours, True),
            (also_ours, True),
            (not_ours, False),
            # Nothing is, for a moment, while another window comes to the front.
            (None, False),
        ):
            monkeypatch.setattr(
                windows.user32, "GetForegroundWindow", lambda front=front: front
            )
            assert windows.is_in_front(ours) is expected
    finally:
        other.destroy()


def test_only_the_very_window_is_active(monkeypatch, sheet):
    other = tk.Toplevel(sheet.root)
    try:
        sheet.root.update()
        ours = windows.user32.GetAncestor(sheet.root.winfo_id(), windows.GA_ROOT)
        also_ours = windows.user32.GetAncestor(other.winfo_id(), windows.GA_ROOT)
        for front, expected in ((ours, True), (also_ours, False), (None, False)):
            monkeypatch.setattr(
                windows.user32, "GetForegroundWindow", lambda front=front: front
            )
            assert windows.is_active(ours) is expected
    finally:
        other.destroy()


OURS, OTHER = 7, 8


@pytest.fixture
def screen(monkeypatch):
    """Our window at a place on a screen, and another one on top of it."""
    screen = {"window": Rect(50, 60, 800, 600), "whole": Rect(0, 0, 1000, 700)}

    def has(name, point) -> bool:
        rect = screen.get(name)
        return (
            rect is not None
            and rect.left <= point.x < rect.left + rect.width
            and rect.top <= point.y < rect.top + rect.height
        )

    def find(point):
        if not has("whole", point):
            return None
        return OURS if has("window", point) and not has("other", point) else OTHER

    def never(_):
        raise AssertionError("the window's place is handed over, not asked for")

    monkeypatch.setattr(windows, "get_rect", never)
    monkeypatch.setattr(windows.user32, "WindowFromPoint", find)
    return screen


# Its corners are the pixels 100 and 399 by 500 and 549, its middle is 250, 525.
AREA = Rect(100, 500, 300, 50)


@pytest.mark.parametrize(
    ("other", "expected"),
    [
        (None, True),
        # On each of the five, and nowhere else.
        (Rect(100, 500, 1, 1), False),
        (Rect(399, 500, 1, 1), False),
        (Rect(100, 549, 1, 1), False),
        (Rect(399, 549, 1, 1), False),
        (Rect(250, 525, 1, 1), False),
        # Right up to a corner, from the outside.
        (Rect(60, 500, 40, 50), True),
        (Rect(400, 500, 40, 50), True),
        (Rect(100, 460, 300, 40), True),
        (Rect(100, 550, 300, 40), True),
        # On the edge between two corners.
        (Rect(380, 510, 100, 20), True),
    ],
)
def test_covered_at_a_corner_or_in_the_middle(screen, other, expected):
    screen["other"] = other
    assert windows.is_clear(OURS, AREA, screen["window"]) is expected


@pytest.mark.parametrize(
    ("other", "expected"), [(None, 0), (Rect(100, 500, 1, 1), OTHER)]
)
def test_finds_the_window_over_the_score(screen, other, expected):
    screen["other"] = other
    assert windows.find_window_over(OURS, AREA, False, screen["window"]) == expected


def test_a_corner_outside_the_window_counts_at_its_edge(screen):
    # As wide as the game, a bar reaches a little past its window.
    wide, window = Rect(48, 612, 804, 50), screen["window"]
    assert windows.is_clear(OURS, wide, window)
    # At its edge another window still counts.
    screen["other"] = Rect(849, 612, 10, 1)
    assert not windows.is_clear(OURS, wide, window)
    screen["other"] = Rect(850, 612, 10, 1)
    assert windows.is_clear(OURS, wide, window)


def test_a_corner_off_the_screen_is_not_covered(screen):
    window = screen["window"] = Rect(-50, 60, 800, 600)
    assert windows.is_clear(OURS, Rect(-20, 500, 300, 50), window)
    screen["other"] = Rect(279, 500, 1, 1)
    assert not windows.is_clear(OURS, Rect(-20, 500, 300, 50), window)


def test_a_window_without_a_place_is_not_clear(screen):
    assert not windows.is_clear(OURS, AREA, None)
    assert windows.find_window_over(OURS, AREA, False, None) == 0


CHILD, DESKTOP = 9, 10
SCREEN = Rect(0, 0, 1000, 700)


@pytest.fixture
def stack(monkeypatch):
    """What is on a screen, from the topmost window down, each at its place.

    Ours is above the area, which is on the bare desktop.
    """
    stack = [(OURS, Rect(50, 60, 800, 440)), (DESKTOP, SCREEN)]

    def find(point):
        for handle, rect in stack:
            if (
                rect.left <= point.x < rect.left + rect.width
                and rect.top <= point.y < rect.top + rect.height
            ):
                return handle
        return None

    def go_through(look, _):
        for handle, _ in stack:
            if handle != CHILD and not look(handle, 0):
                break

    monkeypatch.setattr(windows.user32, "WindowFromPoint", find)
    monkeypatch.setattr(
        windows.user32, "GetAncestor", lambda each, _: OURS if each == CHILD else each
    )
    monkeypatch.setattr(windows.user32, "EnumWindows", go_through)
    return stack


def test_the_bare_desktop_and_our_own_window_are_free(stack):
    assert windows.is_free(OURS, AREA)
    # Over the window itself, and over a part of it.
    assert windows.is_free(OURS, Rect(100, 100, 300, 50))
    stack.insert(0, (CHILD, Rect(60, 80, 700, 400)))
    assert windows.is_free(OURS, Rect(100, 100, 300, 50))
    # Partly over it, and partly over the desktop.
    assert windows.is_free(OURS, Rect(100, 480, 300, 50))


def test_a_window_behind_ours_does_not_count(stack):
    stack.insert(1, (OTHER, SCREEN))
    assert windows.is_free(OURS, AREA)
    # The same one in front of ours does.
    stack[:2] = reversed(stack[:2])
    assert not windows.is_free(OURS, AREA)


@pytest.mark.parametrize(
    ("other", "expected"),
    [
        # On a corner and on the middle, and nowhere else.
        (Rect(100, 500, 1, 1), False),
        (Rect(250, 525, 1, 1), False),
        # Over our window only.
        (Rect(50, 60, 800, 440), True),
    ],
)
def test_a_window_in_front_counts_on_a_corner_and_in_the_middle(stack, other, expected):
    stack.insert(0, (OTHER, other))
    assert windows.is_free(OURS, AREA) is expected


def test_one_in_front_counts_beside_one_behind(stack):
    stack.insert(1, (OTHER, Rect(0, 500, 300, 200)))
    assert windows.is_free(OURS, AREA)
    stack.insert(0, (OTHER + 100, Rect(390, 540, 100, 100)))
    assert not windows.is_free(OURS, AREA)


def test_what_is_off_every_screen_is_free(stack):
    # Right above the screen, and with its lower half on it.
    assert windows.is_free(OURS, Rect(100, -50, 300, 50))
    assert windows.is_free(OURS, Rect(100, -25, 300, 50))
    stack.insert(0, (OTHER, Rect(100, 24, 1, 1)))
    assert not windows.is_free(OURS, Rect(100, -25, 300, 50))


def test_nothing_is_free_for_a_window_that_is_gone(stack):
    del stack[0]
    assert not windows.is_free(OURS, AREA)


def test_finds_the_window_over_a_score_beside_the_picture(stack):
    # Our own window's place does not matter there.
    assert windows.find_window_over(OURS, AREA, True, None) == 0
    stack.insert(1, (OTHER, SCREEN))
    assert windows.find_window_over(OURS, AREA, True, None) == 0
    # The same one in front of ours.
    stack[:2] = reversed(stack[:2])
    assert windows.find_window_over(OURS, AREA, True, None) == OTHER


def test_one_that_closes_right_now_does_not_count_beside_the_picture(
    stack, monkeypatch
):
    monkeypatch.setattr(
        windows.user32, "GetAncestor", lambda each, _: None if each == OTHER else each
    )
    find = windows.user32.WindowFromPoint
    monkeypatch.setattr(
        windows.user32, "WindowFromPoint", lambda at: OTHER if at.x < 200 else find(at)
    )
    assert windows.is_free(OURS, AREA)
    assert windows.find_window_over(OURS, AREA, True, None) == 0


def test_nothing_is_free_once_all_windows_are_gone(stack, monkeypatch):
    # They close between the two questions.
    monkeypatch.setattr(windows.user32, "EnumWindows", lambda *_: None)
    assert not windows.is_free(OURS, AREA)
    assert windows.find_window_over(OURS, AREA, True, None) == DESKTOP


@pytest.mark.parametrize(("cloaked", "expected"), [(0, True), (2, False)])
def test_nothing_is_free_while_ours_is_on_another_virtual_desktop(
    stack, monkeypatch, cloaked, expected
):
    # Windows still lists it there, above the bare desktop.
    def tell(handle, what, value, _size):
        assert (handle, what) == (OURS, 14)
        value._obj.value = cloaked
        return 0

    monkeypatch.setattr(windows.dwmapi, "DwmGetWindowAttribute", tell)
    assert windows.is_free(OURS, AREA) is expected


def test_windows_tells_what_is_in_front(sheet):
    # Neither has a border, so each takes exactly the place it is given.
    game, other = (tk.Toplevel(sheet.root) for _ in range(2))
    try:
        for each, place in ((game, "300x200+80+80"), (other, "400x100+60+280")):
            each.overrideredirect(True)
            each.geometry(place)
            each.update()
        ours, theirs = (
            windows.user32.GetAncestor(each.winfo_id(), windows.GA_ROOT)
            for each in (game, other)
        )
        below = Rect(100, 290, 200, 50)
        put(theirs, windows.HWND_TOPMOST)
        put(ours, windows.HWND_TOPMOST)
        assert windows.is_free(ours, below)
        put(theirs, windows.HWND_TOPMOST)
        assert not windows.is_free(ours, below)
        assert windows.is_free(ours, Rect(100, 100, 200, 50))
    finally:
        game.destroy()
        other.destroy()


def test_a_window_that_its_program_hides_is_not_visible(sheet):
    window = tk.Toplevel(sheet.root)
    try:
        window.update()
        handle = windows.user32.GetAncestor(window.winfo_id(), windows.GA_ROOT)
        assert windows.is_visible(handle)
        window.withdraw()
        window.update()
        assert windows.is_open(handle)
        assert not windows.is_visible(handle)
    finally:
        window.destroy()


def test_a_window_that_lets_clicks_through_is_no_tool_window(sheet):
    # A recorder such as OBS does not offer a tool window, and Tk makes one of every
    # window without a border.
    window = tk.Toplevel(sheet.root)
    try:
        window.overrideredirect(True)
        window.update_idletasks()
        handle = windows.user32.GetAncestor(window.winfo_id(), windows.GA_ROOT)
        before = windows.user32.GetWindowLongW(handle, windows.GWL_EXSTYLE)
        assert before & windows.WS_EX_TOOLWINDOW
        windows.let_clicks_through(handle)
        style = windows.user32.GetWindowLongW(handle, windows.GWL_EXSTYLE)
        assert not style & windows.WS_EX_TOOLWINDOW
        # What it is for stays: the mouse goes through, and it never takes the focus.
        kept = (
            windows.WS_EX_TRANSPARENT | windows.WS_EX_LAYERED | windows.WS_EX_NOACTIVATE
        )
        assert style & kept == kept
    finally:
        window.destroy()


def test_knows_every_screen_without_its_taskbar():
    # What Windows itself says about the main screen.
    rect = wintypes.RECT()
    get_work_area = 0x30
    assert ctypes.windll.user32.SystemParametersInfoW(
        get_work_area, 0, ctypes.byref(rect), 0
    )
    main = Rect(rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top)
    assert main in windows.list_work_areas()


def test_the_whole_screen_holds_its_work_area():
    whole = windows.get_screen(0, 0)
    assert whole is not None
    [work] = [each for each in windows.list_work_areas() if each.left == each.top == 0]
    assert (whole.left, whole.top) == (0, 0)
    assert (work.width <= whole.width, work.height <= whole.height) == (True, True)


def test_a_point_off_every_screen_counts_for_the_nearest_one():
    far = windows.get_screen(-100_000, 0)
    assert far is not None
    assert far == windows.get_screen(far.left, far.top)


def test_no_screen_has_no_place(monkeypatch):
    monkeypatch.setattr(windows.user32, "GetMonitorInfoW", lambda *_: 0)
    assert windows.get_screen(0, 0) is None
    assert windows.list_work_areas() == []


SCREENS = [Rect(0, 0, 1920, 1040), Rect(1920, 0, 1920, 1040)]


@pytest.mark.parametrize(
    ("area", "expected"),
    [
        (Rect(100, 1000, 646, 40), True),  # ends on the taskbar's edge
        (Rect(100, 1000, 646, 41), False),
        (Rect(0, 500, 10, 10), True),
        (Rect(-1, 500, 10, 10), False),
        (Rect(3830, 0, 10, 10), True),
        (Rect(3831, 0, 10, 10), False),
        (Rect(5, 0, 10, 10), True),
        (Rect(5, -1, 10, 10), False),
        (Rect(1900, 100, 40, 40), True),  # across both screens
    ],
)
def test_room_is_all_of_it_on_the_screens_together(monkeypatch, area, expected):
    monkeypatch.setattr(windows, "list_work_areas", lambda: SCREENS)
    assert windows.is_on_screens(area) is expected


def test_without_a_screen_nothing_is_on_one(monkeypatch):
    monkeypatch.setattr(windows, "list_work_areas", lambda: [])
    assert not windows.is_on_screens(Rect(0, 0, 10, 10))


def test_a_gap_between_two_screens_is_no_room(monkeypatch):
    # One screen is lower than the other, so the corner below it belongs to none.
    screens = [Rect(0, 0, 1920, 1040), Rect(1920, 0, 1280, 720)]
    monkeypatch.setattr(windows, "list_work_areas", lambda: screens)
    assert windows.is_on_screens(Rect(1900, 680, 40, 40))
    assert not windows.is_on_screens(Rect(1900, 681, 40, 40))


def updates(monkeypatch) -> list:
    """Stand in for Windows; return what it is handed, each time."""
    handed = []

    def update(handle, info):
        info = info._obj
        dirty = info.dirty.contents if info.dirty else None
        handed.append(
            SimpleNamespace(
                handle=handle,
                source=info.source,
                size=(info.extent.contents.cx, info.extent.contents.cy),
                moves=bool(info.place),
                blend=info.blend.contents.value,
                flags=info.flags,
                dirty=dirty and (dirty.left, dirty.top, dirty.right, dirty.bottom),
            )
        )
        return 1

    monkeypatch.setattr(windows.user32, "UpdateLayeredWindowIndirect", update)
    return handed


def test_a_surface_hands_over_only_the_changed_part(monkeypatch):
    handed = updates(monkeypatch)
    surface = windows.Surface(40, 30)
    try:
        assert surface.show(7)
        assert surface.show(7, Rect(5, 6, 20, 10))
    finally:
        surface.close()
    whole, part = handed
    assert (whole.handle, whole.size, whole.dirty) == (7, (40, 30), None)
    # Its left, top, right and bottom edge.
    assert (part.handle, part.size, part.dirty) == (7, (40, 30), (5, 6, 25, 16))


def test_a_surface_is_solid_as_a_whole_and_never_moves_its_window(monkeypatch):
    handed = updates(monkeypatch)
    surface = windows.Surface(4, 3)
    try:
        surface.show(7)
    finally:
        surface.close()
    # Each pixel has its own opacity, and that of the whole window is 255.
    assert handed[0].blend == 0x01FF0000
    assert handed[0].flags == windows.ULW_ALPHA
    assert not handed[0].moves


def test_a_surface_keeps_its_picture_between_two_paints(monkeypatch):
    handed = updates(monkeypatch)
    surface = windows.Surface(40, 30)
    try:
        assert surface.pixels.shape == (30, 40, 4)
        assert surface.pixels.dtype == np.uint8
        assert not surface.pixels.any()
        address = surface.pixels.ctypes.data
        surface.pixels[2, 3] = (10, 20, 30, 40)
        surface.show(7)
        surface.show(7, Rect(0, 0, 4, 4))
        assert surface.pixels.ctypes.data == address
        assert tuple(surface.pixels[2, 3]) == (10, 20, 30, 40)
    finally:
        surface.close()
    assert handed[0].source == handed[1].source


def test_a_surface_that_windows_does_not_make_is_an_error(monkeypatch):
    monkeypatch.setattr(windows.gdi32, "CreateDIBSection", lambda *_: None)
    with pytest.raises(OSError, match="40 x 30"):
        windows.Surface(40, 30)


def test_a_closed_surface_has_no_picture():
    surface = windows.Surface(40, 30)
    surface.close()
    assert surface.pixels.size == 0
    # Twice is no error.
    surface.close()


@pytest.fixture
def layered(sheet):
    """A window of ours without a border that lets clicks through, 40 x 30 pixels."""
    window = tk.Toplevel(sheet.root)
    window.withdraw()
    window.overrideredirect(True)
    window.geometry("40x30+60+70")
    window.update_idletasks()
    handle = windows.user32.GetAncestor(window.winfo_id(), windows.GA_ROOT)
    windows.let_clicks_through(handle)
    yield window, handle
    window.destroy()


def test_a_real_window_takes_a_surface(layered):
    window, handle = layered
    surface = windows.Surface(40, 30)
    try:
        surface.pixels[...] = 128
        assert surface.show(handle)
        window.deiconify()
        window.update()
        assert windows.get_rect(handle) == Rect(60, 70, 40, 30)
        # And a part of it, once it is there.
        surface.pixels[5:10, 5:20] = 255
        assert surface.show(handle, Rect(5, 5, 15, 5))
        window.update()
        assert windows.get_rect(handle) == Rect(60, 70, 40, 30)
    finally:
        surface.close()


def test_moving_leaves_size_order_and_focus_alone(monkeypatch):
    moved = []
    monkeypatch.setattr(windows.user32, "SetWindowPos", lambda *a: moved.append(a))
    windows.move(7, 300, -20)
    # No new size, no new order, no focus, and no waiting for the window's program.
    assert moved == [(7, None, 300, -20, 0, 0, 0x1 | 0x4 | 0x10 | 0x4000)]


def test_a_real_window_moves_and_keeps_its_size(layered):
    window, handle = layered
    window.deiconify()
    window.update()
    front = windows.user32.GetForegroundWindow()
    windows.move(handle, 90, 100)
    window.update()
    assert windows.get_rect(handle) == Rect(90, 100, 40, 30)
    assert windows.user32.GetForegroundWindow() == front


def test_knows_the_drawing_area_of_a_window(sheet):
    window = tk.Toplevel(sheet.root)
    try:
        window.geometry("200x100+40+40")
        window.update()
        handle = windows.user32.GetAncestor(window.winfo_id(), windows.GA_ROOT)
        client, whole = windows.get_client(handle), windows.get_rect(handle)
        assert client is not None
        assert whole is not None
        assert (client.width, client.height) == (200, 100)
        assert whole.left <= client.left
        assert whole.top < client.top
        assert client.left + client.width <= whole.left + whole.width
        assert client.top + client.height <= whole.top + whole.height
    finally:
        window.destroy()


def test_a_window_that_is_gone_has_no_drawing_area():
    assert windows.get_client(0) is None


@pytest.mark.parametrize(
    ("told", "expected"),
    # Windows says 0 or 1 for "the usual one", whatever that is.
    [(144, 144), (60, 60), (2, 2), (1, 60), (0, 60), (None, 60)],
)
def test_tells_how_fast_the_monitor_is(monkeypatch, told, expected):
    asked = []

    def tell(device, number, mode):
        asked.append((device, number))
        if told is None:
            return 0
        mode._obj.dmDisplayFrequency = told
        return 1

    monkeypatch.setattr(windows.user32, "EnumDisplaySettingsW", tell)
    assert windows.get_refresh_rate(0, 0) == expected
    [(device, number)] = asked
    assert device.startswith("\\\\.\\DISPLAY")
    # The settings that are in use.
    assert number == -1


def test_a_monitor_that_is_not_told_has_the_usual_speed(monkeypatch):
    monkeypatch.setattr(windows.user32, "GetMonitorInfoW", lambda *_: 0)
    assert windows.USUAL_RATE == 60
    assert windows.get_refresh_rate(0, 0) == 60


def test_the_real_monitor_has_a_speed():
    assert windows.get_refresh_rate(0, 0) >= 2
