"""Show a league's power index and playoff projections: an ESPN-style Football
Power Index page."""

from athc.fpi.html import page
from athc.fpi.power import PowerRow, power_rows
from athc.fpi.projections import Projection, Projections, projections_of

__all__ = [
    "PowerRow",
    "Projection",
    "Projections",
    "page",
    "power_rows",
    "projections_of",
]
