"""`athc standings` — show a league's standings."""

from __future__ import annotations

import click

from athc.cli import CONTEXT_SETTINGS, AthcCommand, league_option
from athc.config import LEAGUE_FILE, LEAGUE_PATH_KEY, load_league_config, not_set_line
from athc.console import console
from athc.errors import ConfigFileError, FileFormatError
from athc.fbpro98_lge import read_lge
from athc.fbpro98_standings import Standings, StandingsError, touchdown_records
from athc.fbpro98_stats import read_stats
from athc.standings import VIEWS, View, render

# One fixed coin toss, so the same league file always shows the same order.
_SEED = 0


EXAMPLES = """Examples:

\b
  athc standings
  athc standings --view rankings
"""


@click.command(
    name="standings",
    cls=AthcCommand,
    context_settings=CONTEXT_SETTINGS,
    epilog=EXAMPLES,
)
@click.option(
    "--view",
    type=click.Choice(VIEWS),
    default="standings",
    help="Which standings to show (default: standings).",
)
@league_option
def standings(view: View, league: str | None) -> None:
    """Show the league's standings as played so far.

    Reads the league's .lge and .dat from the folder 'path' names in league.toml.
    Net touchdowns from the .dat are the last tie-breaker before the coin toss.
    """
    config = load_league_config(league)
    folder = config.path(LEAGUE_PATH_KEY)
    if folder is None:
        raise ConfigFileError(not_set_line("path"), config.dir / LEAGUE_FILE)
    lge = read_lge(config.name, folder)
    stats = read_stats(config.name, folder)
    try:
        ranked = Standings(lge, seed=_SEED, touchdowns=touchdown_records(stats))
    except StandingsError as error:
        # The two files do not fit together (a record for a team the .lge
        # does not have); the .lge parsed, so the .dat is the one to name.
        raise FileFormatError(error.args[0], folder / f"{config.name}.dat") from error
    for line in render(view, lge, ranked, config.name):
        console.print(line)
