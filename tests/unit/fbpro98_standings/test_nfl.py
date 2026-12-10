"""Tests for the NFL method: only one team advances at a time, teams of
different divisions go on only as each division's best, and league teams of
both conferences are resolved from the bottom."""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from athc.fbpro98_standings import Standings, TeamTouchdownRecord, steps
from athc.fbpro98_standings.methods import NFL, MethodRules, Rules
from athc.fbpro98_standings.season import season_of
from athc.fbpro98_standings.standings import _Ranker
from athc.fbpro98_standings.steps import Context, Step, Values
from tests.unit.fbpro98_standings.leagues import (
    Shape,
    build_league,
    names,
    real_lge,
    real_touchdowns,
    win,
)

A, B, C = range(3)
# A pair is separated by its place here: A over B, C over B, A over C.
PAIR_ORDER = (A, C, B)


def _pairs(group: Sequence[int], context: Context) -> Values:
    """Separates only a pair: the one earlier in PAIR_ORDER."""
    if len(group) != 2:
        return dict.fromkeys(group, 0)
    return {team: -PAIR_ORDER.index(team) for team in group}


def _a_and_b_over_c(group: Sequence[int], context: Context) -> Values:
    return {team: int(team != C) for team in group}


def _prefer(*order: int) -> Step:
    """A step that ranks teams by their place in `order`."""

    def step(group: Sequence[int], context: Context) -> Values:
        return {team: -order.index(team) for team in group}

    return step


def _skipped(group: Sequence[int], context: Context) -> Values | None:
    """A step that does not apply to these teams."""
    return None


def _ranker(shape: Shape, method: MethodRules) -> _Ranker:
    return _Ranker(season_of(build_league(shape)), method, seed=0)


@pytest.mark.parametrize("standings", ["division", "conference", "league"])
def test_nfl_lists_end_with_net_points_then_net_touchdowns(standings):
    rules = getattr(NFL, standings)
    assert rules.breakers[-2:] == (steps.net_points, steps.net_touchdowns)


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
    ],
    ids=["A up", "B up"],
)
def test_nfl_division_net_touchdowns_break_a_tie_left_by_every_other_step(
    records, expected
):
    # One division. A and B each beat C 20-10: no game between them, the one
    # common opponent beaten by the same score, the same points for and
    # against (so the combined rankings tie too) and the same opponent (C,
    # 0-2) for strength of victory and schedule. A is team 1, B is team 2.
    lge = build_league([[["A", "B", "C"]]], [win("A", "C"), win("B", "C")])
    standings = Standings(lge, method="nfl", seed=0, touchdowns=records)
    assert names(standings.division(lge.conferences[0].divisions[0])) == expected


def test_nfl_division_net_points_come_before_net_touchdowns():
    # One division. A: 20-10 over C and 16-15 over D (36-25, +11). B: 20-10
    # over C and 12-10 over E (32-20, +12). Level through net points in
    # common games (+10 each, against C) and the combined rankings (A scored
    # more, B allowed less: 3 and 3); B wins on net points in all games
    # although the records favor A.
    lge = build_league(
        [[["A", "B", "C", "D", "E"]]],
        [
            ("A", 20, "C", 10),
            ("A", 16, "D", 15),
            ("B", 20, "C", 10),
            ("B", 12, "E", 10),
        ],
    )
    records = [TeamTouchdownRecord(1, 9, 0), TeamTouchdownRecord(2, 1, 0)]
    standings = Standings(lge, method="nfl", touchdowns=records)
    assert names(standings.division(lge.conferences[0].divisions[0]))[:2] == (
        "B",
        "A",
    )


@pytest.mark.parametrize(
    ("records", "expected"),
    [
        ((TeamTouchdownRecord(1, 3, 1), TeamTouchdownRecord(3, 1, 1)), ("A", "B")),
        ((TeamTouchdownRecord(1, 1, 1), TeamTouchdownRecord(3, 3, 1)), ("B", "A")),
    ],
    ids=["A up", "B up"],
)
def test_nfl_conference_net_touchdowns_break_a_tie_between_division_winners(
    records, expected
):
    # Division 1 is A and C, division 2 is B and D. A beat C and B beat D by
    # the same score, so the winners A and B are level through net points in
    # all games; with no common opponent, common games are skipped. A is
    # team 1, B is team 3.
    lge = build_league([[["A", "C"], ["B", "D"]]], [win("A", "C"), win("B", "D")])
    standings = Standings(lge, method="nfl", seed=0, touchdowns=records)
    assert names(standings.conference(lge.conferences[0]))[:2] == expected


@pytest.mark.parametrize(
    ("records", "expected"),
    [
        ((TeamTouchdownRecord(1, 3, 1), TeamTouchdownRecord(3, 1, 1)), ("A", "B")),
        ((TeamTouchdownRecord(1, 1, 1), TeamTouchdownRecord(3, 3, 1)), ("B", "A")),
    ],
    ids=["A up", "B up"],
)
def test_nfl_league_net_touchdowns_break_a_tie_between_conference_bests(
    records, expected
):
    # Two conferences of one division each. A beat C and B beat D by the same
    # score: A and B, each its conference's best, are level through net
    # points in all games. A is team 1, B is team 3.
    lge = build_league([[["A", "C"]], [["B", "D"]]], [win("A", "C"), win("B", "D")])
    standings = Standings(lge, method="nfl", seed=0, touchdowns=records)
    assert names(standings.league())[:2] == expected


# One league per step of the NFL's division list, division 1 A, B and C (and
# D): A and B are level on every earlier step, the step named decides them,
# and the next step would have reversed them. Each order was worked by hand
# from `steps.py`; no place falls to the coin.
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
        # A and B 2-2, no game between them. Division %: A 1, B 0. Common
        # games (C and E): A 1/3, B 2/3. Then D over C head-to-head.
        [[["A", "B", "C", "D"], ["E", "G"]]],
        [
            win("A", "C"),
            win("A", "D"),
            win("E", "A"),
            win("E", "A"),
            win("C", "B"),
            win("B", "E"),
            win("B", "E"),
            win("G", "B"),
            win("D", "C"),
            win("G", "D"),
        ],
        ("A", "B", "D", "C"),
        id="division percentage",
    ),
    pytest.param(
        # A and B 2-1, each 1-0 in the division. Common games (C and F): A 1,
        # B 1/2. Conference %: A 1/2, B 1.
        [[["A", "B", "C"], ["E", "G"]], [["F"]]],
        [
            win("A", "C"),
            win("A", "F"),
            win("G", "A"),
            win("B", "C"),
            win("F", "B"),
            win("B", "E"),
        ],
        ("A", "B", "C"),
        id="common games",
    ),
    pytest.param(
        # A and B 2-1, each 1-0 in the division and in the one common game
        # (C). Conference %: A 1, B 1/2. Strength of victory: A 0 (C 0-2,
        # D 0-1), B 2/5 (C, G 2-1).
        [[["A", "B", "C"], ["D", "E"]], [["G", "H", "I"]]],
        [
            win("A", "C"),
            win("A", "D"),
            win("H", "A"),
            win("B", "C"),
            win("E", "B"),
            win("B", "G"),
            win("G", "I"),
            win("G", "I"),
        ],
        ("A", "B", "C"),
        id="conference percentage",
    ),
    pytest.param(
        # A and B 2-1, level through conference % (1-0 in the conference, C
        # the one common game). Strength of victory: A 2/5 (C 0-2, D 2-1),
        # B 0 (C, E 0-2). Strength of schedule, every game: A 3/7, B 1/2.
        [[["A", "B", "C"]], [["D", "E", "F", "G", "X"]]],
        [
            win("A", "C"),
            win("B", "C"),
            win("A", "D"),
            win("B", "E"),
            win("F", "A"),
            win("G", "B"),
            win("D", "X"),
            win("D", "X"),
            win("X", "E"),
            win("X", "F"),
            win("G", "X"),
            win("G", "X"),
            win("G", "X"),
        ],
        ("A", "B", "C"),
        id="strength of victory",
    ),
    pytest.param(
        # A and B 1-1, each beating C only. Strength of schedule, every game:
        # A 3/5 (C 0-2, D 3-0), B 1/5 (C, E 1-2). Combined conference
        # ranking: A -2 (B and C allowed less than its 50), B 0.
        [[["A", "B", "C"]], [["D", "E", "X"]]],
        [
            win("A", "C"),
            win("B", "C"),
            ("D", 40, "A", 10),
            ("E", 12, "B", 10),
            win("D", "X"),
            win("D", "X"),
            win("X", "E"),
            win("X", "E"),
        ],
        ("A", "B", "C"),
        id="strength of schedule",
    ),
    pytest.param(
        # A and B 2-0 over C and D, level through strength of schedule.
        # Points for and against: A 40-30, B 35-28, C 30-41, D 28-34,
        # E 37-31. Combined conference ranking: A -1 (B allowed less), B -2
        # (A and E scored more). League ranking, with F 31-37 and G and H
        # 29-29: A -3, B -2.
        [[["A", "B", "C"], ["D", "E"]], [["F", "G", "H"]]],
        [
            ("A", 24, "C", 16),
            ("A", 16, "D", 14),
            ("B", 17, "C", 14),
            ("B", 18, "D", 14),
            ("E", 37, "F", 31),
            ("G", 29, "H", 29),
        ],
        ("A", "B", "C"),
        id="combined conference ranking",
    ),
    pytest.param(
        # The same A, B, C and D without E, with G and H 29-29 in the other
        # conference. Combined conference ranking: A -1, B -1. League
        # ranking: A -3 (B, G and H allowed less), B -1 (A scored more).
        # Common net points (C and D): A +10, B +7.
        [[["A", "B", "C"], ["D"]], [["G", "H"]]],
        [
            ("A", 24, "C", 16),
            ("A", 16, "D", 14),
            ("B", 17, "C", 14),
            ("B", 18, "D", 14),
            ("G", 29, "H", 29),
        ],
        ("B", "A", "C"),
        id="combined league ranking",
    ),
    pytest.param(
        # A and B 2-0: A 41-30 over C and D, B 40-28 over C and E, level
        # through the combined rankings (-2 each in the conference, -3 in
        # the league). Common net points (C): A +10, B +3. Net points:
        # A +11, B +12.
        [[["A", "B", "C"], ["D"]], [["E"]]],
        [
            ("A", 20, "C", 10),
            ("A", 21, "D", 20),
            ("B", 13, "C", 10),
            ("B", 27, "E", 18),
        ],
        ("A", "B", "C"),
        id="common net points",
    ),
]


@pytest.mark.parametrize(("shape", "games", "expected"), DIVISION_STEPS)
def test_nfl_division_step_decides_where_the_next_would_reverse(shape, games, expected):
    lge = build_league(shape, games)
    standings = Standings(lge, method="nfl")
    assert names(standings.division(lge.conferences[0].divisions[0])) == expected


@pytest.mark.parametrize(
    ("method", "expected"),
    [("nfl", ("A", "C", "B", "D")), ("game", ("A", "B", "C", "D"))],
)
def test_nfl_restarts_the_rest_at_the_first_tie_breaker_where_the_game_regroups(
    method, expected
):
    # Division 1 is A, B, C and D. A, B and C are 2-1, each beating D, their
    # one common opponent, with no game among them. Conference % drops C
    # (1/2 to 1 each). The NFL goes on with A and B from the first
    # tie-breaker, and strength of victory places A (1/3 to 0); then B and C
    # restart, and C wins the common games (D and G: 1 to B's 1/2). The game
    # places A and B together at conference %, ranks them again (A by
    # strength of schedule, 3/7 to 1/6), then C.
    lge = build_league(
        [[["A", "B", "C", "D"], ["E"]], [["P", "Q", "R", "G", "X"]]],
        [
            win("A", "D"),
            win("B", "D"),
            win("C", "D"),
            win("A", "P"),
            win("Q", "A"),
            win("B", "R"),
            win("G", "B"),
            win("E", "C"),
            win("C", "G"),
            win("P", "X"),
            win("P", "X"),
        ],
    )
    standings = Standings(lge, method=method)
    assert names(standings.division(lge.conferences[0].divisions[0])) == expected


# The common-games leagues: A and B against the other conference, with three
# common opponents (P, Q and R); S's two games make it four.
COMMON_SHAPE = [
    [["A", "C"], ["B", "D"], ["E", "E2"]],
    [["P", "Q", "R", "S", "T", "V", "X"]],
]
THREE_COMMON = [
    win("A", "P"),
    win("A", "Q"),
    win("A", "R"),
    win("B", "P"),
    win("B", "Q"),
    win("R", "B"),
    win("T", "A"),
    win("B", "V"),
    win("A", "C"),
    win("E", "A"),
    win("B", "D"),
    win("E2", "B"),
    win("V", "X"),
    win("V", "X"),
]

# One league per tie-breaker of the NFL's wild-card list between division
# winners of different divisions, A and B: level on every earlier step, the
# step named decides them, and the next step would have reversed them. Each
# order was worked by hand from `steps.py`. Only the places given are
# asserted: in some leagues the rest, or the third division's winner (E or
# E2 in the common-games leagues), level through net touchdowns, fall to the
# coin, which seed 0 fixes.
CONFERENCE_STEPS = [
    pytest.param(
        # Winners A and B 3-1. Head-to-head: A beat B. Conference %: A 1/2
        # (C beat it), B 2/3.
        [[["A", "C"], ["B", "D"]], [["F", "G", "H"]]],
        [
            win("A", "B"),
            win("C", "A"),
            win("A", "F"),
            win("A", "F"),
            win("B", "D"),
            win("B", "D"),
            win("B", "G"),
            win("H", "C"),
            win("H", "C"),
        ],
        0,
        ("A", "B", "C", "D"),
        id="head-to-head, two clubs",
    ),
    pytest.param(
        # Winners A, B and C 2-2. A beat both: the sweep places it first,
        # although conference % would put B first (2/3 to A's 1/2). B and C
        # restart: B beat C.
        [[["A", "X"], ["B", "Y"], ["C", "Z"]], [["F"]]],
        [
            win("A", "B"),
            win("A", "C"),
            win("X", "A"),
            win("X", "A"),
            win("B", "C"),
            win("B", "Y"),
            win("F", "B"),
            win("C", "F"),
            win("C", "F"),
            win("F", "X"),
            win("F", "X"),
            win("F", "X"),
        ],
        0,
        ("A", "B", "C"),
        id="sweep, beat every other",
    ),
    pytest.param(
        # Winners A, B and C 3-2 behind D 4-0. A lost to both: the sweep
        # places it last, although conference % would put it first (3/5 to
        # 1/2 each). B and C, level through strength of schedule, go by the
        # combined conference ranking: C -4, B -5 (C scored more).
        [[["A", "X"], ["B", "Y"], ["C", "Z"], ["D"]], [["F"]]],
        [
            win("B", "A"),
            win("C", "A"),
            win("A", "X"),
            win("A", "X"),
            win("A", "X"),
            win("B", "Y"),
            win("D", "B"),
            win("D", "B"),
            win("B", "F"),
            win("C", "Z", by=20),
            win("D", "C"),
            win("D", "C"),
            win("C", "F"),
        ],
        0,
        ("D", "C", "B", "A"),
        id="sweep, lost to every other",
    ),
    pytest.param(
        # Winners A, B and C 3-1 in a cycle (A beat B, B beat C, C beat A):
        # no sweep, so conference % decides, A's 3/4 to 2/3 each; then B
        # beat C.
        [[["A", "X"], ["B", "Y"], ["C", "Z"], ["D"]], [["F"]]],
        [
            win("A", "B"),
            win("B", "C"),
            win("C", "A"),
            win("A", "X"),
            win("A", "D"),
            win("B", "Y"),
            win("B", "F"),
            win("C", "Z"),
            win("C", "F"),
        ],
        0,
        ("A", "B", "C", "D"),
        id="no sweep in a cycle",
    ),
    pytest.param(
        # Winners A and B 4-2 behind E2 1-0, no game between them.
        # Conference %: A 1, B 1/2. Common games (P, Q, R and S): A 1/2,
        # B 3/4.
        [[["A", "C"], ["B", "D"], ["E", "E2"]], [["P", "Q", "R", "S"]]],
        [
            win("A", "P"),
            win("A", "Q"),
            win("R", "A"),
            win("S", "A"),
            win("B", "P"),
            win("B", "Q"),
            win("B", "R"),
            win("S", "B"),
            win("A", "C"),
            win("A", "E"),
            win("B", "D"),
            win("E2", "B"),
        ],
        1,
        ("A", "B"),
        id="conference percentage",
    ),
    pytest.param(
        # Winners A and B 4-3, 1/2 each in the conference, behind the third
        # division's winner. Common games at the limit, four (P, Q, R and
        # S): A 3/4, B 1/2. Strength of victory: A 1/7, B 1/4.
        COMMON_SHAPE,
        [*THREE_COMMON, win("S", "A"), win("S", "B")],
        1,
        ("A", "B"),
        id="common games, four",
    ),
    pytest.param(
        # The same without S's games, A and B 4-2: three common games are
        # skipped, and strength of victory puts B first.
        COMMON_SHAPE,
        THREE_COMMON,
        1,
        ("B", "A"),
        id="common games, three skipped",
    ),
    pytest.param(
        # Winners A and B 2-1 with no common opponent. Strength of victory:
        # A 1/2 (C 0-1, P 2-1), B 0 (D 0-1, Q 0-2). Strength of schedule,
        # every game: A 1/2, B 4/7 (S 4-0).
        [[["A", "C"], ["B", "D"]], [["P", "Q", "R", "S", "X"]]],
        [
            win("A", "C"),
            win("B", "D"),
            win("A", "P"),
            win("B", "Q"),
            win("R", "A"),
            win("S", "B"),
            win("P", "X"),
            win("P", "X"),
            win("X", "Q"),
            win("X", "R"),
            win("S", "X"),
            win("S", "X"),
            win("S", "X"),
        ],
        0,
        ("A", "B"),
        id="strength of victory",
    ),
    pytest.param(
        # Winners A and B 1-1, each beating its division mate only. Strength
        # of schedule, every game: A 3/4 (C 0-1, P 3-0), B 1/4 (D 0-1,
        # Q 1-2). Combined conference ranking: A -3 (allowed 50), B -2.
        [[["A", "C"], ["B", "D"]], [["P", "Q", "X"]]],
        [
            win("A", "C"),
            win("B", "D"),
            ("P", 40, "A", 10),
            ("Q", 12, "B", 10),
            win("P", "X"),
            win("P", "X"),
            win("X", "Q"),
            win("X", "Q"),
        ],
        0,
        ("A", "B"),
        id="strength of schedule",
    ),
    pytest.param(
        # Winners A and B 2-0 over C and D, level through strength of
        # schedule; E, 1-1 with F, wins the third division. Points for and
        # against: A 40-30, B 35-28, C 30-41, D 28-34, E 37-41. Combined
        # conference ranking: A -1 (B allowed less), B -2 (A and E scored
        # more). League ranking, with F 41-37 and G and H 29-29: A -4, B -3.
        [[["A", "C"], ["B", "D"], ["E"]], [["F", "G", "H"]]],
        [
            ("A", 24, "C", 16),
            ("A", 16, "D", 14),
            ("B", 17, "C", 14),
            ("B", 18, "D", 14),
            ("E", 37, "F", 31),
            ("F", 10, "E", 0),
            ("G", 29, "H", 29),
        ],
        0,
        ("A", "B"),
        id="combined conference ranking",
    ),
    pytest.param(
        # The same A, B, C and D alone in their conference, G and H 29-29 in
        # the other. Combined conference ranking: A -1, B -1. League ranking:
        # A -3 (B, G and H allowed less), B -1 (A scored more). Conference
        # net points: A +10, B +7.
        [[["A", "C"], ["B", "D"]], [["G", "H"]]],
        [
            ("A", 24, "C", 16),
            ("A", 16, "D", 14),
            ("B", 17, "C", 14),
            ("B", 18, "D", 14),
            ("G", 29, "H", 29),
        ],
        0,
        ("B", "A"),
        id="combined league ranking",
    ),
    pytest.param(
        # Winners A and B 2-0: A 41-30 over C and P, B 40-28 over D and Q,
        # level through the combined rankings (-3 each in the conference, -5
        # in the league). Conference net points: A +10, B +3. Net points:
        # A +11, B +12.
        [[["A", "C"], ["B", "D"]], [["P", "Q"]]],
        [
            ("A", 20, "C", 10),
            ("A", 21, "P", 20),
            ("B", 13, "D", 10),
            ("B", 27, "Q", 18),
        ],
        0,
        ("A", "B"),
        id="conference net points",
    ),
]


@pytest.mark.parametrize(("shape", "games", "start", "expected"), CONFERENCE_STEPS)
def test_nfl_conference_step_decides_where_the_next_would_reverse(
    shape, games, start, expected
):
    lge = build_league(shape, games)
    standings = Standings(lge, method="nfl", seed=0)
    order = names(standings.conference(lge.conferences[0]))
    assert order[start : start + len(expected)] == expected


def test_nfl_conference_net_points_come_before_net_touchdowns():
    # The division winners A (37-25 over C and P) and B (33-20 over D and
    # Q), 2-0 each, are level through conference net points (+11 each); E,
    # 1-1 with X, wins the third division over F on net points. Net points:
    # A +12, B +13. The records favor A. A is team 1, B is team 3.
    lge = build_league(
        [[["A", "C"], ["B", "D"], ["E", "F"]], [["P", "Q", "X", "Y"]]],
        [
            ("A", 21, "C", 10),
            ("A", 16, "P", 15),
            ("B", 21, "D", 10),
            ("B", 12, "Q", 10),
            ("E", 35, "X", 26),
            ("X", 3, "E", 0),
            ("F", 36, "Y", 30),
            ("Y", 1, "F", 0),
        ],
    )
    records = [TeamTouchdownRecord(1, 9, 0), TeamTouchdownRecord(3, 1, 0)]
    standings = Standings(lge, method="nfl", touchdowns=records)
    assert names(standings.conference(lge.conferences[0]))[:2] == ("B", "A")


def test_nfl_conference_level_teams_of_one_division_go_by_the_division_steps():
    # Division 1 is W1, A, B and C, division 2 is W2, E and E2; W1 and W2,
    # unbeaten, are the winners, W1 first on conference %. A and B, 2-2 in
    # one division, go by the division list: division % puts A first (1/2 to
    # 0), where the wild-card list's conference % would put B first (1/2 to
    # A's 1/3). The rest, C and E, are level through net touchdowns and fall
    # to the seed's coin.
    lge = build_league(
        [[["W1", "A", "B", "C"], ["W2", "E", "E2"]], [["F", "X"]]],
        [
            win("A", "C"),
            win("W1", "A"),
            win("E", "A"),
            win("A", "F"),
            win("C", "B"),
            win("W1", "B"),
            win("B", "E"),
            win("B", "E2"),
            win("F", "C"),
            win("F", "E"),
            win("W2", "X"),
        ],
    )
    standings = Standings(lge, method="nfl", seed=0)
    assert names(standings.conference(lge.conferences[0]))[:4] == (
        "W1",
        "W2",
        "A",
        "B",
    )


# One league per tie-breaker of the NFL's league list between teams of both
# conferences, A in conference 1 and B in conference 2, resolved from the
# bottom: level on every earlier step, the step named ranks one lower, and
# the next step would have ranked the other lower. Each order was worked by
# hand from `steps.py`. Only the places given are asserted: in some leagues
# the rest, level through net touchdowns, fall to the coin, which seed 0
# fixes.
LEAGUE_STEPS = [
    pytest.param(
        # A and B 3-2 behind S 2-0, level on strength of schedule (6/13 each).
        # Head-to-head: A beat B, so B is the lower. Common games (P, Q, R
        # and S): A 1/2, B 3/4.
        [[["A"], ["P", "Q"]], [["B"], ["R", "S"]]],
        [
            win("A", "B"),
            win("A", "P"),
            win("A", "Q"),
            win("R", "A"),
            win("S", "A"),
            win("B", "P"),
            win("B", "Q"),
            win("B", "R"),
            win("S", "B"),
        ],
        0,
        ("S", "A", "B"),
        id="head-to-head",
    ),
    pytest.param(
        # A and B 3-2 behind S 2-0 and Y 1-0, level on strength of schedule
        # (4/11 each), no game between them. Common games at the limit, four
        # (P, Q, R and S): A 3/4, B 1/2. Strength of victory: A 1/7, B 1/6.
        [[["A"], ["P", "Q", "T"]], [["B"], ["R", "S", "V", "X", "Y"]]],
        [
            win("A", "P"),
            win("A", "Q"),
            win("A", "R"),
            win("S", "A"),
            win("T", "A"),
            win("B", "P"),
            win("B", "Q"),
            win("R", "B"),
            win("S", "B"),
            win("B", "V"),
            win("Y", "T"),
            win("V", "X"),
            win("X", "R"),
        ],
        2,
        ("A", "B"),
        id="common games",
    ),
    pytest.param(
        # A and B 2-1 behind S 3-0, level on strength of schedule (1/2 each)
        # with no common opponent. Strength of victory: A 1/2 (C 0-1,
        # P 2-1), B 0 (D 0-1, Q 0-2). Combined league ranking: A -9 (allowed
        # 60), B -6.
        [[["A", "C"]], [["B", "D"], ["P", "Q", "R", "S", "X"]]],
        [
            ("A", 20, "C", 10),
            ("A", 20, "P", 10),
            ("R", 40, "A", 10),
            ("B", 20, "D", 10),
            ("B", 20, "Q", 10),
            ("S", 12, "B", 10),
            win("P", "X"),
            win("P", "X"),
            win("X", "R"),
            win("X", "Q"),
            win("S", "X"),
            win("S", "X"),
        ],
        0,
        ("S", "A", "B"),
        id="strength of victory",
    ),
    pytest.param(
        # A, B and G 1-0, each over its division mate, level through strength
        # of victory. Points for and against: A 30-20, B 14-5, G 10-9.
        # Combined league ranking: A -4 (four allowed less), G -4, B -2; G
        # goes last on net points (+1 to A's +10), then A below B. Net
        # points would put B below A (+9 to +10).
        [[["A", "C"]], [["B", "D"], ["G", "H"]]],
        [("A", 30, "C", 20), ("B", 14, "D", 5), ("G", 10, "H", 9)],
        0,
        ("B", "A", "G"),
        id="combined league ranking",
    ),
]


@pytest.mark.parametrize(("shape", "games", "start", "expected"), LEAGUE_STEPS)
def test_nfl_league_step_decides_where_the_next_would_reverse(
    shape, games, start, expected
):
    lge = build_league(shape, games)
    order = names(Standings(lge, method="nfl", seed=0).league())
    assert order[start : start + len(expected)] == expected


def test_nfl_league_net_points_come_before_net_touchdowns():
    # Two conferences of one division each. A beat C 20-10 and B beat D
    # 25-14: level through the combined league ranking (-1 each). Net
    # points: A +10, B +11, so A is the lower. The records favor A. A is
    # team 1, B is team 3.
    lge = build_league(
        [[["A", "C"]], [["B", "D"]]], [("A", 20, "C", 10), ("B", 25, "D", 14)]
    )
    records = [TeamTouchdownRecord(1, 9, 0), TeamTouchdownRecord(3, 1, 0)]
    standings = Standings(lge, method="nfl", touchdowns=records)
    assert names(standings.league())[:2] == ("B", "A")


def test_nfl_league_level_teams_of_one_conference_go_by_the_conference_steps():
    # A and B, 1-1 in different divisions of conference 1, are level on
    # strength of schedule (2/3 each) behind E and P. They go by the
    # wild-card list: conference % puts A first (1 to 0), where the league
    # list's strength of victory would put B first (1/2 to 0).
    lge = build_league(
        [[["A", "C"], ["B", "D"], ["E"]], [["P", "Q", "R"]]],
        [
            win("A", "C"),
            win("P", "A"),
            win("B", "Q"),
            win("E", "B"),
            win("Q", "R"),
            win("P", "R"),
        ],
    )
    assert names(Standings(lge, method="nfl").league())[2:4] == ("A", "B")


def test_nfl_league_from_the_bottom_takes_each_divisions_then_each_conferences_lowest():
    # Conference 1 is A1 and A2 in one division and A3 in another; conference
    # 2 is B1 alone and X, Y, Z and W. A1, A2, A3 and B1 are 1-1 with the
    # same strength of schedule (1/2), behind W. From the bottom: A2 is its
    # division's lowest (A1 beat it); of A2 and A3, conference 1's lowest is
    # A3 (A2 beat it), and B1 is conference 2's; of A3 and B1, the combined
    # league ranking puts B1 lower (-8 to -1), so it goes last. Then A3, A1
    # and A2, one conference, go by the wild-card list: A3 beat A1, the
    # division bests, and A1 beat A2. X over Y on division % (Z), then Z.
    lge = build_league(
        [[["A1", "A2"], ["A3"]], [["B1"], ["X", "Y", "Z", "W"]]],
        [
            ("A1", 30, "A2", 10),
            ("A3", 30, "A1", 10),
            ("A2", 11, "A3", 10),
            ("B1", 20, "X", 10),
            ("Y", 30, "B1", 10),
            ("X", 20, "Z", 10),
            ("Z", 20, "Y", 10),
            ("W", 20, "Z", 10),
        ],
    )
    assert names(Standings(lge, method="nfl").league()) == (
        "W",
        "A3",
        "A1",
        "A2",
        "B1",
        "X",
        "Y",
        "Z",
    )


def test_nfl_league_the_rest_still_of_both_conferences_goes_from_the_bottom_again():
    # Four one-team divisions, two per conference, every team 1-1 with the
    # same strength of schedule. From the bottom: the conference lowests are
    # A2 (A1 beat it) and B1 (B2 beat it), and the combined league ranking
    # puts A2 lower (-4 to -1), so it goes last. The rest still spans both
    # conferences: the lowests are now A1 and B1, and B1 beat A1, so A1 goes
    # next to last. Then B2 over B1, one conference.
    lge = build_league(
        [[["A1"], ["A2"]], [["B1"], ["B2"]]],
        [
            ("A1", 20, "A2", 10),
            ("A2", 11, "B2", 10),
            ("B2", 20, "B1", 10),
            ("B1", 30, "A1", 10),
        ],
    )
    assert names(Standings(lge, method="nfl").league()) == ("B2", "B1", "A1", "A2")


def test_nfl_league_level_teams_of_one_conference_are_ranked_best_first():
    # A and B in one division, C in another, all of conference 1, in a cycle
    # (A beat B, C beat A, B beat C): 1-1 each with the same strength of
    # schedule (1/2), above D, with no game. The wild-card list, best first:
    # the division bests A and C, C over A head-to-head, then A over B by the
    # division list. From the bottom, the division lowests B and C would go
    # on, B beat C, so C would go last: A, B, C.
    lge = build_league(
        [[["A", "B"], ["C"]], [["D"]]], [win("A", "B"), win("C", "A"), win("B", "C")]
    )
    assert names(Standings(lge, method="nfl", seed=0).league()) == (
        "C",
        "A",
        "B",
        "D",
    )


def test_nfl_league_level_teams_of_one_division_are_ranked_best_first():
    # X, Y and Z, one division, no game among them, 2-2 each with the same
    # strength of schedule (5/9), behind S and T. The division list, best
    # first: common games (T, the one opponent all three played) places X (1
    # to 0 and 0); then Y over Z on strength of victory (1/2 to 1/4). From
    # the bottom, Z would still go last, but X and Y alone share T, U and W,
    # where Y is 2/3 to X's 1/3: Y, X, Z. Below them U, W, P and Q, level
    # through net touchdowns, fall to the seed's coin.
    lge = build_league(
        [[["X", "Y", "Z"]], [["T", "U", "W", "P", "Q", "V", "R", "S", "N"]]],
        [
            win("X", "T"),
            win("T", "Y"),
            win("T", "Z"),
            win("U", "X"),
            win("Y", "U"),
            win("W", "X"),
            win("Y", "W"),
            win("X", "P"),
            win("Q", "Y"),
            win("Z", "V"),
            win("Z", "R"),
            win("S", "Z"),
            win("P", "Q"),
            win("V", "R"),
            win("S", "N"),
        ],
    )
    assert names(Standings(lge, method="nfl", seed=0).league())[:5] == (
        "S",
        "T",
        "X",
        "Y",
        "Z",
    )


def test_nfl_sends_the_teams_a_step_dropped_back_to_the_first_tie_breaker():
    # The second step drops C; A advances over B on the first. Then B and C
    # start over at the first step, where C beats B.
    rules = Rules(sort=(), breakers=(_pairs, _a_and_b_over_c), one_advances=True)
    ranker = _ranker([[["A", "B", "C"]]], MethodRules(rules, None, rules))
    assert ranker._order([A, B, C], rules) == (A, C, B)


def test_nfl_conference_keeps_only_each_divisions_best():
    # One conference: A1 and A2 in one division, B1 in the other.
    a1, a2, b1 = range(3)
    division = Rules(sort=(), breakers=(_prefer(a1, a2, b1),), one_advances=True)
    conference = Rules(
        sort=(),
        breakers=(_prefer(b1, a2, a1),),
        one_advances=True,
        by_division_first=True,
    )
    league = Rules(sort=(), breakers=())
    ranker = _ranker(
        [[["A1", "A2"], ["B1"]]], MethodRules(division, conference, league)
    )
    # A1 is its division's best; B1 beats it. Then A1 and A2, one division,
    # go by the division rules.
    assert ranker._order([a1, a2, b1], conference) == (b1, a1, a2)


def test_nfl_league_keeps_each_divisions_then_each_conferences_lowest():
    # Conference 1: A1 and A2 in one division, A3 in another; conference 2: B1.
    a1, a2, a3, b1 = range(4)
    division = Rules(sort=(), breakers=(_prefer(a1, a2, a3, b1),), one_advances=True)
    conference = Rules(
        sort=(),
        breakers=(_prefer(a3, a2, a1, b1),),
        one_advances=True,
        by_division_first=True,
    )
    league = Rules(
        sort=(),
        breakers=(_prefer(a2, b1, a1, a3),),
        one_advances=True,
        by_division_first=True,
    )
    ranker = _ranker(
        [[["A1", "A2"], ["A3"]], [["B1"]]], MethodRules(division, conference, league)
    )
    # Worked by hand from the steps above. From the bottom: A2 is its
    # division's lowest and A3 and B1 are alone in theirs; of A2 and A3, A2
    # is conference 1's lowest, and B1 is conference 2's; the league step
    # ranks B1 below A2, so B1 goes last. Then A1, A2 and A3, one conference,
    # go by the conference rules: the division bests A1 and A3 first, A3 over
    # A1, then A1 over A2 by the division rules. (From the top, B1 would go
    # first: the league step ranks it above A3, conference 1's best.)
    assert ranker._order([a1, a2, a3, b1], league) == (a3, a1, a2, b1)


def test_nfl_league_resolves_teams_of_both_conferences_from_the_bottom():
    # Conference 1 holds A and B, each its own division, and F and G;
    # conference 2 holds C, and D and E. C beat A, A beat B and B beat C,
    # and the three are 2-2 with the same strength of schedule (1/2). From
    # the bottom: B is conference 1's lowest (A beat it) and C conference
    # 2's; B beat C, so C is the league's lowest and goes last, although
    # strength of victory would put B last (3/7 to C's 4/7); then A over B.
    # (From the top, C would go first: it beat A, conference 1's best.)
    lge = build_league(
        [[["A"], ["B"], ["F", "G"]], [["C"], ["D", "E"]]],
        [
            win("C", "A"),
            win("A", "B"),
            win("B", "C"),
            win("B", "E"),
            win("D", "B"),
            win("C", "D"),
            win("E", "C"),
            win("D", "E"),
            win("A", "F"),
            win("G", "A"),
            win("G", "F"),
        ],
    )
    standings = Standings(lge, method="nfl")
    assert names(standings.league()) == ("G", "D", "A", "B", "C", "E", "F")


def test_nfl_league_resolves_the_rest_from_the_bottom_again():
    # Conference 1: A1 and A2, each its own division; conference 2: B1 and B2,
    # the same. Every division is one team.
    a1, a2, b1, b2 = range(4)
    division = Rules(sort=(), breakers=(), one_advances=True)
    conference = Rules(
        sort=(),
        breakers=(_prefer(a1, a2, b1, b2),),
        one_advances=True,
        by_division_first=True,
    )
    league = Rules(
        sort=(),
        breakers=(_prefer(b2, a2, b1, a1),),
        one_advances=True,
        by_division_first=True,
    )
    ranker = _ranker(
        [[["A1"], ["A2"]], [["B1"], ["B2"]]], MethodRules(division, conference, league)
    )
    # Worked by hand from the steps above. The conference lowests are A2 and
    # B2, and the league step ranks A2 below B2, so A2 goes last. The rest
    # still spans both conferences: the lowests are now A1 and B2, and the
    # league step ranks A1 below B2, so A1 goes next to last. Then B1 and B2,
    # one conference, go by the conference rules.
    assert ranker._order([a1, a2, b1, b2], league) == (b1, b2, a1, a2)


def test_nfl_league_tosses_the_coin_from_the_bottom_when_every_step_is_level():
    # Two conferences of one team each; the one league step does not apply,
    # so the coin decides, its last going last. That is the coin's order from
    # the top, which the division rules, with no step at all, give.
    a, b = range(2)
    division = Rules(sort=(), breakers=(), one_advances=True)
    conference = Rules(sort=(), breakers=(), one_advances=True, by_division_first=True)
    league = Rules(
        sort=(), breakers=(_skipped,), one_advances=True, by_division_first=True
    )
    ranker = _ranker([[["A"]], [["B"]]], MethodRules(division, conference, league))
    assert ranker._order([a, b], league) == ranker._order([a, b], division)


def test_nfl_on_a_real_season():
    # 2047 after the Super Bowl, with its records. Pinned in full from one
    # run with seed 0. The file's ties end at head-to-head between two clubs
    # (New York over Green Bay at 7-9, Philadelphia over San Francisco at
    # 6-10), so the lists are the game's conference orders and the 2048
    # standings file's league order: the NFL's lists on a real file, with no
    # later step deciding.
    lge = real_lge("PNFL-after-super-bowl.lge")
    touchdowns = real_touchdowns("PNFL-after-super-bowl.dat")
    standings = Standings(lge, method="nfl", seed=0, touchdowns=touchdowns)
    afc, nfc = lge.conferences
    assert names(standings.league()) == (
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
