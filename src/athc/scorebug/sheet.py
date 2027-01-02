"""The one see-through window over a watched window, in which everything is drawn.

It covers the game's picture and the room above it and under it, stays on the screen
from when it first has a place, and is painted empty where nothing shows. So a recorder
such as OBS can take it as one source, at one place, whatever the style and wherever
the score bug is.
"""

import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from math import ceil

import cv2
import numpy as np

from athc.scorebug import windows
from athc.scorebug.bars import BARS, bar_rows, find_scale, last_row_above, straight_rows
from athc.scorebug.look import BASIC, MOST, Look
from athc.scorebug.picture import ABOVE, GAME_WIDTH, Picture
from athc.scorebug.sources import OUR_WINDOW
from athc.scorebug.windows import Rect, Surface

# What is drawn in it, in this order: the notice lies on top.
SCORE, NOTICE = "score", "notice"
LAYERS = (SCORE, NOTICE)
# By this name a recorder finds the window.
TITLE = OUR_WINDOW
# In game coordinates: how far the window reaches out of the picture at each side. A
# network style is never wider than the picture, but the plain text can be, with the
# longest names at the largest size.
ROOM_BESIDE = 5


@lru_cache(maxsize=64)
def find_room_under(scale: float) -> int:
    """How many pixels the tallest style takes under the picture at the largest size.

    With one pixel more, as the picture's end and the sheet's are rounded apart.
    """
    # Only here: both draw into a sheet, so they need this module before it needs them.
    from athc.scorebug.bar_overlay import find_width
    from athc.scorebug.overlay import find_height
    from athc.scorebug.touchdown.show import rows_beyond

    rooms = [find_height(Look(BASIC, MOST).share, scale)]
    for style, bar in BARS.items():
        width = find_width(min(bar.width * Look(style, MOST).share, GAME_WIDTH), scale)
        # What is above its straight upper edge hangs over the picture. A bar that
        # stays apart from the picture is that much further down.
        _, below = rows_beyond(bar, width)
        upper, _ = straight_rows(bar, width)
        rooms.append(bar.apart + bar_rows(bar, width) - upper + below)
    return max(rooms) + 1


@lru_cache(maxsize=64)
def find_room_above(scale: float) -> int:
    """How many pixels the tallest style takes above the picture at the largest size.

    With what a two-point play, a flag or a touchdown has above a bar: it needs no room
    on the screen, but it is drawn. And with one pixel more, as the picture's start and
    the sheet's are rounded apart.
    """
    # Only here: both draw into a sheet, so they need this module before it needs them.
    from athc.scorebug.bar_overlay import find_width
    from athc.scorebug.overlay import find_height
    from athc.scorebug.penalty.show import rows_above
    from athc.scorebug.touchdown.show import rows_beyond

    rooms = [find_height(Look(BASIC, MOST).share, scale)]
    for style, bar in BARS.items():
        width = find_width(min(bar.width * Look(style, MOST).share, GAME_WIDTH), scale)
        tab = bar.two_point_tab
        above = 0 if tab is None else ceil(tab.rise * find_scale(bar, width))
        above = max(above, rows_above(bar, width), rows_beyond(bar, width)[0])
        # What is below the row that ends on the picture's edge hangs over the picture.
        # A bar that stays apart from the picture is that much further up.
        rooms.append(bar.apart + last_row_above(bar, width) + above)
    return max(rooms) + 1


def find_area(window: Rect, picture: Picture) -> Rect:
    """Where the sheet is on the screen: the picture, and the room at its sides, above
    it and under it."""
    scale = picture.scale
    # From the room above the picture without its title bar, where the score bug is
    # above it, down to the room under the picture.
    top = round(window.top + picture.find_edge(ABOVE)) - find_room_above(scale)
    bottom = round(window.top + picture.top) + round(picture.end * scale)
    return Rect(
        round(window.left + picture.left - ROOM_BESIDE * scale),
        top,
        round((GAME_WIDTH + 2 * ROOM_BESIDE) * scale),
        bottom + find_room_under(scale) - top,
    )


@dataclass(frozen=True, eq=False)
class _Layer:
    """A picture, in red, green, blue and alpha, and where it is in the sheet: by the
    sheet's own corner, so that it goes with the sheet."""

    picture: np.ndarray
    left: int
    top: int
    opacity: float

    @property
    def rect(self) -> Rect:
        height, width = self.picture.shape[:2]
        return Rect(self.left, self.top, width, height)


def _join(first: Rect | None, second: Rect | None) -> Rect | None:
    """Return the smallest rectangle that holds both."""
    if first is None or second is None:
        return first or second
    left, top = min(first.left, second.left), min(first.top, second.top)
    right = max(first.left + first.width, second.left + second.width)
    bottom = max(first.top + first.height, second.top + second.height)
    return Rect(left, top, right - left, bottom - top)


def _cut(rect: Rect | None, to: Rect) -> Rect | None:
    """Return the part of a rectangle that lies in another one, None if nothing does."""
    if rect is None:
        return None
    left, top = max(rect.left, to.left), max(rect.top, to.top)
    right = min(rect.left + rect.width, to.left + to.width)
    bottom = min(rect.top + rect.height, to.top + to.height)
    if left >= right or top >= bottom:
        return None
    return Rect(left, top, right - left, bottom - top)


def _find_change(before: _Layer | None, now: _Layer | None) -> Rect | None:
    """Return the smallest rectangle with all that differs between two states of a
    layer, None if they show the same."""
    if before is None:
        return None if now is None else now.rect
    if now is None:
        return before.rect
    if before.rect != now.rect or before.opacity != now.opacity:
        return _join(before.rect, now.rect)
    if before.picture is now.picture:
        return None
    # Each pixel as one number, which is much faster to compare.
    one, other = (each.picture.view(np.uint32)[..., 0] for each in (before, now))
    differs = one != other
    rows, columns = (
        np.flatnonzero(differs.any(axis=1)),
        np.flatnonzero(differs.any(axis=0)),
    )
    if not rows.size:
        return None
    left, top = now.left + int(columns[0]), now.top + int(rows[0])
    return Rect(
        left, top, int(columns[-1] - columns[0]) + 1, int(rows[-1] - rows[0]) + 1
    )


def _lay(pixels: np.ndarray, layer: _Layer, part: Rect) -> None:
    """Lay a layer onto this part of the sheet's pixels, which Windows wants as blue,
    green, red and alpha, with the colors times the alpha."""
    over = _cut(layer.rect, part)
    if over is None or not round(255 * layer.opacity):
        return
    right, bottom = over.left + over.width, over.top + over.height
    source = layer.picture[
        over.top - layer.top : bottom - layer.top,
        over.left - layer.left : right - layer.left,
    ]
    into = pixels[over.top : bottom, over.left : right]
    # OpenCV does this many times faster than numpy, which counts for a graphic that is
    # as wide as the picture.
    strong = cv2.cvtColor(source, cv2.COLOR_RGBA2mRGBA)
    strong = cv2.cvtColor(strong, cv2.COLOR_RGBA2BGRA)
    if layer.opacity < 1:
        strong = cv2.convertScaleAbs(strong, alpha=layer.opacity)
    left = cv2.merge([cv2.bitwise_not(cv2.extractChannel(strong, 3))] * 4)
    into[:] = cv2.add(cv2.multiply(into, left, scale=1 / 255), strong)


class Sheet:
    """One see-through window over a picture, in which everything is drawn.

    It has no border, is always on top, lets every click through and never takes the
    focus. Without a parent it starts a Tk of its own, which on Windows can fail right
    after another one.

    It moves by itself, unless it has someone to tell where it is to be: then that one
    moves it, as what follows the window it lies over does.
    """

    def __init__(
        self,
        parent: tk.Misc | None = None,
        on_put: Callable[[Rect], None] | None = None,
    ) -> None:
        self._on_put = on_put
        self.root = tk.Tk() if parent is None else tk.Toplevel(parent)
        self.root.withdraw()
        self.root.title(TITLE)
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.update_idletasks()
        self.handle: int = windows.user32.GetAncestor(
            self.root.winfo_id(), windows.GA_ROOT
        )
        windows.let_clicks_through(self.handle)
        # Where it is on the screen; None until it is first put somewhere.
        self.area: Rect | None = None
        self._surface: Surface | None = None
        # What each layer is to show, and what it showed when Windows last took the
        # picture.
        self._wanted: dict[str, _Layer | None] = dict.fromkeys(LAYERS)
        self._painted: dict[str, _Layer | None] = dict.fromkeys(LAYERS)
        # Whether Windows has nothing of the picture yet, and the part that it refused.
        self._is_new = True
        self._refused: Rect | None = None

    def put(self, area: Rect) -> None:
        """Be there on the screen. The first time, come onto the screen for good."""
        before = self.area
        if area == before:
            return
        is_as_large = before is not None and (before.width, before.height) == (
            area.width,
            area.height,
        )
        if not is_as_large:
            self._take_size(area)
        # Only now: a size that Windows gave no picture for is asked for again.
        self.area = area
        if before is None:
            # Empty first, so that nothing else ever shows in it.
            self.paint()
            self.root.deiconify()
            self.root.attributes("-topmost", True)
        if self._on_put is not None:
            self._on_put(area)
        elif is_as_large:
            windows.move(self.handle, area.left, area.top)

    def _take_size(self, area: Rect) -> None:
        """Start a new picture of this size, which is then painted as a whole."""
        width, height = max(area.width, 1), max(area.height, 1)
        # The new one first, so that the old one is still there if there is none.
        surface = Surface(width, height)
        if self._surface is not None:
            self._surface.close()
        self._surface = surface
        self._is_new, self._refused = True, None
        # Tk has to know of it, or it gives the window its own size back. At once, as
        # a place that it sets later could be an old one by then.
        self.root.geometry(f"{width}x{height}+{area.left}+{area.top}")
        self.root.update_idletasks()

    def draw(
        self,
        layer: str,
        picture: np.ndarray | None,
        left: int = 0,
        top: int = 0,
        opacity: float = 1.0,
    ) -> None:
        """Have this layer show the picture at this place on the screen; None for
        nothing.

        The picture is in red, green, blue and alpha, and must not change afterwards.
        Nothing shows before the sheet has a place.
        """
        if picture is None or self.area is None or not picture.size:
            self._wanted[layer] = None
            return
        corner = left - self.area.left, top - self.area.top
        self._wanted[layer] = _Layer(picture, *corner, opacity)

    def paint(self) -> None:
        """Hand Windows what changed since the last time, if anything did."""
        surface = self._surface
        if surface is None:
            return
        whole = Rect(0, 0, surface.width, surface.height)
        changed = whole if self._is_new else self._refused
        if not self._is_new:
            for name in LAYERS:
                change = _find_change(self._painted[name], self._wanted[name])
                changed = _join(changed, _cut(change, whole))
        self._painted = dict(self._wanted)
        if changed is None:
            return
        part = surface.pixels[
            changed.top : changed.top + changed.height,
            changed.left : changed.left + changed.width,
        ]
        part[...] = 0
        for name in LAYERS:
            layer = self._wanted[name]
            if layer is not None:
                _lay(surface.pixels, layer, changed)
        if surface.show(self.handle, None if self._is_new else changed):
            self._is_new, self._refused = False, None
        else:
            # The next time again, with whatever is new by then.
            self._refused = changed

    def close(self) -> None:
        """Remove the window for good."""
        if self._surface is not None:
            self._surface.close()
            self._surface = None
        self.root.destroy()
