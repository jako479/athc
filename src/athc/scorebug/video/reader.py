"""Turn a stream of captured frames into the score to display."""

import copy
import time
from dataclasses import dataclass, field, replace
from functools import partial

import numpy as np

from athc.scorebug.display import Display, Play, Record
from athc.scorebug.picture import GAME_WIDTH, Image, Picture
from athc.scorebug.teams import LETTERED_CITIES
from athc.scorebug.video import scoreboard
from athc.scorebug.video.clock import RunningClock
from athc.scorebug.video.names import NameTracker, TextReader, read_team
from athc.scorebug.video.pause import GameTime
from athc.scorebug.video.penalty_box import PenaltyReader
from athc.scorebug.video.play_results import NewDown, ResultsReader, is_away
from athc.scorebug.video.records import read_records
from athc.scorebug.video.scoreboard import Score
from athc.scorebug.video.screens import (
    VIEW_AREA,
    cut_view,
    is_break,
    is_injury_up,
    is_kick,
    is_penalty_up,
    is_referee_up,
    is_report_up,
    is_unrendered_scoreboard,
)
from athc.scorebug.video.situation import (
    Situation,
    SituationTracker,
    has_down,
    is_field_clock_gone,
    read_board_play_clock,
    read_call,
    read_field_clock,
    read_play,
    read_play_clock,
    read_situation,
    read_try,
)
from athc.scorebug.video.toss import (
    Toss,
    away_kicks,
    cut_box,
    cut_records,
    cut_teams,
    has_box,
    has_square,
    is_blank,
    is_dark,
    is_heads_or_tails,
    is_stadium,
    read_toss,
)

# A score screen that stays unchanged this many seconds counts as a second read. It
# is longer than any single video frame.
SECOND_READ_AFTER = 0.25
# A picture that has not changed for this long is paused. Plays never stand still.
PAUSED_AFTER = 0.5
# The part of the picture to watch for movement, from top to bottom in game coordinates.
# The player's own controls come up below it.
MOVING_TOP, MOVING_BOTTOM = 60, 400
# How much of the picture may be out of the window for a dark one to be the coin toss,
# in game pixels at any side. What is out of it reads as black.
MAY_BE_OUT = 8
# The most one team gains between two looks at the scoreboard: a touchdown and a
# two-point conversion.
MOST_POINTS_AT_ONCE = 8


class ScoreTracker:
    """Decides which reads to believe. A rejected read never clears the score."""

    def __init__(self) -> None:
        self.score: Score | None = None
        self._unconfirmed: Score | None = None

    def update(self, read: Score | None) -> bool:
        """Take in one frame's read; return True if the displayed score changed.

        A score that follows from the last one counts at once, since it may be on
        screen for a single frame. An unlikely one, such as after skipping through
        the video, must be read twice in a row.
        """
        if read is None:
            return False
        if read == self.score:
            self._unconfirmed = None
            return False
        if not self._likely(read) and read != self._unconfirmed:
            self._unconfirmed = read
            return False
        self.score = read
        self._unconfirmed = None
        return True

    def reset(self) -> None:
        """Forget everything, for a new video."""
        self.score = None
        self._unconfirmed = None

    def _likely(self, read: Score) -> bool:
        if self.score is None:
            return True
        gains = (read.away - self.score.away, read.home - self.score.home)
        return all(0 <= gain <= MOST_POINTS_AT_ONCE for gain in gains)


@dataclass
class _Snap:
    """What a snap changed, for when the clock comes back on the same field. Then it was
    none: something only lay over the clock."""

    # Our clocks, which go on here as if there was no snap.
    clock: RunningClock
    # As both were before.
    after_snap: bool
    report_was_up: bool
    flag: bool
    told: Situation | None


@dataclass
class GameReader:
    """Follows one game's score, team names, records, clock and timeouts."""

    score: ScoreTracker = field(default_factory=ScoreTracker)
    away_name: NameTracker = field(default_factory=NameTracker)
    home_name: NameTracker = field(default_factory=NameTracker)
    situation: SituationTracker = field(default_factory=SituationTracker)
    clock: RunningClock = field(default_factory=RunningClock)
    # Everything here goes by the game's own time, which stands still during a pause.
    game_time: GameTime = field(default_factory=GameTime)
    # Whether the last frame was the play-calling screen, which holds the score.
    play_calling: bool = False
    # Whether the game is on the field: from the first frame with its clock until
    # another screen is known. Its clock leaves at the snap, and a black frame changes
    # nothing.
    on_field: bool = False
    # Whether the ball was snapped and no scoreboard has followed yet. Until then,
    # what is known of the down is out of date.
    after_snap: bool = False
    # Whether the last frame had an injury message, in the bottom right of the field.
    injury_up: bool = False
    # Whether there was a penalty and the game has not gone on: no scoreboard, snap,
    # kick, coin toss or break since.
    flag: bool = False
    # The last penalty, whether its box was up in the last frame, and how much wider
    # than high the picture was at the last results of a play.
    _penalty: PenaltyReader | None = None
    _penalty_shows: bool = False
    _stretch: float = 1.0
    # What was clear so far on the score screen that is showing.
    _board: Situation | None = None
    # Where its scoreboard last put the game; None if the last new strip had none, or
    # one that did not render.
    _aligned: Picture | None = None
    _last_strip: Image | None = None
    _last_read: Score | None = None
    _last_read_at: float = 0.0
    # Whether the button of the team with the ball is dark on the score screen that is
    # showing: the team has called its play.
    _has_called: bool = False
    # When the last score screen went away: for as long as only black frames came since,
    # and until the field or the end of a play.
    _closed_at: float | None = None
    _left_at: float | None = None
    # Whether the clock was on the field in the last frame that could tell. And whether
    # the ball was snapped or kicked on this field.
    _clock_shows: bool = False
    _snap: _Snap | None = None
    _is_kicked: bool = False
    _last_view: Image | None = None
    _moved_at: float = 0.0
    # The last frame's view of the field, if it was the field. Kept only while a kick
    # is watched for.
    _field_before: Image | None = None
    _report_shows: bool = False
    # Whether it showed and no scoreboard has followed yet.
    _report_was_up: bool = False
    # What the results of a play are read with, None while none are up. What the last
    # look at them said: the down, the yards to go and whether the visitors have the
    # ball, None if that stays as it is. And whether their down was told.
    _results: ResultsReader | None = None
    _last_said: tuple[int, int, bool | None] | None = None
    _results_told: bool = False
    # The down and the ball that the results told since the last scoreboard or snap, and
    # those that they had told when the scoreboard that is showing came up.
    _told: Situation | None = None
    _told_before_board: Situation | None = None
    # What the last score screen announced, and whether the team with the ball then
    # asked for its two-point plays. That makes a two-point play of an extra point.
    _announced: Play = Play.NORMAL
    _two_point: bool = False
    # Whether the last frame was the stadium screen or the coin toss's page with Heads
    # and Tails, or a black frame after one. The score stays away until a score screen
    # or anything else that is not dark shows.
    toss_up: bool = False
    # The teams' nicknames, from the stadium screen; empty if it was not seen.
    away_nickname: str = ""
    home_nickname: str = ""
    # The week in the video's title, None without one. It tells how many games a record
    # has.
    week: int | None = None
    # Each team's record before this game, from the stadium screen; None until one was
    # read there.
    away_record: Record | None = None
    home_record: Record | None = None
    # What the league file said of this game, for when its video is back: what it was
    # asked about, and both records, None if it has none. Only the main thread has to do
    # with these.
    league_asked: tuple[object, ...] | None = None
    league_records: tuple[Record, Record] | None = None
    # One reader for each team on the stadium screen, so that a still screen is read
    # once.
    _read_away: TextReader[tuple[str, str]] = field(
        default_factory=lambda: TextReader(read_team)
    )
    _read_home: TextReader[tuple[str, str]] = field(
        default_factory=lambda: TextReader(read_team)
    )
    # The same for both records, with the week that they were read for.
    _read_records: TextReader[tuple[Record | None, Record | None]] | None = None
    _records_week: int | None = None
    # The same for the coin toss's sentence, with the teams that it was read for: the
    # same box says more once they are known.
    _read_box: TextReader[Toss | None] | None = None
    _box_teams: tuple[str | None, str | None] = None, None
    # Whether a coin toss was read and no play has followed yet.
    _tossed: bool = False

    @property
    def play(self) -> Play:
        """Return what kind of play the last score screen or coin toss announced."""
        if self._announced is Play.EXTRA_POINT and self._two_point:
            return Play.TWO_POINT
        return self._announced

    @property
    def has_record(self) -> bool:
        """Tell whether a team's record was read."""
        return self.away_record is not None or self.home_record is not None

    @property
    def is_playing(self) -> bool:
        """Tell whether a scoreboard or the field shows, or a coin toss was read since
        the last play."""
        return self.play_calling or self.on_field or self._tossed

    @property
    def on_scoreboard(self) -> bool:
        """Tell whether a score screen is up, or only black frames came after one."""
        return self.play_calling or self._closed_at is not None

    @property
    def scoreboard_rendered(self) -> bool:
        """Tell whether the last frame had a scoreboard that can be read, and not only
        its colors."""
        return self._aligned is not None

    @property
    def report_up(self) -> bool:
        """Tell whether a play report is up, or was and the game has not gone on."""
        return self._report_shows or self._report_was_up

    def read(self, frame: Image, picture: Picture) -> bool:
        """Read one frame; return True if the score or a name changed."""
        now = self.game_time.now()
        was_calling = self.play_calling
        changed = self._read_strip(frame, picture, now)
        if self.game_time.is_held:
            # Its clocks can go on in a pause that is over unnoticed. Our time stands
            # still then, so their seconds would seem to take none.
            self.clock.time_scoreboard_anew()
        if self.play_calling:
            # A score screen is not the field, also one that is drawn wrong.
            self.toss_up = False
            self.leave_field()
            self._field_before = None
            return changed
        if was_calling:
            self._closed_at = self._left_at = now
        view = cut_view(frame, picture)
        changed |= self._read_toss(frame, picture, view, now)
        self._read_field(frame, picture, view, now)
        return changed

    def look_away(self) -> None:
        """Take note that the picture was out of sight for a while, or that the play
        was set up again behind one of the game's own screens.

        What comes back is not what went away, and neither the snap nor the kick made
        it so: both are looked for from the start again. A snap that was told before is
        still none if the clock is back on this field.
        """
        self._clock_shows = False
        self._field_before = None
        self._close_results()

    def move_camera(self) -> None:
        """Take note that the camera may stand elsewhere now, in the same play.

        That is no kick.
        """
        self._field_before = None

    def leave_field(self) -> None:
        """Take note that another screen is up. The clock went with the field, and that
        is no snap."""
        self.on_field = self._clock_shows = self._is_kicked = False
        self._snap = None

    def hold(self, is_paused: bool) -> None:
        """Pause the game, or let it go on, with only what ran before."""
        self.game_time.hold(is_paused)

    def _keep_time(self, now: float) -> None:
        """Write the time that was counted down, and start the count over from it."""
        self.situation.seconds_left = self._time_left(now)
        self.clock.start_over(now)

    def _read_toss(
        self, frame: Image, picture: Picture, view: Image, now: float
    ) -> bool:
        """Read the stadium screen or the coin toss; return True if a name changed."""
        if not is_dark(view):
            # The stadium screen, or else the coin toss is over.
            self.toss_up = is_stadium(frame, picture)
            return self.toss_up and self._see_teams(frame, picture)
        if is_blank(view):
            return False  # one comes between two screens, and changes nothing
        if has_box(frame, picture):
            toss = self._read_sentence(cut_box(frame, picture))
            return toss is not None and self._see_toss(toss, now)
        if is_heads_or_tails(frame, picture):
            # The coin toss starts here, also before overtime, with no stadium screen.
            self.toss_up = True
        # No other black frame changes it: the coin in the air, the coin toss's other
        # boxes, and the referee on a black screen at a timeout.
        return False

    def _see_teams(self, frame: Image, picture: Picture) -> bool:
        """Take both teams and their records from the stadium screen; return True if a
        city changed."""
        away_city, away_nickname, home_city, home_nickname = cut_teams(frame, picture)
        away = self._read_away(away_city, away_nickname)
        home = self._read_home(home_city, home_nickname)
        if any(away):
            self.away_nickname = away[1]
        if any(home):
            self.home_nickname = home[1]
        self._see_records(*cut_records(frame, picture))
        return self.away_name.settle(away[0]) | self.home_name.settle(home[0])

    def _see_records(self, away: Image, home: Image) -> None:
        """Take both records from their pictures. One that is not clear takes nothing
        back."""
        if self._read_records is None or self.week != self._records_week:
            self._records_week = self.week
            self._read_records = TextReader(partial(read_records, week=self.week))
        away_record, home_record = self._read_records(away, home)
        if away_record is not None:
            self.away_record = away_record
        if home_record is not None:
            self.home_record = home_record

    def _read_sentence(self, box: Image) -> Toss | None:
        """Read what the coin toss's box says of this game's two teams."""
        away, home = teams = self.away_name.name, self.home_name.name
        if self._read_box is None or teams != self._box_teams:
            self._box_teams = teams
            self._read_box = TextReader(partial(read_toss, away=away, home=home))
        return self._read_box(box)

    def _see_toss(self, toss: Toss, now: float) -> bool:
        """Set the game up for the kickoff that follows the coin toss.

        Return True if that gave the game its first score.
        """
        if self._tossed and toss.city is None:
            # A picture of the same box that is not clear takes nothing back.
            return False
        starts = self.score.score is None
        if starts:
            # Nothing was read yet, so the game starts: 0 to 0.
            self.score.update(Score(0, 0))
        self.situation.start_after_toss(
            away_kicks(toss, self.away_name.name, self.home_name.name)
        )
        self._tossed = True
        self._announced, self._two_point = Play.KICKOFF, False
        # What was left of the last play is over.
        self._keep_time(now)
        self.clock.expect_kick()
        self.after_snap = self._report_shows = self._report_was_up = False
        self.flag, self._told = False, None
        return starts

    def _read_field(
        self, frame: Image, picture: Picture, view: Image, now: float
    ) -> None:
        """Take in a frame that is no score screen: the field, or what ends a play."""
        is_moving = self._is_moving(frame, picture, now)
        self.injury_up = is_injury_up(frame, picture)
        self._report_shows = is_report_up(frame, picture)
        if self._report_shows:
            self._report_was_up = True
            self._read_results(frame, picture)
        else:
            self._close_results()
        # Only one of the three shows, so the next is not looked for once one is known.
        has_referee = not self._report_shows and is_referee_up(frame, picture)
        on_break = not (self._report_shows or has_referee) and is_break(frame, picture)
        is_over = self._report_shows or has_referee or on_break
        if on_break:
            self.flag = False
        has_penalty = has_referee and is_penalty_up(frame, picture)
        if has_penalty:
            self.flag = True
            self._read_penalty(frame, picture)
        self._penalty_shows = has_penalty
        is_black, on_clock = is_dark(view), None
        if is_over or self.toss_up or (is_black and _is_toss(frame, picture)):
            self.leave_field()
        elif is_black:
            # It comes between two screens. It shows no field, but ends none.
            self._clock_shows = False
        else:
            on_clock = read_field_clock(frame, picture)
            self.on_field = self.on_field or on_clock is not None
        shows_field = self.on_field and not is_black
        if shows_field and self._left_at is not None:
            # The clocks run from there on, also through what came in between.
            self.clock.leave_scoreboard(self._left_at)
        if shows_field or is_over or self.toss_up:
            # One that gives way to the referee, as at a time-out, takes nothing off.
            self._left_at = None
        if not is_black or is_over or self.toss_up:
            self._closed_at = None
        if shows_field:
            # Before a score is known nothing shows, and this may still be the field of
            # a game that was just quit: its time must not reach the next one.
            if on_clock is not None:
                self._take_snap_back()
            if self.score.score is not None:
                self._see_field_clocks(on_clock, frame, picture, now)
            else:
                self.clock.forget_field_clocks()
        snapped = shows_field and self._is_snap(on_clock, frame, picture)
        if snapped:
            without = copy.deepcopy(self.clock)
            self._snap = _Snap(
                without,
                self.after_snap,
                self._report_was_up,
                self.flag,
                self._told,
            )
        seen = {
            "is_moving": is_moving,
            "is_over": is_over,
            "two_minute_time": self.situation.is_two_minute_time,
            "on_field": shows_field,
            "moves_until": self._moved_at + PAUSED_AFTER,
        }
        if self._snap is not None:
            self._snap.clock.see_field(now, **seen)
        is_kick, kick_due = self._is_kick(view, shows_field), self.clock.kick_due
        self.clock.see_field(now, snapped=snapped, kicked=is_kick, **seen)
        left = self._time_left(now)
        if is_over:
            self._tossed = False
        if is_over and left == 0:
            # The quarter ended with this play.
            self._keep_time(now)
            self.situation.end_quarter()
        else:
            self.situation.see_time(left)
        is_kicked = not is_over and kick_due and not self.clock.kick_due
        if is_kicked:
            self._is_kicked = True
        if snapped or is_kicked:
            # The kick counts as the snap too.
            self.after_snap = True
            # The score screen in between can have been missed.
            self._report_was_up = self.flag = False
            self._told = None

    def _read_penalty(self, frame: Image, picture: Picture) -> None:
        """Take a look at the penalty that is up, until all of it is known."""
        if self._penalty is None or not self._penalty_shows:
            self._penalty = PenaltyReader()
        away, home = self._find_cities()
        # The box itself does not tell how wide the picture is, but the results of the
        # plays before did.
        picture = replace(picture, stretch=self._stretch)
        self._penalty.read(frame, picture, away, home)

    def _find_cities(self) -> tuple[str, str]:
        """Return the cities of both teams as they show, empty if one is not known."""
        away, _ = _show_team(self.away_name.name, "")
        home, _ = _show_team(self.home_name.name, "")
        return away or "", home or ""

    def _read_results(self, frame: Image, picture: Picture) -> None:
        """Take in the results of a play: their down counts once two looks in a row say
        the same. Nothing changes before that, and they are not read again after it.

        Before a score is known they may be of a game that was just quit.
        """
        if self.score.score is None or self._results_told:
            return
        if self._results is None:
            self._results = ResultsReader()
        said = self._find_new_down(self._results.read(frame, picture))
        self._stretch = self._results.stretch or self._stretch
        before, self._last_said = self._last_said, said
        if said is None or said != before:
            return
        self._results_told = True
        self.situation.see_results(*said)
        self._told = Situation(
            down=self.situation.down,
            to_go=self.situation.to_go,
            away_has_ball=self.situation.away_has_ball,
        )
        self._announced, self._two_point, self.flag = Play.NORMAL, False, False

    def _close_results(self) -> None:
        """Take note that no results are up: the next ones are of another play."""
        self._results, self._last_said, self._results_told = None, None, False

    def _find_new_down(
        self, read: NewDown | None
    ) -> tuple[int, int, bool | None] | None:
        """Return the down, the yards to go and whether the visitors have the ball, None
        if it stays where it is; nothing at all if it is not clear which team has it."""
        if read is None:
            return None
        if not read.city:
            return read.down, read.to_go, None
        away_has_ball = is_away(read.city, *self._find_cities())
        if away_has_ball is None:
            return None
        return read.down, read.to_go, away_has_ball

    def _see_field_clocks(
        self, seconds_left: int | None, frame: Image, picture: Picture, now: float
    ) -> None:
        """Let the clocks on the field set ours, and tell the speed.

        `seconds_left` is what the game clock says, None if it cannot be read. They tell
        neither the kick nor the quarter.
        """
        if self.game_time.is_held:
            # They can go on in a pause that is over unnoticed. Our time stands still
            # then, so their seconds would seem to take none.
            self.clock.forget_field_clocks()
        if seconds_left is None:
            self.clock.miss_field_clocks()
            return
        self.situation.update_clock(seconds_left)
        self.clock.see_field_clocks(seconds_left, read_play_clock(frame, picture), now)

    def _is_snap(
        self, seconds_left: int | None, frame: Image, picture: Picture
    ) -> bool:
        """Tell whether the ball is snapped in this frame: the clock left the field.

        Before a kickoff it goes too, and there the kick counts. What happens during a
        pause is looked at after it.
        """
        if seconds_left is not None:
            self._clock_shows = True
            return False
        if not self._clock_shows or self.game_time.is_held:
            return False
        if not is_field_clock_gone(frame, picture):
            return False  # it is only not clear
        self._clock_shows = False
        is_kickoff = self._is_kicked or self.clock.watches_for_kick
        return not is_kickoff

    def _take_snap_back(self) -> None:
        """Take note that the clock is on the same field again, so it was no snap."""
        snap, self._snap = self._snap, None
        if snap is not None:
            self.clock = snap.clock
            self.after_snap = snap.after_snap
            self._report_was_up = snap.report_was_up
            self.flag, self._told = snap.flag, snap.told

    def _is_kick(self, view: Image, shows_field: bool) -> bool:
        """Tell whether the camera moved since the field frame right before this one.

        Only while the kick is watched for. What is not the field is skipped, and the
        comparing starts over after it: a black frame, the referee, a report or a break
        screen. So the change from any of those to the field is no kick.
        """
        if not self.clock.watches_for_kick or not shows_field:
            self._field_before = None
            return False
        if self.game_time.is_held:
            return False
        before, self._field_before = self._field_before, view
        return before is not None and is_kick(before, view)

    def _is_moving(self, frame: Image, picture: Picture, now: float) -> bool:
        top = max(round(picture.top + MOVING_TOP * picture.scale), 0)
        bottom = max(round(picture.top + MOVING_BOTTOM * picture.scale), 0)
        left = max(round(picture.left), 0)
        right = max(round(picture.left + GAME_WIDTH * picture.scale), 0)
        view = frame[top:bottom:6, left:right:6].copy()
        if self._last_view is None or not np.array_equal(view, self._last_view):
            self._last_view, self._moved_at = view, now
        return now - self._moved_at < PAUSED_AFTER

    def _read_strip(self, frame: Image, picture: Picture, now: float) -> bool:
        strip = scoreboard.cut_strip(frame, picture)
        # The browser repaints more often than the video changes.
        is_new = self._last_strip is None or not np.array_equal(strip, self._last_strip)
        if not is_new and self.scoreboard_rendered:
            # Its buttons can change while the scoreboard does not.
            self._see_buttons(frame)
            if time.monotonic() - self._last_read_at < SECOND_READ_AFTER:
                return False
            return self.score.update(self._last_read)
        if is_new:
            self._last_strip, self._last_read = strip, None
            self._aligned = scoreboard.align(strip, picture)
        aligned = self._aligned
        # The plays around a strip can come and go while the strip stays the same.
        if aligned is None and not is_unrendered_scoreboard(frame, picture):
            self.play_calling = False
            return False
        # The game may draw it again, with a black frame in between.
        if not self.on_scoreboard:
            self._board = None
            self._told_before_board, self._told = self._told, None
            self._has_called = False
            self.clock.open_scoreboard(now)
        self.play_calling = True
        self._tossed = False
        self._report_shows = self._report_was_up = False
        self._close_results()
        self.injury_up = False
        if aligned is None:
            return False  # nothing on it can be read
        strip = scoreboard.cut_strip(frame, aligned)
        read = scoreboard.read_score(strip)
        if read is None:
            # The buttons can still be clear while the score is not.
            self._see_buttons(frame)
            return False
        # A score screen that stands still because of a pause has been read twice too.
        self._last_read, self._last_read_at = read, time.monotonic()
        self.after_snap = self.flag = False
        changed = self.score.update(read)
        away, home = scoreboard.cut_names(frame, aligned)
        changed |= self.away_name.update(away)
        changed |= self.home_name.update(home)
        if self._board is None:
            # The buttons of this score screen tell it anew.
            self._two_point = False
        self._board = read_situation(strip).filled_from(self._board)
        if self._board.down is None and has_down(strip):
            # It is there but not clear, as often on the first frame.
            self._board = self._board.filled_from(self._told_before_board)
        # Whatever this score screen reads replaces our clocks. Where its clock is not
        # clear, the time we counted stays.
        self._keep_time(now)
        self.situation.update(self._board)
        self._announced = read_play(strip, self.situation.down)
        # A two-point play takes no time either, so the clock need not know of it.
        self.clock.see_scoreboard(
            self._announced,
            self._board.seconds_left,
            read_board_play_clock(strip),
            now,
            quarter=self.situation.quarter,
        )
        # After its numbers, as what comes off goes by the play clock at the call.
        self._see_buttons(frame)
        return changed

    def _see_buttons(self, frame: Image) -> None:
        """Take note of two buttons of the team with the ball.

        One tells an extra point from a two-point play, the other whether the team
        has called its play. Only once this score screen has told who has the ball,
        and from where its scoreboard put the game: the place handed in can be
        several pixels off.
        """
        if self._board is None or self._aligned is None:
            return
        called = read_try(frame, self._aligned, self.situation.away_has_ball)
        if called is not None:
            self._two_point = called is Play.TWO_POINT
        has_called = read_call(frame, self._aligned, self.situation.away_has_ball)
        if has_called is False:
            self.clock.unpick_play()
        elif has_called and not self._has_called:
            self.clock.pick_play()
        if has_called is not None:
            self._has_called = has_called

    def _time_left(self, now: float) -> int | None:
        last_seen = self.situation.seconds_left
        return None if last_seen is None else max(last_seen - self.clock.gone(now), 0)

    @property
    def seconds_left(self) -> int | None:
        """Return the time left, counted on by itself since it was last read."""
        return self._time_left(self.game_time.now())

    @property
    def play_clock(self) -> int | None:
        """Return the play clock, counted on by itself; None while there is none."""
        return self.clock.play_clock(self.game_time.now())

    @property
    def play_clock_in_play(self) -> int | None:
        """Return what most networks show for the play clock during a play; None while
        there is no play."""
        return self.clock.play_clock_in_play(self.game_time.now())

    def next_change(self) -> float | None:
        """Return in how many seconds one of our clocks shows its next number, None if
        none of them does: also while the game is paused, and before the first score."""
        if self.score.score is None or self.game_time.is_held:
            return None
        now = self.game_time.now()
        due = self.clock.next_change(now, self.situation.seconds_left)
        return None if due is None else max(due - now, 0.0)

    @property
    def display(self) -> Display | None:
        """Return what to show, or None before the first good read."""
        score = self.score.score
        if score is None:
            return None
        away, away_nickname = _show_team(self.away_name.name, self.away_nickname)
        home, home_nickname = _show_team(self.home_name.name, self.home_nickname)
        return Display(
            away or "Visitor",
            score.away,
            home or "Home",
            score.home,
            self.situation.quarter,
            self.seconds_left,
            self.situation.away_timeouts,
            self.situation.home_timeouts,
            self.situation.down,
            self.situation.to_go,
            self.play_clock,
            self.situation.away_has_ball,
            away_nickname=away_nickname,
            home_nickname=home_nickname,
            play=self.play,
            play_clock_in_play=self.play_clock_in_play,
            away_record=_write_record(self.away_record),
            home_record=_write_record(self.home_record),
            flag=self.flag,
            penalty=self._penalty.penalty if self.flag and self._penalty else None,
        )


def _write_record(record: Record | None) -> str:
    """Return a record as the display has it: empty if it is not known."""
    return "" if record is None else str(record)


def _show_team(name: str | None, nickname: str) -> tuple[str | None, str]:
    """Return a team's city and nickname as they are shown: a New York without the
    letter that tells the two apart, which tells the nickname if nothing else did."""
    city, known = LETTERED_CITIES.get(name or "", (name, ""))
    return city, nickname or known


def _is_toss(frame: Image, picture: Picture) -> bool:
    """Tell whether a dark frame belongs to the coin toss, by its box or its square."""
    height, width = frame.shape[:2]
    left, top, columns, rows = (each * picture.scale for each in VIEW_AREA)
    left, top = picture.left + left, picture.top + top
    out = max(-left, -top, left + columns - width, top + rows - height)
    if out > MAY_BE_OUT * picture.scale:
        return False  # only scrolled away
    return has_box(frame, picture) or has_square(frame, picture)
