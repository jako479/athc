"""Standings: a league's division and conference standings by the game's
rules, and its 1-to-N rankings."""

from __future__ import annotations

import random
from collections.abc import Callable, Iterable, Mapping
from itertools import groupby

from athc.fbpro98_lge import Conference, Division, LgeFile, Team
from athc.fbpro98_standings.moves import match
from athc.fbpro98_standings.rules import DIVISION, RANKINGS, Rules
from athc.fbpro98_standings.season import Season, season_of
from athc.fbpro98_standings.steps import Value
from athc.fbpro98_standings.touchdowns import TeamTouchdownRecord


class Standings:
    """A league's standings and rankings.

    With only `current`, ranks the current file's season as played so far.
    With `previous` too, ranks the previous file's season, as played under its
    own divisions, and answers for the current file's divisions, conferences
    and teams; `team_moves` maps each team whose name changed from its
    previous name to its current one. `seed` makes the coin toss repeatable.
    `touchdowns` holds one record per team of the season ranked, keyed by
    its team number in that season's file; a team without a record has 0.

    Raises:
        ValueError: `team_moves` without `previous`.
        StandingsError: the two files and the team moves do not fit together;
            a touchdown record for a team the ranked file does not have, or a
            second record for one team.
    """

    def __init__(
        self,
        current: LgeFile,
        previous: LgeFile | None = None,
        team_moves: Mapping[str, str] | None = None,
        *,
        seed: int | None = None,
        touchdowns: Iterable[TeamTouchdownRecord] = (),
    ) -> None:
        if team_moves and previous is None:
            raise ValueError("team_moves needs the previous season's file.")
        self._current = current
        self._number = {id(team): number for number, team in enumerate(current.teams)}
        self._ranked_of: tuple[int, ...]
        if previous is None:
            self._ranked_of = tuple(range(len(current.teams)))
            season = season_of(current, touchdowns)
        else:
            self._ranked_of = match(previous, current, team_moves or {})
            season = season_of(previous, touchdowns)
        self._current_of = {
            ranked: number for number, ranked in enumerate(self._ranked_of)
        }
        self._ranker = _Ranker(season, seed)

    def division(self, division: Division) -> tuple[Team, ...]:
        """The division's teams, best first, by the game's list.

        Raises:
            ValueError: not a division of the current file.
        """
        if not any(
            known is division
            for conference in self._current.conferences
            for known in conference.divisions
        ):
            raise ValueError(f"Not a division of the current file: {division.name!r}.")
        return self._teams(self._ranker.division(self._ranked(division.teams)))

    def conference(self, conference: Conference) -> tuple[Team, ...]:
        """The conference's teams, best first: the division winners, then the
        rest, each part by the game's list.

        Raises:
            ValueError: not a conference of the current file.
        """
        if not any(known is conference for known in self._current.conferences):
            raise ValueError(
                f"Not a conference of the current file: {conference.name!r}."
            )
        teams = [team for division in conference.divisions for team in division.teams]
        return self._teams(self._ranker.conference(self._ranked(teams)))

    def rankings(self) -> tuple[Team, ...]:
        """Every team, 1 to N, as played so far: playoff round reached,
        W-L-T %, strength of schedule, then division finish and net points."""
        return self._teams(self._ranker.rankings())

    def known_rankings(self) -> tuple[Team | None, ...]:
        """The rankings, 1 to N, each place's team once nothing left to play
        can change it, None until then."""
        season = self._ranker.season
        teams = self._current.teams
        return tuple(
            teams[self._current_of[team]] if season.ranking_known(team) else None
            for team in self._ranker.rankings()
        )

    def _ranked(self, teams: Iterable[Team]) -> tuple[int, ...]:
        # The current teams' numbers in the season being ranked.
        return tuple(self._ranked_of[self._number[id(team)]] for team in teams)

    def _teams(self, numbers: Iterable[int]) -> tuple[Team, ...]:
        teams = self._current.teams
        return tuple(teams[self._current_of[number]] for number in numbers)


class _Ranker:
    """Orders one season's teams, by their numbers in it. Every answer is
    kept, so the same question gets the same answer."""

    def __init__(self, season: Season, seed: int | None) -> None:
        self.season = season
        self._answers: dict[tuple[str, tuple[int, ...]], tuple[int, ...]] = {}
        # The coin is tossed once: one random order of every team, so every
        # request breaks a last tie the same way and a seed repeats it.
        teams = list(range(len(season.teams)))
        random.Random(seed).shuffle(teams)
        self._coin = {team: place for place, team in enumerate(teams)}

    def division(self, teams: Iterable[int]) -> tuple[int, ...]:
        return self._kept("division", teams, lambda group: self._order(group, DIVISION))

    def conference(self, teams: Iterable[int]) -> tuple[int, ...]:
        return self._kept("conference", teams, self._winners_first)

    def rankings(self) -> tuple[int, ...]:
        return self._kept(
            "rankings",
            range(len(self.season.teams)),
            lambda group: self._order(group, RANKINGS),
        )

    def division_order(self, division: int) -> tuple[int, ...]:
        """One of the season's own divisions, by the game's list."""
        return self.division(self.season.division_members(division))

    def _kept(
        self,
        kind: str,
        teams: Iterable[int],
        rank: Callable[[list[int]], tuple[int, ...]],
    ) -> tuple[int, ...]:
        group = sorted(teams)
        key = (kind, tuple(group))
        if key not in self._answers:
            self._answers[key] = rank(group)
        return self._answers[key]

    def _winners_first(self, teams: list[int]) -> tuple[int, ...]:
        winners = {
            self.division_order(division)[0]
            for division in set(self.season.division_of)
        }
        first = [team for team in teams if team in winners]
        rest = [team for team in teams if team not in winners]
        return self._order(first, DIVISION) + self._order(rest, DIVISION)

    def _order(self, teams: list[int], rules: Rules) -> tuple[int, ...]:
        """Sort by the sort steps, then order each level group."""
        values = [
            value for step in rules.sort if (value := step(teams, self)) is not None
        ]

        def key(team: int) -> tuple[Value, ...]:
            return tuple(-value[team] for value in values)

        ordered: list[int] = []
        for _, level in groupby(sorted(teams, key=key), key=key):
            ordered += self._regroup(list(level), rules)
        return tuple(ordered)

    def _regroup(self, group: list[int], rules: Rules) -> list[int]:
        """The first tie-breaker that separates the group places its best
        teams; they and the rest are each ranked again from the first one.
        Level after every tie-breaker: the coin toss."""
        if len(group) == 1:
            return group
        for step in rules.breakers:
            values = step(group, self)
            if values is None:
                continue
            best = max(values.values())
            top = [team for team in group if values[team] == best]
            if len(top) < len(group):
                rest = [team for team in group if values[team] != best]
                return self._regroup(top, rules) + self._regroup(rest, rules)
        return self._toss(group)

    def _toss(self, group: list[int]) -> list[int]:
        """The level teams in the coin's order."""
        return sorted(group, key=self._coin.__getitem__)
