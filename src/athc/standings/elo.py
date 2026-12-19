"""FiveThirtyEight's NFL Elo (`forecast.py` of
github.com/fivethirtyeight/nfl-elo-game): each game's chance from the two
teams' ratings.

Every team starts the season at `START`, nothing carried over from the last
one, and no home edge: the game's home edge is only a small endurance cost to
the visitors. The played regular-season games move the ratings, in week
order, then file order.
"""

from __future__ import annotations

import math

from athc.fbpro98_lge import LgeFile

START = 1505.0
"""Every team's rating before its first game."""

K = 20.0
"""How far one game moves the ratings."""


def home_chance(home: float, away: float) -> float:
    """The home team's chance to win: 1 / (10^(-d/400) + 1), d the home
    rating less the away rating."""
    return 1 / (10 ** (-(home - away) / 400) + 1)


def ratings(lge: LgeFile, weeks: int | None = None) -> dict[int, float]:
    """Each team's rating after the played regular-season games, keyed by
    `id(team)`; with `weeks`, after the first `weeks` weeks only."""
    rating = {id(team): START for team in lge.teams}
    for week in lge.weeks[:weeks]:
        for game in week:
            home, away = id(game.home), id(game.away)
            chance = home_chance(rating[home], rating[away])
            margin = game.home_score - game.away_score
            if margin:
                result = 1.0 if margin > 0 else 0.0
                winner, loser = (home, away) if margin > 0 else (away, home)
                # A favorite's win moves less: the margin is partly expected.
                damping = (rating[winner] - rating[loser]) * 0.001 + 2.2
            else:
                result = 0.5
                damping = 1.0
            mult = math.log(max(abs(margin), 1) + 1) * 2.2 / damping
            shift = K * mult * (result - chance)
            rating[home] += shift
            rating[away] -= shift
    return rating
