"""The reader running its own clocks, on real frames and real clips."""

from dataclasses import replace
from functools import cache
from itertools import pairwise

import numpy as np
import pytest

from athc.scorebug.display import OVERTIME, Display, Play
from athc.scorebug.picture import Picture
from athc.scorebug.video import reader, scoreboard
from athc.scorebug.video.reader import PAUSED_AFTER, GameReader
from athc.scorebug.video.scoreboard import Score
from athc.scorebug.video.situation import (
    Situation,
    read_field_clock,
    read_play_clock,
    read_try,
)
from tests.unit.scorebug.conftest import (
    CLIP_FRAME,
    CLIP_PLACES,
    CLIP_STARTS,
    WHOLE,
    _read_clip,
    count_alone,
    with_a_play_clock,
    without_the_clock,
)

FRAME = 1 / 32  # a power of two adds up exactly


def time(minutes: int, seconds: int) -> int:
    return 60 * minutes + seconds


SEE_FIELD_CLOCKS = GameReader._see_field_clocks


class Watched:
    """What the reader said on each frame of a clip, with the field's clocks or alone."""

    def __init__(
        self,
        frames,
        place: Picture,
        *,
        twice: bool,
        field_clocks: bool,
        speed: float,
    ) -> None:
        self.game = GameReader()
        self.time: dict[int, int | None] = {}
        self.play_clock: dict[int, int | None] = {}
        self.after_snap: dict[int, bool] = {}
        now = [0.0]
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(reader.time, "monotonic", lambda: now[0])
            if not field_clocks:
                count_alone(patch)
            for number, frame in frames.items():
                now[0] = number * CLIP_FRAME / speed
                self.game.read(frame, place)
                if twice:
                    # The browser paints every frame of a video twice.
                    now[0] += CLIP_FRAME / 2
                    self.game.read(frame, place)
                self.time[number] = self.game.seconds_left
                self.play_clock[number] = self.game.play_clock
                self.after_snap[number] = self.game.after_snap

    def first_after_snap(self) -> list[int]:
        """Return each frame from which the ball counts as snapped."""
        numbers = sorted(self.after_snap)
        return [
            number
            for before, number in pairwise(numbers)
            if self.after_snap[number] and not self.after_snap[before]
        ]


@cache
def _watch(name: str, twice: bool, field_clocks: bool, speed: float) -> Watched:
    frames = dict(enumerate(_read_clip(name), CLIP_STARTS[name]))
    return Watched(
        frames,
        CLIP_PLACES.get(name, WHOLE),
        twice=twice,
        field_clocks=field_clocks,
        speed=speed,
    )


def watch(name: str, *, twice=False, field_clocks=False, speed=1.0) -> Watched:
    """Read a whole clip, frame by frame at 30 a second, or this many times as fast.

    Each way is read once.
    """
    return _watch(name, twice, field_clocks, speed)


# What our clocks must say on a frame of a clip: the time and the play clock. They are
# what the recording shows, by `tests/unit/scorebug/data/clips/README.md`. Where ours
# differ, it says why. From a snap on, the recording shows no clock. Ours takes 2 seconds
# off there.
TWO_PLAYS = [
    # Nothing was read yet: the 1st quarter, 15:00.
    (1235, time(15, 0), None),
    (1237, time(14, 50), 40),
    # 40 became 34 after an instant score screen.
    (1239, time(14, 50), 34),
    (1457, time(14, 50), 24),
    (1458, time(14, 48), None),
    (1594, time(14, 41), 40),
    (1655, time(14, 25), 24),
    # One more racing tick came as the screen closed, and then 6 seconds came off.
    (1660, time(14, 18), 17),
    (1830, time(14, 10), 9),
    (1831, time(14, 8), None),
]
TRY = [
    (8747, time(15, 0), None),
    (8748, time(7, 19), None),
    (8782, time(7, 19), None),
    (8961, time(7, 19), None),
    (8983, time(7, 19), None),
]
TWO_MINUTE_WARNING = [
    (56976, time(2, 31), 40),
    (57077, time(2, 3), 12),
    # The play clock was at 12, so nothing came off.
    (57078, time(2, 3), 12),
    (57135, time(2, 0), 9),
    # The referee: the count stops.
    (57140, time(2, 0), 40),
    (57152, time(2, 0), 40),
    (57154, time(2, 0), 34),
    (57342, time(2, 0), 25),
    (57343, time(1, 58), None),
]
TIME_OUT = [
    (32912, time(0, 8), 40),
    # It shows with less time than that on the game clock.
    (32953, time(0, 7), 39),
    # The time-out stops the game clock, and nothing comes off. The referee is up.
    (32954, time(0, 7), 40),
    (32996, time(0, 7), 40),
    # The second score screen.
    (32997, time(0, 7), 90),
    (33017, time(0, 7), 90),
    (33028, time(0, 7), 89),
    # It is cut to 40, and nothing comes off.
    (33029, time(0, 7), 40),
    (33044, time(0, 7), 39),
    (33202, time(0, 7), 32),
    (33203, time(0, 5), None),
]
NO_SCOREBOARD = [
    (36127, time(13, 50), 40),
    (36129, time(13, 50), 34),
    (36305, time(13, 50), 26),
    (36306, time(13, 48), None),
    # The report of the play, and the black frames after it. The play took 4 seconds, and
    # the game says 13:45 after it: it took 1 off at the snap, and ours 2.
    (36395, time(13, 44), 40),
    (36416, time(13, 44), 40),
    # Ours starts once the field was up for 0.35 seconds, from when it came up.
    (36428, time(13, 44), 34),
    (36433, time(13, 44), 33),
    (36596, time(13, 44), 26),
    (36597, time(13, 42), None),
]
CLIPS = [
    ("two_plays", TWO_PLAYS, [1458, 1831]),
    ("try", TRY, [8962]),
    ("two_minute_warning", TWO_MINUTE_WARNING, [57343]),
    ("time_out", TIME_OUT, [32691, 33203]),
    # The second snap is at 36597. No score screen told a new down in between, so the ball
    # still counts as snapped there.
    ("no_scoreboard", NO_SCOREBOARD, [36306]),
]


def check(watched: Watched, expected) -> None:
    for number, left, play_clock in expected:
        ours = watched.time[number], watched.play_clock[number]
        assert ours == (left, play_clock), number


@pytest.mark.parametrize(("name", "expected", "snaps"), CLIPS)
def test_runs_its_own_clocks_through_a_recording(name, expected, snaps):
    watched = watch(name)
    check(watched, expected)
    assert watched.first_after_snap() == snaps
    # Nothing told another speed than the game's own.
    assert watched.game.clock.pace == 0.7


def test_the_play_clock_starts_on_the_field_when_no_score_screen_came():
    # The field says 34 from 36417 on, and 33 from 36433 on. Ours waits for a score screen
    # until the field was up for more than 0.35 seconds, and then counts from its first
    # frame.
    seen = watch("no_scoreboard").play_clock
    assert {seen[number] for number in range(36395, 36428)} == {40}
    assert [seen[number] for number in (36428, 36431, 36433, 36437)] == [34, 34, 33, 33]
    assert seen[36596] == 26


def test_frames_painted_twice_change_nothing():
    name, expected, snaps = CLIPS[2]
    watched = watch(name, twice=True)
    check(watched, expected)
    assert watched.first_after_snap() == snaps


def test_a_try_takes_no_time_and_expects_its_kickoff():
    watched = watch("try")
    assert watched.game.play is Play.EXTRA_POINT
    assert watched.game.clock.kick_due
    assert {watched.time[number] for number in range(8748, 8984)} == {time(7, 19)}


def test_when_used_the_field_clocks_set_ours(clip):
    watched = watch("two_plays", field_clocks=True)
    frames_with_a_clock = 0
    for number, frame in clip("two_plays").items():
        on_field = read_field_clock(frame, WHOLE)
        if on_field is None:
            continue
        frames_with_a_clock += 1
        assert watched.time[number] == on_field, number
        play_clock = read_play_clock(frame, WHOLE)
        if play_clock is not None:
            assert watched.play_clock[number] == play_clock, number
    assert frames_with_a_clock > 300
    # The snaps are the same as with our clocks alone.
    assert watched.first_after_snap() == [1458, 1831]


@pytest.mark.parametrize(
    ("name", "snap"), [("try", 8962), ("two_minute_warning", 57343)]
)
def test_when_used_they_set_ours_in_the_other_recordings_too(clip, name, snap):
    watched = watch(name, field_clocks=True)
    frames_with_a_clock = 0
    for number, frame in clip(name).items():
        on_field = read_field_clock(frame, WHOLE)
        if on_field is not None:
            frames_with_a_clock += 1
            assert watched.time[number] == on_field, number
    assert frames_with_a_clock > 100
    assert watched.first_after_snap() == [snap]


@pytest.mark.parametrize(
    ("name", "first"), [("time_out", 33029), ("no_scoreboard", 36417)]
)
def test_when_used_both_are_right_from_the_first_frame_of_the_field(clip, name, first):
    # After a time-out, and where no score screen came.
    watched, place = watch(name, field_clocks=True), CLIP_PLACES[name]
    for number in range(first, first + 170):
        frame = clip(name)[number]
        on_field = read_field_clock(frame, place)
        assert on_field is not None, number
        assert watched.time[number] == on_field, number
        play_clock = read_play_clock(frame, place)
        if play_clock is not None:
            assert watched.play_clock[number] == play_clock, number


@pytest.mark.parametrize("speed", [0.5, 2.5, 3.0])
def test_the_field_clocks_tell_the_speed_of_a_recording(clip, speed):
    watched = watch("two_plays", field_clocks=True, speed=speed)
    assert watched.game.clock.pace == pytest.approx(0.7 / speed)
    # From a snap on ours go on at that speed: 14:10 came up at 1822, and two come off at
    # the snap at 1831.
    expected = {1830: (14, 10), 1831: (14, 8), 1842: (14, 8), 1843: (14, 7)}
    assert {n: watched.time[n] for n in expected} == {
        n: time(*left) for n, left in expected.items()
    }
    assert watched.first_after_snap() == [1458, 1831]


def shown_by(game: GameReader) -> Display:
    """Return what the overlay would show of a game."""
    display = game.display
    assert display is not None
    return display


def shown(seen: "Field") -> Display:
    return shown_by(seen.game)


def read_clip(game: GameReader, frames, numbers, monkeypatch, *, late=0.0) -> None:
    """Read some frames of a clip at 30 a second, this many seconds late."""
    now = [0.0]
    monkeypatch.setattr(reader.time, "monotonic", lambda: now[0])
    for number in numbers:
        now[0] = number * CLIP_FRAME + late
        game.read(frames[number], WHOLE)


def test_without_them_from_the_middle_on_ours_go_on_by_themselves(clip, monkeypatch):
    frames, game = clip("two_plays"), GameReader()
    read_clip(game, frames, range(1080, 1700), monkeypatch)
    assert (game.seconds_left, game.play_clock) == (time(14, 16), 15)
    count_alone(monkeypatch)
    # The last tick that was seen came at 1695, and ours come every 21 frames from there.
    # The recording's come at 1716, 1737, 1758, 1780, 1801 and 1822: a frame later at the
    # end.
    for number in range(1700, 1831):
        read_clip(game, frames, [number], monkeypatch)
        ticks = (number - 1695) // 21
        ours = game.seconds_left, game.play_clock
        assert ours == (time(14, 16) - ticks, 15 - ticks), number
    assert not game.after_snap
    read_clip(game, frames, [1831], monkeypatch)
    assert game.after_snap
    # Two come off 14:10 at the snap.
    assert game.seconds_left == time(14, 8)


def test_with_them_from_the_middle_on_ours_follow_at_once(clip, monkeypatch):
    frames, game = clip("two_plays"), GameReader()
    with pytest.MonkeyPatch.context() as patch:
        count_alone(patch)
        read_clip(game, frames, range(1080, 1700), monkeypatch)
    for number in range(1700, 1831):
        read_clip(game, frames, [number], monkeypatch)
        on_field = read_field_clock(frames[number], WHOLE)
        play_clock = read_play_clock(frames[number], WHOLE)
        assert on_field is not None and play_clock is not None, number
        assert (game.seconds_left, game.play_clock) == (on_field, play_clock), number
    assert not game.after_snap
    read_clip(game, frames, [1831], monkeypatch)
    assert game.after_snap


def test_after_a_rewind_there_is_no_play_clock_during_the_play(clip, monkeypatch):
    # From the play that began at 1831 back to before its snap, which is told once more.
    frames, game = clip("two_plays"), GameReader()
    read_clip(game, frames, range(1590, 1841), monkeypatch)
    assert game.after_snap
    for number in range(1800, 1859):
        read_clip(game, frames, [number], monkeypatch, late=41 * CLIP_FRAME)
        assert game.play_clock == read_play_clock(frames[number], WHOLE), number
    assert game.clock.is_counting


def test_after_a_rewind_the_quarter_still_shows(clip, monkeypatch):
    # From 14:10 back to 14:18, with no score screen in between.
    frames, game = clip("two_plays"), GameReader()
    read_clip(game, frames, range(1590, 1831), monkeypatch)
    assert (game.situation.quarter, game.seconds_left) == (1, time(14, 10))
    late = 170 * CLIP_FRAME
    for number in range(1660, 1831):
        read_clip(game, frames, [number], monkeypatch, late=late)
        assert game.situation.quarter == 1, number
        assert game.seconds_left == read_field_clock(frames[number], WHOLE), number


def test_the_field_clocks_are_not_used_before_a_score_is_known(clip, monkeypatch):
    # The field says 14:50. Nothing shows yet, and it may be the last game's.
    # It only tells that this is the field.
    game = GameReader()
    monkeypatch.setattr(reader, "read_play_clock", None)
    read_clip(game, clip("two_plays"), range(1239, 1301), monkeypatch)
    assert game.on_field
    assert game.display is None
    assert game.situation.seconds_left == time(15, 0)


def test_without_looking_away_the_same_gap_looks_like_a_snap(clip, monkeypatch):
    # Why the watcher says so when its window was out of sight. At 1840 the next play is
    # on, whose snap nobody saw.
    for looks_away in (True, False):
        frames, game = clip("two_plays"), GameReader()
        read_clip(game, frames, range(1230, 1301), monkeypatch)
        if looks_away:
            game.look_away()
        read_clip(game, frames, range(1840, 1842), monkeypatch)
        assert game.after_snap is not looks_away


def test_what_was_out_of_sight_is_not_compared_for_the_kick(field, frame):
    field.game.clock.expect_kick()
    field.field = frame("opening_kick_1")
    field.watch(1, is_moving=False)
    field.game.look_away()
    field.field = frame("opening_kick_2")
    field.watch(2 * FRAME, is_moving=False)
    assert field.game.clock.kick_due


def test_a_long_pause_before_the_snap_does_not_turn_the_quarter(clip, monkeypatch):
    # The video is paused at frame 1750, with the clock running at 14:14, and goes on
    # a quarter of an hour later. The play clock had 13 seconds left, so no more ran: that
    # is 14:01. At 0 it takes nothing off at the snap. The 27 frames of the play are 1.
    count_alone(monkeypatch)
    frames, game = clip("two_plays"), GameReader()
    read_clip(game, frames, range(1590, 1751), monkeypatch)
    assert game.seconds_left == time(14, 14)
    read_clip(game, frames, range(1751, 1859), monkeypatch, late=900)
    assert game.after_snap
    assert game.situation.quarter == 1
    assert game.seconds_left == time(14, 0)


def test_nothing_that_moves_during_a_pause_is_the_kick(field, frame):
    field.game.clock.expect_kick()
    field.field = frame("opening_kick_1")
    field.watch(1, is_moving=False)
    field.game.hold(True)
    field.field = frame("opening_kick_2")
    field.watch(1, is_moving=False)
    assert field.game.clock.kick_due
    # The kick itself, when the game goes on.
    field.game.hold(False)
    field.watch(FRAME, is_moving=False)
    assert not field.game.clock.kick_due


def test_after_a_moved_camera_the_picture_is_no_kick(field, frame):
    field.game.clock.expect_kick()
    field.field = frame("opening_kick_1")
    field.watch(1, is_moving=False)
    field.game.hold(True)
    field.field = frame("opening_kick_2")
    field.watch(1, is_moving=False)
    field.game.move_camera()
    field.game.hold(False)
    field.watch(FRAME, is_moving=False)
    # After any other pause that very picture may be the kick.
    assert field.game.clock.kick_due


class Field:
    """Real reading of single frames, with the time made up, and our clocks alone."""

    def __init__(self, monkeypatch, frame) -> None:
        self.now = 100.0
        self.scoreboard = frame("timeouts_3_1")  # 0:52 in the 4th, 1st & 10
        self.field = frame("gameplay")
        self.game = GameReader()
        # Whether a play is on, so that the field has no clock.
        self.is_playing = False
        monkeypatch.setattr(reader.time, "monotonic", lambda: self.now)
        count_alone(monkeypatch)

    def watch(self, seconds: float, *, is_moving=True) -> int | None:
        """Show the field for this long; return the time left on the display."""
        for number in range(round(seconds / FRAME)):
            self.now += FRAME
            if is_moving:
                self.field[180:200, 300:320] = number % 250
            has_clock = read_field_clock(self.field, WHOLE) is not None
            is_playing = self.is_playing and has_clock
            shown = without_the_clock(self.field) if is_playing else self.field
            self.game.read(shown, WHOLE)
            # Another page ends the play.
            self.is_playing = self.is_playing and self.game.on_field
        return self.game.seconds_left

    def snap(self) -> None:
        """Show the frame in which the ball is snapped."""
        self.is_playing = True
        self.watch(FRAME)

    def call_play(self, seconds: float = 2 * FRAME) -> None:
        """Show the score screen for this long."""
        self.is_playing = False
        for _ in range(round(seconds / FRAME)):
            self.now += FRAME
            self.game.read(self.scoreboard, WHOLE)


@pytest.fixture
def field(monkeypatch, frame):
    """A game with its score screen read, on the field before the snap."""
    field = Field(monkeypatch, frame)
    field.call_play()
    field.watch(1)
    return field


def test_display_starts_in_the_1st_quarter_at_15_minutes(monkeypatch, frame):
    seen = Field(monkeypatch, frame)
    assert (seen.game.situation.quarter, seen.game.seconds_left) == (1, 900)
    # Without a score there is nothing to show yet.
    assert seen.game.display is None


def test_display_has_what_the_score_screen_says(field):
    display = field.game.display
    assert display is not None
    assert (display.quarter, display.seconds_left) == (4, time(0, 52))
    # Its play clock says 90, right after a time-out: 40 on the field, and 39 a second
    # later.
    assert display.play_clock == 39


def test_display_waits_for_the_snap_after_an_instant_score_screen(field):
    assert field.watch(10) == time(0, 52)
    field.snap()
    # Two seconds come off at the snap.
    assert field.watch(0.6875) == time(0, 50)
    assert field.watch(FRAME) == time(0, 49)
    assert field.watch(2.125) == time(0, 46)


def test_display_has_a_play_clock_from_the_score_screen(monkeypatch, frame):
    seen = Field(monkeypatch, frame)
    seen.scoreboard = frame("final_28_14")  # 0:05 and a play clock of 39
    seen.call_play()
    assert seen.game.play_clock == 39
    seen.watch(FRAME)
    # Six seconds came off as the score screen went away.
    assert shown(seen).play_clock == 33
    seen.watch(0.71875)
    assert shown(seen).play_clock == 32
    assert shown(seen).seconds_left == time(0, 5)
    seen.snap()
    assert shown(seen).play_clock is None


def listen(monkeypatch, clock, *names) -> list[str]:
    """Return a list that gets the name of each of these that the clock is told."""
    told = []

    def listening(name, tell):
        def heard(*what, **more):
            told.append(name)
            return tell(*what, **more)

        return heard

    for name in names:
        monkeypatch.setattr(clock, name, listening(name, getattr(clock, name)))
    return told


PICKS = "open_scoreboard", "see_scoreboard", "pick_play", "unpick_play"


def test_tells_the_clock_once_that_the_offense_has_picked(monkeypatch, frame):
    # On this score screen of a try the visitors, who have the ball, have called.
    seen = Field(monkeypatch, frame)
    told = listen(monkeypatch, seen.game.clock, *PICKS)
    seen.scoreboard = frame("extra_point_6_0")
    seen.call_play(2)
    # First the number of the same frame.
    without = [each for each in told if each != "unpick_play"]
    assert without[:3] == ["open_scoreboard", "see_scoreboard", "pick_play"]
    assert told.count("pick_play") == 1


def test_tells_the_clock_that_the_button_is_lit_again(field, frame, monkeypatch):
    field.scoreboard = frame("extra_point_6_0")
    field.call_play()
    told = listen(monkeypatch, field.game.clock, *PICKS)
    field.scoreboard = frame("timeouts_3_1")
    field.call_play()
    # It is the same score screen.
    assert "open_scoreboard" not in told
    assert "unpick_play" in told
    assert "pick_play" not in told
    # Dark once more, it is another pick.
    field.scoreboard = frame("extra_point_6_0")
    field.call_play()
    assert told.count("pick_play") == 1


def test_every_score_screen_starts_with_no_pick(monkeypatch, frame):
    seen = Field(monkeypatch, frame)
    told = listen(monkeypatch, seen.game.clock, *PICKS)
    seen.scoreboard = frame("extra_point_6_0")
    for screens in (1, 2):
        seen.call_play(1)
        assert told.count("pick_play") == screens
        seen.watch(1)


@pytest.mark.parametrize(("closed", "left"), [(83, 40), (41, 35)])
def test_after_a_time_out_the_play_clock_is_cut_to_40(monkeypatch, frame, closed, left):
    seen = Field(monkeypatch, frame)
    empty = frame("late_seconds_14_41")
    for number in (90, 89, closed):
        seen.scoreboard = with_a_play_clock(empty, number)
        seen.call_play(FRAME)
        assert shown(seen).play_clock == number
    # The offense picked right before the score screen went away.
    seen.watch(FRAME)
    assert shown(seen).play_clock == left


@pytest.mark.parametrize(
    "board",
    [
        # The play clock's box is empty on both frames of this score screen.
        "time_out_empty_box",
        # Nothing of it could be read, or the browser skipped it.
        "garbled_scoreboard",
        None,
    ],
)
def test_after_the_referee_the_play_clock_stands_at_40(field, frame, board):
    playing = field.field
    # What he is up for does not matter, not even a time-out.
    field.field = frame("referee_on_black")
    field.watch(1, is_moving=False)
    assert shown(field).play_clock == 40
    field.field = frame("blank")
    field.watch(2 * FRAME, is_moving=False)
    if board is not None:
        field.scoreboard = frame(board)
        field.call_play()
        assert shown(field).play_clock == 40
        field.field = frame("blank")
        field.watch(2 * FRAME, is_moving=False)
        assert shown(field).play_clock == 40
    field.field = playing
    field.watch(FRAME)
    if board is None:
        assert shown(field).play_clock == 40
        field.watch(0.375)
    assert shown(field).play_clock == 34
    # The next play is an ordinary one.
    field.snap()
    field.field = frame("play_report")
    field.watch(1)
    assert shown(field).play_clock == 40


def test_a_score_screen_that_gives_way_to_the_referee_takes_nothing_off(
    monkeypatch, frame
):
    seen = Field(monkeypatch, frame)
    seen.scoreboard = frame("final_28_14")  # 0:05 and a play clock of 39
    seen.call_play()
    clock = seen.game.clock
    # As if its game clock ran, with more time than the play clock. In the 1st quarter,
    # as the 6 seconds would come off there if the referee did not follow.
    for left in (61, 60):
        seen.now += 0.5
        clock.see_scoreboard(Play.NORMAL, left, 39, seen.now, quarter=1)
    seen.game.situation.seconds_left = 60
    for name in ("blank", "two_minute_warning_on_black", "blank"):
        seen.field = frame(name)
        seen.watch(0.5, is_moving=False)
        assert seen.game.seconds_left == 60, name
    # No score screen follows, so the play clock waits a moment and starts at 34.
    seen.field = frame("gameplay")
    assert seen.watch(FRAME) == 60
    assert seen.game.play_clock == 40
    assert seen.watch(0.375) == 60
    assert seen.game.play_clock == 34
    assert seen.watch(5) == 60


def test_a_score_screen_that_is_drawn_again_after_black_is_the_same_one(
    monkeypatch, frame
):
    # As in 48W2, from 2724.67 s on: the same plays, and the clocks go on.
    seen = Field(monkeypatch, frame)
    names = "open_scoreboard", "leave_scoreboard"
    told = listen(monkeypatch, seen.game.clock, *names)
    seen.scoreboard = frame("final_28_14")
    seen.call_play(0.5)
    playing, seen.field = seen.field, frame("blank")
    seen.watch(FRAME, is_moving=False)
    assert seen.game.on_scoreboard
    seen.call_play()
    assert told == ["open_scoreboard"]
    seen.watch(FRAME, is_moving=False)
    seen.field = playing
    seen.watch(FRAME)
    assert told == ["open_scoreboard", "leave_scoreboard"]
    assert not seen.game.on_scoreboard


@pytest.mark.parametrize("name", ["referee_on_black", "toss_heads_tails", "gameplay"])
def test_after_any_other_screen_a_score_screen_is_a_new_one(monkeypatch, frame, name):
    seen = Field(monkeypatch, frame)
    told = listen(monkeypatch, seen.game.clock, "open_scoreboard")
    seen.call_play()
    for between in (name, "blank"):
        seen.field = frame(between)
        seen.watch(FRAME, is_moving=False)
        assert not seen.game.on_scoreboard, between
    seen.call_play()
    assert told == ["open_scoreboard"] * 2


def test_the_black_frames_after_a_score_screen_are_no_part_of_it(monkeypatch, frame):
    # A quick one, whose clock ticked. With the black frames it would not be quick.
    seen = Field(monkeypatch, frame)
    seen.scoreboard = frame("final_28_14")
    seen.call_play(FRAME)
    seen.game.clock.see_scoreboard(Play.NORMAL, 60, 39, seen.now)
    seen.now += 0.25
    seen.game.clock.see_scoreboard(Play.NORMAL, 59, 38, seen.now)
    seen.game.situation.seconds_left = 59
    playing, seen.field = seen.field, frame("blank")
    seen.watch(0.25, is_moving=False)
    # What comes off shows with the field. Both clocks run from the black frames on.
    assert seen.game.play_clock == 38
    seen.field = playing
    seen.watch(FRAME)
    assert not seen.game.clock.is_running
    assert seen.game.play_clock == 32
    # The first second ends 0.5 after the first black frame.
    seen.watch(0.21875)
    assert seen.game.play_clock == 32
    seen.watch(FRAME)
    assert seen.game.play_clock == 31


def test_a_game_clock_with_less_time_leaves_the_play_clock(monkeypatch, frame):
    seen = Field(monkeypatch, frame)
    seen.scoreboard = frame("final_28_14")  # 0:05 and a play clock of 39
    seen.call_play()
    # The game clock stands still.
    assert shown(seen).play_clock == 39
    # As if this score screen had said 0:06 before.
    clock = seen.game.clock
    clock.see_scoreboard(Play.NORMAL, 6, 39, seen.now, quarter=4)
    seen.now += 0.5
    clock.see_scoreboard(Play.NORMAL, 5, 39, seen.now, quarter=4)
    assert (shown(seen).seconds_left, shown(seen).play_clock) == (5, 39)
    # The game clock runs on the field too, and during the play. So late in the 4th
    # quarter no seconds come off the play clock.
    seen.watch(FRAME)
    assert clock.is_running
    assert shown(seen).play_clock == 39
    seen.snap()
    seen.watch(1)
    assert shown(seen).play_clock_in_play == 40


def test_in_a_recording_the_play_clock_stops_at_the_snap_and_then_is_full(
    clip, monkeypatch
):
    frames, game = clip("two_plays"), GameReader()
    read_clip(game, frames, range(1080, 1458), monkeypatch)
    left = game.play_clock
    assert left is not None and not game.after_snap
    seen = {}
    for number in range(1458, 1520):
        read_clip(game, frames, [number], monkeypatch)
        assert game.play_clock is None, number
        seen[number] = shown_by(game).play_clock_in_play
    # A second is 30 frames.
    assert {seen[number] for number in range(1458, 1488)} == {left}
    assert {seen[number] for number in range(1489, 1520)} == {40}


@pytest.mark.parametrize(("name", "on_field"), [("gameplay", True), ("blank", False)])
def test_tells_the_clock_whether_it_is_the_field(
    field, frame, monkeypatch, name, on_field
):
    told, see_field = [], field.game.clock.see_field

    def listen(now, **what):
        told.append(what["on_field"])
        see_field(now, **what)

    monkeypatch.setattr(field.game.clock, "see_field", listen)
    field.field = frame(name)
    field.watch(3 * FRAME)
    assert told == [on_field] * 3


def test_the_play_clock_is_full_from_the_end_of_a_play(field, frame):
    field.snap()
    field.watch(1)
    assert field.game.play_clock is None
    before, field.field = field.field, frame("referee")
    field.watch(2)
    assert shown(field).play_clock == 40
    # The browser skipped the score screen, and the field is up.
    field.field = before
    field.watch(FRAME)
    assert shown(field).play_clock == 40
    field.watch(0.75)
    assert shown(field).play_clock == 33


class Rundown(Field):
    """A score screen whose game clock goes down by one every 62.5 ms."""

    def __init__(self, monkeypatch, frame, left: int) -> None:
        super().__init__(monkeypatch, frame)
        # In the 4th quarter the home team has the ball and is 14 points behind.
        self.scoreboard = frame("final_28_14")
        self.left = left
        # What cannot be read on it.
        self.unread: dict[str, None] = {}
        read = reader.read_situation
        monkeypatch.setattr(
            reader,
            "read_situation",
            lambda strip: replace(read(strip), seconds_left=self.left, **self.unread),
        )

    def run(self, seconds: int) -> None:
        for _ in range(seconds):
            self.left -= 1
            # A strip that changes is read again.
            self.scoreboard[250, 5] = self.left % 250
            self.call_play(0.0625)


def test_near_the_two_minute_warning_less_comes_off(monkeypatch, frame):
    # In the 4th quarter, from 2:22 to 2:14 with 39 on the play clock. The quarter of
    # the score screen before counts, as this one's cannot be read.
    seen = Rundown(monkeypatch, frame, time(2, 22))
    seen.call_play()
    seen.watch(1)
    seen.unread = {"quarter": None}
    seen.call_play()
    seen.run(8)
    assert (seen.game.seconds_left, seen.game.play_clock) == (time(2, 14), 39)
    seen.watch(FRAME)
    assert (seen.game.seconds_left, seen.game.play_clock) == (time(2, 12), 37)


def without_its_clock(board: np.ndarray) -> np.ndarray:
    """Return a score screen with its game clock painted over."""
    board = board.copy()
    clock = board[236:262, 380:475]
    clock[:] = np.median(clock.reshape(-1, 3), axis=0)
    return board


def test_a_score_screen_with_no_clear_clock_keeps_our_time(field, frame):
    # Two at the snap, and three for the play.
    field.snap()
    assert field.watch(2.125) == time(0, 47)
    field.scoreboard = without_its_clock(frame("timeouts_3_1"))
    field.call_play()
    assert field.game.play_calling
    assert field.game.score.score is not None
    assert field.game.seconds_left == time(0, 47)
    # The count starts over from there: two at the snap, and one for the play.
    field.watch(1)
    field.snap()
    assert field.watch(0.71875) == time(0, 44)


def test_display_waits_while_the_video_is_paused_during_a_play(field):
    field.snap()
    assert field.watch(1) == time(0, 49)
    # The first half a second of the pause still counts, which makes 1.47 in all.
    assert PAUSED_AFTER == 0.5
    assert field.watch(60, is_moving=False) == time(0, 48)


@pytest.mark.parametrize(("left", "after"), [(2, 0), (1, 0)])
def test_the_two_seconds_at_the_snap_never_go_below_zero(field, left, after):
    field.game.situation.seconds_left = left
    field.snap()
    assert field.game.seconds_left == after


def test_display_stops_when_the_play_is_over(field, frame):
    field.snap()
    assert field.watch(1) == time(0, 49)
    field.field = frame("referee")
    field.watch(FRAME)
    field.field = np.roll(field.field, 3, axis=0)
    assert field.watch(3) == time(0, 49)


def at_zero(field) -> None:
    """Play until our clock is at 0:00, in the 4th quarter."""
    field.game.situation.seconds_left = 2
    field.snap()
    assert field.watch(3) == 0
    assert field.game.situation.quarter == 4


def test_the_clock_stays_at_zero_until_the_play_is_over(field):
    at_zero(field)
    assert field.watch(30) == 0
    assert field.game.situation.quarter == 4


@pytest.mark.parametrize("name", ["referee", "play_report", "halftime"])
def test_the_end_of_a_play_at_zero_turns_the_quarter(field, frame, name):
    at_zero(field)
    field.field = frame(name)
    field.watch(FRAME)
    assert (field.game.situation.quarter, field.game.seconds_left) == (OVERTIME, 900)


def test_the_quarter_turns_once_for_the_same_zero(field, frame):
    at_zero(field)
    field.game.situation.quarter = 2
    # The referee, the field again, the report, and the field once more.
    for name in ("referee", "gameplay", "play_report", "gameplay"):
        field.field = frame(name)
        field.watch(1)
    assert (field.game.situation.quarter, field.game.seconds_left) == (3, 900)


def test_a_field_clock_still_at_zero_does_not_reach_the_next_quarter(
    field, frame, monkeypatch
):
    at_zero(field)
    field.game.situation.quarter = 2
    monkeypatch.setattr(GameReader, "_see_field_clocks", SEE_FIELD_CLOCKS)
    monkeypatch.setattr(reader, "read_field_clock", lambda *_: 0)
    monkeypatch.setattr(reader, "read_play_clock", lambda *_: None)
    for name in ("referee", "gameplay", "play_report", "gameplay"):
        field.field = frame(name)
        field.watch(1)
        assert (field.game.situation.quarter, field.game.seconds_left) == (3, 900)


def test_a_try_after_the_last_play_leads_to_the_same_quarter(field, frame):
    at_zero(field)
    field.game.situation.quarter = 2
    field.field = frame("referee")
    field.watch(1)
    assert (field.game.situation.quarter, field.game.seconds_left) == (3, 900)
    # The try's score screen says 0:00 and the 2nd quarter again.
    field.game.situation.update(Situation(2, 0, 3, 3))
    field.game.clock.see_scoreboard(Play.EXTRA_POINT, 0, None, field.now)
    field.field = frame("gameplay")
    field.watch(1)
    assert (field.game.situation.quarter, field.game.seconds_left) == (2, 0)
    field.field = frame("try_report")
    field.watch(1)
    assert (field.game.situation.quarter, field.game.seconds_left) == (3, 900)


def test_a_play_that_ends_above_zero_turns_nothing(field, frame):
    # Two at the snap, and three for the play.
    field.game.situation.seconds_left = 7
    field.snap()
    field.watch(2.125)
    field.field = frame("referee")
    field.watch(1)
    assert (field.game.situation.quarter, field.game.seconds_left) == (4, 2)


def test_display_waits_during_extra_points_only(field, frame):
    # A two-point play takes no time either.
    field.scoreboard = frame("extra_point_13_6")
    # Even if the screen comes twice, and so without a new score.
    for _ in range(2):
        field.call_play()
        field.watch(1)
    assert field.game.seconds_left == time(9, 46)
    field.snap()
    assert field.watch(3) == time(9, 46)


def test_display_counts_on_though_the_down_cannot_be_read(field, frame):
    # Such a scoreboard is no kickoff, whose count would wait for the kick.
    field.scoreboard = frame("unread_down_28_14")
    field.call_play()
    field.watch(1)
    assert field.game.situation.down is None
    before = field.game.seconds_left
    # Two at the snap, and four for the play.
    field.snap()
    assert before - field.watch(3) == 6


@pytest.mark.parametrize(
    ("name", "play"),
    [
        ("one_frame_7_0", Play.KICKOFF),
        ("two_point_18_12", Play.TWO_POINT),
        # The team without the ball has pressed its own button.
        ("try_defense_18_20", Play.EXTRA_POINT),
    ],
)
def test_display_says_what_kind_of_play_comes(field, frame, name, play):
    field.scoreboard = frame(name)
    field.call_play()
    assert field.game.display is not None
    assert field.game.display.play is play
    # It stays so through the play, until the next scoreboard.
    field.watch(1)
    field.snap()
    field.watch(1)
    assert field.game.display.play is play


@pytest.mark.parametrize(
    ("read", "nickname", "shown"),
    [
        ("New York A", "", ("New York", "jets")),
        ("New York N", "", ("New York", "giants")),
        # The stadium screen has told the nickname.
        ("New York A", "titans", ("New York", "titans")),
        ("New York", "", ("New York", "")),
        ("New York", "jets", ("New York", "jets")),
    ],
)
def test_display_shows_both_new_yorks_without_their_letter(read, nickname, shown):
    game = GameReader()
    game.score.update(Score(0, 0))
    for name in (game.away_name, game.home_name):
        name.settle(read)
    game.away_nickname = game.home_nickname = nickname
    display = game.display
    assert display is not None
    assert (display.away_name, display.away_nickname) == shown
    assert (display.home_name, display.home_nickname) == shown


def test_a_name_that_cannot_be_read_shows_as_visitor_or_home(frame):
    screen = frame("final_28_14")
    # Where both names are on it.
    for top in (218, 257):
        screen[top : top + 22, 6:116] = 60
    game = GameReader()
    game.read(screen, WHOLE)
    assert str(game.display) == "Visitor 28, Home 14"


def test_display_forgets_a_kick_at_the_next_scoreboard(field, frame):
    field.scoreboard = frame("one_frame_7_0")
    field.call_play()
    field.watch(1)
    field.scoreboard = frame("timeouts_3_1")
    field.call_play()
    assert field.game.display is not None
    assert field.game.display.play is Play.NORMAL


def kind_of_play(field, scoreboard) -> Play:
    """Show a score screen; return what the display takes the next play for."""
    field.scoreboard = scoreboard
    field.call_play()
    assert field.game.display is not None
    return field.game.display.play


def test_display_follows_the_button_for_two_point_plays(field, frame):
    # One score screen of Giants @ Jaguars, before 13 to 6 became 15 to 6: first with
    # the kicks, then with the button pressed, then with the two-point plays.
    assert kind_of_play(field, frame("try_kicks_13_6")) is Play.EXTRA_POINT
    assert kind_of_play(field, frame("try_pressed_13_6")) is Play.EXTRA_POINT
    assert kind_of_play(field, frame("extra_point_13_6")) is Play.TWO_POINT
    # It stays so through the play.
    field.watch(1)
    field.snap()
    field.watch(1)
    assert field.game.display is not None
    assert field.game.display.play is Play.TWO_POINT


def test_display_follows_the_button_back_to_the_kicks(field, frame):
    assert kind_of_play(field, frame("extra_point_13_6")) is Play.TWO_POINT
    assert kind_of_play(field, frame("try_pressed_13_6")) is Play.TWO_POINT
    assert kind_of_play(field, frame("try_kicks_13_6")) is Play.EXTRA_POINT


def test_display_sees_the_button_change_while_the_scoreboard_does_not(field, frame):
    kicks = frame("try_kicks_13_6")
    two_point = kicks.copy()
    two_point[75:105, 240:370] = frame("extra_point_13_6")[75:105, 240:370]
    assert kind_of_play(field, kicks) is Play.EXTRA_POINT
    assert kind_of_play(field, two_point) is Play.TWO_POINT


def test_display_sees_the_button_while_the_score_cannot_be_read(field, frame):
    # As in a noisy stream: the score of a try's screen is read once, and then no more,
    # on frames that all differ.
    assert kind_of_play(field, frame("try_kicks_13_6")) is Play.EXTRA_POINT
    # Without one team's points of each quarter, nothing adds up to its total.
    for top, bottom in ((226, 238), (257, 271)):
        two_point = frame("extra_point_13_6")
        points = two_point[top:bottom, 160:275]
        points[:] = np.median(points.reshape(-1, 3), axis=0)
        aligned = scoreboard.align(scoreboard.cut_strip(two_point, WHOLE), WHOLE)
        assert aligned is not None
        assert scoreboard.read_score(scoreboard.cut_strip(two_point, aligned)) is None
        field.now += FRAME
        field.game.read(two_point, WHOLE)
    assert field.game.display is not None
    assert field.game.display.play is Play.TWO_POINT


def test_display_sees_the_button_where_the_scoreboard_puts_it(field, frame):
    # The game was found five pixels too low. The scoreboard's labels correct that, and
    # the button is only found from the corrected place, here with the same scoreboard.
    too_low = Picture(0, 5, 1)
    kicks = frame("try_kicks_13_6")
    two_point = kicks.copy()
    two_point[75:105, 240:370] = frame("extra_point_13_6")[75:105, 240:370]
    assert read_try(two_point, too_low, True) is None
    for screen, play in ((kicks, Play.EXTRA_POINT), (two_point, Play.TWO_POINT)):
        for _ in range(2):
            field.now += FRAME
            field.game.read(screen, too_low)
        assert field.game.display is not None
        assert field.game.display.play is play


def test_display_starts_every_try_as_an_extra_point(field, frame):
    # The last screen was for two-point plays, or had the button of an ordinary play,
    # which says the same. Neither counts on a new screen whose button is not clear.
    for before in ("extra_point_13_6", "timeouts_3_1"):
        kind_of_play(field, frame(before))
        field.watch(1)
        assert kind_of_play(field, frame("try_pressed_13_6")) is Play.EXTRA_POINT


def with_the_field_clock(image: np.ndarray, clock: np.ndarray) -> np.ndarray:
    """Return a frame with the clock of another frame on its field."""
    image = image.copy()
    image[418:456, 40:138] = clock[418:456, 40:138]
    return image


def on_the_field(frame, name: str) -> np.ndarray:
    """Return a frame of the field as it is at the beginning of a play: with its clock."""
    return with_the_field_clock(frame(name), frame("gameplay"))


def run_up(field, frame, left: int, quarter: int = 1) -> None:
    """Show a kickoff until the kicker runs up."""
    field.scoreboard = frame("one_frame_7_0")
    field.call_play()
    field.field = on_the_field(frame, "kick_1")
    field.watch(FRAME)
    field.field = frame("kick_1")
    field.game.situation.seconds_left = left
    field.game.situation.quarter = quarter
    field.watch(2)


def test_display_counts_a_kickoff_from_the_kick(field, frame):
    run_up(field, frame, 420)
    assert field.watch(3) == 420
    # The camera cuts to the far end of the field.
    field.field = frame("kick_2")
    assert field.watch(0.6875) == 420
    assert field.watch(2 * FRAME) == 419


def test_the_run_up_starts_no_clock_and_is_no_snap(field, frame):
    # The clock leaves the field about two seconds before the kick.
    run_up(field, frame, 420)
    assert field.watch(3) == 420
    assert field.game.clock.kick_due
    assert not field.game.after_snap
    field.field = frame("kick_2")
    field.watch(FRAME)
    assert field.game.after_snap


def test_display_takes_nothing_after_the_play_for_a_kick(field, frame):
    run_up(field, frame, 420)
    field.field = frame("referee")
    field.watch(FRAME)
    # A replay, or the crowd.
    field.field = on_the_field(frame, "kick_2")
    assert field.watch(3) == 420


def test_nothing_on_a_try_is_a_kick(field, frame):
    field.scoreboard = frame("try_kicks_13_6")
    field.call_play()
    for name in ("kick_1", "kick_2", "referee", "kick_1", "try_report", "kick_2"):
        is_field = name.startswith("kick")
        field.field = on_the_field(frame, name) if is_field else frame(name)
        field.watch(2 * FRAME, is_moving=False)
        assert field.game.on_field is is_field
    # Only the last pair is two field frames in a row after the try, and they are alike.
    assert field.game.clock.kick_due
    assert field.game.seconds_left == field.game.situation.seconds_left


@pytest.mark.parametrize(
    "between",
    [
        "blank",
        "garbled_scoreboard",
        # The referee on a black screen, at a timeout.
        "referee_on_black",
    ],
)
def test_what_is_not_the_field_is_never_compared(field, frame, between):
    field.game.clock.expect_kick()
    kickoff = on_the_field(frame, "after_try_kick_1")
    for image in (kickoff, frame(between), kickoff):
        field.field = image
        field.watch(2 * FRAME, is_moving=False)
    assert field.game.on_field
    assert field.game.clock.kick_due


def test_a_frame_with_the_field_clock_can_be_the_kick(field, frame):
    # The clock on the field no longer says that a frame is not the kick.
    before, kick = (
        with_the_field_clock(frame(name), frame("gameplay"))
        for name in ("kick_1", "kick_2")
    )
    assert read_field_clock(before, WHOLE) == read_field_clock(kick, WHOLE) == 900
    field.game.clock.expect_kick()
    field.field = before
    field.watch(1, is_moving=False)
    assert field.game.clock.kick_due
    field.field = kick
    field.watch(FRAME, is_moving=False)
    assert not field.game.clock.kick_due


def test_a_kick_is_found_on_a_snowy_field(field, frame):
    # In snow the field is as gray as a score screen, and is still the field.
    field.game.clock.expect_kick()
    field.field = frame("snow_kick_1")
    field.watch(2 * FRAME, is_moving=False)
    assert field.game.clock.kick_due
    field.field = frame("snow_kick_2")
    field.watch(FRAME, is_moving=False)
    assert not field.game.clock.kick_due


@pytest.mark.parametrize("left", [120, 121])
def test_display_counts_a_late_kickoff_five_seconds_after_the_kick(field, frame, left):
    run_up(field, frame, left, quarter=2)
    field.field = frame("kick_2")
    late = left == 120
    # A game second takes 0.7, so five of them take 3.5.
    assert field.watch(0.75) == left - (0 if late else 1)
    assert field.watch(3.5) == left - (1 if late else 6)


def test_display_has_overtime_from_a_real_scoreboard(monkeypatch, frame):
    seen = Field(monkeypatch, frame)
    seen.scoreboard = frame("overtime_1st_down")
    seen.call_play()
    display = seen.game.display
    assert display is not None
    assert (display.away_points, display.home_points) == (24, 24)
    assert (display.quarter, display.seconds_left, display.down) == (OVERTIME, 888, 1)
    assert seen.game.situation.is_two_minute_time is False


def test_the_snap_counts_until_the_next_score_screen(field, frame):
    field.snap()
    field.watch(1)
    before, field.field = field.field, frame("play_report")
    field.watch(2)
    assert field.game.after_snap
    # The field alone does not tell the new down: it also shows between the referee,
    # the report and the score screen.
    field.field = before
    field.watch(2)
    assert field.game.after_snap
    field.call_play()
    assert not field.game.after_snap


def test_a_half_drawn_scoreboard_does_not_tell_the_new_down(field, frame):
    field.snap()
    field.watch(1)
    field.scoreboard = frame("half_drawn_7_3")
    field.call_play()
    assert field.game.play_calling
    assert field.game.after_snap
    field.scoreboard = frame("timeouts_3_1")
    field.call_play()
    assert not field.game.after_snap


def test_a_half_drawn_scoreboard_changes_no_clock(field, frame):
    field.snap()
    before = field.watch(2.125)
    field.scoreboard = frame("half_drawn_7_3")
    field.call_play(1)
    field.watch(1)
    # The play went on meanwhile: half a second for the gap, and the second after.
    assert field.game.seconds_left == before - 2
    # It was 34 as the score screen went away.
    assert field.game.play_clock == 33


def not_rendered(board: np.ndarray) -> np.ndarray:
    """Return a score screen of which the scoreboard's words and numbers are missing."""
    board = board.copy()
    strip = board[222:276, 10:600]
    strip[:] = np.median(strip.reshape(-1, 3), axis=0)
    assert scoreboard.align(scoreboard.cut_strip(board, WHOLE), WHOLE) is None
    return board


def test_a_scoreboard_that_did_not_render_is_no_field(field, frame):
    # The end of a play, and then its score screen without anything to read.
    before = shown(field)
    field.snap()
    field.watch(2.125)
    field.field, playing = frame("referee"), field.field
    field.watch(1)
    left = field.game.seconds_left
    field.scoreboard = not_rendered(frame("garbled_scoreboard"))
    field.call_play(1)
    assert field.game.play_calling
    assert not field.game.scoreboard_rendered
    assert not field.game.on_field
    assert field.game.after_snap
    display = shown(field)
    assert str(display) == str(before)
    assert (display.down, display.to_go) == (before.down, before.to_go)
    assert (display.seconds_left, display.play_clock) == (left, 40)
    # On the field the play clock runs, and the game clock stays stopped.
    field.field = playing
    field.watch(FRAME)
    assert not field.game.play_calling
    assert field.game.after_snap
    assert field.game.play_clock == 34
    field.watch(2.125)
    assert (field.game.seconds_left, field.game.play_clock) == (left, 31)


def test_a_scoreboard_that_renders_late_is_the_same_score_screen(
    field, frame, monkeypatch
):
    field.snap()
    field.watch(1)
    names = "open_scoreboard", "leave_scoreboard"
    told = listen(monkeypatch, field.game.clock, *names)
    field.scoreboard = not_rendered(frame("final_28_14"))
    field.call_play(FRAME)
    field.scoreboard = frame("final_28_14")
    field.call_play(FRAME)
    assert field.game.scoreboard_rendered
    assert not field.game.after_snap
    assert (field.game.seconds_left, field.game.play_clock) == (time(0, 5), 39)
    # Something lies over its words for a while.
    field.scoreboard = not_rendered(frame("final_28_14"))
    field.call_play(1)
    assert field.game.play_calling
    assert not field.game.scoreboard_rendered
    assert (field.game.seconds_left, field.game.play_clock) == (time(0, 5), 39)
    assert told == ["open_scoreboard"]
    field.watch(FRAME)
    assert told == ["open_scoreboard", "leave_scoreboard"]
    assert not field.game.play_calling
    assert field.game.play_clock == 33


def test_the_plays_of_a_scoreboard_can_come_after_its_strip(field, frame):
    # The strip is the same on both frames.
    whole = not_rendered(frame("timeouts_3_1"))
    field.scoreboard = whole.copy()
    field.scoreboard[290:384] = 0
    field.call_play(FRAME)
    assert not field.game.play_calling
    field.scoreboard = whole
    field.call_play(FRAME)
    assert field.game.play_calling
    # And they can go before it.
    field.scoreboard = whole.copy()
    field.scoreboard[290:384] = 0
    field.call_play(FRAME)
    assert not field.game.play_calling


def test_a_scoreboard_that_did_not_render_tells_nothing_of_the_play(field, frame):
    assert kind_of_play(field, frame("extra_point_13_6")) is Play.TWO_POINT
    field.watch(1)
    assert kind_of_play(field, not_rendered(frame("timeouts_3_1"))) is Play.TWO_POINT
    # The next one that is read does.
    assert kind_of_play(field, frame("try_pressed_13_6")) is Play.EXTRA_POINT


@pytest.fixture
def after_report(field, frame):
    """The field right after the report of a play went away."""
    field.snap()
    field.watch(1)
    assert not field.game.report_up
    before, field.field = field.field, frame("play_report")
    field.watch(3)
    assert field.game.report_up
    # A paused video sends no frames, and the report is still there.
    field.now += 60
    assert field.game.report_up
    field.field = before
    field.watch(FRAME)
    return field


def test_the_report_counts_until_the_game_goes_on(after_report):
    after_report.now += 3600
    assert after_report.game.report_up
    # The field, such as the rest of the play, changes nothing.
    after_report.watch(1)
    assert after_report.game.report_up


def test_the_report_is_over_at_the_next_score_screen(after_report):
    assert after_report.game.report_up
    after_report.call_play()
    assert not after_report.game.report_up


def test_knows_an_injury_message_for_as_long_as_it_is_up(field, frame):
    assert not field.game.injury_up
    before, field.field = field.field, frame("injury_blue")
    field.watch(FRAME)
    assert field.game.injury_up
    field.watch(60)
    assert field.game.injury_up
    # No timer: the first frame without it ends it.
    field.field = before
    field.watch(FRAME)
    assert not field.game.injury_up


def test_an_injury_message_is_over_on_the_scoreboard(field, frame):
    field.field = frame("injury_red")
    field.watch(FRAME)
    assert field.game.injury_up
    field.call_play()
    assert not field.game.injury_up


def test_knows_an_injury_message_coming_up_under_the_controls(field, frame):
    field.field = frame("controls_over_the_field")
    field.watch(1)
    assert not field.game.injury_up
    field.field = frame("injury_under_controls_two_lines")
    field.watch(FRAME)
    assert field.game.injury_up
    field.watch(60)
    assert field.game.injury_up
    # No timer: the first frame without it ends it, with the controls still up.
    field.field = frame("controls_over_the_field")
    field.watch(FRAME)
    assert not field.game.injury_up


# When our clocks change next.


def shown_after(field, seconds: float) -> Display:
    """Return what shows this much later, with no frame in between."""
    field.now += seconds
    try:
        return shown(field)
    finally:
        field.now -= seconds


def test_tells_in_how_many_seconds_the_clocks_change(field):
    due = field.game.next_change()
    assert due is not None
    before = shown(field)
    assert shown_after(field, due - 0.001) == before
    assert shown_after(field, due + 0.001) != before


def test_a_play_counts_on_after_its_last_frame_as_long_as_it_may_go_on(field):
    field.snap()
    assert field.watch(0.5) == time(0, 50)
    due = field.game.next_change()
    assert due == pytest.approx(0.7 - 0.5)
    assert shown_after(field, due + 0.001).seconds_left == time(0, 49)
    # No other frame comes: the picture stands still from half a second on.
    assert shown_after(field, 60).seconds_left == time(0, 49)
    # A still one that comes late takes nothing back.
    field.now += 60
    assert field.watch(FRAME, is_moving=False) == time(0, 49)


def test_after_a_pause_the_same_moment_is_due_again(field):
    due = field.game.next_change()
    assert due is not None
    field.now += 0.125
    assert field.game.next_change() == pytest.approx(due - 0.125)
    field.game.hold(True)
    assert field.game.next_change() is None
    field.now += 60
    assert field.game.next_change() is None
    field.game.hold(False)
    assert field.game.next_change() == pytest.approx(due - 0.125)


def test_nothing_is_due_before_the_first_score(monkeypatch, frame):
    field = Field(monkeypatch, frame)
    field.watch(1)
    assert field.game.next_change() is None
    field.call_play()
    field.watch(FRAME)
    assert field.game.next_change() is not None
