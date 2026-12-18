"""The injury status label and the weekly healing, at every limit."""

from __future__ import annotations

import pytest

from athc.injuries import CAREER_ENDING, MAX_WEEKS_SHOWN, healed, status


def test_constants() -> None:
    assert CAREER_ENDING == 9999
    assert MAX_WEEKS_SHOWN == 20


@pytest.mark.parametrize(
    ("points", "endurance", "label"),
    [
        (0, 90, "OK"),
        # EN 90: one week per 135 points.
        (1, 90, "P-1"),
        (150, 90, "P-2"),
        (151, 90, "Q-2"),
        (300, 90, "Q-3"),
        (301, 90, "D-3"),
        (450, 90, "D-4"),
        (451, 90, "O-4"),
        (2564, 90, "O-19"),
        (2565, 90, "O-20"),
        (2699, 90, "O-20"),
        (2700, 90, "O-20"),
        (9998, 90, "O-20"),
        (9999, 90, "CEI"),
        (10000, 90, "CEI"),
        # EN 87: 87 x 3 / 2 is 130, not 130.5, so 260 is 2 weeks plus 1.
        (260, 87, "Q-3"),
        # EN 0: the divisor counts as 1.
        (5, 0, "P-6"),
        # EN 1: 1 x 3 / 2 is 1.
        (5, 1, "P-6"),
    ],
    ids=[
        "healthy",
        "P lowest",
        "P highest",
        "Q lowest",
        "Q highest",
        "D lowest",
        "D highest",
        "O lowest",
        "19 weeks",
        "20 weeks lowest",
        "20 weeks highest",
        "21 weeks shows 20",
        "75 weeks shows 20",
        "career-ending",
        "past career-ending",
        "fraction dropped",
        "EN 0",
        "EN 1",
    ],
)
def test_status(points: int, endurance: int, label: str) -> None:
    assert status(points, endurance) == label


@pytest.mark.parametrize(
    ("points", "endurance", "injured_reserve", "left"),
    [
        (200, 0, False, 170),
        (200, 30, False, 170),
        (200, 31, False, 140),
        (200, 50, False, 140),
        (200, 51, False, 110),
        (200, 70, False, 110),
        (200, 71, False, 80),
        (200, 90, False, 80),
        (200, 91, False, 50),
        (200, 99, False, 50),
        (200, 90, True, 65),
        (120, 90, False, 0),
        (121, 90, False, 1),
        (100, 90, False, 0),
        (0, 90, True, 0),
        (9998, 90, False, 9878),
        (9999, 99, True, 9999),
        (10000, 99, True, 10000),
    ],
    ids=[
        "EN 0 heals 30",
        "EN 30 heals 30",
        "EN 31 heals 60",
        "EN 50 heals 60",
        "EN 51 heals 90",
        "EN 70 heals 90",
        "EN 71 heals 120",
        "EN 90 heals 120",
        "EN 91 heals 150",
        "EN 99 heals 150",
        "reserve heals 15 more",
        "heals to 0",
        "1 left",
        "never below 0",
        "healthy stays 0",
        "highest that heals",
        "career-ending never heals",
        "past career-ending never heals",
    ],
)
def test_healed(points: int, endurance: int, injured_reserve: bool, left: int) -> None:
    assert healed(points, endurance, injured_reserve=injured_reserve) == left
