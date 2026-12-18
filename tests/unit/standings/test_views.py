"""The console's standings table and the rankings view, on a small league
built in code."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import replace

import pytest

from athc.fbpro98_lge import (
    Conference,
    Division,
    Game,
    LgeFile,
    Record,
    ScheduledGame,
    Team,
    UnplayedGame,
)
from athc.fbpro98_standings import NoBracket, Standings
from athc.standings import (
    Picture,
    Split,
    difference,
    percentage,
    picture_of,
    rankings_lines,
    record,
    standings_lines,
)
from tests.unit.fbpro98_lge.conftest import build_empty_roster

NO_GAMES = Record(0, 0, 0, 0, 0)


# Conference name -> division name -> teams as (name, nickname).
Shape = Sequence[tuple[str, Sequence[tuple[str, Sequence[tuple[str, str]]]]]]
# Home team, home score, away team, away score, by team name.
Played = tuple[str, int, str, int]


def _league(shape: Shape, games: Sequence[Played] = ()) -> LgeFile:
    """One regular-season week per game."""
    teams = {
        name: Team(
            name=name, nickname=nickname, record=NO_GAMES, roster=build_empty_roster()
        )
        for _, divisions in shape
        for _, members in divisions
        for name, nickname in members
    }
    conferences: list[Conference] = []
    for conference_name, divisions in shape:
        built: list[Division] = []
        for division_name, members in divisions:
            in_division = [teams[name] for name, _ in members]
            built.append(Division(division_name, in_division))
        conferences.append(Conference(conference_name, built))
    weeks = [
        [Game(teams[home], home_score, teams[away], away_score)]
        for home, home_score, away, away_score in games
    ]
    return LgeFile(conferences=conferences, weeks=weeks)


# Two unnamed conferences; each has one two-team division and one one-team
# division, in opposite order, so the standings view pads the shorter block.
SHAPE: Shape = [
    (
        "",
        [
            ("East", [("Miami", "Dolphins"), ("Buffalo", "Bills")]),
            ("West", [("Denver", "Broncos")]),
        ],
    ),
    (
        "",
        [
            ("East", [("Dallas", "Cowboys")]),
            ("West", [("Seattle", "Seahawks"), ("Chicago", "Bears")]),
        ],
    ),
]
GAMES: list[Played] = [
    ("Miami", 24, "Buffalo", 17),
    ("Chicago", 7, "Miami", 21),
    ("Seattle", 27, "Chicago", 10),
    ("Buffalo", 20, "Dallas", 13),
    ("Denver", 14, "Chicago", 3),
    ("Miami", 30, "Seattle", 20),
    ("Seattle", 17, "Buffalo", 16),
    ("Chicago", 6, "Buffalo", 28),
    ("Dallas", 10, "Denver", 10),
]
HEADER = "W  L  T    PCT   HOME   AWAY  DIV  CONF  PF  PA  DIFF  STRK"


def _rankings(lge: LgeFile | None = None) -> list[str]:
    lge = lge or _league(SHAPE, GAMES)
    return rankings_lines(lge, Standings(lge), "PNFL")


def _with_bracket(lge: LgeFile) -> LgeFile:
    """Four playoff teams, two a conference, none set yet."""
    lge.unplayed_playoffs = [
        [UnplayedGame(None, None), UnplayedGame(None, None)],
        [UnplayedGame(None, None)],
    ]
    return lge


def _standings(lge: LgeFile, picture: Picture | NoBracket | None = None) -> list[str]:
    return standings_lines(
        lge, Standings(lge), picture_of(lge) if picture is None else picture
    )


TABLE_HEADER = HEADER + "  PLAYOFF %"


def _name(line: str) -> str:
    """A team line's first word, its mark prefix left out."""
    return re.sub(r"^[*zyxe]-", "", line.split()[0])


def test_divisions_in_file_order_with_blank_lines() -> None:
    # The regular season is over: the division winners take the places and
    # are marked z-, the rest e-.
    assert _standings(_with_bracket(_league(SHAPE, GAMES))) == [
        "AFC EAST            " + TABLE_HEADER,
        "z-Miami Dolphins    3  0  0  1.000    2-0    1-0  1-0   1-0  75  44   +31    W3       100%",
        "e-Buffalo Bills     2  2  0   .500    1-0    1-2  0-1   0-1  81  60   +21    W1         0%",
        "",
        "AFC WEST            " + TABLE_HEADER,
        "z-Denver Broncos    1  0  1   .625    1-0  0-0-1  0-0   0-0  24  13   +11     -       100%",
        "",
        "NFC EAST            " + TABLE_HEADER,
        "z-Dallas Cowboys    0  1  1   .125  0-0-1    0-1  0-0   0-0  23  30    -7     -       100%",
        "",
        "NFC WEST            " + TABLE_HEADER,
        "z-Seattle Seahawks  2  1  0   .667    2-0    0-1  1-0   1-0  64  56    +8    W1       100%",
        "e-Chicago Bears     0  4  0   .000    0-2    0-2  0-1   0-1  26  90   -64    L4         0%",
    ]  # fmt: skip


@pytest.mark.parametrize("mark", ["*", "z", "y", "x", "e", None])
def test_mark_leads_the_name(mark: str | None) -> None:
    # Each mark as NFL.com writes it, a letter and a dash; none without one.
    lge = _with_bracket(_league(SHAPE, GAMES))
    picture = picture_of(lge)
    assert isinstance(picture, Picture)
    first, *rest = picture.conferences
    outlooks = tuple(
        replace(outlook, mark=mark) if outlook.team.name == "Miami" else outlook
        for outlook in first.outlooks
    )
    changed = replace(picture, conferences=(replace(first, outlooks=outlooks), *rest))
    miami = _standings(lge, changed)[1]
    expected = "Miami Dolphins" if mark is None else f"{mark}-Miami Dolphins"
    assert miami.startswith(expected + " ")


def test_no_conference_lines() -> None:
    # Only division headers, team rows and the blank lines between divisions.
    lines = _standings(_with_bracket(_league(SHAPE, GAMES)))
    headers = [line for line in lines if line.endswith("PLAYOFF %")]
    assert [header.split()[:2] for header in headers] == [
        ["AFC", "EAST"],
        ["AFC", "WEST"],
        ["NFC", "EAST"],
        ["NFC", "WEST"],
    ]
    assert len(lines) == len(headers) + 6 + 3


def test_playoff_percent_column() -> None:
    # Buffalo hosts Miami twice: Buffalo takes the division (and a place)
    # only by winning both. Denver has its division.
    lge = _with_bracket(_league(SHAPE, GAMES))
    teams = {team.name: team for team in lge.teams}
    game = ScheduledGame(teams["Buffalo"], teams["Miami"])
    lge.unplayed_weeks = [[game], [replace(game)]]
    lge.unplayed_regular_games = 2
    cells = {_name(line): line.split()[-1] for line in _standings(lge) if line}
    assert cells["Denver"] == "100%"
    assert cells["Chicago"] == "0%"
    assert cells["Miami"] not in ("100%", "0%")
    assert cells["Buffalo"] not in ("100%", "0%")


def test_no_column_without_a_bracket() -> None:
    lge = _league(SHAPE, GAMES)
    lines = _standings(lge)
    assert lines[0] == "AFC EAST          " + HEADER
    assert all("%" not in line for line in lines)


def test_clinched_winner_on_top() -> None:
    # A picture that has Buffalo, second by the game's tie-breakers, clinch
    # the division: it goes on top.
    lge = _with_bracket(_league(SHAPE, GAMES))
    picture = picture_of(lge)
    assert isinstance(picture, Picture)
    first, *rest = picture.conferences
    outlooks = tuple(
        replace(outlook, clinched_division=outlook.team.name == "Buffalo")
        if outlook.team.name in ("Miami", "Buffalo")
        else outlook
        for outlook in first.outlooks
    )
    changed = replace(picture, conferences=(replace(first, outlooks=outlooks), *rest))
    lines = _standings(lge, changed)
    assert [_name(line) for line in lines[1:3]] == ["Buffalo", "Miami"]


def test_rankings_view() -> None:
    assert _rankings() == [
        "PNFL",
        " " * 21 + HEADER,
        "1  Miami Dolphins    3  0  0  1.000    2-0    1-0  1-0   1-0  75  44   +31    W3",
        "2  Seattle Seahawks  2  1  0   .667    2-0    0-1  1-0   1-0  64  56    +8    W1",
        "3  Denver Broncos    1  0  1   .625    1-0  0-0-1  0-0   0-0  24  13   +11     -",
        "4  Buffalo Bills     2  2  0   .500    1-0    1-2  0-1   0-1  81  60   +21    W1",
        "5  Dallas Cowboys    0  1  1   .125  0-0-1    0-1  0-0   0-0  23  30    -7     -",
        "6  Chicago Bears     0  4  0   .000    0-2    0-2  0-1   0-1  26  90   -64    L4",
    ]


def test_rankings_view_shows_an_unknown_place_by_its_number() -> None:
    """The final, Miami against Denver, is set but not played: the four teams
    out of it are known, its two are not."""
    lge = _league(SHAPE, GAMES)
    teams = {team.name: team for team in lge.teams}
    lge.unplayed_playoffs = [[UnplayedGame(home=teams["Miami"], away=teams["Denver"])]]
    # Columns as wide as the teams shown: no 1.000 or 0-0-1 away record.
    assert _rankings(lge) == [
        "PNFL",
        " " * 21 + "W  L  T   PCT   HOME  AWAY  DIV  CONF  PF  PA  DIFF  STRK",
        "1",
        "2",
        "3  Seattle Seahawks  2  1  0  .667    2-0   0-1  1-0   1-0  64  56    +8    W1",
        "4  Buffalo Bills     2  2  0  .500    1-0   1-2  0-1   0-1  81  60   +21    W1",
        "5  Dallas Cowboys    0  1  1  .125  0-0-1   0-1  0-0   0-0  23  30    -7     -",
        "6  Chicago Bears     0  4  0  .000    0-2   0-2  0-1   0-1  26  90   -64    L4",
    ]


def test_named_conference_keeps_its_name() -> None:
    lge = _league([("Big", [("North", [("A", "")]), ("South", [("B", "")])])])
    lines = _standings(lge)
    assert [line.split()[:2] for line in lines if line.endswith("STRK")] == [
        ["BIG", "NORTH"],
        ["BIG", "SOUTH"],
    ]


@pytest.mark.parametrize(
    ("split", "text"),
    [
        (Split(0, 0, 0), ".000"),
        (Split(0, 3, 0), ".000"),
        (Split(1, 1, 0), ".500"),
        (Split(0, 0, 1), ".250"),
        (Split(2, 1, 0), ".667"),
        (Split(1, 2, 0), ".333"),
        (Split(13, 3, 0), ".813"),
        (Split(9, 7, 0), ".563"),
        (Split(3, 0, 0), "1.000"),
    ],
    ids=[
        "no games",
        "no wins",
        "half",
        "a tie is a quarter of a win",
        "above a half rounds up",
        "below a half rounds down",
        "a half rounds up",
        "another half rounds up",
        "all wins",
    ],
)
def test_percentage(split: Split, text: str) -> None:
    assert percentage(split) == text


@pytest.mark.parametrize(
    ("split", "text"),
    [(Split(2, 1, 0), "2-1"), (Split(0, 1, 1), "0-1-1"), (Split(0, 0, 0), "0-0")],
    ids=["no ties", "ties", "no games"],
)
def test_record(split: Split, text: str) -> None:
    assert record(split) == text


@pytest.mark.parametrize(
    ("points_for", "points_against", "text"),
    [(164, 141, "+23"), (104, 112, "-8"), (10, 10, "0")],
    ids=["ahead", "behind", "even"],
)
def test_difference(points_for: int, points_against: int, text: str) -> None:
    assert difference(points_for, points_against) == text
