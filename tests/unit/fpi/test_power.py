"""Tests for athc.fpi.power: the FPI tab's rows, on small leagues built in
code."""

from __future__ import annotations

import math

import pytest

from athc.fbpro98_lge import LgeFile
from athc.fpi.power import POINTS, PowerRow, fpi_of, power_rows
from athc.standings.records import Split
from tests.unit.fbpro98_standings.leagues import Played, Scheduled, build_league, win

# One division: A, B, C and D.
FOUR = [[["A", "B", "C", "D"]]]
SIX = [[["A", "B", "C", "D", "E", "F"]]]
# A win by 7 between level teams moves each rating 20 x ln 8 x 1/2 = 20.794.
SEVEN = 20 * math.log(8) * 0.5 / 25


def _rows(lge: LgeFile) -> dict[str, PowerRow]:
    return {row.team.name: row for row in power_rows(lge)}


def test_constants():
    assert POINTS == 25
    assert fpi_of(1505) == 0
    assert fpi_of(1530) == 1
    assert fpi_of(1455) == -2


def test_fpi_of_one_game():
    rows = _rows(build_league(FOUR, [("A", 24, "B", 17)]))
    assert pytest.approx(0.8318, abs=1e-4) == SEVEN
    assert rows["A"].fpi == pytest.approx(SEVEN)
    assert rows["B"].fpi == pytest.approx(-SEVEN)
    assert rows["C"].fpi == 0
    assert rows["A"].record == Split(1, 0, 0)
    assert rows["B"].record == Split(0, 1, 0)


def test_offense_and_defense_add_up_to_fpi():
    # 54 points in 4 team games: 13.5 a team a game. A scored 10.5 more and
    # allowed 3.5 more: offense (0.832 + 10.5 + 3.5) / 2, defense
    # (0.832 - 10.5 - 3.5) / 2. C scored 3.5 fewer and allowed 10.5 fewer.
    rows = _rows(build_league(FOUR, [("A", 24, "B", 17), ("C", 10, "D", 3)]))
    assert rows["A"].offense == pytest.approx(7.416, abs=1e-3)
    assert rows["A"].defense == pytest.approx(-6.584, abs=1e-3)
    assert rows["C"].offense == pytest.approx(-6.584, abs=1e-3)
    assert rows["C"].defense == pytest.approx(7.416, abs=1e-3)
    for row in rows.values():
        assert row.offense + row.defense == pytest.approx(row.fpi)


def test_a_team_without_a_game_has_no_offense_or_defense():
    rows = _rows(build_league(FOUR, [("A", 24, "B", 17)]))
    assert (rows["C"].offense, rows["C"].defense) == (0, 0)


def test_playoff_games_do_not_count():
    lge = build_league(FOUR, [("A", 24, "B", 17)], playoffs=[[("C", 40, "D", 0)]])
    rows = _rows(lge)
    assert rows["C"].record == Split(0, 0, 0)
    assert (rows["C"].fpi, rows["C"].offense, rows["C"].sos) == (0, 0, None)
    # The league's average is the regular season's, 41 points in 2 team
    # games: A scored 3.5 more and allowed 3.5 fewer, so each half is even.
    assert rows["A"].offense == pytest.approx(SEVEN / 2)
    assert rows["A"].defense == pytest.approx(SEVEN / 2)


def test_rank_ties_keep_file_order():
    # No game played, one week left.
    lge = build_league(FOUR, left=[[("A", "B"), ("C", "D")]])
    rows = power_rows(lge)
    assert [row.team.name for row in rows] == ["A", "B", "C", "D"]
    assert [row.rank for row in rows] == [1, 2, 3, 4]
    for row in rows:
        assert (row.fpi, row.offense, row.defense) == (0, 0, 0)
        assert row.record == Split(0, 0, 0)
        assert row.trend is None
        assert row.sos is None
    # Every opponent left is level: file order.
    assert [row.remaining_sos for row in rows] == [1, 2, 3, 4]


# C beats D by 31 and E beats F by 10: C, E, A, B, F, D. Then A beats C by 40
# and passes E too: A, E, B, C, F, D.
THREE_WEEKS: list[Played] = [("C", 31, "D", 0), ("E", 20, "F", 10), ("A", 50, "C", 10)]


@pytest.mark.parametrize(
    ("games", "left", "trends"),
    [
        ([], [], dict.fromkeys("ABCDEF")),
        (THREE_WEEKS[:1], [], dict.fromkeys("ABCDEF")),
        # A week not played yet is not a week with games.
        (THREE_WEEKS[:1], [[("A", "B")]], dict.fromkeys("ABCDEF")),
        (THREE_WEEKS, [], {"A": 2, "B": 1, "C": -3, "D": 0, "E": 0, "F": 0}),
    ],
    ids=["no week", "one week", "one week and one left", "three weeks"],
)
def test_trend_needs_two_weeks_with_games(
    games: list[Played], left: list[list[Scheduled]], trends: dict[str, int | None]
):
    rows = _rows(build_league(SIX, games, left=left))
    assert {name: row.trend for name, row in rows.items()} == trends


def test_trend_is_the_rank_before_less_the_rank_now():
    rows = _rows(build_league(SIX, THREE_WEEKS))
    ranks = {name: row.rank for name, row in rows.items()}
    assert ranks == {"A": 1, "E": 2, "B": 3, "C": 4, "F": 5, "D": 6}
    before = {
        name: row.rank
        for name, row in _rows(build_league(SIX, THREE_WEEKS[:2])).items()
    }
    assert before == {"C": 1, "E": 2, "A": 3, "B": 4, "F": 5, "D": 6}


def test_sos_ranks_by_opponents_average_fpi():
    # B met the best team, D the next, then C and A.
    rows = _rows(build_league(FOUR, [("A", 31, "B", 0), ("C", 20, "D", 10)]))
    assert {name: row.sos for name, row in rows.items()} == {
        "B": 1,
        "D": 2,
        "C": 3,
        "A": 4,
    }


def test_sos_counts_an_opponent_once_per_game():
    # P is the best team and Q the worst. X met P twice and Q once, Y each
    # once: X's schedule is the harder. Counting an opponent once would leave
    # them level, and Y first, in file order.
    shape = [[["Y", "X", "P", "Q"]]]
    games = [
        win("P", "Q", by=40),
        win("P", "X"),
        win("P", "X"),
        win("X", "Q"),
        win("P", "Y"),
        win("Y", "Q"),
    ]
    rows = _rows(build_league(shape, games))
    assert rows["P"].fpi > rows["Q"].fpi
    assert rows["X"].sos is not None and rows["Y"].sos is not None
    assert rows["X"].sos < rows["Y"].sos


def test_sos_only_for_a_team_that_has_played():
    rows = _rows(build_league(FOUR, [("A", 31, "B", 0)]))
    assert {name: row.sos for name, row in rows.items()} == {
        "B": 1,
        "A": 2,
        "C": None,
        "D": None,
    }


def test_remaining_sos():
    # A is the best team and B the worst: C has A left, D has B.
    played = [("A", 31, "B", 0)]
    lge = build_league(FOUR, played, left=[[("C", "A"), ("D", "B")]])
    assert {name: row.remaining_sos for name, row in _rows(lge).items()} == {
        "C": 1,
        "A": 2,
        "B": 3,
        "D": 4,
    }
    over = _rows(build_league(FOUR, played))
    assert {row.remaining_sos for row in over.values()} == {None}
    # Only a team with a game left has a rank.
    one = _rows(build_league(FOUR, played, left=[[("C", "A")]]))
    assert {name: row.remaining_sos for name, row in one.items()} == {
        "C": 1,
        "A": 2,
        "B": None,
        "D": None,
    }


def test_rows_are_in_rank_order():
    rows = power_rows(build_league(SIX, THREE_WEEKS))
    assert [row.rank for row in rows] == [1, 2, 3, 4, 5, 6]
    assert [row.team.name for row in rows] == ["A", "E", "B", "C", "F", "D"]
    assert [row.fpi for row in rows] == sorted((row.fpi for row in rows), reverse=True)
