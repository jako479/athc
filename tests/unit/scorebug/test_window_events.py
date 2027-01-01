"""Following the watched windows by what Windows reports about them."""

import subprocess
import sys
import threading
import time
import tkinter as tk
from types import SimpleNamespace

import pytest

from athc.scorebug import window_events, windows
from athc.scorebug.window_events import (
    EVENT_OBJECT_DESTROY,
    EVENT_OBJECT_LOCATIONCHANGE,
    EVENT_OBJECT_NAMECHANGE,
    EVENT_SYSTEM_MINIMIZEEND,
    EVENT_SYSTEM_MINIMIZESTART,
    WindowEvents,
)
from athc.scorebug.windows import Rect

GAME, VIDEO, OURS, ALSO_OURS = 11, 12, 21, 22
PLACE = Rect(100, 50, 646, 509)


@pytest.fixture
def desk(monkeypatch):
    """Where Windows says each window is, None for a minimized one, and every move of
    one of ours."""
    desk = SimpleNamespace(places={GAME: PLACE}, moved=[], asked=[], moved_by=[])

    def get_rect(handle):
        desk.asked.append(handle)
        return desk.places.get(handle)

    def move(*call):
        # The thread that asked Windows for it; first, so that it is there with the move.
        desk.moved_by.append(threading.get_ident())
        desk.moved.append(call)

    monkeypatch.setattr(windows, "get_rect", get_rect)
    monkeypatch.setattr(windows, "move", move)
    return desk


@pytest.fixture
def events(desk) -> WindowEvents:
    """What follows the windows, without its thread: the tests report in its place."""
    events = WindowEvents()
    events.follow(GAME)
    return events


def report(events, handle, event=EVENT_OBJECT_LOCATIONCHANGE, thing=0, child=0):
    """Call it as Windows does when something happens to a window."""
    events._procedure(0, event, handle, thing, child, 0, 0)


def test_listens_for_what_can_change_a_windows_place_or_its_title():
    # From a window that is destroyed to one that moved or has a new title, and
    # minimizing.
    assert (EVENT_OBJECT_DESTROY, EVENT_OBJECT_LOCATIONCHANGE) == (0x8001, 0x800B)
    assert EVENT_OBJECT_NAMECHANGE == 0x800C
    assert (EVENT_SYSTEM_MINIMIZESTART, EVENT_SYSTEM_MINIMIZEEND) == (0x16, 0x17)
    assert window_events.EVENTS == ((0x8001, 0x800C), (0x16, 0x17))


def test_a_followed_window_has_its_place_at_once(desk, events):
    assert events.find_rect(GAME) == PLACE
    # One that is not followed has none.
    desk.places[VIDEO] = Rect(0, 0, 800, 600)
    assert events.find_rect(VIDEO) is None


def test_a_move_is_known_at_once_and_ours_moves_with_it(desk, events):
    events.attach(GAME, OURS, -3, 22)
    # At once, to where it belongs.
    assert desk.moved == [(OURS, 97, 72)]
    desk.places[GAME] = Rect(140, 80, 646, 509)
    assert events.find_rect(GAME) == PLACE
    report(events, GAME)
    assert events.find_rect(GAME) == Rect(140, 80, 646, 509)
    assert desk.moved[-1] == (OURS, 137, 102)
    assert len(desk.moved) == 2


def test_nothing_moves_without_something_attached(desk, events):
    desk.places[GAME] = Rect(140, 80, 646, 509)
    report(events, GAME)
    assert events.find_rect(GAME) == Rect(140, 80, 646, 509)
    assert desk.moved == []


@pytest.mark.parametrize(
    ("thing", "child"),
    [(-9, 0), (-4, 0), (1, 0), (0, 1)],
    ids=["mouse pointer", "drawing area", "another object", "child"],
)
def test_an_event_of_a_child_or_of_the_mouse_pointer_does_not_count(
    desk, events, thing, child
):
    events.attach(GAME, OURS, 0, 0)
    desk.places[GAME] = Rect(140, 80, 646, 509)
    desk.asked.clear()
    report(events, GAME, thing=thing, child=child)
    assert desk.asked == []
    assert events.find_rect(GAME) == PLACE
    assert len(desk.moved) == 1


def test_an_event_of_another_window_does_not_count(desk, events):
    events.attach(GAME, OURS, 0, 0)
    desk.places[GAME] = Rect(140, 80, 646, 509)
    desk.places[VIDEO] = Rect(0, 0, 800, 600)
    desk.asked.clear()
    report(events, VIDEO)
    # Nor does one without any window.
    report(events, None)
    assert desk.asked == []
    assert events.find_rect(GAME) == PLACE
    assert events.find_rect(VIDEO) is None
    assert len(desk.moved) == 1


def test_a_minimized_window_has_no_place_and_ours_stays(desk, events):
    events.attach(GAME, OURS, -3, 22)
    desk.places[GAME] = None
    report(events, GAME, EVENT_SYSTEM_MINIMIZESTART)
    assert events.find_rect(GAME) is None
    assert desk.moved == [(OURS, 97, 72)]
    # Restored at another place, ours is moved to where it belongs there.
    desk.places[GAME] = Rect(300, 200, 646, 509)
    report(events, GAME, EVENT_SYSTEM_MINIMIZEEND)
    assert events.find_rect(GAME) == Rect(300, 200, 646, 509)
    assert desk.moved == [(OURS, 97, 72), (OURS, 297, 222)]


def test_two_windows_each_move_their_own(desk, events):
    desk.places[VIDEO] = Rect(900, 0, 800, 600)
    events.follow(VIDEO)
    events.attach(GAME, OURS, -3, 22)
    events.attach(VIDEO, ALSO_OURS, 10, 90)
    assert desk.moved == [(OURS, 97, 72), (ALSO_OURS, 910, 90)]
    desk.places[VIDEO] = Rect(950, 40, 800, 600)
    report(events, VIDEO)
    assert desk.moved[2:] == [(ALSO_OURS, 960, 130)]
    assert events.find_rect(GAME) == PLACE
    desk.places[GAME] = Rect(0, 0, 646, 509)
    report(events, GAME)
    assert desk.moved[3:] == [(OURS, -3, 22)]
    assert events.find_rect(VIDEO) == Rect(950, 40, 800, 600)


def test_a_window_that_is_gone_is_no_error(desk, events):
    events.attach(GAME, OURS, -3, 22)
    del desk.places[GAME]
    # An event about it is still on its way.
    report(events, GAME, EVENT_OBJECT_DESTROY)
    assert events.find_rect(GAME) is None
    assert len(desk.moved) == 1
    events.forget(GAME)
    desk.places[GAME] = PLACE
    desk.asked.clear()
    report(events, GAME)
    assert desk.asked == []
    assert events.find_rect(GAME) is None
    assert len(desk.moved) == 1
    # Forgetting it twice, or one that never was followed, is none either.
    events.forget(GAME)
    events.forget(VIDEO)
    events.attach(VIDEO, ALSO_OURS, 0, 0)
    assert len(desk.moved) == 1


def test_a_look_finds_what_came_without_an_event(desk, events):
    desk.places[VIDEO] = Rect(900, 0, 800, 600)
    events.follow(VIDEO)
    events.attach(GAME, OURS, -3, 22)
    # As the game's change to full screen.
    desk.places[GAME] = Rect(0, 0, 1920, 1080)
    desk.places[VIDEO] = None
    assert events.find_rect(GAME) == PLACE
    events.look()
    assert events.find_rect(GAME) == Rect(0, 0, 1920, 1080)
    assert events.find_rect(VIDEO) is None
    assert desk.moved[-1] == (OURS, -3, 22)


def test_a_new_place_against_the_window_moves_ours_at_once(desk, events):
    events.attach(GAME, OURS, -3, 22)
    events.attach(GAME, OURS, -8, 22)
    assert desk.moved == [(OURS, 97, 72), (OURS, 92, 72)]


def news_of(source) -> list[bool]:
    """Return what grows by one each time that it tells of news."""
    news = []
    source.on_news = lambda: news.append(True)
    return news


def test_a_new_title_is_news(desk, events):
    desk.places[VIDEO] = Rect(900, 0, 800, 600)
    events.follow(VIDEO)
    news = news_of(events)
    desk.asked.clear()
    assert events.take_renamed() == set()
    report(events, VIDEO, EVENT_OBJECT_NAMECHANGE)
    assert len(news) == 1
    report(events, GAME, EVENT_OBJECT_NAMECHANGE)
    report(events, VIDEO, EVENT_OBJECT_NAMECHANGE)
    assert len(news) == 3
    # It does not tell where the window is.
    assert desk.asked == []
    assert events.take_renamed() == {GAME, VIDEO}
    assert events.take_renamed() == set()


@pytest.mark.parametrize(
    ("handle", "thing", "child"),
    [(GAME, -4, 0), (GAME, 1, 0), (GAME, 0, 1), (VIDEO, 0, 0), (None, 0, 0)],
    ids=["drawing area", "another object", "child", "not followed", "no window"],
)
def test_a_new_name_of_anything_else_is_no_news(desk, events, handle, thing, child):
    news = news_of(events)
    report(events, handle, EVENT_OBJECT_NAMECHANGE, thing=thing, child=child)
    assert news == []
    assert events.take_renamed() == set()


def test_a_window_that_is_forgotten_has_no_new_title(desk, events):
    report(events, GAME, EVENT_OBJECT_NAMECHANGE)
    events.forget(GAME)
    assert events.take_renamed() == set()


def test_another_place_is_news_and_the_same_one_is_none(desk, events):
    news = news_of(events)
    report(events, GAME)
    assert news == []
    desk.places[GAME] = Rect(140, 80, 646, 509)
    report(events, GAME)
    assert len(news) == 1
    report(events, GAME)
    assert len(news) == 1
    # Minimized, and back.
    desk.places[GAME] = None
    report(events, GAME, EVENT_SYSTEM_MINIMIZESTART)
    report(events, GAME)
    assert len(news) == 2
    desk.places[GAME] = PLACE
    report(events, GAME, EVENT_SYSTEM_MINIMIZEEND)
    assert len(news) == 3


def test_a_place_found_while_ours_is_attached_is_news_too(desk, events):
    # Its own event then finds nothing new any more.
    news = news_of(events)
    desk.places[GAME] = Rect(0, 0, 1920, 1080)
    events.attach(GAME, OURS, 0, 0)
    report(events, GAME)
    assert len(news) == 1


def test_news_is_told_without_the_lock(desk, events):
    asked = []
    events.on_news = lambda: asked.append(events._lock.locked())
    desk.places[GAME] = None
    report(events, GAME)
    report(events, GAME, EVENT_OBJECT_NAMECHANGE)
    assert asked == [False, False]


def test_starts_and_stops_its_thread(desk):
    events = WindowEvents()
    events.start()
    try:
        assert events.thread.is_alive()
        events.follow(GAME)
        assert events.find_rect(GAME) == PLACE
    finally:
        events.stop()
    assert not events.thread.is_alive()


def test_once_it_runs_only_its_own_thread_moves_our_window(desk):
    """Windows moves at once what the window's own thread asks for, and later what
    another thread asked for before. So all of it is asked by one thread, in order: the
    last move is then the one with the newest place."""
    events, here = WindowEvents(), threading.get_ident()
    events.start()
    try:
        events.follow(GAME)
        events.attach(GAME, OURS, -3, 22)
        assert wait_for(lambda: desk.moved == [(OURS, 97, 72)])
        desk.places[GAME] = Rect(140, 80, 646, 509)
        events.look()
        # The place itself is known at once.
        assert events.find_rect(GAME) == Rect(140, 80, 646, 509)
        assert wait_for(lambda: desk.moved[1:] == [(OURS, 137, 102)])
        report(events, GAME)
        events.attach(GAME, OURS, -8, 22)
        assert wait_for(lambda: desk.moved[-1] == (OURS, 132, 102))
        by_others = [each for each in desk.moved_by[:-1] if each != events.thread.ident]
        # Only the test's own report came from here, in place of Windows.
        assert by_others == [here]
    finally:
        events.stop()
    # Without its thread it moves by itself, as before it was started.
    desk.moved_by.clear()
    events.attach(GAME, OURS, 0, 0)
    assert desk.moved_by == [here]


def test_events_that_windows_does_not_send_are_logged(desk, monkeypatch, said):
    monkeypatch.setattr(windows.user32, "SetWinEventHook", lambda *_: None)
    events = WindowEvents()
    events._listen_to(4321)
    # Once for the process, not for each kind of event.
    assert said.of("WARNING") == [
        "Failed to listen for window changes of process 4321."
    ]
    assert said.shown == []


OTHER_PROGRAM = """
import tkinter as tk
from athc.scorebug import windows
root = tk.Tk()
root.overrideredirect(True)
root.geometry("200x100+300+300")
root.update()
print(windows.user32.GetAncestor(root.winfo_id(), windows.GA_ROOT), flush=True)
root.after(30000, root.destroy)
root.mainloop()
"""


def wait_for(is_so, seconds: float = 1.0) -> bool:
    """Wait until something is so, but no longer than this."""
    end = time.monotonic() + seconds
    while not is_so() and time.monotonic() < end:
        time.sleep(0.01)
    return is_so()


def test_a_real_window_reports_its_moves(sheet):
    ours = tk.Toplevel(sheet.root)
    ours.overrideredirect(True)
    ours.geometry("40x30+10+10")
    ours.update()
    our_handle = windows.user32.GetAncestor(ours.winfo_id(), windows.GA_ROOT)
    command = [sys.executable, "-c", OTHER_PROGRAM]
    events = WindowEvents()
    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as other:
        try:
            assert other.stdout is not None
            theirs = int(other.stdout.readline())
            events.start()
            events.follow(theirs)
            assert events.find_rect(theirs) == Rect(300, 300, 200, 100)
            events.attach(theirs, our_handle, 20, 110)

            def is_there() -> bool:
                ours.update()
                return windows.get_rect(our_handle) == Rect(320, 410, 40, 30)

            assert wait_for(is_there)
            # Moved by another program, as the user drags it. Nothing here asks again.
            windows.user32.SetWindowPos(theirs, None, 420, 350, 0, 0, 0x1 | 0x4 | 0x10)
            assert wait_for(
                lambda: events.find_rect(theirs) == Rect(420, 350, 200, 100)
            )

            def is_along() -> bool:
                ours.update()
                return windows.get_rect(our_handle) == Rect(440, 460, 40, 30)

            assert wait_for(is_along)
            # Closed, it has no place any more: at the next look at the latest, as
            # the last event about it can come while it is still there.
            other.kill()
            assert wait_for(lambda: not windows.is_open(theirs), 3)
            events.look()
            assert events.find_rect(theirs) is None
        finally:
            other.kill()
            events.stop()
            ours.destroy()


def test_a_real_window_reports_its_new_title():
    renamed = OTHER_PROGRAM.replace(
        "root.after(30000",
        "import sys; sys.stdin.readline()\nroot.title('Another video')\nroot.after(30000",
    )
    command = [sys.executable, "-c", renamed]
    events, pipe = WindowEvents(), subprocess.PIPE
    news = news_of(events)
    with subprocess.Popen(command, stdin=pipe, stdout=pipe, text=True) as other:
        try:
            assert other.stdout is not None
            assert other.stdin is not None
            theirs = int(other.stdout.readline())
            events.start()
            events.follow(theirs)
            # It listens to that program from its next message on.
            time.sleep(0.2)
            events.take_renamed()
            other.stdin.write("go on\n")
            other.stdin.flush()
            renamed_windows = set()
            assert wait_for(
                lambda: (
                    renamed_windows.update(events.take_renamed())
                    or renamed_windows == {theirs}
                ),
                3,
            )
            assert windows.get_title(theirs) == "Another video"
            assert news
        finally:
            other.kill()
            events.stop()
