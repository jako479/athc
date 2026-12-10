"""Tests for athc.fbpro98_standings.touchdowns: the team touchdown records
the caller passes, and their check against the ranked file."""

from __future__ import annotations

import pytest

from athc.fbpro98_standings import StandingsError, TeamTouchdownRecord
from athc.fbpro98_standings.touchdowns import net_touchdowns_by_team


@pytest.mark.parametrize(
    ("scored", "allowed", "net"),
    [(30, 20, 10), (20, 30, -10), (0, 5, -5)],
    ids=["more scored", "more allowed", "none scored"],
)
def test_net_touchdowns_is_scored_less_allowed(scored, allowed, net):
    assert TeamTouchdownRecord(1, scored, allowed).net_touchdowns == net


def test_by_team_in_file_order_with_zero_for_a_missing_team():
    records = [TeamTouchdownRecord(3, 7, 2), TeamTouchdownRecord(1, 1, 4)]
    assert net_touchdowns_by_team(records, 3) == (-3, 0, 5)


def test_no_records_is_all_zero():
    assert net_touchdowns_by_team([], 3) == (0, 0, 0)


def test_first_and_last_team_accepted():
    records = [TeamTouchdownRecord(1, 2, 0), TeamTouchdownRecord(3, 0, 2)]
    assert net_touchdowns_by_team(records, 3) == (2, 0, -2)


@pytest.mark.parametrize("team_id", [0, 4])
def test_team_outside_the_file_rejected(team_id):
    with pytest.raises(StandingsError) as info:
        net_touchdowns_by_team([TeamTouchdownRecord(team_id, 1, 0)], 3)
    assert str(info.value) == (
        f"Touchdown record for team {team_id}: Not a team in the file (3 teams)."
    )


def test_repeated_team_rejected():
    # The team repeats, not the record: the second one's counts differ.
    records = [TeamTouchdownRecord(2, 1, 0), TeamTouchdownRecord(2, 5, 3)]
    with pytest.raises(StandingsError) as info:
        net_touchdowns_by_team(records, 3)
    assert str(info.value) == "Touchdown record for team 2: Repeats an earlier record."
