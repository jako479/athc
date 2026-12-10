"""Tests for athc.fbpro98_stats.football.model: the one rule the model holds,
a team's touchdowns. The real files bear the rule out in test_reader.py."""

from __future__ import annotations

from typing import Any

import pytest

from athc.fbpro98_stats import (
    FumbleRecoveries,
    Interceptions,
    KickReturns,
    Passing,
    PuntReturns,
    Receiving,
    Rushing,
    TeamStats,
)

PASSING_3 = Passing(
    attempts=0,
    yards=0,
    long=0,
    touchdowns=3,
    completions=0,
    interceptions=0,
    sacked=0,
    sack_yards=0,
)
RECEIVING_3 = Receiving(receptions=0, yards=0, long=0, touchdowns=3)


@pytest.mark.parametrize(
    ("field", "stat"),
    [
        pytest.param(
            "rushing", Rushing(attempts=1, yards=2, long=3, touchdowns=4), id="rushing"
        ),
        pytest.param(
            "passing",
            Passing(
                attempts=1,
                yards=2,
                long=3,
                touchdowns=4,
                completions=5,
                interceptions=6,
                sacked=7,
                sack_yards=8,
            ),
            id="passing",
        ),
        pytest.param(
            "interceptions",
            Interceptions(interceptions=1, yards=2, long=3, touchdowns=4),
            id="interceptions",
        ),
        pytest.param(
            "punt_returns",
            PuntReturns(returns=1, yards=2, long=3, touchdowns=4, fair_catches=5),
            id="punt returns",
        ),
        pytest.param(
            "kick_returns",
            KickReturns(returns=1, yards=2, long=3, touchdowns=4),
            id="kick returns",
        ),
        pytest.param(
            "fumble_recoveries",
            FumbleRecoveries(recoveries=1, yards=2, long=3, touchdowns=4),
            id="fumble recoveries",
        ),
    ],
)
def test_touchdowns_counts_the_category(field: str, stat: Any):
    # Touchdowns is the one value of 4, so a count taken from another value
    # would show.
    assert TeamStats(**{field: stat}).touchdowns == 4


def test_touchdowns_adds_every_category():
    # Powers of two: every subset has its own sum, so a category left out or
    # counted twice would show.
    team = TeamStats(
        rushing=Rushing(attempts=0, yards=0, long=0, touchdowns=1),
        passing=Passing(
            attempts=0,
            yards=0,
            long=0,
            touchdowns=2,
            completions=0,
            interceptions=0,
            sacked=0,
            sack_yards=0,
        ),
        interceptions=Interceptions(interceptions=0, yards=0, long=0, touchdowns=4),
        punt_returns=PuntReturns(
            returns=0, yards=0, long=0, touchdowns=8, fair_catches=0
        ),
        kick_returns=KickReturns(returns=0, yards=0, long=0, touchdowns=16),
        fumble_recoveries=FumbleRecoveries(
            recoveries=0, yards=0, long=0, touchdowns=32
        ),
    )
    assert team.touchdowns == 63


@pytest.mark.parametrize(
    ("team", "touchdowns"),
    [
        pytest.param(
            TeamStats(passing=PASSING_3, receiving=RECEIVING_3), 3, id="with passing"
        ),
        pytest.param(TeamStats(receiving=RECEIVING_3), 0, id="alone"),
    ],
)
def test_touchdowns_leaves_receiving_out(team: TeamStats, touchdowns: int):
    # A passing touchdown is a receiving touchdown: the receiving record
    # repeats the count.
    assert team.touchdowns == touchdowns


def test_touchdowns_without_records_is_zero():
    assert TeamStats().touchdowns == 0
