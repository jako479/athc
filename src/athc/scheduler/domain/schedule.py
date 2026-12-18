"""Schedule output data structures."""

from __future__ import annotations

from dataclasses import dataclass

from athc.scheduler.domain.league import Team

GAMES_PER_WEEK = 9  # 18 teams, all playing every week


@dataclass(frozen=True, slots=True)
class Game:
    week: int  # 1-indexed
    home: Team
    away: Team


@dataclass(frozen=True, slots=True)
class Schedule:
    games: tuple[Game, ...]

    def games_for(self, team: Team) -> tuple[Game, ...]:
        return tuple(g for g in self.games if team in (g.home, g.away))

    def home_games_for(self, team: Team) -> tuple[Game, ...]:
        return tuple(g for g in self.games if g.home == team)

    def away_games_for(self, team: Team) -> tuple[Game, ...]:
        return tuple(g for g in self.games if g.away == team)

    def games_by_week(self) -> dict[int, list[Game]]:
        """Each week's games, in week order; a week's games by away team,
        then home team."""
        by_week: dict[int, list[Game]] = {}
        for game in sorted(
            self.games, key=lambda g: (g.week, g.away.metro, g.home.metro)
        ):
            by_week.setdefault(game.week, []).append(game)
        return by_week

    def games_between(self, a: Team, b: Team) -> tuple[Game, ...]:
        return tuple(g for g in self.games if {g.home, g.away} == {a, b})
