"""What takes long is read beside the pictures."""

import threading

import pytest

from athc.scorebug.video.background import AtOnce, ReadingThread


class Seen:
    """A reading thread whose work the test does itself, and all that comes of it."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.steps: list[object] = []
        self.thread = ReadingThread(self.lock, self._tell, self.steps.append)

    def _tell(self) -> None:
        self.steps.append("told")
        assert not self.lock.locked()

    def read(self, found: object):
        def read() -> object:
            assert not self.lock.locked()
            if isinstance(found, Exception):
                raise found
            return found

        return read

    def take(self, found: object) -> None:
        assert self.lock.locked()
        self.steps.append(("taken", found))

    def work(self) -> list[object]:
        self.thread.stop()
        self.thread.run()
        return self.steps


def test_reads_one_after_the_other_and_hands_it_over_under_the_lock():
    seen = Seen()
    for found in (1, 2):
        seen.thread.start(seen.read(found), seen.take)
    assert seen.steps == []
    assert seen.work() == [("taken", 1), "told", ("taken", 2), "told"]


def test_an_error_hands_over_nothing_and_ends_nothing():
    """Whoever waits for it must not wait for ever."""
    seen, error = Seen(), ValueError("bad text")
    seen.thread.start(seen.read(error), seen.take)
    seen.thread.start(seen.read(2), seen.take)
    steps = [error, ("taken", None), "told", ("taken", 2), "told"]
    assert seen.work() == steps


def test_an_error_while_it_is_handed_over_ends_nothing():
    seen, error = Seen(), ValueError("bad game")

    def fail(_: object) -> None:
        raise error

    seen.thread.start(seen.read(1), fail)
    seen.thread.start(seen.read(2), seen.take)
    assert seen.work() == [error, ("taken", 2), "told"]
    assert not seen.lock.locked()


def test_nothing_is_read_after_it_was_stopped():
    seen = Seen()
    seen.thread.stop()
    seen.thread.start(seen.read(1), seen.take)
    seen.thread.run()
    assert seen.steps == []


def test_without_a_thread_it_is_there_at_once():
    taken: list[int | None] = []
    AtOnce().start(lambda: 1, taken.append)
    assert taken == [1]
    with pytest.raises(ValueError):
        AtOnce().start(lambda: int("x"), taken.append)
