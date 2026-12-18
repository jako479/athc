"""Leagues for the fbpro98_standings tests.

`build_league` makes an `LgeFile` in code from a shape of team names and the
games by name, played or not; `win` writes one game. `real_lge` reads a real
`.lge` from the fbpro98_lge test data; `real_touchdowns` reads a real `.dat`
from the fbpro98_stats test data as team touchdown records. Every W-L-T
record (`Team.record`) stays at zero: the library works from the games, never
from it.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import zip_longest
from pathlib import Path

from athc.fbpro98_lge import (
    Conference,
    Division,
    Game,
    LgeFile,
    Record,
    ScheduledGame,
    Team,
    UnplayedGame,
    parse_lge,
)
from athc.fbpro98_standings import TeamTouchdownRecord, touchdown_records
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
# An unplayed playoff game's home and away teams; None for one not set yet.
Pairing = tuple[str | None, str | None]
# An unplayed regular-season game's home and away teams.
Scheduled = tuple[str, str]


def win(winner: str, loser: str, by: int = 10) -> Played:
    """A game the first team won by `by` points, at home."""
    return (winner, 10 + by, loser, 10)


def build_league(
    shape: Shape,
    games: Sequence[Played] = (),
    playoffs: Sequence[Sequence[Played]] = (),
    *,
    unplayed: Sequence[Sequence[Pairing]] = (),
    unplayed_regular: int = 0,
    left: Sequence[Sequence[Scheduled]] = (),
) -> LgeFile:
    """Conferences `C1`.. and divisions `D1`.. in file order; one
    regular-season week per game, then one per inner list of `left` (games
    not played yet); one playoff round per inner list of `playoffs` (played
    games) and of `unplayed` (games not played yet), as many rounds as the
    longer has; `unplayed_regular` regular-season games left to play besides
    the ones `left` names."""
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
            divisions.append(Division(name=f"D{count}", teams=members))
        conferences.append(
            Conference(name=f"C{conference_number}", divisions=divisions)
        )

    def game(played: Played) -> Game:
        home, home_score, away, away_score = played
        return Game(teams[home], home_score, teams[away], away_score)

    def pairing(names: Pairing) -> UnplayedGame:
        home, away = (None if name is None else teams[name] for name in names)
        return UnplayedGame(home=home, away=away)

    rounds = list(zip_longest(playoffs, unplayed, fillvalue=()))
    return LgeFile(
        conferences=conferences,
        weeks=[[game(played)] for played in games] + [[] for _ in left],
        playoffs=[[game(played) for played in round_] for round_, _ in rounds],
        unplayed_regular_games=unplayed_regular + sum(map(len, left)),
        unplayed_weeks=[[] for _ in games]
        + [
            [ScheduledGame(home=teams[home], away=teams[away]) for home, away in week]
            for week in left
        ],
        unplayed_playoffs=[
            [pairing(names) for names in round_] for _, round_ in rounds
        ],
    )


def real_lge(filename: str) -> LgeFile:
    """A real `.lge` from the fbpro98_lge test data."""
    path = LGE_DATA / filename
    return parse_lge(path.read_bytes(), path)


def real_touchdowns(filename: str) -> tuple[TeamTouchdownRecord, ...]:
    """The team touchdown records of a real `.dat`."""
    return touchdown_records(read_stats(Path(filename).stem, STATS_DATA))


def names(teams: Sequence[Team]) -> tuple[str, ...]:
    return tuple(team.name for team in teams)
