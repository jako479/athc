"""Reading the score off real frames."""

import numpy as np
import pytest

from athc.scorebug.picture import CLIENT_LEFT, CLIENT_SCALE, CLIENT_TOP, Picture
from athc.scorebug.video import scoreboard
from athc.scorebug.video.scoreboard import (
    MAX_LABEL_SPREAD,
    MIN_LEAD,
    MIN_MATCH,
    NumberRead,
    Score,
    align,
    cut_names,
    cut_strip,
    read_score,
)
from tests.unit.scorebug.conftest import without_totals

WHOLE_FRAME = Picture(0, 0, 1)

REAL_SCORES = [
    ("one_frame_7_0", Score(7, 0)),
    ("one_frame_14_3", Score(14, 3)),
    ("final_28_14", Score(28, 14)),
    ("score_18_14", Score(18, 14)),
]


def read(image, picture=WHOLE_FRAME):
    aligned = align(cut_strip(image, picture), picture)
    return aligned and read_score(cut_strip(image, aligned))


@pytest.mark.parametrize(("name", "score"), REAL_SCORES)
def test_reads_real_score_screens(frame, name, score):
    assert read(frame(name)) == score


@pytest.mark.parametrize(
    ("name", "score", "scale"),
    [("score_18_14", Score(18, 14), scale) for scale in (0.9, 1.2, 2.25)],
)
def test_reads_at_any_player_size_even_if_slightly_misplaced(
    in_window, name, score, scale
):
    image = in_window(name, scale, 120, 0)
    assert read(image, Picture(120.5, -0.5, scale * 1.003)) == score


@pytest.mark.parametrize("name", ["overtime_kickoff"])
def test_reads_the_score_in_overtime(frame, name):
    # The box on the word TOTAL, which the scoreboard is found by, is no trouble.
    assert read(frame(name)) == Score(24, 24)


@pytest.mark.parametrize("scale", [0.9, 1.5])
@pytest.mark.parametrize("name", ["overtime_kickoff"])
def test_reads_the_score_in_overtime_at_any_player_size(in_window, name, scale):
    image = in_window(name, scale, 120, 0)
    assert read(image, Picture(120.5, -0.5, scale * 1.003)) == Score(24, 24)


def test_reads_a_smeared_screen_captured_live_from_chrome(frame):
    picture = Picture(0.865, 0.102, 1.50365)
    assert read(frame("live_capture_18_14"), picture) == Score(18, 14)


@pytest.mark.parametrize("name", ["gameplay", "results"])
def test_other_screens_are_not_score_screens(frame, name):
    assert align(cut_strip(frame(name), WHOLE_FRAME), WHOLE_FRAME) is None


@pytest.mark.parametrize(
    ("name", "score"),
    [
        ("half_drawn_15_6", Score(15, 6)),
        ("half_drawn_7_3", Score(7, 3)),
        ("garbled_scoreboard", Score(20, 20)),
        ("no_score_2nd", Score(0, 0)),
        ("no_score_overtime", Score(20, 20)),
    ],
)
def test_reads_the_score_of_a_half_drawn_scoreboard(frame, name, score):
    # A video can leave out rows of it. The totals are large enough for that.
    assert read(frame(name)) == score


def test_without_its_totals_it_has_no_score(frame):
    assert read(without_totals(frame("final_28_14"))) is None


def test_corrects_a_misplaced_picture(in_window):
    image = in_window("final_28_14", 1.5, 100, 50)
    guess = Picture(101, 49, 1.505)
    found = align(cut_strip(image, guess), guess)
    assert found is not None
    assert found.scale == pytest.approx(1.5, abs=0.004)
    assert found.left == pytest.approx(100, abs=0.8)
    assert found.top == pytest.approx(50, abs=0.8)


@pytest.mark.parametrize(
    ("match", "lead", "score"),
    [
        (MIN_MATCH, MIN_LEAD, Score(14, 7)),
        (MIN_MATCH - 0.001, MIN_LEAD, None),
        (MIN_MATCH, MIN_LEAD - 0.001, None),
    ],
)
def test_both_totals_must_be_clear(monkeypatch, match, lead, score):
    totals = iter((NumberRead(14, 1, 1), NumberRead(7, match, lead)))
    monkeypatch.setattr(scoreboard, "read_number", lambda *_: next(totals))
    assert read_score(np.zeros((68, 608), np.uint8)) == score


@pytest.mark.parametrize(("kind", "highest"), [("wind", 45), ("total", 99)])
def test_every_number_reads_back_as_itself(kind, highest):
    x, y = (374, 250) if kind == "wind" else (300, 239)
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


@pytest.mark.parametrize(("name", "score"), [("timeouts_3_1", Score(18, 14))])
def test_reads_the_score_of_a_bad_stream(in_bad_stream, name, score):
    assert read(in_bad_stream(name), Picture(0.15, 0.15, 1.3)) == score


def test_skips_a_tiny_digit_that_looks_different_when_blurred(monkeypatch):
    values = iter([3, 2, 3, 3])
    monkeypatch.setattr(
        scoreboard,
        "_read_number",
        lambda *_, **__: NumberRead(next(values), 0.9, 0.5),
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
