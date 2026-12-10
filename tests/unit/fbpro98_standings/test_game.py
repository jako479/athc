"""Tests for the game method: the FbPro98 manual's tie-breakers (page 129)
and its page-136 league order, which next season's draft reads from the
bottom."""

from __future__ import annotations

import pytest

from athc.fbpro98_lge import LgeFile
from athc.fbpro98_standings import Standings, TeamTouchdownRecord, steps
from athc.fbpro98_standings.methods import GAME
from tests.unit.fbpro98_standings.leagues import (
    build_league,
    names,
    real_lge,
    real_touchdowns,
    win,
)

# Each season's `.lge` and `.dat` after week 16 (2043 has no week-16 folder:
# its file is after the Super Bowl, and it keeps no records), and each
# division's season-end order as the game's standings screen showed it (2044,
# 2045, 2046, 2048) or as the manual's steps give it (2043: the fbpro98_lge
# tests derive that order too, and the bracket confirms its winners and wild
# cards). No tie of these seasons gets past conference W-L-T %, so the
# records only show that they leave the game's order alone.
GAME_DIVISIONS = [
    (
        "PNFL-2048-after-week16.lge",
        "PNFL-2048-after-week16.dat",
        (
            ("Miami", "Buffalo", "New England", "Jacksonville"),
            ("Cincinnati", "Pittsburgh", "Las Vegas", "Denver", "Los Angeles"),
            ("Washington", "Atlanta", "New York", "Philadelphia"),
            ("Chicago", "Minnesota", "Green Bay", "San Francisco", "Seattle"),
        ),
    ),
    (
        "PNFL-2043-after-super-bowl.lge",
        None,
        (
            ("New York A", "Indianapolis", "New England", "Jacksonville"),
            ("Kansas City", "Minnesota", "Los Angeles", "Las Vegas", "Pittsburgh"),
            ("Washington", "Detroit", "New York N", "Atlanta"),
            ("Chicago", "San Francisco", "New Orleans", "Seattle", "Anaheim"),
        ),
    ),
    (
        "PNFL-2044-after-week16.lge",
        "PNFL-2044-after-week16.dat",
        (
            ("New York A", "New England", "Indianapolis", "Jacksonville"),
            ("Houston", "Pittsburgh", "Las Vegas", "Los Angeles", "Denver"),
            ("Washington", "New York N", "Philadelphia", "Atlanta"),
            ("Minnesota", "Chicago", "San Francisco", "Seattle", "Green Bay"),
        ),
    ),
    (
        "PNFL-2045-after-week16.lge",
        "PNFL-2045-after-week16.dat",
        (
            ("New York A", "Indianapolis", "New England", "Jacksonville"),
            ("Houston", "Denver", "Pittsburgh", "Los Angeles", "Las Vegas"),
            ("Washington", "Philadelphia", "Atlanta", "New York N"),
            ("Minnesota", "San Francisco", "Chicago", "Seattle", "Green Bay"),
        ),
    ),
    (
        "PNFL-2046-after-week16.lge",
        "PNFL-2046-after-week16.dat",
        (
            ("New York A", "Buffalo", "Indianapolis", "New England"),
            ("Pittsburgh", "Houston", "Las Vegas", "Jacksonville", "Denver"),
            ("Washington", "Philadelphia", "Atlanta", "New York N"),
            ("Minnesota", "Seattle", "San Francisco", "Chicago", "Green Bay"),
        ),
    ),
]


def _divisions(standings: Standings, lge: LgeFile) -> tuple[tuple[str, ...], ...]:
    return tuple(
        names(standings.division(division))
        for conference in lge.conferences
        for division in conference.divisions
    )


@pytest.mark.parametrize("standings", ["division", "conference"])
def test_game_division_and_conference_lists_end_with_net_touchdowns(standings):
    rules = getattr(GAME, standings)
    assert rules.breakers[-1] is steps.net_touchdowns


def test_game_league_list_has_no_net_touchdowns():
    # The league order sorts every team and breaks no tie.
    assert steps.net_touchdowns not in GAME.league.sort
    assert GAME.league.breakers == ()


@pytest.mark.parametrize(("filename", "dat", "expected"), GAME_DIVISIONS)
def test_game_division_standings_match_the_game(filename, dat, expected):
    lge = real_lge(filename)
    touchdowns = real_touchdowns(dat) if dat is not None else ()
    standings = Standings(lge, method="game", seed=0, touchdowns=touchdowns)
    assert _divisions(standings, lge) == expected


def test_game_conference_standings_put_division_winners_first():
    # 2047 after week 16. Division winners: Baltimore and Miami; Chicago and
    # Washington. 7-9: New York beat Green Bay; 6-10: Philadelphia beat San
    # Francisco.
    lge = real_lge("PNFL-after-week16.lge")
    touchdowns = real_touchdowns("PNFL-after-week16.dat")
    standings = Standings(lge, method="game", seed=0, touchdowns=touchdowns)
    afc, nfc = lge.conferences
    assert names(standings.conference(afc)) == (
        "Baltimore",
        "Miami",
        "Denver",
        "Las Vegas",
        "New England",
        "Cincinnati",
        "Jacksonville",
        "Pittsburgh",
        "Buffalo",
    )
    assert names(standings.conference(nfc)) == (
        "Chicago",
        "Washington",
        "Minnesota",
        "Atlanta",
        "New York",
        "Green Bay",
        "Philadelphia",
        "San Francisco",
        "Seattle",
    )


@pytest.mark.parametrize(
    ("records", "expected"),
    [
        (
            (TeamTouchdownRecord(1, 3, 1), TeamTouchdownRecord(2, 1, 1)),
            ("A", "B", "C"),
        ),
        (
            (TeamTouchdownRecord(1, 1, 1), TeamTouchdownRecord(2, 3, 1)),
            ("B", "A", "C"),
        ),
        (
            (TeamTouchdownRecord(1, 0, 3), TeamTouchdownRecord(2, 2, 3)),
            ("B", "A", "C"),
        ),
    ],
    ids=["A up", "B up", "both negative, A scored none"],
)
def test_game_net_touchdowns_break_a_tie_left_by_every_other_step(records, expected):
    # One division. A and B each beat C 20-10: no game between them, the same
    # division and conference records and net points, and the same opponent
    # (C, 0-2) for strength of schedule. A is team 1, B is team 2.
    lge = build_league([[["A", "B", "C"]]], [win("A", "C"), win("B", "C")])
    standings = Standings(lge, method="game", seed=0, touchdowns=records)
    assert names(standings.division(lge.conferences[0].divisions[0])) == expected


def test_game_strength_of_schedule_comes_before_net_touchdowns():
    # Division 1 is A and B, division 2 is C and D. A beat C, B beat D and C
    # beat D, all by the same score: A and B are level through net points in
    # all games (no division game for either), but A's opponent is 1-1 and
    # B's 0-2. The records favor B; strength of schedule comes first.
    lge = build_league(
        [[["A", "B"], ["C", "D"]]], [win("A", "C"), win("B", "D"), win("C", "D")]
    )
    records = [TeamTouchdownRecord(1, 1, 0), TeamTouchdownRecord(2, 9, 0)]
    standings = Standings(lge, method="game", touchdowns=records)
    assert names(standings.division(lge.conferences[0].divisions[0])) == ("A", "B")


@pytest.mark.parametrize(
    ("records", "expected"),
    [
        ((TeamTouchdownRecord(1, 3, 1), TeamTouchdownRecord(3, 1, 1)), ("A", "B")),
        ((TeamTouchdownRecord(1, 1, 1), TeamTouchdownRecord(3, 3, 1)), ("B", "A")),
    ],
    ids=["A up", "B up"],
)
def test_game_conference_net_touchdowns_break_a_tie_between_division_winners(
    records, expected
):
    # Division 1 is A and C, division 2 is B and D. A beat C and B beat D by
    # the same score, so the winners A and B are level through strength of
    # schedule (C and D are each 0-1). A is team 1, B is team 3.
    lge = build_league([[["A", "C"], ["B", "D"]]], [win("A", "C"), win("B", "D")])
    standings = Standings(lge, method="game", seed=0, touchdowns=records)
    assert names(standings.conference(lge.conferences[0]))[:2] == expected


def test_game_ranks_the_placed_teams_and_the_rest_again():
    # T1, T2, T3 split head-to-head in a cycle with equal division and
    # conference records and division net points. Net points in all games
    # place T1 first; T2 and T3 start over at head-to-head, where T2 beat T3,
    # although strength of schedule would favor T3.
    lge = build_league(
        [[["T1", "T2", "T3"], ["T4", "T5"]], [["T6"]]],
        [
            win("T1", "T2"),
            win("T2", "T3"),
            win("T3", "T1"),
            win("T1", "T4", by=20),
            win("T2", "T5", by=5),
            win("T3", "T4", by=5),
            win("T4", "T6"),
            win("T4", "T6"),
            win("T4", "T6"),
        ],
    )
    division = lge.conferences[0].divisions[0]
    assert names(Standings(lge, method="game").division(division)) == (
        "T1",
        "T2",
        "T3",
    )


# One league per step of the game's division list, which the scheduler shares:
# A and B are level on every earlier step, the step named decides them, and
# the next step would have reversed them. Each order was worked by hand from
# `steps.py`; no place falls to the coin.
DIVISION_STEPS = [
    pytest.param(
        # W-L-T %: A .667 above B .333, although B beat A (head-to-head).
        [[["A", "B", "C"]]],
        [win("A", "C"), win("A", "C"), win("B", "A"), win("C", "B"), win("C", "B")],
        ("A", "C", "B"),
        id="win percentage",
    ),
    pytest.param(
        # A and B 2-1. Head-to-head: A beat B. Division %: A 1/2, B 2/3.
        [[["A", "B", "C"], ["D"]]],
        [win("A", "B"), win("C", "A"), win("A", "D"), win("B", "C"), win("B", "C")],
        ("A", "B", "C"),
        id="head-to-head",
    ),
    pytest.param(
        # A and B 3-2, no game between them. Division %: A 1, B 0.
        # Conference %: A 1/3, B 2/3.
        [[["A", "B", "C"], ["D", "E"]], [["F"]]],
        [
            win("A", "C"),
            win("D", "A"),
            win("E", "A"),
            win("A", "F"),
            win("A", "F"),
            win("C", "B"),
            win("B", "D"),
            win("B", "E"),
            win("B", "F"),
            win("F", "B"),
        ],
        ("A", "B", "C"),
        id="division percentage",
    ),
    pytest.param(
        # A and B 2-1, each 1-0 in the division. Conference %: A 1, B 1/2.
        # Division net points: A +1, B +20.
        [[["A", "B", "C"], ["D"]], [["F"]]],
        [
            win("A", "C", by=1),
            win("A", "D"),
            win("F", "A"),
            win("B", "C", by=20),
            win("D", "B"),
            win("B", "F"),
        ],
        ("A", "B", "C"),
        id="conference percentage",
    ),
    pytest.param(
        # A and B 2-0, each 1-0 in the division and the conference. Division
        # net points: A +1, B +20. Net points: A +31, B +21.
        [[["A", "B", "C"]], [["F"]]],
        [
            win("A", "C", by=1),
            win("A", "F", by=30),
            win("B", "C", by=20),
            win("B", "F", by=1),
        ],
        ("B", "A", "C"),
        id="division net points",
    ),
    pytest.param(
        # A and B 2-0, +10 each in the division. Net points: A +30, B +15.
        # Strength of schedule, each opponent once: A 0 (C 0-2, F 0-1),
        # B 1/4 (C, G 1-1).
        [[["A", "B", "C"]], [["F", "G", "H"]]],
        [
            win("A", "C"),
            win("A", "F", by=20),
            win("B", "C"),
            win("B", "G", by=5),
            win("G", "H"),
        ],
        ("A", "B", "C"),
        id="net points",
    ),
]


@pytest.mark.parametrize("method", ["game", "scheduler"])
@pytest.mark.parametrize(("shape", "games", "expected"), DIVISION_STEPS)
def test_division_step_decides_where_the_next_would_reverse(
    method, shape, games, expected
):
    lge = build_league(shape, games)
    standings = Standings(lge, method=method)
    assert names(standings.division(lge.conferences[0].divisions[0])) == expected


@pytest.mark.parametrize("method", ["game", "nfl"])
def test_conference_puts_division_winners_first_then_by_win_percentage(method):
    # Division 1 is A and B, division 2 is C and D. The winners A (2-1) and C
    # (1-2) come first, C above B (1-1), the better team; A above C by W-L-T
    # %, although C beat A.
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
    standings = Standings(lge, method=method)
    assert names(standings.conference(lge.conferences[0])) == ("A", "C", "B", "D")


# One league per tie-breaker of the game's conference list between the
# division winners A and B (A's division mate is C, B's are D, E, or D and
# E; one league has D alone in a third division): level on every earlier
# step, the step named decides them, the next step would have reversed them.
# Only the places given are asserted; in the last league C and E, level
# through net touchdowns, fall to the coin.
CONFERENCE_STEPS = [
    pytest.param(
        # Winners A and B 2-1. Head-to-head: A beat B. Division %: A 1/2, B 1.
        [[["A", "C"], ["B", "D"]]],
        [win("A", "B"), win("C", "A"), win("A", "C"), win("B", "D"), win("B", "D")],
        ("A", "B", "C", "D"),
        id="head-to-head",
    ),
    pytest.param(
        # Winners A and B 2-1, no game between them. Division %: A 1, B 1/2.
        # Conference %: A 1/2, B 2/3. Then E 2-2, and D over C on net points
        # (-10 to -20).
        [[["A", "C"], ["B", "D", "E"]], [["F"]]],
        [
            win("A", "C"),
            win("E", "A"),
            win("A", "F"),
            win("B", "D"),
            win("E", "B"),
            win("B", "C"),
            win("F", "E"),
            win("F", "E"),
        ],
        ("A", "B", "E", "D", "C"),
        id="division percentage",
    ),
    pytest.param(
        # Winners A and B 2-1 and D 1-1, alone in its division; A and B 1-0
        # in the division. Conference %: A 1, B 1/2. Division net points:
        # A +1, B +20.
        [[["A", "C"], ["B", "E"], ["D"]], [["F"]]],
        [
            win("A", "C", by=1),
            win("A", "D"),
            win("F", "A"),
            win("B", "E", by=20),
            win("D", "B"),
            win("B", "F"),
        ],
        ("A", "B", "D"),
        id="conference percentage",
    ),
    pytest.param(
        # Winners A and B 2-0, 1-0 in the division and the conference.
        # Division net points: A +1, B +20. Net points: A +31, B +21.
        [[["A", "C"], ["B", "E"]], [["F"]]],
        [
            win("A", "C", by=1),
            win("A", "F", by=30),
            win("B", "E", by=20),
            win("B", "F", by=1),
        ],
        ("B", "A"),
        id="division net points",
    ),
    pytest.param(
        # Winners A and B 2-0, +10 each in the division. Net points: A +30,
        # B +15. Strength of schedule, each opponent once: A 0 (C 0-1,
        # F 0-1), B 1/3 (E 0-1, G 1-1).
        [[["A", "C"], ["B", "E"]], [["F", "G", "H"]]],
        [
            win("A", "C"),
            win("A", "F", by=20),
            win("B", "E"),
            win("B", "G", by=5),
            win("G", "H"),
        ],
        ("A", "B"),
        id="net points",
    ),
]


@pytest.mark.parametrize(("shape", "games", "expected"), CONFERENCE_STEPS)
def test_game_conference_step_decides_where_the_next_would_reverse(
    shape, games, expected
):
    lge = build_league(shape, games)
    standings = Standings(lge, method="game", seed=0)
    assert names(standings.conference(lge.conferences[0]))[: len(expected)] == expected


def test_game_conference_strength_of_schedule_comes_before_net_touchdowns():
    # Division 1 is A and C, division 2 is B and E. A beat C and B beat E by
    # the same score, so the winners are level through net points. Strength
    # of schedule: A's C is 1-1 (it beat H), B's E is 0-2. The records favor
    # B. A is team 1, B is team 3.
    lge = build_league(
        [[["A", "C"], ["B", "E"]], [["H"]]],
        [win("A", "C"), win("B", "E"), win("C", "H"), win("H", "E")],
    )
    records = [TeamTouchdownRecord(1, 1, 0), TeamTouchdownRecord(3, 9, 0)]
    standings = Standings(lge, method="game", touchdowns=records)
    assert names(standings.conference(lge.conferences[0]))[:2] == ("A", "B")


def test_game_league_puts_the_champion_and_runner_up_first():
    # A is 2-0 but lost in round 1; B is 0-2 and won the final over D.
    lge = build_league(
        [[["A", "B"], ["C", "D"]]],
        [win("A", "B"), win("A", "C"), win("C", "D"), win("D", "B")],
        [[win("D", "A")], [win("B", "D")]],
    )
    assert names(Standings(lge, method="game").league()) == ("B", "D", "A", "C")


@pytest.mark.parametrize(
    ("games", "expected"),
    [
        (
            [win("A", "E"), win("A", "C"), win("C", "B"), win("D", "B"), win("E", "D")],
            ("A", "E", "C", "D", "B"),
        ),
        (
            [win("A", "C"), win("A", "E"), win("E", "B"), win("D", "B"), win("C", "D")],
            ("A", "C", "E", "D", "B"),
        ),
    ],
    ids=["E toughest", "C toughest"],
)
def test_game_league_breaks_record_ties_on_strength_of_schedule(games, expected):
    # C, D and E are 1-1. Their opponents, each once: 3/4 for the one that
    # played A (2-0) and a 1-1 team, 1/2 for the one that played A and B
    # (0-2), 1/4 for the one that played B and a 1-1 team. Strength of
    # schedule is the list's last step, so the seed fixes the coin that
    # would otherwise decide, and the two leagues show the step deciding,
    # not the coin.
    lge = build_league([[["A", "B", "C", "D", "E"]]], games)
    assert names(Standings(lge, method="game", seed=0).league()) == expected


def test_game_league_ranks_the_rest_by_record_whatever_their_playoff_round():
    # The champion A and the runner-up E first. Then B, 2-0 although out in
    # round 1, above C, 1-1 and out in round 2; F and D, 0-2, by strength of
    # schedule (F's B and A are 3-0 together, D's C and E 2-1).
    lge = build_league(
        [[["A", "B", "C", "D", "E", "F"]]],
        [win("B", "C"), win("B", "F"), win("C", "D"), win("A", "F"), win("E", "D")],
        [[win("A", "B"), win("C", "D")], [win("A", "C")], [win("A", "E")]],
    )
    assert names(Standings(lge, method="game").league()) == (
        "A",
        "E",
        "B",
        "C",
        "F",
        "D",
    )


def test_game_conference_without_divisions():
    # One division per conference: its winner first, then the rest.
    lge = build_league([[["A", "B"]], [["C", "D"]]], [win("B", "A"), win("D", "C")])
    standings = Standings(lge, method="game")
    first, second = lge.conferences
    assert names(standings.conference(first)) == ("B", "A")
    assert names(standings.conference(second)) == ("D", "C")
