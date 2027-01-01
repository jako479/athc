"""The scorebug on YouTube in Chrome, from the window to what shows on it."""

import re
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any, cast

import pytest

from athc.errors import ConfigFileError
from athc.scorebug import app, keys, scorebug, windows
from athc.scorebug.picture import ABOVE, ON, UNDER, Picture
from athc.scorebug.video.chrome import ChromeVideos, ChromeWatcher
from athc.scorebug.video.clock import RunningClock
from athc.scorebug.video.game_in_video import GameInVideo
from athc.scorebug.video.watcher import Watcher
from athc.scorebug.windows import Rect
from tests.unit.scorebug.conftest import KnownPlaces, Said
from tests.unit.scorebug.test_chrome_watcher import GAME, VIDEO_NAME, StandIn
from tests.unit.scorebug.test_game_in_video import FULL_SCREEN, NORMAL, WIDE, InWindow

WINDOW = 1
TITLE = f"{VIDEO_NAME} - YouTube - Google Chrome"
HIDDEN, SHOWN = "Hidden: {}.", "Shown again."
SCROLLED = HIDDEN.format("its video is scrolled out of sight")


class Overlay:
    """In place of the window with the scorebug. It is 56 pixels high."""

    handle = 7001
    alone_for = 0.0
    is_changing = False
    middle = 330, 448
    # The row of the game that it ends at, which is this one for the two World looks and
    # 477 for all others.
    foot = 479

    def __init__(self, *_: object, sheet: object = None) -> None:
        self.visible = False
        self.picture: Picture | None = None

    def change(self, *_: object) -> None:
        pass

    def move_to(self, _edge: str) -> None:
        pass

    def needs(self, window: Rect, picture: Picture, edge: str) -> Rect:
        line = round(window.top + picture.find_edge(edge))
        return Rect(100, line - 50 if edge == ABOVE else line, 300, 50)

    def body_area(self, _display, window: Rect, picture: Picture, _cut_at) -> Rect:
        foot = round(window.top + picture.top + self.foot * picture.scale)
        return Rect(300, foot - 56, 600, 56)

    def show(self, _display, _window, picture: Picture, _cut_at, _solid) -> None:
        self.visible, self.picture = True, picture

    def hide(self) -> None:
        self.visible = False

    def close(self) -> None:
        self.visible = False


class Sheet:
    """In place of the one window that everything is drawn in."""

    handle = 7000

    def __init__(self, _parent: object = None, _on_put: object = None) -> None:
        self.area: Rect | None = None

    def put(self, area: Rect) -> None:
        self.area = area

    def paint(self) -> None:
        pass

    def close(self) -> None:
        pass


class Notice:
    """In place of the window with a notice."""

    handle = 7002

    def __init__(self, sheet: object = None) -> None:
        self.visible = False

    def show(self, *_: object) -> None:
        self.visible = True

    def hide(self) -> None:
        self.visible = False

    def close(self) -> None:
        self.visible = False


class AppVideos(StandIn):
    """What asks Chrome, as the app starts and stops it."""

    def __init__(self) -> None:
        super().__init__()
        self.done: list[str] = []

    def start(self) -> None:
        self.done.append("start")

    def stop(self) -> None:
        self.done.append("stop")


@pytest.fixture
def desk(monkeypatch: pytest.MonkeyPatch, tmp_path) -> SimpleNamespace:
    """One Chrome window with a video, at the corner of a large screen."""
    desk = SimpleNamespace(
        title=TITLE,
        program="chrome.exe",
        rect=Rect(0, 0, 1920, 1080),
        covered_by="",
        folder=tmp_path,
    )
    monkeypatch.setattr(app, "open_root", SimpleNamespace)
    monkeypatch.setattr(app, "WindowEvents", lambda: KnownPlaces(lambda _: desk.rect))
    monkeypatch.setattr(app, "folder", lambda: tmp_path)
    monkeypatch.setattr(scorebug, "Overlay", Overlay)
    monkeypatch.setattr(scorebug, "BarOverlay", Overlay)
    monkeypatch.setattr(scorebug, "Notice", Notice)
    monkeypatch.setattr(scorebug, "Sheet", Sheet)
    monkeypatch.setattr(scorebug, "FADE_FOR", 0)
    # No window is captured.
    monkeypatch.setattr(Watcher, "start", lambda *_: None)
    monkeypatch.setattr(ChromeWatcher, "start", lambda *_: None)
    big = Rect(-1000, -1000, 5000, 5000)

    def never(_: int) -> None:
        raise AssertionError("asked Windows where a window is")

    for name, answer in {
        "list_windows": lambda: [WINDOW],
        "get_title": lambda _: desk.title,
        "get_program": lambda handle: desk.program if handle == WINDOW else "notes.exe",
        "get_process": lambda handle: handle,
        "get_rect": never,
        "list_work_areas": lambda: [big],
        "is_open": lambda _: True,
        "is_visible": lambda _: True,
        "is_cloaked": lambda _: False,
        "is_active": lambda _: True,
        "is_in_front": lambda _: True,
        "is_clear": lambda *_: not desk.covered_by,
        "is_free": lambda *_: not desk.covered_by,
        "is_uncovered": lambda *_: not desk.covered_by,
        "find_window_over": lambda *_: 5 if desk.covered_by else 0,
        "keep_above": lambda *_: None,
    }.items():
        monkeypatch.setattr(windows, name, answer)
    return desk


@pytest.fixture
def videos() -> AppVideos:
    videos = AppVideos()
    videos.games[VIDEO_NAME] = GAME
    return videos


@pytest.fixture
def log(desk: SimpleNamespace, said: Said) -> Callable[[], list[str]]:
    """Call it for what was said about a scorebug that hides or is back."""

    def read() -> list[str]:
        found = (re.search(r"(Hidden:|Shown).*", line) for line in said.lines)
        return [each[0] for each in found if each is not None]

    return read


def start_app(videos: AppVideos) -> app.App:
    """Make the app as the program does, with the switch for Chrome on."""
    started = app.App()
    started.videos = cast(ChromeVideos, videos)
    return started


class Running:
    """The app with its one Chrome window, which has shown a score."""

    def __init__(self, videos: AppVideos, frame: Any) -> None:
        self.app = start_app(videos)
        self.now = 1000.0
        self.follow()
        self.bug = self.app.scorebugs[WINDOW]
        assert isinstance(self.bug.watcher, ChromeWatcher)
        self.watcher = self.bug.watcher
        self.watcher.take(frame)
        self.follow()

    def follow(self) -> None:
        for _ in range(2):
            self.app._follow()

    @property
    def shows(self) -> bool:
        return self.bug.overlay.visible

    @property
    def score(self) -> str:
        return str(self.watcher.display)


@pytest.fixture
def running(desk, log, videos: AppVideos, in_window: InWindow) -> Running:
    running = Running(videos, in_window("one_frame_7_0", *NORMAL[1]))
    assert (running.shows, running.score) == (True, "Denver 7, Minnesota 0")
    return running


def test_only_in_chrome_is_the_video_asked_for(desk, videos: AppVideos):
    desk.title, desk.program = "#general", "Discord.exe"
    started = start_app(videos)
    started._look_around()
    assert type(started.scorebugs[WINDOW].watcher) is Watcher


def test_the_program_turns_the_switch_on(desk, monkeypatch: pytest.MonkeyPatch):
    given: list[ChromeVideos | None] = []
    monkeypatch.setattr(app.App, "run", lambda self: given.append(self.videos))
    monkeypatch.setattr(windows, "claim", lambda _: True)
    monkeypatch.setattr(windows, "use_real_pixels", lambda: None)
    monkeypatch.setattr(windows, "on_terminal_closed", lambda _: None)
    app.run()
    assert [type(each) for each in given] == [ChromeVideos]


@pytest.mark.parametrize("trouble", [None, ConfigFileError("wrong")])
def test_asks_chrome_as_long_as_it_runs(
    desk, videos: AppVideos, monkeypatch: pytest.MonkeyPatch, trouble
):
    class Root:
        def after(self, *_: object) -> None:
            pass

        def bind(self, *_: object) -> None:
            pass

        def winfo_id(self) -> int:
            return 1

        def mainloop(self) -> None:
            videos.done.append("runs")

    def start_shortcuts(_: app.App) -> None:
        if trouble is not None:
            raise trouble

    monkeypatch.setattr(app, "open_root", Root)
    monkeypatch.setattr(app.App, "_start_shortcuts", start_shortcuts)
    monkeypatch.setattr(app.signal, "signal", lambda *_: None)
    started = start_app(videos)
    if trouble is None:
        started.run()
        assert videos.done == ["start", "runs", "stop"]
    else:
        with pytest.raises(ConfigFileError):
            started.run()
        assert videos.done == []


def test_it_goes_along_without_a_new_frame(running: Running, videos: AppVideos):
    frames = running.watcher.frames
    videos.change(video=FULL_SCREEN[0], page=Rect(0, 0, 1920, 1080))
    running.follow()
    assert running.shows
    picture = cast(Overlay, running.bug.overlay).picture
    assert picture is not None
    assert (picture.scale, picture.left, picture.top) == pytest.approx((2.25, 267, 0))
    assert running.watcher.frames == frames


def test_it_hides_on_the_miniplayer(running: Running, videos: AppVideos, log):
    game = running.watcher.game
    videos.change(video=Rect(1500, 830, 400, 225), is_mini=True)
    running.follow()
    assert not running.shows
    line = HIDDEN.format("its video plays in the miniplayer")
    assert log() == [line]
    videos.change(video=NORMAL[0], is_mini=False)
    running.follow()
    assert (running.shows, running.watcher.game) == (True, game)
    assert log() == [line, SHOWN]


@pytest.mark.parametrize(
    ("behind", "title_first"),
    [
        ("PNFL Network - YouTube - Google Chrome", True),
        ("YouTube - Google Chrome", False),
    ],
)
def test_the_miniplayer_over_another_page(
    desk, running: Running, videos: AppVideos, behind, title_first
):
    """The window then has the title of that page, a bit before or after."""
    game, place = running.watcher.game, running.watcher.picture
    mini = {"video": Rect(1500, 830, 400, 225), "is_mini": True}
    steps = [lambda: setattr(desk, "title", behind), lambda: videos.change(**mini)]
    for step in steps if title_first else reversed(steps):
        step()
        running.follow()
        assert not running.shows
    # Back in the normal view: the same game at the same place, at once.
    videos.change(video=NORMAL[0], is_mini=False)
    desk.title = TITLE
    running.follow()
    assert running.shows
    assert (running.watcher.game, running.watcher.picture) == (game, place)
    assert running.score == "Denver 7, Minnesota 0"


def test_it_hides_beside_picture_in_picture(running: Running, videos: AppVideos, log):
    videos.change(is_away=True)
    running.follow()
    line = HIDDEN.format("its video plays in picture-in-picture")
    assert (running.shows, log()) == (False, [line])
    videos.change(is_away=False)
    running.follow()
    assert (running.shows, log()) == (True, [line, SHOWN])


def test_chrome_does_not_tell(running: Running, videos: AppVideos, log):
    told, videos.place = videos.place, None
    running.follow()
    line = HIDDEN.format("Chrome does not tell where the video is")
    assert (running.shows, log()) == (False, [line])
    videos.place = told
    running.follow()
    assert (running.shows, log()) == (True, [line, SHOWN])


def test_back_from_another_tab_chrome_may_take_a_moment(
    desk, running: Running, videos: AppVideos, log
):
    told, videos.place = videos.place, None
    desk.title = "Mail - Google Chrome"
    running.follow()
    desk.title = TITLE
    running.follow()
    # That is no news for the log.
    line = HIDDEN.format("its window shows something else")
    assert (running.shows, log()) == (False, [line])
    videos.place = told
    running.follow()
    assert (running.shows, log()) == (True, [line, SHOWN])


def test_it_stays_with_its_clocks_stopped_while_the_video_is_paused(
    running: Running, videos: AppVideos, log
):
    """The app asks at every turn, as a window that stands still sends no frame."""
    held = running.watcher.game.game_time
    for is_still in (True, False, True, False):
        videos.change(is_still=is_still)
        running.follow()
        assert (held.is_held, running.shows) == (is_still, True)
    assert log() == []


def test_it_hides_while_precise_seeking_is_open(
    running: Running, videos: AppVideos, log
):
    """Its strip of small pictures lies over the bottom of the video."""
    for _ in range(2):
        videos.change(has_strip=True, is_still=True)
        running.follow()
        assert not running.shows
        assert running.watcher.game.game_time.is_held is True
        videos.change(has_strip=False)
        running.follow()
        assert running.shows
    line = HIDDEN.format("YouTube's precise seeking is open")
    assert log() == [line, SHOWN, line, SHOWN]


@pytest.mark.parametrize("place", [ABOVE, UNDER])
def test_beside_the_picture_it_stays_while_precise_seeking_is_open(
    running: Running, videos: AppVideos, log, place
):
    running.bug.look.edge = place
    running.follow()
    assert running.bug.place == place
    videos.change(has_strip=True)
    running.follow()
    assert running.shows
    assert log() == []


def test_a_covered_chrome_names_the_window_in_front(
    desk, running: Running, videos: AppVideos, log
):
    desk.covered_by, videos.place = "notes.exe", None
    running.follow()
    assert (running.shows, log()) == (False, [HIDDEN.format("notes.exe is in front")])


def test_a_hidden_look_says_nothing_of_chrome(
    running: Running, videos: AppVideos, monkeypatch, log
):
    while not running.bug.look.hidden:
        running.bug.obey([keys.NEXT_STYLE], 0.0)
    videos.place = None
    running.follow()
    assert log() == [HIDDEN.format("its shortcut was pressed")]


@pytest.mark.parametrize(
    ("page", "is_up"),
    [
        # The scorebug has the rows from 806 to 862 of the window. On the screen the
        # window is 100 and 50 pixels further.
        (Rect(0, 806, 1920, 274), True),
        (Rect(0, 807, 1920, 273), False),
        (Rect(0, 90, 1920, 772), True),
        (Rect(0, 90, 1920, 771), False),
    ],
)
def test_scrolled_off_the_page(
    desk, running: Running, videos: AppVideos, log, page, is_up
):
    desk.rect = Rect(100, 50, 1920, 1080)
    videos.change(page=page)
    running.follow()
    assert (running.shows, log()) == (is_up, [] if is_up else [SCROLLED])
    videos.change(page=Rect(0, 90, 1920, 990))
    running.follow()
    assert (running.shows, log()) == (True, [] if is_up else [SCROLLED, SHOWN])


@pytest.mark.parametrize("place", [ON, ABOVE, UNDER])
def test_it_stays_up_in_full_screen(
    running: Running, videos: AppVideos, log, monkeypatch, place
):
    """In the league's wide videos the game reaches a bit over the end of the video."""
    assert WIDE[1][2] + 479 * WIDE[1][0] > 720
    videos.games[VIDEO_NAME] = GameInVideo.of(
        Picture(WIDE[1][1], WIDE[1][2], WIDE[1][0]), WIDE[0]
    )
    running.bug.look.edge = place
    whole = Rect(0, 0, 1920, 1080)
    videos.change(video=whole, page=whole)
    running.follow()
    assert (running.shows, running.bug.place, log()) == (True, place, [])


@pytest.mark.parametrize(
    ("place", "page", "is_up"),
    [
        # The picture's edges are at the rows 174.5, so 174, and 863 of the window.
        (ABOVE, Rect(0, 174, 1920, 800), True),
        (ABOVE, Rect(0, 175, 1920, 800), False),
        (ABOVE, Rect(0, 0, 1920, 174), True),
        (ABOVE, Rect(0, 0, 1920, 173), False),
        (UNDER, Rect(0, 90, 1920, 773), True),
        (UNDER, Rect(0, 90, 1920, 772), False),
        (UNDER, Rect(0, 863, 1920, 200), True),
        (UNDER, Rect(0, 864, 1920, 200), False),
    ],
)
def test_beside_the_picture_it_goes_by_the_edge(
    running: Running, videos: AppVideos, log, place, page, is_up
):
    running.bug.look.edge = place
    videos.change(page=page)
    running.follow()
    assert running.bug.place == place
    assert (running.shows, log()) == (is_up, [] if is_up else [SCROLLED])


@pytest.mark.parametrize(("height", "is_up"), [(816, True), (815, False)])
def test_a_notice_goes_by_the_page_too(
    running: Running, videos: AppVideos, height, is_up
):
    # Without a score only the overlay's middle counts, at row 815 of the window.
    running.watcher.new_game()
    videos.change(page=Rect(0, 0, 1920, height))
    running.bug.obey([keys.HIDE_AT_SNAP], 1e9)
    running.follow()
    notice = running.bug.notice
    assert running.bug.place == ON
    assert (notice is not None and notice.visible) is is_up


@pytest.mark.parametrize("trouble", [False, True])
def test_a_window_that_is_captured_again_keeps_its_game(
    running: Running, monkeypatch: pytest.MonkeyPatch, trouble
):
    def refuse(*_: object) -> None:
        raise OSError("no capture")

    game = running.watcher.game
    if trouble:
        monkeypatch.setattr(ChromeWatcher, "start", refuse)
    running.watcher.closed.set()
    running.follow()
    if trouble:
        assert running.app.games == {VIDEO_NAME: game}
    else:
        watcher = running.app.scorebugs[WINDOW].watcher
        assert watcher is not running.watcher
        assert watcher is not None
        assert watcher.game is game


def test_a_game_goes_on_in_another_browser(desk, running: Running):
    game = running.watcher.game
    running.app.scorebugs.pop(WINDOW).close()
    desk.title = f"{VIDEO_NAME} - YouTube - Mozilla Firefox"
    desk.program = "firefox.exe"
    running.app._look_around()
    watcher = running.app.scorebugs[WINDOW].watcher
    assert type(watcher) is Watcher
    assert watcher.game is game


def test_a_game_out_of_sight_still_is_one(running: Running, videos: AppVideos):
    """So its window does not count as one that is searched."""
    for change in {"is_away": True}, {"is_mini": True}:
        videos.change(is_away=False, is_mini=False)
        videos.change(**change)
        running.follow()
        assert (running.shows, running.bug.has_game) == (False, True)


def test_another_video_and_back(desk, running: Running, videos: AppVideos):
    game = running.watcher.game
    desk.title = "48W2 Giants@Jaguars - YouTube - Google Chrome"
    running.follow()
    assert (running.shows, running.watcher.video) == (False, "48W2 Giants@Jaguars")
    assert running.watcher.game is not game
    desk.title = "Mail - Google Chrome"
    running.follow()
    assert (running.shows, running.watcher.paused) == (False, True)
    desk.title = TITLE
    running.follow()
    assert (running.shows, running.watcher.game) == (True, game)
    assert not running.watcher.paused


def test_a_scoreboard_that_is_not_drawn_does_not_hide_it(
    running: Running, in_window: InWindow, log
):
    for _ in range(3):
        running.watcher.take(in_window("garbled_scoreboard", *NORMAL[1]))
        running.follow()
        assert running.shows
    assert (running.score, log()) == ("Denver 7, Minnesota 0", [])


def test_paused_in_chrome_no_timer_is_left(
    desk, running: Running, videos: AppVideos, monkeypatch: pytest.MonkeyPatch
):
    """Chrome tells of the pause, and the clocks stand still until it plays on."""
    timers: dict[str, int] = {}

    def after(delay: int, do: Callable[[], None]) -> str:
        timers[do.__name__] = delay
        return do.__name__

    root = SimpleNamespace(after=after, after_cancel=lambda name: timers.pop(name))
    monkeypatch.setattr(running.app, "root", root)
    # Without a week nothing takes turns with the league's name, which goes on.
    monkeypatch.setattr(scorebug, "find_week", lambda _: None)
    monkeypatch.setattr(RunningClock, "next_change", lambda _, now, _left: now + 0.7)
    running.app._on_news()
    assert timers["_on_news"] == pytest.approx(700, abs=5)
    videos.change(is_still=True)
    running.app._on_news()
    assert "_on_news" not in timers
    videos.change(is_still=False)
    running.app._on_news()
    assert timers["_on_news"] == pytest.approx(700, abs=5)
