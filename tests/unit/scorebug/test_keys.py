"""The keyboard shortcuts, without pressing any."""

import time

import pytest

from athc.scorebug import keys
from athc.scorebug.keys import read_shortcut
from athc.scorebug.windows import user32

ALT, CTRL, SHIFT, WIN = 1, 2, 4, 8


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("Ctrl+Alt+S", [(CTRL | ALT, 0x53)]),
        ("ctrl + alt + 0", [(CTRL | ALT, 0x30)]),
        ("Ctrl+Alt+Up", [(CTRL | ALT, 0x26)]),
        ("Win+Shift+PageUp", [(WIN | SHIFT, 0x21)]),
        ("F1", [(0, 0x70)]),
        ("Shift+F24", [(SHIFT, 0x87)]),
        ("Ctrl+Minus", [(CTRL, 0xBD), (CTRL, 0x6D)]),
        ("Ctrl+Plus", [(CTRL, 0xBB), (CTRL, 0x6B), (CTRL | SHIFT, 0xBB)]),
        ("Ctrl+Shift+Plus", [(CTRL | SHIFT, 0xBB), (CTRL | SHIFT, 0x6B)]),
    ],
)
def test_reads_a_shortcut(text, found):
    assert read_shortcut(text) == found


@pytest.mark.parametrize("text", ["Shift+S", "Ctrl", "Ctrl+", "Ctrl+Alt+F0", "F25"])
def test_refuses_what_is_no_shortcut_or_ordinary_typing(text):
    assert read_shortcut(text) is None


def test_collects_what_was_pressed_in_order():
    shortcuts = keys.Shortcuts(keys.USUAL)
    shortcuts.start()
    try:
        assert shortcuts.pressed() == []
        expected = [
            keys.NEXT_STYLE,
            keys.NEXT_LOGO,
            *[keys.BIGGER] * 3,
            *[keys.SMALLER] * 2,
            keys.POSITION,
            keys.NORMAL,
            keys.HIDE_AT_SNAP,
            keys.TRANSPARENCY,
        ]
        for number in range(len(expected)):
            # What Windows sends for a shortcut.
            user32.PostThreadMessageW(shortcuts._thread_id, keys.WM_HOTKEY, number, 0)
        pressed, end = [], time.monotonic() + 5
        while len(pressed) < len(expected) and time.monotonic() < end:
            pressed += shortcuts.pressed()
        assert pressed == expected
        assert shortcuts.pressed() == []
    finally:
        shortcuts.stop()
    assert not shortcuts._thread.is_alive()


def test_v_is_for_the_position_and_t_for_transparent():
    assert keys.USUAL[keys.POSITION] == "Ctrl+Alt+V"
    assert keys.USUAL[keys.TRANSPARENCY] == "Ctrl+Alt+T"
    # Volume programs have the arrows.
    arrows = "Up", "Down", "Left", "Right"
    assert not any(text.endswith(arrows) for text in keys.USUAL.values())
    assert not set(keys.GONE) & set(keys.USUAL)


def test_only_what_goes_step_by_step_repeats_while_held_down(monkeypatch):
    asked = []

    class Windows:
        """What Windows is asked for, without really asking."""

        GetMessageW = staticmethod(lambda *_: 0)

        @staticmethod
        def RegisterHotKey(_window, number, modifiers, _key):
            asked.append((number, modifiers))
            return 1

    monkeypatch.setattr(keys, "user32", Windows)
    shortcuts = keys.Shortcuts(keys.USUAL)
    shortcuts._listen()
    repeats = {
        shortcuts._actions[number]
        for number, modifiers in asked
        if not modifiers & keys.MOD_NOREPEAT
    }
    assert repeats == {keys.BIGGER, keys.SMALLER, keys.TRANSPARENCY}


def test_tells_which_shortcuts_are_taken():
    chosen = {keys.NEXT_STYLE: "Ctrl+Alt+Shift+F9", keys.BIGGER: "Ctrl+Alt+Shift+F10"}
    first, second = keys.Shortcuts(chosen), keys.Shortcuts(chosen)
    first.start()
    try:
        second.start()
        second.stop()
        assert first.taken == []
        assert second.taken == list(chosen.values())
    finally:
        first.stop()


def test_a_shortcut_is_there_when_its_news_comes():
    shortcuts, found = keys.Shortcuts(keys.USUAL), []
    shortcuts.on_news = lambda: found.append(shortcuts.pressed())
    shortcuts.start()
    try:
        user32.PostThreadMessageW(shortcuts._thread_id, keys.WM_HOTKEY, 1, 0)
        # Anything else that the thread hears is none.
        user32.PostThreadMessageW(shortcuts._thread_id, keys.WM_HOTKEY + 1, 0, 0)
        end = time.monotonic() + 5
        while not found and time.monotonic() < end:
            time.sleep(0.001)
    finally:
        shortcuts.stop()
    assert found == [[keys.NEXT_LOGO]]
