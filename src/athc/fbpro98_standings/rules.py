"""The rules as data: the game's list (the manual, page 129) for division and
conference standings, and the league's list for the rankings.

Each list gives the steps that sort every team and the tie-breakers for the
teams still level. Net touchdowns come from the caller's records; the coin
toss, always last, is the ranking's own.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final, Literal

from athc.fbpro98_standings import steps
from athc.fbpro98_standings.steps import Step

StepName = Literal[
    "head_to_head",
    "division_percentage",
    "conference_percentage",
    "division_net_points",
    "net_points",
    "strength_of_schedule",
    "net_touchdowns",
    "coin_toss",
]
"""A step of the game's list that can place level teams, the coin toss last."""


@dataclass(frozen=True, slots=True)
class Rules:
    """How one kind of standings orders its teams."""

    sort: tuple[Step, ...]
    """Steps that sort every team, in turn, best first."""

    breakers: tuple[Step, ...]
    """Tie-breakers for the teams level on every sort step."""


DIVISION = Rules(
    sort=(steps.win_percentage,),
    breakers=(
        steps.head_to_head,
        steps.division_percentage,
        steps.conference_percentage,
        steps.division_net_points,
        steps.net_points,
        steps.strength_of_schedule(each_opponent_once=True),
        steps.net_touchdowns,
    ),
)
"""The manual's list. Conference standings put the division winners first,
then the rest, each part by this list."""

_DIVISION_NAMES: tuple[StepName, ...] = (
    "head_to_head",
    "division_percentage",
    "conference_percentage",
    "division_net_points",
    "net_points",
    "strength_of_schedule",
    "net_touchdowns",
)

BREAKER_NAMES: Final[Mapping[Step, StepName]] = dict(
    zip(DIVISION.breakers, _DIVISION_NAMES, strict=True)
)
"""Each tie-breaker of the manual's list by name."""

RANKINGS = Rules(
    sort=(
        steps.playoff_round,
        steps.win_percentage,
        steps.strength_of_schedule(each_opponent_once=False),
    ),
    breakers=(steps.division_finish, steps.net_points),
)
"""The league's 1-to-N order."""
