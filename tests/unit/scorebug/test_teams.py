"""Which team a city stands for, and its pictures."""

import pytest

from athc.scorebug import teams
from athc.scorebug.bars import ARTS, find_emblem
from athc.scorebug.teams import (
    CBS_COLORS,
    CITIES,
    FBPRO_COLORS,
    NFL_CLASSIC_COLORS,
    NFL_MODERN_COLORS,
    OTHER_NAMES,
    PNFL_COLORS,
    UNKNOWN_COLOR,
    find_nicknames,
    find_team,
    load_teams,
    split_teams,
)


@pytest.fixture
def team_lines(monkeypatch, tmp_path):
    """Put other lines in place of teams.txt."""

    def write(text: str) -> None:
        (tmp_path / "data").mkdir()
        (tmp_path / "data" / "teams.txt").write_text(text, "utf-8")
        monkeypatch.setattr(teams, "files", lambda _: tmp_path)
        load_teams.cache_clear()
        split_teams.cache_clear()

    yield write
    # The next test reads the real file again.
    load_teams.cache_clear()
    split_teams.cache_clear()


def test_a_team_is_split_before_its_last_word_and_before_its_last_two():
    pairs = split_teams()
    assert ("Chicago", "Bears") in pairs
    assert ("Notre Dame", "Fighting Irish") in pairs
    assert ("Notre Dame Fighting", "Irish") in pairs


@pytest.mark.parametrize("city", CITIES)
def test_every_team_of_a_city_is_in_the_file(city):
    listed = {team.lower() for team in load_teams()}
    assert {f"{city} {name}".lower() for name in CITIES[city][1:]} <= listed


def test_the_file_is_sorted_and_has_no_team_twice():
    assert list(load_teams()) == sorted(set(load_teams()))


def test_lines_are_cleaned_and_a_single_word_is_no_team(team_lines):
    # With no final newline either.
    team_lines("Chicago Bears \n\nToronto")
    assert load_teams() == ("Chicago Bears", "Toronto")
    assert split_teams() == {("Chicago", "Bears")}


@pytest.mark.parametrize(
    ("city", "nickname", "name"),
    [
        ("Chicago", "", "cardinals"),
        ("New York", "", "giants"),
        ("Los Angeles", "", "chargers"),
        ("Tampa Bay", "bucs", "buccaneers"),
        ("Houston", "", "oilers"),
        ("Tennessee", "", "titans"),
        ("Washington", "", "redskins"),
        # The title names the teams the wrong way round.
        ("Denver", "vikings", "broncos"),
        # A team that moved to a city without one.
        ("Toledo", "bears", "bears"),
        ("Anaheim", "rams", "rams"),
        ("Toledo", "", ""),
        # A college that shares its nickname with an NFL team.
        ("Boston College", "eagles", ""),
    ],
)
def test_finds_the_team(city, nickname, name):
    assert find_team(city, nickname).name == name


@pytest.mark.parametrize(
    ("video", "nicknames"),
    [
        ("49W16 Dolphins@Chargers", ("dolphins", "chargers")),
        ("50W2 49ers @ Jets (replay)", ("49ers", "jets")),
        ("PNFL Super Bowl", ("", "")),
    ],
)
def test_reads_the_teams_from_the_title(video, nicknames):
    assert find_nicknames(video) == nicknames


# The teams of these cities are in another one too, and the pictures go by the team.
OTHER_HOMES = {
    "Arizona",
    "Indianapolis",
    "Las Vegas",
    "Oakland",
    "Phoenix",
    "San Diego",
    "St. Louis",
}


@pytest.mark.parametrize("city", [city for city in CITIES if city not in OTHER_HOMES])
def test_every_team_has_a_picture_of_every_kind(city):
    short, *names = CITIES[city]
    assert 2 <= len(short) <= 3
    for name in names:
        team = find_team(city, name)
        assert team.name == name
        assert team.cbs_color == CBS_COLORS[name]
        for art in ARTS:
            assert find_emblem(name, art, "left") is not None
            assert find_emblem(name, art, "right") is not None


@pytest.mark.parametrize(
    ("name", "art", "picture"),
    [
        ("broncos", "helmet", "helmets/broncos_left.png"),
        ("broncos", "classic", "logos/classic/broncos.png"),
        ("broncos", "modern", "logos/modern/broncos.png"),
        # No pictures from 1998.
        ("titans", "helmet", "logos/modern/titans.png"),
        ("titans", "classic", "logos/modern/titans.png"),
        # No modern one.
        ("oilers", "modern", "logos/classic/oilers.png"),
        ("", "helmet", None),
    ],
)
def test_falls_back_on_the_picture_a_team_has(name, art, picture):
    assert find_emblem(name, art, "left") == picture


@pytest.mark.parametrize(
    ("name", "art", "flips"),
    [
        ("browns", "helmet", True),
        ("browns", "modern", False),
        # A helmet too, but it was their real logo.
        ("bengals", "classic", False),
    ],
)
def test_only_helmets_turn_on_the_right(name, art, flips):
    left, right = (find_emblem(name, art, facing) for facing in ("left", "right"))
    assert (left != right) is flips


def test_the_la_logo_stays_out_of_st_louis():
    assert find_team("Los Angeles", "rams").has_modern_logo
    assert not find_team("St. Louis").has_modern_logo
    assert find_team("St. Louis", "cardinals").has_modern_logo


def test_every_nfl_team_has_a_city():
    playing = {name for _, *names in CITIES.values() for name in names}
    assert playing == set(CBS_COLORS)
    assert playing == set(NFL_CLASSIC_COLORS) | set(NFL_MODERN_COLORS)
    assert len(NFL_MODERN_COLORS) == 32
    assert len(NFL_CLASSIC_COLORS) == 31
    assert len(FBPRO_COLORS) == 30
    # The teams of this league.
    assert len(PNFL_COLORS) == 18
    assert set(PNFL_COLORS) < set(FBPRO_COLORS) < set(NFL_CLASSIC_COLORS)
    assert set(OTHER_NAMES.values()) <= playing
    # The 32 of today, the Oilers and the Redskins.
    assert len(playing) == 34


@pytest.mark.parametrize(
    ("city", "name", "pnfl", "classic", "modern"),
    [
        ("Miami", "dolphins", PNFL_COLORS, NFL_CLASSIC_COLORS, NFL_MODERN_COLORS),
        # Not in the league: the game's own colors of 1998.
        ("Buffalo", "bills", FBPRO_COLORS, NFL_CLASSIC_COLORS, NFL_MODERN_COLORS),
        # In neither game file.
        (
            "Cleveland",
            "browns",
            NFL_CLASSIC_COLORS,
            NFL_CLASSIC_COLORS,
            NFL_MODERN_COLORS,
        ),
        # There was no such team in 1998.
        ("Houston", "texans", NFL_MODERN_COLORS, NFL_MODERN_COLORS, NFL_MODERN_COLORS),
        (
            "Tennessee",
            "titans",
            NFL_MODERN_COLORS,
            NFL_MODERN_COLORS,
            NFL_MODERN_COLORS,
        ),
        # Nor is there today.
        ("Houston", "oilers", FBPRO_COLORS, NFL_CLASSIC_COLORS, NFL_CLASSIC_COLORS),
        # A team in a city without one.
        ("Toledo", "bears", FBPRO_COLORS, NFL_CLASSIC_COLORS, NFL_MODERN_COLORS),
    ],
)
def test_a_team_has_three_pairs(city, name, pnfl, classic, modern):
    team = find_team(city, name)
    assert team.pnfl == pnfl[name]
    assert team.classic == classic[name]
    assert team.modern == modern[name]


def test_the_commanders_have_the_redskins_older_colors():
    team = find_team("Washington", "commanders")
    assert team.pnfl == PNFL_COLORS["redskins"]
    assert team.classic == NFL_CLASSIC_COLORS["redskins"]
    assert team.modern == NFL_MODERN_COLORS["commanders"]


@pytest.mark.parametrize("city", CITIES)
def test_every_team_has_three_pairs_of_its_own(city):
    for name in CITIES[city][1:]:
        team = find_team(city, name)
        assert UNKNOWN_COLOR not in {*team.pnfl, *team.classic, *team.modern}


def test_an_unlisted_team_has_a_plain_color():
    team = find_team("Toledo")
    colors = {*team.pnfl, *team.classic, *team.modern}
    assert colors == {UNKNOWN_COLOR} == {team.cbs_color}
