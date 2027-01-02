"""Know when the game is paused, and keep the game's own time.

The game stands still while its window is not in front, and while it shows one of four
messages: that it is paused, with the P key, or the questions whether to quit, with the
Esc key, whether to save, and whether to view the statistics. A league game never asks
to save, and goes straight to the main menu.

It also stands still on four screens that take the place of the field: the camera
screen, Game Settings, Detail Settings and the statistics.

Whether a video of a game is paused itself, the picture does not tell.
"""

import time
from enum import Enum, auto

from athc.scorebug.picture import Image, Picture, best_match, load_image

# Where the image of each message is, in game coordinates. The two halves of an image
# are compared one by one, as the picture's size may be a little off. Both match at 0.80
# and up, also when the size is 1 % off or in a bad stream. In two whole games nothing
# has more than 0.53, and the question about the statistics, which was measured on the
# test frames and clips, 0.41. The questions whether to quit and to save only differ in
# their left halves, which match each other at 0.68, so the best match counts. The image
# of the longest question leaves out its "(Y/N)", which a size that is a little off puts
# too far from its place.
MESSAGES = {
    "game_paused.png": (164, 39),
    "quit_question.png": (214, 215),
    "save_question.png": (210, 215),
    "statistics_question.png": (191, 216),
}
SLACK = 4
MIN_MESSAGE_MATCH = 0.68


class Message(Enum):
    """What the game says while it stands still, by the image of its words."""

    # "The game is paused. Press 'P' to continue."
    PAUSED = "game_paused.png"
    # "OK to quit the game? (Y/N)"
    QUIT = "quit_question.png"
    # "OK to save the game? (Y/N)", which only follows a Yes to quitting.
    SAVE = "save_question.png"
    # "OK to view game statistics? (Y/N)"
    STATISTICS = "statistics_question.png"


class GameScreen(Enum):
    """The game's own screens on which it stands still."""

    CAMERA = auto()
    # Game Settings and Detail Settings.
    SIDELINE_REPORT = auto()
    STATISTICS = auto()


# What tells each screen: an image, its place in game coordinates, and how well it must
# match there. A screen needs all of its images. The camera screen has two gray labels,
# Mode and What, which nothing shows through: yard lines alone can match one of them,
# at 0.66 on a play of 48W1. Both settings screens have the label SIDELINE REPORT, and
# the statistics the label STATS.
# The game draws its own mouse pointer over them, which must not end a screen. So an
# image is compared as a whole, and its limit is halfway between the lowest match with
# the pointer at its worst place and the highest on any other screen. Measured on the
# test frames and clips, with sizes a little off and in a bad stream:
#                       alone   with the pointer   anywhere else
#   Mode or What        0.76    0.68               0.43
#   SIDELINE REPORT     0.86    0.81               0.22
#   STATS               0.90    0.80               0.58
SCREENS = {
    GameScreen.CAMERA: (
        ("camera_mode.png", 175, 41, 0.56),
        ("camera_what.png", 175, 61, 0.56),
    ),
    GameScreen.SIDELINE_REPORT: (("sideline_report.png", 455, 28, 0.52),),
    GameScreen.STATISTICS: (("statistics.png", 523, 28, 0.69),),
}
# At the edges of the picture a size that is a little off moves them further than the
# messages in the middle.
SCREEN_SLACK = 8


class GameTime:
    """The time that goes by in the game: it stands still while the game is paused."""

    def __init__(self) -> None:
        self._held_at: float | None = None
        self._held_for = 0.0
        # When the last pause ended.
        self._went_on_at = float("-inf")

    @property
    def is_held(self) -> bool:
        """Tell whether the game is paused."""
        return self._held_at is not None

    def now(self, at: float | None = None) -> float:
        """Return the time in seconds, less every pause: that of this moment, or of the
        one at which a picture came. It never goes back behind a pause."""
        at = time.monotonic() if at is None else at
        if self._held_at is None:
            return max(at, self._went_on_at) - self._held_for
        return min(at, self._held_at) - self._held_for

    def hold(self, is_paused: bool) -> None:
        """Stop the time, or let it go on. Being told the same again changes nothing."""
        if is_paused == self.is_held:
            return
        now = time.monotonic()
        if self._held_at is None:
            self._held_at = now
        else:
            self._held_for += now - self._held_at
            self._held_at, self._went_on_at = None, now


def read_message(frame: Image, picture: Picture) -> Message | None:
    """Return the message with which the game stands still; None if there is none."""
    matches = {
        message: _match_message(frame, picture, message.value) for message in Message
    }
    best = max(matches, key=lambda message: matches[message])
    return best if matches[best] >= MIN_MESSAGE_MATCH else None


def _match_message(frame: Image, picture: Picture, name: str) -> float:
    """Return how well the weaker half of a message matches at its place."""
    image = load_image(name)
    x, y = MESSAGES[name]
    height, width = image.shape
    half = width // 2
    area = picture.cut(
        frame, x - SLACK, y - SLACK, width + 2 * SLACK, height + 2 * SLACK
    )
    return min(
        best_match(area[:, : half + 2 * SLACK], image[:, :half])[0],
        best_match(area[:, half:], image[:, half:])[0],
    )


def read_screen(frame: Image, picture: Picture) -> GameScreen | None:
    """Return the screen on which the game stands still; None if there is none."""
    for screen, images in SCREENS.items():
        if all(
            _match_label(frame, picture, name, x, y) >= least
            for name, x, y, least in images
        ):
            return screen
    return None


def _match_label(frame: Image, picture: Picture, name: str, x: int, y: int) -> float:
    """Return how well a label or button of a screen matches at its place."""
    image = load_image(name)
    height, width = image.shape
    area = picture.cut(
        frame,
        x - SCREEN_SLACK,
        y - SCREEN_SLACK,
        width + 2 * SCREEN_SLACK,
        height + 2 * SCREEN_SLACK,
    )
    return best_match(area, image)[0]
