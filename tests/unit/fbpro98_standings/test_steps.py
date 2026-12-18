"""Tests for athc.fbpro98_standings.steps: each tie-break step on its own,
on small leagues built in code."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from fractions import Fraction

from athc.fbpro98_standings import TeamTouchdownRecord, steps
from athc.fbpro98_standings.season import Season, season_of
from tests.unit.fbpro98_standings.leagues import Played, Shape, build_league, win

# Conference 1: division 1 is A, B, C; division 2 is D, E. Conference 2: F.
SHAPE = [[["A", "B", "C"], ["D", "E"]], [["F"]]]
A, B, C, D, E, F = range(6)


@dataclass
class _Context:
    season: Season
    orders: dict[int, tuple[int, ...]] = field(default_factory=dict)

    def division_order(self, division: int) -> tuple[int, ...]:
        return self.orders[division]


def _context(
    *games: Played,
    shape: Shape = SHAPE,
    playoffs: list[list[Played]] | None = None,
    touchdowns: Iterable[TeamTouchdownRecord] = (),
) -> _Context:
    return _Context(season_of(build_league(shape, games, playoffs or []), touchdowns))


def test_wlt_percentage_at_its_limits():
    # No game, a tie only, a win only, a loss only.
    assert steps.wlt_percentage(0, 0, 0) == 0
    assert steps.wlt_percentage(0, 1, 1) == steps.TIE_VALUE == Fraction(1, 4)
    assert steps.wlt_percentage(1, 0, 1) == 1
    assert steps.wlt_percentage(0, 0, 1) == 0
    # 9-6-1: nine wins and a quarter, over sixteen games.
    assert steps.wlt_percentage(9, 1, 16) == Fraction(37, 64)


def test_percentage_counts_a_tie_as_a_quarter_win_and_no_game_as_zero():
    context = _context(win("A", "B"), ("A", 10, "D", 10))
    assert steps.percentage(context.season.results[A]) == Fraction(5, 8)
    assert steps.percentage(context.season.results[F]) == 0


def test_win_percentage_counts_every_game():
    context = _context(win("A", "B"), win("A", "F"), win("B", "F"))
    assert steps.win_percentage([A, B, F], context) == {
        A: 1,
        B: Fraction(1, 2),
        F: 0,
    }


def test_head_to_head_counts_only_games_among_the_level_teams():
    # B beat A; A's win over D does not count.
    context = _context(win("B", "A"), win("A", "D"), win("D", "B"))
    assert steps.head_to_head([A, B], context) == {A: 0, B: 1}


def test_division_and_conference_percentage():
    # A: 2-1 in the division (B, B, C). B: 1-1 in the division (A, A), 2-1 in
    # the conference with its win over D; its win over F is outside it.
    context = _context(
        win("A", "B"), win("B", "A"), win("A", "C"), win("B", "D"), win("B", "F")
    )
    assert steps.division_percentage([A, B], context) == {
        A: Fraction(2, 3),
        B: Fraction(1, 2),
    }
    assert steps.conference_percentage([A, B], context) == {
        A: Fraction(2, 3),
        B: Fraction(2, 3),
    }


def test_net_points_by_kind_of_game():
    context = _context(
        win("A", "B", by=10),
        win("B", "A", by=20),
        win("A", "D", by=5),
        win("B", "F", by=7),
    )
    group = [A, B]
    assert steps.division_net_points(group, context) == {A: -10, B: 10}
    assert steps.net_points(group, context) == {A: -5, B: 17}


# A beat X twice and Y once; B beat Y; X beat Y. X is 1-2, Y 0-3.
SCHEDULE = [[["A", "B", "X", "Y"]]]
SCHEDULE_GAMES = (
    win("A", "X"),
    win("A", "X"),
    win("A", "Y"),
    win("B", "Y"),
    win("X", "Y"),
)


def test_strength_of_schedule_each_opponent_once_or_every_game():
    context = _context(*SCHEDULE_GAMES, shape=SCHEDULE)
    once = steps.strength_of_schedule(each_opponent_once=True)
    every = steps.strength_of_schedule(each_opponent_once=False)
    assert once([0, 1], context) == {0: Fraction(1, 6), 1: 0}
    assert every([0, 1], context) == {0: Fraction(2, 9), 1: 0}


def _imagined(context: _Context, *games: tuple[int, int]) -> _Context:
    # The context's season with these (winner, loser) games not played yet.
    return _Context(context.season.imagined(games))


def test_net_points_open_while_a_level_team_has_a_game_left():
    # A has a game left with D; B and C have none.
    context = _imagined(_context(win("A", "B", by=10)), (A, D))
    assert steps.net_points([A, B], context) is steps.OPEN
    assert steps.net_points([B, C], context) == {B: -10, C: 0}


def test_net_touchdowns_open_while_a_level_team_has_a_game_left():
    played = _context(
        touchdowns=[TeamTouchdownRecord(2, 3, 1), TeamTouchdownRecord(3, 1, 1)]
    )
    context = _imagined(played, (D, A))
    assert steps.net_touchdowns([A, B], context) is steps.OPEN
    assert steps.net_touchdowns([B, C], context) == {B: 2, C: 0}


def test_division_net_points_open_while_a_level_team_has_a_division_game_left():
    context = _imagined(_context(win("A", "C", by=7)), (B, A))
    assert steps.division_net_points([A, B], context) is steps.OPEN


def test_division_net_points_decide_when_only_non_division_games_are_left():
    # A and B each have a game left, both outside the division.
    played = _context(win("A", "C", by=7), win("B", "C", by=3))
    context = _imagined(played, (A, D), (B, F))
    assert steps.division_net_points([A, B], context) == {A: 7, B: 3}


def test_net_touchdowns_in_all_games():
    # Records are by team number, 1 to N: A is 1, B is 2; C has none.
    context = _context(
        touchdowns=[TeamTouchdownRecord(1, 10, 6), TeamTouchdownRecord(2, 3, 5)]
    )
    assert steps.net_touchdowns([A, B, C], context) == {A: 4, B: -2, C: 0}


def test_division_finish_for_teams_of_one_division():
    context = _context()
    context.orders[0] = (B, A, C)
    assert steps.division_finish([A, B], context) == {A: -1, B: 0}


def test_division_finish_skipped_for_teams_of_different_divisions():
    assert steps.division_finish([A, D], _context()) is None


def test_playoff_round():
    # Round 1: A over B, D over C; final: D over A.
    context = _context(playoffs=[[win("A", "B"), win("D", "C")], [win("D", "A")]])
    assert steps.playoff_round([A, B, C, D, E], context) == {
        A: 2,
        B: 1,
        C: 1,
        D: 3,
        E: 0,
    }
