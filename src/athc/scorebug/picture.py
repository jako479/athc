"""Where the game picture sits in the captured window, and how to cut from it.

Everything that reads the game works in "game coordinates": the picture scaled to
616 x 480, which is the size of the recordings the reader was built from.
"""

from dataclasses import dataclass
from functools import cache
from importlib.resources import files

import cv2
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

GAME_WIDTH = 616
GAME_HEIGHT = 480
# The game draws 640 x 480 pixels of its own, and the recordings made them smaller. How
# many of them one unit of game coordinates is, and how far the picture reaches out of
# them at the left and at the top.
CLIENT_SCALE = 1.04865
CLIENT_LEFT, CLIENT_TOP = 2.968, 21.694
# Where the title bar of the game's window ends.
FIELD_TOP = 21
# Where the score bug can be, from the top down: right above the picture without its
# title bar, on it, or right under it. In the file with the look used last they have
# these words: the first two are from when both were on the picture.
ABOVE, ON, UNDER = "top", "bottom", "under"
PLACES = (ABOVE, ON, UNDER)
# When only a part of an image is compared, its darkest and its brightest pixel in the
# area must be this many shades of gray apart.
MIN_CONTRAST = 8

Image = np.ndarray


@cache
def load_image(name: str) -> Image:
    """Load one of the package's grayscale reference images."""
    data = files("athc.scorebug").joinpath("images", name).read_bytes()
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise ValueError(f"unreadable image: {name}")
    return image


def to_gray(image: Image) -> Image:
    """Convert a BGR or BGRA image to grayscale; pass grayscale through."""
    if image.ndim == 2:
        return image
    code = cv2.COLOR_BGRA2GRAY if image.shape[2] == 4 else cv2.COLOR_BGR2GRAY
    return cv2.cvtColor(image, code)


def best_match(area: Image, template: Image) -> tuple[float, int, int]:
    """Return the best match score of template in area, and its x and y."""
    if area.shape[0] < template.shape[0] or area.shape[1] < template.shape[1]:
        return 0.0, 0, 0
    result = cv2.matchTemplate(area, template, cv2.TM_CCOEFF_NORMED)
    _, score, _, (x, y) = cv2.minMaxLoc(result)
    return float(score), int(x), int(y)


def match_part(area: Image, template: Image, part: Image) -> Image:
    """Return how well a part of the template matches at each place in the area.

    The part is True for the pixels of the template that are compared.
    """
    if area.shape[0] < template.shape[0] or area.shape[1] < template.shape[1]:
        return np.zeros((1, 1), np.float32)
    seen = sliding_window_view(area, template.shape)[..., part].astype(np.float32)
    wanted = template[part].astype(np.float32)
    seen -= seen.mean(axis=-1, keepdims=True)
    wanted -= wanted.mean()
    spread = np.sqrt((seen * seen).sum(axis=-1) * (wanted * wanted).sum())
    alike = (seen * wanted).sum(axis=-1) / np.maximum(spread, 1)
    # The score does not care how strong the contrast is. So a nearly even area, such as
    # a black screen that is one shade lighter at the bottom, would match by chance.
    contrast = seen.max(axis=-1) - seen.min(axis=-1)
    return np.where(contrast >= MIN_CONTRAST, alike, 0).astype(np.float32)


@dataclass(frozen=True)
class Picture:
    """The game picture's top-left corner and scale, in captured-window pixels."""

    left: float
    top: float
    scale: float
    # The row where it ends, in game coordinates. A video shows all of it, and with it
    # the lower frame of the game's window.
    end: float = GAME_HEIGHT
    # How many times as wide as high its pixels are. Only the results of a play need it
    # that exactly: it was 0.997 to 1.006 in videos of all sizes.
    stretch: float = 1.0

    def find_edge(self, place: str) -> float:
        """Return where the picture starts below its title bar, for a score above it, or
        where it ends, for one under it: in captured-window pixels."""
        return self.top + (FIELD_TOP if place == ABOVE else self.end) * self.scale

    def in_game_pixels(self) -> "Picture":
        """Return the same place where one unit is one of the game's own 640 x 480
        pixels, for what is as sharp as the game draws it."""
        scale = self.scale / CLIENT_SCALE
        return Picture(
            self.left + CLIENT_LEFT * scale * self.stretch,
            self.top + CLIENT_TOP * scale,
            scale,
            self.end * CLIENT_SCALE - CLIENT_TOP,
            self.stretch,
        )

    def cut(self, frame: Image, x: int, y: int, width: int, height: int) -> Image:
        """Cut an area given in game coordinates, resized to game scale, in gray.

        Parts outside the frame come back black.
        """
        part, move = self._find_part(frame, x, y, width, height)
        if part.size == 0:
            return np.zeros((height, width), np.uint8)
        # Sampling at the exact centers undoes the player's smooth enlargement. With
        # little or no enlargement, cubic sampling keeps the thin digits sharper.
        method = cv2.INTER_CUBIC if self.scale < 1.25 else cv2.INTER_LINEAR
        return cv2.warpAffine(
            to_gray(part),
            move,
            (width, height),
            flags=method | cv2.WARP_INVERSE_MAP,
        )

    def cut_color(self, frame: Image, x: int, y: int, width: int, height: int) -> Image:
        """Cut an area as `cut` does, but in blue, green and red.

        The sampling is always linear: the letters of a play's results were trained with
        that.
        """
        part, move = self._find_part(frame, x, y, width, height)
        if part.size == 0:
            return np.zeros((height, width, 3), np.uint8)
        if part.shape[2] == 4:
            part = cv2.cvtColor(part, cv2.COLOR_BGRA2BGR)
        flags = cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP
        return cv2.warpAffine(part, move, (width, height), flags=flags)

    def _find_part(
        self, frame: Image, x: int, y: int, width: int, height: int
    ) -> tuple[Image, Image]:
        """Return the part of the frame that an area is on, with a spare border, and
        where in it each pixel of the area is, as a matrix. The part may be empty."""
        wide = self.scale * self.stretch
        x0 = self.left + (x + 0.5) * wide - 0.5
        y0 = self.top + (y + 0.5) * self.scale - 0.5
        left = min(max(int(x0) - 2, 0), frame.shape[1])
        top = min(max(int(y0) - 2, 0), frame.shape[0])
        right = max(int(x0 + width * wide) + 3, left)
        bottom = max(int(y0 + height * self.scale) + 3, top)
        move = np.array([[wide, 0, x0 - left], [0, self.scale, y0 - top]], np.float32)
        return frame[top:bottom, left:right], move
