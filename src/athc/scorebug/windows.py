"""Find and follow another program's window, through the Windows API."""

import ctypes
from collections.abc import Callable
from ctypes import wintypes
from dataclasses import dataclass

import numpy as np

user32 = ctypes.WinDLL("user32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi")
gdi32 = ctypes.WinDLL("gdi32")
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

ENUM_PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.EnumWindows.argtypes = [ENUM_PROC, wintypes.LPARAM]
user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsIconic.argtypes = [wintypes.HWND]
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
user32.GetWindowThreadProcessId.argtypes = [
    wintypes.HWND,
    ctypes.POINTER(wintypes.DWORD),
]
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE,
    wintypes.DWORD,
    wintypes.LPWSTR,
    ctypes.POINTER(wintypes.DWORD),
]
CONSOLE_PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.DWORD)
kernel32.SetConsoleCtrlHandler.argtypes = [CONSOLE_PROC, wintypes.BOOL]
user32.WindowFromPoint.argtypes = [wintypes.POINT]
user32.WindowFromPoint.restype = wintypes.HWND
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetAncestor.restype = wintypes.HWND
user32.GetForegroundWindow.restype = wintypes.HWND
MONITOR_PROC = ctypes.WINFUNCTYPE(
    wintypes.BOOL,
    wintypes.HMONITOR,
    wintypes.HDC,
    ctypes.POINTER(wintypes.RECT),
    wintypes.LPARAM,
)
user32.EnumDisplayMonitors.argtypes = [
    wintypes.HDC,
    ctypes.c_void_p,
    MONITOR_PROC,
    wintypes.LPARAM,
]
user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
user32.MonitorFromPoint.restype = wintypes.HMONITOR
user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.c_void_p]
user32.EnumDisplaySettingsW.argtypes = [
    wintypes.LPCWSTR,
    wintypes.DWORD,
    ctypes.c_void_p,
]
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.LONG]
user32.SetWindowPos.argtypes = [
    wintypes.HWND,
    wintypes.HWND,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.UINT,
]
user32.SetProcessDpiAwarenessContext.argtypes = [wintypes.HANDLE]
user32.UpdateLayeredWindowIndirect.argtypes = [wintypes.HWND, ctypes.c_void_p]
# What Windows calls when something happened to a window, and what a thread of ours
# needs to wait for that.
WIN_EVENT_PROC = ctypes.WINFUNCTYPE(
    None,
    wintypes.HANDLE,
    wintypes.DWORD,
    wintypes.HWND,
    wintypes.LONG,
    wintypes.LONG,
    wintypes.DWORD,
    wintypes.DWORD,
)
user32.SetWinEventHook.argtypes = [
    wintypes.UINT,
    wintypes.UINT,
    wintypes.HMODULE,
    WIN_EVENT_PROC,
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.UINT,
]
user32.SetWinEventHook.restype = wintypes.HANDLE
user32.GetMessageW.argtypes = [
    ctypes.POINTER(wintypes.MSG),
    wintypes.HWND,
    wintypes.UINT,
    wintypes.UINT,
]
user32.PeekMessageW.argtypes = [*user32.GetMessageW.argtypes, wintypes.UINT]
user32.PostThreadMessageW.argtypes = [
    wintypes.DWORD,
    wintypes.UINT,
    wintypes.WPARAM,
    wintypes.LPARAM,
]
gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
gdi32.CreateCompatibleDC.restype = wintypes.HDC
gdi32.CreateDIBSection.argtypes = [
    wintypes.HDC,
    ctypes.c_void_p,
    wintypes.UINT,
    ctypes.POINTER(ctypes.c_void_p),
    wintypes.HANDLE,
    wintypes.DWORD,
]
gdi32.CreateDIBSection.restype = wintypes.HBITMAP
gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
gdi32.SelectObject.restype = wintypes.HGDIOBJ
gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
gdi32.DeleteDC.argtypes = [wintypes.HDC]
dwmapi.DwmGetWindowAttribute.argtypes = [
    wintypes.HWND,
    wintypes.DWORD,
    ctypes.c_void_p,
    wintypes.DWORD,
]

DWMWA_EXTENDED_FRAME_BOUNDS = 9
DWMWA_CLOAKED = 14
MAY_ASK_ITS_NAME = 0x1000
ERROR_ALREADY_EXISTS = 183
CTRL_CLOSE_EVENT = 2
GA_ROOT = 2
WINEVENT_OUTOFCONTEXT = 0
WM_QUIT = 0x12
MONITOR_DEFAULTTONEAREST = 2
# The settings that a monitor uses right now, and not one of those it could have.
ENUM_CURRENT_SETTINGS = -1
GWL_EXSTYLE = -20
WS_EX_TOPMOST = 0x8
WS_EX_TRANSPARENT = 0x20
WS_EX_TOOLWINDOW = 0x80
WS_EX_LAYERED = 0x80000
WS_EX_NOACTIVATE = 0x08000000
PER_MONITOR_AWARE_V2 = -4
HWND_TOPMOST = -1
# For SetWindowPos: keep the size and the place, and take no keys away.
ONLY_ORDER = 0x1 | 0x2 | 0x10
# And: keep the size and the order, take no keys away, and do not wait for the program
# that the window belongs to, which is another thread of ours.
ONLY_PLACE = 0x1 | 0x4 | 0x10 | 0x4000
ULW_ALPHA = 2
# Blend by each pixel's own opacity. The third byte is for the whole window: 255 is
# solid.
PER_PIXEL_BLEND = 0x01000000
OPAQUE = 255
# How many pictures a monitor shows each second if Windows does not tell. It says 0 or 1
# for the speed that the hardware starts with.
USUAL_RATE = 60
NO_RATES = (0, 1)


# What Windows calls when something happens to the terminal. Python would free it, were
# it not kept.
_console_handlers: list[object] = []


@dataclass(frozen=True)
class Rect:
    """A screen area in real pixels."""

    left: int
    top: int
    width: int
    height: int


def claim(name: str) -> bool:
    """Take a name that only one program at a time can have; tell whether it was free.

    Windows frees it when the program ends, even after a crash.
    """
    ctypes.set_last_error(0)
    handle = kernel32.CreateMutexW(None, False, name)
    if not handle:
        # Windows gives no access to that of a program with more rights.
        return False
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        kernel32.CloseHandle(handle)
        return False
    # It stays open on purpose: that is what holds the name.
    return True


def on_terminal_closed(do: Callable[[], None]) -> None:
    """Do something when the terminal of this program is closed, which ends it."""

    def handle(event: int) -> bool:
        if event == CTRL_CLOSE_EVENT:
            do()
        # It goes on to Python and Windows, as without this.
        return False

    handler = CONSOLE_PROC(handle)
    _console_handlers.append(handler)
    kernel32.SetConsoleCtrlHandler(handler, True)


def use_real_pixels() -> None:
    """Make every size and place be in real pixels, whatever the display scaling."""
    user32.SetProcessDpiAwarenessContext(wintypes.HANDLE(PER_MONITOR_AWARE_V2))


def get_title(handle: int) -> str:
    """Return the window's title, empty if it is gone."""
    text = ctypes.create_unicode_buffer(user32.GetWindowTextLengthW(handle) + 1)
    user32.GetWindowTextW(handle, text, len(text))
    return text.value


def get_process(handle: int) -> int:
    """Return the number of the running program a window belongs to, 0 if it is gone."""
    process_id = wintypes.DWORD()
    user32.GetWindowThreadProcessId(handle, ctypes.byref(process_id))
    return process_id.value


def is_in_front(handle: int) -> bool:
    """Tell whether the window, or another one of its program, gets the keys."""
    front = user32.GetForegroundWindow()
    # For a moment, while another window comes to the front, there is none.
    return front is not None and get_process(front) == get_process(handle)


def is_active(handle: int) -> bool:
    """Tell whether this very window gets the keys, and not another one of its program,
    as a second window of the same browser."""
    return user32.GetForegroundWindow() == handle


def get_program(handle: int) -> str:
    """Return the name of the program a window belongs to, empty if not known."""
    process = kernel32.OpenProcess(MAY_ASK_ITS_NAME, False, get_process(handle))
    if not process:
        return ""
    try:
        path = ctypes.create_unicode_buffer(1024)
        length = wintypes.DWORD(len(path))
        if not kernel32.QueryFullProcessImageNameW(
            process, 0, path, ctypes.byref(length)
        ):
            return ""
        return path.value.rsplit("\\", 1)[-1]
    finally:
        kernel32.CloseHandle(process)


def list_windows() -> list[int]:
    """Return the windows on the desktop, the one used last first."""
    found: list[int] = []

    def check(handle: int, _: int) -> bool:
        if user32.IsWindowVisible(handle) and not user32.IsIconic(handle):
            found.append(handle)
        return True

    user32.EnumWindows(ENUM_PROC(check), 0)
    return found


def is_open(handle: int) -> bool:
    """Tell whether the window still exists."""
    return bool(user32.IsWindow(handle))


def is_visible(handle: int) -> bool:
    """Tell whether the window is not hidden by its program, as in the tray or right
    before it closes. A minimized or covered one counts as visible."""
    return bool(user32.IsWindowVisible(handle))


def get_rect(handle: int) -> Rect | None:
    """Return the area the window's capture shows; None while it is minimized."""
    if user32.IsIconic(handle):
        return None
    rect = wintypes.RECT()
    failed = dwmapi.DwmGetWindowAttribute(
        handle, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(rect), ctypes.sizeof(rect)
    )
    if failed:
        return None
    return Rect(rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top)


def get_client(handle: int) -> Rect | None:
    """Return the area a window draws in, without its frame and its title bar; None
    if there is none, as while it is minimized."""
    size, corner = wintypes.RECT(), wintypes.POINT(0, 0)
    if not user32.GetClientRect(handle, ctypes.byref(size)):
        return None
    if not user32.ClientToScreen(handle, ctypes.byref(corner)):
        return None
    if not size.right or not size.bottom:
        return None
    return Rect(corner.x, corner.y, size.right, size.bottom)


class _MonitorInfo(ctypes.Structure):
    _fields_ = (
        ("size", wintypes.DWORD),
        ("whole", wintypes.RECT),
        ("work", wintypes.RECT),
        ("flags", wintypes.DWORD),
    )


def _ask_about_screen(monitor: int) -> _MonitorInfo | None:
    """Return what Windows knows about a screen, None if it does not tell."""
    info = _MonitorInfo(ctypes.sizeof(_MonitorInfo))
    if not user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
        return None
    return info


def _to_rect(rect: wintypes.RECT) -> Rect:
    return Rect(rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top)


def list_work_areas() -> list[Rect]:
    """Return every screen without its taskbar."""
    found: list[Rect] = []

    def add(monitor: int, _context: int, _place: object, _: int) -> bool:
        info = _ask_about_screen(monitor)
        if info is not None:
            found.append(_to_rect(info.work))
        return True

    user32.EnumDisplayMonitors(None, None, MONITOR_PROC(add), 0)
    return found


def is_on_screens(area: Rect) -> bool:
    """Tell whether all of an area lies on the screens together, without their
    taskbars. It may lie across two of them."""
    screens = list_work_areas()
    right, bottom = area.left + area.width, area.top + area.height
    # The screens' edges cut the area into pieces, each of which is on a screen as a
    # whole or not at all. So one point of each piece tells.
    columns = {area.left, right}
    rows = {area.top, bottom}
    for each in screens:
        columns.update(x for x in (each.left, each.left + each.width) if area.left < x)
        rows.update(y for y in (each.top, each.top + each.height) if area.top < y)

    def is_on_one(x: int, y: int) -> bool:
        return any(
            each.left <= x < each.left + each.width
            and each.top <= y < each.top + each.height
            for each in screens
        )

    return bool(screens) and all(
        is_on_one(x, y)
        for x in sorted(columns)
        if x < right
        for y in sorted(rows)
        if y < bottom
    )


def get_screen(x: int, y: int) -> Rect | None:
    """Return the whole screen with this point, or the nearest one; None if Windows
    does not tell."""
    monitor = user32.MonitorFromPoint(wintypes.POINT(x, y), MONITOR_DEFAULTTONEAREST)
    info = _ask_about_screen(monitor)
    return None if info is None else _to_rect(info.whole)


class _NamedMonitorInfo(ctypes.Structure):
    """The same with the name of its device."""

    _fields_ = (*_MonitorInfo._fields_, ("device", wintypes.WCHAR * 32))


class _DisplayMode(ctypes.Structure):
    """Windows' DEVMODEW, by its own names, as far as it is about displays."""

    _fields_ = (
        ("dmDeviceName", wintypes.WCHAR * 32),
        ("dmSpecVersion", wintypes.WORD),
        ("dmDriverVersion", wintypes.WORD),
        ("dmSize", wintypes.WORD),
        ("dmDriverExtra", wintypes.WORD),
        ("dmFields", wintypes.DWORD),
        ("dmPosition", wintypes.POINT),
        ("dmDisplayOrientation", wintypes.DWORD),
        ("dmDisplayFixedOutput", wintypes.DWORD),
        ("for_printers", wintypes.SHORT * 5),
        ("dmFormName", wintypes.WCHAR * 32),
        ("dmLogPixels", wintypes.WORD),
        ("dmBitsPerPel", wintypes.DWORD),
        ("dmPelsWidth", wintypes.DWORD),
        ("dmPelsHeight", wintypes.DWORD),
        ("dmDisplayFlags", wintypes.DWORD),
        ("dmDisplayFrequency", wintypes.DWORD),
        ("for_colors_and_panning", wintypes.DWORD * 8),
    )


def get_refresh_rate(x: int, y: int) -> int:
    """Return how many pictures each second the monitor with this point shows, or the
    nearest one."""
    monitor = user32.MonitorFromPoint(wintypes.POINT(x, y), MONITOR_DEFAULTTONEAREST)
    info = _NamedMonitorInfo(ctypes.sizeof(_NamedMonitorInfo))
    if not user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
        return USUAL_RATE
    mode = _DisplayMode(dmSize=ctypes.sizeof(_DisplayMode))
    if not user32.EnumDisplaySettingsW(
        info.device, ENUM_CURRENT_SETTINGS, ctypes.byref(mode)
    ):
        return USUAL_RATE
    rate = mode.dmDisplayFrequency
    return USUAL_RATE if rate in NO_RATES else rate


def is_uncovered(handle: int, x: int, y: int) -> bool:
    """Tell whether the window is the one seen at this point of the screen."""
    at_point = user32.WindowFromPoint(wintypes.POINT(x, y))
    return at_point == handle or user32.GetAncestor(at_point, GA_ROOT) == handle


def is_clear(handle: int, area: Rect, window: Rect | None) -> bool:
    """Tell whether no other window lies on a corner of this area or on its middle.

    The window's own place is given, None if it has none. The area may reach a little
    out of the window, as a bar that is as wide as the game does. There, the nearest
    place inside the window counts.
    """
    return window is not None and not _find_covering(handle, area, window)


def find_window_over(
    handle: int, area: Rect, is_beside: bool, window: Rect | None
) -> int:
    """Return the window that lies on a corner of this area or on its middle, 0 if there
    is none.

    It is looked for as is_free does if the area may be beside the window, else as
    is_clear does, by the window's own place.
    """
    if is_beside:
        return _find_in_front(handle, area)
    return 0 if window is None else _find_covering(handle, area, window)


def _find_covering(handle: int, area: Rect, window: Rect) -> int:
    """Return the window seen in place of this one, whose own place is given; 0 if there
    is none."""
    for x, y in _find_points(area):
        x = max(window.left, min(x, window.left + window.width - 1))
        y = max(window.top, min(y, window.top + window.height - 1))
        other = _find_other(handle, x, y)
        if other:
            return other
    return 0


def _find_other(handle: int, x: int, y: int) -> int:
    """Return the window seen at this point, 0 if it is this one."""
    at_point = user32.WindowFromPoint(wintypes.POINT(x, y))
    # Off the screen there is no window at all.
    if at_point is None or at_point == handle:
        return 0
    # One that closes right now belongs to none any more, but still is another one.
    root = user32.GetAncestor(at_point, GA_ROOT) or at_point
    return 0 if root == handle else root


def _find_points(area: Rect) -> tuple[tuple[int, int], ...]:
    """Return the four corners of an area and its middle."""
    left, right = area.left, area.left + area.width - 1
    top, bottom = area.top, area.top + area.height - 1
    middle = area.left + area.width // 2, area.top + area.height // 2
    return (left, top), (right, top), (left, bottom), (right, bottom), middle


def is_free(handle: int, area: Rect) -> bool:
    """Tell whether no window in front of this one lies on a corner of this area or on
    its middle.

    The area may be anywhere, also beside the window. What is behind it there, such as
    the desktop, does not count. Nothing is free while the window is out of sight on
    another virtual desktop.
    """
    return not is_cloaked(handle) and not _find_in_front(handle, area)


def _find_in_front(handle: int, area: Rect) -> int:
    """Return the topmost window seen in this area, 0 if this one is above them all."""
    others = {_find_other(handle, x, y) for x, y in _find_points(area)} - {0}
    if not others:
        return 0
    topmost = _find_topmost(handle, *others)
    if topmost == handle:
        return 0
    # All of them can be gone by now, and this one too.
    return topmost or others.pop()


def is_cloaked(handle: int) -> bool:
    """Tell whether Windows hides the window, though it counts as shown: it does so on
    every virtual desktop but the window's own."""
    cloaked = wintypes.DWORD()
    dwmapi.DwmGetWindowAttribute(
        handle, DWMWA_CLOAKED, ctypes.byref(cloaked), ctypes.sizeof(cloaked)
    )
    return bool(cloaked.value)


def _find_topmost(*handles: int) -> int:
    """Return which of these windows is above the others, 0 if all are gone."""
    topmost = 0

    def look(found: int, _: int) -> bool:
        nonlocal topmost
        if found in handles:
            topmost = found
        return not topmost

    # Windows goes through them from the topmost one down.
    user32.EnumWindows(ENUM_PROC(look), 0)
    return topmost


def keep_above(handle: int, other: int) -> None:
    """Put our window back above this one, if that is always on top too and went first.

    That is how a full-screen game can be, which every click in it puts first.
    """
    if not user32.GetWindowLongW(other, GWL_EXSTYLE) & WS_EX_TOPMOST:
        return
    if _find_topmost(handle, other) == other:
        user32.SetWindowPos(handle, HWND_TOPMOST, 0, 0, 0, 0, ONLY_ORDER)


def let_clicks_through(handle: int) -> None:
    """Make a window ignore the mouse and never take focus.

    One that never takes focus stays off the taskbar too, by Windows' own rule.
    """
    style = user32.GetWindowLongW(handle, GWL_EXSTYLE)
    style |= WS_EX_TRANSPARENT | WS_EX_LAYERED | WS_EX_NOACTIVATE
    # A recorder such as OBS does not offer a window that is marked as a tool window,
    # and Tk marks every window without a border that way.
    style &= ~WS_EX_TOOLWINDOW
    user32.SetWindowLongW(handle, GWL_EXSTYLE, style)


class _BitmapInfo(ctypes.Structure):
    _fields_ = (
        ("size", wintypes.DWORD),
        ("width", wintypes.LONG),
        ("height", wintypes.LONG),
        ("planes", wintypes.WORD),
        ("bits", wintypes.WORD),
        ("unused", wintypes.DWORD * 6),
    )


class _Update(ctypes.Structure):
    """What UpdateLayeredWindowIndirect takes."""

    _fields_ = (
        ("size", wintypes.DWORD),
        ("screen", wintypes.HDC),
        ("place", ctypes.POINTER(wintypes.POINT)),
        ("extent", ctypes.POINTER(wintypes.SIZE)),
        ("source", wintypes.HDC),
        ("corner", ctypes.POINTER(wintypes.POINT)),
        ("key", wintypes.COLORREF),
        ("blend", ctypes.POINTER(wintypes.DWORD)),
        ("flags", wintypes.DWORD),
        ("dirty", ctypes.POINTER(wintypes.RECT)),
    )


class Surface:
    """The picture of a see-through window, kept between two paints.

    The window must let clicks through already, which makes it a layered one.
    """

    def __init__(self, width: int, height: int) -> None:
        self.width, self.height = width, height
        # A negative height means the rows go from top to bottom.
        info = _BitmapInfo(ctypes.sizeof(_BitmapInfo), width, -height, 1, 32)
        data = ctypes.c_void_p()
        self._memory = gdi32.CreateCompatibleDC(None)
        self._bitmap = gdi32.CreateDIBSection(
            self._memory, ctypes.byref(info), 0, ctypes.byref(data), None, 0
        )
        if not self._bitmap or not data.value:
            gdi32.DeleteDC(self._memory)
            raise OSError(f"Windows gave no picture of {width} x {height} pixels.")
        self._before = gdi32.SelectObject(self._memory, self._bitmap)
        # Blue, green, red and alpha of each pixel, the colors times the alpha. It is
        # Windows' own memory, so whatever is written here is in the picture at once.
        memory = (ctypes.c_ubyte * (width * height * 4)).from_address(data.value)
        self.pixels = np.ctypeslib.as_array(memory).reshape(height, width, 4)

    def show(self, handle: int, changed: Rect | None = None) -> bool:
        """Hand it to Windows as the window's whole content; with `changed`, only that
        part of it, which is all that Windows then takes over.

        The window gets the picture's size and stays where it is. Returns whether
        Windows took it.
        """
        size, corner = wintypes.SIZE(self.width, self.height), wintypes.POINT(0, 0)
        blend = wintypes.DWORD(PER_PIXEL_BLEND | OPAQUE << 16)
        update = _Update(ctypes.sizeof(_Update))
        update.extent, update.source = ctypes.pointer(size), self._memory
        update.corner, update.blend = ctypes.pointer(corner), ctypes.pointer(blend)
        update.flags = ULW_ALPHA
        if changed is not None:
            right, bottom = changed.left + changed.width, changed.top + changed.height
            dirty = wintypes.RECT(changed.left, changed.top, right, bottom)
            update.dirty = ctypes.pointer(dirty)
        return bool(user32.UpdateLayeredWindowIndirect(handle, ctypes.byref(update)))

    def close(self) -> None:
        """Give the picture back to Windows."""
        if not self._bitmap:
            return
        # Its memory is gone with it.
        self.pixels = np.zeros((0, 0, 4), np.uint8)
        gdi32.SelectObject(self._memory, self._before)
        gdi32.DeleteObject(self._bitmap)
        gdi32.DeleteDC(self._memory)
        self._bitmap = None


def move(handle: int, left: int, top: int) -> None:
    """Move a window without changing its size, its order or the focus."""
    user32.SetWindowPos(handle, None, left, top, 0, 0, ONLY_PLACE)
