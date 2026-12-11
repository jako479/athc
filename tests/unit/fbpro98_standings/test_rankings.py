"""Tests for the rankings: every team 1 to N by playoff round reached, W-L-T
%, strength of schedule (every game), division finish and net points."""

from __future__ import annotations

import pytest

from athc.fbpro98_standings import Standings, TeamTouchdownRecord
from tests.unit.fbpro98_standings.leagues import (
    build_league,
    names,
    real_lge,
    real_touchdowns,
    win,
)

# The 2048 standings file's overall order (git dade898^,
# config/release/leagues/PNFL/standings/2048.league.ini), in the 2047 file's
# names: Baltimore became Los Angeles for 2048.
RANKINGS_2047 = (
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
RANKINGS_2046 = (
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

# The PCFL after its final, worked out by hand from the file's games: the
# champion Texas, the runner-up Tennessee; out in round 2 Notre Dame (8-4)
# and Arkansas (7-5); out in round 1 Ohio State and Boston College (8-4,
# strength of schedule 23/48 to 67/144), LSU (7-5), UCLA (6-6); the rest by
# record, ties by strength of schedule: Clemson (25/48) over Washington
# (23/48); Georgia (5/9), Penn State (19/36), USC (1/2), Oklahoma (35/72);
# Colorado; Miami (79/144) over Oregon (35/72); Michigan.
RANKINGS_PCFL = (
    "Texas",
    "Tennessee",
    "Notre Dame",
    "Arkansas",
    "Ohio State",
    "Boston College",
    "LSU",
    "UCLA",
    "Clemson",
    "Washington",
    "Georgia",
    "Penn State",
    "USC",
    "Oklahoma",
    "Colorado",
    "Miami",
    "Oregon",
    "Michigan",
)
# Its divisions by the manual's steps: Washington beat UCLA (both 6-6), Notre
# Dame beat Ohio State (both 8-4), Arkansas beat LSU (both 7-5).
DIVISIONS_PCFL = (
    ("Washington", "UCLA", "USC", "Oregon"),
    ("Notre Dame", "Ohio State", "Oklahoma", "Colorado", "Michigan"),
    ("Texas", "Boston College", "Clemson", "Penn State"),
    ("Tennessee", "Arkansas", "LSU", "Georgia", "Miami"),
)


def test_rankings_match_the_2048_standings_file():
    lge = real_lge("PNFL-after-super-bowl.lge")
    touchdowns = real_touchdowns("PNFL-after-super-bowl.dat")
    standings = Standings(lge, seed=0, touchdowns=touchdowns)
    assert names(standings.rankings()) == RANKINGS_2047


def test_rankings_break_a_division_tie_on_division_finish():
    # Chicago and Green Bay: both 6-10, out of the playoffs, equal strength of
    # schedule, one division; Chicago finished above Green Bay in it.
    lge = real_lge("PNFL-2046-after-super-bowl.lge")
    touchdowns = real_touchdowns("PNFL-2046-after-super-bowl.dat")
    standings = Standings(lge, seed=0, touchdowns=touchdowns)
    assert names(standings.rankings()) == RANKINGS_2046


def test_pcfl_rankings_and_divisions():
    lge = real_lge("PCFL-after-super-bowl.lge")
    touchdowns = real_touchdowns("PCFL-after-super-bowl.dat")
    standings = Standings(lge, seed=0, touchdowns=touchdowns)
    assert names(standings.rankings()) == RANKINGS_PCFL
    assert (
        tuple(
            names(standings.division(division))
            for conference in lge.conferences
            for division in conference.divisions
        )
        == DIVISIONS_PCFL
    )


def test_playoff_round_comes_before_the_record():
    # A, the champion, went out last; E lost the final after a bye, which
    # counts by the later round; C, 1-1 and out in round 2, is above B, 2-0
    # and out in round 1; D, 0-2 and out in round 1, is above F, 0-2 with no
    # playoff game.
    lge = build_league(
        [[["A", "B", "C", "D", "E", "F"]]],
        [win("B", "C"), win("B", "F"), win("C", "D"), win("A", "F"), win("E", "D")],
        [[win("A", "B"), win("C", "D")], [win("A", "C")], [win("A", "E")]],
    )
    assert names(Standings(lge).rankings()) == ("A", "E", "C", "B", "D", "F")


def test_a_team_in_a_scheduled_playoff_game_ranks_above_the_rest():
    # Round 1, A against B, is set but not played. A and B (0-1) rank above
    # C and D (1-0). Each pair is level through strength of schedule; the
    # division finish orders it on division net points: B (-10) above A
    # (-20), C (+20) above D (+10).
    lge = build_league(
        [[["A", "B", "C", "D"]]],
        [win("C", "A", by=20), win("D", "B")],
        unplayed=[[("A", "B")]],
    )
    assert names(Standings(lge).rankings()) == ("B", "A", "C", "D")


ROUND_ONE = [win("A", "B"), win("D", "C")]


@pytest.mark.parametrize(
    ("playoffs", "unplayed", "expected"),
    [
        ([ROUND_ONE], [[], [("A", "D")]], ("D", "A", "B", "C")),
        ([ROUND_ONE, [win("A", "D")]], [], ("A", "D", "B", "C")),
    ],
    ids=["final set", "final played"],
)
def test_a_final_not_played_decides_nothing(playoffs, unplayed, expected):
    # A (1-1) beat B and D (2-0) beat C in round 1. While the final is only
    # set, both have reached it and D's record puts it first; once A wins
    # it, A is first.
    lge = build_league(
        [[["A", "B", "C", "D"]]],
        [win("A", "C"), win("B", "A"), win("D", "C"), win("D", "B")],
        playoffs,
        unplayed=unplayed,
    )
    assert names(Standings(lge).rankings()) == expected


def test_strength_of_schedule_sorts_before_the_tie_breakers():
    # A, B and X are 1-1, 1-1 and 2-2 behind D (2-1), ahead of C (1-2).
    # Strength of schedule, every game counted: B 3/5 (A, D), X 1/2 (C and
    # D twice each), A 2/5 (B, C). B is above A although A beat B.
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
    assert names(Standings(lge).rankings()) == ("D", "B", "X", "A", "C")


def test_strength_of_schedule_comes_before_division_finish():
    # Division 1 is A and B, 1-0 each. A's opponent C is 1-1 (it beat E),
    # B's D is 0-2, so A is first by strength of schedule although the
    # division finishes B, A (level through division net points, B's +20
    # over A's +1 in all games). Then C above E, their opponents' 2/3 to 1/4.
    lge = build_league(
        [[["A", "B"], ["C", "D", "E"]]],
        [win("A", "C", by=1), win("B", "D", by=20), win("C", "E"), win("E", "D")],
    )
    assert names(Standings(lge).rankings()) == ("A", "B", "C", "E", "D")


@pytest.mark.parametrize(
    ("records", "expected"),
    [
        ((TeamTouchdownRecord(1, 3, 1), TeamTouchdownRecord(2, 1, 1)), ("A", "B")),
        ((TeamTouchdownRecord(1, 1, 1), TeamTouchdownRecord(2, 3, 1)), ("B", "A")),
    ],
    ids=["A up", "B up"],
)
def test_division_finish_follows_the_division_standings_net_touchdowns(
    records, expected
):
    # One division. A and B each beat C 20-10: level through every rankings
    # sort step and through the division list but for net touchdowns, so
    # the division standings' last step orders them here too. A is team 1,
    # B team 2.
    lge = build_league([[["A", "B", "C"]]], [win("A", "C"), win("B", "C")])
    standings = Standings(lge, seed=0, touchdowns=records)
    assert names(standings.rankings()) == (*expected, "C")


def test_net_touchdowns_never_order_teams_of_different_divisions():
    # Division 1 is A and C, division 2 B and D. A beat C and B beat D by the
    # same score: level through net points, division finish skipped; the
    # coin orders them, whichever team the records favor.
    lge = build_league([[["A", "C"], ["B", "D"]]], [win("A", "C"), win("B", "D")])

    def ranked(records: tuple[TeamTouchdownRecord, ...]) -> tuple[str, ...]:
        return names(Standings(lge, seed=0, touchdowns=records).rankings())

    without = ranked(())
    assert ranked((TeamTouchdownRecord(1, 3, 1), TeamTouchdownRecord(3, 1, 1))) == (
        without
    )
    assert ranked((TeamTouchdownRecord(1, 1, 1), TeamTouchdownRecord(3, 3, 1))) == (
        without
    )


@pytest.mark.parametrize(
    ("games", "expected"),
    [
        ([win("A", "B", by=20), win("C", "D", by=5)], ("A", "C", "D", "B")),
        ([win("A", "B", by=5), win("C", "D", by=20)], ("C", "A", "B", "D")),
    ],
    ids=["A by more", "C by more"],
)
def test_division_finish_skipped_across_divisions(games, expected):
    # A and C (1-0) and B and D (0-1) are level through strength of schedule
    # in different divisions: division finish is skipped and net points, the
    # list's last step, decides. The seed fixes the coin that would
    # otherwise, and the two margins show the step deciding, not the coin.
    lge = build_league([[["A", "B"], ["C", "D"]]], games)
    assert names(Standings(lge, seed=0).rankings()) == expected


def test_division_finish_overrides_net_points():
    # A, B and C are 1-1 in one division with equal strength of schedule. The
    # division's order is B, C, A (B on division net points, then C over A
    # head-to-head); net points alone would give B, A, C.
    lge = build_league(
        [[["A", "B", "C"]]],
        [win("A", "B", by=1), win("B", "C", by=30), win("C", "A", by=1)],
    )
    assert names(Standings(lge).rankings()) == ("B", "C", "A")
