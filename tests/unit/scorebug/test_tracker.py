"""Keeping the last good score."""

import pytest

from athc.scorebug.video.reader import ScoreTracker
from athc.scorebug.video.scoreboard import Score


def tracker_at(away: int, home: int) -> ScoreTracker:
    tracker = ScoreTracker()
    assert tracker.update(Score(away, home))
    return tracker


def test_unreadable_frames_keep_the_last_score():
    tracker = tracker_at(7, 0)
    for _ in range(1000):
        assert not tracker.update(None)
    assert tracker.score == Score(7, 0)


@pytest.mark.parametrize("read", [Score(8, 3), Score(7, 3 + 8)])
def test_likely_gain_counts_from_a_single_frame(read):
    tracker = tracker_at(7, 3)
    assert tracker.update(read)
    assert tracker.score == read


@pytest.mark.parametrize("read", [Score(7, 12), Score(16, 3), Score(6, 3), Score(7, 2)])
def test_unlikely_score_must_be_read_twice(read):
    tracker = tracker_at(7, 3)
    assert not tracker.update(read)
    assert tracker.score == Score(7, 3)
    assert not tracker.update(None)
    assert tracker.update(read)
    assert tracker.score == read


def test_known_score_in_between_clears_an_unlikely_one():
    tracker = tracker_at(7, 3)
    tracker.update(Score(0, 0))
    tracker.update(Score(7, 3))
    assert not tracker.update(Score(0, 0))
    assert tracker.score == Score(7, 3)


def test_two_different_unlikely_scores_do_not_confirm_each_other():
    tracker = tracker_at(7, 3)
    assert not tracker.update(Score(0, 0))
    assert not tracker.update(Score(30, 30))
    assert tracker.score == Score(7, 3)
