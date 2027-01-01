"""Bringing news and steps to the main thread from others."""

import contextlib
import gc
import threading
import time
import tkinter as tk
from collections.abc import Callable
from functools import partial

import pytest

from athc.scorebug.app import open_root
from athc.scorebug.wake import Wakeups
from tests.unit.scorebug.conftest import start_window


@pytest.fixture
def root():
    """A hidden Tk window, as the scorebug starts it."""
    root = start_window(open_root)
    yield root
    with contextlib.suppress(tk.TclError):  # a test may have closed it
        root.destroy()
    # What a test leaves holds the window in a circle. Were it freed later, on a thread
    # of the next test, Tcl would end the program.
    gc.collect()


class Heard:
    """What came to the main thread: the thread of each news, and when each step came."""

    def __init__(self, root, step_takes: float = 0.0) -> None:
        self.root = root
        self.news: list[int] = []
        self.steps: list[float] = []
        self._step_takes = step_takes
        self.wakeups = Wakeups(root, self._on_news, self._on_step)

    def _on_news(self) -> None:
        self.news.append(threading.get_ident())

    def _on_step(self) -> None:
        self.steps.append(time.monotonic())
        time.sleep(self._step_takes)

    def run(self, seconds: float, *plan: tuple[float, Callable[[], object]]) -> None:
        """Run the main loop this long, and do each thing of the plan at its time."""
        self.wakeups.start()
        for at, do in plan:
            self.root.after(round(at * 1000), do)
        self.root.after(round(seconds * 1000), self.root.quit)
        try:
            self.root.mainloop()
        finally:
            self.wakeups.stop()


def on_another_thread(do: Callable[[], object]) -> threading.Thread:
    thread = threading.Thread(target=do)
    thread.start()
    return thread


# A busy PC makes steps late, but never too many. So the most of a few tries counts.
TRIES = 5


def test_news_arrives_on_the_main_thread(root):
    heard = Heard(root)
    heard.run(0.3, (0.1, lambda: on_another_thread(heard.wakeups.wake)))
    assert heard.news == [threading.get_ident()]


def test_news_from_before_the_main_loop_is_kept(root):
    heard = Heard(root)
    heard.wakeups.wake()
    heard.run(0.2)
    assert len(heard.news) == 1


def test_many_wakes_at_once_are_one(root):
    heard = Heard(root)

    def wake_often():
        for _ in range(100):
            heard.wakeups.wake()

    def be_busy():
        thread = on_another_thread(wake_often)
        time.sleep(0.05)
        thread.join()

    heard.run(0.3, (0.1, be_busy))
    assert len(heard.news) in (1, 2)


def test_wake_never_waits(root):
    heard, took = Heard(root), []

    def wake():
        for _ in range(3):
            began = time.monotonic()
            heard.wakeups.wake()
            took.append(time.monotonic() - began)
            # So that the last one finds the first one on its way.
            time.sleep(0.05)

    def be_busy():
        on_another_thread(wake)
        time.sleep(0.3)

    heard.run(0.6, (0.1, be_busy))
    assert len(took) == 3
    assert max(took) < 0.05
    assert heard.news


def test_steps_come_at_the_rate_until_they_are_stopped(root):
    most = 0
    for _ in range(TRIES):
        heard, counts = Heard(root), []

        def stop(heard=heard, counts=counts):
            heard.wakeups.stop_steps()
            counts.append(len(heard.steps))

        start = partial(heard.wakeups.run_steps, 100)
        heard.run(0.8, (0.1, start), (0.6, stop))
        assert counts[0] <= 51
        assert len(heard.steps) <= counts[0] + 1
        most = max(most, counts[0])
        if most >= 35:
            break
    assert most >= 35


def test_a_slow_step_does_not_pile_up(root):
    heard, counts = Heard(root, step_takes=0.05), []

    def stop():
        heard.wakeups.stop_steps()
        counts.append(len(heard.steps))

    heard.run(0.9, (0.1, lambda: heard.wakeups.run_steps(100)), (0.5, stop))
    # One follows the other at once.
    assert counts[0] >= 5
    assert len(heard.steps) <= counts[0] + 1


def test_a_slow_step_leaves_room_for_news_and_timers(root):
    heard, late = Heard(root, step_takes=0.02), []
    began = time.monotonic()

    def look():
        late.append(time.monotonic() - began - 0.3)
        heard.wakeups.wake()

    heard.run(0.6, (0.1, lambda: heard.wakeups.run_steps(1000)), (0.3, look))
    # Behind a few steps, and not only after all of them.
    assert late[0] < 0.15
    assert heard.news


def test_running_steps_take_another_rate(root):
    most = 0
    for _ in range(TRIES):
        heard, counts = Heard(root), []

        def change(heard=heard, counts=counts):
            counts.append(len(heard.steps))
            heard.wakeups.run_steps(100)

        def stop(heard=heard, counts=counts):
            heard.wakeups.stop_steps()
            counts.append(len(heard.steps))

        start = partial(heard.wakeups.run_steps, 20)
        heard.run(1.1, (0.1, start), (0.5, change), (1.0, stop))
        assert counts[0] <= 9
        # A second row of them would bring more.
        assert counts[1] - counts[0] <= 52
        most = max(most, counts[1] - counts[0])
        if most >= 35:
            break
    assert most >= 35


def test_steps_come_again_after_a_stop(root):
    heard, counts = Heard(root), []

    def stop():
        heard.wakeups.stop_steps()
        counts.append(len(heard.steps))

    heard.run(
        0.9,
        (0.1, lambda: heard.wakeups.run_steps(100)),
        (0.3, stop),
        (0.5, lambda: heard.wakeups.run_steps(100)),
        (0.7, stop),
    )
    assert counts[1] > counts[0] + 1


def test_news_while_it_closes_is_dropped(root):
    heard = Heard(root)
    heard.wakeups.wake()
    heard.run(0.2, (0.1, lambda: heard.wakeups.run_steps(100)))
    before = len(heard.news)
    heard.wakeups.wake()
    root.destroy()
    heard.wakeups.wake()
    began = time.monotonic()
    heard.wakeups.stop()
    assert time.monotonic() - began < 2
    assert len(heard.news) == before


def test_closes_at_once_with_news_on_its_way(root):
    heard, closing = Heard(root), threading.Event()

    def wake_on():
        while not closing.is_set():
            heard.wakeups.wake()

    def close():
        # Nobody takes this news any more.
        heard.wakeups.wake()
        time.sleep(0.05)
        root.quit()

    thread = on_another_thread(wake_on)
    began = time.monotonic()
    heard.run(5, (0.1, lambda: heard.wakeups.run_steps(100)), (0.2, close))
    assert time.monotonic() - began < 2
    closing.set()
    thread.join()


def test_one_that_never_started_closes_at_once(root):
    heard = Heard(root)
    began = time.monotonic()
    heard.wakeups.stop()
    assert time.monotonic() - began < 0.5
    heard.wakeups.wake()
    assert heard.news == []
