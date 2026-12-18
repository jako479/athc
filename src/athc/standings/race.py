"""The playoff race: each team's chance to make the playoffs and its mark,
clinched or out.

Each game left has its home team's Elo chance (`elo`), from the ratings
after the played games. Per conference, the games that can matter
(`relevant_games`) are tried every way when there are at most `EXACT_GAMES`,
each result weighed by its games' chances; otherwise `SIMULATIONS` seasons
are drawn, each game with its chance, and the marks come only from bounds
every result agrees with (`bounds_of`). After the regular season the final
standings decide, and the file's playoff games name the field once they name
all of it.
"""

from __future__ import annotations

import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

from athc.fbpro98_lge import Conference, LgeFile, ScheduledGame, Team
from athc.fbpro98_standings import (
    Bracket,
    Chances,
    NoBracket,
    PlayoffRace,
    TeamTouchdownRecord,
    bracket_of,
    wlt_percentage,
)
from athc.standings.elo import home_chance, ratings
from athc.standings.records import Split, rows_of

EXACT_GAMES = 12
"""The most relevant games a conference tries every way: 4,096 results."""

SIMULATIONS = 10_000
"""Seasons drawn for an estimate."""

Mark = Literal["*", "z", "y", "x", "e"]
"""ESPN's marks: `*` clinched division and first-round bye, `z` clinched
division, `y` clinched wild card, `x` clinched playoff berth, `e`
eliminated."""


@dataclass(frozen=True, slots=True)
class TeamOutlook:
    """One team's place in the race."""

    team: Team
    chance: Fraction
    """Its chance to make the playoffs: the sum over the results of the games
    left of each result's chance (its games' Elo chances multiplied) times
    the team's share of it; an estimate's share of the seasons drawn."""

    mark: Mark | None
    clinched_division: bool
    clinched_berth: bool
    clinched_bye: bool
    eliminated: bool


@dataclass(frozen=True, slots=True)
class ConferenceRace:
    """One conference's race."""

    conference: Conference
    exact: bool
    """Every result of `games` was tried; else an estimate."""

    games: tuple[ScheduledGame, ...]
    """The games left that can matter to the conference, by week."""

    weeks: tuple[int, ...]
    """Each game's week."""

    results: dict[int, tuple[Chances, ...]] | None
    """Exact mode only: each team's chances (by `id(team)`) for each result
    `r` of `games`, bit i of `r` set when `games[i]`'s home team wins."""

    outlooks: tuple[TeamOutlook, ...]
    """The conference's teams in file order."""


@dataclass(frozen=True, slots=True)
class Picture:
    """The league's playoff picture."""

    bracket: Bracket
    conferences: tuple[ConferenceRace, ...]
    """In file order."""

    regular_season_over: bool


@dataclass(frozen=True, slots=True)
class Bounds:
    """What a team's best and worst records prove, whatever the games left
    do."""

    division_clinched: bool
    division_out: bool
    berth_clinched: bool
    berth_out: bool


def picture_of(
    lge: LgeFile,
    *,
    touchdowns: Iterable[TeamTouchdownRecord] = (),
    seed: int = 0,
) -> Picture | NoBracket:
    """The league's playoff picture; why not, when its bracket does not split
    between the conferences. `seed` repeats the coin toss and the seasons
    drawn."""
    bracket = bracket_of(lge)
    if isinstance(bracket, NoBracket):
        return bracket
    race = PlayoffRace(lge, bracket, touchdowns=touchdowns, seed=seed)
    if not lge.unplayed_regular_games:
        return Picture(bracket, _final(lge, race), regular_season_over=True)
    rating = ratings(lge)
    odds = tuple(
        home_chance(rating[id(game.home)], rating[id(game.away)]) for game in race.games
    )
    relevant = [relevant_games(race, conference) for conference in lge.conferences]
    estimated = [
        conference
        for conference, games in zip(lge.conferences, relevant, strict=True)
        if len(games) > EXACT_GAMES
    ]
    drawn = _drawn(race, odds, seed, estimated) if estimated else {}
    bounds = bounds_of(lge, bracket) if estimated else {}
    conferences: list[ConferenceRace] = []
    for conference, games in zip(lge.conferences, relevant, strict=True):
        members = _members(conference)
        picked = tuple(race.games[index] for index in games)
        weeks = tuple(race.weeks[index] for index in games)
        if len(games) <= EXACT_GAMES:
            results = _exact(race, conference, games)
            weights = _weights([odds[index] for index in games])
            outlooks = tuple(
                _exact_outlook(team, results[id(team)], weights) for team in members
            )
            conferences.append(
                ConferenceRace(conference, True, picked, weeks, results, outlooks)
            )
        else:
            outlooks = tuple(
                _estimate_outlook(team, drawn[id(team)], bounds[id(team)])
                for team in members
            )
            conferences.append(
                ConferenceRace(conference, False, picked, weeks, None, outlooks)
            )
    return Picture(bracket, tuple(conferences), regular_season_over=False)


def relevant_games(race: PlayoffRace, conference: Conference) -> tuple[int, ...]:
    """The indexes in `race.games` of the games left that can matter to the
    conference. When each of its teams has a game left, a level group never
    gets past net points, which is then open, to strength of schedule, so
    only the games with a team of the conference count; otherwise every
    game does."""
    members = {id(team) for team in _members(conference)}
    playing = {id(team) for game in race.games for team in (game.home, game.away)}
    if not members <= playing:
        return tuple(range(len(race.games)))
    return tuple(
        index
        for index, game in enumerate(race.games)
        if id(game.home) in members or id(game.away) in members
    )


def bounds_of(lge: LgeFile, bracket: Bracket) -> dict[int, Bounds]:
    """Each team's bounds, keyed by `id(team)`, from its W-L-T % if it wins
    every game left (best) and loses every one (worst), against the other
    teams of its conference."""
    rows = rows_of(lge)
    left = {id(team): 0 for team in lge.teams}
    for week in lge.unplayed_weeks:
        for game in week:
            left[id(game.home)] += 1
            left[id(game.away)] += 1
    best = {key: _percentage(rows[key].overall, left[key], 0) for key in left}
    worst = {key: _percentage(rows[key].overall, 0, left[key]) for key in left}
    found: dict[int, Bounds] = {}
    for conference in lge.conferences:
        divisions = [division for division in conference.divisions if division.teams]
        wild_cards = bracket.places - len(divisions)
        for division in divisions:
            for team in division.teams:
                me = id(team)
                rivals = [id(other) for other in division.teams if other is not team]
                others = [
                    (index, id(other))
                    for index, each in enumerate(divisions)
                    for other in each.teams
                    if other is not team
                ]
                division_clinched = all(best[rival] < worst[me] for rival in rivals)
                division_out = any(worst[rival] > best[me] for rival in rivals)
                catching = sum(1 for _, other in others if best[other] >= worst[me])
                ahead = [index for index, other in others if worst[other] > best[me]]
                found[me] = Bounds(
                    division_clinched=division_clinched,
                    division_out=division_out,
                    berth_clinched=division_clinched or catching <= wild_cards,
                    berth_out=division_out
                    and len(ahead) - len(set(ahead)) >= wild_cards,
                )
    return found


def mark_of(
    *,
    clinched_division: bool,
    clinched_bye: bool,
    clinched_berth: bool,
    division_out: bool,
    eliminated: bool,
) -> Mark | None:
    """The first mark that applies, in ESPN's order; None for none."""
    if clinched_division and clinched_bye:
        return "*"
    if clinched_division:
        return "z"
    if clinched_berth and division_out:
        return "y"
    if clinched_berth:
        return "x"
    if eliminated:
        return "e"
    return None


def chance_text(outlook: TeamOutlook) -> str:
    """`PLAYOFF %`: `100%` and `0%` only when proven; otherwise the chance
    rounded half up to a whole percent, `>99%` and `<1%` when that gives 100
    and 0."""
    if outlook.clinched_berth:
        return "100%"
    if outlook.eliminated:
        return "0%"
    return percent_text(outlook.chance)


def percent_text(share: Fraction) -> str:
    """A share not proven 0 or 1, rounded half up to a whole percent: `37%`;
    `>99%` and `<1%` when that gives 100 and 0."""
    percent = int(share * 100 + Fraction(1, 2))
    if percent >= 100:
        return ">99%"
    if percent <= 0:
        return "<1%"
    return f"{percent}%"


def _members(conference: Conference) -> list[Team]:
    return [team for division in conference.divisions for team in division.teams]


def _percentage(split: Split, wins: int, losses: int) -> Fraction:
    """The record's W-L-T % with `wins` and `losses` more games."""
    games = split.wins + split.losses + split.ties + wins + losses
    return wlt_percentage(split.wins + wins, split.ties, games)


def _winners(race: PlayoffRace, result: int, games: Sequence[int]) -> list[Team]:
    """One winner per game left: the home team of a game not in `games`;
    for `games[i]`, the home team when bit i of `result` is set."""
    winners = [game.home for game in race.games]
    for bit, index in enumerate(games):
        game = race.games[index]
        winners[index] = game.home if result >> bit & 1 else game.away
    return winners


def _exact(
    race: PlayoffRace, conference: Conference, games: Sequence[int]
) -> dict[int, tuple[Chances, ...]]:
    """The conference's teams' chances in each result of `games`."""
    found: dict[int, list[Chances]] = {id(team): [] for team in _members(conference)}
    for result in range(1 << len(games)):
        chances = race.chances(_winners(race, result, games), conference)
        for key, kept in found.items():
            kept.append(chances[key])
    return {key: tuple(kept) for key, kept in found.items()}


def _weights(odds: Sequence[float]) -> list[Fraction]:
    """Each result's chance, bit i of a result set when game i's home team
    wins: its games' chances multiplied. Exact, so they add up to 1."""
    weights = [Fraction(1)]
    for chance in odds:
        home = Fraction(chance)
        away = 1 - home
        # The results so far have bit i clear; the same with it set follow.
        weights = [weight * away for weight in weights] + [
            weight * home for weight in weights
        ]
    return weights


def _exact_outlook(
    team: Team, results: Sequence[Chances], weights: Sequence[Fraction]
) -> TeamOutlook:
    berths = [chances.berth for chances in results]
    clinched_division = all(chances.division == 1 for chances in results)
    clinched_berth = all(berth == 1 for berth in berths)
    clinched_bye = all(chances.bye == 1 for chances in results)
    eliminated = all(berth == 0 for berth in berths)
    # The results by berth share first: few shares, so few big products.
    by_share: dict[Fraction, Fraction] = {}
    for berth, weight in zip(berths, weights, strict=True):
        if berth:
            by_share[berth] = by_share.get(berth, Fraction(0)) + weight
    return TeamOutlook(
        team=team,
        chance=sum((share * weight for share, weight in by_share.items()), Fraction(0)),
        mark=mark_of(
            clinched_division=clinched_division,
            clinched_bye=clinched_bye,
            clinched_berth=clinched_berth,
            division_out=all(chances.division == 0 for chances in results),
            eliminated=eliminated,
        ),
        clinched_division=clinched_division,
        clinched_berth=clinched_berth,
        clinched_bye=clinched_bye,
        eliminated=eliminated,
    )


def _drawn(
    race: PlayoffRace,
    odds: Sequence[float],
    seed: int,
    estimated: Sequence[Conference],
) -> dict[int, Fraction]:
    """The estimated conferences' teams' share of `SIMULATIONS` seasons
    drawn, each game won by its home team with its chance (`odds`), keyed by
    `id(team)`."""
    rng = random.Random(seed)
    # Ranking one conference costs half of ranking both.
    conference = estimated[0] if len(estimated) == 1 else None
    totals: dict[int, Fraction] = {}
    for _ in range(SIMULATIONS):
        winners = [
            game.home if rng.random() < chance else game.away
            for game, chance in zip(race.games, odds, strict=True)
        ]
        chances = race.chances(winners, conference)
        for key, found in chances.items():
            totals[key] = totals.get(key, Fraction(0)) + found.berth
    return {key: total / SIMULATIONS for key, total in totals.items()}


def _estimate_outlook(team: Team, chance: Fraction, bounds: Bounds) -> TeamOutlook:
    # Only the bounds prove anything; no bye is ever claimed.
    return TeamOutlook(
        team=team,
        chance=chance,
        mark=mark_of(
            clinched_division=bounds.division_clinched,
            clinched_bye=False,
            clinched_berth=bounds.berth_clinched,
            division_out=bounds.division_out,
            eliminated=bounds.berth_out,
        ),
        clinched_division=bounds.division_clinched,
        clinched_berth=bounds.berth_clinched,
        clinched_bye=False,
        eliminated=bounds.berth_out,
    )


def _final(lge: LgeFile, race: PlayoffRace) -> tuple[ConferenceRace, ...]:
    """The final standings' field; once the file's playoff games name every
    playoff team, they decide who is in, as the game picks its own field."""
    chances = race.chances(())
    named = race.named_field
    conferences: list[ConferenceRace] = []
    for conference in lge.conferences:
        outlooks: list[TeamOutlook] = []
        for team in _members(conference):
            found = chances[id(team)]
            berth = found.berth == 1 if named is None else id(team) in named
            division = berth and found.division == 1
            bye = division and found.bye == 1
            outlooks.append(
                TeamOutlook(
                    team=team,
                    chance=Fraction(int(berth)),
                    mark=mark_of(
                        clinched_division=division,
                        clinched_bye=bye,
                        clinched_berth=berth,
                        division_out=not division,
                        eliminated=not berth,
                    ),
                    clinched_division=division,
                    clinched_berth=berth,
                    clinched_bye=bye,
                    eliminated=not berth,
                )
            )
        conferences.append(
            ConferenceRace(conference, True, (), (), None, tuple(outlooks))
        )
    return tuple(conferences)
