"""Set the stage for the test on real windows: copies of the game, and browser windows.

    stage.py copy <the game's folder> <a new folder>    make two copies that open together
    stage.py start <that folder, or -> <link> <link>    open both, and a window for each link
    stage.py stop                                       end what the test started, delete its folder

Nothing here writes to the game's own folder.
"""

import os
import shutil
import signal
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

from desk import FOLDER, OWN, own_programs, place

from athc.scorebug import windows
from athc.scorebug.sources import GAME, YOUTUBE
from athc.scorebug.windows import kernel32, user32

user32.FindWindowExW.argtypes = [
    wintypes.HWND,
    wintypes.HWND,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
]
user32.FindWindowExW.restype = wintypes.HWND
user32.PostMessageW.argtypes = [
    wintypes.HWND,
    wintypes.UINT,
    wintypes.WPARAM,
    wintypes.LPARAM,
]
kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]

COPIES = "game1", "game2"
# Big folders that an exhibition does not need. The game wants them to be there.
LEFT_OUT = "GameLogs", "GameSaves", "PrintOut", "Tapes", "webpages"
# The game does not open twice. With a window class of its own, a copy opens beside the
# game and beside the other copy.
WINDOW_CLASS, WINDOW_CLASS_AT = b"FB98", 0x46FA8
NEW_CLASSES = b"FB9X", b"FB9Y"

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PROFILE = FOLDER / "chrome"
BROWSER = (
    CHROME,
    f"--user-data-dir={PROFILE}",
    "--no-first-run",
    "--no-default-browser-check",
    "--autoplay-policy=no-user-gesture-required",
    "--mute-audio",
    # So that a window that others cover goes on working, and can stay behind them.
    "--disable-backgrounding-occluded-windows",
    "--new-window",
)
# For two monitors of 1920 x 1080: the videos on the first one, the games on the second.
VIDEO_PLACES, VIDEO_SIZE = ((0, 0), (960, 0)), (960, 1030)
GAME_PLACES = (1925, 10), (1925, 525)

WM_CLOSE = 0x10
HWND_MESSAGE = -3  # the parent of all windows that are never shown
MAY_WAIT_FOR_IT = 0x100000
CLOSES_WITHIN = 10_000  # milliseconds
# Seconds to keep trying to delete the test's folder: a program that has just ended
# can hold a file in it for a moment.
DELETES_WITHIN = 10.0


def copy(game: Path, target: Path) -> None:
    """Copy the game twice, and let the copies open at the same time."""
    program = (game / "Hike.exe").read_bytes()
    end = WINDOW_CLASS_AT + len(WINDOW_CLASS)
    if program[WINDOW_CLASS_AT:end] != WINDOW_CLASS:
        raise SystemExit("This is another version of Hike.exe.")
    for name, new_class in zip(COPIES, NEW_CLASSES, strict=True):
        folder = target / name
        shutil.copytree(game, folder, ignore=shutil.ignore_patterns(*LEFT_OUT))
        for each in LEFT_OUT:
            (folder / each).mkdir()
        changed = program[:WINDOW_CLASS_AT] + new_class + program[end:]
        (folder / "Hike.exe").write_bytes(changed)
        print(f"Made {folder}")


def find_windows(process: int, title: str) -> list[int]:
    """Return the windows of a program whose title has this."""
    return [
        each
        for each in windows.list_windows()
        if windows.get_process(each) == process and title in windows.get_title(each)
    ]


def wait_for(process: int, title: str, count: int) -> list[int]:
    """Return its windows once there are this many, or those there are in the end."""
    end = time.monotonic() + 30
    while len(found := find_windows(process, title)) < count and time.monotonic() < end:
        time.sleep(0.5)
    return found


def start(target: Path | None, links: list[str]) -> None:
    """Open the copies and the videos, and place their windows."""
    FOLDER.mkdir(exist_ok=True)
    own = []
    for name, (left, top) in zip(COPIES, GAME_PLACES, strict=True) if target else ():
        folder = (target or Path()) / name
        game = subprocess.Popen(folder / "Hike.exe", cwd=folder)
        own.append(game.pid)
        for handle in wait_for(game.pid, GAME, 1):
            place(handle, left, top)
    if links:
        # The first one stays, and opens the windows of all the others.
        browser = subprocess.Popen([*BROWSER, links[0]])
        own.append(browser.pid)
        wait_for(browser.pid, YOUTUBE, 1)
        for link in links[1:]:
            subprocess.Popen([*BROWSER, link])
        opened = wait_for(browser.pid, YOUTUBE, len(links))
        # Fewer windows may have opened than there are places.
        for handle, (left, top) in zip(opened, VIDEO_PLACES, strict=False):
            place(handle, left, top, VIDEO_SIZE)
    OWN.write_text("\n".join(map(str, own)))
    print("Started programs", *own)


def find_browser() -> int:
    """Return the process of the Chrome that uses the test's profile, 0 if none.

    Every Chrome has a hidden window that is named after its profile.
    """
    hidden = user32.FindWindowExW(
        wintypes.HWND(HWND_MESSAGE), None, "Chrome_MessageWindow", str(PROFILE)
    )
    return windows.get_process(hidden) if hidden else 0


def close_browser(process: int) -> bool:
    """Close the test's Chrome as its user does; tell whether it has ended.

    Ended by force, it would ask at its next start whether to restore its pages.
    """
    if not process or process != find_browser():
        return False
    running = kernel32.OpenProcess(MAY_WAIT_FOR_IT, False, process)
    if not running:
        return False

    def close(handle: int, _: int) -> bool:
        # Minimized ones too. The others are hidden, and Chrome closes them itself.
        if windows.get_process(handle) == process and windows.is_visible(handle):
            user32.PostMessageW(handle, WM_CLOSE, 0, 0)
        return True

    try:
        user32.EnumWindows(windows.ENUM_PROC(close), 0)
        return kernel32.WaitForSingleObject(running, CLOSES_WITHIN) == 0
    finally:
        kernel32.CloseHandle(running)


def stop() -> None:
    """End every program that the test started, then delete the test's folder."""
    for process in own_programs():
        if close_browser(process):
            continue
        try:
            os.kill(process, signal.SIGTERM)
        except OSError:
            print(f"Program {process} has ended already.")
    OWN.unlink(missing_ok=True)
    delete_folder()


def delete_folder() -> None:
    """Delete the test's own folder, and nothing else.

    End with an error, saying why, if it is still there after a while.
    """
    end = time.monotonic() + DELETES_WITHIN
    while FOLDER.exists():
        try:
            shutil.rmtree(FOLDER)
        except OSError as error:
            if time.monotonic() >= end:
                raise SystemExit(f"Failed to delete {FOLDER}: {error}") from error
            time.sleep(0.5)
        else:
            print(f"Deleted {FOLDER}")


if __name__ == "__main__":
    windows.use_real_pixels()
    match sys.argv[1:]:
        case ["copy", game, target]:
            copy(Path(game), Path(target))
        case ["start", target, *links]:
            start(None if target == "-" else Path(target), links)
        case ["stop"]:
            stop()
        case _:
            raise SystemExit(__doc__)
