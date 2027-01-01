"""Run the real `athc scorebug` for the test on real windows, and keep noting what it
shows.

Its settings and its log are in the test's folder, never the user's own: desk.py sees
to that. It also takes shortcuts from a file, and gets them by the same message that
Windows sends for a key.
"""

import json
import shutil
import sys
import threading
import time
from typing import Any

from desk import CONFIG, FOLDER, LOGS, PRESSED, STATE, describe

from athc.cli.scorebug import scorebug
from athc.scorebug import app, keys, windows
from athc.scorebug.scorebug import Scorebug
from athc.scorebug.sources import GAME

NOTE_EVERY = 0.1

apps: list[app.App] = []


class NotedApp(app.App):
    """The real one, which the notes are taken from."""

    def __init__(self, *look: Any) -> None:
        super().__init__(*look)
        apps.append(self)


def tell(each: Scorebug) -> dict[str, Any]:
    """Return all that the test wants to know of one window's scorebug."""
    source = each.watcher
    # The score bug has no window of its own: where it is drawn in the one window.
    last = each.last if each.overlay.visible else None
    area = None if last is None else each.overlay.area(*last)
    number, _, process = each.tag.partition(", process ")
    return {
        "number": int(number),
        "process": int(process),
        "handle": each.handle,
        # Whether it is the game's own window, and no video of a game.
        "itself": source is not None and source.video == GAME,
        "video": source.video if source else "",
        "game": each.has_game,
        "active": each.is_active,
        "visible": each.overlay.visible,
        "score": str(source.display) if source and source.display else "",
        "area": [area.left, area.top, area.width, area.height] if area else None,
        "look": describe(each.look),
    }


def press(running: app.App, action: str) -> None:
    """Press a shortcut, as Windows does for a real key."""
    shortcuts = running.shortcuts
    if shortcuts is not None:
        number = shortcuts._actions.index(action)
        keys.user32.PostThreadMessageW(shortcuts._thread_id, keys.WM_HOTKEY, number, 0)


def take_notes() -> None:
    """Write down what shows, and press what the file says, until the end."""
    done = 0
    while True:
        time.sleep(NOTE_EVERY)
        if not apps:
            continue
        running = apps[0]
        try:
            found = [tell(each) for each in list(running.scorebugs.values())]
            fresh = STATE.with_suffix(".new")
            fresh.write_text(json.dumps({"at": time.time(), "scorebugs": found}))
            fresh.replace(STATE)
            lines = PRESSED.read_text().splitlines()
        except (OSError, RuntimeError):
            continue  # the test reads it right now, or a window just closed
        for action in lines[done:]:
            press(running, action)
        done = len(lines)


if __name__ == "__main__":
    FOLDER.mkdir(exist_ok=True)
    if "--fresh" in sys.argv:
        for each in (CONFIG, LOGS):
            shutil.rmtree(each, ignore_errors=True)
    PRESSED.write_text("")
    app.App = NotedApp
    # It may run beside the user's own scorebug.
    windows.claim = lambda name: True
    threading.Thread(target=take_notes, daemon=True).start()
    # The command itself: its console lines show here, and the test's athc-scorebug.log
    # has all of them, the scores too.
    scorebug(args=[], prog_name="athc scorebug")
