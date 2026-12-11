"""Shared fixtures for the scheduler suite.

Solved schedules are built once per league case by `solve_and_report` and
shared through the `solved*` fixtures, so the scheduler is exercised end to end.
Any test using one of those fixtures is auto-marked `slow` and skipped by
default (`-m 'not slow'`); run with `pytest -m slow`.

Each case carries what its schedule must hold (`expected`), worked out by hand
from the tables here: a test never takes an expected value from athc's own
league, rules or report code, so a bug there cannot pass for correct.
"""

from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import pytest
from click.testing import CliRunner

from athc.scheduler.config import (
    LeagueConfig,
    Phase1Config,
    Phase2Config,
    RivalriesConfig,
    SchedulerConfig,
    SolverConfig,
)
from athc.scheduler.domain.league import (
    Conference,
    Division,
    League,
    Team,
    build_league,
)
from athc.scheduler.domain.schedule import Schedule
from athc.scheduler.schedulers.types import SchedulerResult, get_scheduler
from athc.scheduler.writers.report import HtmlReportWriter, build_schedule_report
from tests.integration.schedule_validation import (
    DivisionalRules,
    Divisions,
    Expected,
    HomeAwayRules,
    SixWeekHomeBalance,
    StreakCaps,
    metro_pairs,
)

SLOW_SOLVE_TIME_LIMIT = 1200.0  # cap each slow-test solve at 20 minutes


def league_from_tables(
    standings: Mapping[str, Sequence[str]], overall: Sequence[str], *, divisions: bool
) -> League:
    """A League from name tables, numbering conferences and divisions by first
    appearance. With `divisions`, each key is `<CONFERENCE>_<DIVISION>` and its
    teams are the division's finish order; without, each key is a conference
    name. `overall` is the 1-18 finish."""
    conferences: dict[str, Conference] = {}
    teams: list[Team] = []
    finish: dict[Division, tuple[Team, ...]] = {}
    for key, metros in standings.items():
        conference_name = key.partition("_")[0] if divisions else key
        conference = conferences.setdefault(
            conference_name, Conference(len(conferences) + 1, conference_name)
        )
        division = (
            Division(len(finish) + 1, key, conference, len(metros))
            if divisions
            else None
        )
        members = tuple(Team(metro, conference, division) for metro in metros)
        teams.extend(members)
        if division is not None:
            finish[division] = members
    # Every team of each listed metro, so a table with a team twice or one
    # missing reaches build_league's own checks.
    ranking = [team for metro in overall for team in teams if team.metro == metro]
    return build_league(teams, ranking, finish if divisions else None)


# --- A league with divisions: two 4-team and two 5-team divisions -------------

_DIVISIONS: dict[str, Sequence[str]] = {
    "AFC_EAST": ("New England", "Buffalo", "Miami", "Jacksonville"),
    "AFC_WEST": (
        "Cincinnati",
        "Denver",
        "Los Angeles",
        "Las Vegas",
        "Pittsburgh",
    ),
    "NFC_EAST": ("Philadelphia", "Washington", "New York", "Atlanta"),
    "NFC_WEST": (
        "Chicago",
        "Green Bay",
        "Minnesota",
        "Seattle",
        "San Francisco",
    ),
}


def _divisional_league(first: Sequence[str], second: Sequence[str]) -> League:
    # Interleave the two 9-team conference orders into one overall 1-18 list so
    # the derived conference ranks still match (1st of each, 2nd of each, ...).
    # Each division's finish order is its conference's order among its members.
    overall = [team for pair in zip(first, second, strict=True) for team in pair]
    standings = {
        name: tuple(
            metro
            for metro in (first if name.startswith("AFC") else second)
            if metro in set(members)
        )
        for name, members in _DIVISIONS.items()
    }
    return league_from_tables(standings, overall, divisions=True)


# Two test leagues: same teams and divisions, different standings. They differ
# in how many of each conference's four playoff teams came from the 4-team
# division: 1 or 3. With three, it's harder to find a schedule that meets all the
# league rules, as well as, to stay close to the strength-of-schedule targets.
# Each is its two conference orders, best first (conference ranks 1-9).
ONE_PLAYOFF_TEAM_ORDERS = (
    (
        "New England",
        "Cincinnati",
        "Pittsburgh",
        "Denver",
        "Miami",
        "Buffalo",
        "Jacksonville",
        "Los Angeles",
        "Las Vegas",
    ),
    (
        "Washington",
        "Chicago",
        "Minnesota",
        "San Francisco",
        "Atlanta",
        "New York",
        "Philadelphia",
        "Green Bay",
        "Seattle",
    ),
)
THREE_PLAYOFF_TEAMS_ORDERS = (
    (
        "New England",
        "Cincinnati",
        "Miami",
        "Buffalo",
        "Jacksonville",
        "Pittsburgh",
        "Denver",
        "Los Angeles",
        "Las Vegas",
    ),
    (
        "Washington",
        "Chicago",
        "Atlanta",
        "New York",
        "Philadelphia",
        "Minnesota",
        "San Francisco",
        "Green Bay",
        "Seattle",
    ),
)
ONE_PLAYOFF_TEAM_FROM_4_TEAM_DIVISION = _divisional_league(*ONE_PLAYOFF_TEAM_ORDERS)
THREE_PLAYOFF_TEAMS_FROM_4_TEAM_DIVISION = _divisional_league(
    *THREE_PLAYOFF_TEAMS_ORDERS
)
DIVISIONS_CONFIG = SchedulerConfig(
    solver=SolverConfig(phase2_time_limit=SLOW_SOLVE_TIME_LIMIT)
)

# --- A league without divisions: two conferences of nine, 12 weeks, rivalry week

CONFERENCES_WEST = (
    "Ohio State",
    "Notre Dame",
    "UCLA",
    "Washington",
    "Oklahoma",
    "USC",
    "Colorado",
    "Oregon",
    "Michigan",
)
CONFERENCES_EAST = (
    "Texas",
    "Tennessee",
    "Boston College",
    "Arkansas",
    "LSU",
    "Clemson",
    "Georgia",
    "Penn State",
    "Miami",
)
CONFERENCES_OVERALL = (
    "Texas",
    "Tennessee",
    "Notre Dame",
    "Arkansas",
    "Ohio State",
    "Boston College",
    "LSU",
    "UCLA",
    "Washington",
    "Clemson",
    "Oklahoma",
    "Georgia",
    "Penn State",
    "USC",
    "Colorado",
    "Miami",
    "Oregon",
    "Michigan",
)
# Each conference's teams in CONFERENCES_OVERALL's order: ranks 1-9.
CONFERENCES_EAST_RANKED = (
    "Texas",
    "Tennessee",
    "Arkansas",
    "Boston College",
    "LSU",
    "Clemson",
    "Georgia",
    "Penn State",
    "Miami",
)
CONFERENCES_WEST_RANKED = (
    "Notre Dame",
    "Ohio State",
    "UCLA",
    "Washington",
    "Oklahoma",
    "USC",
    "Colorado",
    "Oregon",
    "Michigan",
)
# EASTERN first: conferences order by position, and the pinned models and
# goldens were built with EASTERN as the first conference.
CONFERENCES_LEAGUE = league_from_tables(
    {"EASTERN": CONFERENCES_EAST, "WESTERN": CONFERENCES_WEST},
    CONFERENCES_OVERALL,
    divisions=False,
)
CONFERENCES_RIVALRIES = (
    ("Michigan", "Ohio State"),
    ("USC", "UCLA"),
    ("Washington", "Oregon"),
    ("Notre Dame", "Colorado"),
    ("Oklahoma", "Texas"),
    ("LSU", "Arkansas"),
    ("Georgia", "Tennessee"),
    ("Clemson", "Miami"),
    ("Penn State", "Boston College"),
)
CONFERENCES_AMOUNTS = Phase2Config(
    max_consecutive_home_or_away=3,
    max_consecutive_conference_home_or_away=2,
    opening_nonconference_weeks=3,
    require_home_balance_per_six_weeks=True,
    require_home_away_streak_caps=False,
    require_mixed_home_away_at_season_ends=False,
)
CONFERENCES_CONFIG = SchedulerConfig(
    league=LeagueConfig(weeks=12),
    phase1=Phase1Config(difficulty_slope=0.0),
    solver=SolverConfig(phase2_time_limit=SLOW_SOLVE_TIME_LIMIT),
    phase2=CONFERENCES_AMOUNTS,
    rivalries=RivalriesConfig(pairs=CONFERENCES_RIVALRIES, rotate_home_by_season=True),
)
NO_ROTATION_CONFIG = replace(
    CONFERENCES_CONFIG,
    rivalries=replace(CONFERENCES_CONFIG.rivalries, rotate_home_by_season=False),
)

# --- What each case's schedule must hold, worked out by hand -------------------

# The divisional leagues' amounts: DIVISIONS_CONFIG runs the defaults, the
# values tests/integration/data/divisions.scheduler.toml sets; copied from it.
DIVISIONS_HOME_AWAY = HomeAwayRules(
    max_consecutive_home_or_away=3,
    home_balance=SixWeekHomeBalance(min_home_per_six_weeks=2, max_home_per_six_weeks=4),
    require_mixed_home_away_at_season_ends=True,
    streak_caps=StreakCaps(
        max_three_game_home_away_streaks=1,
        max_teams_with_home_streak=9,
        max_teams_with_away_streak=3,
    ),
    max_consecutive_conference_home_or_away=0,
    opening_nonconference_weeks=0,
)
DIVISIONS_RULES = DivisionalRules(
    max_consecutive_divisional=3,
    max_three_game_divisional_streaks=1,
    max_non_interleaved_divisional_opponents=2,
    max_teams_divisional_weeks_1_and_2=4,
    five_team_max_divisional_in_9=6,
    four_team_max_divisional_in_7=4,
    five_team_max_divisional_first_5=3,
    five_team_max_divisional_first_6=4,
    five_team_max_divisional_first_8=5,
    five_team_max_divisional_first_10=6,
    four_team_max_divisional_first_4=2,
    four_team_max_divisional_first_8=3,
    four_team_max_divisional_first_10=4,
    four_team_max_teams_open_divisional_pair=1,
    five_team_max_teams_open_divisional_pair=2,
    max_teams_with_divisional_streak=6,
    max_teams_with_two_bunched_rivals=2,
    max_close_rematches=3,
    require_final_week_divisional=True,
    require_divisional_in_final_two_weeks=True,
)
# Both divisional leagues' division finishes: each division's members in their
# conference's order, the same in both leagues.
DIVISION_FINISH = (
    ("New England", "Miami", "Buffalo", "Jacksonville"),
    ("Cincinnati", "Pittsburgh", "Denver", "Los Angeles", "Las Vegas"),
    ("Washington", "Atlanta", "New York", "Philadelphia"),
    ("Chicago", "Minnesota", "San Francisco", "Green Bay", "Seattle"),
)
# Places 1-4 meet the same places of both other-conference divisions; the two
# 5th places meet each other.
DIVISIONAL_SAME_PLACE_PAIRS = metro_pairs(
    (
        ("New England", "Washington"),
        ("New England", "Chicago"),
        ("Miami", "Atlanta"),
        ("Miami", "Minnesota"),
        ("Buffalo", "New York"),
        ("Buffalo", "San Francisco"),
        ("Jacksonville", "Philadelphia"),
        ("Jacksonville", "Green Bay"),
        ("Cincinnati", "Washington"),
        ("Cincinnati", "Chicago"),
        ("Pittsburgh", "Atlanta"),
        ("Pittsburgh", "Minnesota"),
        ("Denver", "New York"),
        ("Denver", "San Francisco"),
        ("Los Angeles", "Philadelphia"),
        ("Los Angeles", "Green Bay"),
        ("Las Vegas", "Seattle"),
    )
)
FOUR_TEAM_DIVISIONS = (*_DIVISIONS["AFC_EAST"], *_DIVISIONS["NFC_EAST"])
FIVE_TEAM_DIVISIONS = (*_DIVISIONS["AFC_WEST"], *_DIVISIONS["NFC_WEST"])
# Of 16 weeks, a 4-team division's team plays its 3 rivals twice, the other 5
# conference teams once and 5 non-conference games; a 5-team division's plays
# 4 twice, 4 once and 4 non-conference. Either way, as many conference games
# outside the division as non-conference ones.
DIVISIONAL_LEAGUE_GAMES = {
    **dict.fromkeys(FOUR_TEAM_DIVISIONS, 5),
    **dict.fromkeys(FIVE_TEAM_DIVISIONS, 4),
}
DIVISIONS_EXPECTED = Expected(
    weeks=16,
    conferences=frozenset(
        {
            frozenset((*_DIVISIONS["AFC_EAST"], *_DIVISIONS["AFC_WEST"])),
            frozenset((*_DIVISIONS["NFC_EAST"], *_DIVISIONS["NFC_WEST"])),
        }
    ),
    conference_games=DIVISIONAL_LEAGUE_GAMES,
    nonconference_games=DIVISIONAL_LEAGUE_GAMES,
    rivalries=frozenset(),
    rival_hosts=None,
    home_away=DIVISIONS_HOME_AWAY,
    divisions=Divisions(
        finish=DIVISION_FINISH,
        same_place_pairs=DIVISIONAL_SAME_PLACE_PAIRS,
        final_week_games=8,  # two per division; a 5-team division strands one
        rules=DIVISIONS_RULES,
    ),
)

# The conference league's amounts, as CONFERENCES_AMOUNTS sets them; the
# values tests/integration/data/conferences.scheduler.toml sets, copied from it.
CONFERENCES_HOME_AWAY = HomeAwayRules(
    max_consecutive_home_or_away=3,
    home_balance=SixWeekHomeBalance(min_home_per_six_weeks=2, max_home_per_six_weeks=4),
    require_mixed_home_away_at_season_ends=False,
    streak_caps=None,
    max_consecutive_conference_home_or_away=2,
    opening_nonconference_weeks=3,
)
FIRST_LISTED_RIVALS = frozenset(first for first, _ in CONFERENCES_RIVALRIES)
SECOND_LISTED_RIVALS = frozenset(second for _, second in CONFERENCES_RIVALRIES)
# Of 12 weeks, every team plays the other 8 conference teams once and 4
# non-conference games. With rotation off, either rival may host.
CONFERENCES_NO_ROTATION_EXPECTED = Expected(
    weeks=12,
    conferences=frozenset({frozenset(CONFERENCES_EAST), frozenset(CONFERENCES_WEST)}),
    conference_games=dict.fromkeys(CONFERENCES_OVERALL, 8),
    nonconference_games=dict.fromkeys(CONFERENCES_OVERALL, 4),
    rivalries=metro_pairs(CONFERENCES_RIVALRIES),
    rival_hosts=None,
    home_away=CONFERENCES_HOME_AWAY,
    divisions=None,
)
# The first-listed rival hosts in even seasons, the second in odd.
CONFERENCES_EVEN_EXPECTED = replace(
    CONFERENCES_NO_ROTATION_EXPECTED, rival_hosts=FIRST_LISTED_RIVALS
)
CONFERENCES_ODD_EXPECTED = replace(
    CONFERENCES_NO_ROTATION_EXPECTED, rival_hosts=SECOND_LISTED_RIVALS
)


@dataclass(frozen=True)
class LeagueCase:
    """A league, its rules, the season to schedule and what the schedule must
    hold."""

    id: str
    league: League
    config: SchedulerConfig
    season: int
    expected: Expected
    seed: int | None = None  # None: a random seed, printed with the solve


LEAGUE_CASES = (
    LeagueCase(
        "one-playoff-team-from-4-team-division",
        ONE_PLAYOFF_TEAM_FROM_4_TEAM_DIVISION,
        DIVISIONS_CONFIG,
        2048,
        DIVISIONS_EXPECTED,
    ),
    LeagueCase(
        "three-playoff-teams-from-4-team-division",
        THREE_PLAYOFF_TEAMS_FROM_4_TEAM_DIVISION,
        DIVISIONS_CONFIG,
        2048,
        DIVISIONS_EXPECTED,
    ),
    LeagueCase(
        "conferences-even-season",
        CONFERENCES_LEAGUE,
        CONFERENCES_CONFIG,
        2028,
        CONFERENCES_EVEN_EXPECTED,
        seed=7,
    ),
    LeagueCase(
        "conferences-odd-season",
        CONFERENCES_LEAGUE,
        CONFERENCES_CONFIG,
        2029,
        CONFERENCES_ODD_EXPECTED,
        seed=7,
    ),
    LeagueCase(
        "conferences-no-rotation",
        CONFERENCES_LEAGUE,
        NO_ROTATION_CONFIG,
        2029,
        CONFERENCES_NO_ROTATION_EXPECTED,
        seed=7,
    ),
)
CASE_BY_ID = {case.id: case for case in LEAGUE_CASES}
# One case per distinct league, for the phase-1 (matchup) tests.
MATCHUP_CASES = LEAGUE_CASES[:3]


@dataclass(frozen=True)
class Solved:
    case: LeagueCase
    result: SchedulerResult

    @property
    def league(self) -> League:
        return self.case.league

    @property
    def config(self) -> SchedulerConfig:
        return self.case.config

    @property
    def schedule(self) -> Schedule:
        return self.result.schedule


_SOLVED_FIXTURES = frozenset(
    {"solved", "solved_even_season", "solved_odd_season", "solved_no_rotation"}
)


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


def pytest_collection_modifyitems(config, items):
    """Mark solver-backed tests (those that build a schedule) as `slow`."""
    for item in items:
        if _SOLVED_FIXTURES & set(getattr(item, "fixturenames", ())):
            item.add_marker(pytest.mark.slow)


_solve_cache: dict[str, Solved] = {}


def solve_and_report(case: LeagueCase, tmp_path_factory) -> Solved:
    """Solve `case` once (cached) and write its report."""
    if case.id not in _solve_cache:
        seed = case.seed if case.seed is not None else random.randint(0, 1_000_000)
        print(f"\n{case.id}: scheduler seed {seed}")
        result = get_scheduler()(
            league=case.league,
            seed=seed,
            scheduler_config=case.config,
            season=case.season,
        )
        _solve_cache[case.id] = Solved(case, result)
        report = build_schedule_report(
            schedule=result.schedule,
            matchup_plan=result.matchup_plan,
            league=case.league,
            seed=seed,
            config_path=Path("test-config.toml"),
            elapsed_time_seconds=0.0,
            difficulty_slope=case.config.phase1.difficulty_slope,
            random_nonconference=case.config.phase1.random_nonconference,
        )
        report_path = tmp_path_factory.mktemp("schedule_report") / f"{case.id}.html"
        HtmlReportWriter(str(report_path), league_name=case.id).write(report)
        print(f"Schedule report: {report_path}")
    return _solve_cache[case.id]


@pytest.fixture(params=LEAGUE_CASES, ids=lambda case: case.id, scope="session")
def league_case(request) -> LeagueCase:
    return request.param


@pytest.fixture(params=MATCHUP_CASES, ids=lambda case: case.id, scope="session")
def matchup_case(request) -> LeagueCase:
    return request.param


@pytest.fixture(scope="session")
def solved(league_case: LeagueCase, tmp_path_factory) -> Solved:
    return solve_and_report(league_case, tmp_path_factory)


@pytest.fixture(scope="session")
def solved_even_season(tmp_path_factory) -> Solved:
    return solve_and_report(CASE_BY_ID["conferences-even-season"], tmp_path_factory)


@pytest.fixture(scope="session")
def solved_odd_season(tmp_path_factory) -> Solved:
    return solve_and_report(CASE_BY_ID["conferences-odd-season"], tmp_path_factory)


@pytest.fixture(scope="session")
def solved_no_rotation(tmp_path_factory) -> Solved:
    return solve_and_report(CASE_BY_ID["conferences-no-rotation"], tmp_path_factory)
