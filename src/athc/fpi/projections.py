"""The Projections tab's rows: each team's projected record, and its share of
the seasons drawn in which it makes the playoffs, wins its division, is still
in at each later playoff round and wins the last.

A team's chance in a game is its Elo chance (`athc.standings.elo`), from the
ratings after the played games; they do not move inside a drawn season. Each
drawn season plays the regular-season games left, is seeded by the standings
library (`PlayoffRace.seeding`), then plays the bracket: a round the file has
in full as the file has it, any other paired from the seeds, in each
conference the worst seeds left, best against worst.
"""

from __future__ import annotations

import random
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction

from athc.fbpro98_lge import Game, LgeFile, Team, UnplayedGame
from athc.fbpro98_standings import (
    Bracket,
    NoBracket,
    PlayoffRace,
    Seeding,
    Standings,
    TeamTouchdownRecord,
    bracket_of,
    playoff_rounds,
)
from athc.standings.elo import home_chance, ratings
from athc.standings.records import rows_of

SIMULATIONS = 10_000
"""Seasons drawn."""

NO_BRACKET = "The playoff rounds do not form a bracket."
"""Why not, when the file's playoff rounds cannot be played as a bracket."""


@dataclass(frozen=True, slots=True)
class Projection:
    """One team's Projections tab values."""

    team: Team
    wins: float
    """Wins so far plus its chance in each regular-season game left: exact,
    not drawn. Ties are in neither number."""

    losses: float
    playoff: Fraction | None
    """The share of the seasons drawn in which it makes the playoffs; None
    without a bracket, as the two below."""

    division: Fraction | None
    """The share in which it wins its division."""

    rounds: tuple[Fraction, ...]
    """The share in which it is still in when each round after the first is
    played; empty without a bracket."""

    champion: Fraction | None
    """The share in which it wins the last round."""


@dataclass(frozen=True, slots=True)
class Projections:
    """The Projections tab."""

    rows: tuple[Projection, ...]
    """In file order."""

    round_names: tuple[str, ...]
    """One per entry of `Projection.rounds`: `DIV`, `CONF`, `SB`, `RD 2`."""

    no_bracket: str | None
    """Why the playoffs cannot be drawn, a sentence; None with a bracket."""


# One playoff game: its two teams by `id(team)`, and its winner once played.
type _Game = tuple[int, int, int | None]


def round_names(rounds: int, conferences: int) -> tuple[str, ...]:
    """The name of each playoff round after the first, of `rounds` rounds.
    The last is `SB`; with two conferences the one before is `CONF` and the
    one before that `DIV`; any other is `RD <n>`, numbered from the first."""
    named = {rounds: "SB"}
    if conferences == 2:
        named |= {rounds - 1: "CONF", rounds - 2: "DIV"}
    return tuple(named.get(number, f"RD {number}") for number in range(2, rounds + 1))


def projections_of(
    lge: LgeFile,
    *,
    touchdowns: Iterable[TeamTouchdownRecord] = (),
    seed: int = 0,
) -> Projections:
    """Every team's projection. `seed` repeats the coin toss and the seasons
    drawn.

    Raises:
        StandingsError: a touchdown record for a team the file does not
            have, or a second record for one team.
    """
    records = tuple(touchdowns)
    rating = ratings(lge)
    wins, losses = _projected_records(lge, rating)

    def without(reason: str) -> Projections:
        # The check a race makes: the records must fit the file.
        Standings(lge, touchdowns=records)
        rows = tuple(
            Projection(team, wins[id(team)], losses[id(team)], None, None, (), None)
            for team in lge.teams
        )
        return Projections(rows=rows, round_names=(), no_bracket=reason)

    bracket = bracket_of(lge)
    if isinstance(bracket, NoBracket):
        return without(bracket.reason)
    inside = _inside_rounds(lge, bracket)
    if inside is None:
        return without(NO_BRACKET)
    race = PlayoffRace(lge, bracket, touchdowns=records, seed=seed)
    tally = _Tally(lge)
    _draw(lge, race, bracket, inside, rating, random.Random(seed), tally)
    rows = tuple(
        Projection(
            team=team,
            wins=wins[id(team)],
            losses=losses[id(team)],
            playoff=_share(tally.reached[0][id(team)]),
            division=_share(tally.division[id(team)]),
            rounds=tuple(_share(count[id(team)]) for count in tally.reached[1:]),
            champion=_share(tally.champion[id(team)]),
        )
        for team in lge.teams
    )
    names = round_names(len(tally.reached), len(lge.conferences))
    return Projections(rows=rows, round_names=names, no_bracket=None)


class _Tally:
    """How many of the seasons drawn each team did each thing in, by
    `id(team)`."""

    def __init__(self, lge: LgeFile) -> None:
        keys = [id(team) for team in lge.teams]
        self.division = dict.fromkeys(keys, 0)
        self.reached = [dict.fromkeys(keys, 0) for _ in playoff_rounds(lge)]
        """Per playoff round: still in when it is played."""
        self.champion = dict.fromkeys(keys, 0)


def _share(count: int) -> Fraction:
    return Fraction(count, SIMULATIONS)


def _projected_records(
    lge: LgeFile, rating: Mapping[int, float]
) -> tuple[dict[int, float], dict[int, float]]:
    """Each team's wins and losses so far plus its chance in each
    regular-season game left, keyed by `id(team)`."""
    rows = rows_of(lge)
    wins = {key: float(row.overall.wins) for key, row in rows.items()}
    losses = {key: float(row.overall.losses) for key, row in rows.items()}
    for week in lge.unplayed_weeks:
        for game in week:
            home, away = id(game.home), id(game.away)
            chance = home_chance(rating[home], rating[away])
            wins[home] += chance
            losses[home] += 1 - chance
            wins[away] += 1 - chance
            losses[away] += chance
    return wins, losses


def _inside_rounds(lge: LgeFile, bracket: Bracket) -> tuple[int, ...] | None:
    """Each round's games per conference, for the rounds played inside the
    conferences: every round but a two-conference league's last, its two
    conference champions' game. None when the rounds do not form a bracket:
    a round's games do not split evenly between the conferences or need more
    teams than are left, or the rounds do not leave one champion."""
    conferences = len(lge.conferences)
    counts = [len(played) + len(unplayed) for played, unplayed in playoff_rounds(lge)]
    final = conferences == 2
    if conferences > 2 or (final and counts[-1] != 1):
        return None
    # A conference with fewer teams than places cannot fill them.
    if any(
        sum(len(division.teams) for division in conference.divisions) < bracket.places
        for conference in lge.conferences
    ):
        return None
    left = bracket.places
    inside: list[int] = []
    for games in counts[:-1] if final else counts:
        per, odd = divmod(games, conferences)
        if odd or 2 * per > left:
            return None
        left -= per
        inside.append(per)
    return tuple(inside) if left == 1 else None


def _draw(
    lge: LgeFile,
    race: PlayoffRace,
    bracket: Bracket,
    inside: Sequence[int],
    rating: Mapping[int, float],
    rng: random.Random,
    tally: _Tally,
) -> None:
    """Draw `SIMULATIONS` seasons into `tally`."""
    conference_of = {
        id(team): number
        for number, conference in enumerate(lge.conferences)
        for division in conference.divisions
        for team in division.teams
    }
    known = [_known(played, unplayed) for played, unplayed in playoff_rounds(lge)]
    odds = [
        home_chance(rating[id(game.home)], rating[id(game.away)]) for game in race.games
    ]
    # After the regular season nothing in it is drawn: one seeding serves
    # every season, and the file's playoff games may name the field.
    settled = (
        None
        if race.games
        else _field(race.seeding((), rng), race.named_field, bracket.places)
    )
    for _ in range(SIMULATIONS):
        if settled is None:
            winners = [
                game.home if rng.random() < chance else game.away
                for game, chance in zip(race.games, odds, strict=True)
            ]
            seeds, firsts = _field(race.seeding(winners, rng), None, bracket.places)
        else:
            seeds, firsts = settled
        for key in firsts:
            tally.division[key] += 1
        alive = [list(conference) for conference in seeds]
        for number, games in enumerate(known):
            reached = tally.reached[number]
            for conference in alive:
                for key in conference:
                    reached[key] += 1
            if games is None or not _fits(games, alive):
                # A two-conference league's last round has no games per
                # conference: it is the two teams left.
                games = _paired(alive, inside[number] if number < len(inside) else None)
            for one, other, winner in games:
                if winner is None:
                    # No home edge: the first team is no more likely to win.
                    chance = home_chance(rating[one], rating[other])
                    winner = one if rng.random() < chance else other
                loser = other if winner == one else one
                alive[conference_of[loser]].remove(loser)
        (champion,) = (key for conference in alive for key in conference)
        tally.champion[champion] += 1


def _field(
    seedings: Sequence[Seeding], named: frozenset[int] | None, places: int
) -> tuple[list[list[int]], list[int]]:
    """Each conference's playoff teams, best seed first, and the division
    winners among them, all by `id(team)`: the first `places` of each
    seeding; with `named`, the teams the file's playoff games name instead,
    in seeding order, however they split between the conferences (the game
    picks its own field)."""
    if named is not None:
        seeds = [
            [id(team) for team in seeding.order if id(team) in named]
            for seeding in seedings
        ]
        firsts = [
            id(team)
            for seeding in seedings
            for team in seeding.division_winners
            if id(team) in named
        ]
        return seeds, firsts
    seeds = [[id(team) for team in seeding.order[:places]] for seeding in seedings]
    firsts = [id(team) for seeding in seedings for team in seeding.division_winners]
    return seeds, firsts


def _known(
    played: Sequence[Game], unplayed: Sequence[UnplayedGame]
) -> list[_Game] | None:
    """A playoff round the file has in full: its played games with their
    winners, then its games not played yet. None when a game does not name
    both teams yet."""
    games: list[_Game] = [
        # A playoff game never ends tied: the game plays overtime until it
        # does not.
        (
            id(game.home),
            id(game.away),
            id(game.home) if game.home_score > game.away_score else id(game.away),
        )
        for game in played
    ]
    for pairing in unplayed:
        if pairing.home is None or pairing.away is None:
            return None
        games.append((id(pairing.home), id(pairing.away), None))
    return games


def _fits(games: Sequence[_Game], alive: Sequence[Sequence[int]]) -> bool:
    """The file's round can be played by the teams still in: each team in it
    is still in and plays once. Its games may cross the conferences, as the
    PCFL's do."""
    still_in = {key for conference in alive for key in conference}
    seen: set[int] = set()
    for one, other, _ in games:
        if one == other or one in seen or other in seen:
            return False
        if one not in still_in or other not in still_in:
            return False
        seen |= {one, other}
    return True


def _paired(alive: Sequence[Sequence[int]], per: int | None) -> list[_Game]:
    """A round paired from the seeds, `per` games a conference: in each
    conference the worst `2 x per` seeds left play, best against worst, and
    the rest sit out. With no `per`, the last round of a two-conference
    league: the two teams left.

    When a conference has too few teams left (a field the file named that
    does not split between the conferences), the league's worst seeds left
    play instead, best against worst, a conference's Nth team left before
    the next conference's."""
    if per is None:
        one, other = (key for conference in alive for key in conference)
        return [(one, other, None)]
    if all(len(conference) >= 2 * per for conference in alive):
        groups = [(list(conference), per) for conference in alive]
    else:
        merged = sorted(
            (place, number, key)
            for number, conference in enumerate(alive)
            for place, key in enumerate(conference)
        )
        groups = [([key for _, _, key in merged], per * len(alive))]
    games: list[_Game] = []
    for teams, count in groups:
        playing = teams[len(teams) - 2 * count :]
        games += [(playing[index], playing[-1 - index], None) for index in range(count)]
    return games
