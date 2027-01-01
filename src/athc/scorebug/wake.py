"""Bring the news of other threads to the main one, and the steps of what moves.

Tk only works on the main thread. What others find out, such as Windows' events and the
frames, wakes it here. They never wait for it, as they have to go on.
"""

import contextlib
import threading
import time
import tkinter as tk
from collections.abc import Callable, Iterator

# Tk's own names for what the two threads here send it.
NEWS, STEP = "<<ScorebugNews>>", "<<ScorebugStep>>"
# The most seconds to wait for both threads at the end. One that waits for a main loop
# that is over never ends by itself, but it does not keep the program either.
ENDS_WITHIN = 0.5


@contextlib.contextmanager
def _until_tk_ends() -> Iterator[None]:
    """End quietly when Tk does: its main loop is over, or its window is gone."""
    with contextlib.suppress(RuntimeError, tk.TclError):
        yield


class Wakeups:
    """Calls `on_news` and `on_step` on the main thread, from inside its main loop."""

    def __init__(
        self,
        root: tk.Misc,
        on_news: Callable[[], None],
        on_step: Callable[[], None],
    ) -> None:
        self._root = root
        self._on_news, self._on_step = on_news, on_step
        self._news = threading.Event()
        # Steps each second, 0 while none are wanted, and told when they are.
        self._rate = 0
        self._moves = threading.Event()
        self._step_done = threading.Event()
        self._is_stopped = False
        self.threads = (
            threading.Thread(target=self._pass_news_on, daemon=True),
            threading.Thread(target=self._pace_steps, daemon=True),
        )

    def start(self) -> None:
        """Bring the news from now on, those from before first."""
        # A hidden window is only made when it is asked for, and until then Tk drops
        # what it is sent.
        self._root.winfo_id()
        self._root.bind(NEWS, lambda _: self._on_news())
        self._root.bind(STEP, lambda _: self._take_step())
        # From inside the main loop: before it runs, Tk refuses other threads.
        self._root.after(0, self._start_threads)

    def _start_threads(self) -> None:
        for thread in self.threads:
            thread.start()

    def stop(self) -> None:
        """Bring nothing any more."""
        self._is_stopped = True
        self._rate = 0
        for each in (self._news, self._moves, self._step_done):
            each.set()
        end = time.monotonic() + ENDS_WITHIN
        for thread in self.threads:
            if thread.is_alive():
                thread.join(max(end - time.monotonic(), 0))

    def wake(self) -> None:
        """Have `on_news` called soon, once for all the news until then.

        Any thread may call it, also with a lock held: it never waits.
        """
        self._news.set()

    def run_steps(self, rate: int) -> None:
        """Have `on_step` called this often each second, until `stop_steps`."""
        self._rate = rate
        self._moves.set()

    def stop_steps(self) -> None:
        """Have no more steps."""
        self._rate = 0
        self._moves.clear()

    def _take_step(self) -> None:
        try:
            # One can still be on its way after they were stopped.
            if self._rate:
                self._on_step()
        finally:
            self._step_done.set()

    def _pass_news_on(self) -> None:
        with _until_tk_ends():
            while True:
                self._news.wait()
                if self._is_stopped:
                    return
                # Before it is told, so that whatever comes meanwhile is told again.
                self._news.clear()
                # It waits until the main thread takes it.
                self._root.event_generate(NEWS, when="tail")

    def _pace_steps(self) -> None:
        with _until_tk_ends():
            due = 0.0
            while True:
                self._moves.wait()
                if self._is_stopped:
                    return
                rate, now = self._rate, time.monotonic()
                if not rate:
                    continue  # stopped this very moment
                # After a step that took longer, or a rest, the next one is not made up
                # for, but follows at once.
                due = max(due + 1 / rate, now)
                # Tk's own timers and a wait for an event only go in steps of about 15
                # milliseconds on Windows.
                time.sleep(due - now)
                if self._is_stopped:
                    return
                self._step_done.clear()
                self._root.event_generate(STEP, when="tail")
                # So they never pile up.
                self._step_done.wait()
