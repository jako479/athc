"""The tie-break steps.

Each step gives every level team a value, higher is better, or None when it
does not apply to these teams; the ranking then skips it. Values are exact
(`Fraction`), so equal records compare equal. A step on scores gives `OPEN`
when a level team has an imagined game it counts: that game's margin is
unknown, so the step could order the level teams any way.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from fractions import Fraction
from functools import cache
from typing import Final, Protocol

from athc.fbpro98_standings.season import Result, Season

Value = Fraction | int
Values = Mapping[int, Value]


class Open:
    """The type of `OPEN`."""

    __slots__ = ()

    def __repr__(self) -> str:
        return "OPEN"


OPEN: Final = Open()
"""A step's answer when the games left could order the level teams any way."""


class Context(Protocol):
    """What a step may look at besides the level teams."""

    season: Season

    def division_order(self, division: int) -> tuple[int, ...]:
        """The season's division, in its division standings."""
        ...


Step = Callable[[Sequence[int], Context], Values | Open | None]


TIE_VALUE: Final = Fraction(1, 4)
"""What a tie counts as: a quarter of a win, as in the game."""


@cache
def wlt_percentage(wins: int, ties: int, games: int) -> Fraction:
    """W-L-T percentage of `games` played: the wins plus each tie's
    `TIE_VALUE`, over the games; 0 with no game."""
    # Cached: `percentage` asks for every team of every imagined season, and
    # few records are possible, so each value is made once.
    return (wins + ties * TIE_VALUE) / games if games else Fraction(0)


def percentage(results: Iterable[Result]) -> Fraction:
    """W-L-T percentage of the results (`wlt_percentage`); 0 with no game."""
    # A plain loop: this runs for every team of every imagined season.
    wins = ties = games = 0
    for game in results:
        games += 1
        if game.scored > game.allowed:
            wins += 1
        elif game.scored == game.allowed:
            ties += 1
    return wlt_percentage(wins, ties, games)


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


def net_points(group: Sequence[int], context: Context) -> Values | Open:
    """Points for minus points against, in every game; open while a level
    team has a game left."""
    results = context.season.results
    if _any_open(group, context):
        return OPEN
    return {
        team: sum(game.scored - game.allowed for game in results[team])
        for team in group
    }


def division_net_points(group: Sequence[int], context: Context) -> Values | Open:
    """Net points in division games; open while a level team has a division
    game left."""
    results = context.season.results
    if any(game.open and game.division for team in group for game in results[team]):
        return OPEN
    return {
        team: sum(game.scored - game.allowed for game in results[team] if game.division)
        for team in group
    }


def net_touchdowns(group: Sequence[int], context: Context) -> Values | Open:
    """Touchdowns scored minus touchdowns allowed, in every game; open while a
    level team has a game left."""
    season = context.season
    if _any_open(group, context):
        return OPEN
    return {team: season.net_touchdowns[team] for team in group}


def _any_open(group: Sequence[int], context: Context) -> bool:
    results = context.season.results
    return any(game.open for team in group for game in results[team])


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
