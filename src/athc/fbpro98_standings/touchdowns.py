"""Team touchdown records: what the caller counted from the stats file, by
team number, and their check against the file being ranked. This library
reads no stats file; the caller passes one record per team.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from athc.fbpro98_standings.errors import StandingsError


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
