"""The teams' records from the league file, as they were before the game that shows.

The only part of the scorebug that knows of league files and of athc's settings. Both
are only read.
"""

from itertools import zip_longest
from pathlib import Path
from typing import NamedTuple

from athc.config import (
    LEAGUE_FILE,
    LEAGUE_PATH_KEY,
    configured_league,
    load_league_config,
    not_set_line,
)
from athc.errors import AthcError, ConfigFileError, error_line
from athc.fbpro98_lge import LgeFile, Team, parse_lge
from athc.fbpro98_standings import playoff_rounds, weekly_standings
from athc.scorebug import messages
from athc.scorebug.display import Record
from athc.scorebug.teams import OTHER_NAMES


class TeamName(NamedTuple):
    """What is known of a team's name: each part empty if it is not known."""

    city: str
    # In small letters.
    nickname: str


class LeagueRecords:
    """Finds a game in a league's file, and both teams' records before it."""

    def __init__(self, file: Path) -> None:
        self.file = file
        # Every trouble with the file that was told already.
        self._told: set[str] = set()

    def find_records(
        self, away: TeamName, home: TeamName, season: int | None, week: int | None
    ) -> tuple[Record, Record] | None:
        """Return both teams' records before their game, None if the file cannot tell.

        Without a week, their game is the next one at this place that is not played
        yet, or else their last one there.
        """
        # Read anew each time, as the game writes it after every week.
        lge = self._try_to_read()
        if lge is None or season not in (None, lge.season % 100):
            return None
        away_team, home_team = _find_team(lge, away), _find_team(lge, home)
        if away_team is None or home_team is None:
            return None
        week = _find_week(lge, away_team, home_team, week)
        # None as well while the file is behind: what it has would be too low.
        standings = None if week is None else weekly_standings(lge, week - 1)
        if standings is None:
            return None
        away_record, home_record = (
            Record(record.wins, record.losses, record.ties)
            for record in (standings[id(away_team)], standings[id(home_team)])
        )
        return away_record, home_record

    def read(self) -> LgeFile:
        """Return what the file has now; raise AthcError or OSError if it cannot be
        read."""
        return parse_lge(self.file.read_bytes(), self.file)

    def _try_to_read(self) -> LgeFile | None:
        """Return what the file has now; None if it cannot be read, which is told once.

        The game may be writing it at this moment.
        """
        try:
            return self.read()
        except (AthcError, OSError) as error:
            trouble = error_line(error)
            if trouble not in self._told:
                self._told.add(trouble)
                # It is not about the window whose game is looked up.
                with messages.about_window(""):
                    messages.warn(trouble)
            return None


def find_league(file: Path | None, name: str | None) -> LeagueRecords | None:
    """Return the records of the league that the command names, by its file or else by
    its name in athc's settings; None if it names none.

    Raise AthcError or OSError if its file cannot be read: whoever names a league
    wants that one, and no other records.
    """
    if file is None:
        if name is None or not name.strip():
            return None
        file = _find_file(name)
    records = LeagueRecords(file)
    records.read()
    return records


def open_league() -> LeagueRecords | None:
    """Return the records of the league that athc is set to, None without one, which
    is no reason to stop."""
    try:
        name = configured_league()
        if name is None:
            messages.progress(
                "Team records: from the stadium screen, as no league is set."
            )
            return None
        return LeagueRecords(_find_file(name))
    except (AthcError, OSError) as error:
        messages.warn(error_line(error))
        return None


def _find_file(name: str) -> Path:
    """Return the file of a league in athc's settings, whether or not it is there."""
    config = load_league_config(name)
    folder = config.path(LEAGUE_PATH_KEY)
    if folder is None:
        raise ConfigFileError(not_set_line(LEAGUE_PATH_KEY), config.dir / LEAGUE_FILE)
    return folder / f"{config.name}.lge"


def _find_team(lge: LgeFile, name: TeamName) -> Team | None:
    """Return the one team with this nickname, or without one the one of this city;
    None if that is no team or more than one."""
    if name.nickname:
        nickname = _full(name.nickname)
        found = [team for team in lge.teams if _full(team.nickname) == nickname]
    else:
        city = name.city.lower()
        found = [team for team in lge.teams if city and team.name.lower() == city]
    return found[0] if len(found) == 1 else None


def _full(nickname: str) -> str:
    nickname = nickname.lower()
    return OTHER_NAMES.get(nickname, nickname)


def _find_week(lge: LgeFile, away: Team, home: Team, week: int | None) -> int | None:
    """Return the week in which these two meet: this one if it is given, whoever is at
    home then.

    Without one the place tells their two games of a regular season apart: each team is
    at home in one of them. The other place only counts if they never meet at this one.
    """
    here, there = _list_games(lge, away, home), _list_games(lge, home, away)
    if week is not None:
        return week if week in dict([*here, *there]) else None
    games = here or there
    to_come = [number for number, is_played in games if not is_played]
    if to_come:
        return to_come[0]
    return games[-1][0] if games else None


def _list_games(lge: LgeFile, away: Team, home: Team) -> list[tuple[int, bool]]:
    """Return the week of each game that one team has at the other's place, and whether
    it is played. The playoffs are the weeks after the regular season."""
    regular = zip_longest(lge.weeks, lge.unplayed_weeks, fillvalue=())
    return [
        (number, is_played)
        for number, (played, to_come) in enumerate([*regular, *playoff_rounds(lge)], 1)
        for games, is_played in ((played, True), (to_come, False))
        if any(game.away is away and game.home is home for game in games)
    ]
