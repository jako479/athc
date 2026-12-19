"""Integration tests for `athc standings`."""

from __future__ import annotations

import re
import shutil
import webbrowser
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest

from athc.cli.standings import standings
from athc.fbpro98_lge import Game, LgeFile, Team, parse_lge
from athc.fbpro98_standings import NoBracket, Standings, touchdown_records
from athc.fbpro98_stats import read_stats
from athc.standings import picture_of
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
def league(
    make_league: MakeLeague, write_config: WriteConfig, tmp_path: Path, work: Path
) -> Path:
    """The selected league, its `.lge` and `.dat` the PNFL pair after week 16
    of 2048, the regular season complete. Each test runs from the empty
    `work` folder, where the page goes by default."""
    write_config(athc_toml())
    return _install(make_league, tmp_path, LEAGUE, SEASON_END, SEASON_END_DAT)


def _expected(name: str) -> list[str]:
    return (EXPECTED / f"standings_{name}.txt").read_text(encoding="utf-8").splitlines()


def _table_rows(lines: list[str]) -> list[list[str]]:
    """The cells of each team row of the standings table: the lines whose
    last cell is a `PLAYOFF %` value."""
    return [
        cells
        for cells in map(str.split, lines)
        if cells and cells[-1].endswith("%") and cells[-1] != "%"
    ]


@pytest.fixture
def few_seasons(monkeypatch: pytest.MonkeyPatch) -> None:
    """Estimates draw 100 seasons, for tests that never read a chance."""
    monkeypatch.setattr("athc.standings.race.SIMULATIONS", 100)


def test_dash_prints_the_standings(runner) -> None:
    """The division standings with `PLAYOFF %`: the regular season is over
    and round 1 named, so every team is in (100%) or out (0%)."""
    result = runner.invoke(standings, ["-"])
    assert result.exit_code == 0
    assert result.stderr == ""
    assert result.stdout.splitlines() == _expected("console")


def test_dash_writes_and_opens_nothing(runner, work: Path, opened: list[str]) -> None:
    result = runner.invoke(standings, ["-"])
    assert result.exit_code == 0
    assert list(work.iterdir()) == []
    assert opened == []


def test_records_match_the_file(runner) -> None:
    """W, L, T, PF and PA of every team equal the ones tallied by hand from
    the file's scores."""
    result = runner.invoke(standings, ["-"])
    rows = _table_rows(result.stdout.splitlines())
    # A team's mark leads its name (`z-Miami Dolphins`); the name alone keys it.
    shown = {
        re.sub(r"^[*zyxe]-", "", " ".join(cells[:-13])): tuple(
            map(int, [*cells[-13:-10], *cells[-5:-3]])
        )
        for cells in rows
    }
    assert len(rows) == 18
    assert shown == SEASON_END_RECORDS


def test_before_week_one_shows_every_team_at_zero(
    runner, make_league: MakeLeague, tmp_path: Path, few_seasons: None
) -> None:
    _install(make_league, tmp_path, OTHER_LEAGUE, BEFORE_WEEK_ONE, BEFORE_WEEK_ONE_DAT)
    result = runner.invoke(standings, ["-", "--league", OTHER_LEAGUE])
    assert result.exit_code == 0
    rows = _table_rows(result.stdout.splitlines())
    assert len(rows) == 18
    for cells in rows:
        assert cells[-13:-1] == [
            "0", "0", "0", ".000", "0-0", "0-0", "0-0", "0-0", "0", "0", "0", "-",
        ]  # fmt: skip


def test_same_file_same_order(
    runner, make_league: MakeLeague, tmp_path: Path, few_seasons: None
) -> None:
    """Before week 1 every team is level, so the coin decides every place."""
    _install(make_league, tmp_path, OTHER_LEAGUE, BEFORE_WEEK_ONE, BEFORE_WEEK_ONE_DAT)
    args = ["-", "--league", OTHER_LEAGUE]
    first = runner.invoke(standings, args).stdout
    assert all(runner.invoke(standings, args).stdout == first for _ in range(4))


def test_league_option_picks_the_league(
    runner, make_league: MakeLeague, tmp_path: Path, few_seasons: None
) -> None:
    _install(make_league, tmp_path, OTHER_LEAGUE, BEFORE_WEEK_ONE, BEFORE_WEEK_ONE_DAT)
    html = _html(runner, tmp_path, "--league", OTHER_LEAGUE)
    assert f"<title>{OTHER_LEAGUE} Standings 2047</title>" in html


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


# --- the HTML page ---


def _week(number: int) -> tuple[Path, Path]:
    """The PNFL's 2049 .lge and .dat after week `number`."""
    name = f"PNFL-2049-after-week{number}"
    return LGE_DATA / f"{name}.lge", STATS_DATA / f"{name}.dat"


@pytest.fixture(autouse=True)
def opened(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Each URL the command opens, never in a real browser."""
    urls: list[str] = []
    monkeypatch.setattr(webbrowser, "open", lambda url, *_, **__: urls.append(url))
    return urls


def _html(runner, tmp_path: Path, *args: str) -> str:
    """Run with a page in tmp_path; the page."""
    path = tmp_path / "standings.html"
    result = runner.invoke(standings, [str(path), *args])
    assert result.exit_code == 0, result.output
    assert result.stderr == ""
    return path.read_text(encoding="utf-8")


def _golden(name: str) -> str:
    return (EXPECTED / f"standings_{name}.html").read_text(encoding="utf-8")


# Each page's golden, the PNFL league files it is written from: 2049 after
# weeks 13 (an estimate), 14 and 15 (exact, with the playoff picture and the
# scenarios), 2048 after week 16 (the regular season over) and 2047 before
# week 1 (an estimate, nobody marked).
PAGES = [
    ("week13", *_week(13)),
    ("week14", *_week(14)),
    ("week15", *_week(15)),
    ("season_end", SEASON_END, SEASON_END_DAT),
    ("before_week1", BEFORE_WEEK_ONE, BEFORE_WEEK_ONE_DAT),
]


@pytest.mark.parametrize(("golden", "lge", "dat"), PAGES, ids=[p[0] for p in PAGES])
def test_html_pages(
    runner, make_league: MakeLeague, tmp_path: Path, golden: str, lge: Path, dat: Path
) -> None:
    _install(make_league, tmp_path, OTHER_LEAGUE, lge, dat)
    html = _html(runner, tmp_path, "--league", OTHER_LEAGUE)
    assert html == _golden(golden)


# 2047's playoffs and its end. The season blocks of the .dat do not change in
# the playoffs, so the week-16 .dat serves both rounds.
AFTER_ROUND_ONE = LGE_DATA / "PNFL-after-round1.lge"
AFTER_ROUND_TWO = LGE_DATA / "PNFL-after-round2.lge"
AFTER_WEEK_16_DAT = STATS_DATA / "PNFL-after-week16.dat"
SEASON_OVER = LGE_DATA / "PNFL-after-super-bowl.lge"
SEASON_OVER_DAT = STATS_DATA / "PNFL-after-super-bowl.dat"

# Each Rankings golden, written by hand, and the PNFL league files it is
# written from, with the places that show a team: 2048 after week 16 (9 to
# 18), 2047 after round 1 (5 to 18), after round 2 (3 to 18) and after the
# Super Bowl (1 to 18).
RANKINGS = [
    ("season_end", SEASON_END, SEASON_END_DAT),
    ("round1", AFTER_ROUND_ONE, AFTER_WEEK_16_DAT),
    ("round2", AFTER_ROUND_TWO, AFTER_WEEK_16_DAT),
    ("season_over", SEASON_OVER, SEASON_OVER_DAT),
]


def _rankings_lines(html: str) -> list[str]:
    """The Rankings tab as its golden writes it: the league's name, then
    each place, its number right-aligned and its team's name once decided."""
    begin = html.index('<section class="tab-rankings">')
    tab = html[begin : html.index("</section>", begin)]
    (head,) = re.findall(r'<tr class="head"><th class="team">([^<]*)</th>', tab)
    places = re.findall(
        r'<td class="team"(?: title="[^"]*")?><div class="cut">'
        r'<span class="seed">(\d+)</span>([^<]*)</div></td>',
        tab,
    )
    return [
        head,
        *(
            f"{number:>2}  {team}" if team else f"{number:>2}"
            for number, team in places
        ),
    ]


@pytest.mark.parametrize(
    ("golden", "lge", "dat"), RANKINGS, ids=[r[0] for r in RANKINGS]
)
def test_rankings_tab_matches_golden(
    runner, make_league: MakeLeague, tmp_path: Path, golden: str, lge: Path, dat: Path
) -> None:
    _install(make_league, tmp_path, OTHER_LEAGUE, lge, dat)
    html = _html(runner, tmp_path, "--league", OTHER_LEAGUE)
    assert (
        '<label for="tab-rankings" class="for-rankings">Rankings</label>\n</nav>'
        in html
    )
    expected = (EXPECTED / f"standings_rankings_{golden}.txt").read_text(
        encoding="utf-8"
    )
    assert _rankings_lines(html) == expected.splitlines()


@pytest.mark.parametrize(
    ("lge", "dat"),
    [(BEFORE_WEEK_ONE, BEFORE_WEEK_ONE_DAT), _week(14), _week(15)],
    ids=["before week 1", "18 games left", "9 games left"],
)
def test_no_rankings_tab_while_a_regular_season_game_is_left(
    runner,
    make_league: MakeLeague,
    tmp_path: Path,
    few_seasons: None,
    lge: Path,
    dat: Path,
) -> None:
    _install(make_league, tmp_path, OTHER_LEAGUE, lge, dat)
    html = _html(runner, tmp_path, "--league", OTHER_LEAGUE)
    assert 'for="tab-rankings"' not in html
    assert '<section class="tab-rankings">' not in html


def test_html_opens_the_page(runner, tmp_path: Path, opened: list[str]) -> None:
    path = tmp_path / "standings.html"
    _html(runner, tmp_path)
    assert opened == [path.resolve().as_uri()]


def test_html_prints_only_the_written_line(runner, tmp_path: Path) -> None:
    path = tmp_path / "standings.html"
    result = runner.invoke(standings, [str(path)])
    assert result.exit_code == 0
    assert result.stdout == f"OK   {path}: written\n"
    assert result.stderr == ""


def test_no_output_writes_standings_html_here(
    runner, work: Path, opened: list[str]
) -> None:
    result = runner.invoke(standings, [])
    assert result.exit_code == 0
    assert result.stdout == f"OK   {Path('standings.html')}: written\n"
    page = work / "standings.html"
    assert page.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")
    assert opened == [page.resolve().as_uri()]


def test_no_extension_gets_html(runner, work: Path) -> None:
    result = runner.invoke(standings, ["week15"])
    assert result.exit_code == 0
    assert result.stdout == f"OK   {Path('week15.html')}: written\n"
    assert [path.name for path in work.iterdir()] == ["week15.html"]


@pytest.mark.parametrize(
    "name", ["week15.html", "week15.htm", "WEEK15.HTML", "week15.Htm"]
)
def test_html_extension_kept(runner, work: Path, name: str) -> None:
    result = runner.invoke(standings, [name])
    assert result.exit_code == 0
    assert [path.name for path in work.iterdir()] == [name]


@pytest.mark.parametrize(
    "name", ["week15.txt", "week15.ht", "week15.htmlx", "week15.html.txt"]
)
def test_other_extension_is_a_usage_error(
    runner, work: Path, opened: list[str], name: str
) -> None:
    result = runner.invoke(standings, [name])
    assert result.exit_code == 2
    assert result.stderr.endswith(
        "Error: Invalid value for 'OUTPUT': must have a .html or .htm extension.\n"
    )
    assert result.stdout == ""
    assert list(work.iterdir()) == []
    assert opened == []


def test_folder_gets_standings_html(runner, tmp_path: Path) -> None:
    folder = tmp_path / "pages"
    folder.mkdir()
    result = runner.invoke(standings, [str(folder)])
    assert result.exit_code == 0
    assert [path.name for path in folder.iterdir()] == ["standings.html"]


def test_existing_page_replaced(runner, work: Path) -> None:
    page = work / "standings.html"
    page.write_text("old", encoding="utf-8")
    result = runner.invoke(standings, [])
    assert result.exit_code == 0
    assert result.stderr == ""
    assert page.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")


def test_creates_missing_folder(runner, tmp_path: Path) -> None:
    path = tmp_path / "pages" / "week15.html"
    result = runner.invoke(standings, [str(path)])
    assert result.exit_code == 0
    assert path.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")


def test_creates_missing_folders_in_full(runner, tmp_path: Path) -> None:
    path = tmp_path / "pages" / "2049" / "week15.html"
    result = runner.invoke(standings, [str(path)])
    assert result.exit_code == 0
    assert path.is_file()


def test_output_folder_is_a_file(runner, tmp_path: Path, opened: list[str]) -> None:
    (tmp_path / "pages").write_text("x", encoding="utf-8")
    path = tmp_path / "pages" / "week15.html"
    result = runner.invoke(standings, [str(path)])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {path.parent}: {ALREADY_EXISTS}\n"
    assert result.stdout == ""
    assert opened == []


def test_folder_with_a_dot_gets_standings_html(runner, tmp_path: Path) -> None:
    # An existing folder is a folder whatever its name: `.old` is no
    # extension to refuse.
    folder = tmp_path / "pages.old"
    folder.mkdir()
    result = runner.invoke(standings, [str(folder)])
    assert result.exit_code == 0
    assert [path.name for path in folder.iterdir()] == ["standings.html"]


def _played(lge: LgeFile, winners: list[Team], by: int) -> LgeFile:
    """The file with its last week played: `winners[i]` wins game i by `by`."""
    week: list[Game] = []
    for game, winner in zip(lge.unplayed_weeks[-1], winners, strict=True):
        home = 10 + by if winner is game.home else 10
        away = 10 + by if winner is game.away else 10
        week.append(Game(game.home, home, game.away, away))
    return replace(
        lge,
        weeks=[*lge.weeks[:-1], week],
        unplayed_weeks=[*lge.unplayed_weeks[:-1], []],
        unplayed_regular_games=0,
    )


def test_week_15_certainties_hold_in_plain_standings() -> None:
    """Every way week 16 can go, played with the winner by 1 or by 40: each
    team the race calls in is in the first 4 of its conference, each it
    calls out is not, and each division it calls won is."""
    lge_path, dat_path = _week(15)
    lge = parse_lge(lge_path.read_bytes(), lge_path)
    touchdowns = touchdown_records(read_stats(dat_path.stem, dat_path.parent))
    picture = picture_of(lge, touchdowns=touchdowns)
    assert not isinstance(picture, NoBracket)
    outlooks = [outlook for race in picture.conferences for outlook in race.outlooks]
    games = lge.unplayed_weeks[-1]
    assert len(games) == 9
    for result in range(1 << len(games)):
        winners = [
            game.home if result >> index & 1 else game.away
            for index, game in enumerate(games)
        ]
        for by in (1, 40):
            played = _played(lge, winners, by)
            ranked = Standings(played, seed=0, touchdowns=touchdowns)
            field = {
                id(team)
                for conference in played.conferences
                for team in ranked.conference(conference)[:4]
            }
            leaders = {
                id(ranked.division(division)[0])
                for conference in played.conferences
                for division in conference.divisions
            }
            for outlook in outlooks:
                if outlook.clinched_berth:
                    assert id(outlook.team) in field
                if outlook.eliminated:
                    assert id(outlook.team) not in field
                if outlook.clinched_division:
                    assert id(outlook.team) in leaders


@pytest.mark.parametrize(
    ("option", "value"),
    [("--method", "game"), ("--view", "rankings"), ("--html", "standings.html")],
)
def test_removed_options_are_gone(runner, option: str, value: str) -> None:
    result = runner.invoke(standings, [option, value])
    assert result.exit_code == 2
    assert f"No such option '{option}'." in result.stderr
    assert result.stdout == ""
