"""Tests for athc.standings.race: marks and chances, exact or estimated, on
small leagues built in code and real files."""

from __future__ import annotations

import math
import random
from fractions import Fraction

import pytest

from athc.fbpro98_lge import LgeFile, Team
from athc.fbpro98_standings import Bracket, NoBracket, PlayoffRace, bracket_of
from athc.standings.elo import home_chance, ratings
from athc.standings.race import (
    EXACT_GAMES,
    SIMULATIONS,
    Mark,
    Picture,
    TeamOutlook,
    bounds_of,
    chance_text,
    mark_of,
    picture_of,
)
from tests.unit.fbpro98_standings.leagues import (
    Pairing,
    Played,
    Scheduled,
    build_league,
    real_lge,
    real_touchdowns,
    win,
)

# One division a conference: A, B in the first, C, D in the second.
ONE_ONE = [[["A", "B"]], [["C", "D"]]]
# A bracket of two teams, one a conference: the final alone.
FINAL: list[list[Pairing]] = [[(None, None)]]


def _picture(lge: LgeFile, **kwargs) -> Picture:
    picture = picture_of(lge, **kwargs)
    assert not isinstance(picture, NoBracket)
    return picture


def _outlooks(picture: Picture) -> dict[str, TeamOutlook]:
    return {
        outlook.team.name: outlook
        for conference in picture.conferences
        for outlook in conference.outlooks
    }


def _a_v_b(games: int) -> LgeFile:
    # A and B play each other `games` times; C and D have no game left.
    return build_league(ONE_ONE, unplayed=FINAL, left=[[("A", "B")]] * games)


def _names(games) -> list[tuple[str, str]]:
    return [(game.home.name, game.away.name) for game in games]


# --- exact or estimate ---


def test_exact_at_twelve_relevant_games():
    first = _picture(_a_v_b(EXACT_GAMES)).conferences[0]
    assert first.exact
    assert len(first.games) == 12
    assert first.results is not None
    assert {len(results) for results in first.results.values()} == {4096}


def test_estimate_at_thirteen():
    first = _picture(_a_v_b(EXACT_GAMES + 1)).conferences[0]
    assert not first.exact
    assert len(first.games) == 13
    assert first.results is None


def test_other_conference_games_are_not_relevant_when_every_team_has_a_game_left():
    lge = build_league(ONE_ONE, unplayed=FINAL, left=[[("A", "B"), ("C", "D")]])
    first, second = _picture(lge).conferences
    assert _names(first.games) == [("A", "B")]
    assert _names(second.games) == [("C", "D")]


def test_every_game_is_relevant_when_a_team_has_none_left():
    # B has no game left, so its place can hang on any game.
    lge = build_league(ONE_ONE, unplayed=FINAL, left=[[("A", "C")], [("C", "D")]])
    first, second = _picture(lge).conferences
    assert _names(first.games) == [("A", "C"), ("C", "D")]
    assert first.weeks == (1, 2)
    assert _names(second.games) == [("A", "C"), ("C", "D")]


def _chance(lge: LgeFile, home: str, away: str) -> Fraction:
    # The home team's Elo chance, from the ratings after the played games.
    rating = {team.name: value for team, value in _ratings(lge)}
    return Fraction(home_chance(rating[home], rating[away]))


def _ratings(lge: LgeFile) -> list[tuple[Team, float]]:
    found = ratings(lge)
    return [(team, found[id(team)]) for team in lge.teams]


def test_exact_chance_by_hand():
    # One place a conference. B is 1-0; games left: A v E, A v F, B v F.
    # B wins: A ties B at 2-0 when it wins both, a points tie-breaker, so
    # 1/2. B loses: A 2-0 wins it, A 1-1 ties B (1/2). A 0-2 is out. Each
    # result weighs its games' Elo chances: B beat E, so A is favored over E
    # and B over F; A v F is even.
    shape = [[["A", "B"]], [["E", "F"]]]
    left: list[list[Scheduled]] = [[("A", "E")], [("A", "F"), ("B", "F")]]
    lge = build_league(shape, [win("B", "E")], unplayed=FINAL, left=left)
    a_e, a_f, b_f = (
        _chance(lge, *pair) for pair in (("A", "E"), ("A", "F"), ("B", "F"))
    )
    half = Fraction(1, 2)
    assert a_f == half
    assert a_e > half
    assert b_f > half
    b_wins = a_e * a_f * half
    b_loses = a_e * a_f + a_e * (1 - a_f) * half + (1 - a_e) * a_f * half
    expected = b_f * b_wins + (1 - b_f) * b_loses
    outlooks = _outlooks(_picture(lge))
    assert outlooks["A"].chance == expected
    assert outlooks["A"].chance + outlooks["B"].chance == 1
    assert outlooks["A"].mark is None


def test_exact_chance_weights_results():
    # A beat C, so A is favored at home over B. A v B alone is left: the
    # winner takes the conference's one place, so A's chance is A's Elo
    # chance to win it.
    lge = build_league(ONE_ONE, [win("A", "C")], unplayed=FINAL, left=[[("A", "B")]])
    outlooks = _outlooks(_picture(lge))
    favored = _chance(lge, "A", "B")
    assert favored > Fraction(1, 2)
    assert outlooks["A"].chance == favored
    assert outlooks["B"].chance == 1 - favored


def test_clinched_chance_stays_exactly_one():
    # A is 3-0 and B 0-3 with two games left: whatever happens, A is in.
    lge = build_league(
        ONE_ONE,
        [win("A", "C")] * 3 + [win("D", "B")] * 3,
        unplayed=FINAL,
        left=[[("A", "B")], [("B", "A")]],
    )
    outlooks = _outlooks(_picture(lge))
    assert outlooks["A"].chance == 1
    assert outlooks["B"].chance == 0


def test_estimate_is_repeatable():
    lge = _a_v_b(EXACT_GAMES + 1)
    assert _picture(lge) == _picture(lge)


def test_estimate_uses_10000_seasons():
    # 13 games between equal teams: never level, so each season gives A the
    # place or not.
    chance = _outlooks(_picture(_a_v_b(EXACT_GAMES + 1)))["A"].chance
    assert (chance * SIMULATIONS).denominator == 1
    assert abs(chance - Fraction(1, 2)) < Fraction(2, 100)


def test_estimate_draws_with_the_chances():
    # A beat C, so A is favored in each of its 13 home games against B. A
    # (then 1-0) takes the place with 7 wins or more: a binomial sum.
    games = EXACT_GAMES + 1
    lge = build_league(
        ONE_ONE, [win("A", "C")], unplayed=FINAL, left=[[("A", "B")]] * games
    )
    favored = float(_chance(lge, "A", "B"))
    exact = sum(
        math.comb(games, wins) * favored**wins * (1 - favored) ** (games - wins)
        for wins in range(7, games + 1)
    )
    chance = _outlooks(_picture(lge))["A"].chance
    assert exact > 0.55
    assert abs(float(chance) - exact) < 0.02
    assert _picture(lge) == _picture(lge)


def test_estimate_marks_come_from_the_bounds():
    # A is 14-0 and B 0-14 with 13 left: A has the division, B is out.
    lge = build_league(
        ONE_ONE,
        [win("A", "C")] * 14 + [win("D", "B")] * 14,
        unplayed=FINAL,
        left=[[("A", "B")]] * (EXACT_GAMES + 1),
    )
    outlooks = _outlooks(_picture(lge))
    assert outlooks["A"].mark == "z"
    assert outlooks["A"].chance == 1
    assert outlooks["B"].mark == "e"
    assert outlooks["B"].chance == 0
    assert not outlooks["A"].clinched_bye


# --- the bounds ---


def _random_league(rng: random.Random) -> tuple[LgeFile, Bracket]:
    # Two conferences of two divisions of 2 or 3 teams; up to 12 games
    # played, some tied; 1 to 8 left; 2 places a conference up to its size.
    names = iter(f"T{number}" for number in range(12))
    shape = [
        [[next(names) for _ in range(rng.randint(2, 3))] for _ in range(2)]
        for _ in range(2)
    ]
    teams = [
        name for conference in shape for division in conference for name in division
    ]
    played: list[Played] = []
    for _ in range(rng.randint(0, 12)):
        home, away = rng.sample(teams, 2)
        played.append((home, rng.choice((10, 20, 30)), away, rng.choice((10, 20))))
    left: list[list[Scheduled]] = []
    for _ in range(rng.randint(1, 8)):
        home, away = rng.sample(teams, 2)
        left.append([(home, away)])
    smallest = min(sum(map(len, conference)) for conference in shape)
    bracket = Bracket(places=rng.randint(2, smallest), byes=0)
    return build_league(shape, played, unplayed=FINAL, left=left), bracket


def test_bounds_never_claim_more_than_the_exact_answer():
    rng = random.Random(0)
    claims = 0
    for _ in range(200):
        lge, bracket = _random_league(rng)
        race = PlayoffRace(lge, bracket, seed=0)
        seasons = [
            race.chances(
                [
                    game.home if result >> index & 1 else game.away
                    for index, game in enumerate(race.games)
                ]
            )
            for result in range(1 << len(race.games))
        ]
        for team, bound in bounds_of(lge, bracket).items():
            berths = {season[team].berth for season in seasons}
            divisions = {season[team].division for season in seasons}
            if bound.berth_clinched:
                assert berths == {1}
            if bound.berth_out:
                assert berths == {0}
            if bound.division_clinched:
                assert divisions == {1}
            if bound.division_out:
                assert divisions == {0}
            claims += sum(
                (
                    bound.berth_clinched,
                    bound.berth_out,
                    bound.division_clinched,
                    bound.division_out,
                )
            )
    assert claims > 100


# --- marks and chance text ---


@pytest.mark.parametrize(
    ("flags", "mark"),
    [
        ((True, True, True, False, False), "*"),
        ((True, False, True, False, False), "z"),
        ((False, False, True, True, False), "y"),
        ((False, False, True, False, False), "x"),
        ((False, True, True, False, False), "x"),
        ((False, False, False, True, True), "e"),
        ((False, False, False, True, False), None),
        ((False, False, False, False, False), None),
    ],
)
def test_marks_precedence(flags: tuple[bool, ...], mark: Mark | None):
    division, bye, berth, division_out, eliminated = flags
    assert (
        mark_of(
            clinched_division=division,
            clinched_bye=bye,
            clinched_berth=berth,
            division_out=division_out,
            eliminated=eliminated,
        )
        == mark
    )


def _outlook(
    chance: Fraction, *, berth: bool = False, out: bool = False
) -> TeamOutlook:
    team = build_league(ONE_ONE).teams[0]
    return TeamOutlook(
        team=team,
        chance=chance,
        mark=None,
        clinched_division=False,
        clinched_berth=berth,
        clinched_bye=False,
        eliminated=out,
    )


@pytest.mark.parametrize(
    ("chance", "berth", "out", "text"),
    [
        (Fraction(1), True, False, "100%"),
        (Fraction(0), False, True, "0%"),
        (Fraction(1), False, False, ">99%"),
        (Fraction(199, 200), False, False, ">99%"),
        (Fraction(1989, 2000), False, False, "99%"),
        (Fraction(1, 200), False, False, "1%"),
        (Fraction(499, 100000), False, False, "<1%"),
        (Fraction(0), False, False, "<1%"),
        (Fraction(37, 100), False, False, "37%"),
    ],
)
def test_chance_text(chance: Fraction, berth: bool, out: bool, text: str):
    assert chance_text(_outlook(chance, berth=berth, out=out)) == text


# --- after the regular season ---


def _team(lge: LgeFile, name: str) -> Team:
    (team,) = (team for team in lge.teams if team.name == name)
    return team


def test_regular_season_over_uses_the_files_field():
    lge = real_lge("PNFL-after-super-bowl.lge")
    picture = _picture(lge, touchdowns=real_touchdowns("PNFL-after-super-bowl.dat"))
    assert picture.regular_season_over
    named = {id(team) for game in lge.playoffs[0] for team in (game.home, game.away)}
    outlooks = [outlook for race in picture.conferences for outlook in race.outlooks]
    assert len(outlooks) == 18
    assert {id(outlook.team) for outlook in outlooks if outlook.clinched_berth} == named
    for outlook in outlooks:
        assert outlook.chance in (0, 1)
        assert outlook.clinched_berth or outlook.eliminated
        assert (outlook.mark == "e") == (id(outlook.team) not in named)
    assert all(race.results is None for race in picture.conferences)


def test_files_field_overrides_the_standings():
    # A and C won their divisions, but the file's final names B and D: the
    # game picked them, so they are in, as wild cards, and A and C are out.
    lge = build_league(ONE_ONE, [win("A", "B"), win("C", "D")], unplayed=[[("B", "D")]])
    outlooks = _outlooks(_picture(lge))
    assert {name: outlook.mark for name, outlook in outlooks.items()} == {
        "A": "e",
        "B": "y",
        "C": "e",
        "D": "y",
    }
    assert outlooks["A"].eliminated
    assert outlooks["B"].clinched_berth
    assert not outlooks["B"].clinched_division


def test_regular_season_over_before_the_field_is_named():
    # The final's teams not set yet: the standings decide.
    lge = build_league(ONE_ONE, [win("A", "B"), win("C", "D")], unplayed=FINAL)
    outlooks = _outlooks(_picture(lge))
    assert outlooks["A"].mark == "z"
    assert outlooks["B"].mark == "e"
    assert outlooks["A"].chance == 1


def test_bye_teams_marked_star():
    # Six places a conference, the first two with a bye (rounds of 4, 4, 2
    # and 1), and six teams a conference: every team is in. The regular
    # season is over. A (by 20) and C (by 10) are 2-0, the best division
    # winners: a bye each, `*`. E, 1-0, wins its division: `z`. B, D and F
    # are wild cards with no chance at their divisions: `y`.
    shape = [[["A", "B"], ["C", "D"], ["E", "F"]], [["G", "H"], ["I", "J"], ["K", "L"]]]
    byes: list[list[Pairing]] = [
        [(None, None)] * 4,
        [(None, None)] * 4,
        [(None, None)] * 2,
        [(None, None)],
    ]
    played = [
        win("A", "B", by=20),
        win("A", "B", by=20),
        win("C", "D"),
        win("C", "D"),
        win("E", "F"),
    ]
    outlooks = _outlooks(_picture(build_league(shape, played, unplayed=byes)))
    marks = {name: outlooks[name].mark for name in "ABCDEF"}
    assert marks == {"A": "*", "B": "y", "C": "*", "D": "y", "E": "z", "F": "y"}


def test_berth_clinched_with_the_division_open_marked_x():
    # Four places a conference, four teams a conference: every team is in.
    # A and B play each other once more, so either can still win the
    # division: both have clinched a berth, not the division, `x`.
    shape = [[["A", "B"], ["C", "D"]], [["E", "F"], ["G", "H"]]]
    eight: list[list[Pairing]] = [
        [(None, None)] * 4,
        [(None, None)] * 2,
        [(None, None)],
    ]
    lge = build_league(shape, unplayed=eight, left=[[("A", "B")]])
    outlooks = _outlooks(_picture(lge))
    assert outlooks["A"].mark == "x"
    assert outlooks["B"].mark == "x"
    assert outlooks["A"].clinched_berth
    assert not outlooks["A"].clinched_division


def test_no_bracket_is_passed_on():
    lge = build_league(ONE_ONE)
    assert picture_of(lge) == bracket_of(lge)


@pytest.mark.parametrize("filename", ["PNFL-after-round1.lge", "PNFL-after-round2.lge"])
def test_mid_playoffs_uses_the_files_field(filename: str):
    lge = real_lge(filename)
    picture = _picture(lge)
    assert picture.regular_season_over
    named = {id(team) for game in lge.playoffs[0] for team in (game.home, game.away)}
    outlooks = [outlook for race in picture.conferences for outlook in race.outlooks]
    assert {id(outlook.team) for outlook in outlooks if outlook.clinched_berth} == named
    assert all(outlook.chance in (0, 1) for outlook in outlooks)
    assert all(race.results is None for race in picture.conferences)
