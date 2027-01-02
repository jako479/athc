"""A touchdown graphic in place of a bar, from its first picture to its last."""

from math import ceil

import numpy as np

from athc.scorebug.bars import Bar, bar_rows, find_scale
from athc.scorebug.display import Display, Touchdown
from athc.scorebug.touchdown import cbs, espn, fox, nbc, netflix, prime, world
from athc.scorebug.touchdown.parts import Graphic, Room, Scene
from athc.scorebug.windows import Rect

# By the plate, so that the league's version of a bar has the one of its network.
GRAPHICS: dict[str, Graphic] = {
    "cbs": cbs.GRAPHIC,
    "fox": fox.GRAPHIC,
    "nbc": nbc.GRAPHIC,
    "prime": prime.GRAPHIC,
    "espn": espn.GRAPHIC,
    "netflix": netflix.GRAPHIC,
    "world": world.GRAPHIC,
}


def rows_beyond(bar: Bar, width: int) -> tuple[int, int]:
    """Return how many rows of pixels a graphic needs above and below such a bar."""
    graphic = GRAPHICS[bar.plate]
    scale = find_scale(bar, width)
    return ceil(graphic.rise * scale), ceil(graphic.sink * scale)


class Show:
    """The graphic of one touchdown. It runs once, and then the bar is back."""

    def __init__(
        self,
        bar: Bar,
        width: int,
        art: str,
        touchdown: Touchdown,
        old: np.ndarray,
    ) -> None:
        self.bar, self.width, self.art = bar, width, art
        self.graphic = GRAPHICS[bar.plate]
        # What is known of it by now: the scorer's name can come later.
        self.touchdown = touchdown
        self.old = old
        # When its first picture was there, None before that.
        self.since: float | None = None

    def is_over(self, now: float) -> bool:
        """Tell whether the bar is back."""
        return self._find_seconds(now) >= self.graphic.lasts

    def begin(self, now: float) -> None:
        """Let the time run from now on, if it does not already.

        Its first picture takes the longest, and would skip the next ones otherwise.
        """
        if self.since is None:
            self.since = now

    def _find_seconds(self, now: float) -> float:
        """Return for how long it runs."""
        return 0 if self.since is None else max(now - self.since, 0)

    def find_area(self, place: Rect, left: int, right: int) -> Rect:
        """Return the rectangle that it takes on the screen.

        That is as wide as the game's picture, which goes from left to right, around
        the place of the bar itself.
        """
        above, below = rows_beyond(self.bar, self.width)
        left, right = min(left, place.left), max(right, place.left + place.width)
        rows = bar_rows(self.bar, self.width)
        return Rect(left, place.top - above, right - left, above + rows + below)

    def paint(
        self,
        display: Display,
        new: np.ndarray,
        area: Rect,
        left: int,
        now: float,
    ) -> np.ndarray:
        """Return the picture for that rectangle, with the bar from this column on."""
        above, _ = rows_beyond(self.bar, self.width)
        room = Room(area.width, area.height, left - area.left, above)
        return self.graphic.paint(
            Scene(
                self.bar,
                self.width,
                self.art,
                room,
                display,
                self.touchdown,
                self.old,
                new,
                self._find_seconds(now),
            )
        )
