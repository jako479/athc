"""Keeping the last good score, and the down that the results of a play told."""

import pytest

from athc.scorebug.video.reader import ScoreTracker
from athc.scorebug.video.scoreboard import Score
from athc.scorebug.video.situation import SituationTracker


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


@pytest.mark.parametrize(
    ("told", "has_ball"), [(True, True), (False, False), (None, True)]
)
def test_the_results_of_a_play_change_the_down_and_the_ball_alone(told, has_ball):
    tracker = SituationTracker(3, 125, 2, 1, 3, 7, away_has_ball=True)
    tracker.see_results(1, 10, told)
    assert tracker == SituationTracker(3, 125, 2, 1, 1, 10, away_has_ball=has_ball)
