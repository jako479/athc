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
    ALMOST_A_CLOCK,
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
    ("one_frame_14_3", Situation(2, time(10, 28), 3, 3, None, None, False)),
    ("final_28_14", Situation(4, time(0, 5), 3, 0, 4, 19, False)),
    ("score_18_14", Situation(4, time(1, 34), 3, 3, None, None, False)),
    ("timeouts_3_1", Situation(4, time(0, 52), 3, 1, 1, 10, False)),
    # The 4 of 41 is still missing its first column of dots here.
    ("late_seconds_14_41", Situation(1, time(14, 41), 3, 3, 2, 4, False)),
]
OVERTIME_SCREENS = [
    ("overtime_kickoff", Situation(OVERTIME, time(15, 0), 2, 2, None, None, False)),
    ("overtime_1st_down", Situation(OVERTIME, time(14, 48), 2, 2, 1, 10, True)),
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


@pytest.mark.parametrize(
    ("name", "expected", "scale"),
    [
        *((*each, 1.5) for each in REAL_SITUATIONS),
        # Two of them in full screen.
        *(
            (*each, 2.25)
            for each in REAL_SITUATIONS
            if each[0] in ("timeouts_3_1", "late_seconds_14_41")
        ),
    ],
)
def test_reads_at_any_player_size(in_window, name, expected, scale):
    image = in_window(name, scale, 120, 0)
    assert read(image, Picture(120, 0, scale)) == expected


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("youtube_score_6_0", Situation(2, time(12, 58), 3, 3, None, None, True)),
        ("youtube_score_9_42", Situation(4, time(1, 46), 3, 3, None, None, True)),
    ],
)
def test_reads_youtube(frame, name, expected):
    assert read(frame(name), IN_YOUTUBE) == expected


@pytest.mark.parametrize(("name", "expected"), OVERTIME_SCREENS)
def test_reads_overtime_score_screens(frame, name, expected):
    # None of the four quarters has the box: it is around the OT of the word TOTAL.
    assert read(frame(name)) == expected


# The edges of the box are one row thick, and 1.25 blurs them most. The last one is read
# in full screen as well.
@pytest.mark.parametrize(
    ("name", "expected", "scale"),
    [*((*each, 1.25) for each in OVERTIME_SCREENS), (*OVERTIME_SCREENS[-1], 2.25)],
)
def test_reads_overtime_at_any_player_size(in_window, name, expected, scale):
    image = in_window(name, scale, 120, 0)
    assert read(image, Picture(120, 0, scale)) == expected


def quarter_in_a_bad_stream(image):
    aligned = align(cut_strip(image, BAD_STREAM), BAD_STREAM)
    assert aligned is not None
    return read_quarter(cut_strip(image, aligned))


@pytest.mark.parametrize("name", [name for name, _ in OVERTIME_SCREENS])
def test_reads_overtime_in_a_bad_stream(in_bad_stream, name):
    assert quarter_in_a_bad_stream(in_bad_stream(name)) == OVERTIME


@pytest.mark.parametrize(("name", "expected"), REAL_SITUATIONS)
def test_takes_no_quarter_for_overtime_in_a_bad_stream(in_bad_stream, name, expected):
    assert quarter_in_a_bad_stream(in_bad_stream(name)) == expected.quarter


# The quarters of the REAL_SITUATIONS are read above.
@pytest.mark.parametrize("scale", [1, 1.25])
@pytest.mark.parametrize(
    ("name", "quarter"),
    [("final_18_21", 4), ("goal_to_go", 2), ("extra_point_6_0", 1)],
)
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


@pytest.mark.parametrize("name", ["youtube_score_6_0", "youtube_score_9_42"])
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


# The first frame of a scoreboard: the yards to go are not clear yet, so the down does
# not count as read either. But it is there.
UNREAD_DOWNS = ["unread_down_0_0", "unread_down_28_14"]
KICKOFFS = [
    "kickoff_7_6",
    "one_frame_7_0",
    "one_frame_14_3",
    "score_18_14",
    "overtime_kickoff",
]
EXTRA_POINTS = ["extra_point_6_0", "extra_point_13_6"]


@pytest.mark.parametrize("scale", [1, 1.5])
@pytest.mark.parametrize("name", UNREAD_DOWNS)
def test_a_down_that_cannot_be_read_is_no_kick(in_window, name, scale):
    image, picture = in_window(name, scale, 120, 0), Picture(120, 0, scale)
    assert read(image, picture).down is None
    assert play_of(image, picture) is Play.NORMAL


@pytest.mark.parametrize(
    "name",
    [
        "faint_down_7_6",
        "late_seconds_14_41",
        "final_18_21",
        "goal_to_go",
        *UNREAD_DOWNS,
    ],
)
def test_a_down_that_is_a_smear_in_a_bad_stream_is_no_kick(in_bad_stream, name):
    # Real frames, squeezed the way a bad stream squeezes them. faint_down_7_6 is the
    # down that is left faintest of all in both recordings.
    image = in_bad_stream(name)
    assert read(image, BAD_STREAM).down is None
    assert play_of(image, BAD_STREAM) is Play.NORMAL


@pytest.mark.parametrize(
    "name", ["final_28_14", "timeouts_3_1", "late_seconds_14_41", "faint_down_7_6"]
)
def test_a_down_too_small_to_read_is_no_kick(in_window, name):
    image, picture = in_window(name, 0.6, 120, 0), Picture(120, 0, 0.6)
    assert read(image, picture).down is None
    assert play_of(image, picture) is Play.NORMAL


# What each scoreboard announces, and the player sizes at which it is read. At 1.5 only
# those that come nearest to a limit, with one at least for each kind of play. At 2.25,
# which is full screen, one for each kind.
PLAYS = [
    ("kickoff_7_6", Play.KICKOFF, [0.6, 1, 1.5, 2.25]),
    ("one_frame_7_0", Play.KICKOFF, [0.6, 1]),
    ("one_frame_14_3", Play.KICKOFF, [0.6, 1]),
    ("score_18_14", Play.KICKOFF, [0.6, 1]),
    ("overtime_kickoff", Play.KICKOFF, [0.6, 1]),
    ("extra_point_6_0", Play.EXTRA_POINT, [0.6, 1, 1.5, 2.25]),
    ("extra_point_13_6", Play.EXTRA_POINT, [0.6, 1, 1.5]),
    ("goal_to_go", Play.NORMAL, [0.6, 1, 1.5, 2.25]),
    # These two are read at 0.6 above.
    ("timeouts_3_1", Play.NORMAL, [1]),
    ("faint_down_7_6", Play.NORMAL, [1, 1.5]),
]


@pytest.mark.parametrize(
    ("name", "play", "scale"),
    [(name, play, scale) for name, play, scales in PLAYS for scale in scales],
)
def test_knows_the_play_at_any_player_size(in_window, name, play, scale):
    image = in_window(name, scale, 120, 0)
    assert play_of(image, Picture(120, 0, scale)) is play


@pytest.mark.parametrize("name", KICKOFFS)
def test_knows_a_kickoff_in_a_bad_stream(in_bad_stream, name):
    # kickoff_7_6 is the kickoff whose down's place looks least empty there.
    assert play_of(in_bad_stream(name), BAD_STREAM) is Play.KICKOFF


@pytest.mark.parametrize("name", EXTRA_POINTS)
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


@pytest.mark.parametrize(
    ("left", "play"),
    [
        (517, Play.KICKOFF),
        (518, Play.NORMAL),
        (519, Play.NORMAL),
        (520, Play.KICKOFF),
    ],
)
def test_a_down_shows_in_its_right_column_of_dots(frame, left, play):
    strip = with_a_column(frame, "one_frame_7_0", 100, left=left, width=1)
    assert read_play(strip, None) is play


@pytest.mark.parametrize(
    ("top", "play"),
    [
        (225, Play.KICKOFF),
        (226, Play.NORMAL),
        (234, Play.NORMAL),
        (235, Play.KICKOFF),
    ],
)
def test_the_column_is_as_tall_as_the_down(frame, top, play):
    strip = with_a_column(frame, "one_frame_7_0", 100, top=top, height=1)
    assert read_play(strip, None) is play


# Before a try each team has a button of its own on the play-calling screen: the
# visitors' at the top, the home team's at the bottom. The team with the ball, and what
# its button stands for.
TRIES = [
    ("extra_point_6_0", True, Play.EXTRA_POINT),
    ("try_kicks_13_6", True, Play.EXTRA_POINT),
    ("extra_point_13_6", True, Play.TWO_POINT),
    ("two_point_18_12", False, Play.TWO_POINT),
    # Here the other team's button is for the kicks again: it has chosen its defense.
    ("try_defense_18_20", False, Play.EXTRA_POINT),
]


@pytest.mark.parametrize(
    ("name", "away_has_ball", "play", "scale"),
    [
        *(
            (*each, scale)
            for each in TRIES
            for scale in (0.7, 1, 1.5)
            # At its own size this one is read below, by both buttons.
            if (each[0], scale) != ("try_defense_18_20", 1)
        ),
        # In full screen, one by each team's button.
        ("try_kicks_13_6", True, Play.EXTRA_POINT, 2.25),
        ("two_point_18_12", False, Play.TWO_POINT, 2.25),
    ],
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


@pytest.mark.parametrize("scale", [0.7, 1, 1.5])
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


@pytest.mark.parametrize("away_kicks", [True, False, None])
def test_after_a_coin_toss_the_team_that_kicks_has_the_ball(away_kicks):
    tracker = SituationTracker(3, 900, 2, 3, 1, 10, None)
    tracker.start_after_toss(away_kicks)
    assert tracker == SituationTracker(3, 900, 3, 3, None, None, away_kicks)


@pytest.mark.parametrize(
    ("before", "after"),
    [(1, 2), (4, OVERTIME), (OVERTIME, OVERTIME), (None, None)],
)
def test_the_end_of_a_quarter_gives_the_next_one_and_15_minutes(before, after):
    # Never past overtime, and no quarter is made up where none is known.
    tracker = SituationTracker(before, 0, 2, 1, 3, 7, True)
    tracker.end_quarter()
    assert tracker == SituationTracker(after, 900, 2, 1, 3, 7, True)


def test_the_same_end_of_a_quarter_does_not_count_twice():
    tracker = SituationTracker(2, 0, 3, 3)
    tracker.end_quarter()
    tracker.end_quarter()
    assert (tracker.quarter, tracker.seconds_left) == (3, 900)


def test_a_try_at_the_end_of_a_quarter_leads_to_the_same_next_quarter():
    # A touchdown on the last play: the try's score screen says 0:00 and the old
    # quarter again.
    tracker = SituationTracker(2, 0, 3, 3)
    tracker.end_quarter()
    tracker.update(Situation(2, 0, 3, 3))
    assert (tracker.quarter, tracker.seconds_left) == (2, 0)
    tracker.end_quarter()
    assert (tracker.quarter, tracker.seconds_left) == (3, 900)


def test_a_try_whose_quarter_cannot_be_read_leads_to_the_same_next_quarter():
    tracker = SituationTracker(2, 0, 3, 3)
    tracker.end_quarter()
    tracker.update(Situation(None, 0, 3, 3))
    assert (tracker.quarter, tracker.seconds_left) == (3, 0)
    tracker.end_quarter()
    assert (tracker.quarter, tracker.seconds_left) == (3, 900)


@pytest.mark.parametrize(
    ("seen", "quarter"), [(0, 3), (1, 4), (899, 4), (900, 3), (None, 3)]
)
def test_a_time_within_the_quarter_puts_its_end_behind(seen, quarter):
    # The 0:00 of the 2nd quarter led to the 3rd. Only a time between 0:00 and 15:00
    # says that the 3rd is being played, so that its own 0:00 leads to the 4th.
    tracker = SituationTracker(2, 0, 3, 3)
    tracker.end_quarter()
    tracker.see_time(seen)
    tracker.seconds_left = 0
    tracker.end_quarter()
    assert tracker.quarter == quarter


@pytest.mark.parametrize(("read", "after"), [(1, 2), (3, 3), (4, OVERTIME)])
def test_a_score_screen_of_another_quarter_puts_the_end_behind(read, after):
    # The 0:00 of the 2nd quarter led to the 3rd. A score screen that says another
    # quarter than those two means the video was wound somewhere else.
    tracker = SituationTracker(2, 0, 3, 3)
    tracker.end_quarter()
    tracker.update(Situation(read, 0, 3, 3))
    tracker.end_quarter()
    assert tracker.quarter == after


def test_a_score_screen_with_a_time_within_the_quarter_puts_its_end_behind():
    tracker = SituationTracker(2, 0, 3, 3)
    tracker.end_quarter()
    tracker.update(Situation(3, time(14, 48), 3, 3))
    tracker.update(Situation(3, 0, 3, 3))
    tracker.end_quarter()
    assert (tracker.quarter, tracker.seconds_left) == (4, 900)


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
    return NumberRead(value, match, lead, (value,))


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
    ("match", "is_logged"),
    [
        (ALMOST_A_CLOCK - 0.001, False),
        (ALMOST_A_CLOCK, True),
        (MIN_FIELD_MATCH - 0.001, True),
        (MIN_FIELD_MATCH, False),
    ],
)
def test_logs_a_clock_it_could_almost_read(monkeypatch, match, is_logged):
    logged = []
    monkeypatch.setattr(situation, "progress_rarely", lambda *line: logged.append(line))
    monkeypatch.setattr(situation, "read_number", lambda *_: number(7, match))
    read_field_clock(np.zeros((480, 616), np.uint8), WHOLE_FRAME)
    assert bool(logged) == is_logged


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
def test_the_field_clock_never_changes_the_quarter(seconds_left):
    tracker = SituationTracker(2, time(5, 0), 3, 3)
    tracker.update_clock(seconds_left)
    assert tracker == SituationTracker(2, seconds_left, 3, 3)


def test_a_field_clock_at_the_same_zero_stays_out_of_the_next_quarter():
    tracker = SituationTracker(1, 0)
    tracker.end_quarter()
    tracker.update_clock(0)
    assert tracker == SituationTracker(2, time(15, 0))
    # The next quarter's own time counts, down to its own 0:00.
    for left in (1, 0):
        tracker.update_clock(left)
        tracker.see_time(left)
        assert tracker == SituationTracker(2, left)
    # A try after the last play has the old quarter's score screen again.
    tracker.end_quarter()
    tracker.update(Situation(2, 0, None, None))
    tracker.update_clock(0)
    assert tracker == SituationTracker(2, 0)


def test_a_field_clock_at_zero_counts_in_a_quarter_that_is_not_known():
    tracker = SituationTracker(None, 5)
    tracker.update_clock(0)
    assert tracker == SituationTracker(None, 0)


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
    ("extra_point_6_0", 40),
    ("faint_down_7_6", 40),
    ("one_frame_14_3", 40),
    ("try_defense_18_20", 40),
    ("try_kicks_13_6", 40),
    ("try_pressed_13_6", 40),
    ("two_point_18_12", 40),
    ("final_28_14", 39),
    ("goal_to_go", 39),
    ("final_18_21", 34),
    # Right after a time-out.
    ("timeouts_3_1", 90),
]
# The box is empty: on a kick, and on the first frame of a score screen.
EMPTY_BOXES = [
    "late_seconds_14_41",
    "one_frame_7_0",
    "score_18_14",
    "unread_down_0_0",
    "unread_down_28_14",
    "half_drawn_7_3",
    "half_drawn_15_6",
    "overtime_kickoff",
    "overtime_1st_down",
    "overtime_4th_down",
]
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
# A clip's score screens, by frame of the recording.
CLIP_PLAY_CLOCKS = [
    ("two_plays", 1236, None),
    ("two_plays", 1237, 40),
    ("two_plays", 1620, 34),
    ("two_plays", 1655, 24),
    ("two_minute_warning", 57077, 12),
    ("two_minute_warning", 57152, 40),
]
# The same after a time-out, where the picture has another place.
TIME_OUT_PLAY_CLOCKS = [(32997, 90), (33017, 90), (33018, 89), (33028, 89)]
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


@pytest.mark.parametrize("name", FAINT_PLAY_CLOCKS)
def test_a_faint_play_clock_is_not_read(frame, name):
    assert board_play_clock(frame(name)) is None


@pytest.mark.parametrize(
    ("name", "expected", "scale"),
    [
        *((*each, 1.5) for each in DIFFERENT_BOXES),
        ("goal_to_go", 39, 1.25),
        ("final_28_14", 39, 2.25),
    ],
)
def test_reads_the_play_clock_at_any_player_size(in_window, name, expected, scale):
    if (name, scale) in UNREAD_IN_A_WINDOW:
        expected = None
    image = in_window(name, scale, 120, 0)
    assert board_play_clock(image, Picture(120, 0, scale)) == expected


@pytest.mark.parametrize("name", [name for name, _ in DIFFERENT_BOXES])
def test_a_bad_stream_shows_no_play_clock(in_bad_stream, name):
    # Its dots are too small to read there.
    assert board_play_clock(in_bad_stream(name), BAD_STREAM) is None


@pytest.mark.parametrize(("name", "number", "expected"), CLIP_PLAY_CLOCKS)
def test_reads_the_play_clock_of_a_recording(clip, name, number, expected):
    assert board_play_clock(clip(name)[number]) == expected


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
    seen = NumberRead(25, match, lead, (25,))
    monkeypatch.setattr(situation, "read_number", lambda *_: seen)
    read_now = read_board_play_clock(np.zeros((68, 608), np.uint8))
    assert read_now == (25 if counts else None)


# Whether the visitors' and the home team's READY - BREAK! button is dark, by eye.
CALLS = [
    ("extra_point_13_6", True, True),
    ("kickoff_7_6", True, True),
    ("try_defense_18_20", True, True),
    ("two_point_18_12", True, True),
    ("final_18_21", True, False),
    ("extra_point_6_0", True, False),
    ("timeouts_3_1", False, False),
    ("try_pressed_13_6", False, False),
    ("goal_to_go", False, False),
    # With the mouse pointer on a button.
    ("one_frame_7_0", False, False),
    ("score_18_14", False, False),
    ("overtime_1st_down", False, False),
    ("half_drawn_7_3", False, False),
]
# The buttons of each of these look just like those of another one, so they are only
# read at their own size.
SAME_BUTTONS = {
    "try_defense_18_20": "extra_point_13_6",
    "two_point_18_12": "extra_point_13_6",
    "try_pressed_13_6": "timeouts_3_1",
}
DIFFERENT_CALLS = [each for each in CALLS if each[0] not in SAME_BUTTONS]


def calls(image, picture=WHOLE_FRAME):
    """Return whether the visitors and the home team have called, as the reader does."""
    aligned = align(cut_strip(image, picture), picture)
    assert aligned is not None
    return read_call(image, aligned, True), read_call(image, aligned, False)


@pytest.mark.parametrize(("name", "away", "home"), CALLS)
def test_knows_whether_a_team_has_called(frame, name, away, home):
    assert calls(frame(name)) == (away, home)


@pytest.mark.parametrize(
    ("name", "away", "home", "scale"),
    [
        *((*each, 1.5) for each in DIFFERENT_CALLS),
        ("final_18_21", True, False, 2.25),
    ],
)
def test_knows_a_call_at_any_player_size(in_window, name, away, home, scale):
    image = in_window(name, scale, 120, 0)
    assert calls(image, Picture(120, 0, scale)) == (away, home)


@pytest.mark.parametrize(("name", "away", "home"), DIFFERENT_CALLS)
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
        # A lit button looks a little like a dark one, never the other way round.
        (1.0, MIN_DARK_MATCH - 0.01, False),
    ],
)
def test_a_button_must_be_clear(monkeypatch, frame, lit, dark, called):
    assert (MIN_DARK_MATCH, MIN_LIT_MATCH) == (0.80, 0.55)
    matches = {"ready_lit.png": lit, "ready_dark.png": dark}
    monkeypatch.setattr(situation, "load_image", lambda name: name)
    monkeypatch.setattr(situation, "best_match", lambda _, name: (matches[name], 0, 0))
    assert read_call(frame("final_18_21"), WHOLE_FRAME, True) is called
