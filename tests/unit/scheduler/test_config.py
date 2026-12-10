from __future__ import annotations

import textwrap
from dataclasses import asdict
from pathlib import Path
from typing import Any

import pytest

from athc.config import LeagueError
from athc.errors import ConfigFileError
from athc.scheduler import config
from athc.scheduler.config import (
    LeagueConfig,
    Phase2Config,
    RivalriesConfig,
    SchedulerConfig,
    check_league_fit,
    check_opening_weeks,
    check_weeks,
    load_scheduler_config,
    resolve_rivalries,
    scheduler_rules_path,
)
from athc.scheduler.domain.league import lookup_team
from tests.conftest import FILE_NOT_FOUND, ROOT, shipped_files, shipped_id

from .conftest import (
    CONFERENCES_LEAGUE,
    CONFERENCES_RIVALRIES,
    ONE_PLAYOFF_TEAM_FROM_4_TEAM_DIVISION,
)

LEAGUE = "divisions"  # the test league's name

# Every shipped scheduler rules file.
SHIPPED_RULES = shipped_files("*/scheduler.toml")

# Every [phase2] default, written out by hand.
PHASE2_DEFAULTS = {
    "max_consecutive_home_or_away": 3,
    "min_home_per_six_weeks": 2,
    "max_home_per_six_weeks": 4,
    "max_three_game_home_away_streaks": 1,
    "max_consecutive_conference_home_or_away": 0,
    "opening_nonconference_weeks": 0,
    "require_home_balance_per_six_weeks": True,
    "require_home_away_streak_caps": True,
    "require_mixed_home_away_at_season_ends": True,
    "max_consecutive_divisional": 3,
    "max_three_game_divisional_streaks": 1,
    "max_non_interleaved_divisional_opponents": 2,
    "max_teams_divisional_weeks_1_and_2": 4,
    "five_team_max_divisional_in_9": 6,
    "four_team_max_divisional_in_7": 4,
    "five_team_max_divisional_first_5": 3,
    "five_team_max_divisional_first_6": 4,
    "five_team_max_divisional_first_8": 5,
    "five_team_max_divisional_first_10": 6,
    "four_team_max_divisional_first_4": 2,
    "four_team_max_divisional_first_8": 3,
    "four_team_max_divisional_first_10": 4,
    "four_team_max_teams_open_divisional_pair": 1,
    "five_team_max_teams_open_divisional_pair": 2,
    "max_teams_with_home_streak": 9,
    "max_teams_with_away_streak": 3,
    "max_teams_with_divisional_streak": 6,
    "max_teams_with_two_bunched_rivals": 2,
    "max_close_rematches": 3,
    "soft_home_streak_lo": 5,
    "soft_home_streak_hi": 7,
    "soft_home_streak_weight": 155,
    "soft_away_streak_lo": 0,
    "soft_away_streak_hi": 4,
    "soft_away_streak_weight": 115,
    "soft_divisional_streak_lo": 2,
    "soft_divisional_streak_hi": 6,
    "soft_divisional_streak_weight": 109,
    "soft_four_team_frontload_lo": 3,
    "soft_four_team_frontload_hi": 5,
    "soft_four_team_frontload_weight": 111,
    "soft_five_team_frontload_lo": 2,
    "soft_five_team_frontload_hi": 5,
    "soft_five_team_frontload_weight": 68,
    "soft_non_interleaved_lo": 0,
    "soft_non_interleaved_hi": 3,
    "soft_non_interleaved_weight": 116,
    "soft_close_rematches_lo": 0,
    "soft_close_rematches_hi": 2,
    "soft_close_rematches_weight": 215,
    "soft_open_weeks_1_2_lo": 0,
    "soft_open_weeks_1_2_hi": 4,
    "soft_open_weeks_1_2_weight": 100,
    "require_final_week_divisional": True,
    "require_divisional_in_final_two_weeks": True,
}

# Every setting a rules file without a key gets, written out by hand.
DEFAULTS = {
    "league": {"weeks": 16},
    "solver": {
        "phase1_time_limit": 120.0,
        "phase2_time_limit": 300.0,
        "solver_workers": "auto",
    },
    "phase1": {"difficulty_slope": 2.5, "random_nonconference": False},
    "phase2": PHASE2_DEFAULTS,
    "rivalries": {"pairs": (), "rotate_home_by_season": True},
    "renames": {},
}


def _settings(cfg: SchedulerConfig) -> dict[str, Any]:
    """Every setting as plain values; the file they came from is not one."""
    settings = asdict(cfg)
    del settings["source"]
    return settings


# ---------------------------------------------------------------------------
# Scheduler tunables live in leagues/<league>/scheduler.toml; the league itself
# comes from its .lge files (see test_league_files.py).
# ---------------------------------------------------------------------------


def _league_folder(config_dir: Path, name: str = LEAGUE) -> Path:
    """`leagues/<name>/` under the config dir."""
    folder = config_dir / "leagues" / name
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _load() -> SchedulerConfig:
    """The test league's rules file from its folder; defaults when absent."""
    return load_scheduler_config(scheduler_rules_path(LEAGUE), required=False)


def _write_scheduler_toml(config_dir: Path, body: str) -> Path:
    path = _league_folder(config_dir) / "scheduler.toml"
    path.write_text(textwrap.dedent(body), encoding="utf-8")
    return path


def _write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# load_scheduler_config — scheduler.toml (optional; missing -> defaults)
# ---------------------------------------------------------------------------


def test_load_scheduler_config_reads_values(config_dir: Path) -> None:
    _write_scheduler_toml(
        config_dir,
        """
        [solver]
        phase1_time_limit = 30
        phase2_time_limit = 120
        solver_workers = 12
        [phase1]
        difficulty_slope = 1.5
        random_nonconference = true
        """,
    )
    cfg = _load()
    assert cfg.solver.phase1_time_limit == 30.0
    assert cfg.solver.phase2_time_limit == 120.0
    assert cfg.solver.solver_workers == 12
    assert cfg.phase1.difficulty_slope == 1.5
    assert cfg.phase1.random_nonconference is True


def test_load_scheduler_config_defaults_when_no_file(config_dir: Path) -> None:
    _league_folder(config_dir)  # league exists, scheduler.toml does not
    cfg = _load()
    assert cfg.solver.phase1_time_limit == 120.0
    assert cfg.solver.phase2_time_limit == 300.0
    assert cfg.solver.solver_workers == "auto"
    assert cfg.phase1.difficulty_slope == 2.5
    assert cfg.phase1.random_nonconference is False
    assert asdict(cfg.phase2) == PHASE2_DEFAULTS


def test_load_scheduler_config_defaults_when_keys_missing(config_dir: Path) -> None:
    _write_scheduler_toml(config_dir, "[phase1]\ndifficulty_slope = 2.0\n")
    cfg = _load()
    assert cfg.phase1.difficulty_slope == 2.0
    assert cfg.phase1.random_nonconference is False
    assert cfg.solver.phase2_time_limit == 300.0


def test_load_scheduler_config_errors_on_invalid_value(config_dir: Path) -> None:
    _write_scheduler_toml(config_dir, '[solver]\nphase2_time_limit = "fast"\n')
    with pytest.raises(ConfigFileError):
        _load()


def test_a_large_finite_number_is_accepted(tmp_path: Path) -> None:
    path = _write(tmp_path / "s.toml", "[phase1]\ndifficulty_slope = 1e300\n")
    assert load_scheduler_config(path).phase1.difficulty_slope == 1e300


def test_solver_time_limit_must_be_positive(tmp_path: Path) -> None:
    # One validator for phase1_time_limit and phase2_time_limit, tested once.
    path = _write(tmp_path / "s.toml", "[solver]\nphase2_time_limit = 1\n")
    assert load_scheduler_config(path).solver.phase2_time_limit == 1.0
    _write(path, "[solver]\nphase2_time_limit = 0\n")
    with pytest.raises(ConfigFileError) as exc:
        load_scheduler_config(path)
    assert str(exc.value) == (
        f"{path}: Invalid 'phase2_time_limit=0' in section 'solver'."
    )


def test_load_scheduler_config_errors_on_non_integer_workers(config_dir: Path) -> None:
    # solver_workers is an integer count; a fractional value is invalid.
    _write_scheduler_toml(config_dir, "[solver]\nsolver_workers = 1.5\n")
    with pytest.raises(ConfigFileError):
        _load()


def test_solver_workers_defaults_to_auto(config_dir: Path) -> None:
    _league_folder(config_dir)  # no rules file: every default
    assert _load().solver.solver_workers == "auto"


def test_solver_workers_accepts_auto(config_dir: Path) -> None:
    _write_scheduler_toml(config_dir, '[solver]\nsolver_workers = "auto"\n')
    assert _load().solver.solver_workers == "auto"


def test_solver_workers_accepts_one(config_dir: Path) -> None:
    _write_scheduler_toml(config_dir, "[solver]\nsolver_workers = 1\n")
    assert _load().solver.solver_workers == 1


def test_solver_workers_rejects_zero(config_dir: Path) -> None:
    _write_scheduler_toml(config_dir, "[solver]\nsolver_workers = 0\n")
    with pytest.raises(ConfigFileError, match="solver_workers"):
        _load()


def test_solver_workers_rejects_other_text(config_dir: Path) -> None:
    _write_scheduler_toml(config_dir, '[solver]\nsolver_workers = "Auto"\n')
    with pytest.raises(ConfigFileError, match="solver_workers"):
        _load()


def test_load_scheduler_config_errors_on_invalid_slope(config_dir: Path) -> None:
    _write_scheduler_toml(config_dir, '[phase1]\ndifficulty_slope = "steep"\n')
    with pytest.raises(ConfigFileError):
        _load()


def test_load_scheduler_config_errors_on_invalid_toml(config_dir: Path) -> None:
    _write_scheduler_toml(config_dir, "[solver\nbroken")
    with pytest.raises(ConfigFileError):
        _load()


def test_load_scheduler_config_skips_bom(config_dir: Path) -> None:
    """A UTF-8 byte-order mark (Notepad, Excel) is dropped, not a parse error."""
    path = _league_folder(config_dir) / "scheduler.toml"
    path.write_text("[phase1]\ndifficulty_slope = 2.0\n", encoding="utf-8-sig")
    assert _load().phase1.difficulty_slope == 2.0


def test_load_scheduler_config_reads_phase2_amounts(config_dir: Path) -> None:
    _write_scheduler_toml(
        config_dir,
        """
        [phase2]
        require_final_week_divisional = false
        max_consecutive_divisional = 2
        """,
    )
    cfg = _load()
    assert cfg.phase2.require_final_week_divisional is False
    assert cfg.phase2.max_consecutive_divisional == 2
    # untouched keys keep their defaults
    assert cfg.phase2.require_divisional_in_final_two_weeks is True
    assert cfg.phase2.five_team_max_divisional_in_9 == 6


def test_load_scheduler_config_reads_soft_objective(config_dir: Path) -> None:
    _write_scheduler_toml(
        config_dir,
        """
        [phase2]
        soft_home_streak_lo = 4
        soft_close_rematches_weight = 300
        """,
    )
    cfg = _load()
    assert cfg.phase2.soft_home_streak_lo == 4
    assert cfg.phase2.soft_close_rematches_weight == 300
    # untouched soft keys keep their defaults
    assert cfg.phase2.soft_home_streak_hi == 7
    assert cfg.phase2.soft_open_weeks_1_2_weight == 100


def test_soft_objective_defaults() -> None:
    p = config.Phase2Config()
    assert (
        p.soft_home_streak_lo,
        p.soft_home_streak_hi,
        p.soft_home_streak_weight,
    ) == (
        5,
        7,
        155,
    )
    assert (
        p.soft_close_rematches_lo,
        p.soft_close_rematches_hi,
        p.soft_close_rematches_weight,
    ) == (0, 2, 215)


def test_load_scheduler_config_rejects_unknown_phase2_key(config_dir: Path) -> None:
    path = _write_scheduler_toml(config_dir, "[phase2]\nbogus = 1\n")
    with pytest.raises(ConfigFileError) as exc:
        _load()
    assert str(exc.value) == f"{path}: Unknown key 'bogus' in section 'phase2'."


def test_load_scheduler_config_rejects_unknown_phase1_key(tmp_path: Path) -> None:
    path = _write(tmp_path / "s.toml", "[phase1]\nspread = 2.5\n")
    with pytest.raises(ConfigFileError) as exc:
        load_scheduler_config(path)
    assert str(exc.value) == f"{path}: Unknown key 'spread' in section 'phase1'."


def test_load_scheduler_config_rejects_unknown_solver_key(tmp_path: Path) -> None:
    path = _write(tmp_path / "s.toml", "[solver]\ntime_limit = 600\n")
    with pytest.raises(ConfigFileError) as exc:
        load_scheduler_config(path)
    assert str(exc.value) == (f"{path}: Unknown key 'time_limit' in section 'solver'.")


def test_load_scheduler_config_rejects_unknown_table(tmp_path: Path) -> None:
    path = _write(tmp_path / "s.toml", "[difficulty]\nspread = 2.5\n")
    with pytest.raises(ConfigFileError) as exc:
        load_scheduler_config(path)
    assert str(exc.value) == f"{path}: Unknown section 'difficulty'."


def test_unknown_top_level_key(tmp_path: Path) -> None:
    path = _write(tmp_path / "s.toml", "foo = 1\n")
    with pytest.raises(ConfigFileError) as exc:
        load_scheduler_config(path)
    assert str(exc.value) == f"{path}: Unknown key 'foo'."


def test_load_scheduler_config_errors_on_non_integer_phase2(config_dir: Path) -> None:
    _write_scheduler_toml(config_dir, "[phase2]\nweek_16_divisional_games = 8.5\n")
    with pytest.raises(ConfigFileError):
        _load()


# ---------------------------------------------------------------------------
# path resolution — the rules file sits in the league folder
# ---------------------------------------------------------------------------


def test_scheduler_rules_path_is_named_by_league(config_dir: Path) -> None:
    # The rules file is optional, so this never raises for an existing league --
    # it names the path.
    folder = _league_folder(config_dir)
    assert scheduler_rules_path(LEAGUE) == folder / "scheduler.toml"


def test_scheduler_rules_path_needs_the_league_folder() -> None:
    with pytest.raises(LeagueError, match=f"League '{LEAGUE}' not found"):
        scheduler_rules_path(LEAGUE)


# ---------------------------------------------------------------------------
# [league] weeks
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("weeks", [2, 12])
def test_load_scheduler_config_reads_weeks(config_dir: Path, weeks: int) -> None:
    _write_scheduler_toml(config_dir, f"[league]\nweeks = {weeks}\n")
    assert _load().league.weeks == weeks


def test_weeks_defaults_to_sixteen() -> None:
    assert SchedulerConfig().league.weeks == 16


@pytest.mark.parametrize("weeks", ["11", "0", "'12'"])
def test_load_scheduler_config_rejects_bad_weeks(config_dir: Path, weeks: str) -> None:
    _write_scheduler_toml(config_dir, f"[league]\nweeks = {weeks}\n")
    with pytest.raises(ConfigFileError, match="weeks"):
        _load()


def test_load_scheduler_config_rejects_unknown_league_key(config_dir: Path) -> None:
    _write_scheduler_toml(config_dir, "[league]\nteams = 18\n")
    with pytest.raises(
        ConfigFileError, match="Unknown key 'teams' in section 'league'"
    ):
        _load()


def test_load_scheduler_config_from_explicit_path(tmp_path: Path) -> None:
    path = _write(tmp_path / "other.toml", "[league]\nweeks = 12\n")
    assert load_scheduler_config(path).league.weeks == 12


def test_load_scheduler_config_explicit_path_must_exist(tmp_path: Path) -> None:
    missing = tmp_path / "missing.toml"
    with pytest.raises(ConfigFileError) as exc:
        load_scheduler_config(missing)
    assert str(exc.value) == f"{missing}: {FILE_NOT_FOUND}"
    assert exc.value.path == missing


def test_unknown_key_names_the_section_and_each_key(tmp_path: Path) -> None:
    path = _write(tmp_path / "s.toml", "[league]\nweeks = 12\nbogus = 1\nzap = 2\n")
    with pytest.raises(ConfigFileError) as exc:
        load_scheduler_config(path)
    assert exc.value.errors == [
        f"{path}: Unknown key 'bogus' in section 'league'.",
        f"{path}: Unknown key 'zap' in section 'league'.",
    ]


def test_every_problem_names_first_then_values(tmp_path: Path) -> None:
    path = _write(
        tmp_path / "s.toml",
        "foo = 1\n[league]\nweeks = 11\nbogus = 2\n[phas2]\n"
        "[solver]\nsolver_workers = 0\n",
    )
    with pytest.raises(ConfigFileError) as exc:
        load_scheduler_config(path)
    assert exc.value.errors == [
        f"{path}: Unknown key 'foo'.",
        f"{path}: Unknown key 'bogus' in section 'league'.",
        f"{path}: Unknown section 'phas2'.",
        f"{path}: Invalid 'weeks=11' in section 'league'.",
        f"{path}: Invalid 'solver_workers=0' in section 'solver'.",
    ]


def test_a_bad_rivalry_pair_is_an_invalid_pairs(tmp_path: Path) -> None:
    path = _write(tmp_path / "s.toml", '[rivalries]\npairs = [["A", "B", "C"]]\n')
    with pytest.raises(ConfigFileError) as exc:
        load_scheduler_config(path)
    assert str(exc.value) == f"{path}: Invalid 'pairs' in section 'rivalries'."


def test_cross_checks_name_the_rules_file() -> None:
    rules = Path("scheduler.toml")
    with pytest.raises(ConfigFileError) as exc:
        check_weeks(CONFERENCES_LEAGUE, 8, path=rules)
    assert str(exc.value) == "scheduler.toml: Invalid 'weeks=8' in section 'league'."
    with pytest.raises(ConfigFileError) as exc:
        check_weeks(CONFERENCES_LEAGUE, 11, path=rules)
    assert str(exc.value) == "scheduler.toml: Invalid 'weeks=11' in section 'league'."
    with pytest.raises(ConfigFileError) as exc:
        check_opening_weeks(CONFERENCES_LEAGUE, 12, 4, path=rules)
    assert str(exc.value) == (
        "scheduler.toml: Invalid 'opening_nonconference_weeks=4' in section 'phase2'."
    )
    with pytest.raises(ConfigFileError) as exc:
        resolve_rivalries(
            CONFERENCES_LEAGUE,
            RivalriesConfig(pairs=CONFERENCES_RIVALRIES[:8]),
            path=rules,
        )
    assert str(exc.value) == "scheduler.toml: Invalid 'pairs' in section 'rivalries'."


def test_league_fit_names_every_problem() -> None:
    rules = SchedulerConfig(
        league=LeagueConfig(weeks=8),
        rivalries=RivalriesConfig(pairs=CONFERENCES_RIVALRIES[:8]),
        source=Path("scheduler.toml"),
    )
    with pytest.raises(ConfigFileError) as exc:
        check_league_fit(CONFERENCES_LEAGUE, rules)
    assert exc.value.errors == [
        "scheduler.toml: Invalid 'weeks=8' in section 'league'.",
        "scheduler.toml: Invalid 'pairs' in section 'rivalries'.",
    ]


def test_league_fit_needs_streak_caps_with_divisions() -> None:
    """Checked before phase 1, so a run never solves the matchups first."""
    rules = SchedulerConfig(
        phase2=Phase2Config(require_home_away_streak_caps=False),
        source=Path("scheduler.toml"),
    )
    with pytest.raises(ConfigFileError) as exc:
        check_league_fit(ONE_PLAYOFF_TEAM_FROM_4_TEAM_DIVISION, rules)
    assert exc.value.errors == [
        "scheduler.toml: Invalid 'require_home_away_streak_caps=false' "
        "in section 'phase2'."
    ]


def test_league_fit_allows_streak_caps_off_without_divisions() -> None:
    rules = SchedulerConfig(
        phase2=Phase2Config(require_home_away_streak_caps=False),
        rivalries=RivalriesConfig(pairs=CONFERENCES_RIVALRIES),
    )
    assert check_league_fit(CONFERENCES_LEAGUE, rules)


def test_league_fit_gives_the_rivalry_pairs() -> None:
    rules = SchedulerConfig(rivalries=RivalriesConfig(pairs=CONFERENCES_RIVALRIES))
    pairs = check_league_fit(CONFERENCES_LEAGUE, rules)
    assert [(a.metro, b.metro) for a, b in pairs] == list(CONFERENCES_RIVALRIES)


def test_unknown_team_names_no_list() -> None:
    with pytest.raises(ValueError) as exc:
        lookup_team(CONFERENCES_LEAGUE.teams, "Nowhere")
    assert str(exc.value) == "Unknown team: 'Nowhere'."


def test_load_scheduler_config_bad_toml_names_the_file(tmp_path: Path) -> None:
    path = _write(tmp_path / "bad.toml", "[league\n")
    with pytest.raises(ConfigFileError) as exc:
        load_scheduler_config(path)
    assert str(exc.value).startswith(f"{path}: Invalid TOML: ")


def test_load_scheduler_config_not_utf8_names_the_file(tmp_path: Path) -> None:
    path = tmp_path / "bad.toml"
    path.write_bytes(b"# Montr\xe9al\n")
    with pytest.raises(ConfigFileError) as exc:
        load_scheduler_config(path)
    assert str(exc.value) == f"{path}: Invalid TOML: Not UTF-8."


def test_load_scheduler_config_bad_value_names_the_file(tmp_path: Path) -> None:
    path = _write(tmp_path / "bad.toml", "[phase1]\ndifficulty_slope = 'x'\n")
    with pytest.raises(ConfigFileError) as exc:
        load_scheduler_config(path)
    assert str(exc.value) == (
        f"{path}: Invalid 'difficulty_slope=x' in section 'phase1'."
    )


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ("[league]\nweeks = '12'\n", "Invalid 'weeks=12' in section 'league'."),
        ("[league]\nweeks = 11\n", "Invalid 'weeks=11' in section 'league'."),
        (
            "[solver]\nsolver_workers = 0\n",
            "Invalid 'solver_workers=0' in section 'solver'.",
        ),
        (
            "[phase2]\nrequire_home_away_streak_caps = 1\n",
            "Invalid 'require_home_away_streak_caps=1' in section 'phase2'.",
        ),
        (
            "[phase2]\nopening_nonconference_weeks = -1\n",
            "Invalid 'opening_nonconference_weeks=-1' in section 'phase2'.",
        ),
        (
            '[rivalries]\npairs = [["A", "A"]]\n',
            "Invalid 'pairs' in section 'rivalries'.",
        ),
        (
            '[rivalries]\npairs = "A, B"\n',
            "Invalid 'pairs=A, B' in section 'rivalries'.",
        ),
        (
            "[phase1]\ndifficulty_slope = nan\n",
            "Invalid 'difficulty_slope=nan' in section 'phase1'.",
        ),
        (
            "[solver]\nphase1_time_limit = inf\n",
            "Invalid 'phase1_time_limit=inf' in section 'solver'.",
        ),
    ],
)
def test_a_bad_value_names_its_key_and_section(
    tmp_path: Path, body: str, reason: str
) -> None:
    path = _write(tmp_path / "s.toml", body)
    with pytest.raises(ConfigFileError) as exc:
        load_scheduler_config(path)
    assert str(exc.value) == f"{path}: {reason}"


def test_load_scheduler_config_optional_path_defaults_when_missing(
    tmp_path: Path,
) -> None:
    cfg = load_scheduler_config(tmp_path / "missing.toml", required=False)
    assert _settings(cfg) == DEFAULTS


def test_load_scheduler_config_optional_path_reads_when_present(
    tmp_path: Path,
) -> None:
    path = _write(tmp_path / "rules.toml", "[league]\nweeks = 12\n")
    assert load_scheduler_config(path, required=False).league.weeks == 12


# ---------------------------------------------------------------------------
# [phase2] new keys
# ---------------------------------------------------------------------------


def test_load_scheduler_config_reads_new_phase2_keys(config_dir: Path) -> None:
    _write_scheduler_toml(
        config_dir,
        """
        [phase2]
        max_consecutive_conference_home_or_away = 2
        opening_nonconference_weeks = 3
        require_home_balance_per_six_weeks = false
        require_home_away_streak_caps = false
        require_mixed_home_away_at_season_ends = false
        """,
    )
    phase2 = _load().phase2
    assert phase2.max_consecutive_conference_home_or_away == 2
    assert phase2.opening_nonconference_weeks == 3
    assert phase2.require_home_balance_per_six_weeks is False
    assert phase2.require_home_away_streak_caps is False
    assert phase2.require_mixed_home_away_at_season_ends is False


def test_new_phase2_keys_default_to_divisional_behaviour() -> None:
    phase2 = Phase2Config()
    assert phase2.max_consecutive_conference_home_or_away == 0
    assert phase2.opening_nonconference_weeks == 0
    assert phase2.require_home_balance_per_six_weeks is True
    assert phase2.require_home_away_streak_caps is True
    assert phase2.require_mixed_home_away_at_season_ends is True


@pytest.mark.parametrize(
    "key", ["max_consecutive_conference_home_or_away", "opening_nonconference_weeks"]
)
def test_zero_is_off_and_negative_is_rejected(config_dir: Path, key: str) -> None:
    _write_scheduler_toml(config_dir, f"[phase2]\n{key} = 0\n")
    assert getattr(_load().phase2, key) == 0
    _write_scheduler_toml(config_dir, f"[phase2]\n{key} = -1\n")
    with pytest.raises(ConfigFileError, match=key):
        _load()


# ---------------------------------------------------------------------------
# [rivalries]
# ---------------------------------------------------------------------------


def test_load_scheduler_config_reads_rivalries(config_dir: Path) -> None:
    _write_scheduler_toml(
        config_dir,
        """
        [rivalries]
        rotate_home_by_season = false
        pairs = [[" Michigan ", "Ohio State"], ["USC", "UCLA"]]
        """,
    )
    rivalries = _load().rivalries
    assert rivalries.pairs == (("Michigan", "Ohio State"), ("USC", "UCLA"))
    assert rivalries.rotate_home_by_season is False


def test_rivalries_default_to_none() -> None:
    assert SchedulerConfig().rivalries.pairs == ()
    assert SchedulerConfig().rivalries.rotate_home_by_season is True
    assert RivalriesConfig().rotate_home_by_season is True


@pytest.mark.parametrize(
    "body",
    [
        pytest.param("[rivalries]\nrotate_home_by_season = false\n", id="no-pairs"),
        pytest.param("[rivalries]\npairs = []\n", id="empty"),
    ],
)
def test_rivalries_without_pairs_are_none(config_dir: Path, body: str) -> None:
    _write_scheduler_toml(config_dir, body)
    assert _load().rivalries.pairs == ()


@pytest.mark.parametrize(
    "body",
    [
        pytest.param('[rivalries]\npairs = [["A"]]\n', id="one-name"),
        pytest.param('[rivalries]\npairs = [["A", "B", "C"]]\n', id="three-names"),
        pytest.param('[rivalries]\npairs = [["A", "A"]]\n', id="same-team"),
        pytest.param('[rivalries]\npairs = [["A", " "]]\n', id="blank-name"),
        pytest.param("[rivalries]\npairs = [[1, 2]]\n", id="non-string"),
        pytest.param('[rivalries]\npairs = "A, B"\n', id="not-a-list"),
        pytest.param(
            '[rivalries]\npairs = [["A", "B"]]\nweek = 12\n', id="unknown-key"
        ),
    ],
)
def test_load_scheduler_config_rejects_bad_rivalries(
    config_dir: Path, body: str
) -> None:
    _write_scheduler_toml(config_dir, body)
    with pytest.raises(ConfigFileError, match="rivalries"):
        _load()


# ---------------------------------------------------------------------------
# [renames.<season>] — previous name = new name
# ---------------------------------------------------------------------------


def test_load_scheduler_config_reads_renames(config_dir: Path) -> None:
    _write_scheduler_toml(
        config_dir,
        """
        [renames.2048]
        Baltimore = "Los Angeles"
        [renames.2049]
        "Los Angeles" = " Baltimore "
        Seattle = "Detroit"
        """,
    )
    assert _load().renames == {
        2048: {"Baltimore": "Los Angeles"},
        2049: {"Los Angeles": "Baltimore", "Seattle": "Detroit"},
    }


def test_renames_default_to_none() -> None:
    assert SchedulerConfig().renames == {}


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ("renames = 1\n", "Invalid 'renames=1'."),
        ("[renames]\nabc = 1\n", "Unknown key 'abc' in section 'renames'."),
        ('[renames.abc]\nA = "B"\n', "Unknown section 'renames.abc'."),
        ('[renames.20x8]\nA = "B"\n', "Unknown section 'renames.20x8'."),
        ('[renames]\n2048 = "x"\n', "Invalid '2048=x' in section 'renames'."),
        ("[renames.2048]\nA = 1\n", "Invalid 'A=1' in section 'renames.2048'."),
        ('[renames.2048]\nA = " "\n', "Invalid section 'renames.2048'."),
        ('[renames.2048]\n" " = "B"\n', "Invalid section 'renames.2048'."),
        ('[renames.2048]\nA = "A"\n', "Invalid section 'renames.2048'."),
        ('[renames.2048]\n"A " = "B"\nA = "C"\n', "Invalid section 'renames.2048'."),
        # A Unicode digit passes str.isdigit but is no year.
        ('[renames."²"]\nA = "B"\n', "Unknown section 'renames.²'."),
        ('[renames.2048]\nA = "C"\nB = "C"\n', "Invalid section 'renames.2048'."),
    ],
)
def test_bad_renames_name_the_section(tmp_path: Path, body: str, reason: str) -> None:
    path = _write(tmp_path / "s.toml", body)
    with pytest.raises(ConfigFileError) as exc:
        load_scheduler_config(path)
    assert str(exc.value) == f"{path}: {reason}"


# ---------------------------------------------------------------------------
# League-resolved checks
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("weeks", [10, 16])
def test_check_weeks_accepts_conferences_range(weeks: int) -> None:
    check_weeks(CONFERENCES_LEAGUE, weeks)


@pytest.mark.parametrize("weeks", [8, 18, 11])
def test_check_weeks_rejects_outside_conferences_range(weeks: int) -> None:
    with pytest.raises(ConfigFileError, match="weeks"):
        check_weeks(CONFERENCES_LEAGUE, weeks)


@pytest.mark.parametrize("weeks", [14, 20])
def test_check_weeks_accepts_divisional_range(weeks: int) -> None:
    check_weeks(ONE_PLAYOFF_TEAM_FROM_4_TEAM_DIVISION, weeks)


@pytest.mark.parametrize("weeks", [12, 22])
def test_check_weeks_rejects_outside_divisional_range(weeks: int) -> None:
    with pytest.raises(ConfigFileError, match="weeks"):
        check_weeks(ONE_PLAYOFF_TEAM_FROM_4_TEAM_DIVISION, weeks)


@pytest.mark.parametrize("opening", [0, 3])
def test_check_opening_weeks_accepts(opening: int) -> None:
    check_opening_weeks(CONFERENCES_LEAGUE, 12, opening)


def test_check_opening_weeks_rejects_four_for_the_conferences_league() -> None:
    with pytest.raises(ConfigFileError, match="opening_nonconference_weeks"):
        check_opening_weeks(CONFERENCES_LEAGUE, 12, 4)


def test_resolve_rivalries_returns_team_pairs_in_listed_order() -> None:
    pairs = resolve_rivalries(
        CONFERENCES_LEAGUE, RivalriesConfig(pairs=CONFERENCES_RIVALRIES)
    )
    assert [(a.metro, b.metro) for a, b in pairs] == list(CONFERENCES_RIVALRIES)
    assert sum(1 for a, b in pairs if a.conference != b.conference) == 1


def test_resolve_rivalries_with_no_pairs_is_empty() -> None:
    assert resolve_rivalries(CONFERENCES_LEAGUE, RivalriesConfig()) == ()


@pytest.mark.parametrize(
    "pairs",
    [
        pytest.param(CONFERENCES_RIVALRIES[:8], id="eight-pairs"),
        pytest.param((*CONFERENCES_RIVALRIES, ("Michigan", "USC")), id="ten-pairs"),
        pytest.param(
            (*CONFERENCES_RIVALRIES[:8], ("Penn State", "Michigan")), id="team-twice"
        ),
        pytest.param(
            (*CONFERENCES_RIVALRIES[:8], ("Penn State", "Nowhere")), id="unknown"
        ),
        pytest.param(
            (
                ("Michigan", "Texas"),
                ("USC", "Tennessee"),
                ("Washington", "Boston College"),
                ("Notre Dame", "Colorado"),
                ("Oklahoma", "Ohio State"),
                ("UCLA", "Oregon"),
                ("LSU", "Arkansas"),
                ("Georgia", "Clemson"),
                ("Miami", "Penn State"),
            ),
            id="three-cross",
        ),
    ],
)
def test_resolve_rivalries_rejects(pairs) -> None:
    with pytest.raises(ConfigFileError) as exc:
        resolve_rivalries(CONFERENCES_LEAGUE, RivalriesConfig(pairs=pairs))
    assert str(exc.value) == "Invalid 'pairs' in section 'rivalries'."


# ---------------------------------------------------------------------------
# Shipped files — every config/dev/ and config/release/ scheduler.toml
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("path", SHIPPED_RULES, ids=shipped_id)
def test_shipped_rules_file_fits_its_league_shape(path: Path) -> None:
    # A rules file with rivalries is the conference league's; one without is a
    # divisional league's. Each must fit the test league of that shape.
    config = load_scheduler_config(path)
    league = (
        CONFERENCES_LEAGUE
        if config.rivalries.pairs
        else (ONE_PLAYOFF_TEAM_FROM_4_TEAM_DIVISION)
    )
    check_weeks(league, config.league.weeks)
    check_opening_weeks(
        league, config.league.weeks, config.phase2.opening_nonconference_weeks
    )
    resolve_rivalries(league, config.rivalries)


def test_shipped_file_sets_match_between_dev_and_release() -> None:
    # The two config twins ship the same rules files.
    by_folder = {
        folder: {
            p.relative_to(ROOT / "config" / folder)
            for p in SHIPPED_RULES
            if p.is_relative_to(ROOT / "config" / folder)
        }
        for folder in ("dev", "release")
    }
    assert by_folder["dev"] == by_folder["release"]
    assert len(by_folder["dev"]) == 2


def test_shipped_conference_league_rules_match_the_test_league() -> None:
    # The conference test league copies a shipped league; keep them in step.
    matches = [
        p
        for p in SHIPPED_RULES
        if load_scheduler_config(p).rivalries.pairs == CONFERENCES_RIVALRIES
    ]
    assert matches
    for path in matches:
        config = load_scheduler_config(path)
        assert config.league.weeks == 12
        assert config.phase1.difficulty_slope == 0.0
        assert config.phase1.random_nonconference is False
        assert config.phase2.max_consecutive_conference_home_or_away == 2
        assert config.phase2.opening_nonconference_weeks == 3
        assert config.phase2.require_home_balance_per_six_weeks is False
        assert config.phase2.require_home_away_streak_caps is False
        assert config.phase2.require_mixed_home_away_at_season_ends is False
