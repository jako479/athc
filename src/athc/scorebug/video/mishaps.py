"""What goes wrong while a game is read: a scoreboard that never came or could not be
read, and what we showed until a scoreboard said otherwise.

A play that is read well tells nothing.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from athc.scorebug.display import GOAL, OVERTIME, ordinal
from athc.scorebug.video.scoreboard import Score
from athc.scorebug.video.situation import (
    LONGEST_QUARTER,
    Situation,
    SituationTracker,
)

if TYPE_CHECKING:
    from athc.scorebug.video.reader import GameReader

# Our clock can be this many seconds off and still be right: at the snap the game takes
# up to 4 seconds off its own, and nothing shows how many.
CLOCK_MAY_BE_OFF = 4
# The points that only a scoreboard may tell: none, a safety or a two-point play, and a
# touchdown whose team was not clear in its results.
POINTS = {0, 2, 6}


@dataclass(frozen=True)
class Moment:
    """When something happened: the second in the video, and the time in the game. Each
    is None if it is not known."""

    in_video: float | None = None
    quarter: int | None = None
    seconds_left: int | None = None

    def __str__(self) -> str:
        """Write it as in "[12:33] Q2 10:28", as far as it is known."""
        parts = []
        if self.in_video is not None:
            parts.append(f"[{write_time(int(self.in_video))}]")
        if self.quarter:
            parts.append(write_quarter(self.quarter))
        if self.seconds_left is not None:
            parts.append(write_time(self.seconds_left))
        return " ".join(parts)


def write_time(seconds: int) -> str:
    """Write a time as in "12:33", or "1:02:33" from an hour on."""
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}:{minutes:02}:{seconds:02}"
    return f"{minutes}:{seconds:02}"


def write_quarter(quarter: int) -> str:
    """Write a quarter as in "Q2", or "OT"."""
    return "OT" if quarter == OVERTIME else f"Q{quarter}"


@dataclass(frozen=True)
class BoardRead:
    """What was read on one frame of a score screen."""

    score: Score | None
    situation: Situation
    # Whether there is a down on it, clear or not. A kickoff and a try have none.
    has_down: bool


@dataclass(frozen=True)
class _Shown:
    """What we showed."""

    score: Score | None
    quarter: int | None
    seconds_left: int | None
    down: tuple[int, int | None] | None
    away_has_ball: bool | None
    # Whether the results of the last play told the down and the ball.
    is_told: bool


@dataclass
class _Board:
    """A score screen: when it came up, and all that was clear on it so far."""

    since: Moment
    score: Score | None = None
    quarter: int | None = None
    # The first time on it: it can run down while the screen is up.
    seconds_left: int | None = None
    down: tuple[int, int | None] | None = None
    has_down: bool = False
    away_has_ball: bool | None = None

    def add(self, read: BoardRead) -> None:
        """Take in one more frame."""
        seen = read.situation
        self.score = read.score or self.score
        self.quarter = seen.quarter or self.quarter
        if self.seconds_left is None:
            self.seconds_left = seen.seconds_left
        self.down = _find_down(seen) or self.down
        self.has_down = self.has_down or read.has_down
        if seen.away_has_ball is not None:
            self.away_has_ball = seen.away_has_ball

    def find_unread(self) -> list[str]:
        """Return what was on it and never clear."""
        parts = {
            "score": self.score is None,
            "quarter": self.quarter is None,
            "clock": self.seconds_left is None,
            "down": self.down is None and self.has_down,
            "possession": self.away_has_ball is None,
        }
        return [name for name, is_missing in parts.items() if is_missing]


@dataclass
class Mishaps:
    """Looks at a game after every frame, and tells what went wrong with it."""

    tell: Callable[[Moment, str], None]
    _shown: _Shown | None = None
    _board: _Board | None = None
    # Whether a score screen was read since the start, so that what we show is of this
    # part of the game.
    _is_sure: bool = False
    # Whether a score screen came since the last play, and before the last snap.
    _had_board: bool = True
    _had_before: bool = True
    # How many plays had started, and whether the last one still runs.
    _plays: int | None = None
    _is_played: bool = False
    # The play that had none, until it is over: what looked like a snap can be none.
    _without: Moment | None = None
    # A time on the field that is not ours: when, ours and the field's. It counts once
    # the next picture says the same, as one can be misread.
    _other_clock: tuple[Moment, int | None, int] | None = None
    # Since when the results of a play, and a penalty, are up that were not read yet.
    _results: Moment | None = None
    _penalty: Moment | None = None

    def start_over(self) -> None:
        """Expect nothing: another part of the game comes, or frames went by unseen."""
        self.__init__(self.tell)

    def look(self, game: GameReader, in_video: float | None) -> None:
        """Take in what the game knows after one more frame, this far into its video."""
        situation = game.situation
        now = Moment(in_video, situation.quarter, game.seconds_left)
        if game.on_scoreboard:
            self._end_play()
            self._see_board(game, now)
            return
        if self._board is not None:
            self._check_board(game, self._board)
            self._is_sure = self._is_sure or self._board.score is not None
            self._board, self._results = None, None
        self._see_play(game, now)
        self._see_penalty(game, now)
        self._see_field_clock(game, now)
        self._shown = _Shown(
            game.score.score,
            situation.quarter,
            game.seconds_left,
            _find_down(situation),
            situation.away_has_ball,
            game.results_told,
        )

    def _see_board(self, game: GameReader, now: Moment) -> None:
        if self._board is None:
            self._board, self._had_board = _Board(now), True
        if game.board_read is not None:
            self._board.add(game.board_read)

    def _see_play(self, game: GameReader, now: Moment) -> None:
        before, self._plays = self._plays, game.plays
        if before is not None and game.plays < before:
            # It was no snap: something only lay over the clock.
            self._had_board, self._without = self._had_before, None
            self._is_played = False
        elif before is not None and game.plays > before and not self._is_played:
            if not self._had_board:
                self._without = now
            self._had_before, self._had_board = self._had_board, False
            self._is_played = True
        if game.is_tossed:
            self._had_board = False  # the one of the kickoff comes next
        if game.report_shows or game.is_tossed:
            self._end_play()
        if game.report_shows and self._results is None:
            self._results = now

    def _end_play(self) -> None:
        """Tell of the play that had no score screen, now that it was one for sure."""
        self._is_played = False
        if self._without is not None:
            self.tell(self._without, "Failed to find scoreboard")
            self._without = None

    def _see_penalty(self, game: GameReader, now: Moment) -> None:
        if game.penalty_shows:
            self._penalty = self._penalty or now
        elif self._penalty is not None and not game.reads_penalty:
            if game.known_penalty is None:
                self.tell(self._penalty, "Failed to read penalty")
            self._penalty = None

    def _see_field_clock(self, game: GameReader, now: Moment) -> None:
        """Tell of a clock on the field that said something else than ours."""
        other, self._other_clock = self._other_clock, None
        if game.field_clocks is None or not self._is_sure:
            return
        if game.clock_stopped_early and not self._had_board:
            return  # as below, and the scoreboard was missed
        ours, theirs = game.field_clocks
        if other is not None and not _is_off(other[2], theirs):
            at, before, shown = other
            self._tell_clock(at, _find_down(game.situation), before, shown)
        elif _is_off(ours, theirs):
            self._other_clock = now, ours, theirs

    def _tell_wrong(self, at: Moment, what: str, ours: str, theirs: str) -> None:
        self.tell(at, f"Wrong {what}: {ours}, should be {theirs}")

    def _tell_clock(
        self,
        at: Moment,
        down: tuple[int, int | None] | None,
        ours: int | None,
        theirs: int | None,
    ) -> None:
        where = "" if down is None else f" on {_write_down(down)}"
        clocks = f"{_write_left(ours)}, should be {_write_left(theirs)}"
        self.tell(at, f"Clock out of sync{where}: {clocks}")

    def _check_board(self, game: GameReader, board: _Board) -> None:
        """Tell what a score screen that is gone did not say, and what we had wrong."""
        unread = board.find_unread()
        if unread:
            self.tell(board.since, f"Failed to read scoreboard: {', '.join(unread)}")
        # Those of a field goal that is missed tell no down. Before the first scoreboard
        # none are read.
        is_expected = self._is_sure and not game.clock_stopped_early
        if self._results and is_expected and board.down and not game.results_read:
            self.tell(self._results, "Failed to read play results: down")
        if self._is_sure and self._shown is not None:
            clocks = self._shown.seconds_left, board.seconds_left
            is_same = self._shown.quarter == board.quarter
            # After a score or a touchback nobody knows how long ours ran on.
            if is_same and not game.clock_stopped_early and _is_off(*clocks):
                self._tell_clock(board.since, board.down, *clocks)
            for what, ours, theirs in self._compare(game, self._shown, board):
                self._tell_wrong(board.since, what, ours, theirs)

    def _compare(
        self, game: GameReader, ours: _Shown, board: _Board
    ) -> list[tuple[str, str, str]]:
        """Return what we showed that was wrong: what it is, ours and the board's."""
        wrong = []
        if ours.quarter and board.quarter and not _follows(ours, board):
            wrong.append(
                ("quarter", write_quarter(ours.quarter), write_quarter(board.quarter))
            )
        if ours.score and board.score and not _is_gain(ours.score, board.score):
            wrong.append(("score", _write_score(ours.score), _write_score(board.score)))
        if not ours.is_told:
            return wrong
        if ours.down and board.down and ours.down != board.down:
            wrong.append(("down", _write_down(ours.down), _write_down(board.down)))
        balls = ours.away_has_ball, board.away_has_ball
        if None not in balls and balls[0] is not balls[1]:
            names = [
                (game.away_name.name if is_away else game.home_name.name) or "unknown"
                for is_away in balls
            ]
            wrong.append(("possession", names[0], names[1]))
        return wrong


def _find_down(
    situation: Situation | SituationTracker,
) -> tuple[int, int | None] | None:
    if situation.down is None:
        return None
    return situation.down, situation.to_go


def _is_off(ours: int | None, theirs: int | None) -> bool:
    """Tell whether two times are further apart than our count can be off."""
    if ours is None or theirs is None:
        return False
    return abs(ours - theirs) > CLOCK_MAY_BE_OFF


def _is_gain(before: Score, after: Score) -> bool:
    """Tell whether one team made points that only a scoreboard tells, or none did."""
    gains = after.away - before.away, after.home - before.home
    return 0 in gains and POINTS.issuperset(gains)


def _follows(ours: _Shown, board: _Board) -> bool:
    """Tell whether the board's quarter is ours, or the next one at its start."""
    if ours.quarter == board.quarter:
        return True
    is_next = board.quarter == (ours.quarter or 0) + 1
    return is_next and ours.seconds_left == 0 and board.seconds_left == LONGEST_QUARTER


def _write_left(seconds: int | None) -> str:
    return "none" if seconds is None else write_time(seconds)


def _write_score(score: Score) -> str:
    """Write a score as in "7-3", the visitors first."""
    return f"{score.away}-{score.home}"


def _write_down(down: tuple[int, int | None]) -> str:
    """Write a down as in "3rd & 7"."""
    number, to_go = down
    return f"{ordinal(number)} & {'goal' if to_go == GOAL else to_go}"
