"""Plain-text schedule writer: one line per game, grouped by week."""

from __future__ import annotations

from dataclasses import dataclass
from os import PathLike
from pathlib import Path

from athc.scheduler.domain.schedule import Game, Schedule

StrPath = str | PathLike[str]


def _format_week_game(game: Game) -> str:
    return f"{game.away.metro}#{game.home.metro}"


@dataclass(frozen=True, slots=True)
class TxtScheduleWriter:
    """Write a compact text schedule (`Week N` headers, then `away#home` lines)."""

    path: StrPath

    def write(self, schedule: Schedule) -> None:
        # newline="\n": the import format is LF (see docs/formats/schedule-import.md);
        # without this, write_text emits CRLF on Windows.
        Path(self.path).write_text(
            self.render(schedule), encoding="utf-8", newline="\n"
        )

    def render(self, schedule: Schedule) -> str:
        games_by_week = schedule.games_by_week()
        weeks = sorted(games_by_week)

        lines: list[str] = []
        for week in weeks:
            lines.append(f"Week {week}")
            for game in games_by_week[week]:
                lines.append(_format_week_game(game))

        return "\n".join(lines) + "\n"
