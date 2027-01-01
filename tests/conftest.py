"""Shared fixtures for the whole suite.

`config_dir` isolates config lookup (env `ATHC_CONFIG_DIR`) for every test; `write_config`
writes raw TOML into that dir. Tests that exercise the platformdirs default must
`monkeypatch.delenv("ATHC_CONFIG_DIR", raising=False)` themselves.
"""

from __future__ import annotations

import functools
import logging
import os
import textwrap
import tomllib
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from athc.fbpro98_play import CategoryLabels
from athc.log import logger

# Every core has a test of its own already. With numpy's math threads on top of that the
# scorebug's tests take many times as long. It counts as numpy is not imported yet.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

ROOT = Path(__file__).resolve().parents[1]

# Windows' own words for the file errors athc reports, written here by hand so
# a wrong text in athc shows.
FILE_NOT_FOUND = "The system cannot find the file specified."
PATH_NOT_FOUND = "The system cannot find the path specified."
ACCESS_DENIED = "Access is denied."
DIRECTORY_INVALID = "The directory name is invalid."
ALREADY_EXISTS = "Cannot create a file when that file already exists."

# Test league folder names. athc never cares what a league is called; tests that
# need two leagues use both.
LEAGUE = "test_league"
OTHER_LEAGUE = "other_league"

# The PNFL labels. Real league names are fine in fixtures; they are data, not
# league-aware logic.
PNFL_OFFENSE: dict[str, str] = {
    "Run Right": "RR",
    "Pass Short Right": "PSR",
    "Run Left": "RL",
    "Pass Short Left": "PSL",
    "Run Middle": "RM",
    "Pass Short Middle": "PSM",
    "Razzle Dazzle Pass": "PRD",
    "Pass Medium Right": "PMR",
    "Pass Medium Left": "PML",
    "Pass Medium Middle": "PMM",
    "Pass Long Right": "PLR",
    "Goal Line Run": "GLR",
    "Goal Line Pass": "GLP",
}
PNFL_DEFENSE: dict[str, str] = {
    "Run Right": "RunRight",
    "Pass Short": "PassShort",
    "Run Left": "RunLeft",
    "Run Middle": "RunMiddle",
    "Razzle Dazzle Run": "RunDazzle",
    "Razzle Dazzle Pass": "PassDazzle",
    "Pass Medium": "PassMedium",
    "Pass Long": "PassLong",
    "Goal Line Run": "GLrun",
    "Goal Line Pass": "GLpass",
}
PNFL_LABELS = CategoryLabels.from_tables(PNFL_OFFENSE, PNFL_DEFENSE)


def _categories_table(side: str, labels: dict[str, str]) -> str:
    lines = "".join(f'"{name}" = "{label}"\n' for name, label in labels.items())
    return f"[categories.{side}]\n{lines}"


# The `[categories.*]` tables of a test league.toml: the PNFL labels.
CATEGORIES_TOML = _categories_table("offense", PNFL_OFFENSE) + _categories_table(
    "defense", PNFL_DEFENSE
)


def league_toml(
    play_path: Path | str | None = None, *, labels: bool = True, convert_pdb: str = ""
) -> str:
    """A league.toml body: `[playpool] play_path` when given, by default the
    PNFL category labels, then `convert_pdb`, the league's convert-pdb
    tables."""
    body = "[league]\n"
    if play_path is not None:
        body += playpool_toml(play_path)
    return body + (CATEGORIES_TOML if labels else "") + convert_pdb


def playpool_toml(play_path: Path | str, *, rollout_margin: int | None = None) -> str:
    """A league.toml `[playpool]` table holding `play_path`, and
    `rollout_margin` when given."""
    body = f"[playpool]\nplay_path = '{play_path}'\n"
    if rollout_margin is not None:
        body += f"rollout_margin = {rollout_margin}\n"
    return body


# The PNFL category order over the labels above, as athc.toml gives it.
CONVERT_PDB_TOML = (
    "[convert-pdb.category_order]\n"
    'run = ["RL", "RM", "RR", "GLR"]\n'
    'pass = ["PSL", "PSM", "PSR", "PML", "PMM", "PMR", "PLR", "PRD", "GLP"]\n'
    'defense = ["RunLeft", "RunMiddle", "RunRight", "RunDazzle", "PassShort", '
    '"PassMedium", "PassLong", "PassDazzle", "GLrun", "GLpass"]\n'
)


def _available(config_dir: Path, leagues: tuple[str, ...]) -> str:
    """The tail of a league error: the folders under `leagues`, else where
    they would be."""
    if leagues:
        return f"Available: {', '.join(leagues)}."
    return f"No league folders under {config_dir / 'leagues'}."


def no_league_selected(config_dir: Path, *leagues: str) -> str:
    """The whole `FAIL` line of a run with no league selected."""
    return (
        "FAIL League is not set. Run 'athc config set league NAME' or pass "
        f"--league. {_available(config_dir, leagues)}\n"
    )


def league_not_found(config_dir: Path, name: str, *leagues: str) -> str:
    """The whole `FAIL` line of a run naming a league with no folder."""
    return (
        f"FAIL League '{name}' not found. No folder {config_dir / 'leagues' / name}. "
        f"{_available(config_dir, leagues)}\n"
    )


def no_rules_configured(filename: str) -> str:
    """The whole `FAIL` line of a check whose league folder has no rules file."""
    return f"FAIL No rules configured. Add {filename} to the league folder.\n"


def toml_error(text: str) -> str:
    """The reason an athc line gives for the broken TOML `text`:
    `Invalid TOML: <tomllib's own wording>.`"""
    with pytest.raises(tomllib.TOMLDecodeError) as exc:
        tomllib.loads(text)
    return f"Invalid TOML: {exc.value}."


def shipped_files(pattern: str) -> list[Path]:
    """Every shipped `leagues/<pattern>` file in `config/release/`
    (e.g. `*/gameplan.toml`)."""
    return sorted((ROOT / "config" / "release" / "leagues").glob(pattern))


def league_labels(rules_file: Path) -> CategoryLabels:
    """The labels in the league.toml beside a shipped rules file."""
    with (rules_file.parent / "league.toml").open("rb") as f:
        categories = tomllib.load(f)["categories"]
    return CategoryLabels.from_tables(categories["offense"], categories["defense"])


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--runslow", action="store_true", help="run slow tests too")


# trylast: the scheduler conftest marks its solver tests `slow` in this same
# hook, so the skip must see those marks.
@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    """Skip `slow` tests unless `--runslow` is given."""
    if config.getoption("--runslow"):
        return
    skip_slow = pytest.mark.skip(reason="needs --runslow")
    for item in items:
        if "slow" in item.keywords:
            item.add_marker(skip_slow)


def shipped_id(path: Path) -> str:
    """Test id for a shipped league file: `release/<league>/<file>`, whether the file
    sits in the league folder or in `standings\\`."""
    rel = path.relative_to(ROOT / "config")
    return f"{rel.parts[0]}/{rel.parts[2]}/{path.name}"


@pytest.fixture(autouse=True)
def config_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Isolate config lookup to a temp dir so tests never read the real machine config."""
    d = tmp_path / "athc-config"
    d.mkdir()
    monkeypatch.setenv("ATHC_CONFIG_DIR", str(d))
    return d


@pytest.fixture(autouse=True)
def log_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Keep every run log in the test's temp dir, never the machine's. Each test
    starts with `athc.log`, whichever command the one before it ran."""
    d = tmp_path / "athc-logs"
    monkeypatch.setenv("ATHC_LOG_DIR", str(d))
    monkeypatch.setattr("athc.log._log_file", "athc.log")
    return d


@contextmanager
def hear_log(hear: Callable[[str, str], None]) -> Iterator[None]:
    """Hand `hear` the level's name and the text of every line for the run log."""

    class Listener(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            hear(record.levelname, record.getMessage())

    listener = Listener()
    logger.addHandler(listener)
    try:
        yield
    finally:
        logger.removeHandler(listener)


def athc_toml(league: str = LEAGUE) -> str:
    """An athc.toml body that selects `league`."""
    return f'[athc]\nleague = "{league}"\n'


def write_config_file(config_dir: Path, body: str, name: str = "athc.toml") -> Path:
    """Write a raw config file (dedented, leading newline stripped) to `config_dir/name`.
    Plain function so golden `--snapshot-update` scripts can use it outside pytest."""
    path = config_dir / name
    path.write_text(textwrap.dedent(body).lstrip("\n"), encoding="utf-8")
    return path


def make_league_dir(
    config_dir: Path, name: str = LEAGUE, body: str | None = None
) -> Path:
    """Create `leagues/<name>/` under `config_dir`, write `league.toml` from
    `body` when given, and return the folder."""
    folder = config_dir / "leagues" / name
    folder.mkdir(parents=True)
    if body is not None:
        write_config_file(folder, body, "league.toml")
    return folder


@pytest.fixture
def write_config(config_dir: Path) -> Callable[..., Path]:
    """`write_config_file` bound to the temp config dir."""
    return functools.partial(write_config_file, config_dir)


@pytest.fixture
def make_league(config_dir: Path) -> Callable[..., Path]:
    """`make_league_dir` bound to the temp config dir."""
    return functools.partial(make_league_dir, config_dir)
