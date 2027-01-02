"""What the networks' field goal tabs share: when each part came, and what it is
painted on.

Places are in pixels of the bar's plate, as everywhere; above the bar and left of it
they are negative.
"""

from collections.abc import Callable
from dataclasses import dataclass
from math import ceil

import numpy as np

from athc.scorebug.bars import Bar, bar_rows, find_scale, paint_sides
from athc.scorebug.changes import Table
from athc.scorebug.colors import Paint
from athc.scorebug.display import Display, FieldGoal, Wind
from athc.scorebug.penalty.parts import Board


@dataclass(frozen=True)
class Times:
    """For how many seconds something has been there, and has been going away.

    None if it is not there, or does not go.
    """

    since: float | None = None
    leaves: float | None = None


@dataclass(frozen=True)
class Stage:
    """All that a network's field goal is painted with."""

    bar: Bar
    width: int
    art: str
    display: Display
    # The last that was known of both, also while they go away.
    field_goal: FieldGoal
    wind: Wind
    tab: Times
    blows: Times
    # The bar as it is now, with what is above it, if there is something.
    now: np.ndarray
    # How much is free on each side of the bar, at most as much as the network's own tab
    # reaches out. Ours can be larger in the picture than the network's, up to all of
    # its width.
    room: float
    # The bar without what has to make room, if the network asked for it.
    bare: np.ndarray | None = None

    @property
    def scale(self) -> float:
        """How many pixels one of the plate has."""
        return find_scale(self.bar, self.width)

    @property
    def paint(self) -> Paint:
        """How the side of the team that kicks is painted."""
        sides = paint_sides(self.bar, self.display, self.art)
        return sides[0 if self.field_goal.by_away else 1]


@dataclass(frozen=True)
class Kick:
    """How a network shows a field goal and the wind. Lengths are in seconds."""

    # Paints all of it, with `Canvas.lay_bar` for the bar, which it can lie behind.
    paint: Callable[["Canvas", Stage], None]
    # How far anything of it rises above the bar, and reaches out on each side if there
    # is that much room.
    rise: float
    reach: float
    # How long the tab takes to come and to go.
    tab: float
    tab_goes: float
    # The same of the wind. At 0 the network never shows it.
    wind: float = 0
    wind_goes: float = 0
    # How long the wind stays if the tab needs its place: that waits for it. None if
    # both can be there together.
    wind_first: float | None = None
    # Whether the tab also comes before the distance is known.
    needs_no_yards: bool = False
    # Whether a flag comes in the same place, so that all of it has to be gone at once.
    makes_way: bool = False
    # Returns the score of a bar without what has to make room for the wind.
    without: Callable[[Display], Display] | None = None


def by_picture(*values: float, first: float = 0) -> Table:
    """Return a table with a value for each picture of a broadcast, of 30 a second."""
    return tuple(((first + number) / 30, value) for number, value in enumerate(values))


class Canvas(Board):
    """Empty room with the place of the bar in it, on which a field goal is painted."""

    def __init__(self, stage: Stage, kick: Kick) -> None:
        now, scale = stage.now, stage.scale
        rows = bar_rows(stage.bar, stage.width) + ceil(kick.rise * scale)
        beside = ceil(stage.room * scale)
        size = max(rows, len(now)), stage.width + 2 * beside, 4
        super().__init__(np.zeros(size, np.float32), stage)
        self.before = beside
        self.now = now

    def lay_bar(self, bar: np.ndarray | None = None) -> None:
        """Lay the bar of now, or another picture of it, on all that is there."""
        bar = self.now if bar is None else bar
        top, left = self.size[0] - len(bar), self.before
        below = self.picture[top:, left : left + bar.shape[1]]
        used = below[..., 3] > 0
        rows, columns = (np.flatnonzero(used.any(axis=axis)) for axis in (1, 0))
        if not len(rows):
            below[:] = bar
            return
        # Only what lies behind the bar has to be mixed with it, which is slow.
        part = slice(rows[0], rows[-1] + 1), slice(columns[0], columns[-1] + 1)
        behind = below[part].copy()
        below[:] = bar
        below[part] = behind
        layer = bar[part].astype(np.float32)
        layer[..., :3] *= layer[..., 3:] / 255
        y, x = part
        place = slice(top + y.start, top + y.stop), slice(left + x.start, left + x.stop)
        self._over(place, layer)
