"""The plain text style: the score as text only, drawn on top of the video."""

import numpy as np
from PIL import Image, ImageDraw

from athc.scorebug.display import OVERTIME, Display
from athc.scorebug.letters import (
    BOLD,
    EDGE_COLOR,
    SEMIBOLD,
    Letters,
    find_line_height,
    measure,
    write,
)
from athc.scorebug.picture import ABOVE, ON, Picture
from athc.scorebug.sheet import SCORE, Sheet
from athc.scorebug.windows import Rect

# Place on the picture, in game coordinates: the middle, top and full height of the
# score. It sits in the middle at the bottom, between the game clock and the play clock.
CENTER_X = 308
TOP = 416.75
HEIGHT = 56.25
# In pixels, for the smallest size in a tiny window.
LEAST_HEIGHT = 10
# How much of the height the first line takes. The second one is smaller.
FIRST_LINE = 0.6

TIMEOUTS = 3

# The average white of the networks: a pure one is too bright for the old game.
NAME_COLOR = "#f0f0f0"
POINTS_COLOR = "#ffd54a"
USED_COLOR = "#606060"
# A penalty is black on this.
FLAG_COLOR = "#ffe100"


def clock_text(display: Display) -> str:
    """Return the quarter and the time left, as far as they are known."""
    parts = []
    if display.quarter == OVERTIME:
        parts.append("OT")
    elif display.quarter is not None:
        parts.append(f"Q{display.quarter}")
    if display.seconds_left is not None:
        minutes, seconds = divmod(display.seconds_left, 60)
        parts.append(f"{minutes}:{seconds:02}")
    return "  ".join(parts)


def find_height(size: float, scale: float) -> int:
    """Return how many pixels high the score is on the screen, at this size."""
    return max(round(HEIGHT * size * scale), LEAST_HEIGHT)


class Overlay:
    """The score as text with a dark edge, drawn in the one window over the picture."""

    # Seconds that a new third down stands alone, before its distance comes. It is there
    # at once, as a text without a bar has no box that could change.
    alone_for = 1.0
    # Whether an animation runs: it has none.
    is_changing = False

    def __init__(self, size: float = 1.0, *, sheet: Sheet) -> None:
        self.change(size)
        # The window that it is drawn in, which is not its own.
        self.sheet = sheet
        self.handle = sheet.handle
        # The texts that it last drew, and the picture with them and with the shapes:
        # red, green, blue and alpha.
        self.drawn: list[Letters] = []
        self._picture = np.zeros((1, 1, 4), np.uint8)
        self._shown: tuple[Display, int] | None = None
        # Whether it is drawn.
        self.visible = False

    def change(self, size: float, edge: str = ON) -> None:
        """Take another size or place, from the next time it is shown."""
        self.size = size
        # On the picture, its lower edge stays in place whatever the size.
        self.top = TOP + HEIGHT - HEIGHT * size
        # Beside the picture, the middle is as far to the right.
        self.middle = CENTER_X, self.top + HEIGHT * size / 2
        self.move_to(edge)

    def move_to(self, edge: str) -> None:
        """Go above the picture, on it or under it, from the next time it is shown."""
        self.edge = edge

    def needs(self, window: Rect, picture: Picture, edge: str) -> Rect:
        """Return the rectangle that the score takes above the picture or under it.

        It is as wide as the score that was drawn last.
        """
        height, width = self._find_height(picture), self._picture.shape[1]
        middle = window.left + picture.left + self.middle[0] * picture.scale
        line = round(window.top + picture.find_edge(edge))
        top = line - height if edge == ABOVE else line
        return Rect(round(middle - width / 2), top, width, height)

    def _find_height(self, picture: Picture) -> int:
        """Return how many pixels high the score is on the screen."""
        return find_height(self.size, picture.scale)

    def area(
        self,
        display: Display,
        window: Rect,
        picture: Picture,
        cut_at: float | None = None,
    ) -> Rect:
        """Return the rectangle on the screen that `show` takes for the same."""
        height = self._find_height(picture)
        if self._shown != (display, height):
            self._draw(display, height)
            # Only now: after an error, the next try must draw again.
            self._shown = display, height
        if self.edge == ON:
            width = self._picture.shape[1]
            middle = window.left + picture.left + self.middle[0] * picture.scale
            x = round(middle - width / 2)
            y = round(window.top + picture.top + self.top * picture.scale)
        else:
            beside = self.needs(window, picture, self.edge)
            x, y, width = beside.left, beside.top, beside.width
        if cut_at is not None:
            # The picture starts at the left, so a narrower one has lost its end.
            end = round(window.left + picture.left + cut_at * picture.scale)
            width = min(width, end - x)
        return Rect(x, y, width, height)

    def body_area(
        self,
        display: Display,
        window: Rect,
        picture: Picture,
        cut_at: float | None = None,
    ) -> Rect:
        """Return the part of that rectangle that another window must not cover: all."""
        return self.area(display, window, picture, cut_at)

    def show(
        self,
        display: Display,
        window: Rect,
        picture: Picture,
        cut_at: float | None = None,
        opacity: float = 1.0,
    ) -> None:
        """Show the score over the picture inside the given window.

        Nothing is shown from the column `cut_at` on, in game coordinates. The game
        shows through at an opacity below 1.
        """
        area, whole = self.area(display, window, picture, cut_at), self._picture
        # The same picture as long as nothing is cut off, which the sheet then knows
        # at a glance.
        is_whole = area.width >= whole.shape[1]
        shown = whole if is_whole else whole[:, : max(area.width, 0)]
        self.visible = True
        self.sheet.draw(SCORE, shown, area.left, area.top, opacity)

    def hide(self) -> None:
        """Draw nothing any more. The window stays, and is painted empty."""
        # Only its own drawing goes: by now a bar may be drawn in its place.
        if self.visible:
            self.visible = False
            self.sheet.draw(SCORE, None)

    def close(self) -> None:
        """End its work for good. The window is not its own, and stays."""
        self.visible = False

    def _draw(self, display: Display, height: int) -> None:
        line = round(height * FIRST_LINE)
        # The fonts' sizes are in pixels.
        name = SEMIBOLD, round(line * 0.6)
        points = BOLD, round(line * 0.75)
        clock = SEMIBOLD, round(line * 0.5)
        edge = max(round(line / 15), 1)
        gap = round(line * 0.35)
        margin = 2 * edge  # letters may lean a little out of their place
        size = round(line * 0.34)
        step = round(size * 1.25)
        row = step * (TIMEOUTS - 1) + size
        situation = "    ".join(filter(None, (clock_text(display), display.down_text)))
        first_line = (
            (display.away_name, NAME_COLOR, name, gap),
            (str(display.away_points), POINTS_COLOR, points, 2 * gap),
            (display.home_name, NAME_COLOR, name, gap),
            (str(display.home_points), POINTS_COLOR, points, 0),
        )
        wide = sum(measure(*font, text) + space for text, _, font, space in first_line)
        below = measure(*clock, situation)
        # The timeouts sit on both sides of the second line.
        width = max(wide, below + 2 * (row + gap)) + 2 * margin
        image = Image.new("RGBA", (width, height))
        draw, texts = ImageDraw.Draw(image), []
        x = (width - wide) // 2
        for text, color, font, space in first_line:
            texts.append(Letters(text, x, line // 2, color, *font, edge))
            x += measure(*font, text) + space
        middle = (line + height) // 2 - edge
        left = (width - below) // 2
        if display.flag:
            # A penalty that ends where the line does, on a yellow box.
            flag_left = left + below - measure(*clock, display.down_text)
            half = round(find_line_height(*clock) * 0.42)
            box = flag_left - 4 * edge, middle - half, left + below + 4 * edge - 1
            draw.rectangle((*box, middle + half - 1), fill=FLAG_COLOR)
            flag = display.down_text, flag_left, middle, EDGE_COLOR
            texts.append(Letters(*flag, *clock, 0))
            situation = situation.removesuffix(display.down_text)
        texts.append(Letters(situation, left, middle, NAME_COLOR, *clock, edge))
        for each in texts:
            write(image, each)
        # The visitors' timeouts on the left, the home team's on the right.
        for x, timeouts in (
            (margin, display.away_timeouts),
            (width - margin - row, display.home_timeouts),
        ):
            _draw_timeouts(draw, x, middle, timeouts, size, step, edge)
        self.drawn, self._picture = texts, np.asarray(image)


def _draw_timeouts(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    left: int | None,
    size: int,
    step: int,
    edge: int,
) -> None:
    """Draw a dot for each timeout: bright if it is left, dark if it is used."""
    if left is None:
        return
    # The dark edge lies on the dot's outline, half of it outside.
    out = edge // 2
    for number in range(TIMEOUTS):
        dot, top = x + number * step, y - size // 2
        draw.ellipse(
            (dot - out, top - out, dot + size + out, top + size + out),
            fill=POINTS_COLOR if number < left else USED_COLOR,
            outline=EDGE_COLOR,
            width=edge,
        )
