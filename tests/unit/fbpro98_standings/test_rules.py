"""Tests for athc.fbpro98_standings.rules: the division list and the
rankings list as data."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from athc.fbpro98_standings import steps
from athc.fbpro98_standings.rules import DIVISION, RANKINGS
from athc.fbpro98_standings.season import Season, season_of
from tests.unit.fbpro98_standings.leagues import build_league, win

# A beat X twice and Y once; B beat Y; X beat Y. X is 1-2, Y 0-3. A and B
# are teams 0 and 1.
SCHEDULE = build_league(
    [[["A", "B", "X", "Y"]]],
    [win("A", "X"), win("A", "X"), win("A", "Y"), win("B", "Y"), win("X", "Y")],
)


@dataclass
class _Context:
    season: Season

    def division_order(self, division: int) -> tuple[int, ...]:
        raise AssertionError("not used")


def test_division_list_is_the_manuals():
    assert DIVISION.sort == (steps.win_percentage,)
    assert DIVISION.breakers[:5] == (
        steps.head_to_head,
        steps.division_percentage,
        steps.conference_percentage,
        steps.division_net_points,
        steps.net_points,
    )
    assert DIVISION.breakers[6:] == (steps.net_touchdowns,)


def test_division_strength_of_schedule_counts_each_opponent_once():
    # A: X's three games and Y's three, X once although met twice: 1 win in 6.
    context = _Context(season_of(SCHEDULE))
    assert DIVISION.breakers[5]([0, 1], context) == {0: Fraction(1, 6), 1: 0}


def test_rankings_list():
    assert RANKINGS.sort[:2] == (steps.playoff_round, steps.win_percentage)
    assert RANKINGS.breakers == (steps.division_finish, steps.net_points)


def test_rankings_strength_of_schedule_counts_every_game():
    # A: X's three games twice and Y's three: 2 wins in 9.
    context = _Context(season_of(SCHEDULE))
    assert RANKINGS.sort[2]([0, 1], context) == {0: Fraction(2, 9), 1: 0}
