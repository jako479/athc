"""Capture a window live, read the game in it, and pause it when the game is paused."""

import math
import threading
import time
from collections import deque
from collections.abc import Callable
from types import FunctionType
from typing import cast

from athc.plural import count_noun
from athc.scorebug import messages
from athc.scorebug.display import Cover, Display
from athc.scorebug.messages import about_window
from athc.scorebug.picture import GAME_HEIGHT, Image, Picture
from athc.scorebug.sources import DISCORD, GAME, find_week
from athc.scorebug.video.background import AtOnce, Background, ReadingThread
from athc.scorebug.video.locate import (
    cut_sides,
    find_picture,
    may_be_play_calling,
    same_sides,
    still_there,
)
from athc.scorebug.video.mishaps import Mishaps, Moment
from athc.scorebug.video.pause import GameScreen, Message, read_message, read_screen
from athc.scorebug.video.reader import GameReader
from athc.scorebug.video.screens import cut_view, is_break, is_main_menu
from athc.scorebug.video.toss import is_blank
from athc.scorebug.video.video_time import VideoTime

# Seconds between checks that the picture is still in place, and between searches
# while it is nowhere to be found.
CHECK_EVERY = 0.5
SEARCH_EVERY = 1.0
# Seconds out of sight before the picture counts as gone, for instance scrolled away.
# Until then the player's own controls may just be covering the landmark.
LOST_AFTER = 10.0
# A picture found this many pixels away from where it was has moved. Less is only the
# same place measured again.
MOVED_BY = 5
# Seconds that a clock's next number may be due sooner than it was, and still count as
# the same moment: the frames come that unevenly.
SAME_WITHIN = 0.01
# The picture is gone only after its time, and not right at it.
JUST_AFTER = 0.001
# How many pictures wait at most until they are read. A scoreboard can be up for a
# single one, and the reading can stop for a moment, as while the start of an animation
# is drawn. At 60 pictures a second these are 0.13 seconds.
MOST_WAITING = 8
# Seconds between two lines in the log about frames that were not read.
DROPPED_EVERY = 10.0


def _is_elsewhere(before: Picture, now: Picture) -> bool:
    """Tell whether the picture is in another place, or has another size."""
    return (
        max(
            abs(now.left - before.left),
            abs(now.top - before.top),
            abs(now.scale - before.scale) * GAME_HEIGHT,
        )
        > MOVED_BY
    )


class Watcher:
    """Reads every frame of one window, and searches for the picture on the side.

    The capture only keeps a copy of each frame, as it waits for nobody: what comes
    while it is busy is lost. They are read on another thread, one after the other.
    """

    def __init__(self) -> None:
        self.closed = threading.Event()
        # Called after the app would see something new, on any thread.
        self.on_news: Callable[[], None] = lambda: None
        # What it would have seen when it was last told, and the moment of the next
        # change that it knows of. One thread at a time compares.
        self._told: tuple[object, ...] | None = None
        self._planned: float | None = None
        self._telling = threading.Lock()
        self.picture: Picture | None = None
        # From the halftime or results screen until the field, a scoreboard or a coin
        # toss that is read. Other screens without a score follow, such as the stadium
        # and the choice to kick or receive.
        self.on_break = False
        # The video that plays in the window, and the game in it.
        self.video = ""
        self.game = GameReader()
        # Where its games have read what takes long, and the thread that does it.
        self._background: Background = AtOnce()
        self._aside: ReadingThread | None = None
        # The frames that are not read yet, with when they came and the game then.
        self._waiting: deque[tuple[Image, float, GameReader]] = deque(
            maxlen=MOST_WAITING
        )
        self._has_waiting = threading.Event()
        # How many frames went unread as too many waited, and when that was last logged.
        self._dropped = 0
        self._dropped_told_at = -math.inf
        # What the log calls the window.
        self.tag = ""
        # What tells how far into the video it is, None where no video plays. How far it
        # was in the last frame that was read.
        self.times: VideoTime | None = None
        self._in_video: float | None = None
        # What finds out what goes wrong with the game.
        self._mishaps = Mishaps(self._log_mishap)
        # The video whose line is in the log, and whether its game is one from before.
        self._logged: str | None = None
        self._is_back = False
        self._paused = False
        # What stops the game itself: its window is not in front, or one of its messages
        # or one of its own screens is up.
        self._in_front = True
        self._message_up = False
        self._screen: GameScreen | None = None
        # Whether frames went by unread since the last one that was read.
        self._looked_away = False
        self.frames = 0
        self._lock = threading.Lock()
        self._size: tuple[int, ...] = ()
        self._frame_wanted = threading.Event()
        self._frame_ready = threading.Event()
        self._frame: Image | None = None
        self._candidate: Image | None = None
        self._control = None
        self._error_reported = False
        self._missing_since: float | None = None
        self._sides: Image | None = None

    @property
    def paused(self) -> bool:
        """Whether this window rests, as nobody looks at it; the game goes on."""
        return self._paused

    @paused.setter
    def paused(self, paused: bool) -> None:
        if self._paused and not paused:
            self._come_back()
        self._paused = paused

    def _come_back(self) -> None:
        """Do what is needed when the window rests no more."""

    @property
    def link(self) -> str:
        """The video's short address, empty if it is not known."""
        return ""

    @property
    def moment(self) -> Moment:
        """Where the video and its game are right now."""
        game = self.game
        return Moment(self._in_video, game.situation.quarter, game.seconds_left)

    @property
    def lost(self) -> bool:
        """Tell whether the picture has been out of sight for long."""
        since = self._missing_since
        return since is not None and time.monotonic() - since > LOST_AFTER

    @property
    def cover(self) -> Cover:
        """Tell what a score on top would lie on."""
        # A screen goes away and the next one is read in one step. In between, the score
        # would show for a moment.
        with self._lock:
            if self.on_break or self._screen is not None or self.game.toss_up:
                return Cover.SCREEN
            return Cover.SCOREBOARD if self.game.on_scoreboard else Cover.NOTHING

    @property
    def may_be_old(self) -> bool:
        """Tell whether the score may lack the last play: at halftime, on the results
        and during the coin toss."""
        with self._lock:
            return self.on_break or self.game.toss_up

    @property
    def in_the_way(self) -> bool:
        """Tell whether a score on top would hide plays, statistics, the coin toss or
        one of the game's own screens."""
        return self.cover is not Cover.NOTHING

    @property
    def after_snap(self) -> bool:
        """Tell whether no scoreboard has followed the last snap yet."""
        return self.game.after_snap

    @property
    def report_up(self) -> bool:
        """Tell whether a play report is up, or was and the game has not gone on."""
        return self.game.report_up

    @property
    def injury_up(self) -> bool:
        """Tell whether an injury message is in the bottom right corner of the field."""
        return self.game.injury_up

    @property
    def display(self) -> Display | None:
        """Return what to show, or None before the first good read."""
        with self._lock:
            return self.game.display

    @property
    def has_record(self) -> bool:
        """Tell whether a team's record was read from the stadium screen."""
        with self._lock:
            return self.game.has_record

    def next_change(self) -> float | None:
        """Return in how many seconds something here changes if no other frame comes:
        one of our clocks, or that the picture counts as gone. None if nothing does."""
        with self._lock:
            changes = [self.game.next_change()]
        since = self._missing_since
        if since is not None and not self.lost:
            gone = since + LOST_AFTER + JUST_AFTER - time.monotonic()
            changes.append(max(gone, 0.0))
        return min((each for each in changes if each is not None), default=None)

    def _tell_news(self) -> None:
        """Tell of it if the app would see something else than when it was last told."""
        with self._telling:
            seen = (
                self.closed.is_set(),
                self.picture,
                self.lost,
                self.cover,
                self.may_be_old,
                self.after_snap,
                self.report_up,
                self.injury_up,
                self.display,
            )
            due = self.next_change()
            moment = None if due is None else time.monotonic() + due
            is_news = seen != self._told or self._is_sooner(moment)
            if is_news or moment is None or self._planned is None:
                self._told, self._planned = seen, moment
            else:
                self._planned = max(self._planned, moment)
        if is_news:
            self.on_news()

    def _is_sooner(self, moment: float | None) -> bool:
        """Tell whether the next change comes sooner than the app knows, or whether
        there is one now, or none any more.

        One that comes later is no news. The app then looks too soon, and sees when it
        really is. While the field shows its clocks, every frame makes it later.
        """
        if moment is None or self._planned is None:
            return moment is not self._planned
        # The smallest part of a second is lost where two moments are subtracted.
        return self._planned - moment >= SAME_WITHIN - 1e-9

    def new_game(self, game: GameReader | None = None) -> None:
        """Start over for a new video, or go on with a game from before."""
        with self._lock:
            self._go_on_with(game or GameReader())
            # A game from before comes back with another picture than it left with.
            self.game.look_away()
            self._candidate = None  # that was the last video
            self._message_up = False
            self._screen = None
            self._keep_time()
            self.on_break = False
            self._mishaps.start_over()
            self._logged, self._is_back = None, game is not None
            self._in_video = None
        self._sides = None  # the next video may have another shape

    def _go_on_with(self, game: GameReader) -> None:
        """Put the last game away, and read this one from now on. Needs the lock."""
        # It can be kept for long, and must not keep this watcher with it.
        self.game.background = AtOnce()
        self.game = game
        game.background = self._background

    def set_in_front(self, in_front: bool) -> None:
        """Take note whether the window is in front, for a game that needs to be."""
        if in_front == self._in_front:
            return
        with self._lock:
            self._in_front = in_front
            self._keep_time()

    @property
    def _is_on_youtube(self) -> bool:
        return self.video not in (GAME, DISCORD)

    def _look_for_screen(self, frame: Image, picture: Picture) -> None:
        """Take note which of the game's own screens is up, if any. Needs the lock.

        A video on YouTube is not looked at for them.
        """
        if self._is_on_youtube:
            return
        before, screen = self._screen, read_screen(frame, picture)
        if screen is not None:
            self.game.leave_field()
        if before is None or screen is not None:
            self._screen = screen
            return
        if is_blank(cut_view(frame, picture)):
            return  # one comes between two screens, and ends none
        self._screen = None
        if before is GameScreen.CAMERA:
            self.game.move_camera()
        else:
            # The play is set up again.
            self.game.look_away()

    def _look_for_pause(self, frame: Image, picture: Picture) -> None:
        """Take note whether a frame shows that the game is paused.

        The game is over once it asks whether to save it: that comes after a Yes to
        quitting, and there is no way back from it. That is the only message that counts
        in a video on YouTube.
        """
        message = read_message(frame, picture)
        if self._is_on_youtube and message is not Message.SAVE:
            message = None
        self._message_up = message is not None
        if message is Message.SAVE:
            self._forget_game()
        self._keep_time()

    @property
    def _is_video_still(self) -> bool:
        """Tell whether the video stands still, where that is known."""
        return False

    def _forget_game(self) -> None:
        """Start clean, as the game was quit. Needs the lock.

        new_game() is for another video: it also forgets the strips beside the picture,
        which would then count as lost.
        """
        if self._has_started:
            self._log_video()
            messages.log(f"{Moment(self._in_video)} Game quit".lstrip())
        self._mishaps.start_over()
        self._go_on_with(GameReader())
        self.on_break = False
        self._screen = None
        self._keep_time()

    @property
    def _has_started(self) -> bool:
        """Tell whether anything of a game was read: its score, or its stadium screen,
        which comes before it has one."""
        return self.game.display is not None or self.game.has_record

    def _log_video(self) -> None:
        """Log which video this is, once."""
        if self._logged == self.video:
            return
        self._logged = self.video
        what = "Back to video" if self._is_back else "New video"
        if self.video == GAME:
            what = "Game window"
        messages.log(f"{what}: {self.video} {self.link}".rstrip())

    def _log_mishap(self, moment: Moment, text: str) -> None:
        """Log what went wrong, below the line of its video."""
        self._log_video()
        messages.log_warning(f"{moment} {text}".lstrip())

    def _look_for_mishaps(self, at: float | None) -> None:
        """Log what this frame tells to have gone wrong. Needs the lock."""
        if self.times is not None:
            moment = time.monotonic() if at is None else at
            self._in_video = self.times.find(self.video, moment)
            if self.times.was_skipped():
                # What we showed is of another part of the game.
                self._mishaps.start_over()
        self._mishaps.look(self.game, self._in_video)
        if self._has_started:
            self._log_video()

    def _forget_pause(self) -> None:
        """Take the game as going on, until a frame says otherwise. Needs the lock.

        While the place of the picture is not known, or was not, no message and no
        screen can be read, so the game may have gone on unnoticed.
        """
        self._message_up = False
        self._screen = None
        self._keep_time()

    def _keep_time(self) -> None:
        """Stop the game's time while anything pauses the game. Needs the lock."""
        self.game.hold(
            not self._in_front
            or self._message_up
            or self._screen is not None
            or self._is_video_still
        )

    def start(self, handle: int) -> None:
        """Start capturing the window."""
        from windows_capture import Frame, InternalCaptureControl, WindowsCapture

        if self.video != GAME:
            self.times = VideoTime()
        # Only this window's own picture is captured, so the overlay on top of it
        # can never be read back.
        capture = WindowsCapture(
            cursor_capture=False, draw_border=False, window_hwnd=handle
        )

        def on_frame_arrived(frame: Frame, control: InternalCaptureControl) -> None:
            if self.closed.is_set():
                control.stop()
                return
            self._keep(frame.frame_buffer)

        def on_closed() -> None:
            self.closed.set()
            self._has_waiting.set()
            self._tell_news()

        capture.event(cast(FunctionType, on_frame_arrived))
        capture.event(cast(FunctionType, on_closed))
        try:
            self._control = capture.start_free_threaded()
        except Exception:
            self.closed.set()  # the window may just have closed
            raise
        self._aside = ReadingThread(self._lock, self._tell_news, self._report_error)
        with self._lock:
            self._background = self.game.background = self._aside
        for work in (self._read_aside, self._keep_reading, self._keep_located):
            threading.Thread(target=work, daemon=True).start()

    def _keep(self, frame: Image) -> None:
        """Keep a copy of a captured frame until it is read: its memory is used again
        for the next one."""
        if self.paused:
            self._looked_away = True
            return
        if len(self._waiting) == MOST_WAITING:
            self._dropped += 1  # the oldest one goes
        self._waiting.append((frame.copy(), time.monotonic(), self.game))
        self._has_waiting.set()

    def _keep_reading(self) -> None:
        """Read the frames as they come, until the window is closed."""
        while not self.closed.is_set():
            # Now and then without one, as not everything that closes it says so here.
            self._has_waiting.wait(timeout=1)
            self._has_waiting.clear()
            self._read_waiting()
        self._waiting.clear()
        if self._aside is not None:
            self._aside.stop()

    def _read_waiting(self) -> None:
        """Read every frame that waits, but none of another game than is on now."""
        while self._waiting and not self.closed.is_set():
            frame, at, game = self._waiting.popleft()
            if game is self.game:
                self._on_frame(frame, at)
        self._tell_dropped()

    def _tell_dropped(self) -> None:
        """Log that frames went unread, but not every time."""
        now = time.monotonic()
        if not self._dropped or now - self._dropped_told_at < DROPPED_EVERY:
            return
        dropped, self._dropped, self._dropped_told_at = self._dropped, 0, now
        if self._logged is not None:
            with about_window(self.tag):
                text = f"Dropped {count_noun(dropped, 'frame')}"
                self._log_mishap(self.moment, text)

    def _read_aside(self) -> None:
        """Read what takes long, until the window is closed."""
        if self._aside is not None:
            with about_window(self.tag):
                self._aside.run()

    def _on_frame(self, frame: Image, at: float | None = None) -> None:
        """Read one frame, which came at this moment; a bad one ends nothing."""
        with about_window(self.tag):
            try:
                self.take(frame, at)
                self._tell_news()
            except Exception as error:
                self._report_error(error)

    def stop(self) -> None:
        """Stop capturing."""
        self.closed.set()
        self._has_waiting.set()
        with self._lock:
            self._background = self.game.background = AtOnce()
        if self._control is not None and not self._control.is_finished():
            self._control.stop()

    def take(self, frame: Image, at: float | None = None) -> bool:
        """Read one captured frame; return True if the score or a name changed.

        `at` is when it came, by time.monotonic(), if that was not right now.
        """
        self.frames += 1
        game, picture = self.game, self._find_place(frame)
        if self._frame_wanted.is_set():
            self._frame_wanted.clear()
            self._frame = frame.copy()
            self._frame_ready.set()
        if picture is None or self.paused:
            self._looked_away = True
            return False
        is_menu = is_main_menu(frame, picture)
        with self._lock:
            if self.game is not game:
                # Another video started meanwhile, and this frame is of the last one.
                return False
            if is_menu:
                self._message_up = False
                self._forget_game()
                return False
            self._catch_up()
            self._look_for_screen(frame, picture)
            self._look_for_pause(frame, picture)
            if self._screen is not None:
                return False  # nothing on it tells of the game
            changed = self._read_game(frame, picture, at)
            self._look_for_mishaps(at)
            at_break = is_break(frame, picture)
            # That scoreboard may be there for a single frame, which the browser can
            # skip. The field comes right after it.
            self.on_break = at_break or (self.on_break and not self.game.is_playing)
            is_seen = self.game.scoreboard_rendered or at_break
        self._check_place(frame, picture, is_seen)
        return changed

    def _read_game(
        self, frame: Image, picture: Picture, at: float | None = None
    ) -> bool:
        """Have the game read a frame, with what is known of its video; return True if
        the score or a name changed. Needs the lock."""
        self.game.week = find_week(self.video)
        # Beside the game's own window nothing is sped up or slowed down.
        self.game.clock.measures = self.video != GAME
        return self.game.read(frame, picture, at)

    def _find_place(self, frame: Image) -> Picture | None:
        """Return where the picture is in this frame, as far as that is known."""
        size = frame.shape[:2]
        if size != self._size:
            with self._lock:
                self._size = size
                self.picture = None
                self._forget_pause()
        picture = self.picture
        searching = picture is None or self._missing_since is not None
        if searching and not self.paused and may_be_play_calling(frame):
            # These screens can be gone in a tenth of a second, so keep the latest one
            # until the slow search gets to it.
            self._candidate = frame.copy()
        return picture

    def _catch_up(self) -> None:
        """Tell the game what became of its picture since the last frame that was read.
        Needs the lock."""
        if self._looked_away:
            self._looked_away = False
            self.game.look_away()
            self._mishaps.start_over()

    def _check_place(self, frame: Image, picture: Picture, is_seen: bool) -> None:
        """Look whether a frame that was read tells that the picture has moved.

        `is_seen` says that a scoreboard or a break screen was where it should be.
        """
        if not is_seen and may_be_play_calling(frame, picture):
            # Its scoreboard is not where it should be. That its colors are about there
            # does not tell.
            self._candidate = frame.copy()

    def locate(self, frame: Image) -> None:
        """Check the picture's place in this frame; search again if it moved.

        A search that comes up empty changes nothing: the player's own controls
        may be covering the landmark.
        """
        picture = self.picture
        if picture is not None and self._in_place(frame, picture):
            self._missing_since = None
            return
        found = find_picture(frame)
        with self._lock:
            if found is not None and self._settle(frame, found):
                return
        if self._missing_since is None:
            self._missing_since = time.monotonic()

    def _settle(self, frame: Image, found: Picture) -> bool:
        """Take the picture's place, unless the window was resized since this frame.

        Only to be called with the lock held.
        """
        if frame.shape[:2] != self._size:
            return False
        if self.picture is None or _is_elsewhere(self.picture, found):
            self._forget_pause()
        self._sides = cut_sides(frame, found)
        self.picture = found
        self._missing_since = None
        return True

    def find_and_read(self, frame: Image) -> None:
        """Find the picture in a frame that may be a while old, and read that frame."""
        if self.picture is not None:
            self.locate(frame)
            return
        game = self.game
        found = find_picture(frame)
        if found is None:
            return
        with self._lock:
            # Another video may have started during the search. This frame gets read
            # before the live ones, which are newer, get their turn.
            if self.game is game and self._settle(frame, found):
                self._read_game(frame, found)

    def _in_place(self, frame: Image, picture: Picture) -> bool:
        if still_there(frame, picture):
            self._sides = cut_sides(frame, picture)
            return True
        # Between two score screens, only the strips beside the picture are left. During
        # one, the scoreboard itself must be there.
        if self._sides is None or may_be_play_calling(frame, picture):
            return False
        return same_sides(self._sides, cut_sides(frame, picture))

    def _report_error(self, error: Exception) -> None:
        """Tell the first error; one bad frame must not stop the watching."""
        if not self._error_reported:
            self._error_reported = True
            messages.warn_unexpected(error, "Continuing with the next picture.")

    def _keep_located(self) -> None:
        with about_window(self.tag):
            self._search_until_closed()

    def _search_until_closed(self) -> None:
        while not self.closed.is_set():
            if self._control is not None and self._control.is_finished():
                self.closed.set()  # the capture died; the app starts a new one
                self._tell_news()
                return
            self._search_once()

    def _search_once(self) -> None:
        """Look once for the picture, or whether it is still there."""
        candidate, self._candidate = self._candidate, None
        if candidate is not None:
            self._locate_safely(candidate)
            return
        frame = self._wait_for_frame()
        if frame is None:
            return
        self._locate_safely(frame)
        time.sleep(SEARCH_EVERY if self.picture is None else CHECK_EVERY)

    def _wait_for_frame(self) -> Image | None:
        """Return the next frame, None if there is none for a second."""
        self._frame_ready.clear()
        self._frame_wanted.set()
        # A still window sends no frames.
        if not self._frame_ready.wait(timeout=1):
            return None
        return self._frame

    def _locate_safely(self, frame: Image) -> None:
        try:
            if not self.paused:
                self.find_and_read(frame)
            # Now, and not after the rest until the next search.
            self._tell_news()
        except Exception as error:
            self._report_error(error)
