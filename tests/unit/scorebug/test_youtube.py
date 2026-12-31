"""A real YouTube window, where only the scoreboard tells where the game is."""

import threading
import time
from math import ceil

import numpy as np
import pytest

from athc.scorebug.picture import Picture
from athc.scorebug.video.locate import (
    GRAY_DARKEST,
    GRAY_LIGHTEST,
    MAX_SIDE_CHANGE,
    MIN_GREEN_PICTURE,
    SIDE_NOISE,
    cut_sides,
    may_be_play_calling,
    same_sides,
)
from athc.scorebug.video.watcher import LOST_AFTER, Watcher


@pytest.fixture
def now(monkeypatch):
    now = [100.0]
    monkeypatch.setattr("athc.scorebug.video.watcher.time.monotonic", lambda: now[0])
    return now


@pytest.fixture
def watcher(frame, now):
    """A watcher that has seen one score screen."""
    watcher = Watcher()
    window = frame("youtube_score_6_0")
    watcher.take(window)
    watcher.locate(window)
    watcher.take(window)
    assert str(watcher.display) == "Denver 6, Pittsburgh 0"
    assert watcher.in_the_way
    return watcher


def test_keeps_the_picture_through_the_play(frame, now, watcher):
    window = frame("youtube_gameplay")
    found = watcher.picture
    for _ in range(3):
        watcher.take(window)
        watcher.locate(window)
        now[0] += LOST_AFTER + 1
    assert watcher.picture == found
    assert not watcher.lost
    assert not watcher.in_the_way
    # The clock on the field was read as well.
    assert watcher.display is not None
    assert (watcher.display.quarter, watcher.display.seconds_left) == (2, 12 * 60 + 58)
    assert (watcher.display.away_timeouts, watcher.display.home_timeouts) == (3, 3)


@pytest.mark.parametrize("name", ["youtube_gameplay", "youtube_play_clock_30"])
def test_a_field_on_youtube_has_no_injury_message(frame, watcher, name):
    watcher.take(frame(name))
    assert not watcher.in_the_way
    assert not watcher.injury_up


def test_notices_the_page_was_scrolled(frame, now, watcher):
    scrolled = np.roll(frame("youtube_gameplay"), -150, axis=0)
    watcher.locate(scrolled)
    now[0] += LOST_AFTER + 1
    assert watcher.lost
    watcher.locate(frame("youtube_score_6_0"))
    assert not watcher.lost


def test_new_video_is_located_afresh(frame, now, watcher):
    watcher.new_game()
    watcher.locate(frame("youtube_gameplay"))
    now[0] += LOST_AFTER + 1
    assert watcher.lost


@pytest.mark.parametrize(
    ("pixels", "change", "same"),
    [
        (round(1000 * MAX_SIDE_CHANGE), 255, True),
        (round(1000 * MAX_SIDE_CHANGE) + 1, 255, False),
        (1000, SIDE_NOISE, True),
        (1000, SIDE_NOISE + 1, False),
    ],
)
def test_how_much_the_sides_may_change(pixels, change, same):
    before = np.zeros(1000, np.uint8)
    after = before.copy()
    after[:pixels] = change
    assert same_sides(before, after) is same


def test_picture_as_wide_as_the_window_has_no_sides():
    window = np.zeros((480, 616, 3), np.uint8)
    sides = cut_sides(window, Picture(0, 0, 1))
    assert sides.size == 0
    assert same_sides(sides, sides)
    assert not same_sides(sides, cut_sides(window, Picture(20, 0, 1)))


def test_reads_a_total_with_a_9_and_both_names_at_once(frame):
    watcher = Watcher()
    window = frame("youtube_score_9_42")
    watcher.take(window)
    watcher.locate(window)
    watcher.take(window)
    assert str(watcher.display) == "Miami 9, San Diego 42"


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("youtube_score_6_0", True),
        ("one_frame_7_0", True),
        ("half_drawn_15_6", True),
        ("youtube_gameplay", False),
        ("menu", False),
        ("halftime", False),
    ],
)
def test_spots_what_may_be_a_play_calling_screen(frame, name, expected):
    assert may_be_play_calling(frame(name)) is expected


@pytest.mark.parametrize(
    ("shade", "expected"),
    [
        (GRAY_DARKEST - 1, False),
        (GRAY_DARKEST, True),
        (GRAY_LIGHTEST, True),
        (GRAY_LIGHTEST + 1, False),
    ],
)
def test_which_grays_count(shade, expected):
    assert may_be_play_calling(np.full((60, 60, 3), shade, np.uint8)) is expected


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("final_28_14", True),
        ("one_frame_7_0", True),
        ("half_drawn_7_3", True),
        ("garbled_scoreboard", True),
        ("time_out_empty_box", True),
        ("gameplay", False),
        ("snow_kick_1", False),
        ("snow_kick_2", False),
        ("referee_snow", False),
    ],
)
def test_a_snowy_field_is_no_play_calling_screen(frame, name, expected):
    assert may_be_play_calling(frame(name), Picture(0, 0, 1)) is expected


# Every twelfth pixel is looked at, across and down.
LOOKED_AT = 40 * 52
LEAST_GREENS = ceil(LOOKED_AT * MIN_GREEN_PICTURE)


@pytest.mark.parametrize(
    ("greens", "expected"), [(LEAST_GREENS, True), (LEAST_GREENS - 1, False)]
)
def test_how_much_green_a_play_calling_screen_needs(greens, expected):
    looked_at = np.full((LOOKED_AT, 3), 150, np.uint8)
    looked_at[:greens] = 0, 100, 0
    small = looked_at.reshape(40, 52, 3)
    window = small.repeat(12, axis=0).repeat(12, axis=1)[:, :616]
    assert may_be_play_calling(window, Picture(0, 0, 1)) is expected


def test_catches_a_score_screen_that_is_gone_before_the_search(frame):
    watcher = Watcher()
    threading.Thread(target=watcher._keep_located, daemon=True).start()
    try:
        watcher.take(frame("youtube_score_6_0"))
        deadline = time.monotonic() + 20
        while watcher.picture is None and time.monotonic() < deadline:
            watcher.take(frame("youtube_gameplay"))
            time.sleep(0.02)
        watcher.take(frame("youtube_gameplay"))
        assert str(watcher.display) == "Denver 6, Pittsburgh 0"
        assert not watcher.in_the_way
    finally:
        watcher.stop()
