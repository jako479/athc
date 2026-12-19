"""Tests for athc.fpi.projections: the projected records and the shares of
the seasons drawn, on small leagues built in code."""

from __future__ import annotations

from fractions import Fraction

import pytest

from athc.fbpro98_lge import LgeFile
from athc.fbpro98_standings import (
    StandingsError,
    TeamTouchdownRecord,
    playoff_rounds,
)
from athc.fpi.projections import (
    NO_BRACKET,
    SIMULATIONS,
    Projection,
    Projections,
    projections_of,
    round_names,
)
from athc.standings.elo import home_chance, ratings
from tests.unit.fbpro98_standings.leagues import (
    Pairing,
    Played,
    Scheduled,
    Shape,
    build_league,
    real_lge,
    win,
)

# One division a conference: A, B in the first, C, D in the second.
ONE_ONE = [[["A", "B"]], [["C", "D"]]]
# Conference 1: divisions A, B and C, D. Conference 2: E, F and G, H.
TWO = [[["A", "B"], ["C", "D"]], [["E", "F"], ["G", "H"]]]
# Three divisions a conference, six teams each.
TWELVE = [[["A", "B"], ["C", "D"], ["E", "F"]], [["G", "H"], ["I", "J"], ["K", "L"]]]
OPEN: Pairing = (None, None)
# One place a conference: the final alone.
FINAL: list[list[Pairing]] = [[OPEN]]
# Two places a conference, no byes.
FOUR: list[list[Pairing]] = [[OPEN] * 2, [OPEN]]
# Four places a conference.
EIGHT: list[list[Pairing]] = [[OPEN] * 4, [OPEN] * 2, [OPEN]]
# Six places a conference, the first two with a bye.
BYES: list[list[Pairing]] = [[OPEN] * 4, [OPEN] * 4, [OPEN] * 2, [OPEN]]
# Each division's first team beat its second twice.
WINNERS: list[Played] = [
    win(first, second) for first, second in ("AB", "CD", "EF", "GH") for _ in range(2)
]
ONE = Fraction(1)
ZERO = Fraction(0)


@pytest.fixture
def few_seasons(monkeypatch: pytest.MonkeyPatch) -> None:
    """200 seasons, for tests that read no share between 0 and 1."""
    monkeypatch.setattr("athc.fpi.projections.SIMULATIONS", 200)


def _rows(projections: Projections) -> dict[str, Projection]:
    return {row.team.name: row for row in projections.rows}


def _of(lge: LgeFile, **kwargs) -> dict[str, Projection]:
    found = projections_of(lge, **kwargs)
    assert found.no_bracket is None
    assert [row.team for row in found.rows] == lge.teams
    return _rows(found)


# --- the columns ---


@pytest.mark.parametrize(
    ("rounds", "conferences", "names"),
    [
        (1, 2, ()),
        (2, 2, ("SB",)),
        (3, 2, ("CONF", "SB")),
        (4, 2, ("DIV", "CONF", "SB")),
        (5, 2, ("RD 2", "DIV", "CONF", "SB")),
        (6, 2, ("RD 2", "RD 3", "DIV", "CONF", "SB")),
        (1, 1, ()),
        (2, 1, ("SB",)),
        (3, 1, ("RD 2", "SB")),
    ],
)
def test_round_names(rounds: int, conferences: int, names: tuple[str, ...]):
    assert round_names(rounds, conferences) == names


def test_round_names_follow_the_file():
    assert projections_of(build_league(TWO, unplayed=EIGHT)).round_names == (
        "CONF",
        "SB",
    )
    assert projections_of(build_league(TWELVE, unplayed=BYES)).round_names == (
        "DIV",
        "CONF",
        "SB",
    )
    assert projections_of(build_league(ONE_ONE, unplayed=FINAL)).round_names == ()


# --- the projected record ---


def test_projected_record_is_exact(few_seasons: None):
    # A and B tied, so they are still level: one game left, half a win each.
    # The tie is in neither number.
    lge = build_league(ONE_ONE, [("A", 7, "B", 7)], unplayed=FINAL, left=[[("A", "B")]])
    rows = _of(lge)
    assert (rows["A"].wins, rows["A"].losses) == (0.5, 0.5)
    assert (rows["B"].wins, rows["B"].losses) == (0.5, 0.5)
    assert (rows["C"].wins, rows["C"].losses) == (0, 0)


def test_projected_record_adds_each_game_lefts_chance(few_seasons: None):
    # A beat C, so A is favored in both games left against B.
    left: list[list[Scheduled]] = [[("A", "B")], [("B", "A")]]
    lge = build_league(ONE_ONE, [win("A", "C")], unplayed=FINAL, left=left)
    rating = {team.name: ratings(lge)[id(team)] for team in lge.teams}
    chance = home_chance(rating["A"], rating["B"])
    assert chance > 0.52
    rows = _of(lge)
    assert rows["A"].wins == pytest.approx(1 + 2 * chance)
    assert rows["A"].losses == pytest.approx(2 * (1 - chance))
    assert rows["B"].wins == pytest.approx(2 * (1 - chance))
    assert rows["B"].losses == pytest.approx(2 * chance)
    assert (rows["C"].wins, rows["C"].losses) == (0, 1)


# --- the seasons drawn ---

WEEKS: list[list[Scheduled]] = [
    [("A", "E"), ("B", "F"), ("C", "G"), ("D", "H")],
    [("A", "B"), ("C", "D"), ("E", "F"), ("G", "H")],
]


def test_before_week_one(few_seasons: None):
    # No game played: every game is even, and nothing divides by zero.
    rows = _of(build_league(TWO, unplayed=FOUR, left=WEEKS))
    for row in rows.values():
        assert (row.wins, row.losses) == (1, 1)
        assert len(row.rounds) == 1
    # Two places a conference, four divisions, two finalists, one champion.
    assert sum(row.playoff or ZERO for row in rows.values()) == 4
    assert sum(row.division or ZERO for row in rows.values()) == 4
    assert sum(row.rounds[0] for row in rows.values()) == 2
    assert sum(row.champion or ZERO for row in rows.values()) == 1


@pytest.mark.parametrize("rounds", [FOUR, EIGHT], ids=["two places", "four places"])
def test_columns_never_rise(few_seasons: None, rounds: list[list[Pairing]]):
    rows = _of(build_league(TWO, unplayed=rounds, left=WEEKS))
    for row in rows.values():
        assert row.playoff is not None and row.champion is not None
        shares = [row.playoff, *row.rounds, row.champion]
        assert shares == sorted(shares, reverse=True)
        assert row.division is not None and row.division <= row.playoff


def test_shares_are_of_the_seasons_drawn(few_seasons: None):
    rows = _of(build_league(TWO, unplayed=FOUR, left=WEEKS))
    for row in rows.values():
        for share in (row.playoff, row.division, *row.rounds, row.champion):
            assert share is not None
            assert (share * 200).denominator == 1


def test_clinched_and_out(few_seasons: None):
    # B cannot catch A whatever its game left does.
    rows = _of(build_league(TWO, WINNERS, unplayed=FOUR, left=[[("B", "F")]]))
    for name in "ACEG":
        assert (rows[name].playoff, rows[name].division) == (ONE, ONE)
    for name in "BDFH":
        assert (rows[name].playoff, rows[name].division) == (ZERO, ZERO)
        assert (rows[name].rounds, rows[name].champion) == ((ZERO,), ZERO)


def test_regular_season_games_are_drawn_with_their_chance(
    monkeypatch: pytest.MonkeyPatch,
):
    # One place a conference. A beat C and is favored over B in the game
    # left: A takes the place when it wins, B (then 1-0 to A's 1-1) when it
    # does not.
    monkeypatch.setattr("athc.fpi.projections.SIMULATIONS", 2000)
    lge = build_league(ONE_ONE, [win("A", "C")], unplayed=FINAL, left=[[("A", "B")]])
    rating = {team.name: ratings(lge)[id(team)] for team in lge.teams}
    chance = home_chance(rating["A"], rating["B"])
    rows = _of(lge)
    assert rows["A"].playoff is not None and rows["B"].playoff is not None
    assert abs(float(rows["A"].playoff) - chance) < 0.04
    assert rows["A"].playoff + rows["B"].playoff == 1
    assert rows["A"].division == rows["A"].playoff


def test_draws_10000_seasons():
    # The regular season is over and the final is even: A and C each won
    # their one game by 10.
    assert SIMULATIONS == 10_000
    lge = build_league(ONE_ONE, [win("A", "B"), win("C", "D")], unplayed=FINAL)
    rows = _of(lge)
    champion = rows["A"].champion
    assert champion is not None
    assert (champion * 10_000).denominator == 1
    assert abs(champion - Fraction(1, 2)) < Fraction(2, 100)
    assert rows["C"].champion == 1 - champion


def test_playoff_games_are_won_by_elo_chance():
    # A won by 30 and C by 1: A is the favorite in the final.
    lge = build_league(
        ONE_ONE, [win("A", "B", by=30), win("C", "D", by=1)], unplayed=FINAL
    )
    rating = {team.name: ratings(lge)[id(team)] for team in lge.teams}
    chance = home_chance(rating["A"], rating["C"])
    assert chance > 0.52
    champion = _of(lge)["A"].champion
    assert champion is not None
    assert abs(float(champion) - chance) < 0.02


def test_same_seed_same_shares(few_seasons: None):
    lge = build_league(TWO, unplayed=FOUR, left=WEEKS)
    assert projections_of(lge, seed=0) == projections_of(lge, seed=0)
    assert projections_of(lge) == projections_of(lge, seed=0)
    assert projections_of(lge, seed=0) != projections_of(lge, seed=1)


# --- the field after the regular season ---


def test_the_standings_field_before_the_file_names_one(few_seasons: None):
    rows = _of(build_league(ONE_ONE, [win("A", "B"), win("C", "D")], unplayed=FINAL))
    assert [rows[name].playoff for name in "ABCD"] == [ONE, ZERO, ONE, ZERO]
    assert [rows[name].division for name in "ABCD"] == [ONE, ZERO, ONE, ZERO]


def test_named_field_overrides_the_standings(few_seasons: None):
    # A and C won their divisions, but the file's final names B and D: the
    # game picked them, so they are in, as wild cards, and A and C are out.
    lge = build_league(ONE_ONE, [win("A", "B"), win("C", "D")], unplayed=[[("B", "D")]])
    rows = _of(lge)
    assert [rows[name].playoff for name in "ABCD"] == [ZERO, ONE, ZERO, ONE]
    assert {row.division for row in rows.values()} == {ZERO}
    assert rows["A"].champion == 0
    assert rows["B"].champion is not None and rows["D"].champion is not None
    assert rows["B"].champion + rows["D"].champion == 1


def test_a_named_field_of_one_conference_is_still_the_field(few_seasons: None):
    # The final names two teams of one conference, as the PCFL's did: the
    # game picked them, so they are the field and play the final.
    lge = build_league(ONE_ONE, [win("A", "B"), win("C", "D")], unplayed=[[("A", "B")]])
    rows = _of(lge)
    assert [rows[name].playoff for name in "ABCD"] == [ONE, ONE, ZERO, ZERO]
    assert [rows[name].division for name in "ABCD"] == [ONE, ZERO, ZERO, ZERO]
    assert rows["A"].champion is not None and rows["B"].champion is not None
    assert rows["A"].champion + rows["B"].champion == 1
    assert rows["C"].champion == 0


# --- the bracket ---

# The regular season is over; round 1 is A v C and E v G.
ROUND_ONE: list[Played] = [win("A", "C"), win("E", "G")]


def test_played_playoff_games_are_kept(few_seasons: None):
    # Round 1 played: A and E are in the final, which is drawn.
    lge = build_league(TWO, WINNERS, [ROUND_ONE], unplayed=[[], [("A", "E")]])
    rows = _of(lge)
    for name in "ACEG":
        assert rows[name].playoff == 1
    assert [rows[name].rounds for name in "ACEG"] == [(ONE,), (ZERO,), (ONE,), (ZERO,)]
    assert rows["C"].champion == 0
    assert rows["A"].champion is not None and rows["E"].champion is not None
    assert 0 < rows["A"].champion < 1
    assert rows["A"].champion + rows["E"].champion == 1


def test_a_named_game_not_played_is_drawn(few_seasons: None):
    # Round 1 named, not played: each team reaches the final in some seasons.
    lge = build_league(TWO, WINNERS, unplayed=[[("A", "C"), ("E", "G")], [OPEN]])
    rows = _of(lge)
    for name in "ACEG":
        assert rows[name].playoff == 1
        assert 0 < rows[name].rounds[0] < 1
    assert rows["A"].rounds[0] + rows["C"].rounds[0] == 1
    assert rows["E"].rounds[0] + rows["G"].rounds[0] == 1


def test_after_the_final(few_seasons: None):
    lge = build_league(TWO, WINNERS, [ROUND_ONE, [win("A", "E")]])
    rows = _of(lge)
    champion = rows["A"]
    assert (champion.playoff, champion.division) == (ONE, ONE)
    assert (champion.rounds, champion.champion) == ((ONE,), ONE)
    runner_up = rows["E"]
    assert (runner_up.playoff, runner_up.rounds[-1], runner_up.champion) == (
        ONE,
        ONE,
        ZERO,
    )
    assert [rows[name].champion for name in "BCDEFGH"] == [ZERO] * 7
    assert [rows[name].rounds for name in "CG"] == [(ZERO,), (ZERO,)]


def test_round_partly_named_is_paired_from_the_seeds(few_seasons: None):
    # Round 1 half played, and the final names A alone: round 1 is the
    # file's, the final is A against the other conference's champion.
    lge = build_league(
        TWO,
        WINNERS,
        [ROUND_ONE[:1]],
        unplayed=[[("E", "G")], [("A", None)]],
    )
    rows = _of(lge)
    assert rows["A"].rounds == (ONE,)
    assert rows["C"].rounds == (ZERO,)
    assert rows["E"].rounds[0] + rows["G"].rounds[0] == 1
    assert sum(row.champion or ZERO for row in rows.values()) == 1
    assert rows["A"].champion is not None and 0 < rows["A"].champion < 1


@pytest.mark.parametrize(
    "round_one",
    [[("A", "C"), ("A", "C")], [("A", "C"), ("E", "E")]],
    ids=["a team in two games", "a team against itself"],
)
def test_a_round_the_teams_left_cannot_play_is_paired_from_the_seeds(
    few_seasons: None, round_one: list[Pairing]
):
    # Paired from the seeds, round 1 is A v C and E v G: one of each goes on.
    rows = _of(build_league(TWO, WINNERS, unplayed=[round_one, [OPEN]]))
    assert [rows[name].playoff for name in "ACEG"] == [ONE] * 4
    assert rows["A"].rounds[0] + rows["C"].rounds[0] == 1
    assert rows["E"].rounds[0] + rows["G"].rounds[0] == 1
    assert sum(row.champion or ZERO for row in rows.values()) == 1


def test_a_final_naming_a_team_that_is_out_is_paired_from_the_teams_left(
    few_seasons: None,
):
    # Round 1 is the file's; its final names B, which is not in the field.
    rounds: list[list[Pairing]] = [[("A", "C"), ("E", "G")], [("B", "E")]]
    rows = _of(build_league(TWO, WINNERS, unplayed=rounds))
    assert rows["B"].playoff == 0
    assert rows["B"].champion == 0
    assert sum(row.rounds[0] for row in rows.values()) == 2
    assert sum(row.champion or ZERO for row in rows.values()) == 1


def test_a_round_across_the_conferences_is_the_files(few_seasons: None):
    # The file's round 1 pairs the conferences against each other, as the
    # PCFL's did: it is played as the file has it.
    rounds: list[list[Pairing]] = [[("A", "E"), ("C", "G")], [OPEN]]
    rows = _of(build_league(TWO, WINNERS, unplayed=rounds))
    assert [rows[name].playoff for name in "ACEG"] == [ONE] * 4
    assert rows["A"].rounds[0] + rows["E"].rounds[0] == 1
    assert rows["C"].rounds[0] + rows["G"].rounds[0] == 1
    assert sum(row.champion or ZERO for row in rows.values()) == 1


def test_a_field_not_split_between_the_conferences_is_paired_across_the_league(
    few_seasons: None,
):
    # Round 1, named, pairs the conferences against each other, so the four
    # teams left for round 2 can be three of one conference and one of the
    # other: round 2, not named yet, is then paired across the league.
    round_one: list[Pairing] = [("A", "E"), ("B", "F"), ("C", "G"), ("D", "H")]
    rows = _of(build_league(TWO, WINNERS, unplayed=[round_one, *EIGHT[1:]]))
    assert {row.playoff for row in rows.values()} == {ONE}
    for home, away in round_one:
        assert home is not None and away is not None
        assert rows[home].rounds[0] + rows[away].rounds[0] == 1
    assert sum(row.rounds[1] for row in rows.values()) == 2
    assert sum(row.champion or ZERO for row in rows.values()) == 1


@pytest.mark.parametrize(
    ("filename", "champion"),
    [
        ("PNFL-after-round1.lge", None),
        ("PNFL-after-round2.lge", None),
        ("PNFL-after-super-bowl.lge", "Miami"),
        # Its field is three teams of one conference and five of the other.
        ("PCFL-after-super-bowl.lge", "Texas"),
    ],
)
def test_real_playoff_games_are_kept(
    few_seasons: None, filename: str, champion: str | None
):
    # Each played game's two teams were still in when it was played; its
    # winner is still in at the next round in every season drawn, its loser
    # in none.
    lge = real_lge(filename)
    found = projections_of(lge)
    assert found.no_bracket is None
    rows = {id(row.team): row for row in found.rows}
    rounds = playoff_rounds(lge)
    for number, (played, _) in enumerate(rounds):
        for game in played:
            home_won = game.home_score > game.away_score
            winner = rows[id(game.home if home_won else game.away)]
            loser = rows[id(game.away if home_won else game.home)]
            here = [
                row.playoff if number == 0 else row.rounds[number - 1]
                for row in (winner, loser)
            ]
            after = [
                row.champion if number == len(rounds) - 1 else row.rounds[number]
                for row in (winner, loser)
            ]
            assert (here, after) == ([ONE, ONE], [ONE, ZERO])
    champions = [row.team.name for row in found.rows if row.champion == 1]
    assert champions == ([] if champion is None else [champion])
    assert sum(row.champion or ZERO for row in found.rows) == 1


def test_byes_skip_the_first_round(few_seasons: None):
    # Six places a conference, the first two with a bye; the regular season
    # is over. Seeds: A and C (2-0, A by more), E (1-0), then F, D and B by
    # division net points. Round 1 is the worst four, best against worst: E
    # v B and F v D.
    played = [
        win("A", "B", by=20),
        win("A", "B", by=20),
        win("C", "D"),
        win("C", "D"),
        win("E", "F"),
    ]
    found = projections_of(build_league(TWELVE, played, unplayed=BYES))
    assert found.round_names == ("DIV", "CONF", "SB")
    rows = _rows(found)
    for name in "ABCDEF":
        assert rows[name].playoff == 1
    for name in "AC":
        assert rows[name].rounds[0] == rows[name].playoff
    for name in "EBFD":
        assert 0 < rows[name].rounds[0] < 1
    assert rows["E"].rounds[0] + rows["B"].rounds[0] == 1
    assert rows["F"].rounds[0] + rows["D"].rounds[0] == 1
    for column in range(3):
        assert sum(row.rounds[column] for row in rows.values()) == (8, 4, 2)[column]
    assert sum(row.champion or ZERO for row in rows.values()) == 1


def test_bye_round_partly_named_is_paired_from_the_seeds(few_seasons: None):
    # Round 2 names its bye teams before round 1 is played.
    rounds: list[list[Pairing]] = [
        [OPEN] * 4,
        [("A", None), ("C", None), OPEN, OPEN],
        [OPEN] * 2,
        [OPEN],
    ]
    rows = _of(build_league(TWELVE, unplayed=rounds))
    assert sum(row.rounds[0] for row in rows.values()) == 8
    assert sum(row.champion or ZERO for row in rows.values()) == 1


# --- no bracket ---


@pytest.mark.parametrize(
    ("shape", "rounds", "reason"),
    [
        (TWO, [], "The league file has no playoff games."),
        # Round 2 needs four teams a conference; three are left.
        (TWELVE, [[OPEN] * 4, [OPEN] * 4, [OPEN]], NO_BRACKET),
        # Round 2 leaves a champion in each conference, and no final.
        (TWO, [[OPEN] * 2, [OPEN] * 2], NO_BRACKET),
        # Round 2's three games do not split between two conferences.
        (TWELVE, [[OPEN] * 4, [OPEN] * 3, [OPEN] * 3, [OPEN]], NO_BRACKET),
        # Three places a conference, two teams: one place past the teams.
        (ONE_ONE, [[OPEN] * 2, [OPEN] * 2, [OPEN]], NO_BRACKET),
        # Three conferences leave three champions.
        ([[["A", "B"]], [["C", "D"]], [["E", "F"]]], [[OPEN] * 3], NO_BRACKET),
    ],
    ids=[
        "no playoffs",
        "too few left",
        "two champions",
        "odd round",
        "too few teams",
        "three conferences",
    ],
)
def test_no_bracket(shape: Shape, rounds: list[list[Pairing]], reason: str):
    names = [
        name for conference in shape for division in conference for name in division
    ]
    left: list[list[Scheduled]] = [[(names[0], names[1])]]
    found = projections_of(build_league(shape, unplayed=rounds, left=left))
    assert found.no_bracket == reason
    assert found.round_names == ()
    assert [row.team.name for row in found.rows] == names
    for row in found.rows:
        assert (row.playoff, row.division, row.champion) == (None, None, None)
        assert row.rounds == ()
    assert [(row.wins, row.losses) for row in found.rows[:3]] == [
        (0.5, 0.5),
        (0.5, 0.5),
        (0, 0),
    ]


def test_as_many_teams_as_places_form_a_bracket(few_seasons: None):
    # Two places a conference, two teams: one place more is no bracket (the
    # "too few teams" case above).
    rows = _of(build_league(ONE_ONE, unplayed=FOUR))
    assert {row.playoff for row in rows.values()} == {ONE}
    assert sum(row.champion or ZERO for row in rows.values()) == 1


def test_no_bracket_reason():
    assert NO_BRACKET == "The playoff rounds do not form a bracket."


def test_one_conference_bracket(few_seasons: None):
    # One conference, two places: its one round is the final.
    shape = [[["A", "B"], ["C", "D"]]]
    lge = build_league(shape, [win("A", "B"), win("C", "D")], unplayed=FINAL)
    found = projections_of(lge)
    assert found.no_bracket is None
    assert found.round_names == ()
    rows = _rows(found)
    assert [rows[name].playoff for name in "ABCD"] == [ONE, ZERO, ONE, ZERO]
    assert rows["A"].champion is not None and rows["C"].champion is not None
    assert rows["A"].champion + rows["C"].champion == 1


# --- the touchdown records ---


@pytest.mark.parametrize("rounds", [FINAL, []], ids=["bracket", "no bracket"])
def test_ill_fitting_touchdowns_raise(rounds: list[list[Pairing]]):
    lge = build_league(ONE_ONE, unplayed=rounds)
    with pytest.raises(StandingsError):
        projections_of(lge, touchdowns=[TeamTouchdownRecord(5, 1, 0)])


def test_touchdowns_break_a_tie(few_seasons: None):
    # A and B split their games by the same score: level through every step
    # but net touchdowns, which are B's.
    games = [win("A", "B"), win("B", "A")]
    lge = build_league(ONE_ONE, games, unplayed=FINAL)
    records = [TeamTouchdownRecord(1, 1, 3), TeamTouchdownRecord(2, 3, 1)]
    rows = _of(lge, touchdowns=iter(records))
    assert (rows["A"].playoff, rows["B"].playoff) == (ZERO, ONE)
