"""Keyboard shortcuts that work whatever window is in front."""

import ctypes
import threading
from collections.abc import Callable
from ctypes import wintypes
from queue import Empty, SimpleQueue
from string import ascii_lowercase as LETTERS
from string import digits as DIGITS

from athc.scorebug.windows import user32

kernel32 = ctypes.WinDLL("kernel32")
user32.RegisterHotKey.argtypes = [
    wintypes.HWND,
    ctypes.c_int,
    wintypes.UINT,
    wintypes.UINT,
]
user32.GetMessageW.argtypes = [
    ctypes.POINTER(wintypes.MSG),
    wintypes.HWND,
    wintypes.UINT,
    wintypes.UINT,
]
user32.PostThreadMessageW.argtypes = [
    wintypes.DWORD,
    wintypes.UINT,
    wintypes.WPARAM,
    wintypes.LPARAM,
]

# Holding the key down counts only once.
MOD_NOREPEAT = 0x4000
MOD_SHIFT = 0x4
MODIFIERS = {"alt": 0x1, "ctrl": 0x2, "shift": MOD_SHIFT, "win": 0x8}
WM_QUIT = 0x12
WM_HOTKEY = 0x312

NEXT_STYLE, NEXT_LOGO = "next_style", "next_logo"
BIGGER, SMALLER = "bigger", "smaller"
POSITION, NORMAL = "position", "normal"
HIDE_AT_SNAP = "hide_at_snap"
TRANSPARENCY = "transparency"
USUAL = {
    NEXT_STYLE: "Ctrl+Alt+S",
    NEXT_LOGO: "Ctrl+Alt+L",
    BIGGER: "Ctrl+Alt+Plus",
    SMALLER: "Ctrl+Alt+Minus",
    POSITION: "Ctrl+Alt+V",
    NORMAL: "Ctrl+Alt+0",
    HIDE_AT_SNAP: "Ctrl+Alt+H",
    TRANSPARENCY: "Ctrl+Alt+T",
}
WHAT_THEY_DO = {
    NEXT_STYLE: "Cycle through styles",
    NEXT_LOGO: "Cycle through logos",
    BIGGER: "Increase size",
    SMALLER: "Decrease size",
    POSITION: "Cycle through vertical positions",
    NORMAL: "Reset size and position",
    HIDE_AT_SNAP: "Show or hide during gameplay",
    TRANSPARENCY: "Set transparency over the scoreboard",
}
# What each one changes, as a warning names it.
WHAT_THEY_CHANGE = {
    NEXT_STYLE: ("style",),
    NEXT_LOGO: ("logos",),
    BIGGER: ("size",),
    SMALLER: ("size",),
    POSITION: ("position",),
    NORMAL: ("size", "position"),
    HIDE_AT_SNAP: ("gameplay visibility",),
    TRANSPARENCY: ("transparency",),
}
# These go step by step, so they go on while the key is held down.
REPEATS = (BIGGER, SMALLER, TRANSPARENCY)
# Shortcuts that are gone. A settings file from before may still have them.
GONE = (
    "show_on_scoreboard",
    "use_field_clocks",
    "ignore_field_clocks",
    "top_or_bottom",
    "up",
    "down",
    "left",
    "right",
    # It had the key that the position has now.
    "scoreboard_visibility",
)
# Windows' numbers for the keys. Plus and minus are also on the number pad.
FUNCTION_KEYS = {f"f{number}": (0x6F + number,) for number in range(1, 25)}
KEYS = {
    **{character: (ord(character.upper()),) for character in LETTERS + DIGITS},
    **FUNCTION_KEYS,
    "plus": (0xBB, 0x6B),
    "minus": (0xBD, 0x6D),
    "pageup": (0x21,),
    "pagedown": (0x22,),
    "end": (0x23,),
    "home": (0x24,),
    "left": (0x25,),
    "up": (0x26,),
    "right": (0x27,),
    "down": (0x28,),
    "insert": (0x2D,),
    "delete": (0x2E,),
}


def name_changes(actions: list[str]) -> str:
    """Return what these shortcuts change, each thing once: "style and size"."""
    things = [thing for action in actions for thing in WHAT_THEY_CHANGE[action]]
    *first, last = dict.fromkeys(things)
    return f"{', '.join(first)} and {last}" if first else last


def read_shortcut(text: str) -> list[tuple[int, int]] | None:
    """Return the modifiers and key numbers of a text such as "Ctrl+Alt+S".

    None if it is no shortcut, or one that would get in the way of typing.
    """
    *held, key = text.lower().replace(" ", "").split("+")
    if key not in KEYS or not all(name in MODIFIERS for name in held):
        return None
    if key not in FUNCTION_KEYS and not {"ctrl", "alt", "win"} & set(held):
        return None
    modifiers = 0
    for name in held:
        modifiers |= MODIFIERS[name]
    found = [(modifiers, number) for number in KEYS[key]]
    if key == "plus" and not modifiers & MOD_SHIFT:
        # The plus is the upper sign on its key, so some will hold Shift.
        found.append((modifiers | MOD_SHIFT, KEYS[key][0]))
    return found


class Shortcuts:
    """Collects the shortcuts pressed until somebody asks for them."""

    def __init__(self, chosen: dict[str, str]) -> None:
        self._chosen = chosen
        # Called after one was pressed, on the thread that listens.
        self.on_news: Callable[[], None] = lambda: None
        # What each of Windows' numbers for our shortcuts stands for.
        self._actions: list[str] = []
        self._pressed: SimpleQueue[str] = SimpleQueue()
        self._ready = threading.Event()
        self._thread_id = 0
        # Shortcuts that something else already uses.
        self.taken: list[str] = []
        # Windows tells the thread that asked, and Tk would drop such messages.
        self._thread = threading.Thread(target=self._listen, daemon=True)

    def start(self) -> None:
        """Ask Windows for the shortcuts."""
        self._thread.start()
        self._ready.wait()

    def stop(self) -> None:
        """Give the shortcuts back."""
        user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
        self._thread.join(1)

    def pressed(self) -> list[str]:
        """Return what was asked for since the last call, in order."""
        actions = []
        while True:
            try:
                actions.append(self._pressed.get_nowait())
            except Empty:
                return actions

    def _listen(self) -> None:
        self._thread_id = kernel32.GetCurrentThreadId()
        for action, text in self._chosen.items():
            once = 0 if action in REPEATS else MOD_NOREPEAT
            for place, (modifiers, key) in enumerate(read_shortcut(text) or []):
                number = len(self._actions)
                self._actions.append(action)
                free = user32.RegisterHotKey(None, number, modifiers | once, key)
                # The first is the one it is named after.
                if not free and place == 0:
                    self.taken.append(text)
        self._ready.set()
        message = wintypes.MSG()
        # Windows drops the shortcuts by itself when this thread ends.
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == WM_HOTKEY:
                self._pressed.put(self._actions[message.wParam])
                self.on_news()
