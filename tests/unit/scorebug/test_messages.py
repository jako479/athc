"""What the scorebug says, and whom it tells."""

from collections.abc import Iterator
from threading import Barrier, Thread

import pytest

from athc.log import log_path
from athc.scorebug import messages
from athc.scorebug.messages import about_window
from tests.conftest import hear_log


class Heard:
    """In place of athc's console and its run log: what came, by its kind."""

    def __init__(self) -> None:
        self.progress: list[str] = []
        self.warn: list[str] = []
        self.warn_traced: list[str] = []
        self.fail: list[str] = []
        # What went straight to the run log: the level, and then the text.
        self.log: list[str] = []

    def connect(self, *, traced: bool = True) -> None:
        messages.connect(
            progress=self.progress.append,
            warn=self.warn.append,
            warn_traced=self.warn_traced.append if traced else None,
            fail=self.fail.append,
        )


@pytest.fixture
def heard() -> Iterator[Heard]:
    heard = Heard()
    heard.connect()
    with hear_log(lambda level, text: heard.log.append(f"{level} {text}")):
        yield heard
    messages.disconnect()


def say_everything() -> None:
    messages.progress("Score: Denver 7, Minnesota 0")
    messages.warn("Failed to register shortcut Ctrl+Alt+S: It is already in use.")
    messages.fail("Something does not work.")
    try:
        raise OSError("no title")
    except OSError as error:
        messages.warn_unexpected(error, "Retrying in 1 second.")


def test_says_nothing_before_it_is_connected():
    # Nothing raises either.
    say_everything()


def test_says_nothing_after_it_is_disconnected():
    heard = Heard()
    heard.connect()
    messages.disconnect()
    # A watcher's thread may still say something after the end: it is dropped.
    say_everything()
    assert (heard.progress, heard.warn, heard.warn_traced, heard.fail) == (
        [],
        [],
        [],
        [],
    )


def test_each_kind_reaches_its_own_listener(heard):
    say_everything()
    assert heard.progress == ["Score: Denver 7, Minnesota 0"]
    assert heard.warn == [
        "Failed to register shortcut Ctrl+Alt+S: It is already in use."
    ]
    assert heard.fail == ["Something does not work."]
    assert heard.warn_traced == [
        f"Unexpected OSError: no title. See {log_path()} for details. "
        "Retrying in 1 second."
    ]


def test_a_kind_that_nobody_listens_to_is_dropped():
    said: list[str] = []
    messages.connect(progress=said.append)
    try:
        say_everything()
    finally:
        messages.disconnect()
    assert said == ["Score: Denver 7, Minnesota 0"]


def test_a_log_line_reaches_the_log_and_no_listener(heard):
    with about_window("1, process 7"):
        messages.log("Watching: 100% \u2605 Jets")
        messages.log_warning("No events.")
    assert heard.log == [
        "INFO [1, process 7] Watching: 100% \u2605 Jets",
        "WARNING [1, process 7] No events.",
    ]
    assert heard.progress == heard.warn == heard.warn_traced == heard.fail == []


def test_a_listener_that_cannot_write_stops_nobody():
    # As when the console is gone: its lines come from the threads that capture, from
    # Windows' callbacks and from the key that ends the scorebug.
    def gone(_: str) -> None:
        raise OSError(22, "Invalid argument")

    messages.connect(progress=gone, warn=gone, warn_traced=gone, fail=gone)
    try:
        say_everything()
    finally:
        messages.disconnect()


def test_a_line_says_which_window_it_is_about(heard):
    with about_window("1, process 7"):
        say_everything()
        with about_window("2, process 9"):
            messages.progress("Closed.")
        messages.progress("Shown again.")
    messages.progress("Its terminal was closed.")
    assert heard.progress == [
        "[1, process 7] Score: Denver 7, Minnesota 0",
        "[2, process 9] Closed.",
        "[1, process 7] Shown again.",
        "Its terminal was closed.",
    ]
    assert heard.warn == [
        "[1, process 7] Failed to register shortcut Ctrl+Alt+S: It is already in use."
    ]
    assert heard.fail == ["[1, process 7] Something does not work."]
    assert heard.warn_traced == [
        f"[1, process 7] Unexpected OSError: no title. See {log_path()} for details. "
        "Retrying in 1 second."
    ]


def test_every_line_of_a_text_says_which_window_it_is_about(heard):
    with about_window("1, process 7"):
        messages.warn("a.toml: One.\na.toml: Two.")
    assert heard.warn == ["[1, process 7] a.toml: One.\n[1, process 7] a.toml: Two."]


def test_the_tag_is_gone_after_an_error(heard):
    with pytest.raises(OSError), about_window("1, process 7"):
        raise OSError
    messages.progress("Closed.")
    assert heard.progress == ["Closed."]


def test_every_thread_has_its_own_tag(heard):
    both_are_inside = Barrier(2, timeout=10)

    def say(number: int) -> None:
        with about_window(f"{number}, process 5"):
            both_are_inside.wait()
            messages.progress(f"from {number}")

    threads = [Thread(target=say, args=(number,)) for number in (1, 2)]
    for each in threads:
        each.start()
    for each in threads:
        each.join()
    assert sorted(heard.progress) == ["[1, process 5] from 1", "[2, process 5] from 2"]


def test_says_the_same_trouble_only_now_and_then(heard, monkeypatch):
    now = 100.0
    monkeypatch.setattr(messages.time, "monotonic", lambda: now)
    # At the limit it is said again, and right before it not yet.
    for now in (100.0, 100.0 + messages.RARELY - 0.01, 100.0 + messages.RARELY):
        messages.log_rarely("clock", f"at {now}")
    messages.log_rarely("something else", "other")
    assert heard.log == [
        "INFO at 100.0",
        f"INFO at {100.0 + messages.RARELY}",
        "INFO other",
    ]


def test_the_same_trouble_is_said_for_each_window(heard, monkeypatch):
    monkeypatch.setattr(messages.time, "monotonic", lambda: 100.0)
    for tag in ("1, process 5", "1, process 5", "2, process 5"):
        with about_window(tag):
            messages.log_rarely("clock", "x")
    assert heard.log == ["INFO [1, process 5] x", "INFO [2, process 5] x"]


def test_a_new_start_says_the_same_trouble_again(heard, monkeypatch):
    monkeypatch.setattr(messages.time, "monotonic", lambda: 100.0)
    for _ in range(2):
        heard.connect()
        messages.log_rarely("clock", "x")
        messages.disconnect()
    assert heard.log == ["INFO x", "INFO x"]


def test_an_unexpected_error_goes_to_whoever_keeps_its_traceback(heard):
    try:
        # As OpenCV has them.
        raise RuntimeError("resize.cpp:3587:\n  no size.\n")
    except RuntimeError as error:
        messages.warn_unexpected(error, "Continuing with the next picture.")
    assert heard.warn == []
    assert heard.warn_traced == [
        f"Unexpected RuntimeError: resize.cpp:3587: no size. See {log_path()} for "
        "details. Continuing with the next picture."
    ]


def test_an_unexpected_error_is_a_plain_warning_where_nobody_keeps_tracebacks():
    heard = Heard()
    heard.connect(traced=False)
    try:
        try:
            raise OSError("no place")
        except OSError as error:
            messages.warn_unexpected(error)
    finally:
        messages.disconnect()
    assert heard.warn == [
        f"Unexpected OSError: no place. See {log_path()} for details."
    ]


def test_an_unexpected_error_without_a_text_has_only_its_kind(heard):
    try:
        raise OSError
    except OSError as error:
        messages.warn_unexpected(error, "Retrying in 1 second.")
    assert heard.warn_traced == [
        f"Unexpected OSError. See {log_path()} for details. Retrying in 1 second."
    ]


def test_a_failure_has_the_errors_text_as_its_reason(heard):
    try:
        # As Windows has them.
        raise OSError("The handle\nis invalid.")
    except OSError as error:
        messages.warn_failed(
            "Failed to retrieve screenshot", error, "Restart athc scorebug."
        )
    assert heard.warn == []
    assert heard.warn_traced == [
        "Failed to retrieve screenshot: The handle is invalid. Restart athc scorebug."
    ]


def test_a_failure_without_a_text_has_no_reason(heard):
    try:
        raise OSError
    except OSError as error:
        messages.warn_failed(
            "Failed to retrieve screenshot", error, "Restart athc scorebug."
        )
    assert heard.warn_traced == [
        "Failed to retrieve screenshot. Restart athc scorebug."
    ]
