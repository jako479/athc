"""How far into a video it is, by what its browser tells Windows for the media keys.

The browser tells the position only at a change: when the video starts, stops, skips or
changes its speed. Until the next one it goes on from there at the speed that was told.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

# Seconds after which the video is looked for again among all that plays on this PC.
LOOK_EVERY = 1.0
# Seconds that a position can be off from where the last one leads, as both are told a
# little late. More than that is a skip.
SKIPPED = 1.5
# Windows' number for something that plays.
PLAYING = 4


@dataclass(frozen=True)
class _Told:
    """What was told last: how far in the video was at a moment, and how fast it goes
    on, 0 while it stands still."""

    position: float
    at: float
    rate: float

    def find(self, moment: float) -> float:
        """Return how far in the video is at another moment."""
        return self.position + (moment - self.at) * self.rate


def _open_sessions() -> Callable[[], Iterable[Any]]:
    """Return what lists everything that plays on this PC."""
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as Manager,
    )

    return Manager.request_async().get().get_sessions


class VideoTime:
    """Tells how far into one video it is, as long as Windows knows it."""

    def __init__(
        self, open_sessions: Callable[[], Callable[[], Iterable[Any]]] = _open_sessions
    ) -> None:
        self._open = open_sessions
        self._list: Callable[[], Iterable[Any]] | None = None
        self._video = ""
        self._session: Any = None
        self._looked_at = float("-inf")
        self._told: _Told | None = None
        # Whether the video was skipped through since that was last asked.
        self._skipped = False

    def find(self, video: str, moment: float) -> float | None:
        """Return how many seconds into this video it was at a moment by
        time.monotonic(); None if Windows does not know it.

        Asked with every picture, as a skip is only seen by what came before it.
        """
        if video != self._video:
            self._video, self._session, self._told = video, None, None
            self._looked_at = float("-inf")
        try:
            self._look()
            told = self._ask()
        except OSError:  # the browser was closed, or Windows does not want to say
            self._session, told = None, None
        if told is not None and self._told is not None:
            is_same = abs(self._told.find(told.at) - told.position) <= SKIPPED
            self._skipped = self._skipped or not is_same
        self._told = told
        if told is None:
            return None
        return max(told.find(time.time() - (time.monotonic() - moment)), 0.0)

    def was_skipped(self) -> bool:
        """Tell whether the video was wound back or skipped ahead since the last time
        that this was asked."""
        was_skipped, self._skipped = self._skipped, False
        return was_skipped

    def _look(self) -> None:
        """Look for the video among all that plays, now and then."""
        now = time.monotonic()
        if now - self._looked_at < LOOK_EVERY:
            return
        self._looked_at = now
        if self._list is None:
            self._list = self._open()
        self._session = None
        for session in self._list():
            if session.try_get_media_properties_async().get().title == self._video:
                self._session = session
                return

    def _ask(self) -> _Told | None:
        """Ask for what was told last of the video."""
        if self._session is None:
            return None
        line = self._session.get_timeline_properties()
        playback = self._session.get_playback_info()
        is_playing = playback.playback_status == PLAYING
        # Without a speed it is the usual one.
        rate = (playback.playback_rate or 1.0) if is_playing else 0.0
        return _Told(
            line.position.total_seconds(), line.last_updated_time.timestamp(), rate
        )
