"""Show a league's standings: an ESPN-style HTML page, or the division
standings with each team's playoff chance as text."""

from athc.standings.html import page
from athc.standings.race import Picture, picture_of
from athc.standings.records import Row, Split, rows_of
from athc.standings.scenarios import Scenario, scenarios_of
from athc.standings.views import (
    difference,
    percentage,
    record,
    standings_lines,
)

__all__ = [
    "Picture",
    "Row",
    "Scenario",
    "Split",
    "difference",
    "page",
    "percentage",
    "picture_of",
    "record",
    "rows_of",
    "scenarios_of",
    "standings_lines",
]
