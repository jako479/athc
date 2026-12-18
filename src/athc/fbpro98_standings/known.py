"""The known places: each team's place in the rankings once nothing left to
play can change it.

No place is known while a regular-season game is left. After the regular
season, a team out of the playoffs has its place; a playoff game left is won
by one of its two teams, and every way the games left can go is tried, so a
playoff loser has its place once it is the same in all of them.
"""

from __future__ import annotations

from itertools import product

from athc.fbpro98_lge import LgeFile
from athc.fbpro98_standings.ranker import Ranker, flat
from athc.fbpro98_standings.rules import RANKINGS
from athc.fbpro98_standings.season import playoff_field, playoff_rounds


def known_places(lge: LgeFile, ranker: Ranker) -> dict[int, int]:
    """Each known team's number in the ranked season to its place, counted
    from 1. `lge` is the file `ranker` ranks."""
    season = ranker.season
    # A playoff team not named yet ranks with the teams out of the playoffs,
    # so no place is sure until every one is named.
    if not (season.regular_season_over and season.field_named):
        return {}
    rounds = playoff_rounds(lge)
    places: dict[int, int] = {}
    for place, team in enumerate(ranker.rankings(), 1):
        reached = season.playoff_round[team]
        # A team out of the playoffs, and the final's winner.
        if not reached or reached > len(rounds):
            places[team] = place
    number = {id(team): index for index, team in enumerate(season.teams)}
    # The losers of rounds 1 to R take the last places of the field.
    below = playoff_field(lge)
    for round_number, (played, unplayed) in enumerate(rounds, 1):
        below -= len(played) + len(unplayed)
        # A game's winner has reached the next round, its loser this one.
        lost = [
            team
            for game in played
            for team in (number[id(game.home)], number[id(game.away)])
            if season.playoff_round[team] == round_number
        ]
        # The round's other losers come from its games not played yet; one
        # that does not name both its teams could lose anybody.
        pairings = [
            (number[id(game.home)], number[id(game.away)])
            for game in unplayed
            if game.home is not None and game.away is not None
        ]
        if not lost or len(pairings) < len(unplayed):
            continue
        for team, position in _positions(ranker, lost, pairings).items():
            places[team] = below + position + 1
    return places


def _positions(
    ranker: Ranker, lost: list[int], pairings: list[tuple[int, int]]
) -> dict[int, int]:
    """Each team of `lost` whose position among its round's losers, from 0,
    is the same whichever team of each pairing loses."""
    # Every team here has reached the same round, so the rankings list orders
    # them as it will once the round is played.
    orders = (
        flat(ranker.order_tiers([*lost, *losers], RANKINGS))
        for losers in product(*pairings)
    )
    first = next(orders)
    positions = {team: first.index(team) for team in lost}
    for order in orders:
        positions = {
            team: position
            for team, position in positions.items()
            if order.index(team) == position
        }
    return positions
