"""Tests for athc.fbpro98_standings.season: a league file's season as
numbers."""

from __future__ import annotations

import pytest

from athc.fbpro98_standings import TeamTouchdownRecord
from athc.fbpro98_standings.season import Result, season_of
from tests.unit.fbpro98_standings.leagues import build_league, names, real_lge, win

# Conference 1: division 1 is A and B, division 2 is C; conference 2 is D.
SHAPE = [[["A", "B"], ["C"]], [["D"]]]


def test_teams_numbered_in_file_order_with_their_division_and_conference():
    season = season_of(build_league(SHAPE))
    assert names(season.teams) == ("A", "B", "C", "D")
    assert season.division_of == (0, 0, 1, 2)
    assert season.conference_of == (0, 0, 0, 1)
    assert season.division_members(0) == (0, 1)


def test_a_game_counts_for_both_teams():
    season = season_of(build_league(SHAPE, [("A", 20, "B", 10)]))
    assert season.results == (
        (Result(opponent=1, scored=20, allowed=10, division=True, conference=True),),
        (Result(opponent=0, scored=10, allowed=20, division=True, conference=True),),
        (),
        (),
    )


def test_imagined_games_are_open_results_for_both_teams():
    # C beats A in a game not played yet: a win, its score meaningless.
    season = season_of(build_league(SHAPE, [("A", 20, "B", 10)]))
    imagined = season.imagined([(2, 0)])
    assert imagined.results[0] == (
        Result(1, 20, 10, True, True),
        Result(2, 0, 1, False, True, open=True),
    )
    assert imagined.results[2] == (Result(0, 1, 0, False, True, open=True),)
    assert imagined.results[1] == season.results[1]
    assert imagined.has_open
    assert not season.has_open
    assert season.results[2] == ()


def test_games_marked_division_and_conference():
    season = season_of(build_league(SHAPE, [("A", 20, "C", 10), ("A", 20, "D", 10)]))
    assert season.results == (
        (Result(2, 20, 10, False, True), Result(3, 20, 10, False, False)),
        (),
        (Result(0, 10, 20, False, True),),
        (Result(0, 10, 20, False, False),),
    )


def test_won_and_lost():
    # Equal results say nothing about `won` and `lost`, so each is asserted.
    season = season_of(build_league(SHAPE, [("A", 20, "B", 10), ("A", 10, "C", 10)]))
    won, tied = season.results[0]
    assert (won.won, won.lost) == (True, False)
    assert (tied.won, tied.lost) == (False, False)
    (lost,) = season.results[1]
    assert (lost.won, lost.lost) == (False, True)


def test_playoff_round_reached_and_the_final():
    # Round 1: A over B, D over C; final: D over A.
    lge = build_league(
        SHAPE, playoffs=[[win("A", "B"), win("D", "C")], [win("D", "A")]]
    )
    season = season_of(lge)
    assert season.playoff_round == (2, 1, 1, 3)
    assert season.playoffs_over == (True, True, True, True)
    assert season.rounds_played == (True, True)
    assert season.field_named


def test_a_bye_counts_by_the_later_round():
    # B sat out round 1 and won the final.
    lge = build_league(SHAPE, playoffs=[[win("A", "C")], [win("B", "A")]])
    season = season_of(lge)
    assert season.playoff_round == (2, 3, 1, 0)
    assert season.playoffs_over == (True, True, True, False)
    assert season.field_named


def test_a_scheduled_game_counts_as_reaching_its_round():
    # Round 1 played: A over B, D over C. The final, A against D, is set but
    # not played: both have reached it, and neither is out.
    lge = build_league(
        SHAPE,
        playoffs=[[win("A", "B"), win("D", "C")]],
        unplayed=[[], [("A", "D")]],
    )
    season = season_of(lge)
    assert season.playoff_round == (2, 1, 1, 2)
    assert season.playoffs_over == (False, True, True, False)
    assert season.rounds_played == (True, False)


def test_a_half_played_round_is_not_played():
    lge = build_league(
        SHAPE, playoffs=[[win("A", "B")]], unplayed=[[("C", "D")], [(None, None)]]
    )
    season = season_of(lge)
    assert season.playoff_round == (2, 1, 1, 1)
    assert season.rounds_played == (False, False)


def test_no_playoff_team_before_the_game_sets_round_one():
    lge = build_league(SHAPE, unplayed=[[(None, None), (None, None)], [(None, None)]])
    season = season_of(lge)
    assert season.playoff_round == (0, 0, 0, 0)
    assert season.rounds_played == (False, False)
    assert not season.field_named


# Six teams; round 1 is one game, round 2 two (round 1's winner and three
# teams with a bye), then the final: a bracket of five.
BYES = [[["A", "B", "C", "D", "E", "F"]]]


@pytest.mark.parametrize(
    ("second_round", "named"),
    [
        ([("C", None), ("D", None)], False),
        ([("C", None), ("D", "E")], True),
    ],
    ids=["four of five", "five of five"],
)
def test_the_field_is_named_once_every_bye_team_is(second_round, named):
    lge = build_league(BYES, unplayed=[[("A", "B")], second_round, [(None, None)]])
    assert season_of(lge).field_named is named


def test_a_league_without_playoffs_names_its_whole_field():
    season = season_of(build_league(SHAPE))
    assert season.rounds_played == ()
    assert season.field_named


@pytest.mark.parametrize(("left", "over"), [(0, True), (1, False)])
def test_regular_season_over_when_no_game_is_left(left, over):
    season = season_of(build_league(SHAPE, unplayed_regular=left))
    assert season.regular_season_over is over


def test_net_touchdowns_by_team_number():
    # Team 2 is B, at index 1.
    season = season_of(build_league(SHAPE), [TeamTouchdownRecord(2, 5, 1)])
    assert season.net_touchdowns == (0, 4, 0, 0)


def test_net_touchdowns_default_to_zero():
    assert season_of(build_league(SHAPE)).net_touchdowns == (0, 0, 0, 0)


def test_real_season():
    # 2047 after the Super Bowl: Miami beat Minnesota in the final.
    season = season_of(real_lge("PNFL-after-super-bowl.lge"))
    assert len(season.teams) == 18
    assert all(len(games) == 16 for games in season.results)
    reached = {
        team.name: round_
        for team, round_ in zip(season.teams, season.playoff_round, strict=True)
    }
    assert (reached["Miami"], reached["Minnesota"]) == (4, 3)
    assert sorted(reached.values()) == [0] * 10 + [1] * 4 + [2] * 2 + [3, 4]
    assert all(
        season.playoffs_over[team]
        for team, round_ in enumerate(season.playoff_round)
        if round_
    )
    assert season.rounds_played == (True, True, True)
    assert season.regular_season_over
    assert season.field_named


def test_real_season_between_the_regular_season_and_round_one():
    # 2047 after week 16: the game has set round 1's eight teams.
    season = season_of(real_lge("PNFL-after-week16.lge"))
    names_in = {
        team.name
        for team, round_ in zip(season.teams, season.playoff_round, strict=True)
        if round_
    }
    assert names_in == {
        "Baltimore",
        "Las Vegas",
        "Washington",
        "Minnesota",
        "Miami",
        "Denver",
        "Chicago",
        "Atlanta",
    }
    assert set(season.playoff_round) == {0, 1}
    assert not any(season.playoffs_over)
    assert season.rounds_played == (False, False, False)
    assert season.regular_season_over
    assert season.field_named
