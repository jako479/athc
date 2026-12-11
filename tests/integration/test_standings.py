"""Integration tests for `athc standings`."""

from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from athc.cli.standings import standings
from tests.conftest import (
    FILE_NOT_FOUND,
    LEAGUE,
    OTHER_LEAGUE,
    athc_toml,
    league_not_found,
    no_league_selected,
)
from tests.integration.conftest import EXPECTED
from tests.unit.fbpro98_stats.conftest import build_dat, build_record

MakeLeague = Callable[..., Path]
WriteConfig = Callable[..., Path]

UNIT_DATA = Path(__file__).resolve().parents[1] / "unit"
LGE_DATA = UNIT_DATA / "fbpro98_lge" / "data"
STATS_DATA = UNIT_DATA / "fbpro98_stats" / "data"
# Each season's .lge with the .dat the game kept beside it: 2048 after week
# 16, the regular season complete, and 2047 before any game.
SEASON_END = LGE_DATA / "PNFL-2048-after-week16.lge"
SEASON_END_DAT = STATS_DATA / "PNFL-2048-after-week16.dat"
BEFORE_WEEK_ONE = LGE_DATA / "PNFL-before-week1.lge"
BEFORE_WEEK_ONE_DAT = STATS_DATA / "PNFL-before-week1.dat"
# 2047 after the Super Bowl, the season over.
SEASON_OVER = LGE_DATA / "PNFL-after-super-bowl.lge"
SEASON_OVER_DAT = STATS_DATA / "PNFL-after-super-bowl.dat"

# SEASON_END's W, L, T, PF and PA per team, in file order, tallied by hand
# from the scores of its 16 played weeks (docs/formats/lge.md section 7).
SEASON_END_RECORDS = {
    "Jacksonville Jaguars": (7, 9, 0, 296, 360),
    "Buffalo Bills": (10, 6, 0, 395, 346),
    "New England Patriots": (8, 8, 0, 334, 331),
    "Miami Dolphins": (10, 6, 0, 298, 257),
    "Denver Broncos": (6, 10, 0, 312, 326),
    "Las Vegas Raiders": (8, 8, 0, 351, 347),
    "Cincinnati Bengals": (12, 4, 0, 422, 346),
    "Los Angeles Chargers": (5, 11, 0, 265, 379),
    "Pittsburgh Steelers": (10, 6, 0, 326, 258),
    "Atlanta Falcons": (7, 9, 0, 433, 420),
    "New York Giants": (4, 12, 0, 275, 411),
    "Philadelphia Eagles": (2, 14, 0, 321, 441),
    "Washington Redskins": (14, 2, 0, 431, 251),
    "Green Bay Packers": (8, 8, 0, 359, 380),
    "Chicago Cardinals": (13, 3, 0, 439, 266),
    "Seattle Seahawks": (4, 12, 0, 323, 413),
    "Minnesota Vikings": (9, 7, 0, 333, 294),
    "San Francisco 49ers": (7, 9, 0, 327, 414),
}

# SEASON_END's rankings, worked out by hand from its games and the steps in
# docs/design/fbpro98_standings.md. No playoff game is played, but round 1
# is set: its eight teams (Washington, Chicago, Cincinnati, Miami,
# Pittsburgh, Buffalo, Minnesota, Green Bay) rank first, then the rest, each
# part by W-L-T %, then strength of schedule (every game), tougher first.
# The 10-6, 8-8, 7-9 and 4-12 teams all differ on it but for Jacksonville and
# San Francisco, both 33/64, of different divisions: Jacksonville first on
# net points (-64 to -87).
RANKINGS = (
    "Washington Redskins",
    "Chicago Cardinals",
    "Cincinnati Bengals",
    "Miami Dolphins",
    "Pittsburgh Steelers",
    "Buffalo Bills",
    "Minnesota Vikings",
    "Green Bay Packers",
    "New England Patriots",
    "Las Vegas Raiders",
    "Jacksonville Jaguars",
    "San Francisco 49ers",
    "Atlanta Falcons",
    "Denver Broncos",
    "Los Angeles Chargers",
    "Seattle Seahawks",
    "New York Giants",
    "Philadelphia Eagles",
)


def _install(
    make_league: MakeLeague, tmp_path: Path, name: str, lge: Path, dat: Path
) -> Path:
    """A league folder whose `path` holds `lge` as `<name>.lge` and `dat` as
    `<name>.dat`."""
    files = tmp_path / f"{name}-files"
    files.mkdir()
    shutil.copy(lge, files / f"{name}.lge")
    shutil.copy(dat, files / f"{name}.dat")
    make_league(name, f"[league]\npath = '{files}'\n")
    return files


@pytest.fixture(autouse=True)
def league(make_league: MakeLeague, write_config: WriteConfig, tmp_path: Path) -> Path:
    """The selected league, its `.lge` and `.dat` the PNFL pair after week 16
    of 2048, the regular season complete."""
    write_config(athc_toml())
    return _install(make_league, tmp_path, LEAGUE, SEASON_END, SEASON_END_DAT)


def _expected(view: str) -> list[str]:
    return (EXPECTED / f"standings_{view}.txt").read_text(encoding="utf-8").splitlines()


def _espn_rows(lines: list[str]) -> list[list[str]]:
    """The cells of each team row of an ESPN view: the lines whose last cell
    is a streak (`W3`, `L2`, `-`)."""
    rows: list[list[str]] = []
    for line in lines:
        cells = line.split()
        if cells and (cells[-1] == "-" or cells[-1][0] in "WL"):
            rows.append(cells)
    return rows


@pytest.mark.parametrize("view", ["standings", "rankings", "division"])
def test_view_matches_golden(runner, view: str) -> None:
    result = runner.invoke(standings, ["--view", view])
    assert result.exit_code == 0
    assert result.stderr == ""
    assert result.stdout.splitlines() == _expected(view)


def test_default_is_the_standings_view(runner) -> None:
    default = runner.invoke(standings, [])
    chosen = runner.invoke(standings, ["--view", "standings"])
    assert default.exit_code == 0
    assert default.stdout == chosen.stdout


def test_records_match_the_file(runner) -> None:
    """W, L, T, PF and PA of every team equal the ones tallied by hand from
    the file's scores."""
    result = runner.invoke(standings, ["--view", "division"])
    rows = _espn_rows(result.stdout.splitlines())
    shown = {
        " ".join(cells[:-12]): tuple(map(int, [*cells[-12:-9], *cells[-4:-2]]))
        for cells in rows
    }
    assert len(rows) == 18
    assert shown == SEASON_END_RECORDS


def test_rankings_view_numbers_every_place(runner) -> None:
    result = runner.invoke(standings, ["--view", "rankings"])
    places = [line.split()[0] for line in result.stdout.splitlines()[2:]]
    assert places == [str(number) for number in range(1, 19)]  # 18 teams


def test_rankings_show_only_the_known_places(runner) -> None:
    """The regular season is over and round 1 is set: places 1 to 8, the
    playoff teams', show their number only; 9 to 18 are the ten teams out of
    the playoffs, in order."""
    result = runner.invoke(standings, ["--view", "rankings"])
    assert result.exit_code == 0
    lines = result.stdout.splitlines()
    rows = _espn_rows(lines)
    assert [" ".join(cells[1:-12]) for cells in rows] == list(RANKINGS[8:])
    assert [cells[0] for cells in rows] == [str(number) for number in range(9, 19)]
    assert [line.strip() for line in lines[2:10]] == [str(n) for n in range(1, 9)]


def test_after_the_final_every_place_is_known(
    runner, make_league: MakeLeague, tmp_path: Path
) -> None:
    """Every place shows its team, in the order the league published for
    2047: Miami the champion, Minnesota the runner-up."""
    _install(make_league, tmp_path, OTHER_LEAGUE, SEASON_OVER, SEASON_OVER_DAT)
    result = runner.invoke(standings, ["--view", "rankings", "--league", OTHER_LEAGUE])
    assert result.exit_code == 0
    assert result.stderr == ""
    assert result.stdout.splitlines() == _expected("rankings_season_over")


def test_before_week_one_shows_every_team_at_zero(
    runner, make_league: MakeLeague, tmp_path: Path
) -> None:
    _install(make_league, tmp_path, OTHER_LEAGUE, BEFORE_WEEK_ONE, BEFORE_WEEK_ONE_DAT)
    result = runner.invoke(standings, ["--view", "division", "--league", OTHER_LEAGUE])
    assert result.exit_code == 0
    rows = _espn_rows(result.stdout.splitlines())
    assert len(rows) == 18
    for cells in rows:
        assert cells[-12:] == [
            "0", "0", "0", ".000", "0-0", "0-0", "0-0", "0-0", "0", "0", "0", "-",
        ]  # fmt: skip


def test_before_week_one_every_place_is_blank(
    runner, make_league: MakeLeague, tmp_path: Path
) -> None:
    _install(make_league, tmp_path, OTHER_LEAGUE, BEFORE_WEEK_ONE, BEFORE_WEEK_ONE_DAT)
    args = ["--view", "rankings", "--league", OTHER_LEAGUE]
    result = runner.invoke(standings, args)
    assert result.exit_code == 0
    assert [line.strip() for line in result.stdout.splitlines()[2:]] == [
        str(number) for number in range(1, 19)
    ]


def test_same_file_same_order(runner, make_league: MakeLeague, tmp_path: Path) -> None:
    """Before week 1 every team is level, so the coin decides every place."""
    _install(make_league, tmp_path, OTHER_LEAGUE, BEFORE_WEEK_ONE, BEFORE_WEEK_ONE_DAT)
    args = ["--view", "division", "--league", OTHER_LEAGUE]
    first = runner.invoke(standings, args).stdout
    assert all(runner.invoke(standings, args).stdout == first for _ in range(4))


def test_league_option_picks_the_league(
    runner, make_league: MakeLeague, tmp_path: Path
) -> None:
    _install(make_league, tmp_path, OTHER_LEAGUE, BEFORE_WEEK_ONE, BEFORE_WEEK_ONE_DAT)
    result = runner.invoke(standings, ["--view", "rankings", "--league", OTHER_LEAGUE])
    assert result.exit_code == 0
    assert result.stdout.splitlines()[0] == OTHER_LEAGUE


def test_no_league_selected(
    runner, config_dir: Path, write_config: WriteConfig
) -> None:
    write_config("[athc]\n")
    result = runner.invoke(standings, [])
    assert result.exit_code == 2
    assert result.stderr == no_league_selected(config_dir, LEAGUE)
    assert result.stdout == ""


def test_league_not_found(runner, config_dir: Path) -> None:
    result = runner.invoke(standings, ["--league", "bogus"])
    assert result.exit_code == 2
    assert result.stderr == league_not_found(config_dir, "bogus", LEAGUE)
    assert result.stdout == ""


def test_no_path(runner, config_dir: Path) -> None:
    folder = config_dir / "leagues" / LEAGUE
    (folder / "league.toml").write_text("[league]\n", encoding="utf-8")
    result = runner.invoke(standings, [])
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {folder / 'league.toml'}: League files folder is not set. "
        "Run 'athc config set path FOLDER'.\n"
    )
    assert result.stdout == ""


def test_missing_lge(runner, league: Path) -> None:
    """The `.lge` is read first, so with both files missing it is the one
    named."""
    (league / f"{LEAGUE}.lge").unlink()
    (league / f"{LEAGUE}.dat").unlink()
    result = runner.invoke(standings, [])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {league / f'{LEAGUE}.lge'}: {FILE_NOT_FOUND}\n"
    assert result.stdout == ""


def test_broken_lge(runner, league: Path) -> None:
    (league / f"{LEAGUE}.lge").write_bytes(b"")
    result = runner.invoke(standings, [])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {league / f'{LEAGUE}.lge'}: Empty file.\n"
    assert result.stdout == ""


def test_missing_dat(runner, league: Path) -> None:
    (league / f"{LEAGUE}.dat").unlink()
    result = runner.invoke(standings, [])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {league / f'{LEAGUE}.dat'}: {FILE_NOT_FOUND}\n"
    assert result.stdout == ""


def test_broken_dat(runner, league: Path) -> None:
    dat = league / f"{LEAGUE}.dat"
    dat.write_bytes(b"")
    result = runner.invoke(standings, [])
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {dat}: File is 0 bytes, shorter than the 140-byte header.\n"
    )
    assert result.stdout == ""


def test_dat_of_another_league(runner, league: Path) -> None:
    """A .dat with a team the 18-team .lge does not have: one team-season
    rushing record (type 130 + 2) for team 19, with one touchdown."""
    dat = league / f"{LEAGUE}.dat"
    dat.write_bytes(build_dat([build_record(132, 19, [0, 0, 0, 1])]))
    result = runner.invoke(standings, [])
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {dat}: Touchdown record for team 19: "
        "Not a team in the file (18 teams).\n"
    )
    assert result.stdout == ""


@pytest.mark.parametrize("view", ["bogus", "game", "league", "conference"])
def test_bad_view_is_a_usage_error(runner, view: str) -> None:
    result = runner.invoke(standings, ["--view", view])
    assert result.exit_code == 2
    assert "Invalid value for '--view'" in result.stderr
    assert result.stdout == ""


def test_no_method_option(runner) -> None:
    result = runner.invoke(standings, ["--method", "game"])
    assert result.exit_code == 2
    assert "No such option '--method'." in result.stderr
    assert result.stdout == ""
