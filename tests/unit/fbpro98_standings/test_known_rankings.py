"""Tests for the known rankings: the rankings, each place shown once nothing
left to play can change it."""

from __future__ import annotations

import pytest

from athc.fbpro98_lge import Team
from athc.fbpro98_standings import Standings
from tests.unit.fbpro98_standings.leagues import (
    build_league,
    real_lge,
    real_touchdowns,
    win,
)
from tests.unit.fbpro98_standings.test_rankings import RANKINGS_2047, RANKINGS_PCFL


def _places(order: tuple[Team | None, ...]) -> tuple[str | None, ...]:
    return tuple(None if team is None else team.name for team in order)


@pytest.mark.parametrize(
    ("filename", "known"),
    [
        ("PNFL-before-week1.lge", 0),
        # Round 1's eight teams are set: the ten others are known.
        ("PNFL-after-week16.lge", 10),
        # Las Vegas, Atlanta, Washington and Denver lost in round 1.
        ("PNFL-after-round1.lge", 14),
        # Chicago and Baltimore lost in round 2.
        ("PNFL-after-round2.lge", 16),
        ("PNFL-after-super-bowl.lge", 18),
    ],
)
def test_2047_known_rankings_as_the_season_went(filename, known):
    # The season blocks of the .dat do not change in the playoffs, so the
    # week-16 file's records serve every file but the first, which has none.
    touchdowns = real_touchdowns("PNFL-after-week16.dat") if known else ()
    standings = Standings(real_lge(filename), seed=0, touchdowns=touchdowns)
    assert _places(standings.known_rankings()) == (
        *[None] * (18 - known),
        *RANKINGS_2047[18 - known :],
    )


def test_pcfl_known_rankings():
    lge = real_lge("PCFL-after-super-bowl.lge")
    touchdowns = real_touchdowns("PCFL-after-super-bowl.dat")
    standings = Standings(lge, seed=0, touchdowns=touchdowns)
    assert _places(standings.known_rankings()) == RANKINGS_PCFL


def test_known_rankings_answer_with_the_current_files_teams():
    # 2047's order for the 2048 file: Baltimore became Los Angeles.
    previous = real_lge("PNFL-after-super-bowl.lge")
    current = real_lge("PNFL-2048-after-week1.lge")
    touchdowns = real_touchdowns("PNFL-after-super-bowl.dat")
    standings = Standings(
        current, previous, {"Baltimore": "Los Angeles"}, seed=0, touchdowns=touchdowns
    )
    renamed = {"Baltimore": "Los Angeles"}
    assert _places(standings.known_rankings()) == tuple(
        renamed.get(name, name) for name in RANKINGS_2047
    )


# One division of four: C (1-0) and D (0-1) out of the playoffs; round 1,
# A against B, set.
FOUR = [[["A", "B", "C", "D"]]]


@pytest.mark.parametrize(
    ("left", "expected"),
    [(0, (None, None, "C", "D")), (1, (None, None, None, None))],
    ids=["no game left", "one game left"],
)
def test_every_place_blank_while_a_regular_season_game_is_left(left, expected):
    lge = build_league(
        FOUR, [win("C", "D")], unplayed=[[("A", "B")]], unplayed_regular=left
    )
    assert _places(Standings(lge).known_rankings()) == expected


# Six teams: E (1-0) and F (0-1) out of the playoffs; B (1-0) and D (0-1)
# lose in round 1; A beats C in the final.
SIX = [[["A", "B", "C", "D", "E", "F"]]]
SIX_GAMES = [win("E", "F"), win("B", "D")]
ROUND_ONE = [win("A", "B"), win("C", "D")]


@pytest.mark.parametrize(
    ("playoffs", "unplayed", "expected"),
    [
        # B (1-0) ranks above C (0-0) and above D (0-1), so B is the better
        # of round 1's two losers whoever loses the other game.
        (
            [ROUND_ONE[:1]],
            [[("C", "D")], [(None, None)]],
            (None, None, "B", None, "E", "F"),
        ),
        ([ROUND_ONE], [[], [("A", "C")]], (None, None, "B", "D", "E", "F")),
        ([ROUND_ONE, [win("A", "C")]], [], ("A", "C", "B", "D", "E", "F")),
    ],
    ids=["round 1 half played", "final set", "final played"],
)
def test_a_playoff_loser_once_its_place_among_the_losers_is_sure(
    playoffs, unplayed, expected
):
    lge = build_league(SIX, SIX_GAMES, playoffs, unplayed=unplayed)
    assert _places(Standings(lge).known_rankings()) == expected


def test_a_playoff_loser_between_the_teams_still_to_play_is_not_known():
    # C is 1-0, B 1-1, D 0-1. Round 1: A beat B; C against D is not played.
    # If C loses, C is above B (B fourth); if D loses, B is above D (B third).
    games = [win("E", "F"), win("C", "F"), win("B", "D"), win("F", "B")]
    lge = build_league(
        SIX, games, [[win("A", "B")]], unplayed=[[("C", "D")], [(None, None)]]
    )
    assert _places(Standings(lge).known_rankings()) == (
        None, None, None, None, "E", "F",
    )  # fmt: skip


def test_a_playoff_loser_is_not_known_while_its_round_has_a_game_without_both_teams():
    # Round 1, A against B, is not played; round 2: C beat D, and E waits for
    # round 1's winner; F is out. D lost in round 2, but the round's other
    # loser is not named yet.
    lge = build_league(
        SIX,
        playoffs=[[], [win("C", "D")]],
        unplayed=[[("A", "B")], [("E", None)], [(None, None)]],
    )
    assert _places(Standings(lge).known_rankings()) == (*(None,) * 5, "F")


@pytest.mark.parametrize(
    ("first_round", "second_round", "expected"),
    [
        ([], [("C", None), ("D", None)], (None,) * 6),
        ([], [("C", None), ("D", "E")], (*(None,) * 5, "F")),
        ([win("A", "B")], [("C", "A"), ("D", None)], (None,) * 6),
        ([win("A", "B")], [("C", "A"), ("D", "E")], (*(None,) * 4, "B", "F")),
    ],
    ids=[
        "a bye team not set",
        "every bye team set",
        "round 1 played, a bye team not set",
        "round 1 played, every bye team set",
    ],
)
def test_no_place_known_until_every_bye_team_is_set(
    first_round, second_round, expected
):
    # Round 1 is one game, A against B; C, D and E have a bye into round 2's
    # two games; F is out. Until the file names all five, a team not named
    # yet ranks with F, below B, so neither F nor B is known.
    unplayed_first = [] if first_round else [("A", "B")]
    lge = build_league(
        SIX,
        playoffs=[first_round],
        unplayed=[unplayed_first, second_round, [(None, None)]],
    )
    assert _places(Standings(lge).known_rankings()) == expected
