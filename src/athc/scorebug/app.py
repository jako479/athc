"""The tool: find the windows with a game and keep a scorebug on each of them.

Nothing here runs all the time. Whatever brings news wakes the app, each score bug says
when it changes next by itself, and what moves is drawn in steps of its own. Two slow
checks look for the rest.
"""

import math
import signal
import time
import tkinter as tk
from collections.abc import Callable
from functools import partial
from pathlib import Path

import cv2

from athc.errors import AthcError, ConfigFileError
from athc.scorebug import keys, messages, windows
from athc.scorebug.league import LeagueRecords, find_league, open_league
from athc.scorebug.look import Look, load_look
from athc.scorebug.messages import Say, about_window
from athc.scorebug.scorebug import Scorebug
from athc.scorebug.settings import FILE_NAME, folder, load_shortcuts
from athc.scorebug.sources import find_sources
from athc.scorebug.video.chrome import ChromeVideos
from athc.scorebug.video.own_window import is_game_itself
from athc.scorebug.video.reader import GameReader
from athc.scorebug.wake import Wakeups
from athc.scorebug.window_events import WindowEvents

# Milliseconds between two looks at everything, for what came without an event, and
# between two looks for other windows over a score bug.
LOOK_EVERY = 500
COVER_EVERY = 100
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
        # What knows the teams' records from the league file, None without a league.
        self.league: LeagueRecords | None = None
        # What knows where the watched windows are, by Windows' events.
        self.events = WindowEvents()
        # What brings the news of all others to this thread.
        self.wakeups = Wakeups(self.root, self._on_news, self._on_step)
        # Tk's timers for the next change and for the look for covering windows, None
        # while there is none.
        self._change_timer: str | None = None
        self._cover_timer: str | None = None
        # The windows whose score bug moves, and how many steps each second each one
        # takes; and those whose last step failed, until their next update.
        self._moving: dict[int, int] = {}
        self._failed: set[int] = set()
        # Windows that cannot be watched.
        self.refused: set[int] = set()
        # The games seen so far, by video, for when one of them is back.
        self.games: dict[str, GameReader] = {}
        # The errors that were told already, by the tag of the window or none, and why
        # the look is not saved, if so.
        self.errors: set[tuple[str, str]] = set()
        self.unsaved = ""
        # Whether there was an error in the last look at everything, told or not.
        self.had_error = False

    def run(self) -> None:
        """Run until Ctrl+C."""
        # First, as a mistake in the settings file ends it before anything else starts.
        self._start_shortcuts()
        # The one that the command names comes before the one in athc's settings.
        self.league = self.league or open_league()
        if self.league is not None:
            messages.progress(f"Using league file: {self.league.file}")
        self.wakeups.start()
        if self.videos is not None:
            self.videos.on_news = self.wakeups.wake
            self.videos.start()
        self.events.on_news = self.wakeups.wake
        self.events.start()
        # Tk would swallow the usual Ctrl+C error inside its own callbacks.
        signal.signal(signal.SIGINT, self._stop)
        # From inside the main loop, where an error does not end the program.
        self.root.after(0, self._back_up)
        try:
            self.root.mainloop()
        finally:
            self.wakeups.stop()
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
        self.shortcuts.on_news = self.wakeups.wake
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

    def _on_news(self) -> None:
        """Take in whatever is new. The timer of the next change comes here too."""
        self._take_turn(self._follow_news)

    def _back_up(self) -> None:
        """Look at everything, for what came without an event, and do so again soon."""
        try:
            self._take_turn(self._follow)
        finally:
            self.root.after(LOOK_EVERY, self._back_up)

    def _look_over(self) -> None:
        """Look for other windows over the score bugs."""
        self._cover_timer = None
        self._take_turn(self._look_over_all)

    def _on_step(self) -> None:
        """Draw the next step of each score bug that moves."""
        stopped = []
        for handle in self._moving:
            each = self.scorebugs.get(handle)
            if each is None:
                stopped.append(handle)  # its window closed
            elif not self._try(each.step, each.tag):
                self._failed.add(handle)
                stopped.append(handle)
            elif not each.is_animating:
                stopped.append(handle)
        # So that another one right after it asks for the monitor's speed again.
        for handle in stopped:
            del self._moving[handle]
        # All that was planned stays as it is as long as all of them go on.
        if stopped:
            self._take_turn(partial(self._end_steps, stopped))

    def _end_steps(self, stopped: list[int]) -> None:
        """Update each of these whose last step was drawn."""
        now = time.monotonic()
        for handle in stopped:
            if handle in self.scorebugs and handle not in self._failed:
                self._update(handle, now)

    def _take_turn(self, do: Callable[[], object]) -> None:
        """Do something, and plan what comes next, also after an error."""
        try:
            do()
        except Exception as error:
            self._tell(error)
        finally:
            self._plan()

    def _plan(self) -> None:
        """Have the next change, the look for covering windows and the steps come when
        they are due, and not at all if nothing needs them."""
        self._plan_change()
        has_game = any(each.has_game for each in self.scorebugs.values())
        if has_game and self._cover_timer is None:
            self._cover_timer = self.root.after(COVER_EVERY, self._look_over)
        elif not has_game and self._cover_timer is not None:
            self.root.after_cancel(self._cover_timer)
            self._cover_timer = None
        self._plan_steps()

    def _plan_change(self) -> None:
        """Set the timer for the first moment at which a score bug changes by itself."""
        if self._change_timer is not None:
            self.root.after_cancel(self._change_timer)
            self._change_timer = None
        now = time.monotonic()
        changes = [
            self._ask(partial(each.next_change, now), None, each.tag)
            for each in self.scorebugs.values()
        ]
        due = min((each for each in changes if each is not None), default=None)
        if due is not None:
            # Never too soon, as nothing would have changed yet. What is a hair over a
            # whole millisecond only comes of how numbers are kept.
            delay = max(math.ceil(round(due * 1000, 6)), 1)
            self._change_timer = self.root.after(delay, self._on_news)

    def _plan_steps(self) -> None:
        """Have the steps come at the speed of the fastest monitor with a score bug that
        moves, as long as one does."""
        before, self._moving = self._moving, {}
        for handle, each in self.scorebugs.items():
            if each.is_animating and handle not in self._failed:
                # Asked only when it starts.
                self._moving[handle] = before.get(handle) or self._ask(
                    lambda each=each: each.refresh_rate, windows.USUAL_RATE, each.tag
                )
        if self._moving:
            self.wakeups.run_steps(max(self._moving.values()))
        else:
            self.wakeups.stop_steps()

    def _ask[Answer](
        self, ask: Callable[[], Answer], otherwise: Answer, tag: str
    ) -> Answer:
        """Return an answer about the window with this tag. An error is told, and there
        is another answer for it."""
        answers = [otherwise]
        self._try(lambda: answers.append(ask()), tag)
        return answers[-1]

    def _tell(self, error: Exception, tag: str = "") -> None:
        """Tell an error only once, but for each window that it is about."""
        self.had_error = True
        if (tag, repr(error)) not in self.errors:
            self.errors.add((tag, repr(error)))
            messages.warn_unexpected(error, "Retrying in half a second.")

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

    def _follow_news(self) -> None:
        """Do what the shortcuts ask for, and update every scorebug, with the titles
        that are new."""
        self._obey_shortcuts()
        for handle in self.events.take_renamed():
            each = self.scorebugs.get(handle)
            if each is not None:
                self._try(each.read_title, each.tag)
        if self._is_one_gone():
            self._try(self._look_around)
        now = time.monotonic()
        for handle in self.scorebugs:
            self._update(handle, now)

    def _look_over_all(self) -> None:
        """Update each scorebug for which another window came or went."""
        now = time.monotonic()
        for handle, each in self.scorebugs.items():
            if self._ask(each.look_over, False, each.tag):
                self._update(handle, now)

    def _follow(self) -> bool:
        """Look at everything, and update every scorebug; return False if there is none,
        or after an error."""
        self.had_error = False
        self._try(self._look_around)
        now = time.monotonic()
        for handle, each in self.scorebugs.items():
            self._try(each.read_title, each.tag)
            self._update(handle, now, is_backup=True)
        return bool(self.scorebugs) and not self.had_error

    def _update(self, handle: int, now: float, is_backup: bool = False) -> None:
        """Update the scorebug of a window. If a step of it failed, it may try again."""
        each = self.scorebugs[handle]
        self._failed.discard(handle)
        self._try(partial(each.update, now, is_backup), each.tag)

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
            messages.log("Closed.")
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
                self.wakeups.wake,
                self.league,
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
    league_file: Path | None = None,
    league: str | None = None,
    progress: Say | None = None,
    warn: Say | None = None,
    warn_traced: Say | None = None,
    fail: Say | None = None,
) -> None:
    """Run the scorebug until Ctrl+C. Everything that can be changed has a shortcut.

    The teams' records are from `league_file`, or else from the file of `league`, a
    league in athc's settings. With neither they are from the league set there.

    `progress` hears how it starts and that Ctrl+C ends it, `warn` what is wrong while
    it goes on, and `fail` what does not work; `warn_traced` hears a warning about an
    error while that error is handled, so its caller can keep the traceback. Nothing is
    printed here. What is only for the log goes straight to the run log, and no callback
    hears it.

    Raise AthcError or OSError if the league that is named cannot be read, AthcError if
    a scorebug is already running, and ConfigFileError if the settings file is wrong,
    before it starts. Ctrl+C before it runs is the usual
    KeyboardInterrupt; once it runs, Ctrl+C is its usual end.
    """
    messages.connect(progress=progress, warn=warn, warn_traced=warn_traced, fail=fail)
    try:
        records = find_league(league_file, league)
        if not windows.claim(ONLY_ONE):
            raise AthcError("Failed to start: athc scorebug is already running.")
        windows.use_real_pixels()
        # Every picture job is tiny. Spread over all cores, it costs five times as much.
        cv2.setNumThreads(1)
        look = load_look(folder() / FILE_NAME)
        windows.on_terminal_closed(partial(messages.log, "Its terminal was closed."))
        running = App(look)
        running.league = records
        running.videos = ChromeVideos()
        running.run()
    finally:
        messages.disconnect()
