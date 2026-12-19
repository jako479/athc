"""The playoff field: the bracket's places and byes per conference, and each
team's share of the field in one way the games left could go.

The field is the manual's reading: per conference, the first places of its
standings, division winners first; seed N is place N. An imagined season
leaves the teams of a tier in any order (see `ranker.Tiers`); each order
counts as equally likely, so a share is exact (`Fraction`).
"""

from __future__ import annotations

import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from math import prod

from athc.fbpro98_lge import Conference, LgeFile, ScheduledGame, Team
from athc.fbpro98_standings.ranker import Ranker, Tiers
from athc.fbpro98_standings.rules import DIVISION
from athc.fbpro98_standings.season import playoff_field, playoff_rounds, season_of
from athc.fbpro98_standings.touchdowns import TeamTouchdownRecord

NO_PLAYOFFS = "The league file has no playoff games."
UNEVEN_FIELD = "The playoff field does not split evenly between the conferences."
UNEVEN_BYES = "The first-round byes do not split evenly between the conferences."
TOO_MANY_DIVISIONS = "A conference has more divisions than playoff places."


@dataclass(frozen=True, slots=True)
class Bracket:
    """One conference's part of the playoff bracket."""

    places: int
    """Playoff teams per conference."""

    byes: int
    """First-round byes per conference: the first seeds."""


@dataclass(frozen=True, slots=True)
class NoBracket:
    """Why the league's bracket cannot be split between its conferences."""

    reason: str
    """A sentence."""


@dataclass(frozen=True, slots=True)
class Chances:
    """A team's shares of the orders one imagined season allows: 1 when it
    is sure, 0 when it is out."""

    berth: Fraction
    """Makes the playoffs."""

    division: Fraction
    """Wins its division."""

    bye: Fraction
    """Gets a first-round bye."""


@dataclass(frozen=True, slots=True)
class Seeding:
    """One conference in one imagined season, in one of the orders its tiers
    allow."""

    conference: Conference

    order: tuple[Team, ...]
    """Every team of the conference, best first: division winners first."""

    division_winners: tuple[Team, ...]
    """One per division with teams, in file order."""


def bracket_of(lge: LgeFile) -> Bracket | NoBracket:
    """Each conference's places and byes, from the file's playoff games; why
    not, when they do not split evenly."""
    field = playoff_field(lge)
    if not field:
        return NoBracket(NO_PLAYOFFS)
    conferences = len(lge.conferences)
    if field % conferences:
        return NoBracket(UNEVEN_FIELD)
    first_played, first_unplayed = playoff_rounds(lge)[0]
    # Teams not in a first-round game have a bye.
    byes = field - 2 * (len(first_played) + len(first_unplayed))
    if byes % conferences:
        return NoBracket(UNEVEN_BYES)
    places = field // conferences
    if any(_filled(conference) > places for conference in lge.conferences):
        return NoBracket(TOO_MANY_DIVISIONS)
    return Bracket(places=places, byes=byes // conferences)


class PlayoffRace:
    """The playoff field of the ways the games left could go.

    `games` are the regular-season games not played yet, by week, then in
    file order; `weeks` the week of each. `chances` takes one winner per
    game and gives every team its shares of that imagined season. The
    played season is built once.
    """

    def __init__(
        self,
        lge: LgeFile,
        bracket: Bracket,
        *,
        touchdowns: Iterable[TeamTouchdownRecord] = (),
        seed: int | None = None,
    ) -> None:
        self._bracket = bracket
        self._seed = seed
        self._season = season_of(lge, touchdowns)
        number = {id(team): index for index, team in enumerate(self._season.teams)}
        self.games: tuple[ScheduledGame, ...] = tuple(
            game for week in lge.unplayed_weeks for game in week
        )
        self.weeks: tuple[int, ...] = tuple(
            week for week, games in enumerate(lge.unplayed_weeks, 1) for _ in games
        )
        self._numbers = tuple(
            (number[id(game.home)], number[id(game.away)]) for game in self.games
        )
        season = self._season
        self.named_field: frozenset[int] | None = (
            frozenset(
                id(team)
                for team, reached in zip(
                    season.teams, season.playoff_round, strict=True
                )
                if reached
            )
            if season.field_named
            else None
        )
        """The playoff teams the file's playoff games name, by `id(team)`,
        once they name every one; None until then."""
        # Each conference, its teams and its divisions' numbers in the season.
        self._conferences: list[tuple[Conference, tuple[int, ...], tuple[int, ...]]]
        self._conferences = []
        division = 0
        for conference in lge.conferences:
            members = tuple(
                number[id(team)] for each in conference.divisions for team in each.teams
            )
            divisions = tuple(
                division + index
                for index, each in enumerate(conference.divisions)
                if each.teams
            )
            division += len(conference.divisions)
            self._conferences.append((conference, members, divisions))

    def chances(
        self, winners: Sequence[Team], conference: Conference | None = None
    ) -> dict[int, Chances]:
        """Every team's shares, keyed by `id(team)`, when `winners[i]` wins
        `games[i]`; only `conference`'s teams when it is given.

        Raises:
            ValueError: not one winner per game, a winner not in its game, or
                a conference of another file.
        """
        conferences = self._conferences
        if conference is not None:
            conferences = [each for each in conferences if each[0] is conference]
            if not conferences:
                raise ValueError(f"Not a conference of the file: {conference.name!r}.")
        ranker = self._ranker(winners)
        teams = self._season.teams
        found: dict[int, Chances] = {}
        for _, members, divisions in conferences:
            for team, chances in self._conference(ranker, members, divisions).items():
                found[id(teams[team])] = chances
        return found

    def seeding(
        self, winners: Sequence[Team], rng: random.Random
    ) -> tuple[Seeding, ...]:
        """One of the orders the imagined season allows, drawn with `rng`,
        per conference in file order, when `winners[i]` wins `games[i]`: each
        division's winner from its first tier, then each tier in a drawn
        order, every order as likely as `chances` counts it.

        Raises:
            ValueError: not one winner per game, or a winner not in its game.
        """
        ranker = self._ranker(winners)
        teams = self._season.teams
        found: list[Seeding] = []
        for conference, members, divisions in self._conferences:
            firsts = [
                rng.choice(ranker.division_tiers(division)[0]) for division in divisions
            ]
            rest = [team for team in members if team not in firsts]
            tiers = ranker.order_tiers(firsts, DIVISION) + ranker.order_tiers(
                rest, DIVISION
            )
            order: list[int] = []
            for tier in tiers:
                drawn = list(tier)
                rng.shuffle(drawn)
                order += drawn
            found.append(
                Seeding(
                    conference=conference,
                    order=tuple(teams[team] for team in order),
                    division_winners=tuple(teams[team] for team in firsts),
                )
            )
        return tuple(found)

    def _ranker(self, winners: Sequence[Team]) -> Ranker:
        """The imagined season `winners` give, ready to rank.

        Raises:
            ValueError: not one winner per game, or a winner not in its game.
        """
        if len(winners) != len(self.games):
            plural = "" if len(self.games) == 1 else "s"
            raise ValueError(
                f"Expected {len(self.games)} winner{plural}, one per game left, "
                f"got {len(winners)}."
            )
        imagined: list[tuple[int, int]] = []
        for index, (winner, game, (home, away)) in enumerate(
            zip(winners, self.games, self._numbers, strict=True), 1
        ):
            if winner is game.home:
                imagined.append((home, away))
            elif winner is game.away:
                imagined.append((away, home))
            else:
                raise ValueError(
                    f"Game {index}, {game.home.name} v {game.away.name}: "
                    f"{winner.name} does not play in it."
                )
        return Ranker(self._season.imagined(imagined), self._seed)

    def _conference(
        self, ranker: Ranker, members: tuple[int, ...], divisions: tuple[int, ...]
    ) -> dict[int, Chances]:
        """The conference's teams' shares, by team number. Each team of a
        division's first tier wins it as often as the others; given the
        winners, each order the conference's tiers allow counts once."""
        firsts = [ranker.division_tiers(division)[0] for division in divisions]
        weight = Fraction(1, prod(len(first) for first in firsts))
        berth = dict.fromkeys(members, Fraction(0))
        bye = dict.fromkeys(members, Fraction(0))
        division = dict.fromkeys(members, Fraction(0))
        for first in firsts:
            for team in first:
                division[team] = Fraction(1, len(first))
        for winners in product(*firsts):
            rest = [team for team in members if team not in winners]
            tiers = ranker.order_tiers(winners, DIVISION) + ranker.order_tiers(
                rest, DIVISION
            )
            _share(tiers, self._bracket.places, weight, berth)
            _share(tiers, self._bracket.byes, weight, bye)
        return {
            team: Chances(berth=berth[team], division=division[team], bye=bye[team])
            for team in members
        }


def _share(
    tiers: Tiers, places: int, weight: Fraction, shares: dict[int, Fraction]
) -> None:
    """Add to each team `weight` times its share of orders with it in the
    first `places`: a tier's teams take its places in any order."""
    start = 0
    for tier in tiers:
        inside = min(max(places - start, 0), len(tier))
        if inside:
            for team in tier:
                shares[team] += weight * Fraction(inside, len(tier))
        start += len(tier)


def _filled(conference: Conference) -> int:
    """The conference's divisions with teams: each has a winner."""
    return sum(1 for division in conference.divisions if division.teams)
