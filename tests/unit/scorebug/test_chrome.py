"""Where the video is in a Chrome window, with a stand-in for Chrome's answers."""

import dataclasses
import threading
import time
from collections.abc import Callable, Iterator
from types import SimpleNamespace

import pytest

from athc.scorebug import messages, windows
from athc.scorebug.sources import GAME, is_youtube_in_chrome
from athc.scorebug.video import chrome
from athc.scorebug.video.chrome import (
    EVENT_OBJECT_LOCATIONCHANGE,
    EVENT_OBJECT_NAMECHANGE,
    EVENT_OBJECT_REORDER,
    EVENT_SYSTEM_SCROLLINGEND,
    OBJID_CURSOR,
    ChromeAsker,
    ChromeVideos,
    VideoPlace,
)
from athc.scorebug.windows import Rect

# No real window has these numbers.
WINDOW, OTHER = 3, 5
OBJID_CLIENT = -4
SOON = 5.0  # seconds, long before which everything here has happened


def place_at(left: int) -> VideoPlace:
    return VideoPlace((1000, 800), Rect(left, 100, 640, 360), Rect(0, 80, 1000, 720))


class StandIn:
    """Answers for Chrome, and notes what it was asked."""

    def __init__(self) -> None:
        self.answers: dict[int, VideoPlace | None] = {}
        self.asked: list[int] = []
        self.forgotten: list[int] = []
        # Raised at the next question, and what holds the answer back.
        self.error: Exception | None = None
        self.goes_on = threading.Event()
        self.goes_on.set()
        self._news = threading.Condition()

    def ask(self, handle: int) -> VideoPlace | None:
        with self._news:
            self.asked.append(handle)
            self._news.notify_all()
        assert self.goes_on.wait(SOON)
        error, self.error = self.error, None
        if error is not None:
            raise error
        return self.answers.get(handle)

    def forget(self, handle: int) -> None:
        self.forgotten.append(handle)

    def wait_until(self, is_so: Callable[[], bool]) -> bool:
        """Wait for something that comes of a question, but not forever."""
        end = time.monotonic() + SOON
        with self._news:
            while not is_so() and time.monotonic() < end:
                self._news.wait(0.005)
        return is_so()

    def wait_for(self, count: int) -> bool:
        """Wait until it was asked this many times."""
        return self.wait_until(lambda: len(self.asked) >= count)


@pytest.fixture(autouse=True)
def titles(monkeypatch: pytest.MonkeyPatch) -> dict[int, str]:
    titles = {
        WINDOW: "48W1 - YouTube - Google Chrome",
        OTHER: "YouTube - Google Chrome",
    }
    monkeypatch.setattr(windows, "get_title", lambda handle: titles.get(handle, ""))
    return titles


@pytest.fixture
def places(monkeypatch: pytest.MonkeyPatch) -> dict[int, Rect | None]:
    """The windows' own places, None for a minimized one."""
    places: dict[int, Rect | None] = {
        WINDOW: Rect(0, 0, 1000, 800),
        OTHER: Rect(50, 50, 1000, 800),
    }
    monkeypatch.setattr(windows, "get_rect", places.get)
    return places


@pytest.fixture
def asker() -> StandIn:
    return StandIn()


@pytest.fixture
def videos(asker: StandIn, places) -> Iterator[ChromeVideos]:
    videos = ChromeVideos(lambda: asker)
    videos.start()
    yield videos
    asker.goes_on.set()
    videos.stop()


@pytest.fixture
def rarely(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without an event nothing is asked during the test."""
    monkeypatch.setattr(chrome, "ASK_EVERY", 60.0)


@pytest.fixture
def often(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(chrome, "ASK_EVERY", 0.05)


# The other two events are sent in the tests below.
@pytest.mark.parametrize("event", [EVENT_SYSTEM_SCROLLINGEND, EVENT_OBJECT_NAMECHANGE])
def test_an_event_asks_again(rarely, videos: ChromeVideos, asker: StandIn, event):
    asker.answers[WINDOW] = place_at(10)
    videos.watch(WINDOW)
    assert asker.wait_until(lambda: videos.find_place(WINDOW) == place_at(10))
    asker.answers[WINDOW] = place_at(200)
    videos.on_event(event, WINDOW, OBJID_CLIENT)
    assert asker.wait_until(lambda: videos.find_place(WINDOW) == place_at(200))


def test_an_event_during_a_question_asks_once_more(
    rarely, videos: ChromeVideos, asker: StandIn
):
    asker.goes_on.clear()
    videos.watch(WINDOW)
    assert asker.wait_for(1)
    videos.on_event(EVENT_OBJECT_REORDER, WINDOW, OBJID_CLIENT)
    asker.goes_on.set()
    assert asker.wait_for(2)


def test_the_pointer_and_other_windows_ask_nothing(
    rarely, videos: ChromeVideos, asker: StandIn
):
    videos.watch(WINDOW)
    assert asker.wait_for(1)
    videos.on_event(EVENT_OBJECT_LOCATIONCHANGE, WINDOW, OBJID_CURSOR)
    videos.on_event(EVENT_OBJECT_LOCATIONCHANGE, OTHER, OBJID_CLIENT)
    # This one is asked about, so the others would have been before.
    videos.on_event(EVENT_OBJECT_LOCATIONCHANGE, WINDOW, OBJID_CLIENT)
    assert asker.wait_for(2)
    videos.stop()
    assert asker.asked == [WINDOW, WINDOW]


def test_two_windows_of_one_chrome(rarely, videos: ChromeVideos, asker: StandIn):
    asker.answers = {WINDOW: place_at(10), OTHER: place_at(20)}
    videos.watch(WINDOW)
    videos.watch(OTHER)
    assert asker.wait_until(lambda: videos.find_place(OTHER) == place_at(20))
    assert asker.wait_until(lambda: videos.find_place(WINDOW) == place_at(10))
    before = len(asker.asked)
    videos.on_event(EVENT_OBJECT_LOCATIONCHANGE, OTHER, OBJID_CLIENT)
    assert asker.wait_for(before + 1)
    videos.stop()
    assert asker.asked[before:] == [OTHER]


def test_a_change_without_an_event_is_seen(often, videos: ChromeVideos, asker: StandIn):
    asker.answers[WINDOW] = place_at(10)
    videos.watch(WINDOW)
    assert asker.wait_until(lambda: videos.find_place(WINDOW) == place_at(10))
    asker.answers[WINDOW] = place_at(200)
    assert asker.wait_until(lambda: videos.find_place(WINDOW) == place_at(200))


def test_a_minimized_window_is_not_asked_about(
    often, videos: ChromeVideos, asker: StandIn, places
):
    asker.answers = {WINDOW: place_at(10), OTHER: place_at(20)}
    places[WINDOW] = None
    videos.watch(WINDOW)
    videos.watch(OTHER)
    assert asker.wait_for(3)
    assert set(asker.asked) == {OTHER}
    places[WINDOW] = Rect(0, 0, 1000, 800)
    assert asker.wait_until(lambda: videos.find_place(WINDOW) == place_at(10))


def test_a_window_keeps_its_place_while_it_is_minimized(
    often, videos: ChromeVideos, asker: StandIn, places
):
    asker.answers = {WINDOW: place_at(10), OTHER: place_at(20)}
    videos.watch(WINDOW)
    assert asker.wait_until(lambda: videos.find_place(WINDOW) == place_at(10))
    places[WINDOW] = None
    videos.watch(OTHER)
    assert asker.wait_until(lambda: asker.asked.count(OTHER) >= 3)
    assert videos.find_place(WINDOW) == place_at(10)


def test_a_page_that_is_not_youtube_is_not_asked_about(
    often, videos: ChromeVideos, asker: StandIn, titles
):
    asker.answers = {WINDOW: place_at(10), OTHER: place_at(20)}
    videos.watch(WINDOW)
    assert asker.wait_until(lambda: videos.find_place(WINDOW) == place_at(10))
    titles[WINDOW] = "Mail - Google Chrome"
    videos.watch(OTHER)
    assert asker.wait_until(lambda: videos.find_place(WINDOW) is None)
    before = len(asker.asked)
    assert asker.wait_for(before + 3)
    assert set(asker.asked[before:]) == {OTHER}
    titles[WINDOW] = "48W1 - YouTube - Google Chrome"
    assert asker.wait_until(lambda: videos.find_place(WINDOW) == place_at(10))


def test_the_regular_look_starts_anew(often, videos: ChromeVideos, asker: StandIn):
    """The elements that were kept can be those of a tab that is hidden by now."""
    videos.watch(WINDOW)
    assert asker.wait_for(4)
    videos.stop()
    assert len(asker.forgotten) >= len(asker.asked) - 1


def test_an_event_does_not_start_anew_but_a_new_title_does(
    rarely, videos: ChromeVideos, asker: StandIn
):
    asker.answers[WINDOW] = place_at(10)
    videos.watch(WINDOW)
    assert asker.wait_for(1)
    videos.on_event(EVENT_OBJECT_REORDER, WINDOW, OBJID_CLIENT)
    assert asker.wait_for(2)
    videos.watch(WINDOW)  # which is what comes of a new title
    assert asker.wait_for(3)
    videos.stop()
    assert asker.forgotten == [WINDOW, WINDOW]


def test_a_busy_window_does_not_keep_the_others_waiting(
    rarely, videos: ChromeVideos, asker: StandIn, monkeypatch
):
    """One that sends an event during each of its own questions is still only one."""
    asker.answers = {WINDOW: place_at(10), OTHER: place_at(20)}
    ask = asker.ask

    def ask_and_move(handle: int) -> VideoPlace | None:
        videos.on_event(EVENT_OBJECT_REORDER, WINDOW, OBJID_CLIENT)
        return ask(handle)

    monkeypatch.setattr(asker, "ask", ask_and_move)
    videos.watch(WINDOW)
    assert asker.wait_for(3)
    before = len(asker.asked)
    videos.watch(OTHER)
    assert asker.wait_until(lambda: OTHER in asker.asked)
    assert asker.asked[before:].index(OTHER) <= 2


def test_events_wait_a_little_where_there_is_no_video(
    rarely, videos: ChromeVideos, asker: StandIn
):
    videos.watch(WINDOW)
    assert asker.wait_for(1)
    asker.wait_until(lambda: not videos.find_place(WINDOW))
    began = time.monotonic()
    while len(asker.asked) < 3:
        videos.on_event(EVENT_OBJECT_REORDER, WINDOW, OBJID_CLIENT)
        time.sleep(0.001)
        assert time.monotonic() - began < SOON
    assert time.monotonic() - began >= 1.5 * chrome.NOTHING_WAITS


def test_an_error_does_not_end_the_asking(
    rarely, videos: ChromeVideos, asker: StandIn, monkeypatch
):
    told: list[Exception] = []
    monkeypatch.setattr(
        messages, "warn_unexpected", lambda error, *_: told.append(error)
    )
    asker.answers[WINDOW] = place_at(10)
    videos.watch(WINDOW)
    assert asker.wait_until(lambda: videos.find_place(WINDOW) is not None)
    for count in 1, 2:
        asker.error = ValueError("no answer")
        videos.on_event(EVENT_OBJECT_REORDER, WINDOW, OBJID_CLIENT)
        assert asker.wait_until(lambda: videos.find_place(WINDOW) is None), count
        videos.on_event(EVENT_OBJECT_REORDER, WINDOW, OBJID_CLIENT)
        assert asker.wait_until(lambda: videos.find_place(WINDOW) == place_at(10))
    assert [str(error) for error in told] == ["no answer"]


def test_a_forgotten_window(rarely, videos: ChromeVideos, asker: StandIn):
    asker.answers = {WINDOW: place_at(10), OTHER: place_at(20)}
    asker.goes_on.clear()
    videos.watch(WINDOW)
    assert asker.wait_for(1)
    videos.forget(WINDOW)  # its answer is still on the way
    videos.watch(OTHER)
    asker.goes_on.set()
    assert asker.wait_until(lambda: videos.find_place(OTHER) == place_at(20))
    assert videos.find_place(WINDOW) is None
    videos.stop()
    assert asker.forgotten.count(WINDOW) == 2  # at its first look, and in the end


def test_a_window_forgotten_and_watched_again(
    rarely, videos: ChromeVideos, asker: StandIn
):
    asker.answers[WINDOW] = place_at(10)
    asker.goes_on.clear()
    videos.watch(WINDOW)
    assert asker.wait_for(1)
    videos.forget(WINDOW)
    videos.watch(WINDOW)
    asker.answers[WINDOW] = place_at(200)
    asker.goes_on.set()
    assert asker.wait_until(lambda: videos.find_place(WINDOW) == place_at(200))
    assert asker.wait_for(2)


def test_an_answer_has_the_time_of_its_question(
    rarely, videos: ChromeVideos, asker: StandIn
):
    asker.answers[WINDOW] = place_at(10)
    before = time.monotonic()
    videos.watch(WINDOW)
    assert asker.wait_until(lambda: videos.find_place(WINDOW) is not None)
    place = videos.find_place(WINDOW)
    assert place is not None
    assert before <= place.asked_at <= time.monotonic()


def test_stops_without_a_window(videos: ChromeVideos):
    videos.stop()
    assert not any(each.is_alive() for each in videos.threads)


class Element:
    """One element of a page, as UI Automation hands it out."""

    def __init__(
        self,
        box: tuple[int, int, int, int] = (0, 0, 0, 0),
        name: str = "",
        number: str = "",
        around: "Element | None" = None,
    ) -> None:
        self.box: tuple[int, int, int, int] | None = box
        self.CurrentClassName = name
        self.CurrentAutomationId = number
        self.around = around
        # What is found in it, by what is asked for.
        self.has: dict[str, Element] = {}

    @property
    def CurrentBoundingRectangle(self) -> SimpleNamespace:
        if self.box is None:
            raise GoneError
        left, top, right, bottom = self.box
        return SimpleNamespace(left=left, top=top, right=right, bottom=bottom)

    def FindFirst(self, _scope: int, condition: str) -> "Element | None":
        return self.has.get(condition)


class GoneError(Exception):
    """In place of the error that a call to another program ends with."""


class PageAsker(ChromeAsker):
    """The real one, but on a page of the test."""

    def __init__(self) -> None:
        self._kept = {}
        self._error = GoneError
        self._is_player, self._is_video, self._is_image = "player", "video", "image"
        self.page = Element((50, 130, 1050, 850), number="RootWebArea")
        self.watch_page = Element(name="style-scope ytd-watch-flexy", around=self.page)
        self.player = Element(
            (100, 200, 740, 560), "html5-video-player ytp-delhi", "movie_player"
        )
        self.player.around = self.watch_page
        self.video = Element((100, 200, 740, 560), "video-stream html5-main-video")
        self.player.has["video"] = self.video
        self.window = Element()
        self.window.has["player"] = self.player
        self.searches = 0
        walker = SimpleNamespace(GetParentElement=lambda element: element.around)
        self._automation = SimpleNamespace(
            ElementFromHandle=self.open, RawViewWalker=walker
        )

    def open(self, _handle: int) -> Element:
        self.searches += 1
        if self.window.box is None:
            raise GoneError
        return self.window

    def put(self, video: Element) -> None:
        """Show another video element in the player."""
        self.video = self.player.has["video"] = video


@pytest.fixture
def page(places) -> PageAsker:
    return PageAsker()


def test_places_are_told_from_the_corner_of_the_window(page: PageAsker):
    assert page.ask(OTHER) == VideoPlace(
        (1000, 800), Rect(50, 150, 640, 360), Rect(0, 80, 1000, 720)
    )


def test_the_elements_are_only_looked_for_once(page: PageAsker):
    page.ask(OTHER)
    page.video.box = 300, 200, 940, 560
    place = page.ask(OTHER)
    assert place is not None
    assert place.video == Rect(250, 150, 640, 360)
    assert page.searches == 1


@pytest.mark.parametrize("box", [None, (9, 9, 9, 50), (9, 9, 50, 9)])
def test_elements_that_are_gone_are_looked_for_again(page: PageAsker, box):
    page.ask(OTHER)
    page.video.box = box
    page.put(Element((60, 150, 260, 270)))
    place = page.ask(OTHER)
    assert place is not None
    assert place.video == Rect(10, 100, 200, 120)
    assert page.searches == 2


@pytest.mark.parametrize("missing", ["window", "player", "video", "page"])
def test_a_window_without_a_video(page: PageAsker, missing):
    match missing:
        case "window":
            page.window.box = None  # it closed
        case "player":
            page.window.has.clear()  # as with a preview alone, which is outside of it
        case "video":
            page.player.has.clear()
        case "page":
            page.watch_page.around = None
    assert page.ask(OTHER) is None


def test_a_video_that_is_not_shown(page: PageAsker):
    page.video.box = 0, 0, 0, 0
    assert page.ask(OTHER) is None


def test_the_miniplayer_is_known_when_only_what_is_around_changes(page: PageAsker):
    """The same player goes there and back, so its elements are kept."""
    name = "ytdMiniplayerPlayerContainerPlayerContainer"
    miniplayer = Element(name=name, around=page.page)
    for around, is_mini in (
        (page.watch_page, False),
        (miniplayer, True),
        (page.watch_page, False),
    ):
        page.player.around = around
        place = page.ask(OTHER)
        assert place is not None
        assert place.is_mini is is_mini
    assert page.searches == 1


@pytest.mark.parametrize(
    ("marks", "is_still"),
    [
        ("paused-mode", True),
        # It loads, it is over, or it has not started.
        ("buffering-mode", True),
        ("ended-mode", True),
        ("cued-mode", True),
        # A mark that is new or unknown never stops our clocks.
        ("some-paused-mode", False),
    ],
)
def test_knows_whether_the_video_stands_still(page: PageAsker, marks, is_still):
    page.player.CurrentClassName = f"html5-video-player ytp-delhi {marks}"
    place = page.ask(OTHER)
    assert place is not None
    assert place.is_still is is_still
    # The same player plays on, so its elements are kept.
    page.player.CurrentClassName = "html5-video-player playing-mode"
    place = page.ask(OTHER)
    assert place is not None
    assert (place.is_still, page.searches) == (False, 1)


@pytest.mark.parametrize(
    ("marks", "has_strip"),
    [
        ("playing-mode ytp-fine-scrubbing-exp", False),
        ("playing-mode ytp-fine-scrubbing-exp ytp-fine-scrubbing-enable", True),
    ],
)
def test_knows_whether_precise_seeking_is_open(page: PageAsker, marks, has_strip):
    """The player always has a mark that begins like the one for it."""
    page.player.CurrentClassName = f"html5-video-player ytp-delhi {marks}"
    place = page.ask(OTHER)
    assert place is not None
    assert place.has_strip is has_strip


@pytest.mark.parametrize("goes", ["there", "back"])
def test_a_player_that_goes_to_the_miniplayer_right_now_counts_as_one(
    page: PageAsker, goes
):
    """The place can already be the one of the miniplayer, or still be."""
    names = ["html5-video-player", "html5-video-player ytp-player-minimized"]
    before, after = names if goes == "there" else reversed(names)
    page.player.CurrentClassName = before

    class Moving(Element):
        @property
        def CurrentBoundingRectangle(self) -> SimpleNamespace:
            page.player.CurrentClassName = after
            return super().CurrentBoundingRectangle

    page.put(Moving((700, 600, 900, 710), "video-stream html5-main-video"))
    place = page.ask(OTHER)
    assert place is not None
    assert place.is_mini
    # And the next answer is right.
    place = page.ask(OTHER)
    assert place is not None
    assert place.is_mini is (goes == "there")


def test_a_small_video_is_no_miniplayer(page: PageAsker):
    page.video.box = 100, 200, 500, 425
    place = page.ask(OTHER)
    assert place is not None
    assert not place.is_mini


def test_the_miniplayer_is_known_while_the_elements_are_kept(page: PageAsker):
    """YouTube takes the same player there and back."""
    page.ask(OTHER)
    for is_mini in True, False:
        extra = " ytp-player-minimized" if is_mini else ""
        page.player.CurrentClassName = "html5-video-player" + extra
        place = page.ask(OTHER)
        assert place is not None
        assert place.is_mini is is_mini
    assert page.searches == 1


def test_knows_picture_in_picture(page: PageAsker):
    page.video.has["image"] = Element()
    place = page.ask(OTHER)
    assert place is not None
    assert (place.is_mini, place.is_away) == (False, True)


def test_a_window_that_moves_meanwhile_is_asked_once_more(
    page: PageAsker, monkeypatch: pytest.MonkeyPatch
):
    seen = iter([Rect(0, 0, 1000, 800), *[Rect(50, 50, 1000, 800)] * 3])
    monkeypatch.setattr(windows, "get_rect", lambda _: next(seen))
    place = page.ask(OTHER)
    assert place is not None
    assert place.video == Rect(50, 150, 640, 360)


def test_a_minimized_window_has_no_answer(page: PageAsker, places):
    places[OTHER] = None
    assert page.ask(OTHER) is None


def test_a_forgotten_window_is_looked_at_anew(page: PageAsker):
    page.ask(OTHER)
    page.forget(OTHER)
    page.ask(OTHER)
    assert page.searches == 2


@pytest.mark.parametrize(
    ("title", "program", "is_it"),
    [
        ("48W15 Broncos@Steelers - YouTube - Google Chrome", "Chrome.exe", True),
        ("48W15 Broncos@Steelers - YouTube - Microsoft Edge", "msedge.exe", False),
        ("uv run athc scorebug - YouTube", "chrome.exe", False),
        (GAME, "chrome.exe", False),
    ],
)
def test_only_youtube_in_chrome(monkeypatch, titles, title, program, is_it):
    titles[WINDOW] = title
    monkeypatch.setattr(windows, "get_program", lambda _: program)
    assert is_youtube_in_chrome(WINDOW) is is_it


def news_of(videos: ChromeVideos) -> list[bool]:
    """Return what grows by one each time that there is news."""
    news: list[bool] = []
    videos.on_news = lambda: news.append(videos._news._is_owned())  # type: ignore
    return news


def ask_again(videos: ChromeVideos, asker: StandIn) -> None:
    """Have Chrome asked once more, and wait until the answer is taken in."""
    before = len(asker.asked)
    videos.on_event(EVENT_OBJECT_REORDER, WINDOW, OBJID_CLIENT)
    assert asker.wait_for(before + 1)
    # The next question only comes after that.
    videos.on_event(EVENT_OBJECT_REORDER, WINDOW, OBJID_CLIENT)
    assert asker.wait_for(before + 2)


PLAYING = place_at(10)


@pytest.mark.parametrize(
    "other",
    [
        place_at(11),
        dataclasses.replace(PLAYING, is_still=True),
        dataclasses.replace(PLAYING, has_strip=True),
        dataclasses.replace(PLAYING, is_mini=True),
    ],
    ids=["place", "paused", "precise seeking", "miniplayer"],
)
def test_another_answer_is_news(rarely, videos: ChromeVideos, asker: StandIn, other):
    asker.answers[WINDOW] = PLAYING
    news = news_of(videos)
    videos.watch(WINDOW)
    assert asker.wait_until(lambda: len(news) == 1)
    asker.answers[WINDOW] = other
    videos.on_event(EVENT_OBJECT_REORDER, WINDOW, OBJID_CLIENT)
    assert asker.wait_until(lambda: len(news) == 2)
    asker.answers[WINDOW] = PLAYING
    videos.on_event(EVENT_OBJECT_REORDER, WINDOW, OBJID_CLIENT)
    assert asker.wait_until(lambda: len(news) == 3)
    # No lock is held then.
    assert news == [False] * 3


def test_the_same_answer_is_no_news(rarely, videos: ChromeVideos, asker: StandIn):
    asker.answers[WINDOW] = PLAYING
    news = news_of(videos)
    videos.watch(WINDOW)
    assert asker.wait_until(lambda: len(news) == 1)
    place = videos.find_place(WINDOW)
    ask_again(videos, asker)
    videos.stop()
    assert len(news) == 1
    # Though it was asked at another time.
    last = videos.find_place(WINDOW)
    assert place is not None
    assert last is not None
    assert last.asked_at > place.asked_at


def test_an_answer_that_ends_or_comes_is_news(
    rarely, videos: ChromeVideos, asker: StandIn
):
    asker.answers[WINDOW] = PLAYING
    news = news_of(videos)
    videos.watch(WINDOW)
    assert asker.wait_until(lambda: len(news) == 1)
    asker.answers[WINDOW] = None
    videos.on_event(EVENT_OBJECT_REORDER, WINDOW, OBJID_CLIENT)
    assert asker.wait_until(lambda: len(news) == 2)
    assert videos.find_place(WINDOW) is None
    ask_again(videos, asker)
    videos.stop()
    assert len(news) == 2


def test_the_first_answer_about_another_video_is_always_news(
    rarely, videos: ChromeVideos, asker: StandIn
):
    """The next video can be at the same place, and a paused one sends no frame that
    could tell of it."""
    asker.answers[WINDOW] = PLAYING
    news = news_of(videos)
    videos.watch(WINDOW)
    assert asker.wait_until(lambda: len(news) == 1)
    videos.watch(WINDOW)  # which is what comes of a new title
    assert asker.wait_until(lambda: len(news) == 2)
    ask_again(videos, asker)
    videos.stop()
    assert len(news) == 2


def test_asks_every_half_second_and_says_so(
    rarely, videos: ChromeVideos, asker: StandIn, said
):
    asker.error = ValueError("no answer")
    videos.watch(WINDOW)
    assert asker.wait_until(lambda: bool(said.of("WARNING")))
    [line] = said.of("WARNING")
    assert line.endswith("Retrying in half a second.")


def test_the_backup_comes_every_half_second():
    assert chrome.ASK_EVERY == 0.5
