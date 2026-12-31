"""`athc scorebug` — show a network-style score bug over a Front Page Sports
Football Pro '98 game, or over a video of one."""

from __future__ import annotations

from importlib.util import find_spec

import click

from athc.cli import CONTEXT_SETTINGS, AthcCommand
from athc.console import console
from athc.errors import AthcError

# The \b line keeps Click from joining the examples into one line.
EXAMPLES = """Examples:

\b
  athc scorebug
"""

# What the scorebug imports only when it first captures a window, asks Chrome
# for a video or reads a name. They are looked for, not imported: comtypes sets
# up the thread that imports it. Each part of winrt is a package of its own.
_IMPORTED_LATER = (
    "comtypes",
    "windows_capture",
    "winrt.windows.graphics.imaging",
    "winrt.windows.media.ocr",
    "winrt.windows.storage.streams",
)


@click.command(
    name="scorebug",
    cls=AthcCommand,
    context_settings=CONTEXT_SETTINGS,
    epilog=EXAMPLES,
)
def scorebug() -> None:
    """Show a network-style score bug over the game.

    Works on the game itself and on a video of a game on YouTube or in Discord.
    It has no options: every change has a keyboard shortcut, listed when it
    starts and set in scorebug.toml. Press Ctrl+C to stop.
    """
    try:
        # Lazy import: pulls in OpenCV and Tk only when the scorebug runs.
        from athc.scorebug.app import run

        for name in _IMPORTED_LATER:
            # A broken install fails here, not in the middle of a game.
            if find_spec(name) is None:
                raise ImportError(name=name)
    except ImportError as error:
        raise AthcError(
            f"Missing {error.name or 'a module'}. Reinstall athc."
        ) from error

    # Ctrl+C while it runs is the normal stop: the scorebug says so itself and
    # returns. Before that it is the usual interrupt, which the one place words.
    run(
        progress=console.progress,
        warn=console.warn,
        warn_traced=lambda message: console.warn(message, exc_info=True),
        fail=console.fail,
    )
    console.result("Stopped.")
