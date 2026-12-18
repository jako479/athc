"""Tests for athc.fbpro98_standings.playoffs: the bracket's shape and one
imagined season's playoff field, on small leagues built in code and real
files."""

from __future__ import annotations

from fractions import Fraction

import pytest

from athc.fbpro98_lge import LgeFile, Team
from athc.fbpro98_standings import (
    Bracket,
    Chances,
    NoBracket,
    PlayoffRace,
    bracket_of,
)
from tests.unit.fbpro98_standings.leagues import (
    Pairing,
    Played,
    Scheduled,
    Shape,
    build_league,
    real_lge,
    win,
)

# Conference 1: divisions A, B and C, D. Conference 2: E, F and G, H.
TWO = [[["A", "B"], ["C", "D"]], [["E", "F"], ["G", "H"]]]
# A bracket of 8 teams (rounds of 4, 2 and 1 games), its teams not set yet.
EIGHT: list[list[Pairing]] = [[(None, None)] * 4, [(None, None)] * 2, [(None, None)]]
SURE = Chances(berth=Fraction(1), division=Fraction(1), bye=Fraction(1))
OUT = Chances(berth=Fraction(0), division=Fraction(0), bye=Fraction(0))
HALF = Fraction(1, 2)


def _league(games: list[Played], left: list[Scheduled], shape: Shape = TWO) -> LgeFile:
    # One week left, holding every game of `left`.
    return build_league(shape, games, unplayed=EIGHT, left=[left])


def _team(lge: LgeFile, name: str) -> Team:
    (team,) = (team for team in lge.teams if team.name == name)
    return team


def _chances(lge: LgeFile, bracket: Bracket, *winners: str) -> dict[str, Chances]:
    race = PlayoffRace(lge, bracket, seed=0)
    found = race.chances([_team(lge, name) for name in winners])
    return {team.name: found[id(team)] for team in lge.teams}


# --- the bracket ---


def test_bracket_of_pnfl():
    assert bracket_of(real_lge("PNFL-2049-after-week15.lge")) == Bracket(4, 0)


def test_bracket_with_byes():
    # 12 teams: round 1's 4 games hold 8, round 2's 4 games take their 4
    # winners and 4 teams with a bye, 2 a conference.
    rounds: list[list[Pairing]] = [
        [(None, None)] * 4,
        [(None, None)] * 4,
        [(None, None)] * 2,
        [(None, None)],
    ]
    shape = [[["A", "B"], ["C", "D"], ["E", "F"]], [["G", "H"], ["I", "J"], ["K", "L"]]]
    assert bracket_of(build_league(shape, unplayed=rounds)) == Bracket(6, 2)


NONE: list[list[Pairing]] = []
# 6 teams over 3 conferences, 2 of them with a bye: rounds of 2, 2 and 1.
SIX: list[list[Pairing]] = [[(None, None)] * 2, [(None, None)] * 2, [(None, None)]]
# 4 teams: rounds of 2 and 1.
FOUR: list[list[Pairing]] = [[(None, None)] * 2, [(None, None)]]


@pytest.mark.parametrize(
    ("shape", "rounds", "reason"),
    [
        (TWO, NONE, "The league file has no playoff games."),
        (
            [[["A", "B"]], [["C", "D"]], [["E", "F"]]],
            EIGHT,
            "The playoff field does not split evenly between the conferences.",
        ),
        (
            [[["A", "B"]], [["C", "D"]], [["E", "F"]]],
            SIX,
            "The first-round byes do not split evenly between the conferences.",
        ),
        (
            [[["A"], ["B"], ["C"]], [["D"], ["E"], ["F"]]],
            FOUR,
            "A conference has more divisions than playoff places.",
        ),
    ],
)
def test_no_bracket(shape: Shape, rounds: list[list[Pairing]], reason: str):
    assert bracket_of(build_league(shape, unplayed=rounds)) == NoBracket(reason)


def test_as_many_divisions_as_playoff_places():
    # Two divisions a conference, two places: one more division would fail.
    shape = [[["A"], ["B"]], [["C"], ["D"]]]
    assert bracket_of(build_league(shape, unplayed=FOUR)) == Bracket(2, 0)


# --- the games left ---


def test_games_left_in_week_order():
    race = PlayoffRace(real_lge("PNFL-2049-after-week14.lge"), Bracket(4, 0))
    assert len(race.games) == 18
    assert race.weeks == (15,) * 9 + (16,) * 9
    first = race.games[0]
    assert (first.home.name, first.away.name) == ("San Diego", "Atlanta")


def test_winner_not_in_the_game_rejected():
    lge = _league([], [("A", "E")])
    race = PlayoffRace(lge, Bracket(2, 0))
    with pytest.raises(ValueError) as info:
        race.chances([_team(lge, "C")])
    assert str(info.value) == "Game 1, A v E: C does not play in it."


@pytest.mark.parametrize("count", [0, 2])
def test_wrong_number_of_winners_rejected(count: int):
    lge = _league([], [("A", "E")])
    race = PlayoffRace(lge, Bracket(2, 0))
    with pytest.raises(ValueError) as info:
        race.chances([_team(lge, "A")] * count)
    assert str(info.value) == f"Expected 1 winner, one per game left, got {count}."


# --- one imagined season ---

# A and C lead their divisions by a game; their division rivals have no
# game left, so each wins its division whatever happens.
LEADERS = [win("A", "B"), win("C", "D")]


def test_certain_berth():
    lge = _league(LEADERS, [("A", "C")])
    chances = _chances(lge, Bracket(2, 1), "A")
    assert chances["A"] == SURE
    assert chances["C"] == Chances(
        berth=Fraction(1), division=Fraction(1), bye=Fraction(0)
    )


def test_certain_miss():
    lge = _league(LEADERS, [("A", "C")])
    chances = _chances(lge, Bracket(2, 1), "C")
    assert chances["B"] == OUT
    assert chances["D"] == OUT
    assert chances["A"].bye == 0
    assert chances["C"].bye == 1


def test_division_winner_from_an_open_tier():
    # A and B both win their game left, against the other conference: level
    # to net points, which is open.
    lge = _league([], [("A", "E"), ("B", "F")])
    chances = _chances(lge, Bracket(2, 0), "A", "B")
    assert chances["A"].division == HALF
    assert chances["B"].division == HALF


def test_bye_share():
    # A and C both win: level division winners to net points, one bye.
    lge = _league(LEADERS, [("A", "E"), ("C", "F")])
    chances = _chances(lge, Bracket(2, 1), "A", "C")
    assert chances["A"] == Chances(berth=Fraction(1), division=Fraction(1), bye=HALF)
    assert chances["C"] == Chances(berth=Fraction(1), division=Fraction(1), bye=HALF)


def test_coin_flip_wild_card_share_is_one_half():
    # B and D, each 1-1 and level to net points, share the one wild card.
    lge = _league(LEADERS, [("B", "E"), ("D", "F")])
    chances = _chances(lge, Bracket(3, 0), "B", "D")
    assert chances["B"] == Chances(berth=HALF, division=Fraction(0), bye=Fraction(0))
    assert chances["D"] == Chances(berth=HALF, division=Fraction(0), bye=Fraction(0))
    assert chances["A"].berth == 1


def test_other_conference_ranked_too():
    lge = _league(LEADERS, [("E", "F")])
    chances = _chances(lge, Bracket(2, 0), "E")
    assert chances["E"] == Chances(
        berth=Fraction(1), division=Fraction(1), bye=Fraction(0)
    )
    assert chances["F"] == OUT


def test_regular_season_over_has_no_open_tiers():
    lge = real_lge("PNFL-2048-after-week16.lge")
    race = PlayoffRace(lge, Bracket(4, 0), seed=0)
    assert race.games == ()
    chances = race.chances(())
    assert len(chances) == 18
    assert all(
        share in (0, 1)
        for found in chances.values()
        for share in (found.berth, found.division, found.bye)
    )
    assert sum(found.berth for found in chances.values()) == 8
    divisions = sum(len(conference.divisions) for conference in lge.conferences)
    assert sum(found.division for found in chances.values()) == divisions


def test_one_conference_ranked_on_request():
    lge = _league(LEADERS, [("A", "C"), ("E", "F")])
    race = PlayoffRace(lge, Bracket(2, 0), seed=0)
    winners = [_team(lge, "A"), _team(lge, "E")]
    both = race.chances(winners)
    first = race.chances(winners, conference=lge.conferences[0])
    assert set(first) == {id(team) for team in lge.teams[:4]}
    assert all(first[key] == both[key] for key in first)


def test_a_conference_of_another_file_rejected():
    lge = _league([], [("A", "E")])
    race = PlayoffRace(lge, Bracket(2, 0))
    other = _league([], [("A", "E")]).conferences[0]
    with pytest.raises(ValueError) as info:
        race.chances([_team(lge, "A")], conference=other)
    assert str(info.value) == "Not a conference of the file: 'C1'."


def test_named_field_once_every_playoff_team_is_named():
    # Round 1 sets the four teams of a 4-team bracket; before, none.
    named = build_league(TWO, unplayed=[[("A", "C"), ("E", "G")], [(None, None)]])
    race = PlayoffRace(named, Bracket(2, 0))
    assert race.named_field == {id(_team(named, name)) for name in "ACEG"}
    not_yet = build_league(TWO, unplayed=[[("A", "C"), (None, None)], [(None, None)]])
    assert PlayoffRace(not_yet, Bracket(2, 0)).named_field is None
