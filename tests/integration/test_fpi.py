"""Integration tests for `athc fpi`."""

from __future__ import annotations

import re
import webbrowser
from collections.abc import Callable
from pathlib import Path

import pytest

from athc.cli.fpi import fpi
from athc.fbpro98_lge import parse_lge
from tests.conftest import (
    ALREADY_EXISTS,
    FILE_NOT_FOUND,
    LEAGUE,
    OTHER_LEAGUE,
    athc_toml,
    league_not_found,
    no_league_selected,
)
from tests.integration.conftest import EXPECTED
from tests.integration.test_standings import (
    BEFORE_WEEK_ONE,
    BEFORE_WEEK_ONE_DAT,
    SEASON_END,
    SEASON_END_DAT,
    SEASON_END_RECORDS,
    _install,
    _week,
)
from tests.unit.fbpro98_stats.conftest import build_dat, build_record

MakeLeague = Callable[..., Path]
WriteConfig = Callable[..., Path]

EXTENSION_ERROR = (
    "Error: Invalid value for 'OUTPUT': must have a .html or .htm extension.\n"
)


@pytest.fixture(autouse=True)
def league(
    make_league: MakeLeague, write_config: WriteConfig, tmp_path: Path, work: Path
) -> Path:
    """The selected league, its `.lge` and `.dat` the PNFL pair after week 16
    of 2048, the regular season complete. Each test runs from the empty
    `work` folder, where the page goes by default."""
    write_config(athc_toml())
    return _install(make_league, tmp_path, LEAGUE, SEASON_END, SEASON_END_DAT)


@pytest.fixture(autouse=True)
def opened(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Each URL the command opens, never in a real browser."""
    urls: list[str] = []
    monkeypatch.setattr(webbrowser, "open", lambda url, *_, **__: urls.append(url))
    return urls


@pytest.fixture
def few_seasons(monkeypatch: pytest.MonkeyPatch) -> None:
    """100 seasons drawn, for tests that never read a share."""
    monkeypatch.setattr("athc.fpi.projections.SIMULATIONS", 100)


def _html(runner, tmp_path: Path, *args: str) -> str:
    """Run with a page in tmp_path; the page."""
    path = tmp_path / "fpi.html"
    result = runner.invoke(fpi, [str(path), *args])
    assert result.exit_code == 0, result.output
    assert result.stderr == ""
    return path.read_text(encoding="utf-8")


def _rows(html: str, tab: str) -> dict[str, list[str]]:
    """Each team's cells on a tab, by name, in the page's order."""
    start = html.index(f'<section class="tab-{tab}">')
    section = html[start : html.index("</section>", start)]
    return {
        name: re.findall(r"<td[^>]*>(.*?)</td>", cells)
        for name, cells in re.findall(
            r'<td class="team" title="[^"]*"><div class="cut">(.*?)</div></td>(.*?)</tr>',
            section,
        )
    }


# --- the page ---

# Each page's golden, the PNFL league files it is written from: 2048 after
# week 16 (the regular season over, round 1 named), 2047 before week 1 (no
# game played) and 2049 after week 15 (one week left).
PAGES = [
    ("season_end", SEASON_END, SEASON_END_DAT),
    ("before_week1", BEFORE_WEEK_ONE, BEFORE_WEEK_ONE_DAT),
    ("week15", *_week(15)),
]


@pytest.mark.parametrize(("golden", "lge", "dat"), PAGES, ids=[p[0] for p in PAGES])
def test_html_pages(
    runner, make_league: MakeLeague, tmp_path: Path, golden: str, lge: Path, dat: Path
) -> None:
    """Each page with the full 10,000 seasons drawn."""
    _install(make_league, tmp_path, OTHER_LEAGUE, lge, dat)
    html = _html(runner, tmp_path, "--league", OTHER_LEAGUE)
    expected = (EXPECTED / f"fpi_{golden}.html").read_text(encoding="utf-8")
    assert html == expected


def test_records_match_the_file(runner, tmp_path: Path) -> None:
    """W, L and T of every team equal the ones tallied by hand from the
    file's scores, on both tabs."""
    html = _html(runner, tmp_path)
    expected = {
        name: f"{wins}-{losses}-{ties}"
        for name, (wins, losses, ties, _, _) in SEASON_END_RECORDS.items()
    }
    for tab in ("fpi", "projections"):
        assert {name: cells[0] for name, cells in _rows(html, tab).items()} == expected


def test_season_end_ranks_and_field(runner, tmp_path: Path) -> None:
    """Every team has its own rank, and is in the playoffs or out: the
    regular season is over, and the file's round 1 names the field."""
    html = _html(runner, tmp_path)
    power = _rows(html, "fpi")
    assert [cells[2] for cells in power.values()] == [str(n) for n in range(1, 19)]
    values = [float(cells[1]) for cells in power.values()]
    assert values == sorted(values, reverse=True)
    # No game is left, so no schedule is left to rank.
    assert {cells[7] for cells in power.values()} == {"--"}
    assert sorted(cells[6] for cells in power.values()) == sorted(
        str(n) for n in range(1, 19)
    )
    lge = parse_lge(SEASON_END.read_bytes(), SEASON_END)
    named = {
        team.official_name
        for game in lge.unplayed_playoffs[0]
        for team in (game.home, game.away)
        if team is not None
    }
    assert len(named) == 8
    projections = _rows(html, "projections")
    assert {name for name, cells in projections.items() if cells[2] == "100.0"} == named
    assert {cells[2] for cells in projections.values()} == {"100.0", "0.0"}
    # The projected record of a finished season is the record.
    for name, (wins, losses, _, _, _) in SEASON_END_RECORDS.items():
        assert projections[name][1] == f"{wins}.0-{losses}.0"


def test_before_week_one_every_team_is_level(
    runner, make_league: MakeLeague, tmp_path: Path, few_seasons: None
) -> None:
    _install(make_league, tmp_path, OTHER_LEAGUE, BEFORE_WEEK_ONE, BEFORE_WEEK_ONE_DAT)
    html = _html(runner, tmp_path, "--league", OTHER_LEAGUE)
    power = _rows(html, "fpi")
    assert len(power) == 18
    for rank, cells in enumerate(power.values(), 1):
        assert cells[:6] == [
            "0-0-0", "0.0", str(rank), '<span class="same">--</span>', "0.0", "0.0",
        ]  # fmt: skip
        assert cells[6] == "--"
    projections = _rows(html, "projections")
    assert {cells[1] for cells in projections.values()} == {"8.0-8.0"}
    # Level teams keep file order on both tabs.
    assert list(projections) == list(power)


def test_same_file_same_page(
    runner, make_league: MakeLeague, tmp_path: Path, few_seasons: None
) -> None:
    _install(make_league, tmp_path, OTHER_LEAGUE, BEFORE_WEEK_ONE, BEFORE_WEEK_ONE_DAT)
    first = _html(runner, tmp_path, "--league", OTHER_LEAGUE)
    assert _html(runner, tmp_path, "--league", OTHER_LEAGUE) == first


def test_league_option_picks_the_league(
    runner, make_league: MakeLeague, tmp_path: Path, few_seasons: None
) -> None:
    _install(make_league, tmp_path, OTHER_LEAGUE, BEFORE_WEEK_ONE, BEFORE_WEEK_ONE_DAT)
    html = _html(runner, tmp_path, "--league", OTHER_LEAGUE)
    assert f"<title>{OTHER_LEAGUE} Football Power Index 2047</title>" in html


def test_opens_the_page(runner, tmp_path: Path, opened: list[str]) -> None:
    path = tmp_path / "fpi.html"
    _html(runner, tmp_path)
    assert opened == [path.resolve().as_uri()]


def test_prints_only_the_written_line(runner, tmp_path: Path) -> None:
    path = tmp_path / "fpi.html"
    result = runner.invoke(fpi, [str(path)])
    assert result.exit_code == 0
    assert result.stdout == f"OK   {path}: written\n"
    assert result.stderr == ""


# --- OUTPUT ---


def test_no_output_writes_fpi_html_here(runner, work: Path, opened: list[str]) -> None:
    result = runner.invoke(fpi, [])
    assert result.exit_code == 0
    assert result.stdout == f"OK   {Path('fpi.html')}: written\n"
    page = work / "fpi.html"
    assert page.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")
    assert opened == [page.resolve().as_uri()]


def test_no_extension_gets_html(runner, work: Path) -> None:
    result = runner.invoke(fpi, ["week15"])
    assert result.exit_code == 0
    assert result.stdout == f"OK   {Path('week15.html')}: written\n"
    assert [path.name for path in work.iterdir()] == ["week15.html"]


@pytest.mark.parametrize(
    "name", ["week15.html", "week15.htm", "WEEK15.HTML", "week15.Htm"]
)
def test_html_extension_kept(runner, work: Path, name: str) -> None:
    result = runner.invoke(fpi, [name])
    assert result.exit_code == 0
    assert [path.name for path in work.iterdir()] == [name]


@pytest.mark.parametrize(
    "name", ["week15.txt", "week15.ht", "week15.htmlx", "week15.html.txt"]
)
def test_other_extension_is_a_usage_error(
    runner, work: Path, opened: list[str], name: str
) -> None:
    result = runner.invoke(fpi, [name])
    assert result.exit_code == 2
    assert result.stderr.endswith(EXTENSION_ERROR)
    assert result.stdout == ""
    assert list(work.iterdir()) == []
    assert opened == []


def test_dash_is_a_usage_error(runner, work: Path, opened: list[str]) -> None:
    """The page is the command's only output: `-` is not offered."""
    result = runner.invoke(fpi, ["-"])
    assert result.exit_code == 2
    assert result.stderr.endswith(EXTENSION_ERROR)
    assert result.stdout == ""
    assert list(work.iterdir()) == []
    assert opened == []


def test_folder_gets_fpi_html(runner, tmp_path: Path) -> None:
    folder = tmp_path / "pages"
    folder.mkdir()
    result = runner.invoke(fpi, [str(folder)])
    assert result.exit_code == 0
    assert [path.name for path in folder.iterdir()] == ["fpi.html"]


def test_folder_with_a_dot_gets_fpi_html(runner, tmp_path: Path) -> None:
    # An existing folder is a folder whatever its name: `.old` is no
    # extension to refuse.
    folder = tmp_path / "pages.old"
    folder.mkdir()
    result = runner.invoke(fpi, [str(folder)])
    assert result.exit_code == 0
    assert [path.name for path in folder.iterdir()] == ["fpi.html"]


def test_existing_page_replaced(runner, work: Path) -> None:
    page = work / "fpi.html"
    page.write_text("old", encoding="utf-8")
    result = runner.invoke(fpi, [])
    assert result.exit_code == 0
    assert result.stderr == ""
    assert page.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")


def test_creates_missing_folder(runner, tmp_path: Path) -> None:
    path = tmp_path / "pages" / "week15.html"
    result = runner.invoke(fpi, [str(path)])
    assert result.exit_code == 0
    assert path.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")


def test_creates_missing_folders_in_full(runner, tmp_path: Path) -> None:
    path = tmp_path / "pages" / "2049" / "week15.html"
    result = runner.invoke(fpi, [str(path)])
    assert result.exit_code == 0
    assert path.is_file()


def test_output_folder_is_a_file(runner, tmp_path: Path, opened: list[str]) -> None:
    (tmp_path / "pages").write_text("x", encoding="utf-8")
    path = tmp_path / "pages" / "week15.html"
    result = runner.invoke(fpi, [str(path)])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {path.parent}: {ALREADY_EXISTS}\n"
    assert result.stdout == ""
    assert opened == []


# --- errors ---


def test_no_league_selected(
    runner, config_dir: Path, write_config: WriteConfig
) -> None:
    write_config("[athc]\n")
    result = runner.invoke(fpi, [])
    assert result.exit_code == 2
    assert result.stderr == no_league_selected(config_dir, LEAGUE)
    assert result.stdout == ""


def test_league_not_found(runner, config_dir: Path) -> None:
    result = runner.invoke(fpi, ["--league", "bogus"])
    assert result.exit_code == 2
    assert result.stderr == league_not_found(config_dir, "bogus", LEAGUE)
    assert result.stdout == ""


def test_no_path(runner, config_dir: Path) -> None:
    folder = config_dir / "leagues" / LEAGUE
    (folder / "league.toml").write_text("[league]\n", encoding="utf-8")
    result = runner.invoke(fpi, [])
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
    result = runner.invoke(fpi, [])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {league / f'{LEAGUE}.lge'}: {FILE_NOT_FOUND}\n"
    assert result.stdout == ""


def test_broken_lge(runner, league: Path) -> None:
    (league / f"{LEAGUE}.lge").write_bytes(b"")
    result = runner.invoke(fpi, [])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {league / f'{LEAGUE}.lge'}: Empty file.\n"
    assert result.stdout == ""


def test_missing_dat(runner, league: Path) -> None:
    (league / f"{LEAGUE}.dat").unlink()
    result = runner.invoke(fpi, [])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {league / f'{LEAGUE}.dat'}: {FILE_NOT_FOUND}\n"
    assert result.stdout == ""


def test_broken_dat(runner, league: Path) -> None:
    dat = league / f"{LEAGUE}.dat"
    dat.write_bytes(b"")
    result = runner.invoke(fpi, [])
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {dat}: File is 0 bytes, shorter than the 140-byte header.\n"
    )
    assert result.stdout == ""


def test_dat_of_another_league(
    runner, league: Path, work: Path, opened: list[str]
) -> None:
    """A .dat with a team the 18-team .lge does not have: one team-season
    rushing record (type 130 + 2) for team 19, with one touchdown."""
    dat = league / f"{LEAGUE}.dat"
    dat.write_bytes(build_dat([build_record(132, 19, [0, 0, 0, 1])]))
    result = runner.invoke(fpi, [])
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {dat}: Touchdown record for team 19: "
        "Not a team in the file (18 teams).\n"
    )
    assert result.stdout == ""
    assert list(work.iterdir()) == []
    assert opened == []
