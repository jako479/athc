"""`athc fpi` — show a league's power index and playoff projections."""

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
from athc.fpi import page, power_rows, projections_of

# One fixed seed, so the same league files always give the same page: the
# coin toss and the seasons drawn.
_SEED = 0

DEFAULT_PAGE = Path("fpi.html")


EXAMPLES = """Examples:

\b
  athc fpi
  athc fpi week15.html
"""


@click.command(
    name="fpi",
    cls=AthcCommand,
    context_settings=CONTEXT_SETTINGS,
    epilog=EXAMPLES,
)
@click.argument(
    "output",
    required=False,
    callback=page_output(dash=False),
    help=f".html or .htm file, or a folder (default: {DEFAULT_PAGE}).",
)
@league_option
def fpi(output: str | None, league: str | None) -> None:
    """Show the league's power index and playoff projections.

    Reads the league's .lge and .dat from the folder 'path' names in league.toml.

    The page opens in your browser; an existing one is replaced.
    """
    season = read_league_season(league)
    lge = season.lge
    with dat_must_fit(season):
        projections = projections_of(lge, touchdowns=season.touchdowns, seed=_SEED)
    html = page(season.name, lge, power_rows(lge), projections)
    write_page(html, output, DEFAULT_PAGE)
