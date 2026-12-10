"""Leagues for the fbpro98_standings tests.

`build_league` makes an `LgeFile` in code from a shape of team names and the
games by name; `win` writes one game. `real_lge` reads a real `.lge` from the
fbpro98_lge test data; `real_touchdowns` reads a real `.dat` from the
fbpro98_stats test data as team touchdown records. Every W-L-T record
(`Team.record`) stays at zero: the library works from the games, never from
it.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from athc.fbpro98_lge import (
    Conference,
    Division,
    Game,
    LgeFile,
    Record,
    Team,
    parse_lge,
)
from athc.fbpro98_standings import TeamTouchdownRecord
from athc.fbpro98_stats import read_stats
from tests.unit.fbpro98_lge.conftest import build_empty_roster

UNIT = Path(__file__).resolve().parents[1]
LGE_DATA = UNIT / "fbpro98_lge" / "data"
STATS_DATA = UNIT / "fbpro98_stats" / "data"
NO_GAMES = Record(0, 0, 0, 0, 0)


# Conferences, each a list of divisions, each a list of team names.
Shape = Sequence[Sequence[Sequence[str]]]
# Home team, home score, away team, away score.
Played = tuple[str, int, str, int]


def win(winner: str, loser: str, by: int = 10) -> Played:
    """A game the first team won by `by` points, at home."""
    return (winner, 10 + by, loser, 10)


def build_league(
    shape: Shape,
    games: Sequence[Played] = (),
    playoffs: Sequence[Sequence[Played]] = (),
) -> LgeFile:
    """Conferences `C1`.. and divisions `D1`.. in file order; one
    regular-season week per game; one playoff round per inner list."""
    teams = {
        name: Team(name=name, nickname="", record=NO_GAMES, roster=build_empty_roster())
        for conference in shape
        for division in conference
        for name in division
    }
    conferences: list[Conference] = []
    count = 0
    for conference_number, conference in enumerate(shape, 1):
        divisions: list[Division] = []
        for division_names in conference:
            count += 1
            members = [teams[name] for name in division_names]
            divisions.append(
                Division(name=f"D{count}", teams=members, standings=list(members))
            )
        members = [team for division in divisions for team in division.teams]
        conferences.append(
            Conference(
                name=f"C{conference_number}",
                divisions=divisions,
                standings=members,
            )
        )

    def game(played: Played) -> Game:
        home, home_score, away, away_score = played
        return Game(teams[home], home_score, teams[away], away_score)

    return LgeFile(
        conferences=conferences,
        weeks=[[game(played)] for played in games],
        playoffs=[
            [game(played) for played in games_in_round] for games_in_round in playoffs
        ],
    )


def real_lge(filename: str) -> LgeFile:
    """A real `.lge` from the fbpro98_lge test data."""
    path = LGE_DATA / filename
    return parse_lge(path.read_bytes(), path)


def real_touchdowns(filename: str) -> tuple[TeamTouchdownRecord, ...]:
    """The team touchdown records of a real `.dat`: one per team number in
    either season block, scored from the team's own block, allowed from its
    opponents', 0 where a block has no record for the team."""
    stats = read_stats(Path(filename).stem, STATS_DATA)
    scored = {number: team.touchdowns for number, team in stats.team_season.items()}
    allowed = {
        number: team.touchdowns for number, team in stats.opponents_season.items()
    }
    return tuple(
        TeamTouchdownRecord(number, scored.get(number, 0), allowed.get(number, 0))
        for number in sorted(scored.keys() | allowed.keys())
    )


def names(teams: Sequence[Team]) -> tuple[str, ...]:
    return tuple(team.name for team in teams)
