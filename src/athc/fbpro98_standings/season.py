"""One league file's season as numbers: each team's played regular-season
games, how far it went in the playoffs, what is left to play, and its net
touchdowns from the caller's records.

Teams are numbered 0..N-1 in file order (conference, division, team), the
order `LgeFile.teams` gives, and found by identity, so two teams that look
the same never mix.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from itertools import zip_longest

from athc.fbpro98_lge import Game, LgeFile, Team
from athc.fbpro98_standings.touchdowns import (
    TeamTouchdownRecord,
    net_touchdowns_by_team,
)


@dataclass(frozen=True, slots=True)
class Result:
    """One played regular-season game, from one team's side."""

    opponent: int
    scored: int
    allowed: int
    division: bool
    """The opponent was in the team's division."""

    conference: bool
    """The opponent was in the team's conference."""

    @property
    def won(self) -> bool:
        return self.scored > self.allowed

    @property
    def lost(self) -> bool:
        return self.scored < self.allowed


@dataclass(frozen=True, slots=True)
class Season:
    """A season ready to rank."""

    teams: tuple[Team, ...]
    """The file's teams in file order: team N is at index N."""

    division_of: tuple[int, ...]
    """Each team's division, numbered from 0 in file order across
    conferences."""

    conference_of: tuple[int, ...]
    """Each team's conference, numbered from 0 in file order."""

    results: tuple[tuple[Result, ...], ...]
    """Each team's played regular-season games, in week order."""

    regular_season_over: bool
    """No regular-season game is left to play."""

    playoff_round: tuple[int, ...]
    """The playoff round each team has reached: the latest round with a game,
    played or not, that names it, counted from 1; one more than the last
    round for the final's winner; 0 for a team no playoff game names."""

    playoffs_over: tuple[bool, ...]
    """Each team has no playoff game left: it lost a played playoff game, or
    won the final."""

    rounds_played: tuple[bool, ...]
    """Each playoff round has every one of its games played."""

    field_named: bool
    """Every playoff team is named by a playoff game, played or not: as many
    teams as the bracket holds."""

    net_touchdowns: tuple[int, ...]
    """Each team's regular-season touchdowns scored less allowed, from the
    caller's records; 0 for a team without a record."""

    def division_members(self, division: int) -> tuple[int, ...]:
        """The division's teams in file order."""
        return tuple(
            team for team, number in enumerate(self.division_of) if number == division
        )

    def ranking_known(self, team: int) -> bool:
        """Nothing left to play can move the team in the rankings: the
        regular season is over, every playoff team is named
        (one not named yet ranks below every playoff team), and either no
        playoff game names it, or it has no playoff game left and every game
        of its last round is played."""
        if not (self.regular_season_over and self.field_named):
            return False
        reached = self.playoff_round[team]
        if not reached:
            return True
        if not self.playoffs_over[team]:
            return False
        # The final's winner has reached one round more than there are.
        return self.rounds_played[min(reached, len(self.rounds_played)) - 1]


def season_of(lge: LgeFile, touchdowns: Iterable[TeamTouchdownRecord] = ()) -> Season:
    """The file's season: its regular-season games, its playoff games played
    and not, and the net touchdowns of `touchdowns`, one record per team
    number. A playoff round either list leaves out has no games there.

    Raises:
        StandingsError: a record for a team the file does not have, or a
        second record for one team.
    """
    teams = tuple(lge.teams)
    number = {id(team): index for index, team in enumerate(teams)}
    division_of: list[int] = []
    conference_of: list[int] = []
    division_number = 0
    for conference_number, conference in enumerate(lge.conferences):
        for division in conference.divisions:
            division_of += [division_number] * len(division.teams)
            conference_of += [conference_number] * len(division.teams)
            division_number += 1
    results: list[list[Result]] = [[] for _ in teams]
    for week in lge.weeks:
        for game in week:
            home, away = number[id(game.home)], number[id(game.away)]
            for team, other, scored, allowed in (
                (home, away, game.home_score, game.away_score),
                (away, home, game.away_score, game.home_score),
            ):
                results[team].append(
                    Result(
                        opponent=other,
                        scored=scored,
                        allowed=allowed,
                        division=division_of[team] == division_of[other],
                        conference=conference_of[team] == conference_of[other],
                    )
                )
    rounds = list(zip_longest(lge.playoffs, lge.unplayed_playoffs, fillvalue=()))
    playoff_round = [0] * len(teams)
    playoffs_over = [False] * len(teams)
    rounds_played: list[bool] = []
    named: set[int] = set()
    bracket = previous_games = 0
    for round_number, (played, unplayed) in enumerate(rounds, 1):
        # Rounds come in order, so a later round overwrites an earlier one
        # and a bye costs nothing.
        for pairing in unplayed:
            for team in (pairing.home, pairing.away):
                if team is not None:
                    playoff_round[number[id(team)]] = round_number
                    named.add(number[id(team)])
        for game in played:
            winner, loser = _winner_and_loser(game, number)
            playoff_round[loser] = round_number
            playoff_round[winner] = round_number + 1
            playoffs_over[loser] = True
            playoffs_over[winner] = round_number == len(rounds)
            named |= {winner, loser}
        rounds_played.append(not unplayed)
        # Each game holds two teams; the previous round's winners fill some
        # of the places and teams with a bye the rest.
        games = len(played) + len(unplayed)
        bracket += 2 * games - previous_games
        previous_games = games
    return Season(
        teams=teams,
        division_of=tuple(division_of),
        conference_of=tuple(conference_of),
        results=tuple(tuple(games) for games in results),
        regular_season_over=not lge.unplayed_regular_games,
        playoff_round=tuple(playoff_round),
        playoffs_over=tuple(playoffs_over),
        rounds_played=tuple(rounds_played),
        field_named=len(named) == bracket,
        net_touchdowns=net_touchdowns_by_team(touchdowns, len(teams)),
    )


def _winner_and_loser(game: Game, number: dict[int, int]) -> tuple[int, int]:
    # A playoff game cannot end tied: the game plays overtime until it does not.
    home, away = number[id(game.home)], number[id(game.away)]
    return (home, away) if game.home_score > game.away_score else (away, home)
