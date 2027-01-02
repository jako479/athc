"""How far into a video it is, by what its browser tells Windows."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from athc.scorebug.video import video_time
from athc.scorebug.video.video_time import LOOK_EVERY, PLAYING, SKIPPED, VideoTime

VIDEO = "48W18 Dolphins@Bengals"
STARTED = 1_000_000.0
PAUSED = 5


class Session:
    """Something that plays, as Windows lists it."""

    def __init__(self, title: str) -> None:
        self.title = title
        self.tell(0.0, STARTED)

    def tell(self, position: float, at: float, rate=1.0, status=PLAYING) -> None:
        self.position, self.at, self.rate, self.status = position, at, rate, status

    def try_get_media_properties_async(self):
        return SimpleNamespace(get=lambda: SimpleNamespace(title=self.title))

    def get_timeline_properties(self):
        return SimpleNamespace(
            position=timedelta(seconds=self.position),
            last_updated_time=datetime.fromtimestamp(self.at, UTC),
        )

    def get_playback_info(self):
        return SimpleNamespace(playback_status=self.status, playback_rate=self.rate)


class Media:
    """Everything that plays on a PC, and its clocks."""

    def __init__(self, monkeypatch) -> None:
        self.seconds = 0.0
        self.sessions = [Session("Some song"), Session(VIDEO)]
        self.video = self.sessions[1]
        self.times = VideoTime(lambda: lambda: self.sessions)
        monkeypatch.setattr(video_time.time, "time", lambda: STARTED + self.seconds)
        monkeypatch.setattr(video_time.time, "monotonic", lambda: 50.0 + self.seconds)

    def find(self, seconds: float, video: str = VIDEO, ago: float = 0.0):
        """Return how far in the video was this long ago, at this second."""
        self.seconds = seconds
        found = self.times.find(video, 50.0 + seconds - ago)
        return None if found is None else round(found, 3)


@pytest.fixture
def media(monkeypatch):
    return Media(monkeypatch)


def test_goes_on_from_what_was_told_at_the_speed_of_the_video(media):
    media.video.tell(125.0, STARTED)
    assert media.find(4) == 129
    media.video.tell(129.0, STARTED + 4, rate=2.0)
    assert media.find(10) == 141
    # A picture that is read late was there earlier.
    assert media.find(10, ago=0.5) == 140


def test_stands_still_while_the_video_is_paused(media):
    media.video.tell(300.0, STARTED, rate=None, status=PAUSED)
    assert media.find(60) == 300


def test_knows_nothing_of_a_video_that_windows_does_not_list(media):
    assert media.find(1, video="Another one") is None
    # It can start later.
    media.sessions.append(Session("Another one"))
    assert media.find(1 + LOOK_EVERY / 2, video="Another one") is None
    assert media.find(1 + LOOK_EVERY, video="Another one") == 1 + LOOK_EVERY


def test_another_video_in_the_same_browser_is_not_this_one(media):
    assert media.find(1) == 1
    media.video.title = "Another one"
    assert media.find(1 + LOOK_EVERY) is None


def test_a_browser_that_closes_ends_nothing(media, monkeypatch):
    assert media.find(1) == 1

    def refuse():
        raise OSError("gone")

    monkeypatch.setattr(media.video, "get_timeline_properties", refuse)
    assert media.find(2) is None


@pytest.mark.parametrize(
    ("told", "is_skip"),
    [
        (10 + SKIPPED, False),
        (10 + SKIPPED + 0.1, True),
        (10 - SKIPPED, False),
        (10 - SKIPPED - 0.1, True),
    ],
)
def test_a_position_that_does_not_follow_is_a_skip(media, told, is_skip):
    media.find(9)
    assert not media.times.was_skipped()
    media.video.tell(told, STARTED + 10)
    media.find(10)
    assert media.times.was_skipped() is is_skip
    # Once.
    media.find(11)
    assert not media.times.was_skipped()


def test_a_pause_and_another_speed_are_no_skips(media):
    media.find(5)
    media.video.tell(5.0, STARTED + 5, status=PAUSED)
    media.find(60)
    media.video.tell(5.0, STARTED + 60, rate=2.5)
    media.find(70)
    media.video.tell(30.0, STARTED + 70, rate=1.0)
    media.find(80)
    assert not media.times.was_skipped()


def test_another_video_is_no_skip(media):
    media.find(5)
    media.sessions[0].tell(900.0, STARTED)
    assert media.find(6, video="Some song") == 906
    assert not media.times.was_skipped()
