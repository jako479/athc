"""Reading the yard line, the wind and the situation numbers off real scoreboards."""

import numpy as np
import pytest

from athc.scorebug.picture import Picture
from athc.scorebug.video import board_details
from athc.scorebug.video.board_details import (
    DIRECTION_SIZE,
    DIRECTIONS,
    MIN_DIRECTION_LEAD,
    MIN_DIRECTION_MATCH,
    MIN_RED,
    MIN_SITUATION_LEAD,
    MIN_SITUATION_MATCH,
    MIN_YARD_LINE_LEAD,
    MIN_YARD_LINE_MATCH,
    MOST_SITUATIONS,
    SITUATION_SIZE,
    UNREAD,
    Details,
    _draw_directions,
    _draw_situations,
    _find_best,
    _find_red,
    _make_texts,
    _Texts,
    read_details,
)
from athc.scorebug.video.scoreboard import NumberRead, align, cut_strip
from athc.scorebug.video.situation import Situation, SituationTracker
from tests.unit.scorebug.conftest import WHOLE

# What is on real scoreboards. A red number that is not clear is not guessed.
REAL = [
    ("goal_to_go", Details(7, False, 0, "N", 71, 77)),
    ("one_frame_7_0", Details(30, True, 0, "N", 86, 90)),
    ("final_28_14", Details(47, False, 0, "N", 2500, 2506)),
    ("time_out_empty_box", Details(24, False, 16, "SW", 1583, 1589)),
    ("timeouts_3_1", Details(19, True, 9, "SW", None, 1588)),
    ("overtime_4th_down", Details(28, False, 10, "NE", 424, None)),
]
KNOWN = Details(19, True, 9, "SW", 1505, 1588)


def read(image, picture: Picture = WHOLE) -> Details:
    aligned = align(cut_strip(image, picture), picture)
    assert aligned is not None
    return read_details(image, aligned, cut_strip(image, aligned))


@pytest.mark.parametrize(("name", "expected"), REAL)
def test_reads_real_scoreboards(frame, name, expected):
    assert read(frame(name)) == expected


@pytest.mark.parametrize("scale", [0.9, 1.5, 2.25])
def test_reads_them_at_any_player_size(in_window, scale):
    window = in_window("goal_to_go", scale, 120, 0)
    assert read(window, Picture(120, 0, scale)) == REAL[0][1]


@pytest.mark.parametrize(
    ("value", "match", "lead", "expected"),
    [
        (50, MIN_YARD_LINE_MATCH, MIN_YARD_LINE_LEAD, 50),
        (1, MIN_YARD_LINE_MATCH, MIN_YARD_LINE_LEAD, 1),
        (1, MIN_YARD_LINE_MATCH - 0.001, MIN_YARD_LINE_LEAD, None),
        (1, MIN_YARD_LINE_MATCH, MIN_YARD_LINE_LEAD - 0.001, None),
        # There is no such yard line.
        (0, 1.0, 1.0, None),
    ],
)
def test_the_yard_line_must_be_clear(frame, monkeypatch, value, match, lead, expected):
    seen = NumberRead(value, match, lead)
    monkeypatch.setattr(board_details, "read_number", lambda *_: seen)
    assert read(frame("goal_to_go")).yard_line == expected


@pytest.mark.parametrize(
    ("up", "down", "expected"),
    [
        (MIN_RED, MIN_RED - 1, True),
        (MIN_RED - 1, MIN_RED, False),
        # At midfield none is red.
        (MIN_RED - 1, MIN_RED - 1, None),
        (MIN_RED, MIN_RED, None),
    ],
)
def test_the_red_arrow_tells_whose_yard_line_it_is(
    frame, monkeypatch, up, down, expected
):
    reds = iter((up, down))
    monkeypatch.setattr(board_details, "_find_red", lambda _: next(reds))
    assert read(frame("goal_to_go")).on_away_side is expected


def test_gray_is_not_red():
    gray, red = np.full((5, 5, 3), 170, np.uint8), np.zeros((5, 5, 3), np.uint8)
    red[:, :, 2] = 230
    assert (_find_red(gray), _find_red(red)) == (0, 230)


def as_seen(texts: _Texts, at: int, size: tuple[int, int]) -> np.ndarray:
    """Return the sharpest picture of a text, as if it was cut out of a scoreboard."""
    width, height = size
    return texts.close[0, at].reshape(1, height, width)


@pytest.mark.parametrize("number", [1, 88, 2000, MOST_SITUATIONS])
@pytest.mark.parametrize("one_color", [False, True])
def test_every_situation_number_reads_back_as_itself(number, one_color):
    texts = _draw_situations(one_color=one_color)
    assert texts.close.shape[1] == MOST_SITUATIONS
    seen = as_seen(texts, number - 1, SITUATION_SIZE)
    limits = MIN_SITUATION_MATCH, MIN_SITUATION_LEAD
    assert _find_best(texts, seen, *limits) == number - 1


def test_every_wind_direction_reads_back_as_itself():
    texts = _draw_directions()
    for at in range(len(DIRECTIONS)):
        seen = as_seen(texts, at, DIRECTION_SIZE)
        assert _find_best(texts, seen, MIN_DIRECTION_MATCH, MIN_DIRECTION_LEAD) == at


def test_a_text_must_be_clear():
    # Two texts that have nothing in common, and a picture that is a bit of both.
    rows = np.zeros((1, 2, 4, 4), np.float32)
    rows[0, 0, :2], rows[0, 1, :, :2] = 1, 1
    texts = _make_texts([list(rows[0])])
    seen = 0.8 * (rows[:, 0] - 0.5) + 0.6 * (rows[:, 1] - 0.5)
    assert _find_best(texts, seen, 0.799, 0.199) == 0
    assert _find_best(texts, seen, 0.801, 0.199) is None
    assert _find_best(texts, seen, 0.799, 0.201) is None


def test_a_later_picture_of_the_same_scoreboard_loses_nothing():
    before = Situation(1, 900, details=KNOWN)
    blurry = Situation(1, 899, details=Details(yard_line=19))
    assert blurry.filled_from(before).details == KNOWN


def test_they_are_kept_with_the_rest_of_the_scoreboard():
    kept = SituationTracker()
    assert kept.details == UNREAD
    kept.update(Situation(1, 900, details=KNOWN))
    assert kept.details == KNOWN
    # A new scoreboard says it anew. Only the wind stays where it is not clear.
    kept.update(Situation(1, 860, details=Details(yard_line=33)))
    assert kept.details == Details(33, None, 9, "SW")
    # One whose score cannot be read takes nothing away.
    kept.update_clear(Situation(1, 860, details=Details(on_away_side=False)))
    assert kept.details == Details(33, False, 9, "SW")


@pytest.mark.parametrize(
    "change",
    [
        lambda kept: kept.see_results(2, 7, None),
        lambda kept: kept.forget_down(),
        lambda kept: kept.start_after_toss(True),
    ],
)
def test_after_a_play_only_the_wind_still_counts(change):
    kept = SituationTracker(1, 900, details=KNOWN)
    change(kept)
    assert kept.details == Details(wind_speed=9, wind_direction="SW")
