"""Integration tests for `athc injuries`.

The selected league's `path` holds the PNFL's 2048 week 14 `.lge` and `.pyr`
(`data/48PNFL14/`, from the league's saved files) and the game's
`injury.dat`. The goldens were written once from the command and every row
checked by hand: Pos and Slot against the `.lge` roster; Score and Injury
against the `.pyr` and `injury.dat`; Current against the rules and the six
statuses read off the game's screen for this week; After against the
league's week 15 files, where every listed player holds the points After
predicts (Newsome 9360 to 9225, Henley 918 to 783, Gardner 409 to 289,
Anudike-Uzom 173 to 53, the rest 0). Six of them changed slots between the
two files, none into or out of Injured Reserve, so none healed differently.
The Name column is 22 wide, the league's longest names'.
"""

from __future__ import annotations

import re
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from athc.cli.injuries import injuries
from tests.conftest import FILE_NOT_FOUND, LEAGUE, athc_toml
from tests.integration.conftest import DATA, EXPECTED, set_league

MakeLeague = Callable[..., Path]
WriteConfig = Callable[..., Path]

WEEK_14 = DATA / "48PNFL14"

TEAM_NOT_SET = "Team is not set. Run 'athc config set team NAME' or pass --team."
PATH_NOT_SET = "League files folder is not set. Run 'athc config set path FOLDER'."


@pytest.fixture
def files(tmp_path: Path) -> Path:
    """The league files folder: week 14's files, named after the league."""
    folder = tmp_path / "league-files"
    folder.mkdir()
    shutil.copy(WEEK_14 / "PNFL.lge", folder / f"{LEAGUE}.lge")
    shutil.copy(WEEK_14 / "PNFL.pyr", folder / f"{LEAGUE}.pyr")
    shutil.copy(WEEK_14 / "injury.dat", folder / "injury.dat")
    return folder


@pytest.fixture(autouse=True)
def league(
    make_league: MakeLeague, write_config: WriteConfig, files: Path, work: Path
) -> Path:
    """The selected league: `path` the week 14 files, `team` Denver. Returns
    the league folder."""
    write_config(athc_toml())
    return make_league(LEAGUE, f"[league]\npath = '{files}'\nteam = 'Denver'\n")


def _toml(league: Path) -> Path:
    return league / "league.toml"


def _without(league: Path, key: str) -> None:
    """Take a `[league]` setting out of league.toml."""
    toml = _toml(league)
    lines = toml.read_text(encoding="utf-8").splitlines(keepends=True)
    toml.write_text(
        "".join(line for line in lines if not line.startswith(f"{key} =")),
        encoding="utf-8",
    )


def _expected(team: str) -> list[str]:
    return (EXPECTED / f"injuries_{team}.txt").read_text(encoding="utf-8").splitlines()


def _row(stdout: str, name: str) -> list[str]:
    """The cells of the player's row: the columns are two or more spaces
    apart, and no cell holds two spaces in a row."""
    (line,) = (line for line in stdout.splitlines() if line.startswith(f"{name}  "))
    return re.split(r" {2,}", line)


def test_your_team_matches_golden(runner) -> None:
    result = runner.invoke(injuries, [])
    assert result.exit_code == 0
    assert result.stderr == ""
    assert result.stdout.splitlines() == _expected("denver")


@pytest.mark.parametrize(
    ("team", "golden"),
    [("Eagles", "philadelphia"), ("Bengals", "cincinnati")],
)
def test_team_option_matches_golden(runner, team: str, golden: str) -> None:
    result = runner.invoke(injuries, ["--team", team])
    assert result.exit_code == 0
    assert result.stderr == ""
    assert result.stdout.splitlines() == _expected(golden)


@pytest.mark.parametrize(
    ("team", "name", "status"),
    [
        ("San Francisco", "Joe Burrow", "D-3"),
        ("New York", "Clelin Ferrell", "D-4"),
        ("Miami", "Joshua Gray", "D-4"),
        ("Philadelphia", "Daiyan Henley", "O-7"),
        ("Atlanta", "Cedric Tillman", "O-8"),
        ("Denver", "Greg Newsome", "O-20"),
    ],
)
def test_current_matches_the_game_screen(
    runner, team: str, name: str, status: str
) -> None:
    """Each status as the game's injury screen showed it for this week."""
    result = runner.invoke(injuries, ["--team", team])
    assert result.exit_code == 0
    assert _row(result.stdout, name)[5] == status


def test_no_injured_players(runner) -> None:
    result = runner.invoke(injuries, ["--team", "Raiders"])
    assert result.exit_code == 0
    assert result.stderr == ""
    assert result.stdout == "No injured players.\n"


def test_team_option_without_team(runner, league: Path) -> None:
    _without(league, "team")
    result = runner.invoke(injuries, ["--team", "Broncos"])
    assert result.exit_code == 0
    assert result.stdout.splitlines() == _expected("denver")


def test_team_not_set(runner, league: Path) -> None:
    _without(league, "team")
    result = runner.invoke(injuries, [])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {_toml(league)}: {TEAM_NOT_SET}\n"
    assert result.stdout == ""


def test_team_not_set_shows_before_path(runner, league: Path) -> None:
    _without(league, "team")
    _without(league, "path")
    result = runner.invoke(injuries, [])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {_toml(league)}: {TEAM_NOT_SET}\n"


def test_unknown_team(runner, league: Path) -> None:
    _without(league, "team")
    set_league(league, team="Denvr")
    result = runner.invoke(injuries, [])
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {_toml(league)}: Invalid 'team=Denvr' in section 'league'.\n"
    )
    assert result.stdout == ""


def test_unknown_team_option(runner) -> None:
    result = runner.invoke(injuries, ["--team", "Denvr"])
    assert result.exit_code == 2
    assert result.stderr.endswith(
        "Error: Invalid value for '--team': no team named 'Denvr'.\n"
    )
    assert result.stdout == ""


@pytest.mark.parametrize("args", [[], ["--team", "Broncos"]], ids=["team", "--team"])
def test_path_not_set(runner, league: Path, args: list[str]) -> None:
    _without(league, "path")
    result = runner.invoke(injuries, args)
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {_toml(league)}: {PATH_NOT_SET}\n"
    assert result.stdout == ""


@pytest.mark.parametrize("name", [f"{LEAGUE}.lge", f"{LEAGUE}.pyr"])
def test_missing_league_file(runner, files: Path, name: str) -> None:
    (files / name).unlink()
    result = runner.invoke(injuries, [])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {files / name}: {FILE_NOT_FOUND}\n"
    assert result.stdout == ""


def test_missing_injury_dat(runner, files: Path) -> None:
    """The game's file, looked for beside the league's own."""
    (files / "injury.dat").unlink()
    result = runner.invoke(injuries, [])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {files / 'injury.dat'}: {FILE_NOT_FOUND}\n"
    assert result.stdout == ""


def test_broken_injury_dat(runner, files: Path) -> None:
    (files / "injury.dat").write_bytes(b"")
    result = runner.invoke(injuries, [])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {files / 'injury.dat'}: Empty file.\n"
    assert result.stdout == ""


def test_player_missing_from_pyr(runner, files: Path) -> None:
    """The `.pyr` cut after player 8483: Denver's Tyler Warren, 8484, the
    only Denver player past it, is not in the file."""
    pyr = files / f"{LEAGUE}.pyr"
    header, record = 60, 60
    pyr.write_bytes(pyr.read_bytes()[: header + (8484 - 100) * record])
    result = runner.invoke(injuries, [])
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {pyr}: Player 8484 is on the roster but not in the file.\n"
    )
    assert result.stdout == ""
