"""`athc config path` -- print the path of a settings file."""

from __future__ import annotations

import click

from athc.cli import CONTEXT_SETTINGS, league_option
from athc.cli.config import KEYWORD_HELP, config, keyword_callback, settings_file
from athc.console import console

EXAMPLES = """Examples:

\b
  athc config path
  athc config path gameplan
"""


@config.command(name="path", context_settings=CONTEXT_SETTINGS, epilog=EXAMPLES)
@click.argument("keyword", required=False, callback=keyword_callback, help=KEYWORD_HELP)
@league_option
def path(keyword: str | None, league: str | None) -> None:
    """Print the path of a settings file.

    The file need not exist yet.
    """
    console.print(str(settings_file(keyword, league)))
