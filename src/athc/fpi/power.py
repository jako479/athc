"""The FPI tab's rows: each team's power index, its rank and trend, the
offense's and defense's parts of it, and the ranks of the schedule played
and left.

FPI is the team's FiveThirtyEight Elo rating (`athc.standings.elo`) as
points against an average team. Everything comes from the regular-season
games.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from athc.fbpro98_lge import LgeFile, Team
from athc.standings.elo import START, ratings
from athc.standings.records import Split, rows_of

POINTS = 25.0
"""Elo points to a point of margin: FiveThirtyEight's rule of thumb."""


@dataclass(frozen=True, slots=True)
class PowerRow:
    """One team's FPI tab values."""

    team: Team
    record: Split
    """Its regular-season record."""

    fpi: float
    """Points above or below an average team."""

    rank: int
    """By FPI, 1 the best; level teams in file order, each with its own
    rank."""

    trend: int | None
    """Its rank the week before less its rank now; None until two weeks have
    games."""

    offense: float
    """The offense's part of FPI."""

    defense: float
    """The defense's part of FPI; with `offense` it adds up to `fpi`."""

    sos: int | None
    """The rank of the schedule played, 1 the hardest; None for a team
    without a game."""

    remaining_sos: int | None
    """The rank of the schedule left, 1 the hardest; None for a team without
    a game left."""


def fpi_of(rating: float) -> float:
    """An Elo rating as points above or below an average team."""
    return (rating - START) / POINTS


def power_rows(lge: LgeFile) -> list[PowerRow]:
    """Every team's row, in rank order."""
    teams = lge.teams
    rows = rows_of(lge)
    fpi = {key: fpi_of(rating) for key, rating in ratings(lge).items()}
    rank = _ranks(teams, fpi)
    # The week before: every played week but the latest one with a game.
    played = [index for index, week in enumerate(lge.weeks) if week]
    before: dict[int, int] = {}
    if len(played) > 1:
        earlier = ratings(lge, played[-1])
        before = _ranks(teams, {key: fpi_of(rating) for key, rating in earlier.items()})
    faced: dict[int, list[int]] = {id(team): [] for team in teams}
    for week in lge.weeks:
        for game in week:
            faced[id(game.home)].append(id(game.away))
            faced[id(game.away)].append(id(game.home))
    left: dict[int, list[int]] = {id(team): [] for team in teams}
    for week in lge.unplayed_weeks:
        for game in week:
            left[id(game.home)].append(id(game.away))
            left[id(game.away)].append(id(game.home))
    sos = _schedule_ranks(teams, faced, fpi)
    remaining = _schedule_ranks(teams, left, fpi)
    # The league's points per team per game: what an average team scores,
    # and allows.
    team_games = sum(len(opponents) for opponents in faced.values())
    average = (
        sum(row.points_for for row in rows.values()) / team_games if team_games else 0.0
    )
    found: list[PowerRow] = []
    for team in teams:
        key = id(team)
        row = rows[key]
        games = len(faced[key])
        scored = row.points_for / games - average if games else 0.0
        allowed = average - row.points_against / games if games else 0.0
        found.append(
            PowerRow(
                team=team,
                record=row.overall,
                fpi=fpi[key],
                rank=rank[key],
                trend=before[key] - rank[key] if before else None,
                # Half of FPI each, moved by how the team's points split:
                # the two add up to FPI.
                offense=(fpi[key] + scored - allowed) / 2,
                defense=(fpi[key] - scored + allowed) / 2,
                sos=sos.get(key),
                remaining_sos=remaining.get(key),
            )
        )
    return sorted(found, key=lambda row: row.rank)


def _ranks(teams: Sequence[Team], values: Mapping[int, float]) -> dict[int, int]:
    """Each listed team's rank by its value, keyed by `id(team)`: 1 the
    highest, level teams in the order given, each with its own rank."""
    # A sort keeps level teams in their given order.
    ordered = sorted(teams, key=lambda team: -values[id(team)])
    return {id(team): place for place, team in enumerate(ordered, 1)}


def _schedule_ranks(
    teams: Sequence[Team], opponents: Mapping[int, list[int]], fpi: Mapping[int, float]
) -> dict[int, int]:
    """The rank of each team's schedule, 1 the hardest: its opponents'
    average FPI, an opponent once per game. Only the teams with a game."""
    average = {
        key: sum(fpi[other] for other in listed) / len(listed)
        for key, listed in opponents.items()
        if listed
    }
    return _ranks([team for team in teams if id(team) in average], average)
