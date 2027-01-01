"""What the scorebug says, by every module and thread of the package.

A line that is only for the log goes straight to the run log. Everything else is handed
to whoever runs the scorebug, and to nobody otherwise: `run` connects the callbacks of
its caller, and the scorebug prints nothing itself. A line about a window starts with
that window's tag.
"""

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from contextvars import ContextVar
from dataclasses import dataclass

from athc.log import log_path, logger

Say = Callable[[str], None]

# Seconds between two lines about the same trouble.
RARELY = 10.0


@dataclass(frozen=True)
class _Listeners:
    """Who hears each kind of line; None for nobody."""

    progress: Say | None = None
    warn: Say | None = None
    warn_traced: Say | None = None
    fail: Say | None = None


# Swapped as a whole, so a thread that speaks at the end finds all of them or none.
_listeners = _Listeners()
# The window that lines are about, for each thread on its own; empty if about none.
_window: ContextVar[str] = ContextVar("window", default="")
# When each trouble was last told, by window.
_told: dict[tuple[str, str], float] = {}


def connect(
    *,
    progress: Say | None = None,
    warn: Say | None = None,
    warn_traced: Say | None = None,
    fail: Say | None = None,
) -> None:
    """Say every line to these from now on.

    `warn_traced` hears a warning about an error while that error is handled, so it
    can keep the traceback. Without it, `warn` hears those too.
    """
    global _listeners
    _told.clear()
    _listeners = _Listeners(progress, warn, warn_traced, fail)


def disconnect() -> None:
    """Say nothing again: a thread that still speaks is not heard."""
    global _listeners
    _listeners = _Listeners()


@contextmanager
def about_window(tag: str) -> Iterator[None]:
    """Put a window's tag on every line that this thread says inside."""
    before = _window.set(tag)
    try:
        yield
    finally:
        _window.reset(before)


def progress(text: str) -> None:
    """Say what happened."""
    _say(_listeners.progress, text)


def log(text: str) -> None:
    """Write what happened to the run log only."""
    logger.info("%s", _tagged(text))


def log_warning(text: str) -> None:
    """Write what is wrong to the run log only."""
    logger.warning("%s", _tagged(text))


def log_rarely(about: str, text: str) -> None:
    """Log something that can happen on every frame, but not every time."""
    now, trouble = time.monotonic(), (_window.get(), about)
    if now - _told.get(trouble, float("-inf")) >= RARELY:
        _told[trouble] = now
        log(text)


def warn(text: str) -> None:
    """Say what is wrong while the scorebug goes on."""
    _say(_listeners.warn, text)


def warn_unexpected(error: Exception, then: str = "") -> None:
    """Warn of a mistake of the scorebug's own, and say what it does then.

    Call it while the error is handled: the run log gets its traceback.
    """
    text = _text_of(error)
    what = f"{type(error).__name__}: {text}" if text else type(error).__name__
    said = f"Unexpected {what}. See {log_path()} for details. {then}".rstrip()
    _say(_listeners.warn_traced or _listeners.warn, said)


def warn_failed(what: str, error: Exception, then: str = "") -> None:
    """Warn of something that failed, with the error's own text as its reason, and
    say what to do then.

    Call it while the error is handled: the run log gets its traceback.
    """
    text = _text_of(error)
    said = f"{what}: {text}. {then}" if text else f"{what}. {then}"
    _say(_listeners.warn_traced or _listeners.warn, said.rstrip())


def _text_of(error: Exception) -> str:
    """Return an error's text on one line, without the period at its end."""
    # Some errors come with line breaks.
    return " ".join(str(error).split()).rstrip(".")


def fail(text: str) -> None:
    """Say what does not work."""
    _say(_listeners.fail, text)


def _say(listener: Say | None, text: str) -> None:
    if listener is None:
        return
    # A console that is gone must not end a capture thread or keep Ctrl+C from
    # stopping the scorebug: the line is lost, and the work goes on.
    with suppress(OSError):
        listener(_tagged(text))


def _tagged(text: str) -> str:
    """Return a text whose every line starts with the window it is about, if any."""
    tag = _window.get()
    if not tag:
        return text
    return "\n".join(f"[{tag}] {line}" for line in text.splitlines())
