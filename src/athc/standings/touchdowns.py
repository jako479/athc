"""The team touchdown records the standings library ranks with, counted from
the league's stats file: the `.dat` knows the touchdowns the `.lge` does not."""

from __future__ import annotations

from athc.fbpro98_standings import TeamTouchdownRecord
from athc.fbpro98_stats import StatsFile, TeamStats

# What a team with no record in a block scored or allowed there: nothing.
_NO_RECORDS = TeamStats()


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
