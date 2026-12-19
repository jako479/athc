"""Tests for athc.standings.elo: FiveThirtyEight's NFL Elo, every team
starting equal, no home edge."""

from __future__ import annotations

import math

import pytest

from athc.fbpro98_lge import Game, LgeFile
from athc.standings.elo import START, K, home_chance, ratings
from tests.unit.fbpro98_standings.leagues import build_league, real_lge

# One division: A, B and C.
ABC = [[["A", "B", "C"]]]


def _by_name(lge: LgeFile) -> dict[str, float]:
    found = ratings(lge)
    return {team.name: found[id(team)] for team in lge.teams}


def test_constants():
    assert START == 1505
    assert K == 20


def test_everyone_starts_at_1505():
    lge = real_lge("PNFL-before-week1.lge")
    assert set(ratings(lge).values()) == {1505}
    assert len(ratings(lge)) == 18


def test_equal_teams_even():
    assert home_chance(1505, 1505) == 0.5


def test_hundred_points_is_about_64_percent():
    assert round(home_chance(1600, 1500), 4) == 0.6401
    assert round(home_chance(1500, 1600), 4) == 0.3599


def test_update_after_a_win():
    # A beats B 20-10 at home, both 1505: chance 1/2, margin 10, D = 2.2,
    # mult = ln(11), shift = 20 x ln(11) x 1/2 = 23.979.
    lge = build_league(ABC, [("A", 20, "B", 10)])
    shift = 20 * math.log(11) * 2.2 / 2.2 * 0.5
    assert _by_name(lge) == pytest.approx(
        {"A": 1505 + shift, "B": 1505 - shift, "C": 1505}
    )
    assert shift == pytest.approx(23.979, abs=1e-3)


def test_update_after_an_upset():
    # Then B beats A 17-14 at B: B 1481.021, A 1528.979; B's chance 0.43142;
    # D = (1481.021 - 1528.979) x 0.001 + 2.2; mult = ln(4) x 2.2 / D.
    lge = build_league(ABC, [("A", 20, "B", 10), ("B", 17, "A", 14)])
    first = 20 * math.log(11) * 0.5
    a, b = 1505 + first, 1505 - first
    chance = 1 / (10 ** (-(b - a) / 400) + 1)
    mult = math.log(4) * 2.2 / ((b - a) * 0.001 + 2.2)
    shift = 20 * mult * (1 - chance)
    assert chance == pytest.approx(0.43142, abs=1e-5)
    assert shift == pytest.approx(16.116, abs=1e-3)
    assert _by_name(lge) == pytest.approx({"A": a - shift, "B": b + shift, "C": 1505})


def test_update_after_a_tie():
    # After A's 20-10 win, B ties A 14-14 at B: result 1/2, D = 1.0, mult =
    # ln(2) x 2.2; B gains 20 x mult x (1/2 - 0.43142) = 2.092.
    lge = build_league(ABC, [("A", 20, "B", 10), ("B", 14, "A", 14)])
    first = 20 * math.log(11) * 0.5
    a, b = 1505 + first, 1505 - first
    chance = 1 / (10 ** (-(b - a) / 400) + 1)
    shift = 20 * math.log(2) * 2.2 / 1.0 * (0.5 - chance)
    assert shift == pytest.approx(2.092, abs=1e-3)
    assert _by_name(lge) == pytest.approx({"A": a - shift, "B": b + shift, "C": 1505})


def test_tie_between_equal_teams_changes_nothing():
    lge = build_league(ABC, [("A", 7, "B", 7)])
    assert _by_name(lge) == {"A": 1505, "B": 1505, "C": 1505}


def _play(
    rating: dict[str, float], home: str, home_score: int, away: str, away_score: int
):
    # The spec's formula, the tests' own copy.
    chance = 1 / (10 ** (-(rating[home] - rating[away]) / 400) + 1)
    margin = home_score - away_score
    result = 1.0 if margin > 0 else 0.0 if margin < 0 else 0.5
    if margin:
        winner, loser = (home, away) if margin > 0 else (away, home)
        d = (rating[winner] - rating[loser]) * 0.001 + 2.2
    else:
        d = 1.0
    shift = 20 * math.log(max(abs(margin), 1) + 1) * 2.2 / d * (result - chance)
    rating[home] += shift
    rating[away] -= shift


def test_ratings_follow_week_then_file_order():
    # Week 1 holds two games, A-B then B-C; week 2 holds C-A. B's rating
    # after A-B decides B-C's chance, so the order shows.
    lge = build_league(ABC)
    teams = {team.name: team for team in lge.teams}
    played = [
        [("A", 30, "B", 3), ("B", 21, "C", 20)],
        [("C", 24, "A", 10)],
    ]
    lge.weeks = [
        [Game(teams[home], hs, teams[away], aws) for home, hs, away, aws in week]
        for week in played
    ]
    in_order = dict.fromkeys(teams, 1505.0)
    for week in played:
        for game in week:
            _play(in_order, *game)
    reversed_order = dict.fromkeys(teams, 1505.0)
    for game in [played[1][0], played[0][1], played[0][0]]:
        _play(reversed_order, *game)
    assert _by_name(lge) == pytest.approx(in_order)
    assert _by_name(lge) != pytest.approx(reversed_order)


def test_playoff_games_do_not_count():
    lge = build_league(ABC, playoffs=[[("A", 30, "B", 3)]])
    assert set(ratings(lge).values()) == {1505}


# One game a week: A beats B, then C beats A.
TWO_WEEKS = [("A", 20, "B", 10), ("C", 24, "A", 10)]


def _after(lge: LgeFile, weeks: int) -> dict[str, float]:
    found = ratings(lge, weeks)
    return {team.name: found[id(team)] for team in lge.teams}


def test_ratings_after_no_week_are_the_start():
    lge = build_league(ABC, TWO_WEEKS)
    assert _after(lge, 0) == {"A": 1505, "B": 1505, "C": 1505}


def test_ratings_after_one_week():
    lge = build_league(ABC, TWO_WEEKS)
    first = build_league(ABC, TWO_WEEKS[:1], left=[[("C", "A")]])
    assert _after(lge, 1) == _by_name(first)
    assert _after(lge, 1) != _by_name(lge)


def test_ratings_after_every_week_is_the_default():
    lge = build_league(ABC, TWO_WEEKS)
    assert len(lge.weeks) == 2
    assert _after(lge, 2) == _by_name(lge)
    # A week more than the file has changes nothing.
    assert _after(lge, 3) == _by_name(lge)
