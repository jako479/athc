"""Standings: a league's division and conference standings by the game's
rules, and its 1-to-N rankings."""

from __future__ import annotations

import random
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from itertools import groupby

from athc.fbpro98_lge import Conference, Division, LgeFile, Team
from athc.fbpro98_standings.moves import match
from athc.fbpro98_standings.rules import (
    BREAKER_NAMES,
    DIVISION,
    RANKINGS,
    Rules,
    StepName,
)
from athc.fbpro98_standings.season import Season, season_of
from athc.fbpro98_standings.steps import Open, Value
from athc.fbpro98_standings.touchdowns import TeamTouchdownRecord


@dataclass(frozen=True, slots=True)
class TieBreak:
    """The tie-breaker that placed a team above teams level with it on
    W-L-T %."""

    step: StepName

    over: tuple[Team, ...]
    """The teams it placed the team above, in standings order."""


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
        self._ranker = Ranker(season, seed)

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
        self._check_conference(conference)
        teams = [team for division in conference.divisions for team in division.teams]
        return self._teams(self._ranker.conference(self._ranked(teams)))

    def by_record(self, teams: Iterable[Team]) -> tuple[Team, ...]:
        """The teams, best first, by the game's list: W-L-T %, then the
        tie-breakers; no division winners first.

        Raises:
            ValueError: a team not of the current file.
        """
        listed = list(teams)
        for team in listed:
            if id(team) not in self._number:
                raise ValueError(
                    f"Not a team of the current file: {team.official_name!r}."
                )
        return self._teams(self._ranker.division(self._ranked(listed)))

    def seed_reasons(self, conference: Conference) -> dict[int, TieBreak]:
        """Each team's tie-break, keyed by `id(team)`: the first that placed it
        above teams level with it on W-L-T %, while ordering the conference's
        teams (`conference`), its seeds, as ESPN's REASON shows; else while
        ordering its division's winner. A team no tie-breaker placed has
        none; nobody does before any game is played.

        Raises:
            ValueError: not a conference of the current file.
        """
        self._check_conference(conference)
        ranker = self._ranker
        season = ranker.season
        if not any(season.results):
            return {}
        teams = [team for division in conference.divisions for team in division.teams]
        ranked = sorted(self._ranked(teams))
        winners = ranker.winners()
        reasons: dict[int, tuple[StepName, tuple[int, ...]]] = {}
        # The seeding comes first; a division winner no seeding tie placed
        # shows the tie that won it the division.
        decisions: list[Decision] = []
        first = [team for team in ranked if team in winners]
        rest = [team for team in ranked if team not in winners]
        tiers = ranker.order_tiers(first, DIVISION, decisions)
        tiers += ranker.order_tiers(rest, DIVISION, decisions)
        _first_reasons(decisions, _flat(tiers), reasons)
        for team in first:
            decisions = []
            members = sorted(season.division_members(season.division_of[team]))
            order = _flat(ranker.order_tiers(members, DIVISION, decisions))
            _first_reasons(decisions, order, reasons, only=team)
        return {
            id(self._teams((number,))[0]): TieBreak(step, self._teams(over))
            for number, (step, over) in reasons.items()
        }

    def _check_conference(self, conference: Conference) -> None:
        if not any(known is conference for known in self._current.conferences):
            raise ValueError(
                f"Not a conference of the current file: {conference.name!r}."
            )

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
        return _flat(self._division_tiers(teams))

    def conference(self, teams: Iterable[int]) -> tuple[int, ...]:
        return _flat(self._kept("conference", teams, self._winners_first))

    def rankings(self) -> tuple[int, ...]:
        return _flat(
            self._kept(
                "rankings",
                range(len(self.season.teams)),
                lambda group: self.order_tiers(group, RANKINGS),
            )
        )

    def division_order(self, division: int) -> tuple[int, ...]:
        """One of the season's own divisions, by the game's list."""
        return _flat(self.division_tiers(division))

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
        return _flat(self.order_tiers(teams, rules))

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


def _flat(tiers: Tiers) -> tuple[int, ...]:
    return tuple(team for tier in tiers for team in tier)


def _first_reasons(
    decisions: list[Decision],
    order: tuple[int, ...],
    reasons: dict[int, tuple[StepName, tuple[int, ...]]],
    only: int | None = None,
) -> None:
    """Give each team placed by a decision, or just `only`, the first one
    that placed it, unless it has one already; the teams it is over in
    `order`."""
    for step, top, rest in decisions:
        over = tuple(sorted(rest, key=order.index))
        for team in top:
            if team not in reasons and only in (None, team):
                reasons[team] = (step, over)
