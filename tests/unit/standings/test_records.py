"""Each team's standings row from the regular-season games."""

from __future__ import annotations

from fractions import Fraction

import pytest

from athc.fbpro98_lge import LgeFile
from athc.standings import Row, Split, rows_of
from tests.unit.fbpro98_standings.leagues import build_league, real_lge, win

# A and B share a division; C is in A's conference, another division; D is in
# the other conference.
SHAPE = [[["A", "B"], ["C"]], [["D"]]]


def _row(lge: LgeFile, name: str) -> Row:
    team = next(team for team in lge.teams if team.name == name)
    return rows_of(lge)[id(team)]


def test_overall_counts_wins_losses_and_ties() -> None:
    lge = build_league(SHAPE, [win("A", "B"), ("A", 10, "C", 10), win("D", "A")])
    assert _row(lge, "A").overall == Split(1, 1, 1)


def test_home_and_away() -> None:
    # win() puts the winner at home: A wins at home, then loses at C.
    lge = build_league(SHAPE, [win("A", "B"), win("C", "A")])
    row = _row(lge, "A")
    assert row.home == Split(1, 0, 0)
    assert row.away == Split(0, 1, 0)


def test_division_and_conference() -> None:
    lge = build_league(SHAPE, [win("A", "B"), win("C", "A"), win("A", "D")])
    row = _row(lge, "A")
    assert row.division == Split(1, 0, 0)  # B only
    assert row.conference == Split(1, 1, 0)  # B and C, never D


def test_points_for_and_against() -> None:
    lge = build_league(SHAPE, [("A", 24, "B", 17), ("C", 30, "A", 3)])
    row = _row(lge, "A")
    assert (row.points_for, row.points_against) == (27, 47)


@pytest.mark.parametrize(
    ("games", "streak"),
    [
        ([win("B", "A"), win("A", "B"), win("A", "C")], "W2"),
        ([win("A", "B"), win("B", "A"), win("C", "A")], "L2"),
        ([win("A", "B"), ("A", 10, "C", 10)], "-"),
        ([win("A", "B"), ("A", 10, "C", 10), win("A", "D")], "W1"),
        ([], "-"),
    ],
    ids=["wins", "losses", "tie last", "tie ends the run", "no games"],
)
def test_streak(games: list[tuple[str, int, str, int]], streak: str) -> None:
    lge = build_league(SHAPE, games)
    assert _row(lge, "A").streak == streak


def test_playoff_games_not_counted() -> None:
    lge = build_league(SHAPE, [win("B", "A")], playoffs=[[win("A", "D")]])
    row = _row(lge, "A")
    assert row.overall == Split(0, 1, 0)
    assert (row.points_for, row.points_against) == (10, 20)
    assert row.streak == "L1"


def test_every_team_has_a_row() -> None:
    lge = build_league(SHAPE)
    assert {id(team) for team in lge.teams} == set(rows_of(lge))


# --- surface, overtime, SOS and SOV ---


def _team(lge: LgeFile, name: str):
    return next(team for team in lge.teams if team.name == name)


@pytest.mark.parametrize(
    ("stadium", "grass", "turf", "indoors", "outdoors"),
    [(0, 1, 0, 0, 1), (1, 0, 1, 0, 1), (2, 0, 1, 1, 0)],
    ids=["grass outdoors", "turf outdoors", "turf indoors"],
)
def test_surface_splits(
    stadium: int, grass: int, turf: int, indoors: int, outdoors: int
) -> None:
    # A beats B at A's stadium; B's own stadium type does not count.
    lge = build_league(SHAPE, [win("A", "B")])
    _team(lge, "A").stadium_type = stadium
    _team(lge, "B").stadium_type = 2 - stadium
    won, lost = _row(lge, "A"), _row(lge, "B")
    assert (won.grass, won.turf, won.indoors, won.outdoors) == (
        Split(grass, 0, 0),
        Split(turf, 0, 0),
        Split(indoors, 0, 0),
        Split(outdoors, 0, 0),
    )
    assert (lost.grass, lost.turf, lost.indoors, lost.outdoors) == (
        Split(0, grass, 0),
        Split(0, turf, 0),
        Split(0, indoors, 0),
        Split(0, outdoors, 0),
    )


def test_tie_counts_in_its_surface() -> None:
    lge = build_league(SHAPE, [("C", 10, "A", 10)])
    _team(lge, "C").stadium_type = 1
    row = _row(lge, "A")
    assert (row.grass, row.turf, row.outdoors) == (
        Split(0, 0, 0),
        Split(0, 0, 1),
        Split(0, 0, 1),
    )


def test_overtime_split() -> None:
    # A beat B in overtime, then B beat A in regulation, then tied D in
    # overtime.
    lge = build_league(SHAPE, [win("A", "B"), win("B", "A"), ("D", 7, "A", 7)])
    lge.weeks[0][0].overtime = True
    lge.weeks[2][0].overtime = True
    assert _row(lge, "A").overtime == Split(1, 0, 1)
    assert _row(lge, "B").overtime == Split(0, 1, 0)


def test_sos_counts_each_game() -> None:
    # A met B twice and C once. B is 2-1 (it lost to A, beat A and C), C 0-3:
    # B's record counts twice, C's once, 4 wins in 9 games.
    lge = build_league(
        SHAPE,
        [win("A", "B"), win("B", "A"), win("A", "C"), win("B", "C"), win("D", "C")],
    )
    assert _row(lge, "B").overall == Split(2, 1, 0)
    assert _row(lge, "C").overall == Split(0, 3, 0)
    assert _row(lge, "A").sos == Fraction(4, 9)


def test_sov_counts_wins_only() -> None:
    # Same games: A beat B (2-1) and C (0-3), lost to B.
    lge = build_league(
        SHAPE,
        [win("A", "B"), win("B", "A"), win("A", "C"), win("B", "C"), win("D", "C")],
    )
    assert _row(lge, "A").sov == Fraction(2, 6)


def test_sos_with_ties() -> None:
    # A tied D; D is 0-0-1: a tie is a quarter of a win.
    lge = build_league(SHAPE, [("A", 7, "D", 7)])
    row = _row(lge, "A")
    assert row.sos == Fraction(1, 4)
    assert row.sov == 0


def test_no_games_zero() -> None:
    row = _row(build_league(SHAPE), "A")
    assert (row.sos, row.sov) == (0, 0)
    assert row.grass == row.turf == row.indoors == row.outdoors == row.overtime
    assert row.overtime == Split(0, 0, 0)
    assert row.vs_divisions == (Split(0, 0, 0),) * 3


def test_vs_divisions_in_file_order() -> None:
    # A beat B (its own division), lost to C (the next division) and tied D
    # (the other conference's division): one record a division, file order.
    lge = build_league(SHAPE, [win("A", "B"), win("C", "A"), ("D", 7, "A", 7)])
    assert _row(lge, "A").vs_divisions == (
        Split(1, 0, 0),
        Split(0, 1, 0),
        Split(0, 0, 1),
    )
    assert _row(lge, "D").vs_divisions == (
        Split(0, 0, 1),
        Split(0, 0, 0),
        Split(0, 0, 0),
    )


def test_real_vs_divisions_add_up_to_the_record() -> None:
    # 2049 after week 15: for every team the four divisions' records add up
    # to its overall record, and its own division's is its DIV record.
    lge = real_lge("PNFL-2049-after-week15.lge")
    own = [
        number
        for number, division in enumerate(
            division
            for conference in lge.conferences
            for division in conference.divisions
        )
        for _ in division.teams
    ]
    for team, division in zip(lge.teams, own, strict=True):
        row = rows_of(lge)[id(team)]
        total = (
            sum(split.wins for split in row.vs_divisions),
            sum(split.losses for split in row.vs_divisions),
            sum(split.ties for split in row.vs_divisions),
        )
        assert total == (row.overall.wins, row.overall.losses, row.overall.ties)
        assert row.vs_divisions[division] == row.division


def test_real_2049_week_15_rows() -> None:
    # Worked by hand from the file's bytes: each home team's T03 stadium
    # type, the S03 overtime bytes, and the 15 opponents' records.
    lge = real_lge("PNFL-2049-after-week15.lge")
    denver, atlanta = _row(lge, "Denver"), _row(lge, "Atlanta")
    assert (
        denver.grass,
        denver.turf,
        denver.indoors,
        denver.outdoors,
        denver.overtime,
    ) == (
        Split(7, 5, 0),
        Split(2, 1, 0),
        Split(0, 1, 0),
        Split(9, 5, 0),
        Split(2, 1, 0),
    )
    assert (denver.sos, denver.sov) == (Fraction(107, 225), Fraction(4, 9))
    assert (
        atlanta.grass,
        atlanta.turf,
        atlanta.indoors,
        atlanta.outdoors,
        atlanta.overtime,
    ) == (
        Split(0, 2, 0),
        Split(10, 3, 0),
        Split(7, 3, 0),
        Split(3, 2, 0),
        Split(0, 0, 0),
    )
    assert (atlanta.sos, atlanta.sov) == (Fraction(37, 75), Fraction(73, 150))


# W, L, T, PF and PA per team, in file order, tallied by hand from each file's
# regular-season scores (docs/formats/lge.md section 7). The 2047 season ends
# after the Super Bowl, whose playoff games do not count; its New England,
# Denver, Baltimore and Cincinnati lines are also in the fbpro98_lge tests.
PNFL_2048_AFTER_WEEK16 = (
    (7, 9, 0, 296, 360),  # Jacksonville
    (10, 6, 0, 395, 346),  # Buffalo
    (8, 8, 0, 334, 331),  # New England
    (10, 6, 0, 298, 257),  # Miami
    (6, 10, 0, 312, 326),  # Denver
    (8, 8, 0, 351, 347),  # Las Vegas
    (12, 4, 0, 422, 346),  # Cincinnati
    (5, 11, 0, 265, 379),  # Los Angeles
    (10, 6, 0, 326, 258),  # Pittsburgh
    (7, 9, 0, 433, 420),  # Atlanta
    (4, 12, 0, 275, 411),  # New York
    (2, 14, 0, 321, 441),  # Philadelphia
    (14, 2, 0, 431, 251),  # Washington
    (8, 8, 0, 359, 380),  # Green Bay
    (13, 3, 0, 439, 266),  # Chicago
    (4, 12, 0, 323, 413),  # Seattle
    (9, 7, 0, 333, 294),  # Minnesota
    (7, 9, 0, 327, 414),  # San Francisco
)
PNFL_2047_AFTER_SUPER_BOWL = (
    (6, 10, 0, 351, 368),  # Jacksonville
    (4, 12, 0, 286, 438),  # Buffalo
    (7, 8, 1, 351, 369),  # New England
    (11, 5, 0, 351, 318),  # Miami
    (9, 6, 1, 362, 323),  # Denver
    (8, 8, 0, 358, 393),  # Las Vegas
    (7, 9, 0, 359, 456),  # Cincinnati
    (13, 3, 0, 371, 235),  # Baltimore
    (5, 10, 1, 310, 365),  # Pittsburgh
    (9, 7, 0, 382, 347),  # Atlanta
    (7, 9, 0, 348, 388),  # New York
    (6, 10, 0, 362, 348),  # Philadelphia
    (9, 6, 1, 364, 332),  # Washington
    (7, 9, 0, 331, 374),  # Green Bay
    (12, 4, 0, 454, 263),  # Chicago
    (5, 11, 0, 351, 408),  # Seattle
    (11, 5, 0, 359, 265),  # Minnesota
    (6, 10, 0, 330, 390),  # San Francisco
)
NO_GAMES = (0, 0, 0, 0, 0)


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        ("PNFL-2048-after-week16.lge", PNFL_2048_AFTER_WEEK16),
        ("PNFL-after-super-bowl.lge", PNFL_2047_AFTER_SUPER_BOWL),
        ("PNFL-before-week1.lge", (NO_GAMES,) * 18),
        ("NFLPI97R.LGE", (NO_GAMES,) * 30),  # a stock league, not played
    ],
)
def test_rows_match_the_file_records(
    filename: str, expected: tuple[tuple[int, int, int, int, int], ...]
) -> None:
    """Each row counts the file's regular-season games."""
    lge = real_lge(filename)
    rows = rows_of(lge)
    assert (
        tuple(
            (
                row.overall.wins,
                row.overall.losses,
                row.overall.ties,
                row.points_for,
                row.points_against,
            )
            for row in (rows[id(team)] for team in lge.teams)
        )
        == expected
    )
