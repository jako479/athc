"""Every team's record as the standings stood after one week."""

from __future__ import annotations

from itertools import chain

from athc.fbpro98_lge import LgeFile, Record


def weekly_standings(lge: LgeFile, week: int) -> dict[int, Record] | None:
    """Every team's regular-season record as the standings stood after `week`,
    by id(team); None while a game up to then is not played yet. Week 0 is
    before the first game, and a week past the regular season is the whole of
    it."""
    if any(lge.unplayed_weeks[:week]):
        return None
    scores: dict[int, list[tuple[int, int]]] = {id(team): [] for team in lge.teams}
    for game in chain.from_iterable(lge.weeks[:week]):
        scores[id(game.home)].append((game.home_score, game.away_score))
        scores[id(game.away)].append((game.away_score, game.home_score))
    return {team: Record.of(team_scores) for team, team_scores in scores.items()}
