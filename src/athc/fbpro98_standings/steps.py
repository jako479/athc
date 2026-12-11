"""The tie-break steps.

Each step gives every level team a value, higher is better, or None when it
does not apply to these teams; the ranking then skips it. Values are exact
(`Fraction`), so equal records compare equal.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from fractions import Fraction
from typing import Protocol

from athc.fbpro98_standings.season import Result, Season

Value = Fraction | int
Values = Mapping[int, Value]


class Context(Protocol):
    """What a step may look at besides the level teams."""

    season: Season

    def division_order(self, division: int) -> tuple[int, ...]:
        """The season's division, in its division standings."""
        ...


Step = Callable[[Sequence[int], Context], Values | None]


def percentage(results: Iterable[Result]) -> Fraction:
    """W-L-T percentage, a tie counting half a win; 0 with no game."""
    games = tuple(results)
    if not games:
        return Fraction(0)
    points = sum(2 if game.won else 0 if game.lost else 1 for game in games)
    return Fraction(points, 2 * len(games))


def win_percentage(group: Sequence[int], context: Context) -> Values:
    """W-L-T % in every game."""
    results = context.season.results
    return {team: percentage(results[team]) for team in group}


def head_to_head(group: Sequence[int], context: Context) -> Values:
    """W-L-T % in the games among the level teams only."""
    results = context.season.results
    level = set(group)
    return {
        team: percentage(game for game in results[team] if game.opponent in level)
        for team in group
    }


def division_percentage(group: Sequence[int], context: Context) -> Values:
    """W-L-T % in division games."""
    results = context.season.results
    return {
        team: percentage(game for game in results[team] if game.division)
        for team in group
    }


def conference_percentage(group: Sequence[int], context: Context) -> Values:
    """W-L-T % in conference games."""
    results = context.season.results
    return {
        team: percentage(game for game in results[team] if game.conference)
        for team in group
    }


def strength_of_schedule(each_opponent_once: bool) -> Step:
    """Combined W-L-T % of the opponents, tougher higher: each opponent once
    (the manual's), or once per game against it (the rankings')."""

    def step(group: Sequence[int], context: Context) -> Values:
        results = context.season.results
        values: dict[int, Value] = {}
        for team in group:
            opponents = [game.opponent for game in results[team]]
            if each_opponent_once:
                opponents = list(dict.fromkeys(opponents))
            values[team] = percentage(
                game for opponent in opponents for game in results[opponent]
            )
        return values

    return step


def net_points(group: Sequence[int], context: Context) -> Values:
    """Points for minus points against, in every game."""
    results = context.season.results
    return {
        team: sum(game.scored - game.allowed for game in results[team])
        for team in group
    }


def division_net_points(group: Sequence[int], context: Context) -> Values:
    """Net points in division games."""
    results = context.season.results
    return {
        team: sum(game.scored - game.allowed for game in results[team] if game.division)
        for team in group
    }


def net_touchdowns(group: Sequence[int], context: Context) -> Values:
    """Touchdowns scored minus touchdowns allowed, in every game."""
    season = context.season
    return {team: season.net_touchdowns[team] for team in group}


def division_finish(group: Sequence[int], context: Context) -> Values | None:
    """Level teams all of one division keep their order in its standings;
    skipped for teams of different divisions."""
    divisions = {context.season.division_of[team] for team in group}
    if len(divisions) != 1:
        return None
    order = context.division_order(divisions.pop())
    return {team: -order.index(team) for team in group}


def playoff_round(group: Sequence[int], context: Context) -> Values:
    """The playoff round reached; the final's winner highest."""
    season = context.season
    return {team: season.playoff_round[team] for team in group}
