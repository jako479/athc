"""Phase-1 matchup inventory for every league: structure, the same-place pairs,
cross-conference rivalries, and the difficulty line.

The phase-1 solve is fast (multithreaded, the slowest case -- proving the flat
line, slope 0.0, optimal on the conference league -- takes about 2 s), so these
all run in the default suite.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import replace
from typing import NoReturn

import pytest

from athc.scheduler import cpu
from athc.scheduler.config import (
    DEFAULT_SOLVER_WORKERS,
    Phase1Config,
    SolverWorkers,
    resolve_rivalries,
)
from athc.scheduler.domain.league import League, Team
from athc.scheduler.domain.schedule import GAMES_PER_WEEK, Schedule
from athc.scheduler.schedulers import matchup_builder, scheduler
from athc.scheduler.schedulers.matchup_builder import MatchupBuilder, difficulty_target
from athc.scheduler.schedulers.types import (
    Matchup,
    MatchupPlan,
    Matchups,
    make_matchup,
)
from athc.scheduler.schedulers.utils import make_solver, run_solver
from tests.integration.schedule_validation import metro_pairs

from .conftest import (
    CONFERENCES_EAST_RANKED,
    CONFERENCES_OVERALL,
    CONFERENCES_WEST_RANKED,
    DIVISIONAL_LEAGUE_GAMES,
    DIVISIONAL_SAME_PLACE_PAIRS,
    MATCHUP_CASES,
    ONE_PLAYOFF_TEAM_ORDERS,
    THREE_PLAYOFF_TEAMS_ORDERS,
    LeagueCase,
    league_from_tables,
)

FAST_SLOPE = 2.5

ONE = "one-playoff-team-from-4-team-division"
THREE = "three-playoff-teams-from-4-team-division"
CONFERENCES = "conferences-even-season"

# The expectations here and each case's `expected` (non-conference games per
# team) are worked out by hand from the tables in conftest.

# Each case's two conference orders, best first: conference ranks 1-9.
CONFERENCE_ORDERS = {
    ONE: ONE_PLAYOFF_TEAM_ORDERS,
    THREE: THREE_PLAYOFF_TEAMS_ORDERS,
    CONFERENCES: (CONFERENCES_EAST_RANKED, CONFERENCES_WEST_RANKED),
}
SAME_PLACE_PAIRS = {
    ONE: DIVISIONAL_SAME_PLACE_PAIRS,
    THREE: DIVISIONAL_SAME_PLACE_PAIRS,
    CONFERENCES: frozenset(),
}
# The same-place pairs and the cross-conference rivalry: the divisional cases
# list no rivalries; of the conference league's, only Oklahoma-Texas crosses.
FIXED_PAIRS = {
    ONE: DIVISIONAL_SAME_PLACE_PAIRS,
    THREE: DIVISIONAL_SAME_PLACE_PAIRS,
    CONFERENCES: metro_pairs([("Oklahoma", "Texas")]),
}
# Fixed games per team: two for places 1-4, one for the two 5th places; one
# for each cross-conference rival.
DIVISIONAL_FIXED_DEGREE = {
    **dict.fromkeys(DIVISIONAL_LEAGUE_GAMES, 2),
    "Las Vegas": 1,
    "Seattle": 1,
}
FIXED_DEGREE = {
    ONE: DIVISIONAL_FIXED_DEGREE,
    THREE: DIVISIONAL_FIXED_DEGREE,
    CONFERENCES: {**dict.fromkeys(CONFERENCES_OVERALL, 0), "Oklahoma": 1, "Texas": 1},
}

# Target opponent rank sums by (slope, games), for conference ranks 1-9: 5 a
# game, the slope tilting 4 games (every case's smallest non-conference
# count) by slope x (rank - 5) / 4 each.
TARGETS = {
    (0.0, 4): (20.0,) * 9,
    (0.0, 5): (25.0,) * 9,
    (1.8, 4): (12.8, 14.6, 16.4, 18.2, 20.0, 21.8, 23.6, 25.4, 27.2),
    (1.8, 5): (17.8, 19.6, 21.4, 23.2, 25.0, 26.8, 28.6, 30.4, 32.2),
    (2.5, 4): (10.0, 12.5, 15.0, 17.5, 20.0, 22.5, 25.0, 27.5, 30.0),
    (2.5, 5): (15.0, 17.5, 20.0, 22.5, 25.0, 27.5, 30.0, 32.5, 35.0),
}


def _weeks(case: LeagueCase) -> int:
    return case.config.league.weeks


def _builder(
    case: LeagueCase,
    slope: float = FAST_SLOPE,
    weeks: int | None = None,
    *,
    random_nonconference: bool = False,
    seed: int = 0,
    workers: SolverWorkers = DEFAULT_SOLVER_WORKERS,
) -> MatchupBuilder:
    return MatchupBuilder(
        case.league,
        weeks=weeks or _weeks(case),
        rivalries=resolve_rivalries(case.league, case.config.rivalries),
        difficulty_slope=slope,
        random_nonconference=random_nonconference,
        workers=workers,
        seed=seed,
    )


@pytest.fixture(scope="module")
def plan(matchup_case: LeagueCase) -> MatchupPlan:
    return _builder(matchup_case).build_matchup_plan()


def _team_counts(matchups: Iterable[Matchup]) -> Counter[Team]:
    return Counter(team for pair in matchups for team in pair)


def _nonconference_opponents(team: Team, matchups: Matchups) -> list[Team]:
    return [
        j if i == team else i
        for i, j in matchups
        if team in (i, j) and i.conference != j.conference
    ]


def _nonconference_degree(league: League, matchups: Matchups) -> dict[str, int]:
    """Each team's non-conference opponent count, all of them distinct."""
    degree: dict[str, int] = {}
    for team in league.teams:
        opponents = _nonconference_opponents(team, matchups)
        assert len(opponents) == len(set(opponents)), team.metro
        degree[team.metro] = len(opponents)
    return degree


def _metro_pairs(pairs: Iterable[Matchup]) -> frozenset[frozenset[str]]:
    return frozenset(frozenset((a.metro, b.metro)) for a, b in pairs)


def _conference_ranks(case: LeagueCase) -> dict[str, int]:
    return {
        metro: rank
        for order in CONFERENCE_ORDERS[case.id]
        for rank, metro in enumerate(order, 1)
    }


def _avg_opponent_conf_rank(team: Team, matchups: Matchups, league: League) -> float:
    ranks = [
        league.rankings.rank_of(o) for o in _nonconference_opponents(team, matchups)
    ]
    return sum(ranks) / len(ranks)


def _opponent_rank_sum(team: Team, matchups: Matchups, league: League) -> int:
    return sum(
        league.rankings.rank_of(o) for o in _nonconference_opponents(team, matchups)
    )


# --- Structure ----------------------------------------------------------------


def test_inventory_totals(plan: MatchupPlan, matchup_case: LeagueCase) -> None:
    weeks = _weeks(matchup_case)
    assert len(plan.matchups) == weeks * GAMES_PER_WEEK
    counts = _team_counts(plan.matchups)
    assert all(counts[team] == weeks for team in matchup_case.league.teams)


def test_divisional_twice_conference_once_nonconference_at_most_once(
    plan: MatchupPlan, matchup_case: LeagueCase
) -> None:
    pair_counts = Counter(plan.matchups)
    teams = matchup_case.league.teams
    for i, a in enumerate(teams):
        for b in teams[i + 1 :]:
            pair = make_matchup(a, b)
            if a.same_division(b):
                assert pair_counts[pair] == 2, (a.metro, b.metro)
            elif a.conference == b.conference:
                assert pair_counts[pair] == 1, (a.metro, b.metro)
            else:
                assert pair_counts[pair] <= 1, (a.metro, b.metro)


def test_nonconference_degree_matches_the_league(
    plan: MatchupPlan, matchup_case: LeagueCase
) -> None:
    degree = _nonconference_degree(matchup_case.league, plan.matchups)
    assert degree == matchup_case.expected.nonconference_games


def test_inventory_uses_canonical_pair_ordering(plan: MatchupPlan) -> None:
    assert all(i.metro < j.metro for i, j in plan.matchups)


def test_inventory_is_deterministic(matchup_case: LeagueCase) -> None:
    first = Counter(_builder(matchup_case).build_matchup_plan().matchups)
    second = Counter(_builder(matchup_case).build_matchup_plan().matchups)
    assert first == second


def _spy_on_solver(monkeypatch: pytest.MonkeyPatch) -> list[tuple[int, float, int]]:
    """Record each phase-1 solver setup's (seed, time_limit, workers); the real
    solver still runs."""
    calls: list[tuple[int, float, int]] = []

    def spy(seed: int, time_limit: float, workers: int):
        calls.append((seed, time_limit, workers))
        return make_solver(seed=seed, time_limit=time_limit, workers=workers)

    monkeypatch.setattr(matchup_builder, "make_solver", spy)
    return calls


def test_solve_runs_the_shared_solver_with_its_seed_time_limit_and_workers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Phase 1 runs the same reproducible parallel search as phase 2: the seed,
    # its own deterministic-time budget and the configured worker count.
    calls = _spy_on_solver(monkeypatch)
    case = MATCHUP_CASES[0]
    MatchupBuilder(
        case.league,
        difficulty_slope=FAST_SLOPE,
        phase1_time_limit=77.0,
        workers=3,
        seed=5,
    ).build_matchup_plan()
    assert calls == [(5, 77.0, 3)]


def test_solve_goes_through_the_solve_helper(monkeypatch: pytest.MonkeyPatch) -> None:
    # The helper is what turns a Ctrl+C press into a stopped search.
    calls: list[object] = []

    def spy(solver, model):
        calls.append(solver)
        return run_solver(solver, model)

    monkeypatch.setattr(matchup_builder, "run_solver", spy)
    MatchupBuilder(
        MATCHUP_CASES[0].league, difficulty_slope=FAST_SLOPE
    ).build_matchup_plan()
    assert len(calls) == 1


def test_solve_defaults_to_the_pinned_worker_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Every caller that does not pass `workers` (the tests) still solves
    # multithreaded, at the same width as phase 2.
    calls = _spy_on_solver(monkeypatch)
    MatchupBuilder(
        MATCHUP_CASES[0].league, difficulty_slope=FAST_SLOPE
    ).build_matchup_plan()
    assert [workers for _, _, workers in calls] == [DEFAULT_SOLVER_WORKERS]


class _StopAfterPhase1(Exception):
    """Raised in place of the phase-2 solve, once phase 1 has run."""


def test_scheduler_runs_phase_1_with_the_configured_solver_workers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Every shipped config uses the default width, so only a non-default
    # solver_workers shows whether the scheduler hands it to phase 1.
    calls = _spy_on_solver(monkeypatch)

    def stop(*args: object, **kwargs: object) -> None:
        raise _StopAfterPhase1

    monkeypatch.setattr(scheduler.ScheduleBuilder, "build_schedule", stop)
    case = MATCHUP_CASES[0]
    config = replace(
        case.config,
        solver=replace(case.config.solver, phase1_time_limit=77.0, solver_workers=3),
    )
    with pytest.raises(_StopAfterPhase1):
        scheduler.generate_schedule(
            case.league, seed=5, scheduler_config=config, season=case.season
        )
    assert calls == [(5, 77.0, 3)]


def test_scheduler_resolves_auto_workers_once_and_returns_the_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # "auto" becomes one fixed count for both phases, returned with the result
    # so the report can show it.
    calls = _spy_on_solver(monkeypatch)
    monkeypatch.setattr(cpu, "fast_thread_count", lambda: 12)
    phase2_workers: list[object] = []

    def fake_phase2(self: object, **kwargs: object) -> Schedule:
        phase2_workers.append(kwargs["workers"])
        return Schedule(games=())

    monkeypatch.setattr(scheduler.ScheduleBuilder, "build_schedule", fake_phase2)
    case = MATCHUP_CASES[0]
    config = replace(
        case.config, solver=replace(case.config.solver, solver_workers="auto")
    )
    result = scheduler.generate_schedule(
        case.league, seed=5, scheduler_config=config, season=case.season
    )
    assert [workers for _, _, workers in calls] == [10]
    assert phase2_workers == [10]
    assert result.workers == 10


def test_scheduler_passes_the_phase1_settings_to_phase_1(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: dict[str, object] = {}

    def spy(league: League, **kwargs: object) -> NoReturn:
        seen.update(kwargs)
        raise _StopAfterPhase1

    monkeypatch.setattr(scheduler, "MatchupBuilder", spy)
    case = MATCHUP_CASES[0]
    config = replace(
        case.config,
        phase1=Phase1Config(difficulty_slope=1.5, random_nonconference=True),
    )
    with pytest.raises(_StopAfterPhase1):
        scheduler.generate_schedule(
            case.league, seed=5, scheduler_config=config, season=case.season
        )
    assert seen["difficulty_slope"] == 1.5
    assert seen["random_nonconference"] is True


@pytest.mark.parametrize(
    "case",
    [c for c in MATCHUP_CASES if not c.league.has_divisions],
    ids=lambda c: c.id,
)
def test_fewer_weeks_give_fewer_nonconference_games(case: LeagueCase) -> None:
    # Without same-place pairs every non-conference slot is the solver's, so
    # the inventory shrinks with the weeks.
    weeks = _weeks(case) - 2
    plan = _builder(case, weeks=weeks).build_matchup_plan()
    assert len(plan.matchups) == weeks * GAMES_PER_WEEK
    # 10 weeks less the 8 conference games.
    expected = dict.fromkeys(case.expected.nonconference_games, 2)
    assert _nonconference_degree(case.league, plan.matchups) == expected


# --- Fixed non-conference games: same-place pairs and cross-conference rivalries


def test_fixed_pairs_are_same_place_pairs_and_cross_rivalries(
    plan: MatchupPlan, matchup_case: LeagueCase
) -> None:
    expected = FIXED_PAIRS[matchup_case.id]
    assert _metro_pairs(plan.fixed_nonconference_pairs) == expected
    assert all(a.metro < b.metro for a, b in plan.fixed_nonconference_pairs)
    assert expected <= _metro_pairs(plan.matchups)


def test_same_place_pairs_match_the_divisions(matchup_case: LeagueCase) -> None:
    pairs = _builder(matchup_case)._same_place_pairs()
    assert _metro_pairs(pairs) == SAME_PLACE_PAIRS[matchup_case.id]
    assert all(a.conference != b.conference for a, b in pairs)


@pytest.mark.parametrize(
    "case", [c for c in MATCHUP_CASES if c.league.has_divisions], ids=lambda c: c.id
)
def test_same_place_pair_count_for_two_4_and_two_5_team_divisions(
    case: LeagueCase,
) -> None:
    # Places 1-4 pair across both other-conference divisions (16 pairs); the
    # two 5th places have only each other (1 pair).
    assert len(_builder(case)._same_place_pairs()) == 17


def test_fixed_pair_degree_follows_the_places(
    plan: MatchupPlan, matchup_case: LeagueCase
) -> None:
    counts = _team_counts(plan.fixed_nonconference_pairs)
    degree = {team.metro: counts[team] for team in matchup_case.league.teams}
    assert degree == FIXED_DEGREE[matchup_case.id]


def test_fixed_pairs_follow_division_standings_not_rank() -> None:
    # Jacksonville is 7th in its conference by rank but 1st in its division
    # standings, so its fixed games are vs the two other-conference 1st places.
    first = (
        "New England",
        "Cincinnati",
        "Pittsburgh",
        "Denver",
        "Miami",
        "Buffalo",
        "Jacksonville",
        "Los Angeles",
        "Las Vegas",
    )
    second = (
        "Washington",
        "Chicago",
        "Minnesota",
        "San Francisco",
        "Atlanta",
        "New York",
        "Philadelphia",
        "Green Bay",
        "Seattle",
    )
    overall = [team for pair in zip(first, second, strict=True) for team in pair]
    standings = {
        "AFC_EAST": ("Jacksonville", "New England", "Miami", "Buffalo"),
        "AFC_WEST": ("Cincinnati", "Pittsburgh", "Denver", "Los Angeles", "Las Vegas"),
        "NFC_EAST": ("Washington", "Atlanta", "New York", "Philadelphia"),
        "NFC_WEST": ("Chicago", "Minnesota", "San Francisco", "Green Bay", "Seattle"),
    }
    league = league_from_tables(standings, overall, divisions=True)
    plan = MatchupBuilder(league).build_matchup_plan()
    # The same-place pairs of `standings`, worked out by hand.
    assert _metro_pairs(plan.fixed_nonconference_pairs) == metro_pairs(
        [
            ("Jacksonville", "Washington"),
            ("Jacksonville", "Chicago"),
            ("New England", "Atlanta"),
            ("New England", "Minnesota"),
            ("Miami", "New York"),
            ("Miami", "San Francisco"),
            ("Buffalo", "Philadelphia"),
            ("Buffalo", "Green Bay"),
            ("Cincinnati", "Washington"),
            ("Cincinnati", "Chicago"),
            ("Pittsburgh", "Atlanta"),
            ("Pittsburgh", "Minnesota"),
            ("Denver", "New York"),
            ("Denver", "San Francisco"),
            ("Los Angeles", "Philadelphia"),
            ("Los Angeles", "Green Bay"),
            ("Las Vegas", "Seattle"),
        ]
    )
    jacksonville = next(t for t in league.teams if t.metro == "Jacksonville")
    fixed_opponents = {
        j if i == jacksonville else i
        for i, j in plan.fixed_nonconference_pairs
        if jacksonville in (i, j)
    }
    assert {t.metro for t in fixed_opponents} == {"Washington", "Chicago"}


# --- Difficulty line ----------------------------------------------------------


@pytest.mark.parametrize(
    ("case", "slope"),
    [
        pytest.param(case, slope, id=f"{case.id}-slope-{slope}")
        for case in MATCHUP_CASES
        for slope in (0.0, 1.8, 2.5)
    ],
)
def test_difficulty_is_near_line_target(case: LeagueCase, slope: float) -> None:
    # Soft target: every team's opponent rank sum lands within 4 of it.
    plan = _builder(case, slope=slope).build_matchup_plan()
    rank = _conference_ranks(case)
    games = case.expected.nonconference_games
    for team in case.league.teams:
        opponents = _nonconference_opponents(team, plan.matchups)
        total = sum(rank[opponent.metro] for opponent in opponents)
        target = TARGETS[slope, games[team.metro]][rank[team.metro] - 1]
        assert abs(total - target) <= 4, (
            f"{team.metro}: opponent rank sum {total} far from target {target:.2f}"
        )


@pytest.mark.parametrize("slope", [-5.0, 20.0])
def test_extreme_slopes_still_build_a_full_inventory(
    matchup_case: LeagueCase, slope: float
) -> None:
    # A target past every team's reach is still a valid model: the solve gets
    # as close as it can.
    plan = _builder(matchup_case, slope=slope).build_matchup_plan()
    assert len(plan.matchups) == _weeks(matchup_case) * GAMES_PER_WEEK


def test_orders_difficulty_by_conference_rank(
    plan: MatchupPlan, matchup_case: LeagueCase
) -> None:
    league = matchup_case.league
    for conference in league.conferences:
        ranked = league.rankings.ranked(conference)
        top = _avg_opponent_conf_rank(ranked[0], plan.matchups, league)
        bottom = _avg_opponent_conf_rank(ranked[-1], plan.matchups, league)
        assert top < bottom, "top seed should get a tougher slate than the bottom seed"


def test_slope_changes_the_matchups(matchup_case: LeagueCase) -> None:
    # A steeper line gives each conference's best team harder opponents and its
    # worst team easier ones than the flat line, so the games change.
    league = matchup_case.league
    flat = _builder(matchup_case, slope=0.0).build_matchup_plan().matchups
    steep = _builder(matchup_case, slope=2.5).build_matchup_plan().matchups
    for conference in league.conferences:
        ranked = league.rankings.ranked(conference)
        best, worst = ranked[0], ranked[-1]
        assert _opponent_rank_sum(best, steep, league) < _opponent_rank_sum(
            best, flat, league
        ), best.metro
        assert _opponent_rank_sum(worst, steep, league) > _opponent_rank_sum(
            worst, flat, league
        ), worst.metro


def test_difficulty_target_sums() -> None:
    # A line through 5 a game: the slope tilts `tilted_games` games and every
    # game past them adds a neutral 5.
    assert difficulty_target(1, games=4, tilted_games=4) == 10.0
    assert difficulty_target(1, games=5, tilted_games=4) == 15.0
    assert difficulty_target(5, games=4, tilted_games=4) == 20.0
    assert difficulty_target(5, games=5, tilted_games=4) == 25.0
    assert difficulty_target(9, games=4, tilted_games=4) == 30.0
    assert difficulty_target(9, games=5, tilted_games=4) == 35.0
    assert difficulty_target(1, 4, 4, slope=1.8) == pytest.approx(12.8)
    for rank in range(1, 10):
        assert difficulty_target(rank, 5, 4, slope=0.0) == 25.0
        assert difficulty_target(rank, 4, 4) + difficulty_target(
            10 - rank, 4, 4
        ) == pytest.approx(40.0)
    targets = [difficulty_target(rank, 4, 4) for rank in range(1, 10)]
    assert targets == sorted(targets)


# --- Random non-conference games ----------------------------------------------


def _random_plan(
    case: LeagueCase,
    seed: int,
    slope: float = FAST_SLOPE,
    workers: SolverWorkers = DEFAULT_SOLVER_WORKERS,
) -> MatchupPlan:
    return _builder(
        case, slope, random_nonconference=True, seed=seed, workers=workers
    ).build_matchup_plan()


def _nonconference_pairs(plan: MatchupPlan) -> frozenset[Matchup]:
    return frozenset(
        pair for pair in plan.matchups if pair[0].conference != pair[1].conference
    )


def test_random_nonconference_keeps_the_inventory_and_fixed_pairs(
    matchup_case: LeagueCase,
) -> None:
    plan = _random_plan(matchup_case, seed=11)
    assert len(plan.matchups) == _weeks(matchup_case) * GAMES_PER_WEEK
    fixed = _metro_pairs(plan.fixed_nonconference_pairs)
    assert fixed == FIXED_PAIRS[matchup_case.id]
    assert plan.fixed_nonconference_pairs <= set(plan.matchups)
    degree = _nonconference_degree(matchup_case.league, plan.matchups)
    assert degree == matchup_case.expected.nonconference_games


def test_random_nonconference_repeats_for_a_seed(matchup_case: LeagueCase) -> None:
    first = _nonconference_pairs(_random_plan(matchup_case, seed=11))
    assert _nonconference_pairs(_random_plan(matchup_case, seed=11)) == first


def test_random_nonconference_repeats_at_any_worker_count(
    matchup_case: LeagueCase,
) -> None:
    # Seeded weights give one best set, so the worker count cannot change it.
    one = _nonconference_pairs(_random_plan(matchup_case, seed=11, workers=1))
    four = _nonconference_pairs(_random_plan(matchup_case, seed=11, workers=4))
    assert one == four


def test_random_nonconference_changes_with_the_seed(matchup_case: LeagueCase) -> None:
    sets = {
        _nonconference_pairs(_random_plan(matchup_case, seed=seed)) for seed in range(3)
    }
    assert len(sets) > 1


def test_random_nonconference_ignores_the_slope(matchup_case: LeagueCase) -> None:
    flat = _nonconference_pairs(_random_plan(matchup_case, seed=11, slope=0.0))
    steep = _nonconference_pairs(_random_plan(matchup_case, seed=11, slope=2.5))
    assert flat == steep


def test_scheduler_says_both_phases_through_progress(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Progress is a callback the command wires to its console; the library
    # never logs.
    monkeypatch.setattr(
        scheduler.ScheduleBuilder,
        "build_schedule",
        lambda self, **kwargs: Schedule(games=()),
    )
    said: list[str] = []
    case = MATCHUP_CASES[0]
    scheduler.generate_schedule(
        case.league,
        seed=5,
        scheduler_config=case.config,
        season=case.season,
        progress=said.append,
    )
    assert said == [
        "Phase 1: selecting matchups",
        "Phase 2: placing games into weeks. This usually takes several minutes "
        "and can take 30 minutes or more.",
    ]
