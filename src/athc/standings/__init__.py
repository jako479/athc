"""Show a league's standings: the division standings with each team's playoff
chance and the league's rankings as text, and an ESPN-style HTML page."""

from athc.standings.html import page
from athc.standings.race import Picture, picture_of
from athc.standings.records import Row, Split, rows_of
from athc.standings.scenarios import Scenario, scenarios_of
from athc.standings.views import (
    VIEWS,
    View,
    difference,
    percentage,
    rankings_lines,
    record,
    standings_lines,
)

__all__ = [
    "VIEWS",
    "Picture",
    "Row",
    "Scenario",
    "Split",
    "View",
    "difference",
    "page",
    "percentage",
    "picture_of",
    "rankings_lines",
    "record",
    "rows_of",
    "scenarios_of",
    "standings_lines",
]
