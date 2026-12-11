"""Tests for Standings with the previous season's file: last season's
results for the current season's divisions and teams."""

from __future__ import annotations

import re

import pytest

from athc.fbpro98_standings import Standings, StandingsError, TeamTouchdownRecord
from tests.unit.fbpro98_standings.leagues import (
    build_league,
    names,
    real_lge,
    real_touchdowns,
    win,
)

# The 2048 standings file (git dade898^,
# config/release/leagues/PNFL/standings/2048.league.ini): the overall order,
# then each division's finish, in the 2048 file's division order.
OVERALL_2048 = (
    "Miami",
    "Minnesota",
    "Los Angeles",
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
DIVISIONS_2048 = (
    ("Miami", "New England", "Jacksonville", "Buffalo"),
    ("Los Angeles", "Denver", "Las Vegas", "Cincinnati", "Pittsburgh"),
    ("Washington", "Atlanta", "New York", "Philadelphia"),
    ("Chicago", "Minnesota", "Green Bay", "San Francisco", "Seattle"),
)
# The 2047 standings file (git dade898^,
# config/release/leagues/PNFL/standings/2047.league.ini): the overall order,
# then each division's finish. Its overall section names New York A
# "Baltimore" and Indianapolis "Cincinnati"; after MOVES_2047 they are
# Cincinnati and Baltimore.
OVERALL_2047 = (
    "Pittsburgh",
    "Washington",
    "Minnesota",
    "Cincinnati",
    "Miami",
    "Buffalo",
    "Seattle",
    "San Francisco",
    "Baltimore",
    "Las Vegas",
    "Philadelphia",
    "Chicago",
    "Green Bay",
    "Denver",
    "Jacksonville",
    "Atlanta",
    "New York",
    "New England",
)
DIVISIONS_2047 = (
    ("Miami", "Buffalo", "Jacksonville", "New England"),
    ("Pittsburgh", "Cincinnati", "Baltimore", "Las Vegas", "Denver"),
    ("Washington", "Philadelphia", "Atlanta", "New York"),
    ("Minnesota", "Seattle", "San Francisco", "Chicago", "Green Bay"),
)
MOVES_2048 = {"Baltimore": "Los Angeles"}
MOVES_2047 = {
    "Houston": "Miami",
    "New York A": "Cincinnati",
    "Indianapolis": "Baltimore",
    "New York N": "New York",
}


def test_2047_to_2048_matches_the_2048_standings_file():
    previous = real_lge("PNFL-after-super-bowl.lge")
    current = real_lge("PNFL-2048-after-week1.lge")
    touchdowns = real_touchdowns("PNFL-after-super-bowl.dat")
    standings = Standings(current, previous, MOVES_2048, seed=0, touchdowns=touchdowns)
    assert names(standings.rankings()) == OVERALL_2048
    assert (
        tuple(
            names(standings.division(division))
            for conference in current.conferences
            for division in conference.divisions
        )
        == DIVISIONS_2048
    )


def test_answers_are_the_current_files_teams():
    previous = real_lge("PNFL-after-super-bowl.lge")
    current = real_lge("PNFL-2048-after-week1.lge")
    standings = Standings(current, previous, MOVES_2048, seed=0)
    assert sorted(map(id, standings.rankings())) == sorted(map(id, current.teams))


def test_a_team_that_changed_division_brings_its_record():
    # 2047 AFC East: Miami (11-5 as Houston) and Jacksonville (5-11) came from
    # the West; Buffalo (10-6) and New England (3-13) stayed.
    previous = real_lge("PNFL-2046-after-super-bowl.lge")
    current = real_lge("PNFL-2047-after-week1.lge")
    touchdowns = real_touchdowns("PNFL-2046-after-super-bowl.dat")
    standings = Standings(current, previous, MOVES_2047, seed=0, touchdowns=touchdowns)
    east = next(
        division
        for conference in current.conferences
        for division in conference.divisions
        if "Miami" in names(division.teams)
    )
    assert names(standings.division(east)) == (
        "Miami",
        "Buffalo",
        "Jacksonville",
        "New England",
    )
    assert names(standings.rankings()) == OVERALL_2047
    assert (
        tuple(
            names(standings.division(division))
            for conference in current.conferences
            for division in conference.divisions
        )
        == DIVISIONS_2047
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
    ],
    ids=["A up", "B up"],
)
def test_touchdowns_are_the_previous_seasons(records, expected):
    # Last season A and B each beat C 20-10, level through every other step;
    # this season's file lists the same teams as B, A, C. The records are
    # keyed by the previous file's numbers: A is 1 there and 2 here.
    previous = build_league([[["A", "B", "C"]]], [win("A", "C"), win("B", "C")])
    current = build_league([[["B", "A", "C"]]])
    standings = Standings(current, previous, seed=0, touchdowns=records)
    division = current.conferences[0].divisions[0]
    assert names(standings.division(division)) == expected


def test_a_missing_team_move_is_an_error():
    previous = real_lge("PNFL-after-super-bowl.lge")
    current = real_lge("PNFL-2048-after-week1.lge")
    with pytest.raises(
        StandingsError,
        match=re.escape("Team(s) not in the current file: Baltimore."),
    ):
        Standings(current, previous)
