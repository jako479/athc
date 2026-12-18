"""Tests for athc.standings.scenarios: minimal conditions and their
sentences, on truth tables over real and built schedules."""

from __future__ import annotations

import random
from collections.abc import Callable

import pytest

from athc.fbpro98_lge import LgeFile, Team
from athc.fbpro98_standings import Bracket, PlayoffRace, Standings, bracket_of
from athc.standings.race import ConferenceRace, Picture, picture_of, relevant_games
from athc.standings.scenarios import (
    MAX_LINES,
    Condition,
    Names,
    _minimal,
    describe,
    minimal_cnf,
    minimal_dnf,
    scenarios_of,
)
from tests.unit.fbpro98_standings.leagues import (
    Pairing,
    Scheduled,
    build_league,
    real_lge,
    win,
)

# Conference 1: divisions A, B and C, D. Conference 2: E, F and G, H.
TWO = [[["A", "B"], ["C", "D"]], [["E", "F"], ["G", "H"]]]
EIGHT: list[list[Pairing]] = [[(None, None)] * 4, [(None, None)] * 2, [(None, None)]]
FINAL: list[list[Pairing]] = [[(None, None)]]
# Week 1: each team of conference 1 plays one of conference 2.
CROSS: list[Scheduled] = [("A", "E"), ("B", "F"), ("C", "G"), ("D", "H")]


def _team(lge: LgeFile, name: str) -> Team:
    (team,) = (team for team in lge.teams if team.name == name)
    return team


def _race(lge: LgeFile, conference: int = 0) -> ConferenceRace:
    # Conference `conference`'s relevant games, without trying them.
    bracket = bracket_of(lge)
    assert isinstance(bracket, Bracket)
    race = PlayoffRace(lge, bracket)
    games = relevant_games(race, lge.conferences[conference])
    return ConferenceRace(
        conference=lge.conferences[conference],
        exact=True,
        games=tuple(race.games[index] for index in games),
        weeks=tuple(race.weeks[index] for index in games),
        results=None,
        outlooks=(),
    )


def _table(race: ConferenceRace, happens: Callable[[dict[str, bool]], bool]):
    """The results in which `happens` holds; it gets, by "Home-Away", whether
    the home team wins."""
    keys = [f"{game.home.name}-{game.away.name}" for game in race.games]
    return frozenset(
        result
        for result in range(1 << len(keys))
        if happens({key: bool(result >> bit & 1) for bit, key in enumerate(keys)})
    )


def _describe(
    lge: LgeFile, team: str, happens: Callable[[dict[str, bool]], bool]
) -> Condition:
    race = _race(lge)
    return describe(
        f"{team} makes the playoffs",
        _table(race, happens),
        team=_team(lge, team),
        race=race,
        names=Names(lge),
    )


def _cross(*left: list[Scheduled]) -> LgeFile:
    return build_league(TWO, unplayed=EIGHT, left=list(left))


# --- the minimal forms ---


def _expand(terms: tuple[tuple[int, int], ...], games: int) -> frozenset[int]:
    return frozenset(
        result
        for result in range(1 << games)
        if any(result & care == value for care, value in terms)
    )


def test_minimal_forms_cover_exactly():
    rng = random.Random(0)
    for _ in range(300):
        games = rng.randint(0, 6)
        true = frozenset(
            result for result in range(1 << games) if rng.random() < rng.random()
        )
        assert _expand(minimal_dnf(true, games), games) == true
        passes = frozenset(
            result
            for result in range(1 << games)
            if all((result ^ ~value) & care for care, value in minimal_cnf(true, games))
        )
        assert passes == true


def test_minimal_dnf_known():
    # a or b: two one-game terms.
    assert minimal_dnf(frozenset({1, 2, 3}), 2) == ((1, 1), (2, 2))


def test_minimal_cnf_known():
    # a and (b or c): one clause per must.
    true = frozenset(r for r in range(8) if r & 1 and r & 6)
    assert minimal_cnf(true, 3) == ((1, 1), (6, 6))


def test_a_cover_past_its_limit_stops():
    # Five games, an odd number won: 16 terms, past a limit of 15.
    true = frozenset(result for result in range(32) if result.bit_count() % 2)
    assert _minimal(true, 5, limit=15) is None
    found = _minimal(true, 5, limit=16)
    assert found is not None
    assert len(found) == 16


def test_minimal_forms_skip_games_that_do_not_matter():
    # Only game 1 matters, whatever games 0 and 2 do.
    true = frozenset(r for r in range(8) if r & 2)
    assert minimal_dnf(true, 3) == ((2, 2),)


# --- the user's example ---


def test_all_of_this_form():
    """The user's example after week 14 of 2049, as a truth table over the
    12 AFC games left, in this design's words: the AFC team of a game is its
    subject, so the example's "San Francisco beats Denver" reads "Denver
    loses to San Francisco"."""
    lge = real_lge("PNFL-2049-after-week14.lge")

    def happens(home_wins: dict[str, bool]) -> bool:
        return (
            not home_wins["New England-Baltimore"]
            and not home_wins["Pittsburgh-Baltimore"]
            and not home_wins["Pittsburgh-Denver"]
            and not home_wins["Denver-San Francisco"]
            and (home_wins["Chicago-Miami"] or home_wins["San Diego-Miami"])
            and (
                home_wins["Washington-Cincinnati"]
                or not home_wins["Cincinnati-Las Vegas"]
            )
        )

    assert len(_race(lge).games) == 12
    assert _describe(lge, "Baltimore", happens) == Condition(
        "Baltimore makes the playoffs if all of this happens:",
        (
            "Baltimore wins both: at New England, at Pittsburgh.",
            "Week 15: Denver beats Pittsburgh.",
            "Week 16: Denver loses to San Francisco.",
            "Miami does not win both (at Chicago, at San Diego).",
            "Cincinnati does not win both (at Washington, vs Las Vegas).",
        ),
        numbered=False,
    )


# --- choosing the form ---


def test_any_one_form_when_shorter():
    # (A and B win) or (C and D win): 4 results named, against 8.
    condition = _describe(
        _cross(CROSS),
        "A",
        lambda won: (won["A-E"] and won["B-F"]) or (won["C-G"] and won["D-H"]),
    )
    assert condition == Condition(
        "A makes the playoffs with any one of these:",
        ("A beats E and B beats F", "C beats G and D beats H"),
        numbered=True,
    )


def test_own_games_first_in_each_line():
    condition = _describe(
        _cross(CROSS),
        "C",
        lambda won: (won["A-E"] and won["C-G"]) or (won["B-F"] and won["D-H"]),
    )
    assert condition.items == ("C beats G and A beats E", "B beats F and D beats H")


def test_tie_goes_to_all_of_this():
    # A or C wins: one clause of two results, or two terms of one.
    condition = _describe(_cross(CROSS), "A", lambda won: won["A-E"] or won["C-G"])
    assert condition == Condition(
        "A makes the playoffs if A beats E, or C beats G.", (), numbered=False
    )


def test_one_line_reads_inline():
    condition = _describe(_cross(CROSS), "A", lambda won: won["D-H"])
    assert condition == Condition("A makes the playoffs if D beats H.", (), False)


def test_whatever_happens():
    lge = _cross(CROSS)
    race = _race(lge)
    condition = describe(
        "A can win the C1 D1, on a points tie-breaker or a coin toss",
        frozenset(range(16)),
        team=_team(lge, "A"),
        race=race,
        names=Names(lge),
    )
    assert condition.intro == (
        "A can win the C1 D1, on a points tie-breaker or a coin toss, whatever happens."
    )


# --- musts with a choice ---

# B plays E, at F, then G, one game a week.
B_THREE: list[list[Scheduled]] = [[("B", "E")], [("F", "B")], [("B", "G")]]


@pytest.mark.parametrize(
    ("happens", "text"),
    [
        (
            lambda won: not won["B-E"] or won["F-B"],
            "B does not win both (vs E, at F)",
        ),
        (
            lambda won: not won["B-E"] or won["F-B"] or not won["B-G"],
            "B does not win all 3 (vs E, at F, vs G)",
        ),
        (lambda won: won["B-E"] or not won["F-B"], "B does not lose both (vs E, at F)"),
        (
            lambda won: won["B-E"] or not won["F-B"] or won["B-G"],
            "B does not lose all 3 (vs E, at F, vs G)",
        ),
    ],
)
def test_does_not_win_both(happens: Callable[[dict[str, bool]], bool], text: str):
    condition = _describe(_cross(*B_THREE), "A", happens)
    assert condition.intro == f"A makes the playoffs if {text}."


def test_own_choice_reads_from_the_team():
    condition = _describe(_cross(*B_THREE), "B", lambda won: won["B-E"] or won["B-G"])
    assert (
        condition.intro == "B makes the playoffs if B does not lose both (vs E, vs G)."
    )


def test_choices_by_subject_in_file_order():
    # D's choice first in game order, but C comes first in the file.
    left = [[("D", "E"), ("C", "F")], [("D", "G"), ("C", "H")]]
    condition = _describe(
        _cross(*left),
        "A",
        lambda won: (
            (not won["D-E"] or not won["D-G"]) and (not won["C-F"] or not won["C-H"])
        ),
    )
    assert condition.items == (
        "C does not win both (vs F, vs H).",
        "D does not win both (vs E, vs G).",
    )


# --- weeks ---


def test_week_shown_only_with_more_than_one_week_left():
    three = _describe(_cross(*B_THREE), "A", lambda won: won["B-E"] and won["F-B"])
    assert three.items == ("Week 1: B beats E.", "Week 2: B loses to F.")
    one = _describe(_cross(CROSS), "A", lambda won: won["B-F"] and won["C-G"])
    assert one.items == ("B beats F.", "C beats G.")


def test_own_single_game_gets_its_week():
    condition = _describe(
        _cross(*B_THREE), "B", lambda won: won["B-E"] and not won["F-B"] and won["B-G"]
    )
    assert condition.intro == "B makes the playoffs if B wins all 3: vs E, at F, vs G."
    one = _describe(_cross(*B_THREE), "B", lambda won: won["F-B"] and won["B-G"])
    assert one.items == ("Week 2: B loses to F.", "Week 3: B beats G.")


def test_week_shown_inline():
    condition = _describe(_cross(*B_THREE), "A", lambda won: won["F-B"])
    assert condition.intro == "A makes the playoffs if B loses to F in week 2."


# --- too many lines ---

# Five games: the four of CROSS, then A at F in week 2.
FIVE: list[list[Scheduled]] = [CROSS, [("F", "A")]]


def _odd(won: dict[str, bool], keys: list[str]) -> bool:
    return sum(won[key] for key in keys) % 2 == 1


def test_eight_lines_listed():
    # Four games, an odd number won: 8 clauses or 8 terms of 4 results.
    keys = ["A-E", "B-F", "C-G", "D-H"]
    condition = _describe(_cross(*FIVE), "A", lambda won: _odd(won, keys))
    assert len(condition.items) == MAX_LINES
    assert condition.intro == "A makes the playoffs if all of this happens:"


def test_too_many_lines():
    # Five games, an odd number won: 16 clauses or 16 terms.
    keys = ["A-E", "B-F", "C-G", "D-H", "F-A"]
    condition = _describe(_cross(*FIVE), "A", lambda won: _odd(won, keys))
    assert condition == Condition(
        "A makes the playoffs in 50% of the ways the games left can go; "
        "too many to list.",
        (),
        numbered=False,
    )


def test_ways_share_stays_a_count():
    # A and E won their games, so the Elo chances of the five games left are
    # not even; the share still counts each result once: 16 of 32.
    lge = build_league(TWO, [win("A", "B"), win("E", "F")], unplayed=EIGHT, left=FIVE)
    keys = ["A-E", "B-F", "C-G", "D-H", "F-A"]
    condition = _describe(lge, "A", lambda won: _odd(won, keys))
    assert condition.intro == (
        "A makes the playoffs in 50% of the ways the games left can go; "
        "too many to list."
    )


def test_shorter_form_too_long_falls_back_to_the_other():
    # An odd number of four games won, and F-A won by F: 9 clauses (33
    # results named) or 8 terms (40).
    keys = ["A-E", "B-F", "C-G", "D-H"]
    condition = _describe(
        _cross(*FIVE), "A", lambda won: _odd(won, keys) and won["F-A"]
    )
    assert condition.numbered
    assert len(condition.items) == MAX_LINES


# --- names ---


def test_shared_team_name_uses_the_official_name():
    lge = _cross(CROSS)
    giants, jets = _team(lge, "A"), _team(lge, "E")
    giants.name, giants.nickname = "New York", "Giants"
    jets.name, jets.nickname = "New York", "Jets"
    names = Names(lge)
    assert names.of(giants) == "New York Giants"
    assert names.of(_team(lge, "B")) == "B"
    race = _race(lge)
    condition = describe(
        "New York Giants makes the playoffs",
        _table(race, lambda won: won["New York-New York"]),
        team=giants,
        race=race,
        names=names,
    )
    assert condition.intro == (
        "New York Giants makes the playoffs if New York Giants beats New York Jets."
    )


# --- scenarios ---


def _scenarios(lge: LgeFile):
    picture = picture_of(lge, seed=0)
    assert isinstance(picture, Picture)
    return scenarios_of(picture, lge, Standings(lge, seed=0))


ONE_ONE = [[["A", "B"]], [["C", "D"]]]


def test_open_line_for_points_or_coin():
    # One place: A and B play C and D. Both win or both lose: level, and
    # net points is open.
    lge = build_league(ONE_ONE, unplayed=FINAL, left=[[("A", "C"), ("B", "D")]])
    first, _ = _scenarios(lge)
    (a, b) = sorted(first, key=lambda scenario: scenario.team.name)
    assert a.heading == "A (0-0)"
    assert [condition.intro for condition in a.conditions] == [
        "A wins the C1 D1 if all of this happens:",
        "A can also win the C1 D1, on a points tie-breaker or a coin toss, "
        "if all of this happens:",
        "A makes the playoffs if all of this happens:",
        "A can also make the playoffs, on a points tie-breaker or a coin toss, "
        "if all of this happens:",
    ]
    assert a.conditions[0].items == ("A beats C.", "B loses to D.")
    assert a.conditions[1].items == (
        "A beats C, or B loses to D.",
        "A loses to C, or B beats D.",
    )
    assert [scenario.team for scenario in first] == list(
        Standings(lge, seed=0).conference(lge.conferences[0])
    )
    assert b.conditions[0].items == ("B beats D.", "A loses to C.")


def test_bye_goal_with_byes():
    # 12 teams, 2 byes a conference. A, C and E are 2-0; A plays C, and the
    # winner and E get the byes.
    shape = [[["A", "B"], ["C", "D"], ["E", "F"]], [["G", "H"], ["I", "J"], ["K", "L"]]]
    rounds: list[list[Pairing]] = [
        [(None, None)] * 4,
        [(None, None)] * 4,
        [(None, None)] * 2,
        [(None, None)],
    ]
    played = [win("A", "B"), win("C", "D"), win("E", "F"), win("E", "B")]
    lge = build_league(shape, played, unplayed=rounds, left=[[("A", "C")]])
    first, _ = _scenarios(lge)
    intros = [
        condition.intro for scenario in first for condition in scenario.conditions
    ]
    assert "A gets a first-round bye if A beats C." in intros


def test_settled_teams_have_no_scenario():
    # A beat B twice: A has the place, B is out. C and D are still racing.
    lge = build_league(
        ONE_ONE,
        [win("A", "B"), win("A", "B")],
        unplayed=FINAL,
        left=[[("A", "C"), ("B", "D")]],
    )
    first, second = _scenarios(lge)
    assert first == ()
    assert sorted(scenario.team.name for scenario in second) == ["C", "D"]


def test_no_scenarios_in_an_estimate():
    lge = build_league(ONE_ONE, unplayed=FINAL, left=[[("A", "B")]] * 13)
    assert _scenarios(lge) == ((), ())


def test_no_scenarios_after_the_regular_season():
    lge = build_league(ONE_ONE, [win("A", "B"), win("D", "C")], unplayed=FINAL)
    assert _scenarios(lge) == ((), ())


def test_scenarios_only_with_two_weeks_left():
    # Three weeks: A v C, B v D, A v B. With week 1 to play, its third-from-
    # last week has a game left: no scenarios. Once A beat C, two are left.
    left: list[list[Scheduled]] = [[("A", "C")], [("B", "D")], [("A", "B")]]
    three = build_league(ONE_ONE, unplayed=FINAL, left=left)
    assert _scenarios(three) == ((), ())
    two = build_league(ONE_ONE, [win("A", "C")], unplayed=FINAL, left=left[1:])
    first, _ = _scenarios(two)
    assert first != ()


def test_scenarios_with_fewer_than_three_weeks():
    lge = build_league(ONE_ONE, unplayed=FINAL, left=[[("A", "C")], [("A", "B")]])
    first, _ = _scenarios(lge)
    assert first != ()
