"""Show a league's standings as text: the game's standings screen, and
ESPN's League, Conference and Division tabs."""

from athc.standings.records import Row, Split, rows_of
from athc.standings.touchdowns import touchdown_records
from athc.standings.views import VIEWS, View, difference, percentage, record, render

__all__ = [
    "VIEWS",
    "Row",
    "Split",
    "View",
    "difference",
    "percentage",
    "record",
    "render",
    "rows_of",
    "touchdown_records",
]
