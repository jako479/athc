"""Where the video is in a Chrome window, as Chrome itself tells Windows.

Windows says when something moved, and Chrome is then asked for the video's place
through UI Automation, the interface that screen readers use. Chrome does not say that
something is a video, so the video is known by YouTube's own names for it.

`ChromeWatcher` reads the game there as `Watcher` does in every other window. Only how
the game is found differs: the first scoreboard tells once where it is in the video. And
only Chrome tells whether the video is paused.
"""

import ctypes
import dataclasses
import math
import sys
import threading
import time
from collections.abc import Callable
from ctypes import wintypes
from dataclasses import dataclass, field
from typing import Any, NamedTuple, Protocol

from athc.scorebug import messages, windows
from athc.scorebug.picture import Image, Picture
from athc.scorebug.sources import short_link
from athc.scorebug.video.game_in_video import GameInVideo, find_game, set_right
from athc.scorebug.video.reader import GameReader
from athc.scorebug.video.watcher import CHECK_EVERY, SEARCH_EVERY, Watcher
from athc.scorebug.windows import (
    GA_ROOT,
    WIN_EVENT_PROC,
    WINEVENT_OUTOFCONTEXT,
    WM_QUIT,
    Rect,
    kernel32,
    user32,
)

# The page was scrolled; the player went to another part of the page, as for theater
# mode; anything else moved or changed its size; something has another name now, as the
# button of the player when the video is paused or played on.
EVENT_SYSTEM_SCROLLINGEND = 0x13
EVENT_OBJECT_REORDER = 0x8004
EVENT_OBJECT_LOCATIONCHANGE = 0x800B
EVENT_OBJECT_NAMECHANGE = 0x800C
EVENTS = (
    EVENT_SYSTEM_SCROLLINGEND,
    EVENT_OBJECT_REORDER,
    EVENT_OBJECT_LOCATIONCHANGE,
    EVENT_OBJECT_NAMECHANGE,
)
OBJID_CURSOR = -9
# Our own message, for the events of one more process.
WM_LISTEN_TO = 0x8000

# Seconds between two questions, as not every change sends an event.
ASK_EVERY = 0.5
# Seconds before an event asks again where no video was found: to look for one can take
# a tenth of a second on a large page.
NOTHING_WAITS = 0.25
# In the title of every page that can have YouTube's player.
YOUTUBE = "YouTube"

# UI Automation's numbers.
TREE_CHILDREN, TREE_DESCENDANTS = 2, 4
CONTROL_TYPE, AUTOMATION_ID, CLASS_NAME = 30003, 30011, 30012
# The value of a page is its address.
VALUE = 30045
VALUE = 30045  # of a page that is its address
MATCH_SUBSTRING = 2
IMAGE = 50006
# What YouTube calls its player and the video in it, and the player as the miniplayer.
PLAYER, VIDEO, MINIPLAYER = "movie_player", "html5-main-video", "ytp-player-minimized"
# And a part of what it calls the element around the miniplayer, in small letters.
AROUND_MINIPLAYER = "miniplayer"
# Its marks for a player whose video stands still: paused, loading, over, not started.
# With none of them it plays, so a mark with a new name never stops our clocks for good.
STANDS_STILL = {"paused-mode", "buffering-mode", "ended-mode", "cued-mode"}
# Its mark while precise seeking is open: a strip of small pictures over the bottom of
# the video. It is only known from YouTube's own code.
PRECISE_SEEKING = "ytp-fine-scrubbing-enable"
# What Chrome calls the root of a page.
PAGE = "RootWebArea"

# Seconds after the video moved in which a picture may still show it where it was, or
# the last video.
SETTLES_FOR = 1.0
# Seconds within which Chrome tells of a change in the page. It took up to 0.64, by
# Chrome's own design.
TELLS_WITHIN = 1.0
# Seconds to wait for Chrome before a picture is given up, as while it is minimized.
GIVES_UP_AFTER = 3.0
# Seconds in which Chrome tells its place anew after other windows covered it, and after
# another tab or another video.
IS_BACK_WITHIN = 1.5


@dataclass(frozen=True)
class VideoPlace:
    """Where the video is in a window, and how it plays."""

    # The window's width and height at that moment.
    window: tuple[int, int]
    # Both from the window's top left corner. A part of the video can be off the page.
    video: Rect
    page: Rect
    # Whether it plays in YouTube's miniplayer, or in picture-in-picture, which is a
    # window of its own.
    is_mini: bool = False
    is_away: bool = False
    # The rest does not make it another place: the page's address, whether the video
    # stands still, as while it is paused, whether precise seeking is open, and when
    # Chrome was asked, by time.monotonic().
    address: str = field(default="", compare=False)
    is_still: bool = field(default=False, compare=False)
    has_strip: bool = field(default=False, compare=False)
    asked_at: float = field(default=0.0, compare=False)


class Asker(Protocol):
    """Asks Chrome. It is made and used on one thread only."""

    def ask(self, handle: int) -> VideoPlace | None: ...
    def forget(self, handle: int) -> None: ...


class _Found(NamedTuple):
    """The elements of a window that are asked for."""

    player: Any
    video: Any
    page: Any


class ChromeAsker:
    """Asks Chrome for the video of a window through UI Automation."""

    def __init__(self) -> None:
        # By window, as to look for them takes much longer than to ask them.
        self._kept: dict[int, _Found] = {}
        # Microsoft asks for a thread that owns no windows and is in the multithreaded
        # apartment. The first import of comtypes on a thread sets that up by this flag.
        sys.coinit_flags = 0  # type: ignore[attr-defined]
        import comtypes
        import comtypes.client

        comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
        self._error: type[Exception] = comtypes.COMError  # type: ignore
        uia: Any = comtypes.client.GetModule("UIAutomationCore.dll")
        self._automation: Any = comtypes.client.CreateObject(
            uia.CUIAutomation, interface=uia.IUIAutomation
        )
        self._is_player = self._automation.CreatePropertyCondition(
            AUTOMATION_ID, PLAYER
        )
        self._is_video = self._automation.CreatePropertyConditionEx(
            CLASS_NAME, VIDEO, MATCH_SUBSTRING
        )
        self._is_image = self._automation.CreatePropertyCondition(CONTROL_TYPE, IMAGE)

    def ask(self, handle: int) -> VideoPlace | None:
        """Return where the video is, None if Chrome tells of none."""
        place = None
        for _ in range(2):
            window = windows.get_rect(handle)
            if window is None:
                return None
            place = self._look(handle, window)
            if windows.get_rect(handle) == window:
                break
            # It moved meanwhile, so the two do not belong together.
        return place

    def forget(self, handle: int) -> None:
        """Let go of what was kept of a window."""
        self._kept.pop(handle, None)

    def _look(self, handle: int, window: Rect) -> VideoPlace | None:
        """Ask the elements that were kept, or look for them if they are gone."""
        kept = self._kept.pop(handle, None)
        place = kept and self._read(kept, window)
        if not place:
            kept = self._find(handle)
            place = kept and self._read(kept, window)
        if kept and place:
            self._kept[handle] = kept
        return place or None

    def _find(self, handle: int) -> _Found | None:
        """Look for the player, its video and their page."""
        try:
            player = self._automation.ElementFromHandle(handle).FindFirst(
                TREE_DESCENDANTS, self._is_player
            )
            video = player and player.FindFirst(TREE_DESCENDANTS, self._is_video)
            page = player
            while page and page.CurrentAutomationId != PAGE:
                page = self._automation.RawViewWalker.GetParentElement(page)
        except self._error:
            return None  # the window closed, or the page changed right now
        return _Found(player, video, page) if video and page else None

    def _read(self, found: _Found, window: Rect) -> VideoPlace | None:
        """Ask the elements; None if they are gone, or not to be seen in the window."""
        try:
            # Asked before and after its place, as the player can go there or come back
            # right now.
            was_mini = self._is_in_miniplayer(found.player)
            video = _find_rect(found.video, window)
            if not video.width or not video.height:
                return None
            marks = set(found.player.CurrentClassName.split())
            return VideoPlace(
                (window.width, window.height),
                video,
                _find_rect(found.page, window),
                was_mini or self._is_in_miniplayer(found.player),
                # Chrome then lays an image over the video, which has none otherwise.
                bool(found.video.FindFirst(TREE_CHILDREN, self._is_image)),
                address=found.page.GetCurrentPropertyValue(VALUE) or "",
                is_still=not STANDS_STILL.isdisjoint(marks),
                has_strip=PRECISE_SEEKING in marks,
            )
        except self._error:
            return None

    def _is_in_miniplayer(self, player: Any) -> bool:
        """Tell whether the player says so, or a miniplayer is around it.

        The same player goes there and back, so this is asked every time. YouTube may
        not change both at once, so one of them is enough.
        """
        if MINIPLAYER in player.CurrentClassName.split():
            return True
        walker = self._automation.RawViewWalker
        around = walker.GetParentElement(player)
        while around and around.CurrentAutomationId != PAGE:
            if AROUND_MINIPLAYER in (around.CurrentClassName or "").lower():
                return True
            around = walker.GetParentElement(around)
        return False


def _find_rect(element: Any, window: Rect) -> Rect:
    """Return an element's place from the window's top left corner."""
    box = element.CurrentBoundingRectangle
    return Rect(
        box.left - window.left,
        box.top - window.top,
        box.right - box.left,
        box.bottom - box.top,
    )


def _is_same(answer: VideoPlace | None, before: VideoPlace | None) -> bool:
    """Tell whether an answer says the same as the last one, whenever it was asked."""
    if answer is None or before is None:
        return answer is before
    return (answer, answer.is_still, answer.has_strip) == (
        before,
        before.is_still,
        before.has_strip,
    )


class _Watched:
    """A window, its last answer, and when to ask about it again."""

    def __init__(self) -> None:
        self.place: VideoPlace | None = None
        # For the regular look, and for the last event.
        self.look_at = 0.0
        self.event_at = math.inf
        # Until when events have to wait.
        self.quiet_until = 0.0
        # Whether the next answer is news whatever it says, as the one before it does
        # not count any more.
        self.is_anew = True

    @property
    def ask_at(self) -> float:
        return min(self.look_at, self.event_at)


class ChromeVideos:
    """Keeps the place of the video for every Chrome window it is told of."""

    def __init__(self, make_asker: Callable[[], Asker] = ChromeAsker) -> None:
        self._make_asker = make_asker
        # Called after an answer that differs from the last one, on the thread that
        # asks.
        self.on_news: Callable[[], None] = lambda: None
        # Where the game is in the videos seen so far, by their names.
        self.games: dict[str, GameInVideo] = {}
        self._windows: dict[int, _Watched] = {}
        self._forgotten: list[int] = []
        # Held for all of the above, and told when there is something to ask.
        self._news = threading.Condition()
        self._is_stopped = False
        self._errors: set[str] = set()
        # The processes whose events come.
        self._heard: set[int] = set()
        self._ready = threading.Event()
        self._thread_id = 0
        # Windows calls it, so it has to stay.
        self._procedure = WIN_EVENT_PROC(self._pass_on)
        self.threads = (
            threading.Thread(target=self._listen, daemon=True),
            threading.Thread(target=self._keep_asking, daemon=True),
        )

    def start(self) -> None:
        """Start to listen and to ask."""
        for thread in self.threads:
            thread.start()
        self._ready.wait()

    def stop(self) -> None:
        """Stop both."""
        with self._news:
            self._is_stopped = True
            self._news.notify()
        user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
        for thread in self.threads:
            thread.join(1)

    def watch(self, handle: int) -> None:
        """Ask about this window from now on, and right now as if for the first time."""
        with self._news:
            watched = self._windows.setdefault(handle, _Watched())
            watched.look_at = min(watched.look_at, time.monotonic())
            watched.is_anew = True
            self._news.notify()
        process = windows.get_process(handle)
        if process and process not in self._heard:
            self._heard.add(process)
            user32.PostThreadMessageW(self._thread_id, WM_LISTEN_TO, process, 0)

    def forget(self, handle: int) -> None:
        """Ask no more about this window."""
        with self._news:
            if self._windows.pop(handle, None) is not None:
                self._forgotten.append(handle)
                self._news.notify()

    def find_place(self, handle: int) -> VideoPlace | None:
        """Return where the video was at the last answer, None if that is not known."""
        with self._news:
            watched = self._windows.get(handle)
            return None if watched is None else watched.place

    def on_event(self, event: int, handle: int, object_id: int) -> None:
        """Take note that something in a window moved.

        Chrome tells it of whatever holds all that moved, so any of them counts.
        """
        if event not in EVENTS or object_id == OBJID_CURSOR:
            return
        root = user32.GetAncestor(handle, GA_ROOT) or handle
        with self._news:
            watched = self._windows.get(root)
            if watched is not None:
                # The time of the event, and not just at once: so the window that waits
                # longest is always the next one.
                now = max(time.monotonic(), watched.quiet_until)
                watched.event_at = min(watched.event_at, now)
                self._news.notify()

    def _pass_on(
        self,
        _hook: int,
        event: int,
        handle: int | None,
        object_id: int,
        _child: int,
        _thread: int,
        _time: int,
    ) -> None:
        if handle:
            self.on_event(event, handle, object_id)

    def _listen(self) -> None:
        """Let Windows call us, which it does while this thread waits for a message."""
        self._thread_id = kernel32.GetCurrentThreadId()
        message = wintypes.MSG()
        # A thread can only be sent a message after it asked for one.
        user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)
        self._ready.set()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message != WM_LISTEN_TO:
                continue
            # Windows drops all of them by itself when this thread ends.
            for event in EVENTS:
                user32.SetWinEventHook(
                    event,
                    event,
                    None,
                    self._procedure,
                    message.wParam,
                    0,
                    WINEVENT_OUTOFCONTEXT,
                )

    def _keep_asking(self) -> None:
        asker: Asker | None = None
        while True:
            found = self._wait_for_window()
            if found is None:
                return
            handle, watched, is_look = found
            with self._news:
                # Before asking, as the window can be watched anew meanwhile.
                is_anew, watched.is_anew = watched.is_anew, False
            place, began = None, time.monotonic()
            try:
                asker = asker or self._make_asker()
                self._let_go(asker)
                if is_look:
                    # What was kept can belong to a tab that is hidden by now, and it
                    # still answers.
                    asker.forget(handle)
                if YOUTUBE in windows.get_title(handle):
                    place = asker.ask(handle)
            except Exception as error:
                if repr(error) not in self._errors:
                    self._errors.add(repr(error))
                    messages.warn_unexpected(error, "Retrying in half a second.")
            if place is not None:
                place = dataclasses.replace(place, asked_at=began)
            with self._news:
                is_new = is_anew or not _is_same(place, watched.place)
                watched.place = place
                if place is None:
                    watched.quiet_until = time.monotonic() + NOTHING_WAITS
            if is_new:
                self.on_news()

    def _wait_for_window(self) -> tuple[int, _Watched, bool] | None:
        """Return the next window to ask about, once there is one, and whether that is
        for the regular look; None at the end."""
        with self._news:
            while not self._is_stopped:
                now = time.monotonic()
                handle, watched = min(
                    self._windows.items(),
                    key=lambda each: each[1].ask_at,
                    default=(0, None),
                )
                if watched is None:
                    self._news.wait()
                elif watched.ask_at > now:
                    self._news.wait(watched.ask_at - now)
                else:
                    # Set before asking, so that an event meanwhile asks once more.
                    is_look, watched.event_at = watched.look_at <= now, math.inf
                    if is_look:
                        watched.look_at = now + ASK_EVERY
                    # A minimized one has the same place when it is back.
                    if windows.get_rect(handle) is not None:
                        return handle, watched, is_look
        return None

    def _let_go(self, asker: Asker) -> None:
        with self._news:
            forgotten, self._forgotten = self._forgotten, []
        for handle in forgotten:
            asker.forget(handle)


class ChromeWatcher(Watcher):
    """Reads the game in a YouTube video, whose place Chrome tells."""

    def __init__(self, handle: int, videos: ChromeVideos) -> None:
        super().__init__()
        self._handle = handle
        self._videos = videos
        # What Chrome told last, since when it is so, and when other windows covered
        # Chrome last. And since when the window shows this video: what Chrome told
        # before does not count.
        self._place: VideoPlace | None = None
        self._moved_at = -math.inf
        self._covered_at = -math.inf
        self._since = -math.inf

    @property
    def knows_game(self) -> bool:
        """Tell whether the video has a game, also while its picture is not seen."""
        return self.video in self._videos.games

    @property
    def is_told(self) -> bool:
        """Tell whether Chrome tells where the video is."""
        return self._place is not None

    @property
    def is_elsewhere(self) -> bool:
        """Tell whether the video plays in the miniplayer or in picture-in-picture."""
        place = self._place
        return place is not None and (place.is_mini or place.is_away)

    @property
    def link(self) -> str:
        place = self._place
        return "" if place is None else short_link(place.address)

    @property
    def has_strip(self) -> bool:
        """Tell whether the strip of precise seeking lies over the video."""
        return self._place is not None and self._place.has_strip

    @property
    def is_waiting(self) -> bool:
        """Tell whether Chrome was only just asked where the video is."""
        waited = time.monotonic() - self._since
        return self._place is None and waited <= IS_BACK_WITHIN

    def is_on_page(self, area: Rect, window: Rect) -> bool:
        """Tell whether an area of the screen is on the page, which can be scrolled.

        Only the part of it on the video counts: the game can reach a bit over that.
        """
        place = self._place
        if place is None:
            return True
        video, page = place.video, place.page
        left, right = _clip(
            area.left - window.left, area.width, video.left, video.width
        )
        top, bottom = _clip(area.top - window.top, area.height, video.top, video.height)
        return (
            page.left <= left
            and right <= page.left + page.width
            and page.top <= top
            and bottom <= page.top + page.height
        )

    def new_game(self, game: GameReader | None = None) -> None:
        self._ask_anew()  # it can be the video of another tab
        super().new_game(game)
        self.follow()

    def _come_back(self) -> None:
        self._ask_anew()  # another tab may have been in front

    def _ask_anew(self) -> None:
        """Ask Chrome at once where the video is, and forget what it told before."""
        with self._lock:
            self._since = time.monotonic()
            self._place = None
        self._videos.watch(self._handle)

    def follow(self, window: Rect | None = None) -> None:
        """Work out where the game is, from where Chrome says that the video is.

        On YouTube's miniplayer and in picture-in-picture it is nowhere, on purpose.
        `window` is where Chrome's window is, from a caller that knows it; without it
        Windows is asked when that matters.
        """
        now = time.monotonic()
        with self._lock:
            place = self._videos.find_place(self._handle)
            if place is not None and place.asked_at < self._since:
                place = None
            if place is None and self._place is not None:
                # Chrome tells nothing while other windows cover it completely. Then the
                # video still is where it was, but not to be seen.
                if self._is_covered(window):
                    self._covered_at = now
                if now - self._covered_at <= IS_BACK_WITHIN:
                    place = self._place
            if place != self._place:
                if place is None or self._place is None:
                    self._looked_away = True
                self._moved_at = now
            self._place = place
            self._keep_time()
            game = self._videos.games.get(self.video)
            if place is None or place.is_mini or place.is_away or game is None:
                self.picture = None
            else:
                self.picture = game.picture_in(place.video)

    def _is_covered(self, window: Rect | None) -> bool:
        """Tell whether another window lies on the middle of this one."""
        if window is None:
            window = windows.get_rect(self._handle)
        if window is None:
            return False
        x, y = window.left + window.width // 2, window.top + window.height // 2
        return not windows.is_clear(self._handle, Rect(x, y, 1, 1), window)

    def start(self, handle: int) -> None:
        try:
            super().start(handle)
        except Exception:
            self._videos.forget(handle)  # its game from before has asked already
            raise
        self._videos.watch(handle)

    def stop(self) -> None:
        self._videos.forget(self._handle)
        super().stop()

    def _find_place(self, frame: Image) -> Picture | None:
        self.follow()
        place = self._place
        if place is None or not _is_of(frame, place):
            return None  # the window was resized since the frame or since the answer
        return self.picture

    def _catch_up(self) -> None:
        super()._catch_up()
        if time.monotonic() - self._moved_at <= SETTLES_FOR:
            # The game is at another place in the window, and that is no kick.
            self.game.move_camera()

    @property
    def _is_video_still(self) -> bool:
        # Until Chrome tells it, the video is as it was.
        place = self._place
        return self.game.game_time.is_held if place is None else place.is_still

    def _check_place(self, frame: Image, picture: Picture, is_seen: bool) -> None:
        """Do nothing: Chrome tells it when the video moves."""

    def _search_once(self) -> None:
        """Find the game in the video at its first scoreboard; at a later one, set its
        place right by a pixel or so."""
        # From before the frame, which could already be one of the next video.
        video = self.video
        frame = self._wait_for_frame()
        if frame is None:
            return
        try:
            if not self.paused:
                self._search(video, frame)
            self._tell_news()
        except Exception as error:
            self._report_error(error)
        self.closed.wait(SEARCH_EVERY if self.picture is None else CHECK_EVERY)

    def _search(self, video: str, frame: Image) -> None:
        """Look at a frame that was taken right now, while this video played."""
        taken = time.monotonic()
        self.follow()
        with self._lock:
            place, moved_at = self._place, self._moved_at
        if place is None or place.is_mini or place.is_away or not _is_of(frame, place):
            return
        if taken - moved_at <= SETTLES_FOR:
            return  # Chrome can tell of a change before the frame shows it
        known = self._videos.games.get(video)
        # Two videos can have the same title. One of another shape has its own place.
        before = known.picture_in(place.video) if known is not None else None
        if before is None:
            picture = find_game(frame, place.video)
        else:
            picture = set_right(frame, before)
        if picture is None or not self._was_there(video, place, taken):
            return
        with self._lock:
            if self.video != video or taken - self._since <= SETTLES_FOR:
                return  # it was one of the last video
            self._videos.games[video] = GameInVideo.of(picture, place.video)
            if before is None:
                # Its scoreboard may be gone already. This frame gets read before the
                # live ones, which are newer, get their turn.
                self._read_game(frame, picture)
        self.follow()

    def _was_there(self, video: str, place: VideoPlace, taken: float) -> bool:
        """Tell whether this video was at this place when a frame was taken.

        The frame can be ahead of what Chrome tells. So this waits until Chrome was
        asked so late that it must have known, and tells the same.
        """
        while not self.closed.is_set():
            now = self._videos.find_place(self._handle)
            if self.video != video or now is None or now != place:
                return False
            if now.asked_at - taken > TELLS_WITHIN:
                return True
            if time.monotonic() - taken > GIVES_UP_AFTER:
                return False
            self.closed.wait(0.05)
        return False


def _clip(start: int, size: int, first: int, room: int) -> tuple[int, int]:
    """Return where a part starts and ends, as far as it is within the room."""
    end = first + room
    return min(max(start, first), end), min(max(start + size, first), end)


def _is_of(frame: Image, place: VideoPlace) -> bool:
    """Tell whether a frame has the size that the window had when Chrome was asked."""
    height, width = frame.shape[:2]
    return (width, height) == place.window
