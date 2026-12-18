"""Tests for athc.fbpro98_standings.standings: the ranking engine, the coin
toss, and the caller's mistakes."""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from athc.fbpro98_lge import Conference, Division, Game, LgeFile, Team
from athc.fbpro98_standings import Standings, StandingsError, TeamTouchdownRecord
from athc.fbpro98_standings.rules import DIVISION, Rules
from athc.fbpro98_standings.season import season_of
from athc.fbpro98_standings.standings import Ranker
from athc.fbpro98_standings.steps import Context, Values
from tests.unit.fbpro98_lge.conftest import build_empty_roster
from tests.unit.fbpro98_standings.leagues import (
    NO_GAMES,
    build_league,
    names,
    real_lge,
    win,
)

SIX = [[["A", "B", "C", "D", "E", "F"]]]
THREE = [[["A", "B", "C"]]]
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


def test_regroup_ranks_the_placed_teams_and_the_rest_again():
    # Three level teams: the second step places A and B over C; A and B start
    # over at the first step, which puts A first.
    rules = Rules(sort=(), breakers=(_pairs, _a_and_b_over_c))
    ranker = Ranker(season_of(build_league(THREE)), seed=0)
    assert ranker._order([A, B, C], rules) == (A, B, C)


def test_a_seed_repeats_the_coin_toss():
    lge = build_league(SIX)
    division = lge.conferences[0].divisions[0]
    first = Standings(lge, seed=7).division(division)
    second = Standings(lge, seed=7).division(division)
    assert names(first) == names(second)
    assert sorted(names(first)) == ["A", "B", "C", "D", "E", "F"]


def test_the_coin_toss_does_not_depend_on_what_was_asked_before():
    lge = build_league(SIX)
    division = lge.conferences[0].divisions[0]
    one = Standings(lge, seed=7)
    two = Standings(lge, seed=7)
    league_first = one.rankings()
    division_second = one.division(division)
    division_first = two.division(division)
    league_second = two.rankings()
    assert (league_first, division_second) == (league_second, division_first)


def test_without_a_seed_the_same_question_gets_the_same_answer():
    lge = build_league(SIX)
    division = lge.conferences[0].divisions[0]
    standings = Standings(lge)
    assert standings.division(division) == standings.division(division)
    assert standings.rankings() == standings.rankings()
    assert standings.known_rankings() == standings.known_rankings()


def test_team_moves_need_the_previous_file():
    with pytest.raises(ValueError) as info:
        Standings(build_league(SIX), team_moves={"A": "B"})
    assert str(info.value) == "team_moves needs the previous season's file."


def test_a_division_of_another_file_rejected():
    other = build_league(SIX).conferences[0].divisions[0]
    with pytest.raises(ValueError) as info:
        Standings(build_league(SIX)).division(other)
    assert str(info.value) == "Not a division of the current file: 'D1'."


def test_a_conference_of_another_file_rejected():
    other = build_league(SIX).conferences[0]
    with pytest.raises(ValueError) as info:
        Standings(build_league(SIX)).conference(other)
    assert str(info.value) == "Not a conference of the current file: 'C1'."


def test_a_touchdown_record_for_a_team_not_in_the_file_rejected():
    records = [TeamTouchdownRecord(4, 1, 0)]
    with pytest.raises(StandingsError) as info:
        Standings(build_league(THREE), touchdowns=records)
    assert str(info.value) == (
        "Touchdown record for team 4: Not a team in the file (3 teams)."
    )


def test_an_empty_division_has_no_standings():
    lge = build_league([[["A", "B"], []]])
    conference = lge.conferences[0]
    standings = Standings(lge, seed=0)
    assert standings.division(conference.divisions[1]) == ()
    assert sorted(names(standings.conference(conference))) == ["A", "B"]


def test_teams_that_look_alike_stay_apart():
    # Two teams equal in every field: told apart by position, never by value.
    first = Team(name="A", nickname="", record=NO_GAMES, roster=build_empty_roster())
    second = Team(name="A", nickname="", record=NO_GAMES, roster=build_empty_roster())
    division = Division(name="D1", teams=[first, second])
    lge = LgeFile(
        conferences=[
            Conference(name="C1", divisions=[division]),
        ],
        weeks=[[Game(second, 20, first, 10)]],
    )
    ranked = Standings(lge).division(division)
    assert ranked[0] is second
    assert ranked[1] is first


@pytest.mark.parametrize(
    "filename",
    [
        "PNFL-before-week1.lge",
        "PNFL-after-week16.lge",
        "PNFL-after-round1.lge",
        "PNFL-after-round2.lge",
    ],
)
def test_every_answer_on_a_season_not_finished(filename):
    # Before week 1 every team is level; after week 16 no playoff game is
    # played; after rounds 1 and 2 the final is still to play. Every request
    # still lists each team once, and the known rankings one place per team.
    lge = real_lge(filename)
    standings = Standings(lge, seed=0)
    assert sorted(names(standings.rankings())) == sorted(names(lge.teams))
    assert len(standings.known_rankings()) == len(lge.teams)
    for conference in lge.conferences:
        teams = [team for division in conference.divisions for team in division.teams]
        assert sorted(names(standings.conference(conference))) == sorted(names(teams))
        for division in conference.divisions:
            assert sorted(names(standings.division(division))) == sorted(
                names(division.teams)
            )


# Conference 1: division 0 is A, B, C; division 1 is D, E. Conference 2: F.
OPEN_SHAPE = [[["A", "B", "C"], ["D", "E"]], [["F"]]]
D, E, F = range(3, 6)


def _imagined_ranker(
    games: Sequence[tuple[str, int, str, int]], *left: tuple[int, int]
) -> Ranker:
    # A ranker of OPEN_SHAPE's season with `games` played and the `left`
    # (winner, loser) games imagined.
    season = season_of(build_league(OPEN_SHAPE, games)).imagined(left)
    return Ranker(season, seed=0)


def test_division_net_points_decide_in_an_imagined_season():
    # A and B level through conference %, their games left outside the
    # division: division net points, 7 to 3, put A first.
    ranker = _imagined_ranker(
        [win("A", "C", by=7), win("B", "C", by=3)], (A, D), (B, F)
    )
    assert ranker.division_tiers(0) == ((A,), (B,), (C,))


def test_open_step_leaves_the_level_teams_in_one_tier():
    # A and B level through division net points; each has a game left, so net
    # points is open and they share a tier.
    ranker = _imagined_ranker([win("A", "C"), win("B", "C")], (A, D), (B, E))
    first, last = ranker.division_tiers(0)
    assert sorted(first) == [A, B]
    assert last == (C,)
    assert ranker.division_order(0) == (*first, C)


def test_coin_toss_is_one_tier_in_an_imagined_season():
    # A, B and C are level on every step, none with a game left; only D and E
    # have one, but the season is imagined, so the coin is open too.
    ranker = _imagined_ranker([], (D, E))
    (tier,) = ranker.division_tiers(0)
    assert sorted(tier) == [A, B, C]
    assert ranker.division_tiers(1) == ((D,), (E,))


def test_coin_toss_orders_a_played_season_as_before():
    # No game left: every tier holds one team, in the coin's order.
    ranker = Ranker(season_of(build_league(OPEN_SHAPE)), seed=0)
    tiers = ranker.division_tiers(0)
    assert [len(tier) for tier in tiers] == [1, 1, 1]
    assert tuple(team for (team,) in tiers) == ranker.division_order(0)
    coin = ranker._coin
    assert ranker.division_order(0) == tuple(sorted((A, B, C), key=coin.__getitem__))


def test_order_tiers_sorts_then_breaks_ties():
    # B (imagined) and C are 1-0, A 0-1; C's division win puts it over B.
    ranker = _imagined_ranker([win("C", "A")], (B, D))
    assert ranker.order_tiers([A, B, C], DIVISION) == ((C,), (B,), (A,))


# Two conferences, three divisions of three; no games, so the coin decides.
LEVEL = [[["A", "B", "C"], ["D", "E", "F"]], [["G", "H", "I"]]]


@pytest.mark.parametrize("seed", range(10))
def test_conference_standings_agree_with_division_standings(seed):
    # Division-mates come out of the conference in their division's order,
    # even when the coin decides both.
    lge = build_league(LEVEL)
    standings = Standings(lge, seed=seed)
    for conference in lge.conferences:
        ranked = names(standings.conference(conference))
        for division in conference.divisions:
            members = set(names(division.teams))
            assert tuple(name for name in ranked if name in members) == names(
                standings.division(division)
            )
