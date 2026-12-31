"""Check on a real Chrome that it tells where a YouTube video is, and when that changes.

    uv run python tests/ai_driven/chrome_check.py <link> <link>

It opens a Chrome window with a profile of its own, and ends it again. It drives the page
through Chrome's debugging port, and never takes the mouse or the keyboard. Its window lies
behind all others. Only `full` and `score` need it in front, for about a minute each.

It has these parts, and does only those that are named before the links, if any are:

    full     full screen, which Chrome only allows to the active window, as a new one is
    views    every other size and place of each video, two minutes for two of them
    once     what one video is enough for, a minute
    asked    whether the events still come after a while with one look a second
    quiet    the same without any question in between
    load     how much Chrome has to do, two minutes
    score    whether the real scorebug stays on the video: only if named, and
             run_scorebug.py --fresh has to run
"""

import ctypes
import json
import math
import subprocess
import sys
import time
import urllib.request
from collections.abc import Callable
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# From athc's dev group: nothing else needs it.
import websocket  # type: ignore
from desk import BOTTOM, FOLDER, OWN, place, raise_up, scorebugs
from stage import BROWSER, PROFILE, close_browser, find_browser, wait_for

from athc.scorebug import windows
from athc.scorebug.sources import YOUTUBE
from athc.scorebug.video.chrome import (
    EVENT_OBJECT_LOCATIONCHANGE,
    EVENT_OBJECT_REORDER,
    EVENT_SYSTEM_SCROLLINGEND,
    ChromeAsker,
    ChromeVideos,
    VideoPlace,
)
from athc.scorebug.windows import Rect, user32

EVENTS = {
    EVENT_OBJECT_LOCATIONCHANGE: "location",
    EVENT_SYSTEM_SCROLLINGEND: "scrolling",
    EVENT_OBJECT_REORDER: "reorder",
}

SHOW_WITHOUT_ACTIVATING = 4
NEAR = 2  # pixels
LOAD_SECONDS = 60
# Seconds until the first scoreboard, and until the scorebug has gone along with its video.
FIRST_SCOREBOARD, GOES_ALONG = 240.0, 2.0
# How far it may be off then, as a share of the video's width.
SAME_SPOT = 0.01
WHILE_SECONDS = 65
LEFT, TOP = 20, 10  # of the window
MAY_TAKE = 5.0  # seconds, until the place has to be right

# The page's own answer, in its own units, which are not pixels when it is zoomed.
VIDEO_IN_PAGE = """(() => {
    const box = document.querySelector('#movie_player .html5-main-video')
        .getBoundingClientRect();
    return [box.left, box.top, box.width, box.height].map(x => x * devicePixelRatio);
})()"""
CLICK = "document.querySelector('#movie_player {}').click()"
PICTURE_IN_PICTURE = """document.querySelector('#movie_player .html5-main-video')
    .requestPictureInPicture().then(() => 1)"""
OUT_OF_PICTURE_IN_PICTURE = "document.exitPictureInPicture().then(() => 1)"
IS_WIDE = "!!document.querySelector('ytd-watch-flexy[theater]')"
IS_MINI = "!!document.querySelector('ytd-miniplayer #movie_player')"
CHANNEL = "https://www.youtube.com/channel/UC1aWfIz85O-OCFkOg8efJRg/videos"
FIRST_OF_THE_CHANNEL = """document
    .querySelector('ytd-rich-item-renderer a[href*="/watch"]').click()"""
# The channel's own page has no previews that play.
RESULTS = "https://www.youtube.com/results?search_query=PNFL+Network+49W16"
# The middle of another video on the page that can be seen, but not under the miniplayer.
ANOTHER_VIDEO = """(() => {
    const seen = [...document.querySelectorAll('ytd-video-renderer img')]
        .map(each => each.getBoundingClientRect())
        .find(box => box.width > 100 && box.top > 60 && box.bottom < innerHeight);
    return seen ? [seen.left + seen.width / 2, seen.top + seen.height / 2] : null;
})()"""
# Whether a video outside the player plays.
PREVIEW_PLAYS = """[...document.querySelectorAll('video')].some(each =>
    !each.closest('#movie_player') && !each.paused && each.currentTime > 0
    && each.getBoundingClientRect().width > 0)"""


class Chrome:
    """A Chrome of our own, driven through its debugging port."""

    def __init__(self, link: str) -> None:
        if find_browser():
            raise SystemExit("This Chrome is open already: end it first.")
        port_file = PROFILE / "DevToolsActivePort"
        port_file.unlink(missing_ok=True)
        # With port 0 it takes a free one, and writes it into its profile.
        # Its window opens without becoming the active one.
        quiet = subprocess.STARTUPINFO()
        quiet.dwFlags = subprocess.STARTF_USESHOWWINDOW
        quiet.wShowWindow = SHOW_WITHOUT_ACTIVATING
        self.program = subprocess.Popen(
            [*BROWSER, "--remote-debugging-port=0", link], startupinfo=quiet
        )
        try:
            self._connect(port_file)
        except BaseException:
            self.close()
            raise

    def _connect(self, port_file: Path) -> None:
        end = time.monotonic() + 20
        while not port_file.exists() or not port_file.read_text():
            if time.monotonic() > end or self.program.poll() is not None:
                raise SystemExit("Chrome did not start.")
            time.sleep(0.1)
        self.port = int(port_file.read_text().split()[0])
        self.browser = Socket(self._read("version")["webSocketDebuggerUrl"])
        pages = [each for each in self._read("list") if each["type"] == "page"]
        self.page = Socket(pages[0]["webSocketDebuggerUrl"])
        self.set_zoom(1.0)

    def close(self) -> None:
        """End this Chrome, and wait until it has. By force only if nothing else helps,
        as it would then ask at its next start whether to restore its pages."""
        try:
            # A new connection, as an old one may still wait for an answer.
            Socket(self._read("version")["webSocketDebuggerUrl"]).call("Browser.close")
            self.program.wait(10)
        except Exception as error:
            if self.program.poll() is None and not close_browser(self.program.pid):
                print("Chrome had to be ended by force:", error)
                self.program.terminate()

    def _read(self, what: str) -> Any:
        link = f"http://127.0.0.1:{self.port}/json/{what}"
        with urllib.request.urlopen(link, timeout=10) as answer:
            return json.load(answer)

    def run(self, script: str) -> Any:
        """Run a script in the page, as if the user had clicked."""
        answer = self.page.call(
            "Runtime.evaluate",
            expression=script,
            returnByValue=True,
            awaitPromise=True,
            userGesture=True,
        )
        if "exceptionDetails" in answer:
            raise RuntimeError(answer["exceptionDetails"])
        return answer["result"].get("value")

    def open(self, link: str) -> None:
        """Open a video, and wait until it plays."""
        self.page.call("Page.navigate", url=link)
        time.sleep(1)
        self.wait_for_video()

    def wait_for_video(self) -> None:
        """Wait until the video plays, without an advertisement."""
        end = time.monotonic() + 90
        while time.monotonic() < end:
            host = self.run("location.host")
            if host != "www.youtube.com":
                raise SystemExit(f"YouTube shows another page first: {host}")
            if self.run(
                """(() => {
                    const player = document.querySelector('#movie_player');
                    const video = player?.querySelector('.html5-main-video');
                    return !!video && !player.classList.contains('ad-showing')
                        && video.currentTime > 1 && !video.paused;
                })()"""
            ):
                return
            time.sleep(0.5)
        raise SystemExit("The video does not play: " + self.run("document.title"))

    def press(self, key: str, code: str, number: int) -> None:
        """Press a key in the page, without the keyboard."""
        for kind in "keyDown", "keyUp":
            self.page.call(
                "Input.dispatchKeyEvent",
                type=kind,
                key=key,
                code=code,
                windowsVirtualKeyCode=number,
            )

    def point(self, kind: str, x: float, y: float) -> None:
        """Move or click in the page, without the mouse."""
        button = "none" if kind == "mouseMoved" else "left"
        self.page.call(
            "Input.dispatchMouseEvent", type=kind, x=x, y=y, button=button, clickCount=1
        )

    def set_zoom(self, zoom: float) -> None:
        """Set the size of all pages, as the user does in Chrome's settings."""
        made = self.browser.call(
            "Target.createTarget", url="chrome://settings/appearance", background=True
        )["targetId"]
        try:
            link = next(e for e in self._read("list") if e["id"] == made)
            settings = Socket(link["webSocketDebuggerUrl"])
            time.sleep(1)
            settings.call(
                "Runtime.evaluate",
                expression=f"chrome.settingsPrivate.setDefaultZoom({zoom})",
                awaitPromise=True,
            )
        finally:
            self.browser.call("Target.closeTarget", targetId=made)

    def set_window(self, **bounds: Any) -> None:
        """Change the window, such as windowState="maximized"."""
        number = self.page.call("Browser.getWindowForTarget")["windowId"]
        self.page.call("Browser.setWindowBounds", windowId=number, bounds=bounds)

    def processor_time(self) -> float:
        """Return the seconds that all of this Chrome's processes have used so far."""
        found = self.browser.call("SystemInfo.getProcessInfo")["processInfo"]
        return sum(each["cpuTime"] for each in found)


class Socket:
    """One connection to Chrome's debugging port."""

    def __init__(self, link: str) -> None:
        # Chrome refuses a connection that says which page it comes from.
        self._socket = websocket.create_connection(
            link, timeout=20, suppress_origin=True
        )
        self._number = 0

    def call(self, method: str, **parameters: Any) -> dict[str, Any]:
        """Ask for one thing, and return the answer."""
        self._number += 1
        asked = {"id": self._number, "method": method, "params": parameters}
        self._socket.send(json.dumps(asked))
        while True:
            answer = json.loads(self._socket.recv())
            if answer.get("id") != self._number:
                continue
            if "error" in answer:
                raise RuntimeError(f"{method}: {answer['error']}")
            return answer["result"]


@dataclass(frozen=True)
class Answer:
    """What Chrome told: where the video is on the screen, and how it plays."""

    video: Rect
    is_mini: bool
    is_away: bool

    @classmethod
    def of(cls, place: VideoPlace, window: Rect) -> "Answer":
        video = place.video
        left, top = window.left + video.left, window.top + video.top
        on_screen = Rect(left, top, video.width, video.height)
        return cls(on_screen, place.is_mini, place.is_away)


class NotingAsker(ChromeAsker):
    """The scorebug's own, which notes every answer for the checks."""

    def __init__(self, follower: "Follower") -> None:
        super().__init__()
        self.follower = follower

    def ask(self, handle: int) -> VideoPlace | None:
        while self.follower.rests:
            time.sleep(0.05)
        began = time.perf_counter()
        found, window = super().ask(handle), windows.get_rect(handle)
        answer = Answer.of(found, window) if found and window else None
        self.follower.answers.append((time.perf_counter(), answer))
        self.follower.costs.append(time.perf_counter() - began)
        return found


class Follower(ChromeVideos):
    """What keeps the video's place for the scorebug, and what it was told."""

    def __init__(self, handle: int) -> None:
        super().__init__(lambda: NotingAsker(self))
        self.handle = handle
        self.events: list[tuple[float, int]] = []  # when, and which
        self.answers: list[tuple[float, Answer | None]] = []
        self.costs: list[float] = []
        # For the checks: no event counts, and nothing is asked at all.
        self.is_deaf = self.rests = False
        self.start()
        self.watch(handle)

    @property
    def answer(self) -> Answer | None:
        return self.answers[-1][1] if self.answers else None

    def on_event(self, event: int, handle: int, object_id: int) -> None:
        if user32.GetAncestor(handle, windows.GA_ROOT) == self.handle:
            self.events.append((time.perf_counter(), event))
        if not self.is_deaf:
            super().on_event(event, handle, object_id)


def tell(passed: bool, what: str) -> bool:
    print("pass " if passed else "FAIL ", what, flush=True)
    return passed


def off_by(one: Rect, other: Rect) -> float:
    """Return how far the farthest edge is off."""
    return max(
        abs(one.left - other.left),
        abs(one.top - other.top),
        abs(one.left + one.width - other.left - other.width),
        abs(one.top + one.height - other.top - other.height),
    )


class Frames:
    """Notes the size of the window's last captured frame."""

    def __init__(self, handle: int) -> None:
        from windows_capture import WindowsCapture

        self.size, self.at = (0, 0), 0.0
        capture = WindowsCapture(
            cursor_capture=False, draw_border=False, window_hwnd=handle
        )

        def on_frame_arrived(frame: Any, control: Any) -> None:
            height, width = frame.frame_buffer.shape[:2]
            self.size, self.at = (width, height), time.perf_counter()

        def on_closed() -> None:
            pass

        capture.event(on_frame_arrived)
        capture.event(on_closed)
        self.control = capture.start_free_threaded()


class Check:
    """Checks one Chrome window in every view."""

    def __init__(self, chrome: Chrome, handle: int, follower: Follower) -> None:
        self.chrome, self.handle, self.follower = chrome, handle, follower
        self.frames = Frames(handle)
        self.truth: Rect | None = None  # the last one

    def find_truth(self) -> Rect:
        """Return the video's place on the screen by the page itself."""
        left, top, width, height = self.chrome.run(VIDEO_IN_PAGE)
        page_left, page_top = self.find_origin()
        return Rect(
            round(page_left + left), round(page_top + top), round(width), round(height)
        )

    def find_origin(self) -> tuple[int, int]:
        """Return where the page begins on the screen, by the window it is drawn in.

        Chrome hides it, and tells nothing, while other windows cover its own.
        """
        end = time.perf_counter() + MAY_TAKE
        while time.perf_counter() < end:
            area = self._find_page_window()
            if area is not None:
                return area.left, area.top
            time.sleep(0.05)
        raise SystemExit("FAIL  Another window covers this Chrome.")

    def _find_page_window(self) -> Rect | None:
        found: list[int] = []

        def look(child: int, _: int) -> bool:
            name = ctypes.create_unicode_buffer(64)
            user32.GetClassNameW(wintypes.HWND(child), name, 64)
            if name.value == "Chrome_RenderWidgetHostHWND" and windows.is_visible(
                child
            ):
                found.append(child)
            return True

        user32.EnumChildWindows(
            wintypes.HWND(self.handle), windows.ENUM_PROC(look), wintypes.LPARAM(0)
        )
        return windows.get_client(found[0]) if found else None

    def view(
        self,
        name: str,
        change: Callable[[], object],
        until: str = "true",
        is_first: bool = False,
    ) -> None:
        """Change the view, and check what Chrome tells of it once the page has it."""
        follower = self.follower
        events, began = len(follower.events), time.perf_counter()
        change()
        while not self.chrome.run(until) and time.perf_counter() - began < MAY_TAKE:
            time.sleep(0.05)
        truth, since = None, began
        end = time.perf_counter() + MAY_TAKE
        while time.perf_counter() < end:
            time.sleep(0.1)
            now = self.find_truth()
            if now != truth:
                truth, since = now, time.perf_counter()
            answer = follower.answer
            is_right = answer is not None and off_by(answer.video, now) <= NEAR
            if is_right and time.perf_counter() - since > 0.8:
                break
        assert truth is not None
        if truth == self.truth and not is_first:
            tell(
                False, f"{name}: the page itself did not change, so nothing is checked"
            )
            return
        self.truth = truth
        right_at = None
        for at, answer in reversed(follower.answers):
            if answer is None or off_by(answer.video, truth) > NEAR:
                break
            right_at = at
        answer = follower.answer
        off = off_by(answer.video, truth) if answer else None
        after = "never"
        if right_at is not None:
            after = f"after {1000 * max(0.0, right_at - began):.0f} ms"
        tell(
            right_at is not None,
            f"{name}: {truth.width} x {truth.height}, off by {off} pixels, right {after}",
        )
        come = follower.events[events:]
        if not is_first and not follower.is_deaf:
            named = " + ".join(sorted({EVENTS[event] for _, event in come})) or "none"
            first = f"{1000 * (come[0][0] - began):.0f} ms" if come else "never"
            tell(
                bool(come), f"{name}: event {named} ({len(come)}), first after {first}"
            )
        self.see_state(name)
        area = windows.get_rect(self.handle)
        end = time.perf_counter() + 2
        while time.perf_counter() < end and self.frames.at < time.perf_counter() - 0.3:
            time.sleep(0.05)
        if area is None or self.frames.size != (area.width, area.height):
            tell(False, f"{name}: frame {self.frames.size}, window {area}")

    def see_state(self, name: str) -> None:
        """Check whether Chrome is right about the miniplayer and picture-in-picture."""
        truth = tuple(
            self.chrome.run(f"[{IS_MINI}, !!document.pictureInPictureElement]")
        )
        end, told = time.perf_counter() + MAY_TAKE, None
        while time.perf_counter() < end:
            answer = self.follower.answer
            told = (answer.is_mini, answer.is_away) if answer else None
            if told == truth:
                break
            time.sleep(0.05)
        if told != truth or any(truth):
            tell(told == truth, f"{name}: miniplayer, picture-in-picture: {told}")

    def all_views(self) -> None:
        """Go through every view of one video."""
        run, wide = self.chrome.run, CLICK.format(".ytp-size-button")
        place(self.handle, LEFT, TOP, (1500, 1000))
        self.view("normal view", lambda: None, is_first=True)
        self.view("moved", lambda: place(self.handle, LEFT + 40, TOP + 10))
        self.view("scrolled", lambda: run("scrollBy(0, 150)"))
        self.view("scrolled back", lambda: run("scrollBy(0, -150)"))
        self.view("theater mode", lambda: run(wide))
        self.view("theater, scrolled", lambda: run("scrollBy(0, 150)"))
        self.view("theater, scrolled back", lambda: run("scrollBy(0, -150)"))
        self.view("normal view again", lambda: run(wide))
        self.view(
            "resized", lambda: place(self.handle, LEFT + 40, TOP + 10, (1300, 900))
        )
        self.view("maximized", lambda: self.chrome.set_window(windowState="maximized"))
        self.view("not maximized", lambda: self.chrome.set_window(windowState="normal"))
        self.view("at 125%", lambda: self.chrome.set_zoom(1.25))
        self.view("at 125%, scrolled", lambda: run("scrollBy(0, 150)"))
        self.view("at 100% again", lambda: self.chrome.set_zoom(1.0))
        run("scrollTo(0, 0)")
        self.away("picture-in-picture")
        self.view("miniplayer", lambda: self.chrome.press("i", "KeyI", 73), IS_MINI)
        print("      its title:", windows.get_title(self.handle))
        self.away("picture-in-picture from the miniplayer")
        self.view(
            "out of the miniplayer",
            lambda: self.chrome.press("i", "KeyI", 73),
            "!" + IS_MINI,
        )

    def full_screen(self) -> None:
        """Full screen and back, from the normal view and from theater mode.

        Chrome only allows it to the active window, which a new one mostly is.
        """
        run, whole = self.chrome.run, CLICK.format(".ytp-fullscreen-button")
        self.view("normal view", lambda: None, is_first=True)
        for start in "normal view", "theater mode":
            if not windows.is_active(self.handle):
                tell(False, "this Chrome is not the active window: run this part again")
                return
            self.view(
                f"full screen from {start}",
                lambda: run(whole),
                "!!document.fullscreenElement",
            )
            self.view(
                f"back to {start}", lambda: run(whole), "!document.fullscreenElement"
            )
            if start == "normal view":
                run(CLICK.format(".ytp-size-button"))
                time.sleep(1)

    def away(self, name: str) -> None:
        """Take the video to picture-in-picture and back."""
        self.chrome.run(PICTURE_IN_PICTURE)
        self.see_state(name)
        self.chrome.run(OUT_OF_PICTURE_IN_PICTURE)
        self.see_state(name + ", back")

    def without_events(self) -> None:
        """Theater mode, found by the look each second alone."""
        self.follower.is_deaf = True
        wide = CLICK.format(".ytp-size-button")
        self.view("theater mode without events", lambda: self.chrome.run(wide))
        self.view("normal view without events", lambda: self.chrome.run(wide))
        self.follower.is_deaf = False

    def after_a_while(self, is_asked: bool) -> None:
        """Do the events still come after a minute of keys and clicks?"""
        name = f"{WHILE_SECONDS} s {'with' if is_asked else 'without'} a question"
        self.view("normal view", lambda: None, is_first=True)
        self.view("scrolled", lambda: self.chrome.run("scrollTo(0, 100)"))
        self.follower.rests = not is_asked
        time.sleep(1.5)
        asked, before = len(self.follower.answers), self.chrome.run("scrollY")
        end = time.perf_counter() + WHILE_SECONDS
        while time.perf_counter() < end:
            # Chrome takes note of these, and the page does nothing with them.
            self.chrome.press("Shift", "ShiftLeft", 16)
            for kind in "mousePressed", "mouseReleased":
                self.chrome.point(kind, 4, 300)
            time.sleep(2)
        asked = len(self.follower.answers) - asked
        still, events = self.chrome.run("scrollY"), len(self.follower.events)
        self.chrome.run("scrollBy(0, 80)")
        time.sleep(1.5)
        after, come = self.chrome.run("scrollY"), len(self.follower.events) - events
        tell(
            before == still == after - 80 and come > 0 and is_asked == (asked > 0),
            f"{name}: asked {asked} times, {come} events at the next scroll, "
            f"scrollY {before}, {still}, then {after}",
        )

        def ask_again() -> None:
            self.follower.rests = False

        self.view(f"{name}, asked again", ask_again, is_first=True)
        self.view(f"{name}, scrolled", lambda: self.chrome.run("scrollTo(0, 0)"))

    def preview(self) -> None:
        """A preview of another video, which plays under the pointer, must not count."""
        chrome = self.chrome
        chrome.page.call("Page.navigate", url=RESULTS)
        time.sleep(1)
        time.sleep(3)
        plays = self.hover()
        answer = self.follower.answer
        tell(
            plays and answer is None,
            f"a preview alone: plays {plays}, told {answer}",
        )
        self.click_first_video()
        self.view("a video from the results of a search", lambda: None, is_first=True)
        self.view("its miniplayer", lambda: chrome.press("i", "KeyI", 73), IS_MINI)
        print("      its title:", windows.get_title(self.handle))
        plays = self.hover()  # YouTube plays none while there is a miniplayer
        answer, truth = self.follower.answer, self.find_truth()
        tell(
            answer is not None and off_by(answer.video, truth) <= NEAR,
            f"the pointer on another video beside it: plays {plays}, told {answer}",
        )

    def hover(self) -> bool:
        """Keep the pointer on another video of the page; tell whether that plays."""
        spot = self.chrome.run(ANOTHER_VIDEO)
        for step in range(12) if spot else ():
            self.chrome.point("mouseMoved", spot[0] + 3 * step, spot[1] + step)
            time.sleep(0.4)
        return self.chrome.run(PREVIEW_PLAYS)

    def tabs(self) -> None:
        """Only the tab in front counts, also right after a switch."""
        chrome, first = self.chrome, self.chrome.page
        for name, link in (
            ("another video", RESULTS),
            ("a page that is not YouTube", "https://en.wikipedia.org/wiki/Super_Bowl"),
        ):
            made = chrome.browser.call("Target.createTarget", url=link)["targetId"]
            try:
                port = f"ws://127.0.0.1:{chrome.port}/devtools/page/{made}"
                chrome.page = Socket(port)
                if link == RESULTS:
                    self.click_first_video()
                    self.view(f"{name} in a new tab", lambda: None, is_first=True)
                else:
                    time.sleep(3)
                    told = self.follower.find_place(self.handle)
                    tell(told is None, f"{name} in a new tab: told {told}")
            finally:
                chrome.browser.call("Target.closeTarget", targetId=made)
                chrome.page = first
            self.view(f"back from {name}", lambda: None, is_first=True)

    def click_first_video(self) -> None:
        """Open a video from the results of a search, in the same page."""
        first = "document.querySelector('ytd-video-renderer a[href*=\"/watch\"]')"
        end = time.perf_counter() + 15
        while not self.chrome.run(f"!!{first}") and time.perf_counter() < end:
            time.sleep(0.2)
        self.chrome.run(f"{first}.click()")
        self.chrome.wait_for_video()

    def end(self) -> None:
        """The end of a video, and a pause, are no picture-in-picture."""
        player = "document.querySelector('#movie_player')"
        self.chrome.run(f"{player}.pauseVideo()")
        time.sleep(1.5)
        self.see_state("paused")
        self.chrome.run(
            f"{player}.seekTo({player}.getDuration() - 1); {player}.playVideo()"
        )
        time.sleep(4)
        self.see_state("ended")
        answer = self.follower.answer
        state = self.chrome.run(f"{player}.getPlayerState()")
        tell(
            answer is not None and not answer.is_away and state == 0,
            f"paused, then ended (state {state}): no picture-in-picture",
        )

    def once(self) -> None:
        """What one video is enough for."""
        self.view("normal view", lambda: None, is_first=True)
        self.without_events()
        self.tabs()
        self.preview()
        self.end()


class Score:
    """Checks that the real scorebug stays on its video, and hides where it should."""

    def __init__(self, check: Check) -> None:
        self.check, self.run = check, check.chrome.run
        end = time.monotonic() + FIRST_SCOREBOARD
        while (spot := self.find_spot()) is None and time.monotonic() < end:
            time.sleep(0.5)
        if spot is None:
            raise SystemExit("FAIL  No scoreboard came.")
        self.spot = spot

    def find_spot(self) -> tuple[float, ...] | None:
        """Return where the scorebug is in the video, and its height, as shares of the
        video's width; None while it does not show."""
        found = [each for each in scorebugs().values() if each["visible"]]
        if not found or not found[0]["area"]:
            return None
        left, top, width, height = found[0]["area"]
        video = self.check.find_truth()
        middle, bottom = left + width / 2 - video.left, top + height - video.top
        return middle / video.width, bottom / video.width, height / video.width

    def follows(self, name: str, change: Callable[[], object], until="true") -> None:
        """Change the view, and wait until the scorebug is at its place in the video."""
        change()
        while not self.run(until):
            time.sleep(0.05)
        began, spot, fits = time.perf_counter(), None, False
        while not fits and time.perf_counter() - began < GOES_ALONG:
            spot = self.find_spot()
            fits = spot is not None and all(
                abs(now - usual) <= SAME_SPOT
                for now, usual in zip(spot, self.spot, strict=True)
            )
        took = 1000 * (time.perf_counter() - began)
        tell(fits, f"{name}: the scorebug is there after {took:.0f} ms, {spot}")

    def hides(self, name: str, change: Callable[[], object]) -> None:
        """Change the view, and wait until no scorebug shows."""
        change()
        end = time.perf_counter() + GOES_ALONG
        while self.find_spot() is not None and time.perf_counter() < end:
            time.sleep(0.05)
        time.sleep(0.5)
        tell(self.find_spot() is None, f"{name}: the scorebug hides")

    def all_views(self) -> None:
        handle = self.check.handle
        wide = CLICK.format(".ytp-size-button")
        whole = CLICK.format(".ytp-fullscreen-button")
        if windows.is_active(handle):
            is_whole = "!!document.fullscreenElement"
            self.follows("full screen", lambda: self.run(whole), is_whole)
            self.follows("back", lambda: self.run(whole), "!" + is_whole)
        else:
            tell(False, "full screen: this Chrome is not the active window")
        self.follows("theater mode", lambda: self.run(wide), IS_WIDE)
        self.follows("normal view", lambda: self.run(wide), "!" + IS_WIDE)
        self.follows("scrolled a bit", lambda: self.run("scrollBy(0, 60)"))
        self.hides("scrolled away", lambda: self.run("scrollBy(0, 900)"))
        self.follows("scrolled back", lambda: self.run("scrollTo(0, 0)"))
        size = 1200, 850
        self.follows("resized", lambda: place(handle, LEFT, TOP, size))
        self.follows("as before", lambda: place(handle, LEFT, TOP, (1500, 1000)))
        self.hides("picture-in-picture", lambda: self.run(PICTURE_IN_PICTURE))
        self.follows("back from it", lambda: self.run(OUT_OF_PICTURE_IN_PICTURE))
        self.miniplayer()

    def miniplayer(self) -> None:
        """Never there, not even for a moment, and back at once in the normal view."""
        chrome, seen = self.check.chrome, []
        chrome.press("i", "KeyI", 73)
        while not self.run(IS_MINI):
            time.sleep(0.01)
        end = time.perf_counter() + 4
        while time.perf_counter() < end:
            seen += [each["visible"] for each in scorebugs().values()]
            time.sleep(0.05)
        title = windows.get_title(self.check.handle)
        # The scorebug takes a quarter of a second to fade, and is noted ten times a second.
        tell(
            not any(seen[10:]), f"miniplayer over {title!r}: {sum(seen)} of {len(seen)}"
        )
        self.follows("out of it", lambda: chrome.press("i", "KeyI", 73), "!" + IS_MINI)


def measure_load(chrome: Chrome, when: str) -> None:
    # Chrome does much less while other windows cover it, so that would not count.
    chrome.run(
        """window.wasHidden = document.hidden;
        document.addEventListener('visibilitychange', () => window.wasHidden = true)"""
    )
    before = chrome.processor_time()
    time.sleep(LOAD_SECONDS)
    used = chrome.processor_time() - before
    tell(
        not chrome.run("window.wasHidden"),
        f"load {when}: {100 * used / LOAD_SECONDS:.1f}% of one processor, never covered",
    )


def main(parts: list[str], links: list[str]) -> None:
    FOLDER.mkdir(exist_ok=True)
    chrome = Chrome(links[0])
    try:
        handle = wait_for(chrome.program.pid, YOUTUBE, 1)[0]
        place(handle, LEFT, TOP, (1500, 1000))
        if {"full", "score"}.isdisjoint(parts):
            raise_up(handle, BOTTOM)
        else:
            raise_up(handle)
        chrome.wait_for_video()
        if "load" in parts:
            measure_load(chrome, "before Chrome was first asked")
        began, follower = time.perf_counter(), Follower(handle)
        time.sleep(3)
        first = next((at for at, answer in follower.answers if answer), math.inf)
        print(f"      first place after {first - began:.2f} s")
        if "load" in parts:
            measure_load(chrome, "with one look a second")
        check = Check(chrome, handle, follower)
        for number, link in enumerate(links if "views" in parts else ()):
            if number:
                chrome.open(link)
            print(windows.get_title(handle))
            check.all_views()
        if "full" in parts:
            check.full_screen()
        if "score" in parts:
            # Only the scorebugs of these programs count.
            OWN.write_text(str(chrome.program.pid))
            Score(check).all_views()
            chrome.page.call("Page.navigate", url=CHANNEL)
            time.sleep(4)
            chrome.run(FIRST_OF_THE_CHANNEL)
            chrome.wait_for_video()
            chrome.run("document.querySelector('#movie_player').seekTo(300)")
            Score(check).miniplayer()
            OWN.unlink()
        for part, do in (
            ("asked", lambda: check.after_a_while(True)),
            ("quiet", lambda: check.after_a_while(False)),
            ("once", check.once),
        ):
            if part in parts:
                if part != parts[0]:
                    chrome.open(links[0])
                do()
    finally:
        chrome.close()


if __name__ == "__main__":
    windows.use_real_pixels()
    PARTS = ["full", "views", "asked", "quiet", "once", "load"]
    chosen = [each for each in sys.argv[1:] if each not in (*PARTS, "score")]
    if not chosen:
        raise SystemExit(__doc__)
    parts = [each for each in (*PARTS, "score") if each in sys.argv] or PARTS
    if "full" in parts:
        parts.remove("full")
        for link in chosen:
            main(["full"], [link])
    if parts:
        main(parts, chosen)
