"""What the scripts of this test share: its folder, its windows and what shows."""

import json
import os
import tempfile
import time
from ctypes import wintypes
from pathlib import Path
from typing import Any

from athc.scorebug import windows
from athc.scorebug.look import Look

FOLDER = Path(tempfile.gettempdir()) / "scorebug-ai-driven"
# What the scorebugs show, the shortcuts to press, and the programs the test started.
STATE, PRESSED, OWN = (FOLDER / name for name in ("state.json", "keys.txt", "own.txt"))
# In place of the user's own settings folder and log folder: the scorebug's settings
# file, and the run log.
CONFIG, LOGS = FOLDER / "config", FOLDER / "logs"
SETTINGS = CONFIG / "scorebug.toml"
LOG = LOGS / "athc-scorebug.log"
# For every script of the test, so that none of them reads or writes the user's own.
os.environ["ATHC_CONFIG_DIR"] = str(CONFIG)
os.environ["ATHC_LOG_DIR"] = str(LOGS)

NO_SIZE, NO_MOVE, NO_Z_ORDER, NO_ACTIVATE = 0x1, 0x2, 0x4, 0x10
TOPMOST, NOT_TOPMOST, BOTTOM = -1, -2, 1


def describe(look: Look) -> list[Any]:
    """Return all of a look that is remembered, for the style in use."""
    return [
        look.style,
        look.size,
        look.edge,
        look.logos,
        look.hide_at_snap,
        look.transparency,
    ]


def own_programs() -> set[int]:
    """Return the programs that the test started. It never touches any other's windows."""
    return {int(line) for line in OWN.read_text().split()} if OWN.exists() else set()


def scorebugs() -> dict[int, dict[str, Any]]:
    """Return what shows in each window of the test, by its number."""
    for _ in range(100):
        try:
            found = json.loads(STATE.read_text())
            break
        except (OSError, ValueError):
            time.sleep(0.01)  # it is just being replaced
    else:
        raise SystemExit("There is no state: start run_scorebug.py first.")
    if time.time() - found["at"] > 5:
        raise SystemExit("The scorebug is not running: start run_scorebug.py first.")
    own = own_programs()
    return {
        each["number"]: each for each in found["scorebugs"] if each["process"] in own
    }


def place(
    handle: int, left: int, top: int, size: tuple[int, int] | None = None
) -> None:
    """Move a window, and resize it if there is a size, without making it active."""
    flags = NO_Z_ORDER | NO_ACTIVATE | (0 if size else NO_SIZE)
    width, height = size or (0, 0)
    windows.user32.SetWindowPos(
        wintypes.HWND(handle), None, left, top, width, height, flags
    )


def raise_up(handle: int, *layers: int) -> None:
    """Put a window over the others, without making it the active one."""
    for layer in layers or (TOPMOST, NOT_TOPMOST):
        windows.user32.SetWindowPos(
            wintypes.HWND(handle),
            wintypes.HWND(layer),
            *(0, 0, 0, 0),
            NO_SIZE | NO_MOVE | NO_ACTIVATE,
        )
