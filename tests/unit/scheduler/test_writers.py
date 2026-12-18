from __future__ import annotations

from pathlib import Path

import pytest

from athc.scheduler.domain.league import Conference, Division, Team
from athc.scheduler.domain.schedule import Game, Schedule
from athc.scheduler.writers.html_writer import HtmlScheduleWriter
from athc.scheduler.writers.txt_writer import TxtScheduleWriter
from athc.scheduler.writers.writer import available_writer_formats, get_writer

# A tiny hand-built schedule — no solver needed to exercise the writers.
_CONFERENCE = Conference(1, "C")
_DIVISION = Division(1, "C_D", _CONFERENCE, 2)
ALPHA = Team("Alpha", _CONFERENCE, _DIVISION)
BETA = Team("Beta", _CONFERENCE, _DIVISION)
SCHEDULE = Schedule(
    (
        Game(week=1, home=ALPHA, away=BETA),
        Game(week=2, home=BETA, away=ALPHA),
    )
)


# ---------------------------------------------------------------------------
# Schedule.games_by_week
# ---------------------------------------------------------------------------


def test_games_by_week_orders_the_weeks_and_each_weeks_games() -> None:
    gamma = Team("Gamma", _CONFERENCE, _DIVISION)
    delta = Team("Delta", _CONFERENCE, _DIVISION)
    late = Game(week=2, home=BETA, away=ALPHA)
    second = Game(week=1, home=gamma, away=delta)
    first = Game(week=1, home=ALPHA, away=BETA)
    by_week = Schedule((late, second, first)).games_by_week()
    # Weeks in order; a week's games by away team (Beta before Delta).
    assert list(by_week.items()) == [(1, [first, second]), (2, [late])]


def test_games_by_week_of_no_games_is_empty() -> None:
    assert Schedule(()).games_by_week() == {}


# ---------------------------------------------------------------------------
# writer registry
# ---------------------------------------------------------------------------


def test_available_writer_formats() -> None:
    assert available_writer_formats() == ("htm", "html", "txt")


def test_get_writer_returns_txt_writer(tmp_path: Path) -> None:
    assert isinstance(get_writer("txt", tmp_path / "s.txt", "Test"), TxtScheduleWriter)


def test_get_writer_returns_html_writer(tmp_path: Path) -> None:
    assert isinstance(
        get_writer("html", tmp_path / "s.html", "Test"), HtmlScheduleWriter
    )
    assert isinstance(get_writer("htm", tmp_path / "s.htm", "Test"), HtmlScheduleWriter)


def test_get_writer_is_case_insensitive(tmp_path: Path) -> None:
    assert isinstance(get_writer("TXT", tmp_path / "s.txt", "Test"), TxtScheduleWriter)


def test_get_writer_errors_on_unsupported_format(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        get_writer("xml", tmp_path / "s.xml", "Test")


# ---------------------------------------------------------------------------
# TxtScheduleWriter
# ---------------------------------------------------------------------------


def test_txt_writer_render_groups_games_by_week() -> None:
    assert (
        TxtScheduleWriter("unused").render(SCHEDULE)
        == "Week 1\nBeta#Alpha\nWeek 2\nAlpha#Beta\n"
    )


def test_txt_writer_write_creates_file(tmp_path: Path) -> None:
    path = tmp_path / "schedule.txt"
    TxtScheduleWriter(path).write(SCHEDULE)
    # LF on every platform: the import format is LF.
    assert path.read_bytes() == b"Week 1\nBeta#Alpha\nWeek 2\nAlpha#Beta\n"


# ---------------------------------------------------------------------------
# HtmlScheduleWriter
# ---------------------------------------------------------------------------


def test_html_writer_render_produces_html_document() -> None:
    out = HtmlScheduleWriter("unused", league_name="Test").render(SCHEDULE)
    assert out.startswith("<html>")
    assert "</html>" in out
    assert "Alpha" in out and "Beta" in out
    assert "Beta at Alpha" in out


def test_html_writer_write_creates_file(tmp_path: Path) -> None:
    path = tmp_path / "schedule.html"
    HtmlScheduleWriter(path, league_name="Test").write(SCHEDULE)
    assert path.read_text(encoding="utf-8").startswith("<html>")


def test_html_writer_title_carries_the_league_name() -> None:
    out = HtmlScheduleWriter("unused", league_name="Test", season_label="2048").render(
        SCHEDULE
    )
    assert "<title>Test, 2048</title>" in out
    assert "<H1>Test" in out


def test_html_writer_includes_season_label_when_provided() -> None:
    assert "2048" in HtmlScheduleWriter(
        "unused", league_name="Test", season_label="2048"
    ).render(SCHEDULE)
