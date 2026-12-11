"""Team touchdown records: what the league's stats file counted, by team
number, and their check against the file being ranked. The `.dat` knows the
touchdowns the `.lge` does not."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from athc.fbpro98_standings.errors import StandingsError
from athc.fbpro98_stats import StatsFile, TeamStats

# What a team with no record in a block scored or allowed there: nothing.
_NO_RECORDS = TeamStats()


@dataclass(frozen=True, slots=True)
class TeamTouchdownRecord:
    """One team's regular-season touchdowns, scored and allowed.

    `team_id` is the team's number in the ranked season's `.lge`, 1 to N in
    file order, the number the stats file keys team blocks by.
    """

    team_id: int
    touchdowns_scored: int
    touchdowns_allowed: int

    @property
    def net_touchdowns(self) -> int:
        return self.touchdowns_scored - self.touchdowns_allowed


def touchdown_records(stats: StatsFile) -> tuple[TeamTouchdownRecord, ...]:
    """One record per team number in either season block, in number order:
    touchdowns scored from the team's own season block, allowed from its
    opponents' season block; 0 where a block has no record for the team. A
    file whose season blocks are empty (before the season) gives no records.
    """
    numbers = sorted(stats.team_season.keys() | stats.opponents_season.keys())
    return tuple(
        TeamTouchdownRecord(
            number,
            stats.team_season.get(number, _NO_RECORDS).touchdowns,
            stats.opponents_season.get(number, _NO_RECORDS).touchdowns,
        )
        for number in numbers
    )


def net_touchdowns_by_team(
    records: Iterable[TeamTouchdownRecord], team_count: int
) -> tuple[int, ...]:
    """Each team's net touchdowns, team N at index N - 1; 0 for a team without
    a record, as a stats file with no record for a team means it has none.

    Raises:
        StandingsError: a record for a team the file does not have, or a
        second record for one team.
    """
    values = [0] * team_count
    seen: set[int] = set()
    for record in records:
        team = record.team_id
        if not 1 <= team <= team_count:
            raise StandingsError(
                f"Touchdown record for team {team}: Not a team in the file "
                f"({team_count} teams)."
            )
        if team in seen:
            raise StandingsError(
                f"Touchdown record for team {team}: Repeats an earlier record."
            )
        seen.add(team)
        values[team - 1] = record.net_touchdowns
    return tuple(values)
