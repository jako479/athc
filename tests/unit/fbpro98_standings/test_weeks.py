"""Tests for athc.fbpro98_standings.weeks: every team's record after a week, on
the PNFL's real files."""

from __future__ import annotations

import pytest

from athc.fbpro98_lge import LgeFile, Record, ScheduledGame
from athc.fbpro98_standings import weekly_standings
from tests.unit.fbpro98_standings.leagues import build_league, real_lge

SEASON_OVER = "PNFL-after-super-bowl.lge"  # 2047
IN_SEASON = "PNFL-2049-after-week14.lge"


def _records(lge: LgeFile, week: int) -> dict[str, Record]:
    records = weekly_standings(lge, week)
    assert records is not None
    return {team.nickname: records[id(team)] for team in lge.teams}


def _wins_losses_ties(record: Record) -> tuple[int, int, int]:
    return record.wins, record.losses, record.ties


def test_week_0_is_before_the_first_game():
    records = _records(real_lge(SEASON_OVER), 0)
    assert len(records) == 18
    assert set(map(_wins_losses_ties, records.values())) == {(0, 0, 0)}


def test_a_week_in_the_middle():
    records = _records(real_lge(SEASON_OVER), 14)
    assert _wins_losses_ties(records["Broncos"]) == (8, 5, 1)
    assert _wins_losses_ties(records["Steelers"]) == (5, 8, 1)
    assert _wins_losses_ties(records["Ravens"]) == (12, 2, 0)


@pytest.mark.parametrize("week", [16, 17, 19])
def test_the_last_week_and_any_later_one_are_the_whole_regular_season(week: int):
    lge = real_lge(SEASON_OVER)
    records = _records(lge, week)
    assert records == {team.nickname: team.record for team in lge.teams}
    assert _wins_losses_ties(records["Broncos"]) == (9, 6, 1)


@pytest.mark.parametrize("week", range(17))
def test_every_week_adds_one_game_for_each_team(week: int):
    records = _records(real_lge(SEASON_OVER), week)
    assert {record.games for record in records.values()} == {week}


def test_the_last_week_played_of_a_season_under_way():
    lge = real_lge(IN_SEASON)
    assert _records(lge, 14) == {team.nickname: team.record for team in lge.teams}


@pytest.mark.parametrize("week", [15, 16])
def test_a_week_not_played_yet_has_no_standings(week: int):
    assert weekly_standings(real_lge(IN_SEASON), week) is None


def test_a_week_half_played_has_no_standings_and_the_one_before_it_does():
    lge = build_league([[["A", "B", "C", "D"]]], [("A", 20, "B", 10), ("C", 7, "D", 7)])
    a, b, _, _ = lge.teams
    lge.unplayed_weeks[1].append(ScheduledGame(home=a, away=b))
    records = weekly_standings(lge, 1)
    assert records is not None
    assert records[id(a)] == Record(1, 0, 0, 20, 10)
    assert weekly_standings(lge, 2) is None
