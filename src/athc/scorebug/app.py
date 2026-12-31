"""The tool: find the windows with a game and keep a scorebug on each of them."""

import signal
import time
import tkinter as tk
from collections.abc import Callable
from functools import partial

import cv2

from athc.errors import AthcError, ConfigFileError
from athc.scorebug import keys, messages, windows
from athc.scorebug.look import Look, load_look
from athc.scorebug.messages import Say, about_window
from athc.scorebug.scorebug import Scorebug
from athc.scorebug.settings import FILE_NAME, folder, load_shortcuts
from athc.scorebug.sources import find_sources
from athc.scorebug.video.chrome import ChromeVideos
from athc.scorebug.video.own_window import is_game_itself
from athc.scorebug.video.reader import GameReader
from athc.scorebug.window_events import WindowEvents

# Milliseconds between overlay updates, and between searches for a window.
FOLLOW_EVERY = 15
LOOK_EVERY = 1000
# The most windows without a game to search for one at the same time.
MOST_SEARCHED = 4
# What the running scorebug claims, so that no second one starts.
ONLY_ONE = "scorebug"
# What is said of a window that Windows hands no picture of, and what to do then.
NO_SCREENSHOT = "Failed to retrieve screenshot"
RESTART = "Restart athc scorebug."


def open_root() -> tk.Tk:
    """Start Tk with a hidden window, which all the others belong to.

    Windows' Tk now and then fails to start right after another one, and scorebugs open
    at any time.
    """
    root = tk.Tk()
    root.withdraw()
    return root


class App:
    """Finds the windows with a game, and passes the shortcuts on to the active one."""

    def __init__(self, look: Look | None = None) -> None:
        # The one that was changed last, in any window. New scorebugs start with it.
        self.look = look or Look()
        self.root = open_root()
        # By window. The ones that a game may still come up in count too.
        self.scorebugs: dict[int, Scorebug] = {}
        # How many there were so far.
        self.count = 0
        self.shortcuts: keys.Shortcuts | None = None
        # What tells where the videos are in Chrome. Without it, Chrome's windows are
        # searched like all others.
        self.videos: ChromeVideos | None = None
        # What knows where the watched windows are, by Windows' events.
        self.events = WindowEvents()
        # Windows that cannot be watched.
        self.refused: set[int] = set()
        self.look_at = 0.0
        # The games seen so far, by video, for when one of them is back.
        self.games: dict[str, GameReader] = {}
        # The errors that were told already, by the tag of the window or none, and why
        # the look is not saved, if so.
        self.errors: set[tuple[str, str]] = set()
        self.unsaved = ""
        # Whether there was an error in this turn, told or not.
        self.had_error = False

    def run(self) -> None:
        """Run until Ctrl+C."""
        self._start_shortcuts()
        if self.videos is not None:
            self.videos.start()
        self.events.start()
        # Tk would swallow the usual Ctrl+C error inside its own callbacks.
        signal.signal(signal.SIGINT, self._stop)
        # From inside the main loop, where an error does not end the program.
        self.root.after(0, self._tick)
        try:
            self.root.mainloop()
        finally:
            if self.shortcuts is not None:
                self.shortcuts.stop()
            for each in self.scorebugs.values():
                with about_window(each.tag):
                    try:
                        each.close()
                    except Exception as error:  # the others are still to close
                        messages.warn_unexpected(error)
            if self.videos is not None:
                self.videos.stop()
            self.events.stop()

    def _stop(self, *_: object) -> None:
        """End the main loop: Ctrl+C is the usual end."""
        messages.progress("Ctrl+C pressed.")
        self.root.quit()

    def _start_shortcuts(self) -> None:
        """Raise ConfigFileError if anything in the settings file is wrong."""
        file = folder() / FILE_NAME
        chosen = load_shortcuts(file)
        self.shortcuts = keys.Shortcuts(chosen)
        self.shortcuts.start()
        for text in self.shortcuts.taken:
            messages.warn(f"Failed to register shortcut {text}: It is already in use.")
        messages.progress(f"Shortcuts (change them in {file}):")
        for action, does in keys.WHAT_THEY_DO.items():
            messages.progress(f"  {chosen[action]:<18}{does}")
        messages.progress("Press Ctrl+C in this window to stop.")

    def _find_active(self) -> Scorebug | None:
        """Return the scorebug that the shortcuts are for, if there is one."""
        return next((each for each in self.scorebugs.values() if each.is_active), None)

    def _obey_shortcuts(self) -> None:
        """Change the look of the active window as asked, and remember it."""
        actions = self.shortcuts.pressed() if self.shortcuts is not None else []
        active = self._find_active() if actions else None
        if active is None:
            return
        before, now = active.look.copy(), time.monotonic()
        obeyed = self._try(partial(active.obey, actions, now), active.tag)
        # Some keys change nothing, such as the one for the logos on the plain text.
        if obeyed and not active.look.is_like(before):
            self.look = active.look.copy()
            self._save_look(actions)

    def _save_look(self, actions: list[str]) -> None:
        """Keep the look for the next run, or say once why that does not work, with
        what these shortcuts were changing.

        The user may be in the middle of changing the file.
        """
        try:
            self.look.save(folder() / FILE_NAME)
        except ConfigFileError as error:
            if str(error) != self.unsaved:
                self.unsaved = str(error)
                changed = keys.name_changes(actions)
                messages.warn(f"Failed to save {changed}: {error}")
        else:
            self.unsaved = ""

    def _tick(self) -> None:
        delay, self.had_error = LOOK_EVERY, False
        try:
            self._obey_shortcuts()
            if self._follow():
                delay = FOLLOW_EVERY
        except Exception as error:
            self._tell(error)
        finally:
            self.root.after(delay, self._tick)

    def _tell(self, error: Exception, tag: str = "") -> None:
        """Tell an error only once, but for each window that it is about."""
        self.had_error = True
        if (tag, repr(error)) not in self.errors:
            self.errors.add((tag, repr(error)))
            messages.warn_unexpected(error, "Retrying in 1 second.")

    def _try(self, do: Callable[[], object], tag: str = "") -> bool:
        """Do something for the window with this tag, or for none; return whether that
        worked.

        An error is told, and the other windows go on.
        """
        with about_window(tag):
            try:
                do()
            except Exception as error:
                self._tell(error, tag)
                return False
        return True

    def _follow(self) -> bool:
        """Update every scorebug; return False if there is none, or after an error."""
        now = time.monotonic()
        if now >= self.look_at or self._is_one_gone():
            self.look_at = now + LOOK_EVERY / 1000
            self._try(self._look_around)
        for each in self.scorebugs.values():
            self._try(partial(each.update, now), each.tag)
        return bool(self.scorebugs) and not self.had_error

    def _is_one_gone(self) -> bool:
        """Tell whether a window closed or its capture broke off, or there is none."""
        return not self.scorebugs or any(
            each.capture_broke_off or not windows.is_open(handle)
            for handle, each in self.scorebugs.items()
        )

    def _look_around(self) -> None:
        """Let go of windows that closed, and watch the ones that may have a game."""
        # For what came without an event, as the game's change to full screen.
        self.events.look()
        for handle, each in list(self.scorebugs.items()):
            if not windows.is_open(handle):
                del self.scorebugs[handle]
                self._try(partial(self._let_go, each), each.tag)
            elif each.capture_broke_off:
                self._try(each.let_go_of_capture, each.tag)
        searched = 0
        for handle in find_sources():
            if handle in self.refused:
                continue
            each = self.scorebugs.get(handle)
            # The game itself is not searched for: its window tells where it is.
            if each is None or each.watcher is None:
                is_searched = not is_game_itself(handle)
            else:
                is_searched = not (each.has_game or each.is_itself)
            if is_searched and searched == MOST_SEARCHED:
                if each is not None:
                    each.waits = True
                continue
            searched += is_searched
            self._try(partial(self._watch, handle))

    def _let_go(self, each: Scorebug) -> None:
        """Remove the scorebug of a window that closed."""
        # Only about a window that was told of before.
        if each.reported is not None:
            messages.progress("Closed.")
        each.close()

    def _watch(self, handle: int) -> None:
        """Watch a window, with a new scorebug if it has none. Windows may refuse it."""
        each = self.scorebugs.get(handle)
        if each is None:
            number = self.count + 1
            each = Scorebug(
                handle,
                number,
                self.look.copy(),
                self,
                self.root,
                self.events,
                self.videos,
            )
            self.scorebugs[handle], self.count = each, number
        each.waits = False
        if each.watcher is not None:
            return
        with about_window(each.tag):
            try:
                each.watch()
            except Exception as error:
                messages.warn_failed(NO_SCREENSHOT, error, RESTART)
                self.refused.add(handle)
                del self.scorebugs[handle]
                each.close()

    def find_game(self, video: str) -> GameReader | None:
        """Hand out the game of a video seen before, unless a window has it already.

        It is handed out only once, so a game forgotten since cannot come back.
        """
        game = self.games.get(video)
        if any(
            each.watcher is not None and each.watcher.game is game
            for each in self.scorebugs.values()
        ):
            return None
        return self.games.pop(video, None)

    def remember(self, video: str, game: GameReader) -> None:
        """Keep a game for when its video is back."""
        self.games[video] = game


def run(
    *,
    progress: Say | None = None,
    warn: Say | None = None,
    warn_traced: Say | None = None,
    fail: Say | None = None,
) -> None:
    """Run the scorebug until Ctrl+C. It has no options: everything has a shortcut.

    `progress` hears what happens, `warn` what is wrong while it goes on, and `fail`
    what does not work; `warn_traced` hears a warning about an error while that error
    is handled, so its caller can keep the traceback. Nothing is printed or logged
    here.

    Raise AthcError if a scorebug is already running, and ConfigFileError if the
    settings file is wrong, before it starts. Ctrl+C before it runs is the usual
    KeyboardInterrupt; once it runs, Ctrl+C is its usual end.
    """
    messages.connect(progress=progress, warn=warn, warn_traced=warn_traced, fail=fail)
    try:
        if not windows.claim(ONLY_ONE):
            raise AthcError("Failed to start: athc scorebug is already running.")
        windows.use_real_pixels()
        # Every picture job is tiny. Spread over all cores, it costs five times as much.
        cv2.setNumThreads(1)
        look = load_look(folder() / FILE_NAME)
        windows.on_terminal_closed(
            partial(messages.progress, "Its terminal was closed.")
        )
        running = App(look)
        running.videos = ChromeVideos()
        running.run()
    finally:
        messages.disconnect()
