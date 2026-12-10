"""Schedule report: per-team rows and the sortable HTML rendering.

The row test builds the report from a small hand-built schedule; no test here
needs the solver.
"""

from __future__ import annotations

from dataclasses import replace

from athc.scheduler.domain.schedule import Game, Schedule
from athc.scheduler.schedulers.types import MatchupPlan
from athc.scheduler.writers.report import (
    HtmlReportWriter,
    ScheduleReport,
    TeamScheduleReport,
    build_schedule_report,
)

from .conftest import CONFERENCES_LEAGUE

# Two weeks of the conference league, (home, away). Week 1 pairs equal
# conference ranks across the conferences; week 2 pairs neighbors in each
# conference, and its two odd teams out, Miami and Notre Dame, cross.
TWO_WEEKS = (
    (
        ("Texas", "Notre Dame"),
        ("Tennessee", "Ohio State"),
        ("Arkansas", "UCLA"),
        ("Boston College", "Washington"),
        ("LSU", "Oklahoma"),
        ("Clemson", "USC"),
        ("Georgia", "Colorado"),
        ("Penn State", "Oregon"),
        ("Miami", "Michigan"),
    ),
    (
        ("Texas", "Tennessee"),
        ("Arkansas", "Boston College"),
        ("LSU", "Clemson"),
        ("Georgia", "Penn State"),
        ("Ohio State", "UCLA"),
        ("Washington", "Oklahoma"),
        ("USC", "Colorado"),
        ("Oregon", "Michigan"),
        ("Notre Dame", "Miami"),
    ),
)

# Worked out by hand from CONFERENCES_OVERALL (overall ranks 1-18, conference
# ranks 1-9). Rows go EASTERN then WESTERN, each by metro. Sched Rank orders by
# the sum of all opponents' conference ranks, NC Rank by their non-conference
# average; level teams go by metro. Columns: team, conference rank, overall
# rank, sched rank, avg SOS, NC rank, avg NC SOS (1-18), avg NC SOS (1-9), NC
# game ranks, NC opponents.
TWO_WEEK_ROWS = (
    ("Arkansas", 3, 4, 5, 7.0, 4, 8.0, 3.0, "3", ("UCLA",)),
    ("Boston College", 4, 6, 6, 6.5, 6, 9.0, 4.0, "4", ("Washington",)),
    ("Clemson", 6, 10, 11, 10.5, 12, 14.0, 6.0, "6", ("USC",)),
    ("Georgia", 7, 12, 15, 14.0, 15, 15.0, 7.0, "7", ("Colorado",)),
    ("LSU", 5, 7, 12, 10.5, 8, 11.0, 5.0, "5", ("Oklahoma",)),
    ("Miami", 9, 16, 9, 10.5, 9, 10.5, 5.0, "1,9", ("Michigan", "Notre Dame")),
    ("Penn State", 8, 13, 16, 14.5, 17, 17.0, 8.0, "8", ("Oregon",)),
    ("Tennessee", 2, 2, 1, 3.0, 3, 5.0, 2.0, "2", ("Ohio State",)),
    ("Texas", 1, 1, 2, 2.5, 1, 3.0, 1.0, "1", ("Notre Dame",)),
    ("Colorado", 7, 15, 13, 13.0, 14, 12.0, 7.0, "7", ("Georgia",)),
    ("Michigan", 9, 18, 17, 16.5, 18, 16.0, 9.0, "9", ("Miami",)),
    ("Notre Dame", 1, 3, 10, 8.5, 10, 8.5, 5.0, "1,9", ("Miami", "Texas")),
    ("Ohio State", 2, 5, 3, 5.0, 2, 2.0, 2.0, "2", ("Tennessee",)),
    ("Oklahoma", 5, 11, 7, 8.0, 11, 7.0, 5.0, "5", ("LSU",)),
    ("Oregon", 8, 17, 18, 15.5, 16, 13.0, 8.0, "8", ("Penn State",)),
    ("UCLA", 3, 8, 4, 4.5, 5, 4.0, 3.0, "3", ("Arkansas",)),
    ("USC", 6, 14, 14, 12.5, 13, 10.0, 6.0, "6", ("Clemson",)),
    ("Washington", 4, 9, 8, 8.5, 7, 6.0, 4.0, "4", ("Boston College",)),
)


def test_schedule_report_rows_from_a_hand_built_schedule() -> None:
    team = {t.metro: t for t in CONFERENCES_LEAGUE.teams}
    schedule = Schedule(
        tuple(
            Game(week=week, home=team[home], away=team[away])
            for week, games in enumerate(TWO_WEEKS, 1)
            for home, away in games
        )
    )
    report = build_schedule_report(
        schedule=schedule,
        matchup_plan=MatchupPlan(matchups=()),
        league=CONFERENCES_LEAGUE,
        seed=0,
        config_path="test",
        elapsed_time_seconds=0.0,
    )
    assert report.teams == tuple(TeamScheduleReport(*row) for row in TWO_WEEK_ROWS)


# --- HTML rendering (fast; no solver) ---------------------------------------


def _sample_report() -> ScheduleReport:
    row = TeamScheduleReport(
        team="Buffalo",
        conference_rank=1,
        overall_rank=2,
        schedule_rank=3,
        avg_sos=9.5,
        nonconference_rank=4,
        avg_nonconference_sos=8.25,
        avg_nonconference_sos_conf=4.5,
        nonconference_game_ranks="1,4,6,7,8",
        nonconference_opponents=("Atlanta", "Chicago"),
    )
    return ScheduleReport(
        seed=7,
        config_path="c.ini",
        elapsed_time_seconds=1.5,
        teams=(row,),
        command_line="athc generate-schedule",
    )


def test_html_report_shows_scheduler_description() -> None:
    assert "two-phase CP-SAT" in HtmlReportWriter("unused", league_name="Test").render(
        _sample_report()
    )


def test_html_report_title_carries_the_league_name() -> None:
    html = HtmlReportWriter("unused", league_name="Test").render(_sample_report())
    assert "<title>Test Schedule Report</title>" in html
    assert "<h1>Test Schedule Report</h1>" in html


def test_html_report_shows_cpu_threads_and_seed() -> None:
    report = replace(_sample_report(), cpu="Intel(R) Core(TM) i5-14600KF", threads=10)
    html = HtmlReportWriter("unused", league_name="Test").render(report)
    assert "<b>Seed:</b> 7</p>" in html
    assert "<b>CPU:</b> Intel(R) Core(TM) i5-14600KF</p>" in html
    assert "<b>Threads:</b> 10</p>" in html


def test_html_report_shows_difficulty_slope() -> None:
    report = replace(_sample_report(), difficulty_slope=1.5)
    html = HtmlReportWriter("unused", league_name="Test").render(report)
    assert "<b>Difficulty slope:</b> 1.5</p>" in html
    assert "<b>Non-conference:</b>" not in html


def test_html_report_shows_random_nonconference() -> None:
    report = replace(_sample_report(), random_nonconference=True)
    html = HtmlReportWriter("unused", league_name="Test").render(report)
    assert "<b>Non-conference:</b> random</p>" in html
    assert "Difficulty slope" not in html


def test_html_report_has_new_columns_and_values() -> None:
    html = HtmlReportWriter("unused", league_name="Test").render(_sample_report())
    for header in (
        "Overall Rank (1-18)",
        "Avg SOS (1-18)",
        "Avg NC SOS (1-18)",
        "Avg NC SOS (1-9)",
    ):
        assert header in html
    # Team leads, then Overall Rank. Conf Rank sits right after Avg NC SOS (1-18),
    # as the first 1-9 column.
    assert html.index(">Team<") < html.index("Overall Rank (1-18)")
    assert html.index("Avg NC SOS (1-18)") < html.index("Conf Rank (1-9)")
    assert html.index("Conf Rank (1-9)") < html.index("Avg NC SOS (1-9)")
    assert "9.50" in html  # avg_sos
    assert "8.25" in html  # avg_nonconference_sos
    assert "4.50" in html  # avg_nonconference_sos_conf


def test_html_report_marks_sortable_headers() -> None:
    html = HtmlReportWriter("unused", league_name="Test").render(_sample_report())
    assert 'data-sort="order"' in html  # Team restores original order
    assert 'data-sort="num"' in html  # numeric columns sort
    assert 'data-index="0"' in html  # rows carry their original position
    assert "<script>" in html  # sort behavior embedded
