"""Build the scheduler's League from two league files.

The upcoming season's `.lge` gives the conferences, divisions and team names;
the previous season's `.lge`, with the `.dat` beside it, gives the standings,
which the standings library ranks: each upcoming division's finish and the
1-to-N rankings. Teams are matched by name, with the season's `[renames]` for
the ones that moved. One file can give both. The last tiebreak everywhere is
a coin toss drawn from the run's seed, never a file's team order.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from os import PathLike
from pathlib import Path

from athc.errors import ConfigFileError, FileFormatError, invalid, sentence
from athc.fbpro98_lge import LgeFile, parse_lge
from athc.fbpro98_lge import Team as LgeTeam
from athc.fbpro98_standings import (
    Standings,
    StandingsError,
    TeamTouchdownRecord,
    touchdown_records,
)
from athc.fbpro98_stats import parse_stats
from athc.plural import count_noun, noun
from athc.scheduler.domain.league import (
    Conference,
    Division,
    League,
    Team,
    build_league,
)
from athc.scheduler.schedulers.errors import SchedulerError

StrPath = str | PathLike[str]
Say = Callable[[str], None]


def load_league(
    previous_file: StrPath,
    upcoming_file: StrPath,
    renames: Mapping[str, str],
    *,
    season: int,
    seed: int,
    rules_path: Path,
    warn: Say,
) -> League:
    """Read both `.lge` files, the previous first, then the `.dat` beside the
    previous one (same folder and name), and build the League for `season`.

    Args:
        previous_file: The previous season's `.lge`: the standings; its
            `.dat` gives the net touchdowns.
        upcoming_file: The upcoming season's `.lge`: the conferences,
            divisions and team names. It may be `previous_file` itself.
        renames: Each renamed team's previous name -> its new name.
        season: The season being scheduled; names the `[renames]` table.
        seed: The run's seed; draws the coin toss.
        rules_path: The `scheduler.toml` the renames came from, for errors.
        warn: Hears `<previous_file>: Season not finished. <n> games not played.`
            when the previous season has games not played; the League is built
            from the games played.

    Raises:
        OSError: A file cannot be opened or read.
        InvalidLgeError: A file is not a valid `.lge`.
        InvalidStatsError: The `.dat` is not a valid stats file.
        FileFormatError: The `.dat` has a team the previous `.lge` does not.
        SchedulerError: A team name repeats in a file; a team of one file has
            no match in the other; a playoff game is tied; or the league is
            not two conferences of nine.
        ConfigFileError: A rename names a team neither file has, or a name
            another previous-season team keeps.
    """
    previous_path, upcoming_path = Path(previous_file), Path(upcoming_file)
    previous = parse_lge(previous_path.read_bytes(), previous_path)
    upcoming = parse_lge(upcoming_path.read_bytes(), upcoming_path)
    dat_path = previous_path.with_suffix(".dat")
    stats = parse_stats(dat_path.read_bytes(), dat_path)
    return league_from_files(
        previous,
        upcoming,
        renames,
        season=season,
        seed=seed,
        previous_path=previous_path,
        upcoming_path=upcoming_path,
        rules_path=rules_path,
        warn=warn,
        touchdowns=touchdown_records(stats),
        dat_path=dat_path,
    )


def league_from_files(
    previous: LgeFile,
    upcoming: LgeFile,
    renames: Mapping[str, str],
    *,
    season: int,
    seed: int,
    previous_path: Path,
    upcoming_path: Path,
    rules_path: Path,
    warn: Say,
    touchdowns: Iterable[TeamTouchdownRecord] = (),
    dat_path: Path | None = None,
) -> League:
    """`load_league` on files already read, with the previous season's team
    touchdown records (none: every team level on net touchdowns); the paths
    only name the files in messages."""
    if previous.unplayed_games:
        warn(
            f"{previous_path}: Season not finished. "
            f"{count_noun(previous.unplayed_games, 'game')} not played."
        )
    previous_teams = _teams(previous)
    previous_by_name = _by_name(previous_teams, previous_path)
    upcoming_by_name = _by_name(_teams(upcoming), upcoming_path)
    table = f"[renames.{season}]"
    section = f"renames.{season}"
    # A rename must name a previous-season team and an upcoming-season one, and
    # not a name another previous-season team keeps (unless it is renamed too).
    bad = [
        invalid(old, new, section)
        for old, new in renames.items()
        if old not in previous_by_name
        or new not in upcoming_by_name
        or (new in previous_by_name and new not in renames)
    ]
    if bad:
        raise ConfigFileError(bad, rules_path)
    # Previous name -> upcoming name, for every previous-season team.
    new_names = {old: renames.get(old, old) for old in previous_by_name}
    missing = [old for old, new in new_names.items() if new not in upcoming_by_name]
    if missing:
        raise SchedulerError(
            f"{noun(len(missing), 'Team')} not in {upcoming_path}: "
            f"{', '.join(missing)}. "
            f"List renamed teams under {table} in {rules_path}.",
            previous_path,
        )
    matched = set(new_names.values())
    extra = [name for name in upcoming_by_name if name not in matched]
    if extra:
        raise SchedulerError(
            f"{noun(len(extra), 'Team')} not in {previous_path}: {', '.join(extra)}.",
            upcoming_path,
        )
    _check_playoffs(previous, previous_path)
    try:
        # The coin toss, the last tiebreak everywhere, is drawn from the
        # run's seed, so no file's order breaks a tie.
        standings = Standings(
            upcoming, previous, renames, seed=seed, touchdowns=touchdowns
        )
    except StandingsError as error:
        # The names were checked above, so only the .dat can fail to fit.
        raise FileFormatError(error.args[0], dat_path or previous_path) from error

    # The upcoming file's structure. One division per conference is the
    # scheduler's league without divisions.
    has_divisions = any(len(c.divisions) > 1 for c in upcoming.conferences)
    teams: dict[str, Team] = {}
    finish: dict[Division, list[Team]] = {}
    number = 0
    for index, lge_conference in enumerate(upcoming.conferences, 1):
        conference = Conference(index, lge_conference.name)
        for lge_division in lge_conference.divisions:
            number += 1
            division = (
                Division(number, lge_division.name, conference, len(lge_division.teams))
                if has_divisions
                else None
            )
            members = [Team(t.name, conference, division) for t in lge_division.teams]
            teams.update((member.metro, member) for member in members)
            if division is not None:
                # Its members ranked by the previous season as it stood: the
                # game's division standings under the previous divisions.
                finish[division] = [
                    teams[t.name] for t in standings.division(lge_division)
                ]
    overall = [teams[t.name] for t in standings.rankings()]
    try:
        return build_league(list(teams.values()), overall, finish or None)
    except ValueError as error:
        raise SchedulerError(sentence(str(error)), upcoming_path) from error


def _teams(lge: LgeFile) -> list[LgeTeam]:
    return list(lge.teams)


def _by_name(teams: list[LgeTeam], path: Path) -> dict[str, LgeTeam]:
    by_name: dict[str, LgeTeam] = {}
    for team in teams:
        if team.name in by_name:
            raise SchedulerError(f"Team name repeats: {team.name}.", path)
        by_name[team.name] = team
    return by_name


def _check_playoffs(previous: LgeFile, path: Path) -> None:
    """No playoff game may be tied: the rankings go by the round reached."""
    for round_number, games in enumerate(previous.playoffs, 1):
        for game in games:
            if game.winner is None:
                raise SchedulerError(
                    f"Playoff round {round_number}: Tied game, "
                    f"{game.home.name} {game.home_score}, "
                    f"{game.away.name} {game.away_score}.",
                    path,
                )
