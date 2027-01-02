"""Reading the quarter, the time and the timeouts off real frames."""

import numpy as np
import pytest

from athc.scorebug.display import GOAL, OVERTIME, Play
from athc.scorebug.picture import Picture
from athc.scorebug.video import scoreboard, situation
from athc.scorebug.video.scoreboard import (
    MIN_LEAD,
    STRIP_X,
    STRIP_Y,
    NumberRead,
    align,
    cut_strip,
)
from athc.scorebug.video.situation import (
    AROUND_DOWN,
    DOWN_PLACE,
    FIELD_CLOCK,
    LONGEST_QUARTER,
    MIN_BALL_LEAD,
    MIN_BALL_MATCH,
    MIN_BOARD_PLAY_CLOCK_LEAD,
    MIN_BOARD_PLAY_CLOCK_MATCH,
    MIN_DARK_MATCH,
    MIN_FIELD_LEAD,
    MIN_FIELD_MATCH,
    MIN_LIT_MATCH,
    MIN_TIMEOUTS_MATCH,
    MIN_TRY_LEAD,
    MIN_TRY_MATCH,
    PLAY_CLOCK_PLACE,
    SCOREBOARD_CLOCK,
    TIMEOUTS_X,
    TIMEOUTS_YS,
    TO_GO_PLACE,
    TOTAL_AREA,
    Situation,
    SituationTracker,
    read_board_play_clock,
    read_call,
    read_field_clock,
    read_play,
    read_play_clock,
    read_quarter,
    read_situation,
    read_try,
)
from tests.unit.scorebug.conftest import CLIP_PLACES, with_a_play_clock

WHOLE_FRAME = Picture(0, 0, 1)
# Where the YouTube captures have the game picture.
IN_YOUTUBE = Picture(140.957, 129.51, 1.25355)


def time(minutes: int, seconds: int) -> int:
    return 60 * minutes + seconds


REAL_SITUATIONS = [
    ("one_frame_7_0", Situation(1, time(7, 19), 3, 3, None, None, True)),
    ("final_28_14", Situation(4, time(0, 5), 3, 0, 4, 19, False)),
    ("timeouts_3_1", Situation(4, time(0, 52), 3, 1, 1, 10, False)),
    # The 4 of 41 is still missing its first column of dots here.
    ("late_seconds_14_41", Situation(1, time(14, 41), 3, 3, 2, 4, False)),
]
OVERTIME_SCREENS = [
    ("overtime_kickoff", Situation(OVERTIME, time(15, 0), 2, 2, None, None, False)),
    ("overtime_4th_down", Situation(OVERTIME, time(12, 0), 2, 2, 4, 3, True)),
]
BAD_STREAM = Picture(0.15, 0.15, 1.3)


def read(image, picture=WHOLE_FRAME):
    aligned = align(cut_strip(image, picture), picture)
    assert aligned is not None
    return read_situation(cut_strip(image, aligned))


@pytest.mark.parametrize(("name", "expected"), REAL_SITUATIONS)
def test_reads_real_score_screens(frame, name, expected):
    assert read(frame(name)) == expected


# In full screen.
@pytest.mark.parametrize(("name", "expected", "scale"), [(*REAL_SITUATIONS[-1], 2.25)])
def test_reads_at_any_player_size(in_window, name, expected, scale):
    image = in_window(name, scale, 120, 0)
    assert read(image, Picture(120, 0, scale)) == expected


@pytest.mark.parametrize(
    ("name", "expected"),
    [("youtube_score_6_0", Situation(2, time(12, 58), 3, 3, None, None, True))],
)
def test_reads_youtube(frame, name, expected):
    assert read(frame(name), IN_YOUTUBE) == expected


@pytest.mark.parametrize(("name", "expected"), OVERTIME_SCREENS[:1])
def test_reads_overtime_score_screens(frame, name, expected):
    # None of the four quarters has the box: it is around the OT of the word TOTAL.
    assert read(frame(name)) == expected


# The edges of the box are one row thick, and 1.25 blurs them most. It is read in full
# screen as well.
@pytest.mark.parametrize(
    ("name", "expected", "scale"),
    [(*OVERTIME_SCREENS[-1], scale) for scale in (1.25, 2.25)],
)
def test_reads_overtime_at_any_player_size(in_window, name, expected, scale):
    image = in_window(name, scale, 120, 0)
    assert read(image, Picture(120, 0, scale)) == expected


def quarter_in_a_bad_stream(image):
    aligned = align(cut_strip(image, BAD_STREAM), BAD_STREAM)
    assert aligned is not None
    return read_quarter(cut_strip(image, aligned))


@pytest.mark.parametrize("name", [OVERTIME_SCREENS[-1][0]])
def test_reads_overtime_in_a_bad_stream(in_bad_stream, name):
    assert quarter_in_a_bad_stream(in_bad_stream(name)) == OVERTIME


# The 4th quarter, which is next to the word TOTAL.
@pytest.mark.parametrize(("name", "expected"), REAL_SITUATIONS[1:2])
def test_takes_no_quarter_for_overtime_in_a_bad_stream(in_bad_stream, name, expected):
    assert quarter_in_a_bad_stream(in_bad_stream(name)) == expected.quarter


# The quarters of the REAL_SITUATIONS are read above.
@pytest.mark.parametrize("scale", [1.25])
@pytest.mark.parametrize(("name", "quarter"), [("final_18_21", 4)])
def test_takes_none_of_the_four_quarters_for_overtime(in_window, name, quarter, scale):
    image = in_window(name, scale, 120, 0)
    assert read(image, Picture(120, 0, scale)).quarter == quarter


def with_a_box(frame, by, top=242, bottom=254, columns=(287, 298)):
    """Return an overtime strip with a blank word TOTAL and a box's two edges drawn."""
    strip = cut_strip(frame("overtime_1st_down"), WHOLE_FRAME)
    x, y, width, height = TOTAL_AREA
    left, upper = x - STRIP_X, y - STRIP_Y
    strip[upper : upper + height, left : left + width] = 50
    first, last = columns
    for row in (top, bottom):
        strip[row - STRIP_Y, first - STRIP_X : last - STRIP_X] = 50 + by
    return strip


@pytest.mark.parametrize(("by", "quarter"), [(35, OVERTIME), (34, None)])
def test_the_box_is_much_brighter_than_the_green(frame, by, quarter):
    assert read_quarter(with_a_box(frame, by)) == quarter


@pytest.mark.parametrize(
    ("top", "bottom", "quarter"),
    [
        (242, 254, OVERTIME),
        (243, 255, OVERTIME),
        (241, 254, None),
        (244, 254, None),
        (242, 253, None),
        (242, 256, None),
    ],
)
def test_the_box_has_an_edge_above_and_one_below_the_word(frame, top, bottom, quarter):
    assert read_quarter(with_a_box(frame, 100, top, bottom)) == quarter


@pytest.mark.parametrize(
    ("columns", "quarter"),
    [
        # Of the 11 columns from 287 to 297, more than half must have the edge: 6 do,
        # 5 do not. Counted from either end, and the 5 with columns outside them,
        # which count for nothing.
        ((287, 293), OVERTIME),
        ((272, 292), None),
        ((292, 298), OVERTIME),
        ((293, 320), None),
    ],
)
def test_the_box_is_around_the_o_and_the_t(frame, columns, quarter):
    assert read_quarter(with_a_box(frame, 100, columns=columns)) == quarter


def test_reads_the_clock_on_the_field(frame):
    assert read_field_clock(frame("youtube_gameplay"), IN_YOUTUBE) == time(12, 58)


@pytest.mark.parametrize(
    ("name", "expected"),
    [("field_clock_7_05", time(7, 5)), ("field_clock_7_02", time(7, 2))],
)
def test_reads_the_clock_whatever_shows_behind_it(frame, name, expected):
    # The white sideline is behind its lower half, and once the player's red line too.
    assert read_field_clock(frame(name), WHOLE_FRAME) == expected


def test_reads_goal_to_go(frame):
    situation = read(frame("goal_to_go"))
    assert (situation.down, situation.to_go) == (1, GOAL)


@pytest.mark.parametrize(
    ("name", "expected"), [("youtube_play_clock_30", 30), ("youtube_score_6_0", None)]
)
def test_reads_the_play_clock_on_the_field(frame, name, expected):
    assert read_play_clock(frame(name), IN_YOUTUBE) == expected


@pytest.mark.parametrize("name", ["youtube_score_6_0"])
def test_knows_an_extra_point_on_youtube(frame, name):
    aligned = align(cut_strip(frame(name), IN_YOUTUBE), IN_YOUTUBE)
    assert aligned is not None
    strip = cut_strip(frame(name), aligned)
    assert read_play(strip, None) is Play.EXTRA_POINT


def play_of(image, picture=WHOLE_FRAME):
    """Return the play a scoreboard announces, read the way the reader reads it."""
    aligned = align(cut_strip(image, picture), picture)
    assert aligned is not None
    strip = cut_strip(image, aligned)
    return read_play(strip, read_situation(strip).down)


EXTRA_POINTS = ["extra_point_6_0", "extra_point_13_6"]


# The first frame of a scoreboard: the yards to go are not clear yet, so the down does
# not count as read either. But it is there.
@pytest.mark.parametrize("scale", [1])
@pytest.mark.parametrize("name", ["unread_down_0_0"])
def test_a_down_that_cannot_be_read_is_no_kick(in_window, name, scale):
    image, picture = in_window(name, scale, 120, 0), Picture(120, 0, scale)
    assert read(image, picture).down is None
    assert play_of(image, picture) is Play.NORMAL


@pytest.mark.parametrize("name", ["faint_down_7_6"])
def test_a_down_that_is_a_smear_in_a_bad_stream_is_no_kick(in_bad_stream, name):
    # Real frames, squeezed the way a bad stream squeezes them. faint_down_7_6 is the
    # down that is left faintest of all in both recordings.
    image = in_bad_stream(name)
    assert read(image, BAD_STREAM).down is None
    assert play_of(image, BAD_STREAM) is Play.NORMAL


@pytest.mark.parametrize("name", ["faint_down_7_6"])
def test_a_down_too_small_to_read_is_no_kick(in_window, name):
    image, picture = in_window(name, 0.6, 120, 0), Picture(120, 0, 0.6)
    assert read(image, picture).down is None
    assert play_of(image, picture) is Play.NORMAL


# What each scoreboard announces, and the player sizes at which it is read: the
# smallest, its own and full screen, one scoreboard for each kind of play.
PLAYS = [
    ("kickoff_7_6", Play.KICKOFF, [0.6, 1, 2.25]),
    ("extra_point_6_0", Play.EXTRA_POINT, [0.6, 1, 2.25]),
    ("goal_to_go", Play.NORMAL, [0.6, 1, 2.25]),
]


@pytest.mark.parametrize(
    ("name", "play", "scale"),
    [(name, play, scale) for name, play, scales in PLAYS for scale in scales],
)
def test_knows_the_play_at_any_player_size(in_window, name, play, scale):
    image = in_window(name, scale, 120, 0)
    assert play_of(image, Picture(120, 0, scale)) is play


@pytest.mark.parametrize("name", ["kickoff_7_6"])
def test_knows_a_kickoff_in_a_bad_stream(in_bad_stream, name):
    # kickoff_7_6 is the kickoff whose down's place looks least empty there.
    assert play_of(in_bad_stream(name), BAD_STREAM) is Play.KICKOFF


@pytest.mark.parametrize("name", ["extra_point_13_6"])
def test_an_extra_point_is_no_ordinary_play_in_a_bad_stream(in_bad_stream, name):
    # GOAL is too faint there to tell it from a kickoff, but there is still no down.
    # extra_point_13_6 is the kick whose down's place looks least empty of all.
    assert play_of(in_bad_stream(name), BAD_STREAM) is not Play.NORMAL


def with_a_column(frame, name, by, left=518, top=226, width=2, height=9):
    """Return a kick's strip, flat around the down's place, with a column drawn."""
    strip = cut_strip(frame(name), WHOLE_FRAME)
    x, y, around_width, around_height = AROUND_DOWN
    x, y = x - STRIP_X, y - STRIP_Y
    strip[y : y + around_height, x : x + around_width] = 50
    x, y = left - STRIP_X, top - STRIP_Y
    strip[y : y + height, x : x + width] = 50 + by
    return strip


@pytest.mark.parametrize(("by", "is_kick"), [(3, True), (4, False)])
def test_a_down_is_brighter_than_the_green(frame, by, is_kick):
    play = read_play(with_a_column(frame, "one_frame_7_0", by), None)
    assert play is (Play.KICKOFF if is_kick else Play.NORMAL)


# Before a try each team has a button of its own on the play-calling screen: the
# visitors' at the top, the home team's at the bottom. The team with the ball, and what
# its button stands for: one by each team's button.
TRIES = [
    ("try_kicks_13_6", True, Play.EXTRA_POINT),
    ("two_point_18_12", False, Play.TWO_POINT),
]


# At their own size both buttons are read below.
@pytest.mark.parametrize(
    ("name", "away_has_ball", "play", "scale"),
    [(*each, scale) for each in TRIES for scale in (0.7, 2.25)],
)
def test_tells_a_two_point_play_from_an_extra_point(
    in_window, name, away_has_ball, play, scale
):
    image, picture = in_window(name, scale, 120, 0), Picture(120, 0, scale)
    assert read_try(image, picture, away_has_ball) is play


@pytest.mark.parametrize(("name", "away_has_ball", "play"), TRIES)
def test_tells_a_two_point_play_in_a_bad_stream(
    in_bad_stream, name, away_has_ball, play
):
    assert read_try(in_bad_stream(name), BAD_STREAM, away_has_ball) is play


def test_only_the_button_of_the_team_with_the_ball_counts(frame):
    # The visitors' button is for the kicks again, the home team's for two-point plays.
    screen = frame("try_defense_18_20")
    assert read_try(screen, WHOLE_FRAME, False) is Play.EXTRA_POINT
    assert read_try(screen, WHOLE_FRAME, True) is Play.TWO_POINT


@pytest.mark.parametrize("scale", [1])
def test_a_button_that_is_being_pressed_says_nothing(in_window, scale):
    image = in_window("try_pressed_13_6", scale, 120, 0)
    assert read_try(image, Picture(120, 0, scale), True) is None


def test_a_try_is_not_told_without_knowing_who_has_the_ball(frame):
    assert read_try(frame("extra_point_13_6"), WHOLE_FRAME, None) is None


@pytest.mark.parametrize(
    ("kicks", "two_point", "play"),
    [
        (0.5, MIN_TRY_MATCH, Play.TWO_POINT),
        (0.5, MIN_TRY_MATCH - 0.01, None),
        (MIN_TRY_MATCH, 0.5, Play.EXTRA_POINT),
        # One must match clearly better than the other: by 0.08, and not by 0.07.
        (0.9, 0.82, Play.EXTRA_POINT),
        (0.9, 0.83, None),
    ],
)
def test_a_button_needs_a_clear_match(monkeypatch, frame, kicks, two_point, play):
    assert MIN_TRY_LEAD == 0.08
    matches = iter([kicks, two_point])
    monkeypatch.setattr(situation, "best_match", lambda *_: (next(matches), 0, 0))
    assert read_try(frame("gameplay"), WHOLE_FRAME, True) is play


def test_a_kick_leaves_nothing_of_the_last_play():
    tracker = SituationTracker()
    tracker.update(Situation(2, time(3, 0), 3, 2, 4, 6, True))
    assert (tracker.down, tracker.to_go, tracker.away_has_ball) == (4, 6, True)
    tracker.update(Situation(2, time(2, 50), 3, 2, None, None, False))
    assert (tracker.down, tracker.to_go, tracker.away_has_ball) == (None, None, False)


@pytest.mark.parametrize("quarter", [1, 2, 3, 4, None])
def test_two_minute_time_is_late_in_a_half(quarter):
    # Without a quarter it is not known.
    tracker = SituationTracker(quarter=quarter, seconds_left=120)
    assert tracker.is_two_minute_time is (quarter in (2, 4))


@pytest.mark.parametrize(
    ("seconds_left", "late"), [(0, True), (120, True), (121, False), (None, False)]
)
def test_overtime_has_a_two_minute_time_too(seconds_left, late):
    tracker = SituationTracker(quarter=OVERTIME, seconds_left=seconds_left)
    assert tracker.is_two_minute_time is late


@pytest.mark.parametrize("away_kicks", [True, None])
def test_after_a_coin_toss_the_team_that_kicks_has_the_ball(away_kicks):
    tracker = SituationTracker(2, 628, 2, 1, 1, 10, None)
    tracker.start_after_toss(away_kicks)
    assert tracker == SituationTracker(3, 900, 3, 3, None, None, away_kicks)


@pytest.mark.parametrize(
    ("before", "after", "timeouts"),
    [(0, 1, 3), (2, 3, 3), (4, OVERTIME, 2), (None, None, 3)],
)
def test_a_coin_toss_starts_the_next_quarter_once(before, after, timeouts):
    """The box is up for many pictures. Overtime has two timeouts."""
    tracker = SituationTracker(before, 0)
    for _ in range(3):
        tracker.start_after_toss(True)
        assert (tracker.quarter, tracker.seconds_left) == (after, 900)
        assert (tracker.away_timeouts, tracker.home_timeouts) == (timeouts, timeouts)


@pytest.mark.parametrize("quarter", [1, 3, OVERTIME])
def test_no_coin_toss_follows_any_other_quarter(quarter):
    """It is one that the video was wound back to."""
    tracker = SituationTracker(quarter, 300)
    tracker.start_after_toss(True)
    assert (tracker.quarter, tracker.seconds_left) == (quarter, 900)


def test_without_a_box_there_is_no_quarter(frame):
    strip = cut_strip(frame("one_frame_7_0"), WHOLE_FRAME)
    strip[20:42, 146:276] = strip[4, 60]
    assert situation.read_quarter(strip) is None


@pytest.mark.parametrize(
    ("minutes", "seconds", "expected"),
    [(0, 0, 0), (15, 0, LONGEST_QUARTER), (15, 1, None)],
)
def test_no_quarter_is_longer_than_15_minutes(monkeypatch, minutes, seconds, expected):
    reads = iter([number(minutes), number(seconds)])
    monkeypatch.setattr(situation, "read_number", lambda *_: next(reads))
    assert read_field_clock(np.zeros((480, 616), np.uint8), WHOLE_FRAME) == expected


def number(value: int, match: float = 1.0, lead: float = 1.0) -> NumberRead:
    return NumberRead(value, match, lead)


@pytest.mark.parametrize(
    ("match", "lead", "expected"),
    [
        (MIN_FIELD_MATCH, MIN_FIELD_LEAD, time(7, 7)),
        (MIN_FIELD_MATCH - 0.001, MIN_FIELD_LEAD, None),
        (MIN_FIELD_MATCH, MIN_FIELD_LEAD - 0.001, None),
    ],
)
def test_the_clock_must_be_clear(monkeypatch, match, lead, expected):
    monkeypatch.setattr(situation, "read_number", lambda *_: number(7, match, lead))
    assert read_field_clock(np.zeros((480, 616), np.uint8), WHOLE_FRAME) == expected


@pytest.mark.parametrize(
    ("match", "expected"),
    [(MIN_TIMEOUTS_MATCH, 2), (MIN_TIMEOUTS_MATCH - 0.001, None)],
)
def test_the_timeouts_must_be_clear(frame, monkeypatch, match, expected):
    monkeypatch.setattr(situation, "read_number", lambda *_: number(2, match))
    strip = cut_strip(frame("one_frame_7_0"), WHOLE_FRAME)
    assert read_situation(strip).away_timeouts == expected


@pytest.mark.parametrize(
    ("kind", "place", "highest"),
    [
        ("minutes", SCOREBOARD_CLOCK[0], 15),
        ("seconds", SCOREBOARD_CLOCK[1], 59),
        ("field minutes", FIELD_CLOCK[0], 15),
        ("field seconds", FIELD_CLOCK[1], 59),
        ("play clock", PLAY_CLOCK_PLACE, 45),
        ("timeouts", (TIMEOUTS_X, TIMEOUTS_YS[0]), 3),
        ("down", DOWN_PLACE, 4),
        ("to go", TO_GO_PLACE, 99),
    ],
)
def test_every_number_reads_back_as_itself(kind, place, highest):
    numbers = scoreboard._numbers(kind, *place)
    left, top, width, height = scoreboard._window(kind, *place)
    middle_shift = numbers.shape[1] // 2
    # A kind with a second look has every number twice.
    assert len(numbers) in (highest + 1, 2 * (highest + 1))
    for index, looks in enumerate(numbers):
        area = looks[middle_shift].reshape(height, width)
        result = scoreboard.read_number(area, kind, place[0], place[1], (left, top))
        assert result.value == index % (highest + 1)
        assert result.lead >= MIN_LEAD


def test_keeps_what_a_later_screen_does_not_tell():
    tracker = SituationTracker()
    tracker.update(Situation(2, time(3, 0), 3, 2))
    tracker.update(Situation(None, None, None, None))
    assert tracker == SituationTracker(2, time(3, 0), 3, 2)
    tracker.update(Situation(2, None, 2, 1))
    assert tracker == SituationTracker(2, time(3, 0), 2, 1)


def test_new_quarter_does_not_keep_the_old_time():
    tracker = SituationTracker(1, time(0, 4), 3, 3)
    tracker.update(Situation(2, None, 3, 3))
    assert tracker == SituationTracker(2, None, 3, 3)


@pytest.mark.parametrize("seconds_left", [0, time(5, 1), time(15, 0)])
@pytest.mark.parametrize("ours", [0, time(5, 0)])
def test_the_field_clock_never_changes_the_quarter(seconds_left, ours):
    tracker = SituationTracker(2, ours, 3, 3)
    tracker.update_clock(seconds_left)
    assert tracker == SituationTracker(2, seconds_left, 3, 3)


def test_of_a_half_drawn_score_screen_only_what_is_clear_counts():
    tracker = SituationTracker(1, 0, 2, 1, 3, 7, True)
    tracker.update_clear(Situation(2, 900))
    assert tracker == SituationTracker(2, 900, 2, 1, 3, 7, True)
    tracker.update_clear(Situation(None, None, 3, None, 4, 5, False))
    assert tracker == SituationTracker(2, 900, 3, 1, 4, 5, False)


def test_a_blurry_moment_keeps_what_was_clear_on_the_same_screen():
    clear = Situation(2, 100, 3, 3, 3, 7, True)
    blurry = Situation(2, 99, 3, 3, None, None, None)
    assert blurry.filled_from(clear) == Situation(2, 99, 3, 3, 3, 7, True)
    assert blurry.filled_from(None) == blurry
    # What is clear now counts.
    now = Situation(2, 99, 3, 3, 4, 1, False)
    assert now.filled_from(clear) == now


@pytest.mark.parametrize(
    ("name", "clock", "away_has_ball"),
    [("one_frame_7_0", time(7, 19), True), ("final_28_14", time(0, 5), False)],
)
def test_reads_the_clock_and_the_ball_of_a_bad_stream(
    in_bad_stream, name, clock, away_has_ball
):
    situation = read(in_bad_stream(name), Picture(0.15, 0.15, 1.3))
    assert situation.seconds_left == clock
    assert situation.away_has_ball is away_has_ball


@pytest.mark.parametrize(
    ("away", "home", "away_has_ball"),
    [
        (MIN_BALL_MATCH, 0, True),
        (0, MIN_BALL_MATCH, False),
        (MIN_BALL_MATCH - 0.01, 0, None),
        (2 * MIN_BALL_LEAD, MIN_BALL_LEAD, True),
        (MIN_BALL_LEAD, 2 * MIN_BALL_LEAD, False),
        (2 * MIN_BALL_LEAD, MIN_BALL_LEAD + 0.01, None),
    ],
)
def test_the_ball_must_be_clear(monkeypatch, away, home, away_has_ball):
    monkeypatch.setattr(situation, "match_ball", lambda _: (away, home))
    assert situation._read_ball(np.zeros((1, 1), np.uint8)) is away_has_ball


# The play clock in its box on the score screen, read off each frame by eye.
BOARD_PLAY_CLOCKS = [
    ("extra_point_13_6", 40),
    # Right after a time-out.
    ("timeouts_3_1", 90),
]
# The box is empty: the one that looks most like a number.
EMPTY_BOXES = ["half_drawn_15_6"]
# It says 40, but too faintly to count.
FAINT_PLAY_CLOCKS = ["kickoff_7_6"]
# The box of each of these looks just like that of another one, so they are only read at
# their own size.
SAME_BOXES = {
    "try_pressed_13_6": "extra_point_13_6",
    "unread_down_0_0": "score_18_14",
    "unread_down_28_14": "one_frame_7_0",
    "half_drawn_7_3": "half_drawn_15_6",
    "overtime_kickoff": "overtime_4th_down",
    "overtime_1st_down": "overtime_4th_down",
}
DIFFERENT_BOXES = [
    *(each for each in BOARD_PLAY_CLOCKS if each[0] not in SAME_BOXES),
    *((name, None) for name in FAINT_PLAY_CLOCKS),
    *((name, None) for name in EMPTY_BOXES if name not in SAME_BOXES),
]
# A score screen of a clip after a time-out, by frame of the recording. The picture has
# another place there.
TIME_OUT_PLAY_CLOCKS = [(33018, 89)]
# At this size this one is not read. At its own size and at 1.25 it is.
UNREAD_IN_A_WINDOW = [("goal_to_go", 1.5)]
# The racing score screens: the frames, the game clock less the play clock, and on how many
# of the frames the play clock is read. It is not on 7 of 65 and on 8 of 102: on frames
# with a 36, a 32, a 16 and a 15.
RACING = [
    ("two_plays", 1594, 1658, 841, 58),
    ("two_minute_warning", 56976, 57077, 111, 94),
]


def board_play_clock(image, picture=WHOLE_FRAME):
    """Return the play clock of a score screen, read the way the reader reads it."""
    aligned = align(cut_strip(image, picture), picture)
    assert aligned is not None
    return read_board_play_clock(cut_strip(image, aligned))


@pytest.mark.parametrize(("name", "expected"), BOARD_PLAY_CLOCKS)
def test_reads_the_play_clock_on_the_score_screen(frame, name, expected):
    assert board_play_clock(frame(name)) == expected


def test_reads_every_play_clock_after_a_time_out(frame):
    # The game sets it to 90 then.
    empty = frame("late_seconds_14_41")
    for number in range(91):
        assert board_play_clock(with_a_play_clock(empty, number)) == number


@pytest.mark.parametrize("name", EMPTY_BOXES)
def test_an_empty_box_has_no_play_clock(frame, name):
    assert board_play_clock(frame(name)) is None


@pytest.mark.parametrize(
    ("name", "expected", "scale"),
    [
        # The two that say 39: at this size one of them is read and one is not.
        ("final_28_14", 39, 1.5),
        ("goal_to_go", 39, 1.5),
        ("goal_to_go", 39, 1.25),
        ("final_28_14", 39, 2.25),
    ],
)
def test_reads_the_play_clock_at_any_player_size(in_window, name, expected, scale):
    if (name, scale) in UNREAD_IN_A_WINDOW:
        expected = None
    image = in_window(name, scale, 120, 0)
    assert board_play_clock(image, Picture(120, 0, scale)) == expected


# The box that comes nearest to being read there, one of each other number, the faint
# one and an empty one.
@pytest.mark.parametrize(
    "name",
    [
        "try_defense_18_20",
        "goal_to_go",
        "final_18_21",
        "timeouts_3_1",
        "kickoff_7_6",
        "half_drawn_15_6",
    ],
)
def test_a_bad_stream_shows_no_play_clock(in_bad_stream, name):
    # Its dots are too small to read there.
    assert board_play_clock(in_bad_stream(name), BAD_STREAM) is None


@pytest.mark.parametrize(("number", "expected"), TIME_OUT_PLAY_CLOCKS)
def test_reads_the_play_clock_after_a_real_time_out(clip, number, expected):
    read = board_play_clock(clip("time_out")[number], CLIP_PLACES["time_out"])
    assert read == expected


@pytest.mark.parametrize(("name", "first", "last", "apart", "read_on"), RACING)
def test_a_racing_play_clock_is_never_read_wrong(
    clip, name, first, last, apart, read_on
):
    frames = clip(name)
    reads = []
    for number in range(first, last + 1):
        game_clock = read(frames[number]).seconds_left
        assert game_clock is not None
        seen = board_play_clock(frames[number])
        assert seen in (None, game_clock - apart), number
        reads.append(seen)
    assert sum(seen is not None for seen in reads) == read_on


@pytest.mark.parametrize(
    ("match", "lead", "counts"),
    [
        (MIN_BOARD_PLAY_CLOCK_MATCH, MIN_BOARD_PLAY_CLOCK_LEAD, True),
        (MIN_BOARD_PLAY_CLOCK_MATCH - 0.01, MIN_BOARD_PLAY_CLOCK_LEAD, False),
        (MIN_BOARD_PLAY_CLOCK_MATCH, MIN_BOARD_PLAY_CLOCK_LEAD - 0.01, False),
    ],
)
def test_the_play_clock_of_the_score_screen_must_be_clear(
    monkeypatch, match, lead, counts
):
    assert (MIN_BOARD_PLAY_CLOCK_MATCH, MIN_BOARD_PLAY_CLOCK_LEAD) == (0.60, 0.20)
    seen = NumberRead(25, match, lead)
    monkeypatch.setattr(situation, "read_number", lambda *_: seen)
    read_now = read_board_play_clock(np.zeros((68, 608), np.uint8))
    assert read_now == (25 if counts else None)


# Whether the visitors' and the home team's READY - BREAK! button is dark, by eye.
CALLS = [
    ("extra_point_13_6", True, True),
    ("timeouts_3_1", False, False),
    # With the mouse pointer on a button.
    ("half_drawn_7_3", False, False),
]
# The buttons of each of these look just like those of another one, so they are only
# read at their own size.
SAME_BUTTONS = {
    "try_defense_18_20": "extra_point_13_6",
    "two_point_18_12": "extra_point_13_6",
    "try_pressed_13_6": "timeouts_3_1",
}


def calls(image, picture=WHOLE_FRAME):
    """Return whether the visitors and the home team have called, as the reader does."""
    aligned = align(cut_strip(image, picture), picture)
    assert aligned is not None
    return read_call(image, aligned, True), read_call(image, aligned, False)


@pytest.mark.parametrize(("name", "away", "home"), CALLS)
def test_knows_whether_a_team_has_called(frame, name, away, home):
    assert calls(frame(name)) == (away, home)


# A dark button and a lit one in full screen.
@pytest.mark.parametrize(
    ("name", "away", "home", "scale"), [("final_18_21", True, False, 2.25)]
)
def test_knows_a_call_at_any_player_size(in_window, name, away, home, scale):
    image = in_window(name, scale, 120, 0)
    assert calls(image, Picture(120, 0, scale)) == (away, home)


@pytest.mark.parametrize(("name", "away", "home"), CALLS)
def test_knows_a_call_in_a_bad_stream(in_bad_stream, name, away, home):
    assert calls(in_bad_stream(name), BAD_STREAM) == (away, home)


def test_knows_the_offense_calling_in_a_recording(clip):
    # Denver, the visitors, kicks the extra point, and calls on the second frame.
    frames = clip("try")
    aligned = align(cut_strip(frames[8748], WHOLE_FRAME), WHOLE_FRAME)
    assert aligned is not None
    assert read_call(frames[8748], aligned, True) is False
    for number in range(8749, 8782):
        assert read_call(frames[number], aligned, True) is True, number
        assert read_call(frames[number], aligned, False) is False, number


def test_no_call_is_known_without_the_team_with_the_ball(frame):
    assert read_call(frame("final_18_21"), WHOLE_FRAME, None) is None


@pytest.mark.parametrize(
    ("lit", "dark", "called"),
    [
        (0.0, MIN_DARK_MATCH, True),
        (0.0, MIN_DARK_MATCH - 0.01, None),
        (MIN_LIT_MATCH, 0.0, False),
        (MIN_LIT_MATCH - 0.01, 0.0, None),
    ],
)
def test_a_button_must_be_clear(monkeypatch, frame, lit, dark, called):
    assert (MIN_DARK_MATCH, MIN_LIT_MATCH) == (0.80, 0.55)
    matches = {"ready_lit.png": lit, "ready_dark.png": dark}
    monkeypatch.setattr(situation, "load_image", lambda name: name)
    monkeypatch.setattr(situation, "best_match", lambda _, name: (matches[name], 0, 0))
    assert read_call(frame("final_18_21"), WHOLE_FRAME, True) is called
