"""The checks of the test on real windows, on all those with a scorebug that stage.py opened.

    trial.py [windows] [switching] [shortcuts] [fast] [closing]    any of these, in turn

`windows` runs by itself, and never makes a window the active one: the user can go on
working, as long as nothing covers the tested windows.

For all the others, click the orange window to start, and then leave the mouse and the
keyboard alone: Windows only lets a program switch windows for somebody who has just clicked
on it.
"""

import ctypes
import os
import random
import signal
import sys
import time
import tkinter as tk
import tomllib
from ctypes import wintypes
from typing import Any

from desk import (
    LOG,
    PRESSED,
    SETTINGS,
    TOPMOST,
    describe,
    place,
    raise_up,
    scorebugs,
)

from athc.scorebug import keys, windows
from athc.scorebug.look import Look, load_look

user32 = windows.user32
# These leave the active window as it is.
HIDE, SHOW, MINIMIZE = 0, 4, 7
WM_CLOSE = 0x10
# What a shortcut may take to show in the notes.
SOON = 0.35
# Chrome tells the new place of a resized video, so the scorebug is back on it at once.
RESIZED = 2.0
# A window that was covered can still wait for its scoreboard.
NEXT_SCOREBOARD = 90.0
# At the start there may be an advertisement before it.
FIRST_SCOREBOARD = 240.0
# In pixels, and as a share. The middle of plain text moves a little with every new clock.
SAME_PLACE, SAME_SIZE = 4, 0.05
SWITCHES, PRESSES = 160, 6
# Hiding at the snap comes twice and the position three times, so that both end where they
# started.
ROUND = [*keys.USUAL, keys.HIDE_AT_SNAP, keys.POSITION, keys.POSITION]
WITHOUT_CLICK = "windows"
WITH_CLICK = "switching", "shortcuts", "fast", "closing"


class Trial:
    """Runs the checks and counts what fails."""

    def __init__(self, needs_click: bool) -> None:
        self.failed = 0
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title("Test on real windows")
        self.root.attributes("-topmost", True)
        self.root.update_idletasks()
        self.own_handle = self.find_handle(self.root)
        if needs_click:
            self.wait_for_click()
        # Never shown by Tk, which would make it the active window.
        self.cover = tk.Toplevel(self.root, background="red")
        self.cover.withdraw()
        self.cover.overrideredirect(True)
        self.cover.update_idletasks()
        self.cover_handle = self.find_handle(self.cover)
        # The windows that are tested, by their numbers.
        self.numbers = self.wait_for_scores()

    def wait_for_click(self) -> None:
        """Show the orange window until somebody clicks on it."""
        clicked = tk.BooleanVar(self.root)
        button = tk.Label(self.root, text="Click to start", bg="orange")
        button.pack(ipadx=60, ipady=25)
        button.bind("<Button-1>", lambda _: clicked.set(True))
        self.root.deiconify()
        self.root.wait_variable(clicked)
        button.configure(text="Hands off, please")

    @staticmethod
    def find_handle(window: tk.Tk | tk.Toplevel) -> int:
        return user32.GetAncestor(window.winfo_id(), windows.GA_ROOT)

    def wait_for_scores(self) -> list[int]:
        """Wait until every video has its score; tell and return what is tested."""
        end = time.monotonic() + FIRST_SCOREBOARD
        while True:
            found = scorebugs().values()
            missing = [e["video"] for e in found if not e["visible"]]
            if not missing or time.monotonic() > end:
                break
            self.wait(0.5)
        if missing:
            raise SystemExit(f"No score shows in: {missing}. Is it covered?")
        for each in found:
            what = each["score"] if each["game"] else "left out: no game is on"
            print(f"window {each['number']}: {what}", flush=True)
        tested = [each["number"] for each in found if each["game"]]
        if not tested:
            raise SystemExit("There is no window to test: run stage.py start first.")
        return tested

    def now(self) -> dict[int, dict[str, Any]]:
        """Return what shows in each tested window, unless it is closed."""
        found = scorebugs()
        return {n: found[n] for n in self.numbers if n in found}

    def looks(self) -> dict[int, list[Any]]:
        """Return the look of each tested window's scorebug."""
        return {number: each["look"] for number, each in self.now().items()}

    def wait(self, seconds: float) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.root.update()
            time.sleep(0.01)

    def check(self, what: str, is_good: bool, more: object = "") -> None:
        self.failed += not is_good
        print("pass" if is_good else "FAIL", what, "" if is_good else more, flush=True)

    def press(self, *actions: str) -> None:
        with PRESSED.open("a") as file:
            file.writelines(f"{action}\n" for action in actions)

    def bring_up(self, handle: int, patience: float = 2.0) -> bool:
        """Make a window the active one; return whether it is in time."""
        user32.SetForegroundWindow(wintypes.HWND(handle))
        end = time.monotonic() + patience
        while user32.GetForegroundWindow() != handle:
            if time.monotonic() > end:
                return False
            self.wait(0.02)
        return True

    def shows(self, expected: dict[int, bool], patience: float = 3.0) -> bool:
        """Return whether these scorebugs come to show, or to hide, as expected."""
        end = time.monotonic() + patience
        while {n: each["visible"] for n, each in self.now().items()} != expected:
            if time.monotonic() > end:
                return False
            self.wait(0.1)
        return True

    def shortcuts(self) -> None:
        """Every shortcut, with no window active and then with each one."""
        self.check("another program is active", self.bring_up(self.own_handle))
        before, saved = self.looks(), SETTINGS.read_bytes()
        self.press(*ROUND)
        self.wait(1)
        is_same = self.looks() == before and SETTINGS.read_bytes() == saved
        self.check("another program is active: nothing changes", is_same)
        for number, each in self.now().items():
            name = f"window {number}, {each['score']}"
            self.check(f"{name}: active", self.bring_up(each["handle"]))
            others, unsaved, changes = [], [], 0
            for action in ROUND:
                before = self.looks()
                self.press(action)
                self.wait(SOON)
                after = self.looks()
                changed = {n for n in after if after[n] != before.get(n)}
                changes += number in changed
                if changed - {number}:
                    others.append(action)
                if changed and describe(load_look(SETTINGS)) != after[number]:
                    unsaved.append(action)
            self.check(f"{name}: {changes} changes, only its own", not others, others)
            self.check(f"{name}: it changed at all", changes > len(ROUND) // 2)
            self.check(f"{name}: every change is saved", not unsaved, unsaved)

    def fast(self) -> None:
        """Shortcuts in one window and right away in the next, over and over."""
        found = [each["handle"] for each in self.now().values()]
        before, broken, chosen = self.looks(), 0, random.Random(1)
        # After the last style the score hides, and then no other shortcut counts.
        actions = [each for each in ROUND if each != keys.NEXT_STYLE]
        for turn in range(SWITCHES):
            self.bring_up(found[turn % len(found)], patience=0.1)
            self.press(*chosen.choices(actions, k=PRESSES))
            self.wait(0.12)
            if turn % 5 == 0:
                broken += not is_valid()
        self.wait(1.5)
        last = self.numbers[(SWITCHES - 1) % len(found)]
        self.press(keys.NORMAL)
        self.wait(SOON)
        self.press(keys.SMALLER)
        self.wait(1)
        after = self.looks()
        self.check(
            "fast: every window was changed", all(after[n] != before[n] for n in before)
        )
        self.check("fast: the settings file was always valid", not broken, broken)
        self.check(
            "fast: it has the last look",
            describe(load_look(SETTINGS)) == after[last],
            (load_look(SETTINGS), after),
        )

    def windows(self) -> None:
        """Cover, minimize, move and resize each window. The others must not mind.

        None of them becomes the active window.
        """
        fresh = describe(Look())
        if any(look != fresh for look in self.looks().values()):
            raise SystemExit("Start run_scorebug.py with --fresh for this one.")
        everything = dict.fromkeys(self.numbers, True)
        for each in self.now().values():
            raise_up(each["handle"])
        self.check("all of them show", self.shows(everything, NEXT_SCOREBOARD))
        for number, each in self.now().items():
            handle, others = each["handle"], everything | {number: False}
            name = f"window {number}, {each['score']}"
            self.cover_parts(name, number, everything, others)
            user32.ShowWindow(wintypes.HWND(handle), MINIMIZE)
            self.check(f"{name}: minimized", self.shows(others))
            user32.ShowWindow(wintypes.HWND(handle), SHOW)
            raise_up(handle)
            self.check(f"{name}: restored", self.shows(everything))
            self.move(name, number, everything)
            if not each["itself"]:  # the game's window has one size
                self.resize(name, number, everything)

    def switching(self) -> None:
        """Another active window, slowly and quickly, hides no score."""
        everything = dict.fromkeys(self.numbers, True)
        for number, each in self.now().items():
            name = f"window {number}, {each['score']}"
            self.check(f"{name}: active", self.bring_up(each["handle"]))
            self.check(f"{name}: active, and all show", self.shows(everything))
        for each in list(self.now().values()) * 4:
            self.bring_up(each["handle"], patience=0.1)
        self.check("quick changes of the active window", self.shows(everything))

    def cover_parts(
        self, name: str, number: int, all_show: dict[int, bool], others: dict[int, bool]
    ) -> None:
        left, top, width, height = self.now()[number]["area"]
        middle = left + width // 2, top + height // 2
        for what, (x, y, wide, high), expected in (
            ("on a corner", (left - 20, top - 20, 30, 30), others),
            ("beside a corner", (left - 36, top - 36, 30, 30), all_show),
            ("between corners", (left + width // 4, top - 20, 20, 24), all_show),
            ("on the middle", (middle[0] - 5, middle[1] - 5, 10, 10), others),
        ):
            place(self.cover_handle, x, y, (wide, high))
            user32.ShowWindow(wintypes.HWND(self.cover_handle), SHOW)
            raise_up(self.cover_handle, TOPMOST)
            self.wait(0.5)
            self.check(f"{name}: a window {what}", self.shows(expected))
        user32.ShowWindow(wintypes.HWND(self.cover_handle), HIDE)
        self.check(f"{name}: uncovered", self.shows(all_show))

    def move(self, name: str, number: int, all_show: dict[int, bool]) -> None:
        handle, before = self.now()[number]["handle"], self.now()[number]["area"]
        rect = windows.get_rect(handle)
        frame = wintypes.RECT()
        user32.GetWindowRect(wintypes.HWND(handle), ctypes.byref(frame))
        if rect is None:
            return
        for step in range(30):
            place(handle, frame.left + 5 * step, frame.top)
            self.wait(0.02)
        self.wait(0.5)
        moved, now = self.now()[number]["area"], windows.get_rect(handle)
        gone = now.left - rect.left if now else 0
        # By their middles.
        went = moved[0] + moved[2] / 2 - before[0] - before[2] / 2 if moved else 0
        is_along = gone > 0 and abs(went - gone) <= SAME_PLACE
        place(handle, frame.left, frame.top)
        self.wait(0.5)
        self.check(f"{name}: goes along", is_along, (before, moved, gone))
        self.check(f"{name}: and back", self.shows(all_show))

    def resize(self, name: str, number: int, all_show: dict[int, bool]) -> None:
        handle, before = self.now()[number]["handle"], self.now()[number]["area"]
        frame = wintypes.RECT()
        user32.GetWindowRect(wintypes.HWND(handle), ctypes.byref(frame))
        width, height = frame.right - frame.left, frame.bottom - frame.top
        for what, part in (("smaller", 0.75), ("its old size", 1.0)):
            size = round(width * part), round(height * part)
            place(handle, frame.left, frame.top, size)
            end, fits, area = time.monotonic() + RESIZED, False, None
            while not fits and time.monotonic() < end:
                self.wait(0.05)
                area = self.now()[number]["area"]
                # By its height, which no text changes.
                share = area[3] / before[3] if area else 0
                fits = 0 < share < 0.98 if part < 1 else abs(share - 1) < SAME_SIZE
            self.check(f"{name}: {what}, and so is the score", fits, (before, area))
            self.check(f"{name}: {what}, and all show", self.shows(all_show))

    def closing(self) -> None:
        """Close the videos and kill the games, one by one."""
        for number, each in self.now().items():
            self.numbers.remove(number)
            if each["itself"]:
                os.kill(each["process"], signal.SIGTERM)
            else:
                user32.PostMessageW(wintypes.HWND(each["handle"]), WM_CLOSE, 0, 0)
            is_gone = self.is_gone(number)
            is_good = is_gone and self.shows(dict.fromkeys(self.numbers, True))
            self.check(f"window {number} closed, {len(self.numbers)} left", is_good)
            is_told = f"[{each['number']}, " in "".join(closed_lines())
            self.check(f"window {number}: the log says so", is_told)

    def is_gone(self, number: int, patience: float = 5.0) -> bool:
        """Return whether the scorebug of a closed window goes away in time."""
        end = time.monotonic() + patience
        while number in scorebugs():
            if time.monotonic() > end:
                return False
            self.wait(0.1)
        return True


def closed_lines() -> list[str]:
    """Return the lines of the log about windows that closed."""
    lines = LOG.read_text("utf-8").splitlines()
    return [line for line in lines if line.endswith("Closed.")]


def is_valid() -> bool:
    """Tell whether the settings file can be read, and has all of its parts."""
    try:
        return {"shortcuts", "last_used"} <= set(
            tomllib.loads(SETTINGS.read_text("utf-8"))
        )
    except OSError:
        return True  # it is just being replaced
    except tomllib.TOMLDecodeError:
        return False


if __name__ == "__main__":
    wanted = sys.argv[1:]
    if not wanted or not set(wanted) <= {WITHOUT_CLICK, *WITH_CLICK}:
        raise SystemExit(__doc__)
    windows.use_real_pixels()
    trial = Trial(needs_click=not set(wanted).isdisjoint(WITH_CLICK))
    for name in wanted:
        getattr(trial, name)()
    print(f"{trial.failed} failed" if trial.failed else "All passed")
    unsaved = LOG.read_text("utf-8").count("Failed to save ")
    print("Not saved, as the file was open:", unsaved)
    sys.exit(bool(trial.failed))
