"""A short text over the game, about a change that may not show by itself.

It looks like the messages of the mpv player, only smaller: white letters with a thin
black edge, in the top left corner of the field.
"""

import numpy as np
from PIL import Image

from athc.scorebug.letters import ARIAL, Letters, find_line_height, measure, write
from athc.scorebug.picture import FIELD_TOP, Picture
from athc.scorebug.sheet import NOTICE, Sheet
from athc.scorebug.windows import Rect

# How high the letters are, in game coordinates. mpv's are 30 on a video 720 high,
# which is 20 here: too big beside the score.
SIZE = 14
# As mpv has them for its letters of 30: 16 away from the corner, and an edge of 1.65.
MARGIN = SIZE * 16 / 30
OUTLINE = 1.65 / 30
# What mpv's "sans-serif" is on Windows.
FONT = ARIAL
COLOR = "#ffffff"
# In pixels, for a tiny window.
LEAST_SIZE = 8


class Notice:
    """A line of text with a dark edge, drawn in the one window over the picture."""

    def __init__(self, *, sheet: Sheet) -> None:
        # The window that it is drawn in, which is not its own.
        self.sheet = sheet
        self.handle = sheet.handle
        # The text that it last drew, and the picture with it: red, green, blue and
        # alpha.
        self.drawn: list[Letters] = []
        self._picture = np.zeros((1, 1, 4), np.uint8)
        self._shown: tuple[str, int] | None = None
        # Whether it is drawn.
        self.visible = False

    def show(self, text: str, window: Rect, picture: Picture) -> None:
        """Show the text over the picture inside the given window."""
        size = max(round(SIZE * picture.scale), LEAST_SIZE)
        if self._shown != (text, size):
            self._draw(text, size)
            # Only now: after an error, the next try must draw again.
            self._shown = text, size
        x = round(window.left + picture.left + MARGIN * picture.scale)
        # Below the title bar of the game, which is part of the picture.
        y = round(window.top + picture.top + (FIELD_TOP + MARGIN) * picture.scale)
        self.visible = True
        self.sheet.draw(NOTICE, self._picture, x, y)

    def hide(self) -> None:
        """Draw nothing any more. The window stays, and is painted empty."""
        if self.visible:
            self.visible = False
            self.sheet.draw(NOTICE, None)

    def close(self) -> None:
        """End its work for good. The window is not its own, and stays."""
        self.visible = False

    def _draw(self, text: str, size: int) -> None:
        edge = max(round(size * OUTLINE), 1)
        margin = 2 * edge  # letters may lean a little out of their place
        width = measure(FONT, size, text) + 2 * margin
        height = find_line_height(FONT, size) + 2 * edge
        image = Image.new("RGBA", (width, height))
        letters = Letters(text, margin, height // 2, COLOR, FONT, size, edge)
        write(image, letters)
        self.drawn, self._picture = [letters], np.asarray(image)
