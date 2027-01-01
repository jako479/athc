"""The driver of YouTube in Chrome, which goes by where Chrome says that the video is."""

import dataclasses
import math
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any, cast

import numpy as np
import pytest

from athc.scorebug import windows
from athc.scorebug.display import Cover, Record
from athc.scorebug.picture import Image, Picture
from athc.scorebug.video import chrome
from athc.scorebug.video import watcher as driver
from athc.scorebug.video.chrome import (
    IN_ANOTHER_WINDOW,
    IN_MINIPLAYER,
    NOT_TOLD,
    ChromeVideos,
    ChromeWatcher,
    VideoPlace,
)
from athc.scorebug.video.game_in_video import GameInVideo
from athc.scorebug.video.reader import GameReader
from athc.scorebug.windows import Rect
from tests.unit.scorebug.conftest import CLIP_FRAME, Said, count_alone
from tests.unit.scorebug.test_game_in_video import (
    FULL_SCREEN,
    HALF_DRAWN,
    NORMAL,
    InWindow,
    is_at,
)

WINDOW = 7
VIDEO_NAME = "48W1 Broncos@Vikings"
# The page without Chrome's own rows above it.
PAGE = Rect(0, 90, 1920, 990)
# The game in every widescreen video of the league.
GAME = GameInVideo.of(Picture(203, 143, 1.5), Rect(25, 143, 1280, 720))


class StandIn:
    """In place of what asks Chrome: the test says where the video is."""

    def __init__(self) -> None:
        self.games: dict[str, GameInVideo] = {}
        # Asked long after any frame, unless a test says otherwise.
        self.place: VideoPlace | None = VideoPlace(
            (1920, 1080), NORMAL[0], PAGE, asked_at=math.inf
        )
        self.watched: list[int] = []
        self.forgotten: list[int] = []

    def change(self, **changes: Any) -> None:
        assert self.place is not None
        self.place = dataclasses.replace(self.place, **changes)

    def find_place(self, _handle: int) -> VideoPlace | None:
        return self.place

    def watch(self, handle: int) -> None:
        self.watched.append(handle)

    def forget(self, handle: int) -> None:
        self.forgotten.append(handle)


class FedWatcher(ChromeWatcher):
    """The real one, but its search gets its frames from the test."""

    def __init__(self, videos: StandIn, now: list[float]) -> None:
        super().__init__(WINDOW, cast(ChromeVideos, videos))
        self.video = VIDEO_NAME
        self.now = now
        self.fed: Image | None = None
        # Something that happens while the search is at work on a frame.
        self.meanwhile: Callable[[], None] = lambda: None

    def _wait_for_frame(self) -> Image | None:
        return self.fed

    def search(self, frame: Image, settles: bool = True) -> None:
        """Search a frame, long after the video moved last unless it says otherwise."""
        if settles:
            self.follow()
            self.now[0] += 1.1
        self.fed = frame
        self._search_once()


@pytest.fixture
def now(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    now = [100.0]
    monkeypatch.setattr("athc.scorebug.video.chrome.time.monotonic", lambda: now[0])
    return now


@pytest.fixture
def videos() -> StandIn:
    return StandIn()


@pytest.fixture(autouse=True)
def desk(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """The window on the desktop, and whether another one covers it."""
    desk = SimpleNamespace(rect=Rect(0, 0, 1920, 1080), is_covered=False)
    monkeypatch.setattr(windows, "get_rect", lambda _: desk.rect)
    monkeypatch.setattr(windows, "is_clear", lambda *_: not desk.is_covered)
    return desk


@pytest.fixture
def watcher(
    videos: StandIn, now: list[float], monkeypatch: pytest.MonkeyPatch
) -> FedWatcher:
    monkeypatch.setattr(chrome, "SEARCH_EVERY", 0)
    monkeypatch.setattr(chrome, "CHECK_EVERY", 0)
    watcher = FedWatcher(videos, now)

    def wait(seconds: float) -> bool:
        now[0] += seconds
        return False

    monkeypatch.setattr(watcher.closed, "wait", wait)
    for name in "find_game", "set_right":
        real = getattr(chrome, name)

        def search(*asked: Any, real: Callable[..., Any] = real) -> Any:
            found = real(*asked)
            watcher.meanwhile()
            return found

        monkeypatch.setattr(chrome, name, search)
    return watcher


@pytest.fixture
def known(watcher: FedWatcher, videos: StandIn, in_window: InWindow) -> FedWatcher:
    """A watcher that knows where the game is, and has read one score."""
    videos.games[VIDEO_NAME] = GAME
    watcher.follow()
    watcher.take(in_window("one_frame_7_0", *NORMAL[1]))
    assert str(watcher.display) == "Denver 7, Minnesota 0"
    return watcher


def test_the_first_scoreboard_tells_where_the_game_is(
    watcher: FedWatcher, videos: StandIn, in_window: InWindow
):
    window = in_window("final_28_14", *NORMAL[1])
    assert not watcher.take(window)
    assert watcher.picture is None
    watcher.search(window)
    assert is_at(watcher.picture, *NORMAL[1])
    assert str(watcher.display) == "Denver 28, Minnesota 14"
    assert list(videos.games) == [VIDEO_NAME]


def test_a_game_that_is_found_is_news_before_the_search_rests(
    watcher: FedWatcher, in_window: InWindow, monkeypatch
):
    order = []
    watcher.follow()
    watcher.on_news = lambda: order.append(watcher.picture is not None)
    monkeypatch.setattr(watcher.closed, "wait", lambda _: order.append("rest"))
    watcher.search(in_window("one_frame_7_0", *NORMAL[1]))
    assert order[-2:] == [True, "rest"]


def test_news_that_fails_does_not_end_the_search(
    watcher: FedWatcher, in_window: InWindow, monkeypatch, said: Said
):
    def fail() -> None:
        raise ValueError("no news")

    monkeypatch.setattr(watcher, "_tell_news", fail)
    watcher.search(in_window("one_frame_7_0", *NORMAL[1]))
    assert "ValueError: no news" in "".join(said.of("WARNING"))


def test_without_a_scoreboard_there_is_no_game(
    watcher: FedWatcher, videos: StandIn, in_window: InWindow
):
    watcher.search(in_window("gameplay", *NORMAL[1]))
    assert watcher.picture is None
    assert not videos.games


def test_the_game_moves_with_the_video(known: FedWatcher, videos: StandIn):
    frames, score = known.frames, str(known.display)
    # The window was resized.
    videos.change(window=(1300, 900), video=Rect(16, 143, 876, 493))
    known.follow()
    assert is_at(known.picture, 1.0266, 137.8, 143)
    assert known.frames == frames
    assert (str(known.display), known.lost) == (score, False)


def test_goes_on_reading_at_the_new_place(
    watcher: FedWatcher, videos: StandIn, in_window: InWindow
):
    videos.games[VIDEO_NAME] = GAME
    assert watcher.take(in_window("one_frame_7_0", *NORMAL[1]))
    videos.change(video=FULL_SCREEN[0], page=Rect(0, 0, 1920, 1080))
    assert watcher.take(in_window("one_frame_14_3", *FULL_SCREEN[1]))
    assert str(watcher.display) == "Denver 14, Minnesota 3"


def test_a_long_play_loses_nothing(
    known: FedWatcher, now: list[float], in_window: InWindow
):
    picture = known.picture
    windows = [
        in_window(name, *NORMAL[1])
        for name in ("gameplay", "snow_kick_1", "referee_snow")
    ]
    for turn in range(6):
        window = windows[turn % len(windows)]
        known.take(window)
        known.search(window)
        now[0] += 600
        assert (known.lost, known.picture) == (False, picture)
    assert str(known.display) == "Denver 7, Minnesota 0"


def test_a_scoreboard_sets_a_known_place_right(
    known: FedWatcher, videos: StandIn, in_window: InWindow
):
    videos.games[VIDEO_NAME] = GameInVideo.of(Picture(205, 141, 1.503), NORMAL[0])
    known.search(in_window("one_frame_14_3", *NORMAL[1]))
    assert is_at(known.picture, *NORMAL[1])


def test_a_frame_of_another_size_is_not_read(
    known: FedWatcher, videos: StandIn, in_window: InWindow
):
    videos.change(window=(1300, 900))
    window = in_window("one_frame_14_3", *NORMAL[1])
    assert not known.take(window)
    known.search(window)
    assert str(known.display) == "Denver 7, Minnesota 0"
    assert (known.picture is not None, known.lost) == (True, False)


def test_another_shape_hides_the_game(known: FedWatcher, videos: StandIn):
    videos.change(video=Rect(265, 143, 540, 720))
    known.follow()
    assert (known.picture, known.lost, known.why_no_picture) == (None, False, None)
    videos.change(video=NORMAL[0])
    known.follow()
    assert is_at(known.picture, *NORMAL[1])
    assert str(known.display) == "Denver 7, Minnesota 0"


def test_a_new_video_during_the_search(
    watcher: FedWatcher, videos: StandIn, in_window: InWindow
):
    def next_video() -> None:
        watcher.video = "48W2 Giants@Jaguars"
        watcher.new_game()

    watcher.meanwhile = next_video
    watcher.search(in_window("final_28_14", *NORMAL[1]))
    assert (watcher.picture, videos.games) == (None, {})


def test_a_resize_during_the_search(
    watcher: FedWatcher, videos: StandIn, in_window: InWindow
):
    watcher.meanwhile = lambda: videos.change(video=Rect(25, 143, 900, 506))
    watcher.search(in_window("final_28_14", *NORMAL[1]))
    assert videos.games == {}


@pytest.mark.parametrize("is_known", [False, True])
def test_a_scroll_that_chrome_tells_late(
    watcher: FedWatcher,
    videos: StandIn,
    now: list[float],
    in_window: InWindow,
    monkeypatch,
    is_known,
):
    """The frame shows the video 3 pixels higher, and Chrome still tells the old place."""
    if is_known:
        videos.games[VIDEO_NAME] = GAME
    before = dict(videos.games)
    videos.change(asked_at=now[0])
    watcher.follow()
    now[0] += 10
    find_place = videos.find_place

    def answer(handle: int) -> VideoPlace | None:
        if now[0] >= 110.6:
            videos.change(video=Rect(25, 140, 1280, 720), asked_at=now[0])
        elif now[0] >= 110.3:
            videos.change(asked_at=now[0])  # asked again, but it does not know yet
        return find_place(handle)

    monkeypatch.setattr(videos, "find_place", answer)
    watcher.search(in_window("final_28_14", 1.5, 203, 140), settles=False)
    assert videos.games == before
    # Once it is told, the same frame is right.
    videos.change(asked_at=math.inf)
    watcher.search(in_window("final_28_14", 1.5, 203, 140))
    assert is_at(watcher.picture, 1.5, 203, 140)


@pytest.mark.parametrize(("seconds", "is_kept"), [(1.0, False), (1.1, True)])
def test_a_scroll_that_chrome_tells_early(
    watcher: FedWatcher,
    videos: StandIn,
    now: list[float],
    in_window: InWindow,
    seconds,
    is_kept,
):
    """A frame right after can still show the video where it was before."""
    window = in_window("final_28_14", *NORMAL[1])
    watcher.follow()
    now[0] += 10
    videos.change(video=Rect(25, 140, 1280, 720))
    watcher.follow()
    now[0] += seconds
    watcher.search(window, settles=False)
    assert bool(videos.games) is is_kept


def test_a_scroll_while_a_frame_is_waited_for(
    watcher: FedWatcher,
    videos: StandIn,
    now: list[float],
    in_window: InWindow,
    monkeypatch,
):
    window = in_window("final_28_14", *NORMAL[1])
    watcher.follow()
    now[0] += 10

    def wait() -> Image:
        videos.change(video=Rect(25, 140, 1280, 720))
        return window

    monkeypatch.setattr(watcher, "_wait_for_frame", wait)
    watcher._search_once()
    assert videos.games == {}


@pytest.mark.parametrize(("late", "is_kept"), [(1.0, False), (1.1, True)])
def test_how_late_chrome_has_to_be_asked(
    watcher: FedWatcher,
    videos: StandIn,
    now: list[float],
    in_window: InWindow,
    late,
    is_kept,
):
    watcher.follow()
    now[0] += 10
    videos.change(asked_at=now[0] + late)
    watcher.search(in_window("final_28_14", *NORMAL[1]), settles=False)
    assert bool(videos.games) is is_kept


def test_a_frame_of_the_last_video_is_not_searched(
    watcher: FedWatcher, videos: StandIn, now: list[float], in_window: InWindow
):
    window = in_window("final_28_14", *NORMAL[1])
    watcher.video = "48W2 Giants@Jaguars"
    watcher.new_game()
    now[0] += 1.0
    watcher.search(window, settles=False)
    assert videos.games == {}
    now[0] += 0.1
    watcher.search(window, settles=False)
    assert list(videos.games) == ["48W2 Giants@Jaguars"]


def test_the_title_changes_just_before_a_search(
    watcher: FedWatcher, videos: StandIn, in_window: InWindow
):
    """The app names the video first, and starts its game a moment later."""
    watcher.follow()
    watcher.now[0] += 10
    watcher.video = "48W2 Giants@Jaguars"
    watcher.meanwhile = watcher.new_game
    watcher.search(in_window("final_28_14", *NORMAL[1]), settles=False)
    assert (videos.games, watcher.display) == ({}, None)


def test_the_title_changes_right_after_a_search(
    watcher: FedWatcher, videos: StandIn, in_window: InWindow, monkeypatch
):
    def was_there(*_: object) -> bool:
        watcher.video = "48W2 Giants@Jaguars"
        return True

    monkeypatch.setattr(watcher, "_was_there", was_there)
    watcher.search(in_window("final_28_14", *NORMAL[1]))
    assert (videos.games, watcher.display) == ({}, None)


def test_the_video_changes_while_a_frame_is_waited_for(
    watcher: FedWatcher, videos: StandIn, in_window: InWindow, monkeypatch
):
    window = in_window("final_28_14", *NORMAL[1])

    def wait() -> Image:
        watcher.video = "48W2 Giants@Jaguars"
        return window

    watcher.follow()
    watcher.now[0] += 10
    monkeypatch.setattr(watcher, "_wait_for_frame", wait)
    watcher._search_once()
    assert videos.games == {}


def test_a_new_video_has_no_place_yet(known: FedWatcher, videos: StandIn):
    known.video = "48W2 Giants@Jaguars"
    known.new_game()
    known.follow()
    assert known.picture is None
    # And the last one is not forgotten.
    known.video = VIDEO_NAME
    known.new_game()
    known.follow()
    assert is_at(known.picture, *NORMAL[1])


def test_a_paused_watcher_does_not_search(
    watcher: FedWatcher, videos: StandIn, in_window: InWindow
):
    watcher.paused = True
    watcher.search(in_window("final_28_14", *NORMAL[1]))
    assert (watcher.picture, videos.games) == (None, {})


def test_an_error_does_not_end_the_search(
    watcher: FedWatcher, in_window: InWindow, said: Said
):
    def fail() -> None:
        raise ValueError("a bad frame")

    window = in_window("final_28_14", *NORMAL[1])
    watcher.meanwhile = fail
    watcher.search(window)
    assert "a bad frame" in "".join(said.of("WARNING"))
    watcher.meanwhile = lambda: None
    watcher.search(window)
    assert is_at(watcher.picture, *NORMAL[1])


def test_another_video_with_the_same_title_is_looked_at_anew(
    known: FedWatcher, videos: StandIn, in_window: InWindow
):
    """Some games have a second part, or a second version, in another shape."""
    whole = Rect(0, 0, 1386, 1080)
    videos.change(video=whole)
    known.follow()
    assert known.picture is None
    # An advertisement of that shape has no scoreboard, so nothing changes.
    known.search(in_window("gameplay", 2.25, 0, 0))
    assert (known.picture, videos.games[VIDEO_NAME]) == (None, GAME)
    known.search(in_window("one_frame_14_3", 2.25, 0, 0))
    assert is_at(known.picture, 2.25, 0, 0)
    assert str(known.display) == "Denver 14, Minnesota 3"


@pytest.mark.parametrize("first", ["half_drawn_15_6", "garbled_scoreboard"])
def test_the_next_good_scoreboard_tells_the_place(
    watcher: FedWatcher, videos: StandIn, in_window: InWindow, first
):
    watcher.search(in_window(first, *NORMAL[1]))
    assert watcher.display is None
    assert watcher.picture is None or is_at(watcher.picture, *NORMAL[1], within=2)
    watcher.search(in_window("final_28_14", *NORMAL[1]))
    assert is_at(watcher.picture, *NORMAL[1])
    watcher.take(in_window("final_28_14", *NORMAL[1]))
    assert str(watcher.display) == "Denver 28, Minnesota 14"


@pytest.mark.parametrize("name", ["blank", *HALF_DRAWN])
def test_a_scoreboard_that_is_not_drawn_hides_nothing(
    known: FedWatcher, videos: StandIn, now: list[float], in_window: InWindow, name
):
    window, score = in_window(name, *NORMAL[1]), str(known.display)
    for _ in range(4):
        known.take(window)
        known.search(window)
        now[0] += 30
        assert is_at(known.picture, *NORMAL[1], within=2)
        assert (known.lost, known.on_break, known.may_be_old) == (False, False, False)
        assert known.cover is not Cover.SCREEN
    assert str(known.display) == score


def test_never_on_the_miniplayer(
    known: FedWatcher, videos: StandIn, now: list[float], in_window: InWindow
):
    before, game = known.picture, known.game
    mini = Rect(1500, 830, 400, 225)
    videos.change(video=mini, is_mini=True)
    known.follow()
    assert (known.picture, known.why_no_picture) == (None, IN_MINIPLAYER)
    # Not even with a scoreboard up in it, however long it takes.
    window = in_window("one_frame_14_3", 0.46875, 1555.625, 830)
    for _ in range(3):
        assert not known.take(window)
        known.search(window)
        now[0] += 60
        assert known.picture is None
    # Back in the normal view it is all there at once.
    videos.change(video=NORMAL[0], is_mini=False)
    known.follow()
    assert (known.picture, known.game, known.why_no_picture) == (before, game, None)
    assert str(known.display) == "Denver 7, Minnesota 0"


def test_a_video_that_starts_in_the_miniplayer_has_no_game(
    watcher: FedWatcher, videos: StandIn, in_window: InWindow
):
    videos.change(is_mini=True)
    watcher.search(in_window("final_28_14", *NORMAL[1]))
    assert (watcher.picture, videos.games) == (None, {})


def test_never_beside_picture_in_picture(
    known: FedWatcher, videos: StandIn, in_window: InWindow
):
    before = known.picture
    videos.change(is_away=True)
    known.follow()
    assert (known.picture, known.why_no_picture) == (None, IN_ANOTHER_WINDOW)
    known.search(in_window("final_28_14", *NORMAL[1]))
    assert known.picture is None
    videos.change(is_away=False)
    known.follow()
    assert (known.picture, known.why_no_picture) == (before, None)


def test_chrome_tells_nothing(known: FedWatcher, videos: StandIn, in_window: InWindow):
    videos.place = None
    known.follow()
    assert known.why_no_picture == NOT_TOLD
    assert (known.picture, known.lost) == (None, False)
    window = in_window("one_frame_14_3", *NORMAL[1])
    assert not known.take(window)
    known.search(window)
    assert str(known.display) == "Denver 7, Minnesota 0"


def test_a_covered_chrome_is_still_where_it_was(
    known: FedWatcher, videos: StandIn, now: list[float], desk
):
    """It tells nothing then, and is asked anew only a moment after."""
    before, videos.place = known.picture, None
    desk.is_covered = True
    for _ in range(3):
        known.follow()
        now[0] += 60
        assert (known.picture, known.why_no_picture) == (before, None)
    known.follow()
    desk.is_covered = False
    for seconds, picture in (1.5, before), (0.1, None):
        now[0] += seconds
        known.follow()
        assert known.picture == picture


def test_chrome_is_covered_from_one_question_to_the_next(
    known: FedWatcher, videos: StandIn, desk, monkeypatch
):
    told = [videos.place, None, None]
    monkeypatch.setattr(videos, "find_place", lambda _: told.pop(0))
    desk.is_covered, before = True, known.picture
    for _ in range(3):
        known.follow()
        assert known.picture == before


def test_the_last_tabs_video_does_not_count(
    known: FedWatcher, videos: StandIn, now: list[float], desk
):
    """Both videos are known, and the user goes to the other one's tab."""
    videos.games["48W2 Giants@Jaguars"] = GAME
    videos.change(asked_at=now[0])
    desk.is_covered = True
    now[0] += 1
    known.video = "48W2 Giants@Jaguars"
    known.new_game()
    assert known.picture is None
    told, videos.place = videos.place, None
    known.follow()
    assert known.picture is None
    videos.place = told
    videos.change(video=FULL_SCREEN[0], asked_at=now[0])
    known.follow()
    assert is_at(known.picture, *FULL_SCREEN[1])


def test_back_from_another_tab_chrome_is_asked_at_once(
    known: FedWatcher, videos: StandIn, now: list[float]
):
    """The title is the same as before then, so there is no new game."""
    videos.change(asked_at=now[0])
    known.paused = True
    assert videos.watched == []
    now[0] += 1
    known.paused = False
    assert videos.watched == [WINDOW]
    known.follow()
    assert known.picture is None  # that answer is from before
    videos.change(asked_at=now[0])
    known.follow()
    assert is_at(known.picture, *NORMAL[1])
    known.paused = False
    assert videos.watched == [WINDOW]


@pytest.mark.parametrize(("seconds", "is_waiting"), [(1.5, True), (1.6, False)])
def test_how_long_chrome_has_time_to_tell(
    known: FedWatcher, videos: StandIn, now: list[float], seconds, is_waiting
):
    videos.place = None
    known.new_game()
    now[0] += seconds
    known.follow()
    assert known.is_waiting is is_waiting
    videos.place = VideoPlace((1920, 1080), NORMAL[0], PAGE, asked_at=math.inf)
    known.follow()
    assert not known.is_waiting


@pytest.mark.parametrize(
    ("area", "is_on_it"),
    [
        # The page has the rows from 90 to 1080, and the video those from 143 to 863.
        # What hangs over the video's edge does not count.
        (Rect(300, 820, 600, 400), True),
        (Rect(-50, 800, 1500, 56), True),
        (Rect(300, 0, 600, 200), True),
    ],
)
def test_what_is_on_the_page(known: FedWatcher, area, is_on_it):
    window = Rect(70, 30, 1920, 1080)
    on_screen = Rect(area.left + 70, area.top + 30, area.width, area.height)
    assert known.is_on_page(on_screen, window) is is_on_it


@pytest.mark.parametrize(
    ("page", "is_on_it"),
    [
        (Rect(300, 800, 600, 56), True),
        (Rect(301, 800, 600, 56), False),
        (Rect(300, 801, 600, 56), False),
        (Rect(300, 800, 599, 56), False),
        (Rect(300, 800, 600, 55), False),
    ],
)
def test_how_far_it_may_be_scrolled(known: FedWatcher, videos: StandIn, page, is_on_it):
    videos.change(page=page)
    known.follow()
    window = Rect(0, 0, 1920, 1080)
    assert known.is_on_page(Rect(300, 800, 600, 56), window) is is_on_it


def test_a_game_is_known_wherever_its_video_is(known: FedWatcher, videos: StandIn):
    videos.change(is_away=True)
    known.follow()
    assert (known.picture, known.knows_game) == (None, True)
    known.video = "48W2 Giants@Jaguars"
    assert not known.knows_game


@pytest.mark.parametrize(("seconds", "is_skipped"), [(1.0, True), (1.1, False)])
def test_how_long_after_a_move_no_two_pictures_are_compared(
    known: FedWatcher,
    videos: StandIn,
    in_window: InWindow,
    monkeypatch,
    seconds,
    is_skipped,
):
    skipped: list[bool] = []
    monkeypatch.setattr(known.game, "move_camera", lambda: skipped.append(True))
    videos.change(video=Rect(25, 140, 1280, 720))
    known.follow()
    known.now[0] += seconds
    known.take(in_window("gameplay", 1.5, 203, 140))
    assert bool(skipped) is is_skipped


@pytest.mark.parametrize("name", ["one_frame_14_3", "main_menu"])
def test_a_new_video_while_a_frame_is_read(
    known: FedWatcher, in_window: InWindow, monkeypatch, name
):
    """The frame is of the last one, and the app is on another thread."""
    kept, is_main_menu = GameReader(), driver.is_main_menu

    def ask(*what: Any) -> bool:
        answer = is_main_menu(*what)
        known.video = "48W2 Giants@Jaguars"
        known.new_game(kept)
        return answer

    monkeypatch.setattr(driver, "is_main_menu", ask)
    known.take(in_window(name, *NORMAL[1]))
    assert known.game is kept
    assert (known.display, known.on_break, kept.on_field) == (None, False, False)


def test_after_a_while_without_a_place_the_picture_is_another_one(
    known: FedWatcher, videos: StandIn, in_window: InWindow, monkeypatch
):
    """Chrome sends no picture of a window that is covered, so none tells of the time in
    between."""
    window, looked_away = in_window("gameplay", *NORMAL[1]), []
    monkeypatch.setattr(known.game, "look_away", lambda: looked_away.append(True))
    videos.change(video=Rect(25, 140, 1280, 720))
    known.take(window)
    assert looked_away == []
    told, videos.place = videos.place, None
    known.follow()
    known.now[0] += 60
    videos.place = told
    for _ in range(2):
        known.take(window)
    assert looked_away == [True]


def test_the_stadium_screen_places_the_game_before_the_first_scoreboard(
    watcher: FedWatcher, in_window: InWindow
):
    watcher.search(in_window("stadium", *NORMAL[1]))
    assert is_at(watcher.picture, *NORMAL[1])
    # The first score screen may be up for a single frame.
    assert watcher.take(in_window("one_frame_7_0", *NORMAL[1]))
    display = watcher.display
    assert display is not None
    assert (display.away_points, display.home_points) == (7, 0)


@pytest.mark.parametrize(
    ("video", "records"),
    [
        ("47W15 Broncos@Steelers", (Record(8, 5, 1), Record(5, 8, 1))),
        # The playoffs, where the game has no records.
        ("47W17 Broncos@Dolphins", (None, None)),
    ],
)
def test_the_search_knows_the_week_of_the_title(
    watcher: FedWatcher, in_window: InWindow, video, records
):
    watcher.video = video
    watcher.search(in_window("stadium_ties", *NORMAL[1]))
    assert watcher.picture is not None
    assert (watcher.game.away_record, watcher.game.home_record) == records


def test_a_new_title_asks_chrome_at_once(known: FedWatcher, videos: StandIn):
    """It can be that of another tab, and the last one's video still answers."""
    known.video = "48W2 Giants@Jaguars"
    known.new_game()
    assert videos.watched == [WINDOW]


@pytest.fixture
def capture(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """In place of Windows' own capture, which needs a real window."""
    import windows_capture

    capture = SimpleNamespace(error=None, events={}, is_stopped=False)

    class Capture:
        def __init__(self, **_: Any) -> None:
            pass

        def event(self, handler: Callable[..., None]) -> None:
            capture.events[handler.__name__] = handler

        def start_free_threaded(self) -> SimpleNamespace:
            if capture.error is not None:
                raise capture.error
            return SimpleNamespace(
                is_finished=lambda: capture.is_stopped,
                stop=lambda: setattr(capture, "is_stopped", True),
            )

    monkeypatch.setattr(windows_capture, "WindowsCapture", Capture)
    return capture


def test_asks_only_while_it_watches(videos: StandIn, capture):
    watcher = ChromeWatcher(WINDOW, cast(ChromeVideos, videos))
    watcher.start(WINDOW)
    assert (videos.watched, videos.forgotten) == ([WINDOW], [])
    watcher.stop()
    assert videos.forgotten == [WINDOW]
    assert capture.is_stopped
    assert watcher.closed.is_set()


def test_a_window_that_cannot_be_captured_is_not_asked_about(videos: StandIn, capture):
    capture.error = OSError("no access")
    watcher = ChromeWatcher(WINDOW, cast(ChromeVideos, videos))
    watcher.new_game()  # its game from before, which asks Chrome already
    with pytest.raises(OSError, match="no access"):
        watcher.start(WINDOW)
    assert videos.forgotten == [WINDOW]
    assert watcher.closed.is_set()


class Playing:
    """A Chrome window with a real clip, played to frame 1750: 14:14, the clock runs."""

    def __init__(self, videos: StandIn, now: list[float], frames) -> None:
        self.videos, self.now, self.frames = videos, now, frames
        videos.change(window=(900, 480), page=Rect(0, 0, 900, 480))
        self.move_to(142)
        whole = Rect(142, 0, 616, 480)
        videos.games[VIDEO_NAME] = GameInVideo.of(Picture(142, 0, 1), whole)
        self.watcher = FedWatcher(videos, now)
        for number in range(1590, 1751):
            self.show(number)
        assert self.clocks == (14 * 60 + 14, 13)

    def move_to(self, left: int, top: int = 0) -> None:
        """Let Chrome tell that the video is there."""
        self.videos.change(video=Rect(left, top, 616, 480))

    def show(self, number: int, left: int = 142, top: int = 0) -> None:
        """Show the next frame, with the video at this place."""
        page = np.zeros((480 + abs(top), 900, 3), np.uint8)
        page[:480, left : left + 616] = self.frames[number]
        self.now[0] += CLIP_FRAME
        self.watcher.take(page[-top : 480 - top].copy())

    @property
    def clocks(self) -> tuple[int | None, int | None]:
        display = self.watcher.display
        assert display is not None
        return display.seconds_left, display.play_clock

    def goes_on(self) -> None:
        """Play on to where the field says 14:10 and 9, and to the snap after it."""
        for number in range(1751, 1831):
            self.show(number)
        assert self.clocks == (14 * 60 + 10, 9)
        assert not self.watcher.after_snap
        self.show(1831)
        assert self.watcher.after_snap


@pytest.fixture
def playing(videos: StandIn, now: list[float], clip, monkeypatch) -> Playing:
    count_alone(monkeypatch)
    return Playing(videos, now, clip("two_plays"))


def test_a_paused_video_stops_the_clocks(
    playing: Playing, videos: StandIn, now: list[float]
):
    """However it was paused: a key of a headset shows no button on the page."""
    before = playing.clocks
    videos.change(is_still=True)
    playing.watcher.follow()
    for _ in range(10):
        now[0] += 60
        playing.show(1750)
        assert playing.clocks == before
    videos.change(is_still=False)
    playing.watcher.follow()
    playing.goes_on()


def test_a_video_stays_paused_wherever_it_goes(
    playing: Playing, videos: StandIn, now: list[float], in_window: InWindow
):
    before = playing.clocks
    videos.change(is_still=True)
    for window, video in (
        ((900, 480), Rect(60, 0, 616, 480)),  # moved
        ((900, 480), Rect(142, -470, 616, 480)),  # scrolled
        ((1300, 900), Rect(16, 143, 876, 683)),  # resized
        ((1920, 1080), Rect(267, 0, 1386, 1080)),  # full screen
    ):
        videos.change(window=window, video=video)
        for _ in range(9):
            playing.watcher.follow()
            playing.watcher.take(np.full((1080, 1920, 3), 90, np.uint8))
            now[0] += 0.5
            assert playing.clocks == before
    videos.change(window=(900, 480), video=Rect(142, 0, 616, 480), is_still=False)
    playing.watcher.follow()
    for number in range(1751, 1831):
        playing.show(number)
    assert playing.clocks == (14 * 60 + 10, 9)


def test_a_paused_video_is_still_paused_after_a_look_at_another_one(
    playing: Playing, videos: StandIn, now: list[float]
):
    watcher, before = playing.watcher, playing.clocks
    videos.change(is_still=True)
    watcher.follow()
    paused = watcher.game
    # Another video plays in the tab that comes in front.
    watcher.video = "48W2 Giants@Jaguars"
    watcher.new_game()
    videos.change(is_still=False)
    watcher.follow()
    assert not watcher.game.game_time.is_held
    now[0] += 600
    # Back at the first one, Chrome takes a moment to tell.
    told, videos.place = videos.place, None
    watcher.video = VIDEO_NAME
    watcher.new_game(paused)
    now[0] += 1
    assert playing.clocks == before
    videos.place = told
    videos.change(is_still=True)
    watcher.follow()
    now[0] += 60
    assert playing.clocks == before


def test_a_video_that_plays_is_still_playing_after_another_tab(
    playing: Playing, videos: StandIn, now: list[float]
):
    """The game went on meanwhile, up to the end of its play clock."""
    told, videos.place = videos.place, None
    playing.watcher.paused = True
    now[0] += 5
    playing.watcher.paused = False
    videos.place = told
    playing.watcher.follow()
    assert playing.clocks == (14 * 60 + 14 - 7, 13 - 7)


@pytest.mark.parametrize("late", [0, 3])
def test_a_video_that_moves_is_no_snap(playing: Playing, late):
    """Chrome can tell its new place a few pictures before they show it. For these the
    clock is not where it should be, and as soon as it is back, it was no snap."""
    for number in range(1751, 1831):
        # The video moves at 1790, and the snap is at 1831.
        if number == 1790:
            playing.move_to(82)
        playing.show(number, 142 if number < 1790 + late else 82)
        if number not in range(1790, 1790 + late):
            assert not playing.watcher.after_snap, number
    assert playing.clocks == (14 * 60 + 10, 9)
    playing.show(1831, 82)
    assert playing.watcher.after_snap


def test_the_snap_is_found_after_the_page_was_scrolled(playing: Playing):
    """Down to the comments and back, for eight seconds of a paused video."""
    playing.videos.change(is_still=True)
    for step in [*range(0, 480, 4), *range(480, -1, -4)]:
        playing.move_to(142, -step)
        playing.show(1750, top=-step)
    playing.videos.change(is_still=False)
    playing.now[0] += 60
    playing.watcher.follow()
    playing.goes_on()
