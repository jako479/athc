"""The ranking engine: orders one season's teams by a list of rules."""

from __future__ import annotations

import random
from collections.abc import Callable, Iterable
from itertools import groupby

from athc.fbpro98_standings.rules import (
    BREAKER_NAMES,
    DIVISION,
    RANKINGS,
    Rules,
    StepName,
)
from athc.fbpro98_standings.season import Season
from athc.fbpro98_standings.steps import Open, Value

Tiers = tuple[tuple[int, ...], ...]
"""An order of teams as tiers, best first: the teams of a tier in any order
the games left allow, each listed in the coin's order. In a played season
every tier holds one team."""

Decision = tuple[StepName, tuple[int, ...], tuple[int, ...]]
"""A tie-breaker that placed level teams: its name, the teams it placed
above, the teams it placed them above."""


class Ranker:
    """Orders one season's teams, by their numbers in it. Every answer is
    kept, so the same question gets the same answer."""

    def __init__(self, season: Season, seed: int | None) -> None:
        self.season = season
        self._answers: dict[tuple[str, tuple[int, ...]], Tiers] = {}
        self._imagined = season.has_open
        # The coin is tossed once: one random order of every team, so every
        # request breaks a last tie the same way and a seed repeats it.
        teams = list(range(len(season.teams)))
        random.Random(seed).shuffle(teams)
        self._coin = {team: place for place, team in enumerate(teams)}

    def division(self, teams: Iterable[int]) -> tuple[int, ...]:
        return flat(self._division_tiers(teams))

    def conference(self, teams: Iterable[int]) -> tuple[int, ...]:
        return flat(self._kept("conference", teams, self._winners_first))

    def rankings(self) -> tuple[int, ...]:
        return flat(
            self._kept(
                "rankings",
                range(len(self.season.teams)),
                lambda group: self.order_tiers(group, RANKINGS),
            )
        )

    def division_order(self, division: int) -> tuple[int, ...]:
        """One of the season's own divisions, by the game's list."""
        return flat(self.division_tiers(division))

    def division_tiers(self, division: int) -> Tiers:
        """One of the season's own divisions as tiers, by the game's list."""
        return self._division_tiers(self.season.division_members(division))

    def winners(self) -> set[int]:
        """Each of the season's divisions' first team."""
        return {
            self.division_order(division)[0]
            for division in set(self.season.division_of)
        }

    def order_tiers(
        self,
        teams: Iterable[int],
        rules: Rules,
        decisions: list[Decision] | None = None,
    ) -> Tiers:
        """Sort by the sort steps, then order each level group, as tiers.
        `decisions`, with the manual's list, gets each tie-breaker that placed
        level teams, in the order they were made."""
        group = list(teams)
        values = [
            value
            for step in rules.sort
            # A sort step never gives OPEN: only the steps on scores do.
            if (value := step(group, self)) is not None and not isinstance(value, Open)
        ]

        def key(team: int) -> tuple[Value, ...]:
            return tuple(value[team] for value in values)

        # Best first; a reverse sort keeps level teams in their given order.
        tiers: list[tuple[int, ...]] = []
        for _, level in groupby(sorted(group, key=key, reverse=True), key=key):
            tiers += self._regroup(list(level), rules, decisions)
        return tuple(tiers)

    def _division_tiers(self, teams: Iterable[int]) -> Tiers:
        return self._kept(
            "division", teams, lambda group: self.order_tiers(group, DIVISION)
        )

    def _kept(
        self,
        kind: str,
        teams: Iterable[int],
        rank: Callable[[list[int]], Tiers],
    ) -> Tiers:
        group = sorted(teams)
        key = (kind, tuple(group))
        if key not in self._answers:
            self._answers[key] = rank(group)
        return self._answers[key]

    def _winners_first(self, teams: list[int]) -> Tiers:
        winners = self.winners()
        first = [team for team in teams if team in winners]
        rest = [team for team in teams if team not in winners]
        return self.order_tiers(first, DIVISION) + self.order_tiers(rest, DIVISION)

    def _order(self, teams: list[int], rules: Rules) -> tuple[int, ...]:
        """The teams in one order, by the rules."""
        return flat(self.order_tiers(teams, rules))

    def _regroup(
        self, group: list[int], rules: Rules, decisions: list[Decision] | None
    ) -> list[tuple[int, ...]]:
        """The first tie-breaker that separates the group places its best
        teams; they and the rest are each ranked again from the first one.
        A tie-breaker that is open leaves the group one tier. Level after
        every tie-breaker: the coin toss, itself open in an imagined
        season."""
        if len(group) == 1:
            return [tuple(group)]
        for step in rules.breakers:
            values = step(group, self)
            if values is None:
                continue
            if isinstance(values, Open):
                return [tuple(self._toss(group))]
            best = max(values.values())
            top = [team for team in group if values[team] == best]
            if len(top) < len(group):
                rest = [team for team in group if values[team] != best]
                if decisions is not None:
                    decisions.append((BREAKER_NAMES[step], tuple(top), tuple(rest)))
                return self._regroup(top, rules, decisions) + self._regroup(
                    rest, rules, decisions
                )
        tossed = self._toss(group)
        if self._imagined:
            return [tuple(tossed)]
        if decisions is not None:
            # Each team the coin places is over every team it places later.
            for place, team in enumerate(tossed[:-1]):
                decisions.append(("coin_toss", (team,), tuple(tossed[place + 1 :])))
        return [(team,) for team in tossed]

    def _toss(self, group: list[int]) -> list[int]:
        """The level teams in the coin's order."""
        return sorted(group, key=self._coin.__getitem__)


def flat(tiers: Tiers) -> tuple[int, ...]:
    return tuple(team for tier in tiers for team in tier)
