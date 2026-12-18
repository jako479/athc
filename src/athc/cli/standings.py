"""`athc standings` — show a league's standings."""

from __future__ import annotations

import webbrowser
from pathlib import Path

import click

from athc.cli import CONTEXT_SETTINGS, AthcCommand, league_option
from athc.cli._files import is_folder, resolve_output
from athc.config import LEAGUE_FILE, LEAGUE_PATH_KEY, load_league_config, not_set_line
from athc.console import console
from athc.errors import ConfigFileError, FileFormatError
from athc.fbpro98_lge import read_lge
from athc.fbpro98_standings import (
    NoBracket,
    Standings,
    StandingsError,
    touchdown_records,
)
from athc.fbpro98_stats import read_stats
from athc.standings import page, picture_of, scenarios_of, standings_lines

# One fixed coin toss, so the same league file always shows the same order;
# it also draws the playoff picture's seasons when it estimates.
_SEED = 0

DEFAULT_PAGE = Path("standings.html")
PAGE_EXTENSIONS = (".html", ".htm")


EXAMPLES = """Examples:

\b
  athc standings
  athc standings week15.html
  athc standings -
"""


def _page(ctx: click.Context, param: click.Parameter, value: str | None) -> str | None:
    """Click callback for OUTPUT: `-`, a folder, or a name with no extension
    (it gets `.html`) passes as given; anything else must be an HTML page."""
    if value is None or value == "-" or is_folder(value) or not Path(value).suffix:
        return value
    if Path(value).suffix.lower() not in PAGE_EXTENSIONS:
        # An argument's hint is its bare name, as convert-pdb's give it.
        raise click.BadParameter(
            f"must have a {' or '.join(PAGE_EXTENSIONS)} extension.",
            ctx,
            param,
            param_hint=f"'{param.human_readable_name}'",
        )
    return value


@click.command(
    name="standings",
    cls=AthcCommand,
    context_settings=CONTEXT_SETTINGS,
    epilog=EXAMPLES,
)
@click.argument(
    "output",
    required=False,
    callback=_page,
    help=(
        f".html or .htm file, or a folder (default: {DEFAULT_PAGE}; use '-' for "
        "stdout)."
    ),
)
@league_option
def standings(output: str | None, league: str | None) -> None:
    """Show the league's standings as played so far.

    Reads the league's .lge and .dat from the folder 'path' names in league.toml.
    Net touchdowns from the .dat are the last tie-breaker before the coin toss.

    The page opens in your browser; an existing one is replaced.
    """
    config = load_league_config(league)
    folder = config.path(LEAGUE_PATH_KEY)
    if folder is None:
        raise ConfigFileError(not_set_line("path"), config.dir / LEAGUE_FILE)
    lge = read_lge(config.name, folder)
    stats = read_stats(config.name, folder)
    touchdowns = touchdown_records(stats)
    try:
        ranked = Standings(lge, seed=_SEED, touchdowns=touchdowns)
    except StandingsError as error:
        # The two files do not fit together (a record for a team the .lge
        # does not have); the .lge parsed, so the .dat is the one to name.
        raise FileFormatError(error.args[0], folder / f"{config.name}.dat") from error
    picture = picture_of(lge, touchdowns=touchdowns, seed=_SEED)
    if output == "-":
        for line in standings_lines(lge, ranked, picture):
            console.print(line)
        return
    html_path = resolve_output(output, DEFAULT_PAGE, PAGE_EXTENSIONS[0])
    scenarios = (
        () if isinstance(picture, NoBracket) else scenarios_of(picture, lge, ranked)
    )
    html = page(config.name, lge, ranked, picture, scenarios)
    html_path.parent.mkdir(parents=True, exist_ok=True)
    # Text mode: the page's lines end as the system's text files do.
    html_path.write_text(html, encoding="utf-8")
    webbrowser.open(html_path.resolve().as_uri())
    console.ok(f"{html_path}: written")
