"""Tests for the scheduler method: league standings by playoff round,
record, strength of schedule (every game), division finish and point
differential; conference standings in league order; division standings by
the game's steps without net touchdowns."""

from __future__ import annotations

import pytest

from athc.fbpro98_standings import Standings, TeamTouchdownRecord, steps
from athc.fbpro98_standings.methods import GAME, SCHEDULER
from tests.unit.fbpro98_standings.leagues import build_league, names, real_lge, win

# The 2048 standings file's overall order (git dade898^,
# config/release/leagues/PNFL/standings/2048.league.ini), in the 2047 file's
# names: Baltimore became Los Angeles for 2048.
OVERALL_2047 = (
    "Miami",
    "Minnesota",
    "Baltimore",
    "Chicago",
    "Denver",
    "Washington",
    "Atlanta",
    "Las Vegas",
    "New England",
    "Green Bay",
    "Cincinnati",
    "New York",
    "San Francisco",
    "Jacksonville",
    "Philadelphia",
    "Pittsburgh",
    "Seattle",
    "Buffalo",
)

# The 2047 standings file's overall order (git dade898^, 2047.league.ini) in
# the 2046 file's names. That file's overall section was written with New
# York A as Baltimore and Indianapolis as Cincinnati; Houston became Miami
# and New York N became New York.
OVERALL_2046 = (
    "Pittsburgh",
    "Washington",
    "Minnesota",
    "New York A",
    "Houston",
    "Buffalo",
    "Seattle",
    "San Francisco",
    "Indianapolis",
    "Las Vegas",
    "Philadelphia",
    "Chicago",
    "Green Bay",
    "Denver",
    "Jacksonville",
    "Atlanta",
    "New York N",
    "New England",
)


@pytest.mark.parametrize("standings", ["division", "league"])
def test_scheduler_lists_have_no_net_touchdowns(standings):
    rules = getattr(SCHEDULER, standings)
    assert steps.net_touchdowns not in rules.sort + rules.breakers


def test_scheduler_division_list_is_the_games_without_net_touchdowns():
    assert SCHEDULER.division.sort == GAME.division.sort
    assert SCHEDULER.division.breakers == GAME.division.breakers[:-1]


@pytest.mark.parametrize(
    ("shape", "games", "b"),
    [
        ([[["A", "B", "C"]]], [win("A", "C"), win("B", "C")], 2),
        ([[["A", "C"], ["B", "D"]]], [win("A", "C"), win("B", "D")], 3),
    ],
    ids=["one division", "two divisions"],
)
def test_scheduler_ignores_net_touchdowns(shape, games, b):
    # A and B are level through every scheduler step. In one division (each
    # beat C by the same score) the division list ends at the coin and the
    # league list follows the division finish; in two divisions (A beat C, B
    # beat D) division finish is skipped and the league list ends at the
    # coin. So the records never move A or B, whichever they favor; every
    # order is with seed 0, or the coin would differ. B is team `b`.
    lge = build_league(shape, games)

    def orders(records: tuple[TeamTouchdownRecord, ...]):
        standings = Standings(lge, method="scheduler", seed=0, touchdowns=records)
        divisions = tuple(
            names(standings.division(division))
            for conference in lge.conferences
            for division in conference.divisions
        )
        return divisions, names(standings.league())

    without = orders(())
    assert (
        orders((TeamTouchdownRecord(1, 3, 1), TeamTouchdownRecord(b, 1, 1))) == without
    )
    assert (
        orders((TeamTouchdownRecord(1, 1, 1), TeamTouchdownRecord(b, 3, 1))) == without
    )


def test_scheduler_league_matches_the_2048_standings_file():
    lge = real_lge("PNFL-after-super-bowl.lge")
    assert names(Standings(lge, method="scheduler", seed=0).league()) == OVERALL_2047


def test_scheduler_league_breaks_a_division_tie_on_division_finish():
    # Chicago and Green Bay: both 6-10, out of the playoffs, equal strength of
    # schedule, one division; Chicago finished above Green Bay in it.
    lge = real_lge("PNFL-2046-after-super-bowl.lge")
    assert names(Standings(lge, method="scheduler", seed=0).league()) == OVERALL_2046


@pytest.mark.parametrize(
    ("games", "expected"),
    [
        ([win("A", "C"), win("B", "D"), win("C", "D")], ("A", "B")),
        ([win("A", "C"), win("B", "D"), win("D", "C")], ("B", "A")),
    ],
    ids=["A's opponent tougher", "B's opponent tougher"],
)
def test_scheduler_strength_of_schedule_is_the_last_step_before_the_coin(
    games, expected
):
    # Division 1 is A and B, division 2 is C and D. A beat C and B beat D by
    # the same score: level through net points. The game between C and D
    # leaves one opponent 1-1 and the other 0-2. Strength of schedule is the
    # list's last step, so the seed fixes the coin that would otherwise
    # decide, and the two leagues show the step deciding, not the coin.
    lge = build_league([[["A", "B"], ["C", "D"]]], games)
    standings = Standings(lge, method="scheduler", seed=0)
    assert names(standings.division(lge.conferences[0].divisions[0])) == expected


@pytest.mark.parametrize("method", ["scheduler", "nfl"])
def test_league_playoff_round_comes_before_the_record(method):
    # A, the champion, went out last; E lost the final after a bye, which
    # counts by the later round; C, 1-1 and out in round 2, is above B, 2-0
    # and out in round 1; D, 0-2 and out in round 1, is above F, 0-2 with no
    # playoff game.
    lge = build_league(
        [[["A", "B", "C", "D", "E", "F"]]],
        [win("B", "C"), win("B", "F"), win("C", "D"), win("A", "F"), win("E", "D")],
        [[win("A", "B"), win("C", "D")], [win("A", "C")], [win("A", "E")]],
    )
    assert names(Standings(lge, method=method).league()) == (
        "A",
        "E",
        "C",
        "B",
        "D",
        "F",
    )


@pytest.mark.parametrize("method", ["scheduler", "nfl"])
def test_league_strength_of_schedule_sorts_before_the_tie_breakers(method):
    # A, B and X are 1-1, 1-1 and 2-2 behind D (2-1), ahead of C (1-2).
    # Strength of schedule, every game counted: B 3/5 (A, D), X 1/2 (C and
    # D twice each), A 2/5 (B, C). B is above A although A beat B: the
    # NFL's head-to-head and the scheduler's division finish would both
    # reverse them.
    lge = build_league(
        [[["A", "B"], ["C", "D", "X"]]],
        [
            win("A", "B"),
            win("C", "A"),
            win("B", "D"),
            win("X", "C"),
            win("X", "C"),
            win("D", "X"),
            win("D", "X"),
        ],
    )
    assert names(Standings(lge, method=method).league()) == ("D", "B", "X", "A", "C")


def test_scheduler_strength_of_schedule_comes_before_division_finish():
    # Division 1 is A and B, 1-0 each. A's opponent C is 1-1 (it beat E),
    # B's D is 0-2, so A is first by strength of schedule although the
    # division finishes B, A (level through division net points, B's +20
    # over A's +1 in all games). Then C above E, their opponents' 2/3 to 1/4.
    lge = build_league(
        [[["A", "B"], ["C", "D", "E"]]],
        [win("A", "C", by=1), win("B", "D", by=20), win("C", "E"), win("E", "D")],
    )
    assert names(Standings(lge, method="scheduler").league()) == (
        "A",
        "B",
        "C",
        "E",
        "D",
    )


@pytest.mark.parametrize(
    ("games", "expected"),
    [
        ([win("A", "B", by=20), win("C", "D", by=5)], ("A", "C", "D", "B")),
        ([win("A", "B", by=5), win("C", "D", by=20)], ("C", "A", "B", "D")),
    ],
    ids=["A by more", "C by more"],
)
def test_scheduler_division_finish_skipped_across_divisions(games, expected):
    # A and C (1-0) and B and D (0-1) are level through strength of schedule
    # in different divisions: division finish is skipped and net points, the
    # list's last step, decides. The seed fixes the coin that would
    # otherwise, and the two margins show the step deciding, not the coin.
    lge = build_league([[["A", "B"], ["C", "D"]]], games)
    assert names(Standings(lge, method="scheduler", seed=0).league()) == expected


def test_scheduler_division_finish_overrides_point_differential():
    # A, B and C are 1-1 in one division with equal strength of schedule. The
    # division's order is B, C, A (B on division net points, then C over A
    # head-to-head); point differential alone would give B, A, C.
    lge = build_league(
        [[["A", "B", "C"]]],
        [win("A", "B", by=1), win("B", "C", by=30), win("C", "A", by=1)],
    )
    assert names(Standings(lge, method="scheduler").league()) == ("B", "C", "A")


def test_scheduler_conference_standings_follow_the_league_order():
    lge = real_lge("PNFL-after-super-bowl.lge")
    standings = Standings(lge, method="scheduler", seed=0)
    for conference in lge.conferences:
        members = {
            team.name for division in conference.divisions for team in division.teams
        }
        expected = tuple(name for name in OVERALL_2047 if name in members)
        assert names(standings.conference(conference)) == expected


def test_scheduler_conference_standings_follow_the_league_order_on_a_built_league():
    # Division 1 is A and B, division 2 is C and D: A 2-1, B 1-1, C 1-2 and
    # D 0-1 in the league order, where the game and the NFL put the division
    # winners A and C first.
    lge = build_league(
        [[["A", "B"], ["C", "D"]], [["X", "Y"]]],
        [
            win("A", "B"),
            win("A", "Y"),
            win("C", "A"),
            win("B", "X"),
            win("X", "C"),
            win("X", "C"),
            win("Y", "D"),
        ],
    )
    standings = Standings(lge, method="scheduler")
    assert names(standings.conference(lge.conferences[0])) == ("A", "B", "C", "D")
