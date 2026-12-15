"""`athc config reveal` -- show a settings file in File Explorer."""

from __future__ import annotations

import click

from athc.cli import CONTEXT_SETTINGS, league_option
from athc.cli.config import KEYWORD_HELP, config, keyword_callback, settings_file

EXAMPLES = """Examples:

\b
  athc config reveal
  athc config reveal scheduler
"""


@config.command(name="reveal", context_settings=CONTEXT_SETTINGS, epilog=EXAMPLES)
@click.argument("keyword", required=False, callback=keyword_callback, help=KEYWORD_HELP)
@league_option
def reveal(keyword: str | None, league: str | None) -> None:
    """Show a settings file in File Explorer.

    Selects the file, or opens its folder when the file is missing.
    """
    path = settings_file(keyword, league)
    folder = path.parent
    folder.mkdir(parents=True, exist_ok=True)  # the settings folder, on a first run
    if path.exists():
        click.launch(str(path), locate=True)  # select the file in Explorer
    else:
        click.launch(str(folder))
