"""The teams' records from the league file, on the PNFL's real files of 2047 and 2049."""

import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from athc.config import not_set_line
from athc.errors import AthcError, ConfigFileError, LeagueError
from athc.fbpro98_lge import LgeFile, parse_lge
from athc.scorebug import league
from athc.scorebug.display import Record
from athc.scorebug.league import (
    LeagueRecords,
    TeamName,
    find_league,
    open_league,
)
from athc.scorebug.messages import about_window
from tests.conftest import ACCESS_DENIED, FILE_NOT_FOUND, athc_toml, toml_error
from tests.unit.scorebug.conftest import Said

DATA = Path(__file__).parents[1] / "fbpro98_lge" / "data"
SEASON_OVER = "PNFL-after-super-bowl.lge"  # 2047
ROUND_1_OVER = "PNFL-after-round1.lge"  # 2047
IN_SEASON = "PNFL-2049-after-week14.lge"

type OpenFile = Callable[[str], LeagueRecords]


@pytest.fixture
def open_file(tmp_path: Path) -> OpenFile:
    """The records of a real league file, which is the league's only one."""

    def open_one(name: str) -> LeagueRecords:
        return LeagueRecords(Path(shutil.copy(DATA / name, tmp_path / "PNFL.lge")))

    return open_one


def called(nickname: str) -> TeamName:
    """A team as a title names it: without its city."""
    return TeamName("", nickname)


@pytest.mark.parametrize(
    ("away", "home", "week", "expected"),
    [
        ("steelers", "patriots", 1, (Record(0, 0), Record(0, 0))),
        ("broncos", "steelers", 15, (Record(8, 5, 1), Record(5, 8, 1))),
        ("broncos", "raiders", 16, (Record(9, 5, 1), Record(7, 8))),
        # The playoffs: the whole regular season's, whatever was played since.
        ("broncos", "dolphins", 17, (Record(9, 6, 1), Record(11, 5))),
        ("vikings", "dolphins", 19, (Record(11, 5), Record(11, 5))),
        # No such week, and the one before the first.
        ("vikings", "dolphins", 20, None),
        ("vikings", "dolphins", 0, None),
        # They meet, but in another week.
        ("broncos", "steelers", 14, None),
    ],
)
def test_a_title_tells_the_game(open_file: OpenFile, away, home, week, expected):
    records = open_file(SEASON_OVER)
    found = records.find_records(called(away), called(home), 47, week)
    assert found == expected


def test_each_record_stays_with_its_team_whoever_is_at_home(open_file: OpenFile):
    found = open_file(SEASON_OVER).find_records(
        called("steelers"), called("broncos"), 47, 15
    )
    assert found == (Record(5, 8, 1), Record(8, 5, 1))


@pytest.mark.parametrize("season", [46, 48])
def test_another_season_has_no_records(open_file: OpenFile, season: int):
    records = open_file(SEASON_OVER)
    teams = called("broncos"), called("steelers")
    assert records.find_records(*teams, season, 15) is None
    assert records.find_records(*teams, season, None) is None


@pytest.mark.parametrize(
    ("file", "away", "home", "expected"),
    [
        # Still to come, in week 15.
        (IN_SEASON, "falcons", "chargers", (Record(9, 5), Record(10, 4))),
        # They meet twice, each at home once: in week 15, still to come, and in week 2.
        (IN_SEASON, "broncos", "steelers", (Record(8, 6), Record(8, 6))),
        (IN_SEASON, "steelers", "broncos", (Record(1, 0), Record(0, 1))),
        # The same where both are played, in weeks 12 and 16.
        (SEASON_OVER, "raiders", "broncos", (Record(4, 7), Record(6, 4, 1))),
        (SEASON_OVER, "broncos", "raiders", (Record(9, 5, 1), Record(7, 8))),
        # Played in week 3, and never again: the other way around it is the same game.
        (IN_SEASON, "falcons", "jaguars", (Record(2, 0), Record(2, 0))),
        (IN_SEASON, "jaguars", "falcons", (Record(2, 0), Record(2, 0))),
        # Played in week 16, and still to come in round 2.
        (ROUND_1_OVER, "dolphins", "ravens", (Record(11, 5), Record(13, 3))),
        # The last one played: the final.
        (SEASON_OVER, "vikings", "dolphins", (Record(11, 5), Record(11, 5))),
    ],
)
def test_without_a_title_it_is_their_next_game_or_else_their_last(
    open_file: OpenFile, file, away, home, expected
):
    found = open_file(file).find_records(called(away), called(home), None, None)
    assert found == expected


def test_a_season_without_a_week_is_enough(open_file: OpenFile):
    found = open_file(SEASON_OVER).find_records(
        called("broncos"), called("steelers"), 47, None
    )
    assert found == (Record(8, 5, 1), Record(5, 8, 1))


@pytest.mark.parametrize("season_and_week", [(49, 16), (None, None)])
def test_a_file_that_is_behind_has_no_records(open_file: OpenFile, season_and_week):
    """Week 15 is not played in it yet, so what it has is too low for week 16."""
    records = open_file(IN_SEASON)
    teams = called("falcons"), called("giants")
    assert records.find_records(*teams, *season_and_week) is None


def test_a_team_is_known_by_its_city_if_it_has_no_nickname(open_file: OpenFile):
    records = open_file(SEASON_OVER)
    expected = Record(8, 5, 1), Record(5, 8, 1)
    for denver, pittsburgh in (("Denver", "Pittsburgh"), ("DENVER", "pittsburgh")):
        found = records.find_records(
            TeamName(denver, ""), TeamName(pittsburgh, ""), 47, 15
        )
        assert found == expected


@pytest.mark.parametrize(
    "nobody",
    [
        TeamName("Visitor", ""),
        TeamName("", ""),
        # Its nickname tells: this is not our team of that city.
        TeamName("Denver", "pioneers"),
    ],
)
def test_a_team_that_is_not_in_the_league_has_no_records(open_file: OpenFile, nobody):
    records = open_file(SEASON_OVER)
    steelers = called("steelers")
    assert records.find_records(nobody, steelers, 47, 15) is None
    assert records.find_records(steelers, nobody, 47, 15) is None


def test_a_city_of_two_teams_does_not_tell_which(
    open_file: OpenFile, monkeypatch: pytest.MonkeyPatch
):
    def parse_with_two_in_denver(buffer: bytes, path: Path) -> LgeFile:
        lge = parse_lge(buffer, path)
        (raiders,) = (team for team in lge.teams if team.nickname == "Raiders")
        raiders.name = "Denver"
        return lge

    monkeypatch.setattr(league, "parse_lge", parse_with_two_in_denver)
    records, steelers = open_file(SEASON_OVER), called("steelers")
    denver = TeamName("Denver", "")
    assert records.find_records(denver, steelers, 47, 15) is None
    found = records.find_records(denver._replace(nickname="broncos"), steelers, 47, 15)
    assert found == (Record(8, 5, 1), Record(5, 8, 1))


@pytest.mark.parametrize("nickname", ["niners", "49ers", "49ERS"])
def test_a_short_nickname_is_the_team_too(open_file: OpenFile, nickname: str):
    # They met in week 1.
    found = open_file(SEASON_OVER).find_records(
        called(nickname), called("cardinals"), 47, 1
    )
    assert found == (Record(0, 0), Record(0, 0))


@pytest.mark.parametrize(
    ("away", "home"),
    [
        # Of another league.
        ("huskies", "trojans"),
        # Never met in 2047.
        ("broncos", "seahawks"),
        ("broncos", "broncos"),
    ],
)
def test_two_teams_that_do_not_meet_have_no_records(open_file: OpenFile, away, home):
    records = open_file(SEASON_OVER)
    assert records.find_records(called(away), called(home), 47, 5) is None
    assert records.find_records(called(away), called(home), None, None) is None


def test_the_file_is_read_anew_for_each_game(open_file: OpenFile):
    records = open_file(IN_SEASON)
    teams = called("falcons"), called("giants")
    assert records.find_records(*teams, None, None) is None
    open_file("PNFL-2049-after-week15.lge")
    assert records.find_records(*teams, None, None) is not None


def _ask_twice(records: LeagueRecords) -> None:
    # As it is asked, while a window is followed: the trouble is not that window's.
    with about_window("1, process 7"):
        for _ in range(2):
            found = records.find_records(called("broncos"), called("steelers"), 47, 15)
            assert found is None


def test_a_missing_file_is_told_once(said: Said, tmp_path: Path):
    _ask_twice(LeagueRecords(tmp_path / "PNFL.lge"))
    assert said.lines == [f"WARNING {tmp_path / 'PNFL.lge'}: {FILE_NOT_FOUND}"]


def test_a_file_cut_in_half_is_told_once(said: Said, tmp_path: Path):
    path = tmp_path / "PNFL.lge"
    whole = (DATA / SEASON_OVER).read_bytes()
    path.write_bytes(whole[: len(whole) // 2])
    _ask_twice(LeagueRecords(tmp_path / "PNFL.lge"))
    (line,) = said.lines
    assert line.startswith(f"WARNING {path}: ")
    assert line.endswith("runs past the end of the file.")


def test_a_file_that_the_game_is_writing_is_told_once(
    said: Said, open_file: OpenFile, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    records, path = open_file(SEASON_OVER), tmp_path / "PNFL.lge"

    def refuse(self: Path) -> bytes:
        raise PermissionError(13, "Permission denied", str(self))

    with monkeypatch.context() as refused:
        refused.setattr(Path, "read_bytes", refuse)
        _ask_twice(records)
    assert said.lines == [f"WARNING {path}: {ACCESS_DENIED}"]
    # It is there again for the next game.
    assert records.find_records(called("broncos"), called("steelers"), 47, 15)


def test_each_trouble_has_its_own_line(said: Said, tmp_path: Path):
    path = tmp_path / "PNFL.lge"
    records = LeagueRecords(path)
    _ask_twice(records)
    path.write_bytes(b"")
    _ask_twice(records)
    assert said.lines == [
        f"WARNING {path}: {FILE_NOT_FOUND}",
        f"WARNING {path}: Empty file.",
    ]


def test_opens_the_file_that_the_settings_name(
    said: Said, tmp_path: Path, write_config, make_league
):
    shutil.copy(DATA / SEASON_OVER, tmp_path / "PNFL.lge")
    write_config(athc_toml("PNFL"))
    make_league("PNFL", f"[league]\npath = '{tmp_path}'\n")
    records = open_league()
    # The app says which file it is, as it does for one that the command names.
    assert said.lines == []
    assert records is not None
    assert records.file == tmp_path / "PNFL.lge"
    found = records.find_records(called("broncos"), called("steelers"), 47, 15)
    assert found == (Record(8, 5, 1), Record(5, 8, 1))


@pytest.mark.parametrize("settings", [None, "[athc]\n", '[athc]\nleague = " "\n'])
def test_no_league_is_no_trouble(said: Said, write_config, settings: str | None):
    if settings is not None:
        write_config(settings)
    assert open_league() is None
    assert said.lines == [
        "INFO Team records: from the stadium screen, as no league is set."
    ]


def test_a_league_without_its_folder_is_told(
    said: Said, write_config, make_league: Callable[..., Path]
):
    write_config(athc_toml("PNFL"))
    folder = make_league("PNFL", "[league]\n")
    assert open_league() is None
    assert said.lines == [f"WARNING {folder / 'league.toml'}: {not_set_line('path')}"]


def test_a_league_that_is_not_there_is_told(said: Said, config_dir, write_config):
    write_config(athc_toml("PNFL"))
    assert open_league() is None
    assert said.lines == [
        f"WARNING League 'PNFL' not found. No folder {config_dir / 'leagues' / 'PNFL'}."
        f" No league folders under {config_dir / 'leagues'}."
    ]


def test_every_line_of_broken_settings_is_told(said: Said, write_config, make_league):
    write_config(athc_toml("PNFL"))
    folder = make_league("PNFL", "[league]\nfolder = 'here'\n[leagues]\n")
    assert open_league() is None
    path = folder / "league.toml"
    assert said.lines == [
        f"WARNING {path}: Unknown key 'folder' in section 'league'.",
        f"WARNING {path}: Unknown section 'leagues'.",
    ]


def test_a_broken_athc_toml_is_told(said: Said, write_config):
    broken = "[athc\n"
    path = write_config(broken)
    assert open_league() is None
    assert said.lines == [f"WARNING {path}: {toml_error(broken)}"]


def test_a_file_that_is_named_is_the_one_that_is_read(said: Said, write_config):
    """Whatever its name is, and without a look at the settings."""
    write_config("[athc\n")
    records = find_league(DATA / SEASON_OVER, None)
    assert records is not None
    assert records.file == DATA / SEASON_OVER
    found = records.find_records(called("broncos"), called("steelers"), 47, 15)
    assert found == (Record(8, 5, 1), Record(5, 8, 1))
    assert said.lines == []


def test_a_league_that_is_named_is_the_one_that_is_read(
    said: Said, tmp_path: Path, write_config, make_league
):
    write_config(athc_toml("PCFL"))
    make_league("PNFL", f"[league]\npath = '{tmp_path}'\n")
    file = shutil.copy(DATA / IN_SEASON, tmp_path / "PNFL.lge")
    records = find_league(None, "PNFL")
    assert records is not None
    assert records.file == file
    assert said.lines == []


@pytest.mark.parametrize("name", [None, "", " "])
def test_none_is_named(said: Said, name: str | None):
    assert find_league(None, name) is None
    assert said.lines == []


def test_a_named_file_or_league_must_be_there(tmp_path: Path, make_league):
    """No warning, as with the settings: who names one wants that one."""
    file = tmp_path / "PNFL.lge"
    with pytest.raises(FileNotFoundError):
        find_league(file, None)
    file.write_bytes(b"")
    with pytest.raises(AthcError, match="Empty file"):
        find_league(file, None)
    with pytest.raises(LeagueError, match="League 'NOPE' not found"):
        find_league(None, "NOPE")
    make_league("PNFL", "[league]\n")
    with pytest.raises(ConfigFileError, match="League files folder is not set"):
        find_league(None, "PNFL")
    make_league("PCFL", f"[league]\npath = '{tmp_path}'\n")
    with pytest.raises(FileNotFoundError):
        find_league(None, "PCFL")
