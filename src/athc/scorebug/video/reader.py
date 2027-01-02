"""Turn a stream of captured frames into the score to display."""

import copy
from dataclasses import dataclass, field, replace
from functools import partial

import numpy as np

from athc.scorebug.display import Display, Penalty, Play, Record
from athc.scorebug.picture import GAME_WIDTH, Image, Picture
from athc.scorebug.teams import LETTERED_CITIES
from athc.scorebug.video import scoreboard
from athc.scorebug.video.background import AtOnce, Background
from athc.scorebug.video.board_details import read_details
from athc.scorebug.video.clock import RunningClock
from athc.scorebug.video.mishaps import BoardRead
from athc.scorebug.video.names import NameTracker, TextReader, read_team
from athc.scorebug.video.pause import GameTime
from athc.scorebug.video.penalty_box import PenaltyReader
from athc.scorebug.video.play_results import (
    EXTRA_POINT,
    TOUCHDOWN_POINTS,
    Kick,
    NewDown,
    ResultsReader,
    Told,
    Touchdown,
    is_away,
)
from athc.scorebug.video.records import read_records
from athc.scorebug.video.scoreboard import Score
from athc.scorebug.video.screens import (
    VIEW_AREA,
    cut_view,
    is_break,
    is_injury_up,
    is_kick,
    is_penalty_up,
    is_quarter_over,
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

# A picture that has not changed for this long is paused. Plays never stand still.
PAUSED_AFTER = 0.5
# The part of the picture to watch for movement, from top to bottom in game coordinates.
# The player's own controls come up below it.
MOVING_TOP, MOVING_BOTTOM = 60, 400
# How much of the picture may be out of the window for a dark one to be the coin toss,
# in game pixels at any side. What is out of it reads as black.
MAY_BE_OUT = 8


class ScoreTracker:
    """Keeps the last score that was read. A scoreboard that is not clear takes nothing
    back."""

    def __init__(self) -> None:
        self.score: Score | None = None

    def update(self, read: Score | None) -> bool:
        """Take in one frame's read; return True if the displayed score changed.

        Any score counts at once, also a lower one: the video was wound back then. It
        may be on screen for a single frame.
        """
        if read is None or read == self.score:
            return False
        self.score = read
        return True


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
    awaited: ResultsReader | None


# What the stadium screen says: both teams, each with its city and its nickname, and
# both records.
type Stadium = tuple[
    tuple[str, str], tuple[str, str], tuple[Record | None, Record | None]
]


# A frame that came while an earlier one was being read, and where the picture is on it.
type Skipped = tuple[Image, Picture]


@dataclass
class GameReader:
    """Follows one game's score, team names, records, clock and timeouts."""

    score: ScoreTracker = field(default_factory=ScoreTracker)
    away_name: NameTracker = field(default_factory=NameTracker)
    home_name: NameTracker = field(default_factory=NameTracker)
    situation: SituationTracker = field(default_factory=SituationTracker)
    clock: RunningClock = field(default_factory=RunningClock)
    # Where the texts are read that take long: the results of a play, a penalty and the
    # stadium screen.
    background: Background = field(default_factory=AtOnce)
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
    # How many plays have started, by a snap or a kick.
    plays: int = 0
    # Whether the last frame had an injury message, in the bottom right of the field.
    injury_up: bool = False
    # Whether there was a penalty and the game has not gone on: no scoreboard, snap,
    # kick, coin toss or break since.
    flag: bool = False
    # What the last penalty is read with, whether one of its looks is being read, the
    # newest frame that came meanwhile, and what is known of the penalty. Whether its
    # box was up in the last frame, and how much wider than high the picture was at the
    # last results of a play.
    _penalty: PenaltyReader | None = None
    _reads_penalty: bool = False
    _skipped_penalty: Skipped | None = None
    _known_penalty: Penalty | None = None
    _penalty_shows: bool = False
    _stretch: float = 1.0
    # What was clear so far on the score screen that is showing.
    _board: Situation | None = None
    # Where its scoreboard last put the game; None if the last new strip had none, or
    # one that did not render.
    _aligned: Picture | None = None
    _last_strip: Image | None = None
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
    # What the results of a play are read with, None while none are up. Whether one of
    # their texts is being read, the newest frame that came meanwhile, and whether they
    # told something. A window that stands still sends no other one after it.
    _results: ResultsReader | None = None
    _reads_results: bool = False
    _skipped_results: Skipped | None = None
    _results_told: bool = False
    # The last results, for as long as what they tell still counts: until a scoreboard
    # told it, a snap, a kick or a coin toss. They can be gone before they are read.
    _awaited: ResultsReader | None = None
    # The down and the ball that the results told since the last scoreboard or snap, and
    # those that were known when the scoreboard that is showing came up.
    _told: Situation | None = None
    _known_before_board: Situation | None = None
    # Whether the last results told a down or a good kick, also if that came too late.
    results_read: bool = False
    # What the results of the last play are read with, until the next one starts, and
    # whether they said that its clock stopped before it was over. Ours ran on then.
    _last_results: ResultsReader | None = None
    clock_stopped_early: bool = False
    # Our clock and the one on the field, as the last frame found them, if it had one.
    field_clocks: tuple[int | None, int] | None = None
    # What was read in the last frame, if it was a score screen with something to read.
    board_read: BoardRead | None = None
    # Whether no score was read since the last results came up. If one was, it has the
    # points of their kick or touchdown.
    _are_points_new: bool = False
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
    # Whether the stadium screen is being read, and the newest frame of it that came
    # meanwhile. One reader for each team on it, so that a still screen is read once.
    _reads_stadium: bool = False
    _skipped_stadium: Skipped | None = None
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
    def report_shows(self) -> bool:
        """Tell whether the last frame had a play report."""
        return self._report_shows

    @property
    def results_told(self) -> bool:
        """Tell whether the results of the last play told the down that shows."""
        return self._told is not None

    @property
    def is_tossed(self) -> bool:
        """Tell whether a coin toss was read and nothing has followed it yet."""
        return self._tossed

    @property
    def penalty_shows(self) -> bool:
        """Tell whether the last frame had the box of a penalty."""
        return self._penalty_shows

    @property
    def reads_penalty(self) -> bool:
        """Tell whether a penalty is being read right now."""
        return self._reads_penalty

    @property
    def known_penalty(self) -> Penalty | None:
        """Return what is known of the last penalty."""
        return self._known_penalty

    @property
    def report_up(self) -> bool:
        """Tell whether a play report is up, or was and the game has not gone on."""
        return self._report_shows or self._report_was_up

    def read(self, frame: Image, picture: Picture, at: float | None = None) -> bool:
        """Read one frame; return True if the score or a name changed.

        `at` is when it came, by time.monotonic(), if that was not right now.
        """
        now = self.game_time.now(at)
        self.field_clocks = None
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
        """Have the stadium screen read, if it is a new one; return True if a city
        changed already."""
        if self._reads_stadium:
            self._skipped_stadium = frame, picture
            return False
        away_city, away_nickname, home_city, home_nickname = cut_teams(frame, picture)
        away, home = (away_city, away_nickname), (home_city, home_nickname)
        records = cut_records(frame, picture)
        if self._read_records is None or self.week != self._records_week:
            self._records_week = self.week
            self._read_records = TextReader(partial(read_records, week=self.week))
        if (
            self._read_away.knows(*away)
            and self._read_home.knows(*home)
            and self._read_records.knows(*records)
        ):
            return False
        read_both = self._read_records

        def read() -> Stadium:
            return self._read_away(*away), self._read_home(*home), read_both(*records)

        names = self.away_name.name, self.home_name.name
        self._reads_stadium = True
        self.background.start(read, self._take_stadium)
        return (self.away_name.name, self.home_name.name) != names

    def _take_stadium(self, read: Stadium | None) -> None:
        """Take what was read, and read the newest frame that came meanwhile."""
        self._reads_stadium = False
        skipped, self._skipped_stadium = self._skipped_stadium, None
        if read is not None:
            self._settle_teams(*read)
        if skipped is not None:
            self._see_teams(*skipped)

    def _settle_teams(
        self,
        away: tuple[str, str],
        home: tuple[str, str],
        records: tuple[Record | None, Record | None],
    ) -> None:
        """Take both teams and their records. What is not clear takes nothing back."""
        away_record, home_record = records
        if any(away):
            self.away_nickname = away[1]
        if any(home):
            self.home_nickname = home[1]
        if away_record is not None:
            self.away_record = away_record
        if home_record is not None:
            self.home_record = home_record
        self.away_name.settle(away[0])
        self.home_name.settle(home[0])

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
        # What was left of the last play is over.
        self._keep_time(now)
        self.situation.start_after_toss(
            away_kicks(toss, self.away_name.name, self.home_name.name)
        )
        self._tossed = True
        self._announced, self._two_point = Play.KICKOFF, False
        self.clock.expect_kick()
        self.after_snap = self._report_shows = self._report_was_up = False
        self.flag, self._told, self._awaited = False, None, None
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
                self._awaited,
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
        if is_over:
            self._tossed = False
        if has_referee and is_quarter_over(frame, picture):
            # Our clock can be a little behind: a score screen that runs down goes away
            # at 0:01, and a play is counted by ourselves.
            self.situation.end_quarter()
            self.clock.start_over(now)
        if self.flag and self.clock.has_missed_scoreboard(now):
            # The teams line up already. The down after the penalty is not known.
            self.flag = False
            self.situation.forget_down()
        is_kicked = not is_over and kick_due and not self.clock.kick_due
        if is_kicked:
            self._is_kicked = True
        if snapped or is_kicked:
            # The kick counts as the snap too.
            self.after_snap = True
            self.plays += 1
            # The score screen in between can have been missed.
            self._report_was_up = self.flag = False
            self._told = self._awaited = self._last_results = None
            self.clock_stopped_early = False

    def _read_penalty(self, frame: Image, picture: Picture) -> None:
        """Have the penalty that is up read, look by look, until all of it is known."""
        if self._penalty is None or not self._penalty_shows:
            self._penalty, self._known_penalty = PenaltyReader(), None
            self._reads_penalty, self._skipped_penalty = False, None
        if self._reads_penalty:
            self._skipped_penalty = frame, picture
            return
        # The box itself does not tell how wide the picture is, but the results of the
        # plays before did.
        penalty, picture = self._penalty, replace(picture, stretch=self._stretch)
        box = penalty.look(frame, picture)
        if box is None:
            return
        self._reads_penalty = True
        self.background.start(
            partial(penalty.read, box, *self._find_cities()),
            partial(self._take_penalty, penalty),
        )

    def _take_penalty(self, penalty: PenaltyReader, known: Penalty | None) -> None:
        """Take what is known of a penalty, if it is still the last one."""
        if penalty is not self._penalty:
            return
        self._known_penalty = known or self._known_penalty
        self._reads_penalty = False
        skipped, self._skipped_penalty = self._skipped_penalty, None
        if skipped is not None and self._penalty_shows:
            self._read_penalty(*skipped)

    def _find_cities(self) -> tuple[str, str]:
        """Return the cities of both teams as they show, empty if one is not known."""
        away, _ = _show_team(self.away_name.name, "")
        home, _ = _show_team(self.home_name.name, "")
        return away or "", home or ""

    def _read_results(self, frame: Image, picture: Picture) -> None:
        """Have the results of a play read, until they told something.

        Before a score is known they may be of a game that was just quit.
        """
        if self.score.score is None or self._results_told:
            return
        if self._results is None:
            self._results = self._awaited = self._last_results = ResultsReader()
            self.results_read = False
            self._reads_results, self._skipped_results = False, None
            self._are_points_new = True
        if self._reads_results:
            self._skipped_results = frame, picture
            return
        results = self._results
        text = results.look(frame, picture)
        self._stretch = results.stretch or self._stretch
        if text is None:
            return
        self._reads_results = True
        self.background.start(
            partial(results.read, text), partial(self._take_results, results)
        )

    def _take_results(self, results: ResultsReader, said: Told | None) -> None:
        """Take in what the results of a play say, if it still counts."""
        is_up = results is self._results
        self.results_read = self.results_read or said is not None
        if results is self._last_results and results.clock_stopped_early:
            self.clock_stopped_early = True
        if said is not None and results is self._awaited:
            match said:
                case Kick():
                    is_told = self._take_kick(said)
                case Touchdown():
                    is_told = self._take_touchdown(said)
                case NewDown():
                    is_told = self._take_new_down(said)
            if is_told:
                self._awaited = None
                self._results_told = is_up
        if is_up:
            self._reads_results = False
            skipped, self._skipped_results = self._skipped_results, None
            if skipped is not None:
                self._read_results(*skipped)

    def _take_new_down(self, said: NewDown) -> bool:
        """Show the new down; return False if it is not clear who has the ball."""
        away_has_ball = None  # it stays where it is
        if said.city:
            away_has_ball = is_away(said.city, *self._find_cities())
            if away_has_ball is None:
                return False
        self.situation.see_results(said.down, said.to_go, away_has_ball)
        known = self._find_known_down()
        if self.on_scoreboard:
            # Its own down was not clear so far.
            self._known_before_board = known
        else:
            self._told = known
        self._announced, self._two_point, self.flag = Play.NORMAL, False, False
        return True

    def _take_kick(self, said: Kick) -> bool:
        """Give the points of a good kick, after which the same team kicks off; return
        False if it is not clear whose it was."""
        away_kicked = is_away(said.city, *self._find_cities())
        if self.score.score is None or away_kicked is None:
            return False
        if self._announced is Play.KICKOFF or not self._are_points_new:
            return True  # the score has it already, as if the video was wound back
        is_try = said.points == EXTRA_POINT
        # Without the scoreboard of the try, and the results of the touchdown, its
        # points are missing too.
        has_all = (self._announced is Play.EXTRA_POINT) is is_try
        self._take_points(said.points if has_all else 0, away_kicked, Play.KICKOFF)
        return True

    def _take_touchdown(self, said: Touchdown) -> bool:
        """Give the points of a touchdown, after which the same team has a try; return
        False if it is not clear whose it was."""
        away_scored = is_away(said.city, *self._find_cities())
        if self.score.score is None or away_scored is None:
            return False
        if self._announced is not Play.EXTRA_POINT and self._are_points_new:
            self._take_points(TOUCHDOWN_POINTS, away_scored, Play.EXTRA_POINT)
        return True

    def _take_points(self, points: int, for_away: bool, then: Play) -> None:
        """Give a team its points, and expect the kick that it has next."""
        score = self.score.score
        if score is not None:
            away, home = (points, 0) if for_away else (0, points)
            self.score.update(Score(score.away + away, score.home + home))
        self.situation.forget_down()
        self.situation.away_has_ball = for_away
        self._announced, self._two_point, self.flag = then, False, False
        self._keep_time(self.game_time.now())
        self.clock.expect_kick(then)

    def _find_known_down(self) -> Situation:
        """Return the down that shows, and who has the ball."""
        return Situation(
            down=self.situation.down,
            to_go=self.situation.to_go,
            away_has_ball=self.situation.away_has_ball,
        )

    def _close_results(self) -> None:
        """Take note that no results are up: the next ones are of another play."""
        self._results, self._results_told = None, False

    def _see_field_clocks(
        self, seconds_left: int | None, frame: Image, picture: Picture, now: float
    ) -> None:
        """Let the clocks on the field set ours, and tell the speed.

        `seconds_left` is what the game clock says, None if it cannot be read. They
        never tell the kick.
        """
        if self.game_time.is_held:
            # They can go on in a pause that is over unnoticed. Our time stands still
            # then, so their seconds would seem to take none.
            self.clock.forget_field_clocks()
        if seconds_left is None:
            self.clock.miss_field_clocks()
            return
        self.field_clocks = self._time_left(now), seconds_left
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
            self.plays -= 1
            self._report_was_up = snap.report_was_up
            self.flag, self._told = snap.flag, snap.told
            self._awaited = snap.awaited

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
            return False
        if is_new:
            self._last_strip = strip
            self._aligned = scoreboard.align(strip, picture)
        aligned, self.board_read = self._aligned, None
        # The plays around a strip can come and go while the strip stays the same.
        if aligned is None and not is_unrendered_scoreboard(frame, picture):
            self.play_calling = False
            return False
        # The game may draw it again, with a black frame in between.
        if not self.on_scoreboard:
            self._board = None
            self._known_before_board, self._told = self._told, None
            is_played = self.after_snap or self._report_was_up or self.flag
            if self._known_before_board is None and not is_played:
                # As after a time-out: the scoreboard only comes once more.
                self._known_before_board = self._find_known_down()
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
        details = read_details(frame, aligned, strip)
        seen = replace(read_situation(strip), details=details)
        self.board_read = BoardRead(read, seen, has_down(strip))
        if read is None:
            # What is clear on it counts, as the field can come next. The score and all
            # the rest stay. The buttons can be clear too.
            if self._board is None:
                self._keep_time(now)
                self.situation.update_clear(seen)
                if seen.down is not None:
                    self.flag = False
                play_left = read_board_play_clock(strip)
                # Before a try it shows one too, and the game has none then.
                if play_left is not None and self.board_read.has_down:
                    self.clock.see_scoreboard(
                        Play.NORMAL,
                        seen.seconds_left,
                        play_left,
                        now,
                        quarter=self.situation.quarter,
                    )
            self._see_buttons(frame)
            return False
        self.after_snap = self.flag = self._are_points_new = False
        changed = self.score.update(read)
        away, home = scoreboard.cut_names(frame, aligned)
        changed |= self.away_name.update(away)
        changed |= self.home_name.update(home)
        if self._board is None:
            # The buttons of this score screen tell it anew.
            self._two_point = False
        self._board = seen.filled_from(self._board)
        is_down = self.board_read.has_down
        if not is_down or self._board.down is not None:
            # What the results say comes too late now.
            self._awaited = None
        if is_down:
            # It can be there but not clear, as often on the first frame.
            self._board = self._board.filled_from(self._known_before_board)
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
            self.situation.quarter or None,  # there is none before the 1st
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
            penalty=self._known_penalty if self.flag else None,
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
