"""Tests for athc.fbpro98_standings.touchdowns: the team touchdown records
counted from the stats file's two season blocks, and their check against the
ranked file."""

from __future__ import annotations

import pytest

from athc.fbpro98_standings import (
    StandingsError,
    TeamTouchdownRecord,
    touchdown_records,
)
from athc.fbpro98_standings.touchdowns import net_touchdowns_by_team
from athc.fbpro98_stats import (
    KickReturns,
    Passing,
    Rushing,
    StatsFile,
    TeamStats,
    read_stats,
)
from tests.unit.fbpro98_standings.leagues import STATS_DATA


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


# One scoring record per team, named by its touchdowns, the fourth value of
# each record.
THREE = TeamStats(rushing=Rushing(1, 2, 3, 3))
TWO = TeamStats(passing=Passing(1, 2, 3, 2, 5, 6, 7, 8))
ONE = TeamStats(kick_returns=KickReturns(1, 2, 3, 1))


def test_records_from_both_blocks():
    stats = StatsFile(
        team_season={1: THREE, 2: TWO},
        opponents_season={1: ONE, 2: TeamStats()},
    )
    assert touchdown_records(stats) == (
        TeamTouchdownRecord(1, 3, 1),
        TeamTouchdownRecord(2, 2, 0),
    )


@pytest.mark.parametrize(
    ("stats", "expected"),
    [
        (StatsFile(opponents_season={3: TWO}), TeamTouchdownRecord(3, 0, 2)),
        (StatsFile(team_season={4: THREE}), TeamTouchdownRecord(4, 3, 0)),
    ],
    ids=["opponents block only", "team block only"],
)
def test_a_team_in_one_block_only_counts_zero_in_the_other(
    stats: StatsFile, expected: TeamTouchdownRecord
):
    assert touchdown_records(stats) == (expected,)


def test_records_in_team_number_order():
    stats = StatsFile(team_season={5: THREE, 2: TWO})
    assert [record.team_id for record in touchdown_records(stats)] == [2, 5]


def test_no_teams_no_records():
    assert touchdown_records(StatsFile()) == ()


def test_before_week_one_has_no_records():
    """The game clears the season blocks before the season."""
    stats = read_stats("PNFL-before-week1", STATS_DATA)
    assert touchdown_records(stats) == ()


def test_real_season():
    # PNFL-after-week16.dat, team 8, the touchdowns of each record in its two
    # season blocks (value 3 of each category 2, 3, 5, 7, 8 and 10 record):
    #   team_season:      rushing 25, passing 21, interceptions 1,
    #                     punt returns 0, kick returns 0, fumble recoveries 0
    #                     = 47 (receiving's 21 repeats passing's)
    #   opponents_season: rushing 7, passing 21, interceptions 0,
    #                     punt returns 0, kick returns 0, fumble recoveries 0
    #                     = 28
    records = touchdown_records(read_stats("PNFL-after-week16", STATS_DATA))
    assert records[7] == TeamTouchdownRecord(8, 47, 28)
