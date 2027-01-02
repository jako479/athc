"""Read what takes long beside the pictures, which do not wait for it."""

import threading
from collections.abc import Callable
from queue import SimpleQueue
from typing import Protocol

# A job: what to read, and what to do with what was read.
type Job = tuple[Callable[[], object], Callable[[object], None]]


class Background(Protocol):
    """Where a game has something read that takes long."""

    def start[T](self, read: Callable[[], T], take: Callable[[T | None], None]) -> None:
        """Have it read, and hand over what was read: None if there was an error."""


class AtOnce:
    """Reads while the caller waits, where no pictures come that could be missed."""

    def start[T](self, read: Callable[[], T], take: Callable[[T | None], None]) -> None:
        take(read())


class ReadingThread:
    """Reads on a thread of its own, one thing after the other."""

    def __init__(
        self,
        lock: threading.Lock,
        tell: Callable[[], None],
        fail: Callable[[Exception], None],
    ) -> None:
        # Held while something is handed over. Then `tell` is called, and `fail` with
        # every error.
        self._lock, self._tell, self._fail = lock, tell, fail
        self._jobs: SimpleQueue[Job | None] = SimpleQueue()

    def start[T](self, read: Callable[[], T], take: Callable[[T | None], None]) -> None:
        self._jobs.put((read, take))  # type: ignore[arg-type]

    def stop(self) -> None:
        """End the thread, after what it is reading right now."""
        self._jobs.put(None)

    def run(self) -> None:
        """Read until it is stopped."""
        while (job := self._jobs.get()) is not None:
            read, take = job
            try:
                found = read()
            except Exception as error:
                found = None
                self._fail(error)
            try:
                with self._lock:
                    take(found)
                self._tell()
            except Exception as error:
                self._fail(error)
