"""`athc injuries` — show a team's injured players."""

from __future__ import annotations

import click

from athc.cli import CONTEXT_SETTINGS, AthcCommand, league_option, team_option
from athc.cli._team import (
    LEAGUE_PATH_KEY,
    TEAM_KEY,
    option_team,
    setting_team,
    team_not_set,
)
from athc.config import LEAGUE_FILE, load_league_config, not_set_line
from athc.console import console
from athc.errors import ConfigFileError, FileFormatError
from athc.fbpro98_injury import read_injury
from athc.fbpro98_lge import read_lge
from athc.fbpro98_pyr import read_pyr
from athc.injuries import NO_INJURIES, injured_rows, name_width, render

TEAM_NOT_SET = team_not_set("--team")
# The league files are the command's only input, so `path` has no way around.
PATH_NOT_SET = not_set_line(LEAGUE_PATH_KEY)

EXAMPLES = """Examples:

\b
  athc injuries
  athc injuries --team Broncos
"""


@click.command(
    name="injuries",
    cls=AthcCommand,
    context_settings=CONTEXT_SETTINGS,
    epilog=EXAMPLES,
)
@team_option("Team to show")
@league_option
def injuries(team: str | None, league: str | None) -> None:
    """Show a team's injured players, now and after healing.

    Reads the league's .lge and .pyr, and the game's injury.dat, from the folder
    'path' names in league.toml.
    """
    config = load_league_config(league)
    league_file = config.dir / LEAGUE_FILE
    # Read before the league files, so a team that is not set shows first.
    yours = config.string(TEAM_KEY)
    if team is None and yours is None:
        raise ConfigFileError(TEAM_NOT_SET, league_file)
    folder = config.path(LEAGUE_PATH_KEY)
    if folder is None:
        raise ConfigFileError(PATH_NOT_SET, league_file)
    lge = read_lge(config.name, folder)
    if team is not None:
        number = option_team(team, lge)
    else:
        assert yours is not None  # checked above: one of the two is set
        number = setting_team(yours, lge, league_file)
    pyr = read_pyr(config.name, folder)
    # The game keeps its leagues beside its own files.
    names = read_injury(folder).names
    try:
        rows = injured_rows(lge.teams[number - 1], pyr.players, names)
    except KeyError as error:
        raise FileFormatError(
            f"Player {error.args[0]} is on the roster but not in the file.",
            folder / f"{config.name}.pyr",
        ) from error
    if not rows:
        console.print(NO_INJURIES)
        return
    width = name_width(pyr.players.values())
    for line in render(rows, name_width=width, injury_names=names):
        console.print(line)
