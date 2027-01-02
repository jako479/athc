"""`athc scorebug` — show a network-style score bug over a Front Page Sports
Football Pro '98 game, or over a video of one."""

from __future__ import annotations

from importlib.util import find_spec
from pathlib import Path

import click

from athc.cli import CONTEXT_SETTINGS, AthcCommand, league_option
from athc.console import console
from athc.errors import AthcError

# The \b line keeps Click from joining the examples into one line.
EXAMPLES = """Examples:

\b
  athc scorebug
  athc scorebug E:\\PNFL\\2047\\PNFL.lge
"""

# What the scorebug imports only when it first captures a window, or asks Chrome
# or Windows about a video. They are looked for, not imported: comtypes sets up
# the thread that imports it.
_IMPORTED_LATER = ("comtypes", "windows_capture", "winrt.windows.media.control")


@click.command(
    name="scorebug",
    cls=AthcCommand,
    context_settings=CONTEXT_SETTINGS,
    epilog=EXAMPLES,
)
@click.argument(
    "file",
    required=False,
    type=click.Path(path_type=Path),
    help=(
        "League's .lge file, for the teams' records (default: the league's .lge in "
        "'path' in league.toml)."
    ),
)
@league_option
@click.pass_context
def scorebug(ctx: click.Context, file: Path | None, league: str | None) -> None:
    """Show a network-style score bug over the game.

    Works on the game itself and on a video of a game on YouTube or in Discord.
    Every change has a keyboard shortcut, listed when it starts and set in
    scorebug.toml. Press Ctrl+C to stop.
    """
    if file is not None and league:
        ctx.fail("--league cannot be used with FILE.")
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
        league_file=file,
        league=league,
        progress=console.progress,
        warn=console.warn,
        warn_traced=lambda message: console.warn(message, exc_info=True),
        fail=console.fail,
        show=console.print,
    )
    console.result("Stopped.")
