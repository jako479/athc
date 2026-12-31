"""The game's own window: where its picture is comes from the window, not from a search.

The score, the clocks and everything else are read from the pictures of the window, as
in a video.
"""

import threading
from collections.abc import Callable

from athc.scorebug import windows
from athc.scorebug.picture import Image, Picture
from athc.scorebug.sources import GAME, whats_on
from athc.scorebug.video.watcher import CHECK_EVERY, Watcher
from athc.scorebug.windows import Rect

PROGRAM = "Hike.exe"

# Where the game picture is: its size, and how far it reaches out of the window's
# drawing area at the left and at the top, for one that is this high.
CLIENT_HEIGHT = 480
SCALE = 1.04865
LEFT, TOP = 2.968, 21.694
# The screen that the game was made for. On one of this size the game fills it, whatever
# its window says, and its taskbar cuts the game off.
SMALL_SCREEN = (640, 480)
# Seconds between looks at the window's drawing area and its screen while the window
# stays where it is: the game's change to full screen comes without a new place.
WINDOW_EVERY = 1.0


def is_game_itself(handle: int) -> bool:
    """Tell whether a window is the game's own: by its title and by its program."""
    if whats_on(handle) != GAME:
        return False
    return windows.get_program(handle).lower() == PROGRAM.lower()


def find_place(window: Rect, client: Rect) -> Picture:
    """Return where the game picture is in a window, by the area the window draws in."""
    # Never smaller than its real size: a drawing area that is lower is one that the
    # screen cuts off, not a small one.
    larger = max(client.height / CLIENT_HEIGHT, 1.0)
    return Picture(
        client.left - window.left - LEFT * larger,
        client.top - window.top - TOP * larger,
        SCALE * larger,
        # The frame below the drawing area is thinner here than in a video.
        (TOP + CLIENT_HEIGHT) / SCALE,
    )


def has_its_screen_alone(client: Rect) -> bool:
    """Tell whether the game leaves no room beside its picture on its screen: in full
    screen, where its drawing area fills the screen, and on the small screen."""
    middle = client.left + client.width // 2, client.top + client.height // 2
    screen = windows.get_screen(*middle)
    if screen is None:
        return False
    if (screen.width, screen.height) == SMALL_SCREEN:
        return True
    return (
        client.left <= screen.left
        and client.top <= screen.top
        and client.left + client.width >= screen.left + screen.width
        and client.top + client.height >= screen.top + screen.height
    )


class OwnWindowWatcher(Watcher):
    """Reads the game in its own window, whose place the window itself tells."""

    def __init__(self, handle: int, find_window: Callable[[int], Rect | None]) -> None:
        super().__init__()
        self._handle = handle
        # Tells where the window is, None while it is minimized: as Windows' events
        # have it, so that it is not asked for at every look.
        self._find_window = find_window
        # Where the window was when its drawing area was last asked for, and when that
        # is due again.
        self._seen: Rect | None = None
        self._ask_at = float("-inf")
        # Whether the score bug may go beside the picture, if there is room: not in
        # full screen and not on the small screen, where a second screen could have
        # room but the game's own has none.
        self.beside_allowed = True
        # The app's loop and the capture both ask about the window, one at a time.
        self._asking = threading.Lock()

    def look_at_window(self, now: float) -> None:
        """Find where the game picture is, and whether it leaves room beside it.

        Only when the window is somewhere else or has another size, and now and then.
        """
        seen = self._find_window(self._handle)
        if seen == self._seen and now < self._ask_at:
            return
        self._seen, self._ask_at = seen, now + WINDOW_EVERY
        self._ask_about_window()

    def _ask_about_window(self) -> None:
        """Work out the picture's place from the window as it is right now."""
        with self._asking:
            # Both from Windows, one right after the other. What was seen only says
            # that the window moved: while it is dragged it is a step behind already,
            # and the picture's place in its window comes from the two together.
            window = windows.get_rect(self._handle)
            client = windows.get_client(self._handle)
            # There is none while the window is minimized.
            picture = None
            if window is not None and client is not None:
                picture = find_place(window, client)
            with self._lock:
                if picture != self.picture:
                    # What was read at the other place tells nothing of this one.
                    self._forget_pause()
                    self._looked_away = True
                self.picture = picture
            self.beside_allowed = client is None or not has_its_screen_alone(client)

    def _find_place(self, frame: Image) -> Picture | None:
        """Return the place that the window tells. No frame is searched for it."""
        size = frame.shape[:2]
        if size != self._size:
            # The window is not as it was when it was last asked about.
            self._size = size
            self._ask_about_window()
        return self.picture

    def _check_place(self, frame: Image, picture: Picture, is_seen: bool) -> None:
        """Do nothing: the window tells it when the picture moves."""

    def _search_once(self) -> None:
        """Only wait: there is nothing to search for."""
        self.closed.wait(CHECK_EVERY)
