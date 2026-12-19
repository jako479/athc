"""`athc standings` — show a league's standings."""

from __future__ import annotations

from pathlib import Path

import click

from athc.cli import CONTEXT_SETTINGS, AthcCommand, league_option
from athc.cli._page import (
    dat_must_fit,
    page_output,
    read_league_season,
    write_page,
)
from athc.console import console
from athc.fbpro98_standings import NoBracket, Standings
from athc.standings import page, picture_of, scenarios_of, standings_lines

# One fixed coin toss, so the same league file always shows the same order;
# it also draws the playoff picture's seasons when it estimates.
_SEED = 0

DEFAULT_PAGE = Path("standings.html")


EXAMPLES = """Examples:

\b
  athc standings
  athc standings week15.html
  athc standings -
"""


@click.command(
    name="standings",
    cls=AthcCommand,
    context_settings=CONTEXT_SETTINGS,
    epilog=EXAMPLES,
)
@click.argument(
    "output",
    required=False,
    callback=page_output(dash=True),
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
    season = read_league_season(league)
    lge = season.lge
    with dat_must_fit(season):
        ranked = Standings(lge, seed=_SEED, touchdowns=season.touchdowns)
    picture = picture_of(lge, touchdowns=season.touchdowns, seed=_SEED)
    if output == "-":
        for line in standings_lines(lge, ranked, picture):
            console.print(line)
        return
    scenarios = (
        () if isinstance(picture, NoBracket) else scenarios_of(picture, lge, ranked)
    )
    html = page(season.name, lge, ranked, picture, scenarios)
    write_page(html, output, DEFAULT_PAGE)
