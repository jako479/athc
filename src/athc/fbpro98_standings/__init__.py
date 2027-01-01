"""Rank a Front Page Sports Football Pro '98 league's teams from its `.lge`
files and the team touchdown records of its `.dat`: division and conference
standings by the game's tie-breakers, every team's record by week, and the
league's 1-to-N rankings."""

from athc.fbpro98_standings.errors import StandingsError
from athc.fbpro98_standings.playoffs import (
    Bracket,
    Chances,
    NoBracket,
    PlayoffRace,
    Seeding,
    bracket_of,
)
from athc.fbpro98_standings.rules import StepName
from athc.fbpro98_standings.season import playoff_rounds
from athc.fbpro98_standings.standings import Standings, TieBreak
from athc.fbpro98_standings.steps import wlt_percentage
from athc.fbpro98_standings.touchdowns import TeamTouchdownRecord, touchdown_records
from athc.fbpro98_standings.weeks import weekly_standings

__all__ = [
    "Bracket",
    "Chances",
    "NoBracket",
    "PlayoffRace",
    "Seeding",
    "Standings",
    "StandingsError",
    "StepName",
    "TeamTouchdownRecord",
    "TieBreak",
    "bracket_of",
    "playoff_rounds",
    "touchdown_records",
    "weekly_standings",
    "wlt_percentage",
]
