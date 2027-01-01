"""Where the watched windows are, by what Windows reports about them.

Windows tells of every window that moves, changes its size, is minimized, restored or
closed, or has a new title, the moment it happens. So nothing has to ask for a window's
place or its title again and again, and what goes with a window moves with it at once.
"""

import ctypes
import threading
from collections.abc import Callable
from ctypes import wintypes

from athc.scorebug import messages, windows
from athc.scorebug.windows import (
    WIN_EVENT_PROC,
    WINEVENT_OUTOFCONTEXT,
    WM_QUIT,
    Rect,
    kernel32,
    user32,
)

# What can change a window's place or its title, as two ranges of events: from a window
# that is destroyed, shown or hidden to one that moved, has another size or has another
# name, and a window that is minimized or restored.
EVENT_OBJECT_DESTROY, EVENT_OBJECT_LOCATIONCHANGE = 0x8001, 0x800B
EVENT_OBJECT_NAMECHANGE = 0x800C
EVENT_SYSTEM_MINIMIZESTART, EVENT_SYSTEM_MINIMIZEEND = 0x16, 0x17
EVENTS = (
    (EVENT_OBJECT_DESTROY, EVENT_OBJECT_NAMECHANGE),
    (EVENT_SYSTEM_MINIMIZESTART, EVENT_SYSTEM_MINIMIZEEND),
)
# What an event is about: the window itself, and not its mouse pointer, its drawing area
# or anything in it.
THE_WINDOW, ITSELF = 0, 0
# Our own messages: for the events of one more process, and to look at one window.
WM_LISTEN_TO = 0x8000
WM_LOOK_AT = 0x8001
NO_EVENTS = "Failed to listen for window changes of process %s."


class WindowEvents:
    """Knows where the watched windows are and which have a new title, by what Windows
    reports, on its own thread."""

    def __init__(self) -> None:
        # Called after a window has another place or a new title, on any thread.
        self.on_news: Callable[[], None] = lambda: None
        # Where each followed window was last seen, None while it is minimized or gone;
        # and our window that goes with it, with how far that is from its corner.
        self._places: dict[int, Rect | None] = {}
        self._attached: dict[int, tuple[int, int, int]] = {}
        # The windows with a new title since somebody asked last.
        self._renamed: set[int] = set()
        # Held for all of them, and while a window is asked about and ours is moved: so
        # no older answer is kept, or moved to, after a newer one.
        self._lock = threading.Lock()
        # The processes whose events come, or will once the thread runs.
        self._heard: set[int] = set()
        self._ready = threading.Event()
        # Of the thread that listens, and 0 while it does not run.
        self._thread_id = 0
        # Windows calls it, so it has to stay.
        self._procedure = WIN_EVENT_PROC(self._pass_on)
        self.thread = threading.Thread(target=self._listen, daemon=True)

    def start(self) -> None:
        """Start to listen."""
        self.thread.start()
        self._ready.wait()

    def stop(self) -> None:
        """Stop listening."""
        user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
        self.thread.join(1)
        self._thread_id = 0

    def follow(self, handle: int) -> None:
        """Know where this window is from now on."""
        with self._lock:
            self._places.setdefault(handle, None)
        # Nothing of ours goes with it yet, so there is nothing to move.
        self._ask(handle)
        process = windows.get_process(handle)
        if process and process not in self._heard:
            self._heard.add(process)
            # Before the thread runs there is nobody to tell: it starts with them all.
            if self._thread_id:
                user32.PostThreadMessageW(self._thread_id, WM_LISTEN_TO, process, 0)

    def forget(self, handle: int) -> None:
        """Follow this window no more."""
        with self._lock:
            self._places.pop(handle, None)
            self._attached.pop(handle, None)
            self._renamed.discard(handle)

    def take_renamed(self) -> set[int]:
        """Return the followed windows that have a new title since the last call."""
        with self._lock:
            renamed, self._renamed = self._renamed, set()
        return renamed

    def attach(self, handle: int, ours: int, left: int, top: int) -> None:
        """Keep our window this far from the watched one's corner, and move it at once
        whenever that one moves."""
        with self._lock:
            if handle in self._places:
                self._attached[handle] = ours, left, top
        self._look_at(handle)

    def find_rect(self, handle: int) -> Rect | None:
        """Where the watched window was last seen; None while it is minimized or
        gone."""
        with self._lock:
            return self._places.get(handle)

    def look(self) -> None:
        """Ask Windows about every followed window again, for what came without an
        event."""
        with self._lock:
            followed = list(self._places)
        for handle in followed:
            self._look_at(handle)

    def on_event(self, event: int, handle: int, thing: int, child: int) -> None:
        """Take note that something happened to a window, if it is about a followed
        window itself. Windows calls it on the thread that listens."""
        if thing != THE_WINDOW or child != ITSELF:
            return
        if event != EVENT_OBJECT_NAMECHANGE:
            self._see(handle)
            return
        with self._lock:
            is_followed = handle in self._places
            if is_followed:
                self._renamed.add(handle)
        if is_followed:
            self.on_news()

    def _look_at(self, handle: int) -> None:
        """Ask where a followed window is, and have ours moved with it.

        Windows moves our window at once when the thread that made it asks, and a moment
        later when another thread does. Two threads that both ask could so leave it at
        the older of two places. So while the thread that listens runs, it alone asks
        for every move, and Windows makes them in that order.
        """
        is_told = self._thread_id and user32.PostThreadMessageW(
            self._thread_id, WM_LOOK_AT, handle, 0
        )
        if is_told:
            # The place itself is known at once all the same. If it is another one, its
            # own event finds nothing new any more.
            if self._ask(handle):
                self.on_news()
        else:
            self._see(handle)

    def _ask(self, handle: int) -> bool:
        """Ask where a followed window is, and keep the answer; return whether that is
        another place."""
        with self._lock:
            if handle not in self._places:
                return False
            before, rect = self._places[handle], windows.get_rect(handle)
            self._places[handle] = rect
            return rect != before

    def _see(self, handle: int) -> None:
        """Ask where a followed window is, keep the answer, and move ours with it.

        Nothing else moves our window.
        """
        with self._lock:
            if handle not in self._places:
                return
            before, rect = self._places[handle], windows.get_rect(handle)
            self._places[handle] = rect
            attached = self._attached.get(handle)
            if rect is not None and attached is not None:
                ours, left, top = attached
                windows.move(ours, rect.left + left, rect.top + top)
        if rect != before:
            self.on_news()

    def _pass_on(
        self,
        _hook: int,
        event: int,
        handle: int | None,
        thing: int,
        child: int,
        _thread: int,
        _time: int,
    ) -> None:
        if handle:
            self.on_event(event, handle, thing, child)

    def _listen(self) -> None:
        """Let Windows call us, which it does while this thread waits for a message."""
        self._thread_id = kernel32.GetCurrentThreadId()
        message = wintypes.MSG()
        # A thread can only be sent a message after it asked for one.
        user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)
        for process in list(self._heard):
            self._listen_to(process)
        self._ready.set()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == WM_LISTEN_TO:
                self._listen_to(message.wParam)
            elif message.message == WM_LOOK_AT:
                self._see(message.wParam)

    def _listen_to(self, process: int) -> None:
        """Have Windows report what happens in one more process."""
        # Windows drops all of them by itself when this thread ends.
        hooks = [
            user32.SetWinEventHook(
                first, last, None, self._procedure, process, 0, WINEVENT_OUTOFCONTEXT
            )
            for first, last in EVENTS
        ]
        if not all(hooks):
            # No error: the look every half second still finds its windows.
            messages.log_warning(NO_EVENTS % process)
