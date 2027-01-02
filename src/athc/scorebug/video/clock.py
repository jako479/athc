"""Run the game clock and the play clock between two score screens.

The score screen tells both clocks. From there to the next one the scorebug counts by
itself: before the snap by the time that passes, during the play while the picture
moves. The clocks on the field, while they show, set both clocks too. Only they tell how
long one of the game's seconds takes, as that depends on the speed of the video.
"""

from collections import deque
from dataclasses import dataclass, replace
from statistics import median

from athc.scorebug.display import FULL_PLAY_CLOCK, Play

# How long one second of the clocks takes at the game's own speed: on the field, and
# on the score screen, where they go slower.
FIELD_SECOND = 0.7
BOARD_SECOND = 0.833
# While a computer coach waits to call its play, the score screen's clocks run down,
# seven times as fast. How fast differs from PC to PC, so it tells nothing of the speed.
RUNDOWN_SECOND = 0.119
# A score screen closes in a rundown if its last second took less than this part of a
# normal one. The clocks race on for a moment after its last picture. So one more tick
# came if the last one was longer ago than the first of these, in rundown seconds. After
# the second one the rundown was over before.
RUNDOWN_BELOW = 0.5
MISSED_TICK_AFTER, RUNDOWN_OVER_AFTER = 0.7, 2
# The first second on the field after any score screen is shorter than the ones that
# follow.
FIRST_SECOND = 0.5
# One whole second of the clocks on the field tells the speed, from tick to tick. As
# long as they agree, the last few count together, as a single one is off by a frame.
# One that is off by more than this share says that the speed is another one now, and it
# starts over. On the clips a frame makes 5 to 9 % for a single second, and two of them
# are up to 11 % apart. The step from 1 to 1.25 is 20 %.
TICKS_KEPT = 5
CLEARLY = 0.15
# A second that takes longer than this was interrupted, for instance by a pause.
LONGEST_TICK = 5.0
# The most seconds of a gap between two frames that count as play.
LONGEST_STEP = 0.5
# In the game's two-minute time a kickoff's clock starts with the catch, not with the
# kick. The catch is not looked for: it is taken to come this many game seconds later.
TWO_MINUTE_DELAY = 5
# A score screen that was up no longer than this never had a running clock. In seconds
# at the game's own speed: a faster video makes it shorter, a slower one longer.
INSTANT = 0.35
# A game clock runs if it went down this many of its seconds ago or less. One that
# ticked and then stopped, as at a timeout called on the score screen, stands still.
STILL_TICKING = 1.5
# During a play most networks show the number at the snap, and the full play clock from
# about this long after it. In seconds at the game's own speed.
FULL_AFTER = 1.0
# When both teams have called, the game runs this many seconds off both clocks, less
# what the play clock dropped since the offense called, and none if it dropped by more.
# It never takes the play clock below LOWEST_AFTER_CALL.
CALL_SECONDS = 6
LOWEST_AFTER_CALL = 12
# What the play clock starts at on the field where no score screen was read. That one
# was mostly gone at once, so it lost all the seconds of the call.
UNREAD_PLAY_CLOCK = FULL_PLAY_CLOCK - CALL_SECONDS
# At the snap the game clock loses a few seconds at once, also a stopped one. No picture
# shows how many, so ours takes this many, but never more than the play clock then has
# above LOWEST_AT_SNAP.
SNAP_SECONDS = 2
LOWEST_AT_SNAP = 3
# In these quarters the seconds of the call never take a running game clock below 2:12
# either, just before the two-minute warning.
WARNING_QUARTERS = (2, 4)
LOWEST_BEFORE_WARNING = 132
# A score screen that is up for a frame or two can be skipped by the browser. Once the
# field has been up for longer than this after a play, none is coming any more. Between
# the referee and the report it shows for 0.07 at most. In seconds at the game's own
# speed.
MISSED_AFTER = 0.35
# Whole seconds added up as fractions can come out a hair short of the whole, and a
# second that is just over must count.
A_HAIR = 1e-9


def _whole(seconds: float) -> int:
    """Return the whole seconds in a count, a hair short of one included."""
    return int(seconds + A_HAIR)


def _seconds_at_snap(play_left: int | None) -> int:
    """Return what the snap takes off the game clock, by the play clock then."""
    if play_left is None:
        return SNAP_SECONDS
    return min(SNAP_SECONDS, max(play_left - LOWEST_AT_SNAP, 0))


class _Ticker:
    """Times how long a clock takes from one second to the next."""

    def __init__(self) -> None:
        self.ticked_at: float | None = None
        self.shown: int | None = None
        # When the number that shows came up, and whether a tick brought it.
        self.since = 0.0
        self._is_timed = False
        # How long the last second took; None if it is not known when it began.
        self.last_second: float | None = None

    def see(self, shown: int, now: float) -> float | None:
        """Take in the clock; return how long a second took if one just ended."""
        took = None
        if self.shown is None or shown > self.shown:
            # It came up, or was set again.
            self.start_timing()
        elif shown < self.shown:
            if self._is_timed:
                # Numbers in between can go unread.
                self.last_second = (now - self.since) / (self.shown - shown)
            self._is_timed = True
        if self.shown is not None and shown == self.shown - 1:
            if self.ticked_at is not None and now - self.ticked_at <= LONGEST_TICK:
                took = now - self.ticked_at
            self.ticked_at = now
        elif shown != self.shown:
            self.ticked_at = None
        if shown != self.shown:
            self.since = now
        self.shown = shown
        return took

    def start_timing(self) -> None:
        """Forget the ticks so far: the next one starts the timing."""
        self._is_timed, self.last_second = False, None


class _FieldClock:
    """One of the two clocks on the field: when the second that it shows began."""

    def __init__(self) -> None:
        self._ticker = _Ticker()
        # None if it is not known, and whether it began with a tick.
        self._began: float | None = None
        self.has_ticked = False
        # When it was read, for as long as every frame shows it.
        self.read_at: float | None = None

    def see(self, shown: int, now: float, first: float | None) -> float | None:
        """Take in the clock; return how long a second took if one just ended.

        `first` is when the field's first second began, while that one can still show.
        """
        before = self._ticker.shown
        took = self._ticker.see(shown, now)
        if self.read_at is None and shown != before:
            # It ticked while nobody read it, so when is not known.
            took = self._ticker.ticked_at = None
        if self.read_at is None or before is None:
            self._began, self.has_ticked = first, False
        elif shown != before:
            self.has_ticked = shown == before - 1
            self._began = now if self.has_ticked else None
        self.read_at = now
        return took

    def let_go(self, pace: float) -> tuple[float, float] | None:
        """Take note that a frame does not show it, or that it is not read now.

        Return when it was last read and when its second began, as far as is known. None
        if it was let go before.
        """
        read_at, began, self.read_at = self.read_at, self._began, None
        if read_at is None:
            return None
        # One whose number came up long ago stands still.
        if began is None or read_at - began > STILL_TICKING * pace + A_HAIR:
            began = read_at
        return read_at, began


@dataclass(frozen=True)
class _PlayClock:
    """Our play clock: its number, and since when it runs; None if it stands still."""

    left: int
    since: float | None = None
    # Whether the clock on the field told it.
    is_from_field: bool = False

    def at(self, now: float, pace: float) -> int:
        """Return the number it is down to."""
        if self.since is None:
            return self.left
        return max(self.left - _whole((now - self.since) / pace), 0)

    def next_change(self, now: float, pace: float) -> float | None:
        """Return when it shows its next number; None if it stands still or is at 0."""
        if self.since is None or not self.at(now, pace):
            return None
        return self.since + (_whole((now - self.since) / pace) + 1) * pace


class RunningClock:
    """Counts the game clock and the play clock on from the last score screen."""

    def __init__(self) -> None:
        # Beside the game's own window a second always takes the same.
        self.measures = True
        # How long each of the last seconds took on the field's clocks.
        self._ticks: deque[float] = deque(maxlen=TICKS_KEPT)
        self._board_game, self._board_play = _Ticker(), _Ticker()
        self._field_game, self._field_play = _FieldClock(), _FieldClock()
        self._play = Play.NORMAL
        # Whether a kick is expected. A kickoff's clock waits for the kick, and a try
        # comes before the kickoff that follows it.
        self._kick_due = False
        # The score screen that is up, or was last: since when, when its game clock
        # last went down, and whether anything was read on it.
        self._opened_at = 0.0
        self._ticked_at: float | None = None
        self._was_read = False
        # The quarter on it; None if not known.
        self._quarter: int | None = None
        # Whether the offense has picked its play on it, and the play clock's number
        # then, or the first one read after that.
        self._has_picked = False
        self._picked_at: int | None = None
        # Whether the snap is waited for, and whether the game clock runs meanwhile.
        self._is_waiting = False
        self._is_running = False
        # Whether a play is under way and its time counts.
        self._is_counting = False
        # The seconds of video counted since the last score screen, up to when, and
        # the game seconds taken off at once when it went away.
        self._played = 0.0
        self._counted_to = 0.0
        self._taken_off = 0
        # Until when the picture of a play counts as moving if no frame follows.
        self._moves_until = float("-inf")
        # The most game seconds a running clock runs on before the snap. A paused
        # video looks just like a field where all stand still, and the play clock
        # sets a limit to that: the wait is over when it runs out.
        self._wait = 0
        self._play_clock: _PlayClock | None = None
        # During a play: the number the play clock stopped at, and when.
        self._stopped: tuple[int, float] | None = None
        # Since when the field has been up without a break; None while it is not.
        self._field_since: float | None = None
        # When the field came up after the last score screen, or after a play whose
        # score screen was missed.
        self._came_up: float | None = None

    @property
    def pace(self) -> float:
        """How long a second of the clocks takes on the field of this video."""
        if not self.measures or not self._ticks:
            return FIELD_SECOND
        return median(self._ticks)

    @property
    def stretch(self) -> float:
        """How many times longer than at the game's own speed everything takes."""
        return self.pace / FIELD_SECOND

    @property
    def _head_start(self) -> float:
        """How long before the field came up its first second seems to have begun."""
        return (FIELD_SECOND - FIRST_SECOND) * self.stretch

    def _learn(self, took: float | None) -> None:
        """Take in how long a second took on one of the field's clocks."""
        if took is None or not self.measures:
            return
        if abs(took - self.pace) > CLEARLY * self.pace + A_HAIR:
            self._ticks.clear()
        self._ticks.append(took)

    def gone(self, now: float) -> int:
        """Return the game seconds that are gone since the clock was last read."""
        played = self._played
        if self._is_waiting and self._is_running:
            played = self._waited(now)
        else:
            played += self._ahead(now)
        return max(self._taken_off + _whole(played / self.pace), 0)

    def _waited(self, now: float) -> float:
        """Return how long a running game clock has run on before the snap."""
        return min(self._played + now - self._counted_to, self._wait * self.pace)

    def _ahead(self, now: float) -> float:
        """Return the play's time since the last frame, as far as the picture counts as
        moving."""
        if not self._is_counting:
            return 0.0
        return min(max(min(now, self._moves_until) - self._counted_to, 0), LONGEST_STEP)

    def next_change(self, now: float, game_left: int | None) -> float | None:
        """Return when one of our clocks shows its next number if no other frame comes;
        None if none of them does.

        `game_left` is what the game clock was at when it was last read, from which
        `gone` counts.
        """
        changes = (
            self._next_game_second(now, game_left),
            self._next_play_second(now),
            self._full_at(now),
        )
        return min((each for each in changes if each is not None), default=None)

    def _next_game_second(self, now: float, game_left: int | None) -> float | None:
        """Return when the game clock shows its next number."""
        gone = self.gone(now)
        if game_left is None or gone >= game_left:
            return None
        # As long as it takes until this many whole seconds were counted.
        seconds = gone + 1 - self._taken_off
        due = self._counted_to + seconds * self.pace - self._played
        if self._is_waiting and self._is_running:
            return due if seconds <= self._wait else None
        if not self._is_counting:
            return None
        end = min(self._moves_until, self._counted_to + LONGEST_STEP)
        return due if due <= end + A_HAIR else None

    def _next_play_second(self, now: float) -> float | None:
        """Return when the play clock shows its next number."""
        clock = self._start_if_missed(now)
        if clock is None:
            return None
        if clock.since is not None or self._field_since is None:
            return clock.next_change(now, self.pace)
        # It stands still, and starts once no score screen can come any more: only
        # after the limit, and not right at it.
        starts_at = self._missed_from(self._field_since) + A_HAIR
        started = self._start_if_missed(starts_at)
        if started is None or started.at(starts_at, self.pace) != clock.left:
            return starts_at
        return started.next_change(starts_at, self.pace)

    def _full_at(self, now: float) -> float | None:
        """Return when the play clock that shows during a play becomes the full one."""
        if self._stopped is None or self._play_clock is not None:
            return None
        if self.play_clock_in_play(now) == FULL_PLAY_CLOCK:
            return None
        return self._stopped[1] + FULL_AFTER * self.stretch

    def play_clock(self, now: float) -> int | None:
        """Return the play clock, or None while there is none: during a play, before a
        kick, and before anything was seen."""
        clock = self._start_if_missed(now)
        return None if clock is None else clock.at(now, self.pace)

    def play_clock_in_play(self, now: float) -> int | None:
        """Return what most networks show for the play clock during a play: the number
        it stopped at, and soon the full one. None if no play with one is under way."""
        if self._stopped is None or self._play_clock is not None:
            return None
        left, since = self._stopped
        is_full = now - since >= FULL_AFTER * self.stretch - A_HAIR
        return FULL_PLAY_CLOCK if is_full else left

    def _start_if_missed(self, now: float) -> _PlayClock | None:
        """Return the play clock, running if a score screen was missed by now.

        It stands still from the end of a play to the score screen. Once the field has
        been up for a while, none is coming, and it runs from when the field came up.
        """
        clock, since = self._play_clock, self._field_since
        if clock is None or clock.since is not None or since is None:
            return clock
        if now <= self._missed_from(since):
            return clock
        return _PlayClock(UNREAD_PLAY_CLOCK, since - self._head_start)

    def _missed_from(self, since: float) -> float:
        """Return after which moment a score screen counts as missed, with the field up
        since this one."""
        return since + MISSED_AFTER * self.stretch + A_HAIR

    def has_missed_scoreboard(self, now: float) -> bool:
        """Tell whether the field has been up for so long that no score screen comes any
        more before the next play."""
        return self._field_since is not None and now > self._missed_from(
            self._field_since
        )

    def open_scoreboard(self, now: float) -> None:
        """Take note that a score screen came up."""
        # What was counted since the last frame stays, and nothing more comes to it.
        ahead = self._ahead(now)
        self._played += ahead
        self._counted_to += ahead
        self._moves_until = float("-inf")
        # Until something is read, the play clock stands still at what it showed.
        left = self.play_clock(now)
        if left is None and self._is_counting:
            left = FULL_PLAY_CLOCK
        self._stop_play_clock(left)
        self._field_since = None
        self._opened_at, self._ticked_at, self._was_read = now, None, False
        self._board_game, self._board_play = _Ticker(), _Ticker()
        self.unpick_play()
        self._came_up = None
        self._field_game, self._field_play = _FieldClock(), _FieldClock()

    def _stop_play_clock(self, left: int | None) -> None:
        """Let the play clock stand still at this number, unless a kick is due.

        The game has no play clock then, though a try's score screen shows one.
        """
        self._stopped = None
        if left is None or self._kick_due:
            self._play_clock = None
        else:
            self._play_clock = _PlayClock(left)

    def pick_play(self) -> None:
        """Take note that the offense has picked its play on the score screen."""
        self._has_picked, self._picked_at = True, self._board_play.shown

    def unpick_play(self) -> None:
        """Take note that the offense has not picked a play, or picks once more."""
        self._has_picked, self._picked_at = False, None

    def see_scoreboard(
        self,
        play: Play,
        game_left: int | None,
        play_left: int | None,
        now: float,
        *,
        quarter: int | None = None,
    ) -> None:
        """Take in a score screen that was read, with what its clocks say.

        The count starts over from it: what was counted so far is to be kept before.
        """
        self._play, self._quarter = play, quarter
        # A kickoff follows a try, often with no score screen of its own.
        self._kick_due = play is not Play.NORMAL
        self._stand_still()
        self._was_read = True
        if game_left is not None:
            before = self._board_game.shown
            self._board_game.see(game_left, now)
            if before is not None and game_left < before:
                self._ticked_at = now
        if play_left is not None:
            self._board_play.see(play_left, now)
            if self._has_picked and self._picked_at is None:
                self._picked_at = play_left
        self._stop_play_clock(self._board_number)

    @property
    def _board_number(self) -> int:
        """The play clock's last number on the score screen.

        Its box is still empty on the first frame.
        """
        shown = self._board_play.shown
        return FULL_PLAY_CLOCK if shown is None else shown

    def _stand_still(self) -> None:
        self._is_waiting = self._is_counting = False
        self._played, self._taken_off = 0.0, 0
        self._play_clock = self._stopped = None

    def time_scoreboard_anew(self) -> None:
        """Time nothing from what the score screen's clocks did so far."""
        self._board_game.start_timing()

    def start_over(self, now: float) -> None:
        """Count from here: what was counted so far has been kept by the caller."""
        self._played, self._counted_to, self._taken_off = 0.0, now, 0

    def expect_kick(self, play: Play = Play.KICKOFF) -> None:
        """Take note of the coin toss or a good kick, which a kickoff follows, or of a
        touchdown, which a try follows."""
        self._play, self._kick_due = play, True
        self._stand_still()

    def leave_scoreboard(self, now: float) -> None:
        """Go from the score screen to the field, where the snap is waited for.

        One on which nothing was read starts the play clock, and takes nothing off the
        game clock.
        """
        self._came_up, began = now, now - self._head_start
        if not self._was_read:
            running = _PlayClock(UNREAD_PLAY_CLOCK, began)
            self._play_clock = None if self._kick_due else running
            if self._is_waiting and self._is_running:
                # The game clock ran on, and its second on the field starts anew too.
                whole = _whole(self._waited(now) / self.pace)
                self._played = whole * self.pace + self._head_start
                self._counted_to = now
            return
        latest = STILL_TICKING * BOARD_SECOND * self.stretch + A_HAIR
        is_ticking = self._ticked_at is not None and now - self._ticked_at <= latest
        was_quick = now - self._opened_at <= INSTANT * self.stretch + A_HAIR
        self._is_running = is_ticking and not self._kick_due and not was_quick
        self._was_read = False
        off = self._wait = 0
        missed = self._missed_ticks(now) if self._is_running else 0
        if not self._kick_due:
            number = max(self._board_number - missed, 0)
            left = min(number, FULL_PLAY_CLOCK)
            off = self._seconds_off(number, left, missed)
            self._wait = left - off
            self._play_clock = _PlayClock(left - off, began)
        self._played, self._counted_to, self._taken_off = 0.0, now, 0
        if self._is_running:
            self._played, self._taken_off = self._head_start, missed + off
        self._is_waiting, self._is_counting = True, False

    def _missed_ticks(self, now: float) -> int:
        """Return how many ticks of a rundown came after the last number was read."""
        took = self._board_game.last_second
        normal = BOARD_SECOND * self.stretch
        if took is None or took + A_HAIR >= RUNDOWN_BELOW * normal:
            return 0
        ago = (now - self._board_game.since) / (RUNDOWN_SECOND * self.stretch)
        return int(MISSED_TICK_AFTER + A_HAIR < ago <= RUNDOWN_OVER_AFTER + A_HAIR)

    def _seconds_off(self, number: int, left: int, missed: int) -> int:
        """Return the seconds the game takes off a play clock when both have called.

        `number` is what the play clock was at, `left` the same cut to a full one, and
        `missed` the ticks after the last number that was read.
        """
        # A pick that was not seen came right before the score screen went away.
        picked_at = self._picked_at if self._has_picked else None
        dropped = (number if picked_at is None else picked_at) - left
        off = CALL_SECONDS - dropped if 0 <= dropped < CALL_SECONDS else 0
        game_left = self._board_game.shown
        if (
            self._is_running
            and self._quarter in WARNING_QUARTERS
            and game_left is not None
        ):
            off = min(off, max(game_left - missed - LOWEST_BEFORE_WARNING, 0))
        return min(off, max(left - LOWEST_AFTER_CALL, 0))

    @property
    def is_running(self) -> bool:
        """Tell whether the game clock runs while the snap is waited for."""
        return self._is_running

    @property
    def play(self) -> Play:
        """Return the play that is due: a kickoff once a try is over."""
        return self._play

    @property
    def kick_due(self) -> bool:
        """Tell whether a kick is expected and has not been seen yet."""
        return self._kick_due

    @property
    def watches_for_kick(self) -> bool:
        """Tell whether the next movement of the camera is the kick."""
        return self._kick_due and self._play is Play.KICKOFF

    def see_field(
        self,
        now: float,
        *,
        is_moving: bool,
        is_over: bool,
        snapped: bool = False,
        kicked: bool = False,
        two_minute_time: bool = False,
        on_field: bool = True,
        moves_until: float | None = None,
    ) -> None:
        """Take in a frame that is no score screen: the field, or what ends a play.

        `on_field` tells the field from the referee, a black frame and other screens.
        `snapped` says that the ball is snapped in this frame. `kicked` says that the
        camera moved in it, which starts a kickoff's clock; in the game's two-minute
        time it starts a little later. `moves_until` is until when the picture counts
        as moving if no frame follows: a play counts on by itself that long.
        """
        if self._field_game.read_at != now:
            self._let_go_of_game_clock()
        if self._field_play.read_at != now:
            self._let_go_of_play_clock()
        clock = self._play_clock = self._start_if_missed(now)
        if is_over or not on_field:
            self._field_since = None
        elif self._field_since is None:
            self._field_since = now
        if self._is_waiting and self._is_running:
            # All may be set and the picture stand still: the clock runs anyway.
            self._played = self._waited(now)
        elif self._is_counting:
            # Never less than what showed already, also when the picture stands still.
            self._played += (
                min(now - self._counted_to, LONGEST_STEP)
                if is_moving
                else self._ahead(now)
            )
        self._counted_to = now
        self._moves_until = float("-inf") if moves_until is None else moves_until
        if snapped:
            self._is_waiting = self._is_running = False
            if self._kick_due:
                self._stopped = None
            else:
                left = None if clock is None else clock.at(now, self.pace)
                self._taken_off += _seconds_at_snap(left)
                if left is not None:
                    self._stopped = left, now
            self._play_clock = None
            # The clock does not run during a try, nor before a kickoff's kick.
            self._is_counting = not self._kick_due
        if self.watches_for_kick and kicked:
            # No timer stands in for a kick that is not seen: then nothing is counted.
            self._kick_due = False
            self._is_waiting = False
            self._play_clock = self._stopped = None
            self._is_counting = True
            if two_minute_time:
                self._played = -TWO_MINUTE_DELAY * self.pace
        if is_over:
            # With neither of these, nothing was seen yet.
            is_known = self._is_counting or self._play_clock is not None
            self._stop_play_clock(FULL_PLAY_CLOCK if is_known else None)
            # A score screen that ends like this was not left for the field.
            self._was_read = False
            # Until the next snap.
            self._is_waiting = self._is_running = self._is_counting = False
            self._came_up = None
            if self._kick_due:
                # A try is over, so its kickoff is the play that is due.
                self._play = Play.KICKOFF

    def see_field_clocks(
        self, game_left: int, play_left: int | None, now: float
    ) -> None:
        """Let the clocks on the field set ours, and time their ticks.

        The game clock that was read is to be kept by the caller: here the count starts
        over from it. For as long as they are read, ours says what they say. Then the
        second under way goes on.
        """
        first = self._first_second(now)
        self._learn(self._field_game.see(game_left, now, first))
        self._played, self._counted_to = 0.0, now
        self._taken_off = 0
        if play_left is None:
            return
        self._learn(self._field_play.see(play_left, now, first))
        self._play_clock = _PlayClock(play_left, now, is_from_field=True)
        self._wait = play_left

    def _first_second(self, now: float) -> float | None:
        """Return when the first second on the field began, while it is under way."""
        clock = self._play_clock
        if self._came_up is None and clock is not None and clock.since is None:
            # The play is over, and no score screen came.
            self._came_up = now if self._field_since is None else self._field_since
        if self._came_up is None:
            return None
        is_under_way = now - self._came_up < FIRST_SECOND * self.stretch - A_HAIR
        return self._came_up - self._head_start if is_under_way else None

    def _let_go_of_game_clock(self) -> None:
        """Count on by ourselves from what the game clock on the field said last."""
        seen = self._field_game.let_go(self.pace)
        if seen is None:
            return
        # One that stands still starts at the snap, with a whole second.
        if self._is_running or self._field_game.has_ticked:
            self._played += seen[0] - seen[1]

    def _let_go_of_play_clock(self) -> None:
        """Count on by ourselves from what the play clock on the field said last."""
        seen, clock = self._field_play.let_go(self.pace), self._play_clock
        if seen is not None and clock is not None and clock.is_from_field:
            self._play_clock = replace(clock, since=seen[1])

    def forget_field_clocks(self) -> None:
        """Time no tick from what the clocks on the field showed so far.

        They may go unread for a while, and that would look like one long second.
        """
        self._let_go_of_game_clock()
        self._let_go_of_play_clock()
        self._field_game, self._field_play = _FieldClock(), _FieldClock()

    def miss_field_clocks(self) -> None:
        """Take note that the clocks on the field are used, but do not show.

        During a play there is no play clock. A video that is wound back shows one once
        more, and then only this ends it: the snap is told a single time. One that a
        score screen started stays, as after a play whose end was not seen.
        """
        clock = self._play_clock
        if self._is_counting and clock is not None and clock.is_from_field:
            if clock.since is not None:
                self._stopped = clock.left, clock.since
            self._play_clock = None

    @property
    def is_counting(self) -> bool:
        """Tell whether a play is running."""
        return self._is_counting
