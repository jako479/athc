"""The clock that counts by itself between two score screens."""

import pytest

from athc.scorebug.display import FULL_PLAY_CLOCK, OVERTIME, Play
from athc.scorebug.video.clock import (
    BOARD_SECOND,
    CALL_SECONDS,
    CLEARLY,
    FIELD_SECOND,
    FIRST_SECOND,
    FULL_AFTER,
    INSTANT,
    LONGEST_STEP,
    LONGEST_TICK,
    LOWEST_AFTER_CALL,
    LOWEST_AT_SNAP,
    LOWEST_BEFORE_WARNING,
    MISSED_AFTER,
    RUNDOWN_SECOND,
    SNAP_SECONDS,
    STILL_TICKING,
    TICKS_KEPT,
    TWO_MINUTE_DELAY,
    RunningClock,
)

FRAME = 1 / 32  # a power of two adds up exactly


class Video:
    """Feeds a clock what a video would show."""

    def __init__(self) -> None:
        self.clock = RunningClock()
        self.now = 0.0
        self.play = Play.NORMAL
        self.game_left: int | None = 600
        self.play_left: int | None = 40
        self.quarter = 1

    def open(self, play=Play.NORMAL, game_left=600, play_left=40) -> None:
        """Bring a score screen up and read it."""
        self.play, self.game_left, self.play_left = play, game_left, play_left
        self.clock.open_scoreboard(self.now)
        self.read()

    def read(self) -> None:
        self.clock.see_scoreboard(
            self.play, self.game_left, self.play_left, self.now, quarter=self.quarter
        )

    def tick(self, at: float, *, game=True, play_clock=True) -> None:
        """Let the score screen's clocks go down by one at this time."""
        self.now = at
        if game and self.game_left is not None:
            self.game_left -= 1
        if play_clock and self.play_left is not None:
            self.play_left -= 1
        self.read()

    def ticks(self, times: int, every: float, **which: bool) -> None:
        for _ in range(times):
            self.tick(self.now + every, **which)

    def leave(self, at: float | None = None) -> None:
        """Go to the field."""
        self.now = self.now if at is None else at
        self.clock.leave_scoreboard(self.now)

    def miss(self, seconds: float = 2.0) -> None:
        """Show a score screen for this long on which nothing can be read."""
        self.clock.open_scoreboard(self.now)
        self.leave(self.now + seconds)

    def field(
        self,
        seconds: float,
        *,
        is_moving=True,
        is_over=False,
        on_field=True,
    ) -> int:
        """Show the field for this long; return the seconds counted."""
        for _ in range(round(seconds / FRAME)):
            self.now += FRAME
            self.clock.see_field(
                self.now,
                is_moving=is_moving,
                is_over=is_over,
                on_field=on_field,
            )
        return self.clock.gone(self.now)

    def snap(self) -> None:
        self.now += FRAME
        self.clock.see_field(self.now, is_moving=True, is_over=False, snapped=True)

    def kick(self, *, two_minute_time=False) -> None:
        """Show the frame in which the camera first moves."""
        self.now += FRAME
        self.clock.see_field(
            self.now,
            is_moving=True,
            is_over=False,
            kicked=True,
            two_minute_time=two_minute_time,
        )

    @property
    def gone(self) -> int:
        return self.clock.gone(self.now)

    @property
    def play_clock(self) -> int | None:
        return self.clock.play_clock(self.now)

    @property
    def in_play(self) -> int | None:
        return self.clock.play_clock_in_play(self.now)


@pytest.fixture
def video():
    return Video()


def running(video, play_left: int | None = LOWEST_AFTER_CALL) -> None:
    """Leave a score screen whose game clock ticks, with nothing to take off."""
    video.open(play_left=play_left)
    video.ticks(3, BOARD_SECOND, play_clock=False)
    video.leave()


def stopped(video, play_left: int | None = LOWEST_AFTER_CALL) -> None:
    """Leave a score screen whose game clock stands still."""
    video.open(play_left=play_left)
    video.leave(video.now + 2)


# The pace.


def race(video, ticks: int = 9, every: float = RUNDOWN_SECOND) -> None:
    """Show a score screen whose clocks race, until the field is back."""
    video.now += 10
    video.open()
    video.ticks(ticks, every)
    video.leave()


def test_a_rundown_tells_nothing_of_the_speed(video):
    # How fast a score screen races differs from PC to PC.
    assert RUNDOWN_SECOND == 0.119
    race(video, ticks=20, every=0.119 / 2)
    assert video.clock.pace == 0.7
    assert video.clock.stretch == 1


def field_ticks(video, seconds: int, every: float) -> None:
    """Show the clocks on the field for this many of their seconds."""
    video.now += 10
    video.clock.forget_field_clocks()
    # The first tick only starts the timing.
    for second in range(seconds + 2):
        video.clock.see_field_clocks(600 - second, None, video.now)
        video.now += every


def race_at(video, stretch: float) -> None:
    """Let the field's clocks tell that the video is this many times slower, and show a
    score screen whose clocks race, until the field is back."""
    field_ticks(video, 3, FIELD_SECOND * stretch)
    race(video, every=RUNDOWN_SECOND * stretch)


@pytest.mark.parametrize("speed", [0.5, 2.5, 3])
def test_two_ticks_tell_the_speed(video, speed):
    """The first one tells where a second begins, and the next one where it ends."""
    second = FIELD_SECOND / speed
    # Where the first number came up is not known.
    video.clock.see_field_clocks(600, None, 0.0)
    video.clock.see_field_clocks(599, None, 0.3)
    assert video.clock.pace == 0.7
    video.clock.see_field_clocks(598, None, 0.3 + second)
    assert video.clock.pace == pytest.approx(second)


def test_a_new_speed_counts_from_its_first_whole_second_on(video):
    """In the middle of a drive. The second in which it changes is a mix of both."""
    left, now = 600, 0.0
    video.clock.see_field_clocks(left, None, now)
    before = 1.0
    for speed in (1, 1.5, 1, 2, 1, 1.25, 1, 0.5, 1):
        # The speed changes after 0.4 of a second.
        now += FIELD_SECOND * (0.4 / before + 0.6 / speed)
        left -= 1
        video.clock.see_field_clocks(left, None, now)
        for _ in range(6):
            now += FIELD_SECOND / speed
            left -= 1
            video.clock.see_field_clocks(left, None, now)
            assert video.clock.pace == pytest.approx(FIELD_SECOND / speed), speed
        before = speed


def test_a_second_that_is_one_frame_off_changes_nothing(video):
    off = 1 / 30
    seconds = [0.7, 0.7, 0.7, 0.7 + off, 0.7 - off, 0.7]
    now = 0.0
    for number, second in enumerate([0.0, 0.2, *seconds]):
        now += second
        video.clock.see_field_clocks(600 - number, None, now)
        assert video.clock.pace == pytest.approx(0.7)


@pytest.mark.parametrize(
    ("longer", "starts_over"),
    [(1.15, False), (1.16, True), (0.85, False), (0.84, True)],
)
def test_what_is_clearly_another_speed(video, longer, starts_over):
    # The step from 1 to 1.25 is a fifth, and a frame makes a tenth at most.
    assert CLEARLY == 0.15
    field_ticks(video, 3, 0.7)
    now = video.now
    # `field_ticks` went on by one more of its seconds after the last number.
    video.clock.see_field_clocks(595, None, now - 0.7 + longer * 0.7)
    assert video.clock.pace == pytest.approx(longer * 0.7 if starts_over else 0.7)


@pytest.mark.parametrize("to", [580, 640])
def test_a_number_that_jumps_tells_no_speed(video, to):
    """As after a skip forward or back."""
    for at, left in ((0.0, 600), (0.5, 599), (1.0, 598), (1.5, 597)):
        video.clock.see_field_clocks(left, None, at)
    assert video.clock.pace == 0.5
    # It jumps in the middle of a second, so the next tick ends no whole one.
    for at, left in ((1.6, to), (1.7, to - 1), (2.2, to - 2), (2.7, to - 3)):
        video.clock.see_field_clocks(left, None, at)
        assert video.clock.pace == pytest.approx(0.5), left


def test_a_tick_that_nobody_saw_tells_no_speed(video):
    """As while something lies over the clocks, or their place is not known."""
    # Both tick every 0.7 seconds, at 0.7 and so on. They are not read from 2.4 to 3.0.
    for step in range(1, 70):
        now = step / 10
        if not 2.4 <= now <= 3.0:
            gone = int((now + 1e-9) / 0.7)
            video.clock.see_field_clocks(600 - gone, 30 - gone, now)
        else:
            video.clock.miss_field_clocks()
        video.clock.see_field(now, is_moving=False, is_over=False)
        assert video.clock.pace == pytest.approx(0.7), now


@pytest.mark.parametrize(
    ("longest", "counts"), [(LONGEST_TICK, True), (LONGEST_TICK + 0.01, False)]
)
def test_a_second_that_a_pause_made_long_does_not_count(video, longest, counts):
    for at, left in ((0.0, 600), (0.5, 599), (1.0, 598), (1.0 + longest, 597)):
        video.clock.see_field_clocks(left, None, at)
    assert video.clock.pace == (longest if counts else 0.5)


def test_no_score_screen_changes_the_pace_of_the_field_clocks(video):
    field_ticks(video, 3, 0.5)
    for _ in range(3):
        race(video, every=0.238)
        assert video.clock.pace == 0.5
    # New ones on the field do.
    field_ticks(video, 5, 0.25)
    assert video.clock.pace == 0.25


def test_beside_the_game_itself_the_pace_is_never_measured(video):
    video.clock.measures = False
    race(video, every=0.0595)
    assert video.clock.pace == 0.7
    for second in range(10):
        video.clock.see_field_clocks(600 - second, 30 - second, video.now + second)
    assert video.clock.pace == 0.7
    # Nothing was kept for later either.
    video.clock.measures = True
    assert video.clock.pace == 0.7


def test_beside_the_game_itself_what_a_video_told_does_not_count(video):
    field_ticks(video, 3, 0.5)
    video.clock.measures = False
    assert video.clock.pace == 0.7


def test_the_field_play_clock_ticks_too(video):
    for second in range(4):
        video.clock.see_field_clocks(600, 25 - second, second * 0.5)
    assert video.clock.pace == 0.5


# Running or stopped.


@pytest.mark.parametrize(("up", "runs"), [(INSTANT, False), (INSTANT + 0.01, True)])
def test_a_score_screen_gone_at_once_had_no_running_clock(video, up, runs):
    # In seconds, at the game's own speed.
    assert INSTANT == 0.35
    video.open()
    for at in (0.1, 0.2, 0.3):
        video.tick(at)
    video.leave(up)
    assert video.clock.is_running is runs


@pytest.mark.parametrize(("up", "runs"), [(INSTANT, False), (INSTANT + 0.01, True)])
def test_on_a_slower_video_gone_at_once_takes_longer(video, up, runs):
    race_at(video, 2)
    assert video.clock.stretch == pytest.approx(2)
    video.now = 100.0
    video.open()
    for at in (0.1, 0.2, 0.3):
        video.tick(100 + 2 * at)
    video.leave(100 + 2 * up)
    assert video.clock.is_running is runs


@pytest.mark.parametrize(
    ("ago", "runs"),
    [
        (STILL_TICKING * BOARD_SECOND, True),
        (STILL_TICKING * BOARD_SECOND + 0.01, False),
    ],
)
def test_a_clock_that_has_stopped_ticking_stands_still(video, ago, runs):
    # As after a timeout that is called on the score screen.
    assert STILL_TICKING == 1.5
    video.now = -10.0
    video.open()
    # A tick that is timed, at the game's own speed.
    video.tick(-BOARD_SECOND)
    video.tick(0.0)
    assert video.clock.stretch == 1
    video.leave(ago)
    assert video.clock.is_running is runs


def test_only_the_game_clock_tells_whether_it_runs(video):
    video.open()
    video.ticks(5, BOARD_SECOND, game=False)
    video.leave()
    assert not video.clock.is_running


def test_a_game_clock_that_went_up_did_not_tick(video):
    video.open(game_left=600)
    video.now = 1.0
    video.game_left = 610
    video.read()
    video.leave(1.1)
    assert not video.clock.is_running


def test_no_clock_runs_before_a_kick(video):
    video.open(Play.KICKOFF)
    video.ticks(3, BOARD_SECOND)
    video.leave()
    assert not video.clock.is_running
    assert video.field(60) == 0


# Going to the field.


@pytest.mark.parametrize(
    ("picked", "closed", "left"),
    [
        # A quick score screen, and one after a time-out.
        (40, 40, 34),
        (90, 90, 40),
        # It dropped by 5, so one comes off; by 6, and none does.
        (30, 25, 24),
        (30, 24, 24),
        # One past 40, which is cut to 40.
        (41, 41, 35),
        # It went up.
        (30, 31, 31),
    ],
)
def test_what_comes_off_goes_by_how_far_the_play_clock_dropped(
    video, picked, closed, left
):
    assert (CALL_SECONDS, FULL_PLAY_CLOCK, LOWEST_AFTER_CALL) == (6, 40, 12)
    video.open(play_left=picked)
    video.clock.pick_play()
    video.now, video.play_left = 2.0, closed
    video.read()
    video.leave()
    assert video.play_clock == left


def test_a_pick_that_was_not_seen_counts_as_the_last_number(video):
    video.open(play_left=28 + 2)
    video.ticks(2, BOARD_SECOND)
    video.leave()
    assert video.play_clock == 22


def test_a_pick_before_the_first_number_counts_from_that_number(video):
    # The number's box is still empty on the first frame of a score screen.
    video.open(play_left=None)
    video.clock.pick_play()
    for number in (None, 26, 24):
        video.now, video.play_left = video.now + 1, number
        video.read()
    video.leave()
    assert video.play_clock == 20


def test_a_pick_without_any_number_counts_as_a_full_play_clock(video):
    video.open(play_left=None)
    video.clock.pick_play()
    video.leave(5.0)
    assert video.play_clock == 34


def test_a_button_that_is_lit_again_was_no_pick(video):
    video.open(play_left=30)
    video.clock.pick_play()
    video.clock.unpick_play()
    video.now, video.play_left = 5.0, 24
    video.read()
    video.leave()
    assert video.play_clock == 18


def test_a_new_score_screen_starts_with_no_pick(video):
    video.open(play_left=30)
    video.clock.pick_play()
    video.leave(2.0)
    video.open(play_left=28)
    video.leave(4.0)
    assert video.play_clock == 22


@pytest.mark.parametrize(("before", "after"), [(18, 12), (17, 12), (12, 12), (11, 11)])
def test_the_play_clock_is_never_taken_below_12(video, before, after):
    assert LOWEST_AFTER_CALL == 12
    video.open(play_left=before)
    video.leave(2.0)
    assert video.play_clock == after


@pytest.mark.parametrize(("game_left", "off"), [(138, 6), (137, 5), (132, 0), (131, 0)])
def test_a_running_game_clock_is_never_taken_below_2_12(video, game_left, off):
    assert LOWEST_BEFORE_WARNING == 132
    video.quarter = 2
    video.open(game_left=game_left + 1)
    video.tick(BOARD_SECOND, play_clock=False)
    video.leave()
    assert video.clock.is_running
    assert (video.gone, video.play_clock) == (off, 40 - off)


@pytest.mark.parametrize("quarter", [3, OVERTIME])
def test_other_quarters_do_not_know_the_2_12(video, quarter):
    video.quarter = quarter
    video.open(game_left=133)
    video.tick(BOARD_SECOND, play_clock=False)
    video.leave()
    assert (video.gone, video.play_clock) == (6, 34)


def test_a_stopped_game_clock_does_not_know_the_2_12(video):
    video.quarter = 2
    video.open(game_left=110)
    video.leave(2.0)
    assert (video.gone, video.play_clock) == (0, 34)


@pytest.mark.parametrize(
    ("game_left", "play_left", "off"), [(135, 14, 2), (133, 14, 1)]
)
def test_the_tighter_limit_of_the_two_clocks_counts(video, game_left, play_left, off):
    video.quarter = 4
    video.open(game_left=game_left + 1, play_left=play_left)
    video.tick(BOARD_SECOND, play_clock=False)
    video.leave()
    assert (video.gone, video.play_clock) == (off, play_left - off)


@pytest.mark.parametrize(("game_left", "off"), [(136, 4), (135, 3)])
def test_the_2_12_limits_what_is_left_of_the_six_seconds(video, game_left, off):
    # The play clock dropped by 2 since the pick, so 4 are left.
    video.quarter = 2
    video.open(game_left=game_left + 2, play_left=30)
    video.clock.pick_play()
    video.ticks(2, BOARD_SECOND)
    video.leave()
    assert (video.gone, video.play_clock) == (off, 28 - off)


def run_down(
    video, age: float, *, game_left=600, play_left=30, second=RUNDOWN_SECOND, by=1
) -> None:
    """Show a score screen whose clocks run down to these numbers, and leave it when the
    last one was up for this many rundown seconds.

    `second` is how long each of theirs takes at 1x, and `by` how far they drop at once.
    """
    stretch = video.clock.stretch
    video.now += 10
    video.open(game_left=game_left + 4 * by, play_left=play_left + 4 * by)
    for _ in range(4):
        video.now += by * second * stretch
        video.game_left -= by
        video.play_left -= by
        video.read()
    video.leave(video.now + age * RUNDOWN_SECOND * stretch)


@pytest.mark.parametrize(("age", "missed"), [(0.7, 0), (0.71, 1), (2, 1), (2.01, 0)])
def test_a_rundown_that_closes_late_after_a_tick_missed_one(video, age, missed):
    # It goes on for a moment after the last picture of the score screen. Longer after
    # the last tick than that, it was over before. Here at twice the speed, where all of
    # it takes half as long.
    race_at(video, 1 / 2)
    assert video.clock.stretch == pytest.approx(1 / 2)
    run_down(video, age)
    # The 6 seconds of the call come off too.
    assert (video.gone, video.play_clock) == (6 + missed, 24 - missed)


@pytest.mark.parametrize(
    ("second", "missed"), [(0.49 * BOARD_SECOND, 1), (0.5 * BOARD_SECOND, 0)]
)
def test_a_score_screen_with_normal_seconds_missed_no_tick(video, second, missed):
    # At twice the speed. From half a normal second on, it is no rundown.
    race_at(video, 1 / 2)
    run_down(video, 1, second=second)
    assert (video.gone, video.play_clock) == (6 + missed, 24 - missed)


def test_a_number_that_was_skipped_counts_for_a_rundown_too(video):
    # Two seconds at once in 0.6: 0.3 for each.
    run_down(video, 1, second=0.3, by=2)
    assert (video.gone, video.play_clock) == (7, 23)


def test_a_single_tick_is_no_rundown(video):
    # How long the number before it was up is not known.
    video.open(play_left=31)
    video.tick(0.3)
    video.leave(0.3 + RUNDOWN_SECOND)
    assert (video.gone, video.play_clock) == (6, 24)


def test_seconds_from_before_a_pause_are_no_rundown(video):
    video.open(play_left=35)
    video.ticks(4, RUNDOWN_SECOND)
    video.clock.time_scoreboard_anew()
    video.tick(video.now + RUNDOWN_SECOND)
    video.leave(video.now + RUNDOWN_SECOND)
    assert (video.gone, video.play_clock) == (6, 24)


def test_the_limit_of_12_holds_from_the_missed_tick_on(video):
    run_down(video, 1, play_left=14)
    assert (video.gone, video.play_clock) == (1 + 1, 12)


def test_the_2_12_holds_from_the_missed_tick_on(video):
    video.quarter = 2
    run_down(video, 1, game_left=138)
    assert (video.gone, video.play_clock) == (1 + 5, 29 - 5)


def test_a_missed_tick_counts_as_dropped_since_the_pick(video):
    # Two ticks after the pick, and the one that was missed: three of the six are left.
    video.open(play_left=30 + 2 + 3)
    video.ticks(3, RUNDOWN_SECOND)
    video.clock.pick_play()
    video.ticks(2, RUNDOWN_SECOND)
    video.leave(video.now + RUNDOWN_SECOND)
    assert (video.gone, video.play_clock) == (1 + 3, 30 - 1 - 3)


def test_the_first_second_after_a_rundown_takes_half_a_second(video):
    # At twice the speed, and with one tick missed.
    race_at(video, 1 / 2)
    run_down(video, 1)
    closed, off = video.now, 6 + 1
    for after, seconds in [(0, 0), (0.499, 0), (0.5, 1), (1.199, 1), (1.2, 2)]:
        now = closed + after / 2
        gone, play_clock = video.clock.gone(now), video.clock.play_clock(now)
        assert (gone, play_clock) == (off + seconds, 30 - off - seconds), after


# When the first two seconds on the field are over, after any score screen.
FIRST_SECONDS = [(0, 0), (0.499, 0), (0.5, 1), (1.199, 1), (1.2, 2)]


def test_the_first_second_after_normal_ones_takes_half_a_second_too(video):
    run_down(video, 1, second=BOARD_SECOND)
    for after, seconds in FIRST_SECONDS:
        now = video.now + after
        assert video.clock.gone(now) == 6 + seconds, after
        assert video.clock.play_clock(now) == 24 - seconds, after


@pytest.mark.parametrize("kind", ["quick", "unread", "missed"])
def test_the_first_second_after_a_quick_score_screen_takes_half_a_second(video, kind):
    speed = 2
    race_at(video, 1 / speed)
    video.snap()
    video.field(1)
    video.field(1, is_over=True)
    if kind == "missed":
        video.field(FRAME)
    else:
        video.now += 10
        video.clock.open_scoreboard(video.now)
        if kind == "quick":
            video.play_left = 40
            video.read()
        video.leave(video.now + 2 * FRAME / speed)
    closed, gone = video.now, video.gone
    for after, seconds in FIRST_SECONDS:
        if kind == "missed" and after == 0:
            continue  # a score screen can still come
        now = closed + after / speed
        assert video.clock.play_clock(now) == 34 - seconds, after
        # The game clock stands still.
        assert video.clock.gone(now) == gone, after


def test_a_game_clock_that_ran_on_ticks_half_a_second_after_an_unread_score_screen(
    video,
):
    # Ticks come 0.5, 1.2, 1.9, 2.6, 3.3 and 4.0 seconds after the first score screen, and
    # the second one goes away after 4.5.
    running(video)
    video.field(1.5)
    video.clock.open_scoreboard(video.now)
    video.leave(video.now + 3)
    for after, seconds in FIRST_SECONDS:
        assert video.clock.gone(video.now + after) == 6 + seconds, after


def test_a_stopped_game_clock_loses_nothing(video):
    stopped(video, play_left=40)
    assert video.play_clock == 34
    assert video.gone == 0


@pytest.mark.parametrize("after_a_play", [True, False])
def test_a_score_screen_that_was_not_read_starts_the_play_clock_at_34(
    video, after_a_play
):
    stopped(video, play_left=30)
    video.snap()
    video.field(2.125)
    if after_a_play:
        video.field(1, is_over=True)
        assert video.play_clock == 40
    before = video.gone
    video.clock.open_scoreboard(video.now)
    assert video.play_clock == 40
    assert video.clock.play_clock(video.now + 60) == 40
    video.leave(video.now + 2)
    assert video.play_clock == 34
    assert video.clock.play_clock(video.now + 0.71875) == 33
    # The game clock knows nothing of it.
    assert video.gone == before
    assert not video.clock.is_running


def test_after_the_snap_the_game_clock_no_longer_runs_by_itself(video):
    # The end of the play was not seen, and nothing of its score screen was read.
    running(video, play_left=40)
    video.snap()
    assert not video.clock.is_running
    video.field(2.125)
    video.miss()
    assert not video.clock.is_running


def test_a_score_screen_that_was_not_read_keeps_what_showed_before(video):
    stopped(video, play_left=30)
    video.field(2.125)
    assert video.play_clock == 21
    video.clock.open_scoreboard(video.now)
    assert video.clock.play_clock(video.now + 5) == 21


def test_a_kick_or_a_try_has_no_play_clock_after_any_score_screen(video):
    # The score screen of a try shows one, but the field has none.
    video.open(Play.EXTRA_POINT, play_left=40)
    assert video.play_clock is None
    video.leave(2.0)
    assert video.play_clock is None
    video.field(1)
    # One on which nothing is read, before the kick.
    video.clock.open_scoreboard(video.now)
    assert video.play_clock is None
    video.leave(video.now + 2)
    assert video.play_clock is None


@pytest.mark.parametrize("ends", [True, False], ids=["the end of a play", "unread"])
def test_a_kick_that_is_due_ends_a_play_clock_from_the_field_clocks(video, ends):
    # The video was wound back to an earlier play, whose clocks the field shows.
    video.clock.expect_kick()
    video.clock.see_field_clocks(590, 20, video.now)
    assert video.play_clock == 20
    if ends:
        video.field(FRAME, is_over=True)
    else:
        video.clock.open_scoreboard(video.now)
    assert video.play_clock is None


def test_nothing_shows_before_anything_was_seen(video):
    assert video.play_clock is None
    video.field(1)
    assert video.play_clock is None
    # The end of a play that nobody saw the start of.
    video.field(1, is_over=True)
    assert video.play_clock is None
    video.field(1)
    assert video.play_clock is None
    video.clock.open_scoreboard(video.now)
    assert video.play_clock is None


# Before the snap.


def test_a_running_clock_keeps_counting_before_the_snap(video):
    # All are set and the picture stands still: that is no pause.
    running(video)
    assert video.field(0.46875, is_moving=False) == 0
    assert video.field(FRAME, is_moving=False) == 1
    assert video.field(7, is_moving=False) == 11


def test_a_running_clock_waits_no_longer_than_the_play_clock_lasts(video):
    # A paused video looks like a field where all stand still. The play clock sets a
    # limit to that: 40 less 6 here, on top of the 6 that came off at once.
    running(video, play_left=40)
    assert video.clock.gone(video.now + 60) == 6 + 34
    video.field(60, is_moving=False)
    assert video.gone == 6 + 34
    # The snap still starts the play from there.
    video.snap()
    assert video.field(0.71875) == 6 + 34 + 1


@pytest.mark.parametrize(("ticks", "gone"), [(34, 34), (35, 34)])
def test_the_wait_ends_with_the_last_second_of_the_play_clock(video, ticks, gone):
    running(video, play_left=40)
    assert video.clock.gone(video.now + ticks * 0.7 + 0.03125) == 6 + gone


def test_a_play_clock_that_was_not_read_ends_the_wait_like_a_40(video):
    running(video, play_left=None)
    assert video.clock.gone(video.now + 35 * 0.7 + 0.03125) == 6 + 34


def test_a_slow_video_waits_longer(video):
    race_at(video, 2)
    video.open(play_left=None)
    video.ticks(3, 2 * BOARD_SECOND, play_clock=False)
    video.leave()
    # At half speed a clock second takes 1.4.
    assert video.clock.gone(video.now + 20 * 1.4 + 0.03125) == 6 + 20
    assert video.clock.gone(video.now + 3600) == 6 + 34


def test_a_stopped_clock_waits_for_the_snap(video):
    stopped(video)
    assert video.field(60) == 0
    assert video.clock.gone(video.now + 60) == 0


@pytest.mark.parametrize(("frames", "gone"), [(182, 8), (183, 9)])
def test_a_second_that_is_just_over_counts(video, frames, gone):
    # 183 frames of 30 a second are the first second of 0.5 and eight of 0.7, but not as
    # fractions add up.
    video.now = 57153 / 30
    stopped(video, play_left=40)
    left_at = video.now
    assert video.clock.play_clock(left_at + frames / 30) == 34 - gone
    running(video, play_left=None)
    assert video.clock.gone(video.now + frames / 30) == 6 + gone


def test_the_play_clock_counts_before_the_snap(video):
    stopped(video, play_left=40)
    assert video.play_clock == 34
    video.field(0.46875, is_moving=False)
    assert video.play_clock == 34
    video.field(FRAME, is_moving=False)
    assert video.play_clock == 33
    assert video.clock.play_clock(video.now + 7) == 23


@pytest.mark.parametrize("wait", [8.5, 9])
def test_the_play_clock_stops_at_zero(video, wait):
    stopped(video)
    assert video.clock.play_clock(video.now + wait) == 0


def test_the_play_clock_follows_the_score_screen(video):
    stopped(video, play_left=40)
    video.field(1)
    video.open(play_left=40)
    assert video.play_clock == 40
    # It is 40 until a number is read, and then the last one stays.
    video.open(play_left=None)
    assert video.play_clock == 40
    for number, shown in ((39, 39), (38, 38), (None, 38), (0, 0), (None, 0)):
        video.now, video.play_left = video.now + 1, number
        video.read()
        assert video.play_clock == shown
        assert video.clock.play_clock(video.now + 60) == shown


# The snap, the play and its end.


def test_a_stopped_clock_starts_at_the_snap(video):
    stopped(video)
    video.field(5)
    video.snap()
    assert video.clock.is_counting
    # The play clock was down to 5, so two came off at the snap.
    assert video.field(0.6875) == 2
    assert video.field(FRAME) == 3
    assert video.field(7) == 13


def test_the_second_under_way_goes_on_through_the_snap(video):
    # It ticks 0.5 and 1.2 seconds after the score screen, and two come off.
    running(video)
    video.field(1)
    video.snap()
    assert video.field(0.375) == 4


def test_in_play_it_stops_at_the_snap_and_is_full_a_second_later(video):
    # At half the speed, so two seconds of the video.
    race_at(video, 2)
    video.open(play_left=40)
    video.leave()
    video.field(2 * 2.125)
    assert (video.play_clock, video.in_play) == (31, None)
    video.snap()
    snap, full = video.now, 2 * FULL_AFTER
    assert video.in_play == 31
    assert video.clock.play_clock_in_play(snap + full - 0.01) == 31
    assert video.clock.play_clock_in_play(snap + full) == 40
    # It stands still, however long the play.
    video.field(60)
    assert (video.play_clock, video.in_play) == (None, 40)


def test_in_play_it_ends_with_the_play(video):
    stopped(video, play_left=30)
    video.snap()
    assert video.in_play == 24
    video.field(FRAME, is_over=True)
    assert (video.play_clock, video.in_play) == (40, None)


def test_in_play_it_ends_with_a_score_screen(video):
    # The end of the play was not seen.
    stopped(video, play_left=30)
    video.snap()
    video.field(0.5)
    assert video.in_play is not None
    video.clock.open_scoreboard(video.now)
    assert (video.play_clock, video.in_play) == (40, None)


def test_in_play_a_second_snap_leaves_it(video):
    # As after a black frame during the play.
    stopped(video, play_left=30)
    video.snap()
    video.field(2)
    video.snap()
    assert video.in_play == 40


def test_a_try_has_no_play_clock_in_play(video):
    video.open(Play.EXTRA_POINT, play_left=40)
    video.leave(2.0)
    video.snap()
    video.field(2)
    assert video.in_play is None


def test_a_kickoff_has_no_play_clock_in_play(video):
    video.open(Play.KICKOFF, play_left=40)
    video.leave(2.0)
    # The video was wound back to an earlier play, whose clocks the field shows.
    video.clock.see_field_clocks(590, 20, video.now)
    video.snap()
    assert video.in_play is None
    video.kick()
    video.field(2)
    assert video.in_play is None


def test_there_is_none_in_play_before_anything_was_seen(video):
    video.field(1)
    video.snap()
    video.field(2)
    assert video.in_play is None


def test_the_coin_toss_ends_the_play_clock_in_play(video):
    stopped(video, play_left=40)
    video.snap()
    video.clock.expect_kick()
    assert video.in_play is None


def test_in_play_it_stops_where_the_field_clocks_went_away(video):
    stopped(video)
    video.snap()
    video.field(2)
    # The video is wound back to before the snap.
    video.clock.see_field_clocks(590, 9, video.now)
    assert (video.play_clock, video.in_play) == (9, None)
    video.clock.miss_field_clocks()
    assert (video.play_clock, video.in_play) == (None, 9)
    video.field(FULL_AFTER)
    assert video.in_play == 40


def test_counts_on_however_long_the_play(video):
    stopped(video)
    video.snap()
    assert video.field(60) == 2 + int(60 / 0.7)


def test_stops_with_the_play_and_while_paused(video):
    stopped(video)
    video.snap()
    # Two at the snap, and one for each 0.7 seconds of the play.
    assert video.field(2.125) == 5
    assert video.field(5, is_moving=False) == 5
    assert video.field(0.75) == 6
    video.field(FRAME, is_over=True)
    assert not video.clock.is_counting
    # What moves after the play is the crowd, or a replay.
    assert video.field(5) == 6


def test_the_end_of_a_play_stops_the_clocks_before_the_snap_too(video):
    # As at a timeout or the two-minute warning.
    running(video, play_left=40)
    before = video.field(2.125)
    video.field(FRAME, is_over=True)
    assert video.field(5) == before
    assert video.clock.gone(video.now + 60) == before
    # No score screen came, so it started at 34 with the field, 7 seconds before.
    assert video.play_clock == 27


def after_a_play(video) -> None:
    """Show the first frame of the referee, after a play."""
    stopped(video, play_left=40)
    video.snap()
    video.field(2.125)
    assert video.play_clock is None
    video.field(FRAME, is_over=True)


def test_a_moment_of_field_after_a_play_starts_nothing(video):
    # As between the referee and the report.
    after_a_play(video)
    for _ in range(3):
        for _ in range(round(MISSED_AFTER / FRAME)):
            video.field(FRAME)
            assert video.play_clock == 40
        video.field(FRAME, is_over=True)
        assert video.play_clock == 40


def test_a_black_frame_starts_the_wait_for_a_score_screen_over(video):
    after_a_play(video)
    video.field(0.25)
    video.field(FRAME, on_field=False)
    video.field(0.25)
    assert video.play_clock == 40


def test_the_field_after_a_play_starts_the_play_clock_when_no_score_screen_came(video):
    assert MISSED_AFTER == 0.35
    # At half the speed.
    race_at(video, 2)
    after_a_play(video)
    assert video.clock.stretch == pytest.approx(2)
    before = video.gone
    video.field(FRAME)
    first, limit = video.now, 2 * MISSED_AFTER
    # The game's own window sends no frame while its picture stands still.
    assert video.clock.play_clock(first + limit) == 40
    assert video.clock.play_clock(first + limit + 0.01) == 34
    assert video.clock.play_clock(first + 2 * 0.71) == 33
    video.field(2 * 2.125)
    assert video.play_clock == 31
    # It goes on through a black frame, and the game clock stays stopped.
    video.field(FRAME, on_field=False)
    video.field(2 * 0.75)
    assert video.play_clock == 30
    assert video.gone == before
    assert not video.clock.is_running
    # Until the next snap.
    video.snap()
    assert video.play_clock is None


def test_a_score_screen_that_ends_with_the_referee_takes_nothing_off(video):
    # As at a time-out that is called there, or at the two-minute warning.
    video.open(play_left=40)
    video.ticks(3, BOARD_SECOND)
    video.field(1, is_over=True)
    assert video.gone == 0
    assert video.play_clock == 40
    # The browser skipped the score screen that follows.
    video.field(2.1875)
    assert (video.gone, video.play_clock) == (0, 31)


def test_the_field_after_a_try_starts_no_play_clock(video):
    video.open(Play.EXTRA_POINT)
    video.leave(2.0)
    video.snap()
    video.field(1)
    video.field(1, is_over=True)
    assert video.play_clock is None
    video.field(5)
    assert video.play_clock is None


def test_the_field_after_a_play_leaves_a_play_clock_from_the_field_clocks(video):
    after_a_play(video)
    video.field(0.25)
    video.clock.see_field_clocks(590, 20, video.now)
    assert video.play_clock == 20
    video.field(0.71875)
    assert video.play_clock == 19
    assert video.gone == 0


@pytest.mark.parametrize(
    ("step", "played"), [(LONGEST_STEP, LONGEST_STEP), (LONGEST_STEP + 5, LONGEST_STEP)]
)
def test_a_gap_between_frames_is_not_play(video, step, played):
    stopped(video)
    video.snap()
    video.now += step
    video.clock.see_field(video.now, is_moving=True, is_over=False)
    assert video.gone == 2 + int(played / 0.7)
    assert video.field(0.71875 - played) == 3


def test_a_snap_after_a_play_with_no_score_screen_starts_the_count_again(video):
    stopped(video, play_left=40)
    video.snap()
    video.field(2.125)
    video.field(1, is_over=True)
    assert video.field(3) == 5
    # Two more come off at this snap.
    video.snap()
    assert video.play_clock is None
    assert video.field(0.75) == 8


# Kicks and tries.


@pytest.fixture
def kickoff(video):
    """A kickoff, on the field."""
    video.open(Play.KICKOFF, play_left=None)
    video.leave(2.0)
    video.field(FRAME)
    return video


def test_a_kickoff_counts_nothing_without_a_kick(kickoff):
    # The run-up moves too, and no timer stands in for a kick that is not seen.
    assert kickoff.field(60) == 0


def test_a_kickoff_counts_from_the_kick(kickoff):
    kickoff.field(2)
    kickoff.kick()
    assert kickoff.field(0.6875) == 0
    assert kickoff.field(FRAME) == 1
    assert kickoff.field(3) == 5


def test_a_kickoff_in_two_minute_time_counts_five_seconds_after_the_kick(kickoff):
    kickoff.kick(two_minute_time=True)
    # The five game seconds take 3.5, and the first one counted 0.7 more.
    assert TWO_MINUTE_DELAY == 5
    assert kickoff.field(4.1875) == 0
    assert kickoff.field(FRAME) == 1
    assert kickoff.field(3) == 5


def test_only_the_first_kick_starts_the_count(kickoff):
    kickoff.kick()
    kickoff.field(1)
    # The camera following the ball looks the same.
    kickoff.kick(two_minute_time=True)
    assert kickoff.field(0.375) == 2


def test_the_coin_toss_expects_a_kick(video):
    video.clock.expect_kick()
    assert video.clock.kick_due
    assert video.clock.watches_for_kick
    assert video.clock.play is Play.KICKOFF
    video.kick()
    assert not video.clock.kick_due
    assert video.field(1.40625) == 2


def test_the_coin_toss_ends_what_was_counted(video):
    stopped(video, play_left=40)
    video.snap()
    video.field(2.125)
    video.clock.expect_kick()
    assert video.gone == 0
    assert not video.clock.is_counting
    assert video.play_clock is None


def test_a_score_screen_sets_or_clears_the_flag(video):
    # An ordinary play clears it. The tests of kickoffs and tries need it set.
    video.clock.expect_kick()
    video.open(Play.NORMAL)
    assert video.clock.kick_due is False


def test_a_try_comes_before_its_kickoff(video):
    video.open(Play.EXTRA_POINT)
    video.leave(2.0)
    assert not video.clock.watches_for_kick
    video.snap()
    # The camera moves on the try itself.
    video.kick()
    assert video.clock.kick_due
    assert video.field(2) == 0


def test_a_kickoff_after_a_try_needs_no_score_screen(video):
    video.open(Play.EXTRA_POINT)
    video.leave(2.0)
    video.snap()
    video.field(1)
    # The referee and the report can each be up for many frames.
    video.field(1, is_over=True)
    video.field(FRAME)
    video.field(1, is_over=True)
    assert video.clock.play is Play.KICKOFF
    assert video.clock.watches_for_kick
    video.kick()
    assert not video.clock.kick_due
    assert video.field(0.6875) == 0
    assert video.field(FRAME) == 1


def test_a_kick_means_nothing_on_another_play(video):
    video.open(Play.NORMAL)
    video.leave(2.0)
    video.snap()
    video.kick(two_minute_time=True)
    # Two at the snap, and two for the play.
    assert video.field(1.375) == 4


def test_the_play_after_a_kickoff_is_an_ordinary_one(kickoff):
    kickoff.kick()
    kickoff.field(FRAME, is_over=True)
    # Even if its score screen was skipped.
    kickoff.snap()
    assert kickoff.clock.is_counting


# The clocks on the field, for as long as they are used.


def test_the_field_clocks_set_ours(video):
    running(video, play_left=40)
    video.field(2.125)
    assert (video.gone, video.play_clock) == (9, 31)
    video.clock.see_field_clocks(590, 20, video.now)
    assert (video.gone, video.play_clock) == (0, 20)
    # From there they count on by themselves.
    video.field(0.71875)
    assert (video.gone, video.play_clock) == (1, 19)


def test_the_field_play_clock_counts_on_from_when_it_was_last_read(video):
    stopped(video, play_left=None)
    video.clock.see_field_clocks(600, 20, video.now)
    video.now += 0.6875
    # Read again, and the same: ours says what the field says.
    video.clock.see_field_clocks(600, 20, video.now)
    assert video.clock.play_clock(video.now + 0.0625) == 20
    assert video.clock.play_clock(video.now + 0.6875) == 20
    assert video.clock.play_clock(video.now + 0.71875) == 19


def test_no_tick_is_timed_across_a_stretch_without_the_field_clocks(video):
    # The first tick only starts the timing, so three are timed on each clock.
    for second in range(5):
        video.clock.see_field_clocks(600 - second, 25 - second, second * 0.5)
    video.clock.forget_field_clocks()
    # The next second, on both clocks, is seen two seconds later.
    video.clock.see_field_clocks(595, 20, 4.0)
    assert video.clock.pace == 0.5
    assert list(video.clock._ticks) == [0.5] * TICKS_KEPT


@pytest.mark.parametrize(
    ("play_left", "seen", "gone"), [(3, 3, 3), (3, 4, 3), (0, 1, 0)]
)
def test_the_field_play_clock_limits_how_long_the_game_clock_runs_on(
    video, play_left, seen, gone
):
    # The score screen's own play clock would let it run on for 34 seconds.
    running(video, play_left=40)
    video.clock.see_field_clocks(590, play_left, video.now)
    assert video.field(seen * FIELD_SECOND + FRAME) == gone


def test_ours_stays_without_the_field_clocks_after_a_score_screen(video):
    # The end of the play was not seen, and nothing of its score screen was read.
    stopped(video)
    video.snap()
    video.miss()
    video.clock.miss_field_clocks()
    assert video.play_clock == 34


def read_field(video, seconds: float, game_left: int, play_left: int) -> None:
    """Show the field for this long, with both its clocks read on every frame."""
    for _ in range(round(seconds / FRAME)):
        video.now += FRAME
        video.clock.see_field_clocks(game_left, play_left, video.now)
        video.clock.see_field(video.now, is_moving=False, is_over=False)
        # Ours says exactly what they say.
        assert (video.gone, video.play_clock) == (0, play_left)


def seen_until_a_second_is_under_way(video, how: str) -> float:
    """Read the field clocks, the last time as 589 and 38; return when 588 is due."""
    running(video, play_left=40)
    came_up = video.now
    match how:
        case "its tick was seen":
            read_field(video, 0.5, 590, 39)
            read_field(video, 0.25, 589, 38)
            # The first frame with the new number.
            return came_up + 0.5 + FRAME + 0.7
        case "the first one on the field":
            read_field(video, 0.25, 589, 38)
            return came_up + 0.5
        case "in the middle":
            # They are switched on, or come back, two seconds later.
            video.field(2)
            read_field(video, 0.25, 589, 38)
            return video.now + 0.7
        case _:
            read_field(video, 0.5, 590, 39)
            read_field(video, 0.125, 589, 38)
            video.field(0.125)
            read_field(video, 0.125, 589, 38)
            return video.now + 0.7


HOW = ["its tick was seen", "the first one on the field", "in the middle", "a gap"]


def test_the_second_under_way_on_the_field_goes_on_through_the_snap(video):
    due = seen_until_a_second_is_under_way(video, "its tick was seen")
    video.snap()
    # Two seconds come off at the snap. After that ours ticks when the field's would.
    for gone, tick in ((2, due), (3, due + 0.7)):
        while video.now + FRAME < tick - 1e-9:
            assert video.field(FRAME) == gone
        assert video.field(FRAME) == gone + 1


@pytest.mark.parametrize("how", HOW)
def test_the_second_under_way_goes_on_when_the_field_clocks_go_away(video, how):
    due = seen_until_a_second_is_under_way(video, how)
    while video.now + FRAME < due - 1e-9:
        video.field(FRAME)
        assert (video.gone, video.play_clock) == (0, 38)
    video.field(FRAME)
    assert (video.gone, video.play_clock) == (1, 37)


def test_the_second_under_way_goes_on_when_the_field_clocks_are_not_read(video):
    due = seen_until_a_second_is_under_way(video, "its tick was seen")
    video.clock.forget_field_clocks()
    assert (video.gone, video.play_clock) == (0, 38)
    while video.now + FRAME < due - 1e-9:
        video.field(FRAME)
        assert (video.gone, video.play_clock) == (0, 38)
    video.field(FRAME)
    assert (video.gone, video.play_clock) == (1, 37)


def test_the_first_second_after_a_missed_score_screen_goes_on_too(video):
    stopped(video, play_left=40)
    video.snap()
    video.field(1)
    video.field(1, is_over=True)
    # The field came up on the first of these frames.
    came_up = video.now + FRAME
    read_field(video, 0.25, 590, 34)
    video.field(came_up + 0.46875 - video.now)
    assert video.play_clock == 34
    video.field(FRAME)
    assert video.play_clock == 33


def test_a_long_second_on_the_field_shows_for_as_long_as_it_is_read(video):
    running(video, play_left=40)
    read_field(video, 0.5, 590, 39)
    read_field(video, 0.78125, 589, 38)
    # Between two frames ours does not run ahead.
    assert video.clock.gone(video.now + 0.03) == 0
    assert video.clock.play_clock(video.now + 0.03) == 38
    # It is overdue, so it ends once the clocks are gone.
    video.field(FRAME)
    assert (video.gone, video.play_clock) == (1, 37)


def test_a_field_clock_that_stands_still_counts_from_the_read(video):
    # As in a pause that is not known.
    running(video, play_left=40)
    read_field(video, 0.5, 590, 39)
    read_field(video, 3, 589, 38)
    video.field(0.6875)
    assert (video.gone, video.play_clock) == (0, 38)
    video.field(FRAME)
    assert (video.gone, video.play_clock) == (1, 37)


def test_a_standing_game_clock_on_the_field_starts_at_the_snap(video):
    stopped(video, play_left=40)
    read_field(video, 0.25, 590, 34)
    video.snap()
    assert video.gone == 2
    assert video.field(0.6875) == 2
    assert video.field(FRAME) == 3


# At the snap.


@pytest.mark.parametrize(("play_left", "off"), [(5, 2), (4, 1), (3, 0), (2, 0)])
def test_two_seconds_come_off_at_the_snap(video, play_left, off):
    assert (SNAP_SECONDS, LOWEST_AT_SNAP) == (2, 3)
    stopped(video, play_left)
    video.snap()
    assert video.gone == off
    # Once, and at once.
    assert video.field(0.375) == off


def test_they_come_off_inside_the_two_minute_warning_too(video):
    video.quarter = 4
    video.open(game_left=100, play_left=30)
    video.ticks(1, BOARD_SECOND)
    video.leave(video.now + 0.5)
    assert video.clock.is_running
    video.snap()
    assert video.gone == 2


def test_they_come_off_when_the_play_clock_is_not_known(video):
    assert video.play_clock is None
    video.snap()
    assert video.gone == 2


def test_a_field_play_clock_that_cannot_be_read_leaves_ours(video):
    stopped(video, play_left=40)
    video.clock.see_field_clocks(600, None, video.now)
    assert video.play_clock == 34


# When they change next.


def moving_frame(video, moves_for: float = 0.5) -> float:
    """Show one frame of a play that moves; return when the picture counts as still if
    no other follows."""
    until = video.now + moves_for
    video.clock.see_field(video.now, is_moving=True, is_over=False, moves_until=until)
    return until


def in_a_play(video, moves_for: float = 0.5) -> float:
    """Snap the ball with a stopped clock, so two seconds are off, and show a frame."""
    stopped(video)
    video.snap()
    return moving_frame(video, moves_for)


@pytest.mark.parametrize("pace", [0.35, 0.7, 1.4])
def test_a_play_counts_on_between_two_frames(video, pace):
    video.clock._ticks.append(pace)
    in_a_play(video)
    at = video.now
    assert video.clock.gone(at) == 2
    # No frame came in the meantime.
    assert video.clock.gone(at + 0.4) == 2 + int(0.4 / pace)
    # And when one comes, that time counts only once.
    video.now = at + 0.4
    moving_frame(video)
    assert video.gone == 2 + int(0.4 / pace)
    assert video.clock.gone(at + 0.4 + 0.375) == 2 + int(0.775 / pace)


def test_a_play_stands_still_once_the_picture_does(video):
    video.clock._ticks.append(0.35)
    until = in_a_play(video, moves_for=0.375)
    assert video.clock.gone(until) == 3
    assert video.clock.gone(until + 5) == 3
    # It went on for 0.375 seconds, so the next second is 0.325 away.
    video.now = until + 5
    video.clock.see_field(video.now, is_moving=False, is_over=False, moves_until=until)
    assert video.gone == 3
    moving_frame(video)
    assert video.clock.gone(video.now + 0.32) == 3
    assert video.clock.gone(video.now + 0.33) == 4


def test_a_play_counts_no_longer_gap_than_any_other(video):
    video.clock._ticks.append(0.1)
    in_a_play(video, moves_for=60)
    assert video.clock.gone(video.now + LONGEST_STEP) == 7
    assert video.clock.gone(video.now + LONGEST_STEP + 30) == 7


def test_a_still_frame_takes_nothing_back(video):
    video.clock._ticks.append(0.1)
    until = in_a_play(video)
    for ago in (-0.1, 0, 0.1, 5):
        before = video.clock.gone(until + ago)
        video.now = until + ago
        video.clock.see_field(
            video.now, is_moving=False, is_over=False, moves_until=until
        )
        assert video.gone == before
    assert video.gone == 7


@pytest.mark.parametrize("after", [0.25, 0.5, 5])
def test_a_score_screen_takes_nothing_back(video, after):
    video.clock._ticks.append(0.1)
    in_a_play(video)
    video.now += after
    before = video.gone
    assert before > 2
    video.clock.open_scoreboard(video.now)
    assert video.gone == before
    # Nothing was read on it yet, and it is no play.
    assert video.clock.gone(video.now + 5) == before


def missed_a_score_screen(video) -> None:
    after_a_play(video)
    video.field(0.125)


def before_the_full_play_clock(video) -> None:
    stopped(video, play_left=30)
    video.snap()
    video.clock.see_field(video.now, is_moving=False, is_over=False)


@pytest.mark.parametrize("pace", [0.35, 0.7, 1.4])
@pytest.mark.parametrize(
    "state",
    [
        pytest.param(lambda video: running(video, play_left=None), id="game clock"),
        pytest.param(stopped, id="play clock alone"),
        pytest.param(lambda video: running(video, play_left=40), id="both"),
        pytest.param(in_a_play, id="play"),
        pytest.param(before_the_full_play_clock, id="full play clock after the snap"),
        pytest.param(missed_a_score_screen, id="missed score screen"),
        pytest.param(
            lambda video: read_field(video, 1, 600, 20), id="clocks on the field"
        ),
    ],
)
def test_next_change_is_when_the_clocks_change(video, state, pace):
    video.clock._ticks.append(pace)
    # A play's seconds count half a second beyond its last frame.
    state(video)
    while state is in_a_play and video.clock.next_change(video.now, 600) is None:
        video.now += FRAME
        moving_frame(video)

    def numbers(now: float) -> tuple[int | None, ...]:
        clock = video.clock
        return clock.gone(now), clock.play_clock(now), clock.play_clock_in_play(now)

    # Each one from the last one on, as the app goes.
    now, changes = video.now, 0
    while (due := video.clock.next_change(now, 600)) is not None and changes < 50:
        assert due > now
        before = numbers(now)
        assert numbers(due - 0.001) == before
        assert numbers(due) != before
        assert numbers(due + 0.001) != before
        now, changes = due, changes + 1
    assert changes
    # And then nothing changes any more.
    if due is None:
        assert numbers(now + 1000) == numbers(now)


def test_the_earlier_of_two_changes_is_next(video):
    running(video, play_left=40)
    both = video.clock.next_change(video.now, 600)
    assert both == pytest.approx(video.now + FIRST_SECOND)
    # Only the game clock is read on the field, so its second starts from there.
    video.now += 0.25
    video.clock.see_field_clocks(600, None, video.now)
    assert video.clock.next_change(video.now, 600) == pytest.approx(both)
    assert video.clock.next_change(both, 600) == pytest.approx(video.now + FIELD_SECOND)


def kicked_off(video, moves_for: float = 0.5) -> None:
    """Show a frame of a kickoff, which has no play clock that could change."""
    video.open(Play.KICKOFF, play_left=None)
    video.leave(2.0)
    video.kick()
    moving_frame(video, moves_for)


def test_nothing_is_due(video):
    # Nothing was seen yet.
    assert video.clock.next_change(video.now, None) is None
    # A score screen is up, whose clocks are read.
    video.open()
    assert video.clock.next_change(video.now, 600) is None
    # The play clock is down to 0, and the game clock stands still.
    stopped(video)
    now = video.now + FIRST_SECOND + 11 * FIELD_SECOND
    assert video.clock.play_clock(now) == 0
    assert video.clock.next_change(now, 600) is None


@pytest.mark.parametrize(("left", "is_due"), [(1, True), (0, False)])
def test_nothing_is_due_at_0_00(video, left, is_due):
    video.clock._ticks.append(0.35)
    kicked_off(video)
    assert video.gone == 0
    assert (video.clock.next_change(video.now, left) is not None) is is_due


def test_a_game_clock_that_is_not_known_is_never_due(video):
    video.clock._ticks.append(0.35)
    in_a_play(video)
    # Only the play clock's full 40 is, which comes half a second after the snap.
    due = video.clock.next_change(video.now, None)
    assert due == pytest.approx(0.5 + video.now - FRAME, abs=FRAME)


@pytest.mark.parametrize(
    ("moves_for", "is_due"), [(0.35, True), (0.349, False), (0.351, True)]
)
def test_a_second_of_a_play_is_due_only_while_the_picture_moves(
    video, moves_for, is_due
):
    video.clock._ticks.append(0.35)
    kicked_off(video, moves_for)
    due = video.clock.next_change(video.now, 600)
    assert due == (pytest.approx(video.now + 0.35) if is_due else None)


def test_the_play_clock_ends_what_is_due_before_the_snap(video):
    running(video)
    # Down to 0, which ends the game clock's wait for the snap too.
    now = video.now + FIRST_SECOND + 11 * FIELD_SECOND + 0.01
    assert video.clock.play_clock(now) == 0
    assert video.clock.next_change(now, 600) is None
    assert video.clock.next_change(now - 0.02, 600) == pytest.approx(now - 0.01)
