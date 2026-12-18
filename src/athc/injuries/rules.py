"""A player's injury status and the weekly healing.

The levels, the weeks out and the healing are Sierra's
(docs/research/sierra-source.md section 4); the letters and `CEI` are the
manual's Injury Status table (page 135).
"""

from __future__ import annotations

CAREER_ENDING = 9999
"""The points of a career-ending injury; points never go higher."""

MAX_WEEKS_SHOWN = 20
"""The most weeks out the game's injury screen shows."""

# Lowest points of each letter, highest first.
_LEVELS = ((451, "O"), (301, "D"), (151, "Q"), (1, "P"))

# Highest EN of each healing band and the points it heals; above the last
# band heals _MOST_HEALED.
_HEALING = ((30, 30), (50, 60), (70, 90), (90, 120))
_MOST_HEALED = 150

_RESERVE_HEALED = 15
"""What a player on Injured Reserve heals on top."""


def status(points: int, endurance: int) -> str:
    """The status label for `points` injury points at actual EN `endurance`:
    `OK` when healthy, `CEI` when career-ending, else the letter, a dash and
    the weeks out (`P-1`).

    Weeks out are 1 + points / (EN x 3 / 2), each division dropping the
    fraction. More than `MAX_WEEKS_SHOWN` shows as `MAX_WEEKS_SHOWN`, as the
    game's screen does.
    """
    if points >= CAREER_ENDING:
        return "CEI"
    letter = next((letter for low, letter in _LEVELS if points >= low), None)
    if letter is None:
        return "OK"
    # Sierra's source counts EN 0 as a divisor of 1.
    weeks = 1 + points // max(endurance * 3 // 2, 1)
    return f"{letter}-{min(weeks, MAX_WEEKS_SHOWN)}"


def healed(points: int, endurance: int, *, injured_reserve: bool) -> int:
    """The points left after one weekly healing at actual EN `endurance`; a
    player on Injured Reserve heals 15 more. Never below 0; a career-ending
    injury never heals."""
    if points >= CAREER_ENDING:
        return points
    amount = next(
        (amount for highest, amount in _HEALING if endurance <= highest),
        _MOST_HEALED,
    )
    if injured_reserve:
        amount += _RESERVE_HEALED
    return max(points - amount, 0)
