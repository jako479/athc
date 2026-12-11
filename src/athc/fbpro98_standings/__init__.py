"""Rank a Front Page Sports Football Pro '98 league's teams from its `.lge`
files and the team touchdown records of its `.dat`: division and conference
standings by the game's tie-breakers, and the league's 1-to-N rankings."""

from athc.fbpro98_standings.errors import StandingsError
from athc.fbpro98_standings.standings import Standings
from athc.fbpro98_standings.touchdowns import TeamTouchdownRecord, touchdown_records

__all__ = ["Standings", "StandingsError", "TeamTouchdownRecord", "touchdown_records"]
