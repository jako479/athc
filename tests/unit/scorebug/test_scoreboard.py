"""Reading the score off real frames."""

import numpy as np
import pytest

from athc.scorebug.picture import CLIENT_LEFT, CLIENT_SCALE, CLIENT_TOP, Picture
from athc.scorebug.video import scoreboard
from athc.scorebug.video.scoreboard import (
    MAX_LABEL_SPREAD,
    MIN_LEAD,
    MIN_MATCH,
    SHARP,
    NumberRead,
    Score,
    _is_whole,
    align,
    confirm_total,
    cut_names,
    cut_strip,
    read_score,
)

WHOLE_FRAME = Picture(0, 0, 1)

REAL_SCORES = [
    ("one_frame_7_0", Score(7, 0)),
    ("one_frame_14_3", Score(14, 3)),
    ("final_28_14", Score(28, 14)),
    ("score_18_14", Score(18, 14)),
    ("final_18_21", Score(18, 21)),
]
OVERTIME_SCREENS = ["overtime_kickoff", "overtime_1st_down", "overtime_4th_down"]


def read(image, picture=WHOLE_FRAME):
    aligned = align(cut_strip(image, picture), picture)
    return aligned and read_score(cut_strip(image, aligned))


@pytest.mark.parametrize(("name", "score"), REAL_SCORES)
def test_reads_real_score_screens(frame, name, score):
    assert read(frame(name)) == score


@pytest.mark.parametrize(
    ("name", "score", "scale"),
    [
        *((*each, scale) for each in REAL_SCORES for scale in (0.9, 1.5)),
        # The hardest one: its last 08 can look almost like 00.
        *(("score_18_14", Score(18, 14), scale) for scale in (1.2, 2.25)),
    ],
)
def test_reads_at_any_player_size_even_if_slightly_misplaced(
    in_window, name, score, scale
):
    image = in_window(name, scale, 120, 0)
    assert read(image, Picture(120.5, -0.5, scale * 1.003)) == score


@pytest.mark.parametrize("name", OVERTIME_SCREENS)
def test_reads_the_score_in_overtime(frame, name):
    # The box on the word TOTAL, which the scoreboard is found by, is no trouble.
    assert read(frame(name)) == Score(24, 24)


# The scoreboard of the 1st down looks just like that of the 4th.
@pytest.mark.parametrize("scale", [0.9, 1.5])
@pytest.mark.parametrize("name", ["overtime_kickoff", "overtime_4th_down"])
def test_reads_the_score_in_overtime_at_any_player_size(in_window, name, scale):
    image = in_window(name, scale, 120, 0)
    assert read(image, Picture(120.5, -0.5, scale * 1.003)) == Score(24, 24)


def test_reads_a_smeared_screen_captured_live_from_chrome(frame):
    # The last 08 looks almost like 00 here; the total settles it.
    picture = Picture(0.865, 0.102, 1.50365)
    assert read(frame("live_capture_18_14"), picture) == Score(18, 14)


@pytest.mark.parametrize("scale", [1.0, 1.5])
@pytest.mark.parametrize("name", ["half_drawn_7_3", "half_drawn_15_6"])
def test_rejects_half_drawn_score_screens(in_window, name, scale):
    assert read(in_window(name, scale, 0, 0), Picture(0, 0, scale)) is None


@pytest.mark.parametrize("name", ["menu", "gameplay", "results"])
def test_other_screens_are_not_score_screens(frame, name):
    assert align(cut_strip(frame(name), WHOLE_FRAME), WHOLE_FRAME) is None


@pytest.mark.parametrize(
    ("rows", "score"),
    [
        (222, Score(28, 14)),
        # Through the visitors' points.
        (228, None),
        (234, None),
        # Over the last rows of the 28, over the numbers of the quarters, and over the
        # first rows of the 14.
        (240, Score(28, 14)),
        (246, Score(28, 14)),
        (252, Score(28, 14)),
        # Through the home team's points.
        (258, None),
        (264, None),
        (270, Score(28, 14)),
    ],
)
def test_a_blanked_band_never_gives_a_wrong_score(frame, rows, score):
    image = frame("final_28_14")
    image[rows : rows + 6] = image[219, 60]
    assert read(image) == score


def test_mixing_two_score_screens_is_rejected(frame):
    # Old totals with new quarters: the numbers no longer add up.
    image = frame("final_28_14")
    image[:, 280:320] = frame("one_frame_14_3")[:, 280:320]
    assert read(image) is None


def test_corrects_a_misplaced_picture(in_window):
    image = in_window("final_28_14", 1.5, 100, 50)
    guess = Picture(101, 49, 1.505)
    found = align(cut_strip(image, guess), guess)
    assert found is not None
    assert found.scale == pytest.approx(1.5, abs=0.004)
    assert found.left == pytest.approx(100, abs=0.8)
    assert found.top == pytest.approx(50, abs=0.8)


def number(value, match=1.0, lead=1.0, ties=()):
    return NumberRead(value, match, lead, (value, *ties))


@pytest.mark.parametrize(
    ("match", "lead", "total"),
    [
        (MIN_MATCH, MIN_LEAD, 14),
        (MIN_MATCH - 0.001, MIN_LEAD, None),
        (MIN_MATCH, MIN_LEAD - 0.001, None),
    ],
)
def test_total_must_be_clear(match, lead, total):
    quarters = [number(7), number(7), number(0), number(0)]
    assert confirm_total(quarters, number(14, match, lead)) == total


@pytest.mark.parametrize(
    ("match", "total"), [(MIN_MATCH, 14), (MIN_MATCH - 0.001, None)]
)
def test_quarters_must_match_well(match, total):
    quarters = [number(7, match), number(7), number(0), number(0)]
    assert confirm_total(quarters, number(14)) == total


def test_quarters_must_add_up():
    quarters = [number(7), number(6), number(0), number(0)]
    assert confirm_total(quarters, number(14)) is None


def test_total_settles_a_near_tie():
    quarters = [number(0), number(6), number(0), number(0, lead=0.03, ties=(8,))]
    assert confirm_total(quarters, number(14)) == 14
    assert confirm_total(quarters, number(17)) is None


@pytest.mark.parametrize(("kind", "highest"), [("quarter", 59), ("total", 99)])
def test_every_number_reads_back_as_itself(kind, highest):
    x, y = (171, 239) if kind == "quarter" else (300, 239)
    numbers = scoreboard._numbers(kind, x, y)
    assert len(numbers) == highest + 1
    left, top, width, height = scoreboard._window(kind, x, y)
    strip = np.zeros((scoreboard.STRIP_HEIGHT, scoreboard.STRIP_WIDTH), np.float32)
    middle_shift = numbers.shape[1] // 2
    area = np.s_[
        top - scoreboard.STRIP_Y : top - scoreboard.STRIP_Y + height,
        left - scoreboard.STRIP_X : left - scoreboard.STRIP_X + width,
    ]
    for number in range(highest + 1):
        strip[area] = numbers[number, middle_shift].reshape(height, width)
        result = scoreboard.read_number(strip, kind, x, y)
        assert result.value == number
        assert result.lead >= MIN_LEAD
        assert result.could_be == (number,)


@pytest.mark.parametrize(
    ("name", "score"),
    [
        ("one_frame_7_0", Score(7, 0)),
        ("one_frame_14_3", Score(14, 3)),
        ("final_28_14", Score(28, 14)),
        ("timeouts_3_1", Score(18, 14)),
    ],
)
def test_reads_the_score_of_a_bad_stream(in_bad_stream, name, score):
    assert read(in_bad_stream(name), Picture(0.15, 0.15, 1.3)) == score


@pytest.mark.parametrize(
    ("worst", "best", "whole"),
    [
        # Sharp enough, however uneven.
        (SHARP, 1.0, True),
        (SHARP - 0.001, 1.0, False),
        # Soft all over: 0.05 and six tenths of what the best one lacks.
        (0.631, 0.8, True),
        (0.629, 0.8, False),
    ],
)
def test_knows_half_drawn_from_blurry(worst, best, whole):
    assert _is_whole([best, worst, best]) is whole


def test_skips_a_tiny_digit_that_looks_different_when_blurred(monkeypatch):
    values = iter([3, 2, 3, 3])
    monkeypatch.setattr(
        scoreboard,
        "_read_number",
        lambda *_, **__: NumberRead(next(values), 0.9, 0.5, ()),
    )
    area = np.zeros((68, 608), np.uint8)
    assert scoreboard.read_number(area, "down", 538, 237).lead == 0
    assert scoreboard.read_number(area, "down", 538, 237).lead == 0.5


def test_the_names_are_cut_in_the_games_own_pixels():
    # A picture whose every pixel is one of the game's own.
    frame = np.random.default_rng(0).integers(0, 256, (480, 640), np.uint8)
    away, home = cut_names(frame, Picture(-CLIENT_LEFT, -CLIENT_TOP, CLIENT_SCALE))
    assert np.array_equal(away, frame[206:230, 2:114])
    assert np.array_equal(home, frame[247:271, 2:114])


@pytest.mark.parametrize(
    ("across", "down", "fits"),
    [
        (MAX_LABEL_SPREAD, 0, True),
        (MAX_LABEL_SPREAD + 0.01, 0, False),
        (0, 1, True),
        (0, 1.01, False),
    ],
)
def test_the_labels_must_be_in_line(monkeypatch, across, down, fits):
    places = iter([(0.0, 0.0), (across, down)])
    monkeypatch.setattr(scoreboard, "_find_word", lambda *_: next(places))
    found = align(np.zeros((1, 1), np.uint8), WHOLE_FRAME)
    assert (found is not None) == fits
