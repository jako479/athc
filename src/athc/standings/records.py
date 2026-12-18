"""Each team's standings row, from one league file's regular-season games."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction

from athc.fbpro98_lge import LgeFile, Team

_GRASS = 0  # a stadium type: grass and outdoors
_INDOORS = 2  # turf and indoors; 1 is turf and outdoors


@dataclass(frozen=True, slots=True)
class Split:
    """Wins, losses and ties in some of a team's games."""

    wins: int
    losses: int
    ties: int


@dataclass(frozen=True, slots=True)
class Row:
    """One team's standings values, from its regular-season games."""

    team: Team
    overall: Split
    home: Split
    away: Split
    division: Split
    """Against the team's own division."""

    conference: Split
    """Against the team's own conference."""

    points_for: int
    points_against: int
    streak: str
    """`W3`, `L2`: the run of wins or losses ending with the latest game; `-`
    when the latest game was a tie or none was played."""

    grass: Split
    """At a home team's grass stadium; the rest are on turf."""

    turf: Split
    indoors: Split
    """At a home team's indoor stadium; the rest are outdoors."""

    outdoors: Split
    overtime: Split
    """The games that went to overtime."""

    sos: Fraction
    """Strength of schedule: the opponents' combined W-L-T %, an opponent
    counted once per game against it; 0 with no game."""

    sov: Fraction
    """Strength of victory: the same over the games won; 0 with none."""

    vs_divisions: tuple[Split, ...]
    """Against each division, in file order across the conferences."""


@dataclass(frozen=True, slots=True)
class _Game:
    """One played regular-season game, from one team's side."""

    opponent: int
    """The opponent's `id(team)`."""

    opponent_division: int
    """The opponent's division, numbered in file order across conferences."""

    scored: int
    allowed: int
    home: bool
    division: bool
    conference: bool
    stadium: int
    """The home team's stadium type."""

    overtime: bool


def rows_of(lge: LgeFile) -> dict[int, Row]:
    """Each team's row, keyed by `id(team)`: teams are found by identity, so
    two teams that look the same never mix."""
    division_of: dict[int, int] = {}
    conference_of: dict[int, int] = {}
    division_number = 0
    for conference_number, conference in enumerate(lge.conferences):
        for division in conference.divisions:
            for team in division.teams:
                division_of[id(team)] = division_number
                conference_of[id(team)] = conference_number
            division_number += 1
    games: dict[int, list[_Game]] = {id(team): [] for team in lge.teams}
    for week in lge.weeks:
        for game in week:
            home, away = id(game.home), id(game.away)
            division = division_of[home] == division_of[away]
            conference = conference_of[home] == conference_of[away]
            stadium = game.home.stadium_type
            games[home].append(
                _Game(
                    opponent=away,
                    opponent_division=division_of[away],
                    scored=game.home_score,
                    allowed=game.away_score,
                    home=True,
                    division=division,
                    conference=conference,
                    stadium=stadium,
                    overtime=game.overtime,
                )
            )
            games[away].append(
                _Game(
                    opponent=home,
                    opponent_division=division_of[home],
                    scored=game.away_score,
                    allowed=game.home_score,
                    home=False,
                    division=division,
                    conference=conference,
                    stadium=stadium,
                    overtime=game.overtime,
                )
            )
    overall = {key: _split(played) for key, played in games.items()}
    return {
        id(team): _row(team, games[id(team)], overall, division_number)
        for team in lge.teams
    }


def _row(
    team: Team, games: list[_Game], overall: dict[int, Split], divisions: int
) -> Row:
    return Row(
        team=team,
        overall=overall[id(team)],
        home=_split(game for game in games if game.home),
        away=_split(game for game in games if not game.home),
        division=_split(game for game in games if game.division),
        conference=_split(game for game in games if game.conference),
        points_for=sum(game.scored for game in games),
        points_against=sum(game.allowed for game in games),
        streak=_streak(games),
        grass=_split(game for game in games if game.stadium == _GRASS),
        turf=_split(game for game in games if game.stadium != _GRASS),
        indoors=_split(game for game in games if game.stadium == _INDOORS),
        outdoors=_split(game for game in games if game.stadium != _INDOORS),
        overtime=_split(game for game in games if game.overtime),
        sos=_combined(overall[game.opponent] for game in games),
        sov=_combined(
            overall[game.opponent] for game in games if game.scored > game.allowed
        ),
        vs_divisions=tuple(
            _split(game for game in games if game.opponent_division == division)
            for division in range(divisions)
        ),
    )


def _combined(records: Iterable[Split]) -> Fraction:
    """The records' combined W-L-T %, a tie a quarter of a win; 0 with no
    game."""
    wins = ties = games = 0
    for split in records:
        wins += split.wins
        ties += split.ties
        games += split.wins + split.losses + split.ties
    return Fraction(4 * wins + ties, 4 * games) if games else Fraction(0)


def _split(games: Iterable[_Game]) -> Split:
    wins = losses = ties = 0
    for game in games:
        if game.scored > game.allowed:
            wins += 1
        elif game.scored < game.allowed:
            losses += 1
        else:
            ties += 1
    return Split(wins, losses, ties)


def _streak(games: list[_Game]) -> str:
    # The games are in week order, so the latest is last.
    if not games or games[-1].scored == games[-1].allowed:
        return "-"
    won = games[-1].scored > games[-1].allowed
    run = 0
    for game in reversed(games):
        if game.scored == game.allowed or (game.scored > game.allowed) != won:
            break
        run += 1
    return f"{'W' if won else 'L'}{run}"
