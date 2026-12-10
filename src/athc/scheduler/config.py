from __future__ import annotations

import math
import tomllib
from collections.abc import Callable, Mapping
from dataclasses import Field, dataclass, field, fields
from os import PathLike
from pathlib import Path
from typing import Any, Final, Literal

from athc.config import league_dir
from athc.errors import (
    TOML_NOT_UTF8,
    ConfigFileError,
    dotted,
    invalid,
    invalid_section,
    missing_reason,
    reason_of,
    toml_reason,
    unknown_names,
)
from athc.scheduler.domain.league import (
    TEAMS_PER_CONFERENCE,
    League,
    RivalryPair,
    Team,
    lookup_team,
)

StrPath = str | PathLike[str]

# `[renames.<season>]` tables: the upcoming season -> each renamed team's
# previous name -> its new name.
type Renames = Mapping[int, Mapping[str, str]]

SCHEDULER_RULES_FILE = "scheduler.toml"  # in the league folder
DEFAULT_WEEKS = 16  # regular-season weeks when the rules file sets none

# Scheduler tunables; overridable in scheduler.toml (missing -> these).
# Both phases run multithreaded (interleave_search) and stop on deterministic
# time, not wall-clock seconds.
DEFAULT_PHASE1_TIME_LIMIT = 120.0  # phase-1 (matchup) solve, deterministic time
DEFAULT_PHASE2_TIME_LIMIT = 300.0  # phase-2 (week-placement) solve, deterministic time
DEFAULT_DIFFICULTY_SLOPE = 2.5  # difficulty tilt on the 1-9 conference scale

# Parallel search width for both phases: a worker count, or "auto" for this
# machine's fast threads minus two (see cpu.py). CP-SAT interleave search is
# reproducible only at a FIXED worker count -- the result changes with the count
# -- so the same seed gives the same matchups and schedule only at the same
# count. "auto" therefore varies by machine; the report shows the count used,
# and setting that number reproduces the schedule anywhere. Not CLI-overridable.
AUTO_WORKERS: Final = "auto"
type SolverWorkers = int | Literal["auto"]
DEFAULT_SOLVER_WORKERS: SolverWorkers = AUTO_WORKERS


@dataclass(frozen=True, slots=True)
class LeagueConfig:
    """League shape the league files do not carry."""

    weeks: int = DEFAULT_WEEKS


@dataclass(frozen=True, slots=True)
class SolverConfig:
    phase1_time_limit: float = DEFAULT_PHASE1_TIME_LIMIT
    phase2_time_limit: float = DEFAULT_PHASE2_TIME_LIMIT
    solver_workers: SolverWorkers = DEFAULT_SOLVER_WORKERS


@dataclass(frozen=True, slots=True)
class Phase1Config:
    """Phase-1 (matchup) settings: the difficulty line's slope, or random
    non-conference games from the run's seed instead of the line."""

    difficulty_slope: float = DEFAULT_DIFFICULTY_SLOPE
    random_nonconference: bool = False


@dataclass(frozen=True, slots=True)
class Phase2Config:
    """Phase-2 (week-placement) rule amounts and toggles; defaults are the
    current values. The rules themselves and league/conference sizes are fixed.
    """

    # Home/away sequencing
    max_consecutive_home_or_away: int = 3
    min_home_per_six_weeks: int = 2
    max_home_per_six_weeks: int = 4
    max_three_game_home_away_streaks: int = 1
    # Conference-sequence streak cap (0 = off): along a team's conference games,
    # ignoring non-conference games between them.
    max_consecutive_conference_home_or_away: int = 0
    # Weeks 1..N hold no same-conference game (0 = off).
    opening_nonconference_weeks: int = 0
    # NFL-pattern home/away rules; a league without them turns these off.
    require_home_balance_per_six_weeks: bool = True
    require_home_away_streak_caps: bool = True
    require_mixed_home_away_at_season_ends: bool = True
    # Divisional sequencing
    max_consecutive_divisional: int = 3
    max_three_game_divisional_streaks: int = 1
    max_non_interleaved_divisional_opponents: int = 2
    max_teams_divisional_weeks_1_and_2: int = 4
    # Divisional density (max divisional games within a span of weeks)
    five_team_max_divisional_in_9: int = 6
    four_team_max_divisional_in_7: int = 4
    # Divisional front-load caps (max divisional games in the first N weeks)
    five_team_max_divisional_first_5: int = 3
    five_team_max_divisional_first_6: int = 4
    five_team_max_divisional_first_8: int = 5
    five_team_max_divisional_first_10: int = 6
    four_team_max_divisional_first_4: int = 2
    four_team_max_divisional_first_8: int = 3
    four_team_max_divisional_first_10: int = 4
    # Cap on teams opening weeks 1-2 both divisional (a divisional pair), by size.
    four_team_max_teams_open_divisional_pair: int = 1
    five_team_max_teams_open_divisional_pair: int = 2
    # League-wide caps (prevent per-team rules piling up across teams)
    max_teams_with_home_streak: int = 9
    max_teams_with_away_streak: int = 3
    max_teams_with_divisional_streak: int = 6
    max_teams_with_two_bunched_rivals: int = 2
    max_close_rematches: int = 3
    # Soft objective: penalize each metric outside its NFL-typical band [lo, hi],
    # weighted by rarity (1/scaled-SD). Bands are the NFL per-season spread scaled
    # to an 18-team league (teams x18/32, rematches x26/48). The hard caps above stay as
    # backstops. See docs/research/cpsat-rule-patterns.md.
    soft_home_streak_lo: int = 5
    soft_home_streak_hi: int = 7
    soft_home_streak_weight: int = 155
    soft_away_streak_lo: int = 0
    soft_away_streak_hi: int = 4
    soft_away_streak_weight: int = 115
    soft_divisional_streak_lo: int = 2
    soft_divisional_streak_hi: int = 6
    soft_divisional_streak_weight: int = 109
    soft_four_team_frontload_lo: int = 3
    soft_four_team_frontload_hi: int = 5
    soft_four_team_frontload_weight: int = 111
    soft_five_team_frontload_lo: int = 2
    soft_five_team_frontload_hi: int = 5
    soft_five_team_frontload_weight: int = 68
    soft_non_interleaved_lo: int = 0
    soft_non_interleaved_hi: int = 3
    soft_non_interleaved_weight: int = 116
    soft_close_rematches_lo: int = 0
    soft_close_rematches_hi: int = 2
    soft_close_rematches_weight: int = 215
    soft_open_weeks_1_2_lo: int = 0
    soft_open_weeks_1_2_hi: int = 4
    soft_open_weeks_1_2_weight: int = 100
    # Season ending
    require_final_week_divisional: bool = True
    require_divisional_in_final_two_weeks: bool = True


@dataclass(frozen=True, slots=True)
class RivalriesConfig:
    """Final-week rivalry pairs, as listed (first hosts in even seasons)."""

    pairs: tuple[tuple[str, str], ...] = ()
    rotate_home_by_season: bool = True


@dataclass(frozen=True, slots=True)
class SchedulerConfig:
    league: LeagueConfig = field(default_factory=LeagueConfig)
    solver: SolverConfig = field(default_factory=SolverConfig)
    phase1: Phase1Config = field(default_factory=Phase1Config)
    phase2: Phase2Config = field(default_factory=Phase2Config)
    rivalries: RivalriesConfig = field(default_factory=RivalriesConfig)
    renames: Renames = field(default_factory=dict)
    # The scheduler.toml these came from (or would have), so the checks that
    # need the league too can name it; where a value came from is not a value.
    source: Path | None = field(default=None, compare=False)


def scheduler_rules_path(league: str) -> Path:
    """The league's scheduler tunables file, `scheduler.toml` in its league folder
    (may not exist; values then default). LeagueError when the league has no
    folder."""
    return league_dir(league) / SCHEDULER_RULES_FILE


def load_scheduler_config(path: StrPath, *, required: bool = True) -> SchedulerConfig:
    """Read scheduler tunables from `path`, defaulting any absent key. A missing
    file errors when `required`, else gives every default (the league's rules
    file is optional). Invalid TOML errors; so do the unknown sections and keys
    and the bad values, one ConfigFileError with a line each: names first,
    each in file order."""
    resolved = Path(path)
    if not resolved.is_file():
        if required:
            raise ConfigFileError(missing_reason(resolved), resolved)
        return SchedulerConfig(source=resolved)
    try:
        data = tomllib.loads(resolved.read_text(encoding="utf-8-sig"))
    except OSError as error:
        raise ConfigFileError(reason_of(error), resolved) from error
    except UnicodeDecodeError as error:
        raise ConfigFileError(TOML_NOT_UTF8, resolved) from error
    except tomllib.TOMLDecodeError as error:
        raise ConfigFileError(toml_reason(error), resolved) from error
    # A misspelled or retired section or key would otherwise leave its settings
    # at the defaults without a word.
    names = _unknown_names(data)
    bad: list[str] = []
    parts: dict[str, Any] = {}
    for name, value in data.items():  # file order
        if name == _RENAMES:
            parts[name] = _renames(value, bad)
        elif name in _PARSERS and not isinstance(value, Mapping):
            bad.append(invalid(name, value))
        elif name in _PARSERS:
            parts[name] = _SECTIONS[name](**_section(value, name, bad))
    if names or bad:
        raise ConfigFileError(names + bad, resolved)
    return SchedulerConfig(source=resolved, **parts)


def _number(value: object) -> float | None:
    """A finite number: TOML's nan and inf would reach the solver's rounding
    and its time limits."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _positive_number(value: object) -> float | None:
    # A solver budget of 0 or less finds nothing; say so before any solve.
    number = _number(value)
    return number if number is not None and number > 0 else None


def _flag(value: object) -> bool | None:
    return value if isinstance(value, bool) else None


def _whole(value: object) -> int | None:
    # TOML's true and false are not numbers here, though Python's bool is an int.
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _not_negative(value: object) -> int | None:
    count = _whole(value)
    return count if count is not None and count >= 0 else None


def _workers(value: object) -> SolverWorkers | None:
    if value == AUTO_WORKERS:
        return AUTO_WORKERS
    count = _whole(value)
    return count if count is not None and count >= 1 else None


def _weeks(value: object) -> int | None:
    weeks = _whole(value)
    return weeks if weeks is not None and weeks > 0 and weeks % 2 == 0 else None


def _pairs(value: object) -> tuple[tuple[str, str], ...] | None:
    """A list of pairs of two different team names, each name stripped."""
    if not isinstance(value, list):
        return None
    pairs: list[tuple[str, str]] = []
    for entry in value:
        if not isinstance(entry, list) or len(entry) != 2:
            return None
        if not all(isinstance(name, str) and name.strip() for name in entry):
            return None
        first, second = (name.strip() for name in entry)
        if first == second:
            return None
        pairs.append((first, second))
    return tuple(pairs)


# 0 turns these off, so they take 0 or more; every other phase-2 count is any
# whole number.
_NON_NEGATIVE_PHASE2_KEYS = frozenset(
    {"max_consecutive_conference_home_or_away", "opening_nonconference_weeks"}
)


def _phase2_parser(field_: Field[Any]) -> Callable[[object], Any]:
    if isinstance(field_.default, bool):
        return _flag
    return _not_negative if field_.name in _NON_NEGATIVE_PHASE2_KEYS else _whole


# Each section scheduler.toml may hold: its keys, each with the parser that
# gives its value (None for a bad one), and the dataclass the values fill; a
# missing key keeps the dataclass default. `[renames]` holds one
# `[renames.<season>]` section per season, keyed by team names.
_PARSERS: Final[Mapping[str, Mapping[str, Callable[[object], Any]]]] = {
    "league": {"weeks": _weeks},
    "solver": {
        "phase1_time_limit": _positive_number,
        "phase2_time_limit": _positive_number,
        "solver_workers": _workers,
    },
    "phase1": {"difficulty_slope": _number, "random_nonconference": _flag},
    "phase2": {f.name: _phase2_parser(f) for f in fields(Phase2Config)},
    # Without `pairs` there are no rivalries.
    "rivalries": {"pairs": _pairs, "rotate_home_by_season": _flag},
}
_SECTIONS: Final[Mapping[str, Callable[..., Any]]] = {
    "league": LeagueConfig,
    "solver": SolverConfig,
    "phase1": Phase1Config,
    "phase2": Phase2Config,
    "rivalries": RivalriesConfig,
}
_RENAMES = "renames"


def _unknown_names(data: Mapping[str, Any]) -> list[str]:
    """Each unknown section and key of scheduler.toml, in file order: a known
    section's own names where the section stands."""
    out: list[str] = []
    for name, value in data.items():
        if name == _RENAMES and isinstance(value, Mapping):
            for season, table in value.items():
                if not _is_season(season):
                    out.extend(unknown_names({season: table}, (), name))
        elif name in _PARSERS and isinstance(value, Mapping):
            out.extend(unknown_names(value, _PARSERS[name], name))
        elif name not in _PARSERS and name != _RENAMES:
            out.extend(unknown_names({name: value}, ()))
    return out


def _is_season(key: str) -> bool:
    # isdecimal, not isdigit: a Unicode digit such as "²" is no year.
    return key.isdecimal()


def _section(table: Mapping[str, Any], name: str, bad: list[str]) -> dict[str, Any]:
    """One section's values by key, in file order; each bad value goes to
    `bad` and unknown keys are left out."""
    parsers = _PARSERS[name]
    values: dict[str, Any] = {}
    for key, value in table.items():
        parse = parsers.get(key)
        if parse is None:
            continue
        parsed = parse(value)
        if parsed is None:
            bad.append(invalid(key, value, name))
        else:
            values[key] = parsed
    return values


def _renames(value: object, bad: list[str]) -> dict[int, dict[str, str]]:
    """`[renames.<season>]` sections: each key a previous team name, each value
    the team's name in that season. A section with a blank name, a team
    renamed to itself, a team listed twice or two teams given one name is
    invalid as a whole; a value that is not a name is invalid itself."""
    if not isinstance(value, Mapping):
        bad.append(invalid(_RENAMES, value))
        return {}
    renames: dict[int, dict[str, str]] = {}
    for season, table in value.items():
        if not _is_season(season):
            continue  # an unknown section
        if not isinstance(table, Mapping):
            bad.append(invalid(season, table, _RENAMES))
            continue
        name = dotted(_RENAMES, season)
        start = len(bad)
        entries: dict[str, str] = {}
        whole = False
        for key, new_name in table.items():
            if not isinstance(new_name, str):
                bad.append(invalid(key, new_name, name))
                continue
            old, new = key.strip(), new_name.strip()
            if (
                not (old and new)
                or new == old
                or old in entries
                or new in entries.values()
            ):
                whole = True
            entries[old] = new
        if whole:
            bad.insert(start, invalid_section(name))
        renames[int(season)] = entries
    return renames


# --- Checks that need both the rules and the league --------------------------

MAX_NONCONFERENCE_GAMES = TEAMS_PER_CONFERENCE  # each other-conference team once


def check_league_fit(
    league: League, config: SchedulerConfig
) -> tuple[RivalryPair, ...]:
    """Every check of the rules that needs the league too: `check_weeks`,
    `check_opening_weeks`, `check_streak_caps`, then `resolve_rivalries`, whose
    pairs it returns. One ConfigFileError with a line for each that fails,
    before any solve."""
    weeks = config.league.weeks
    opening = config.phase2.opening_nonconference_weeks
    problems: list[str] = []
    rivalries: tuple[RivalryPair, ...] = ()
    try:
        check_weeks(league, weeks)
    except ConfigFileError as error:
        problems.extend(error.errors)
    try:
        check_opening_weeks(league, weeks, opening)
    except ConfigFileError as error:
        problems.extend(error.errors)
    try:
        check_streak_caps(league, config.phase2)
    except ConfigFileError as error:
        problems.extend(error.errors)
    try:
        rivalries = resolve_rivalries(league, config.rivalries)
    except ConfigFileError as error:
        problems.extend(error.errors)
    if problems:
        raise ConfigFileError(problems, config.source)
    return rivalries


def check_weeks(league: League, weeks: int, *, path: Path | None = None) -> None:
    """`weeks` must be even and fit every team: more than its structural games,
    at most those plus one game against each other-conference team."""
    fits = all(
        (structural := league.structural_games(team))
        < weeks
        <= structural + MAX_NONCONFERENCE_GAMES
        for team in league.teams
    )
    if weeks <= 0 or weeks % 2 or not fits:
        raise ConfigFileError(invalid("weeks", weeks, "league"), path)


def check_opening_weeks(
    league: League, weeks: int, opening_weeks: int, *, path: Path | None = None
) -> None:
    """The weeks after the opening non-conference weeks must hold every
    same-conference game (a 9-team conference fits at most 4 a week)."""
    if opening_weeks == 0:
        return
    same_conference = sum(league.structural_games(t) for t in league.teams) // 2
    per_week = sum(TEAMS_PER_CONFERENCE // 2 for _ in league.conferences)
    if (weeks - opening_weeks) * per_week < same_conference:
        raise ConfigFileError(
            invalid("opening_nonconference_weeks", opening_weeks, "phase2"), path
        )


def check_streak_caps(
    league: League, phase2: Phase2Config, *, path: Path | None = None
) -> None:
    """A league with divisions needs `require_home_away_streak_caps`: phase 2's
    soft objective reads the streak flags those caps make."""
    if league.has_divisions and not phase2.require_home_away_streak_caps:
        raise ConfigFileError(
            invalid("require_home_away_streak_caps", False, "phase2"), path
        )


def resolve_rivalries(
    league: League, rivalries: RivalriesConfig, *, path: Path | None = None
) -> tuple[RivalryPair, ...]:
    """Turn the listed name pairs into teams, in listed order: every team once,
    exactly one cross-conference pair (each conference strands one team)."""
    if not rivalries.pairs:
        return ()
    bad = ConfigFileError(invalid("pairs", list(rivalries.pairs), "rivalries"), path)
    if len(rivalries.pairs) != len(league.teams) // 2:
        raise bad
    pairs: list[RivalryPair] = []
    seen: list[Team] = []
    for first, second in rivalries.pairs:
        try:
            teams = (
                lookup_team(league.teams, first),
                lookup_team(league.teams, second),
            )
        except ValueError as error:
            raise bad from error
        if any(team in seen for team in teams):
            raise bad
        seen.extend(teams)
        pairs.append(teams)
    if sum(1 for a, b in pairs if a.conference != b.conference) != 1:
        raise bad
    return tuple(pairs)
