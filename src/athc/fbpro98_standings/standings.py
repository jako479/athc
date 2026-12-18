"""Standings: a league's division and conference standings by the game's
rules, and its 1-to-N rankings."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from athc.fbpro98_lge import Conference, Division, LgeFile, Team
from athc.fbpro98_standings.known import known_places
from athc.fbpro98_standings.moves import match
from athc.fbpro98_standings.ranker import Decision, Ranker, flat
from athc.fbpro98_standings.rules import DIVISION, StepName
from athc.fbpro98_standings.season import season_of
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
            self._ranked_file = current
        else:
            self._ranked_of = match(previous, current, team_moves or {})
            self._ranked_file = previous
        self._current_of = {
            ranked: number for number, ranked in enumerate(self._ranked_of)
        }
        self._ranker = Ranker(season_of(self._ranked_file, touchdowns), seed)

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
        _first_reasons(decisions, flat(tiers), reasons)
        for team in first:
            decisions = []
            members = sorted(season.division_members(season.division_of[team]))
            order = flat(ranker.order_tiers(members, DIVISION, decisions))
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
        places = known_places(self._ranked_file, self._ranker)
        team_at = {place: team for team, place in places.items()}
        teams = self._current.teams
        return tuple(
            teams[self._current_of[team_at[place]]] if place in team_at else None
            for place in range(1, len(teams) + 1)
        )

    def _ranked(self, teams: Iterable[Team]) -> tuple[int, ...]:
        # The current teams' numbers in the season being ranked.
        return tuple(self._ranked_of[self._number[id(team)]] for team in teams)

    def _teams(self, numbers: Iterable[int]) -> tuple[Team, ...]:
        teams = self._current.teams
        return tuple(teams[self._current_of[number]] for number in numbers)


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
