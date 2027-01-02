"""What the networks' touchdown graphics share: what they are painted with, and on.

Places are in pixels of the bar's plate, as everywhere; above the bar and left of it
they are negative.
"""

from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property

import numpy as np

from athc.scorebug.bars import Bar, bar_rows, find_emblem, find_scale, paint_sides
from athc.scorebug.colors import Paint, pick_art
from athc.scorebug.display import Display, Touchdown
from athc.scorebug.penalty.parts import Board
from athc.scorebug.teams import Pair, Team, find_team


@dataclass(frozen=True)
class Room:
    """The picture that a graphic is painted in, in pixels: as wide as the game's."""

    columns: int
    rows: int
    # Where the bar starts in it.
    left: int
    top: int


@dataclass(frozen=True)
class Scene:
    """All that a network's touchdown graphic is painted with."""

    bar: Bar
    # How many pixels wide the bar is.
    width: int
    art: str
    room: Room
    # The score with the touchdown.
    display: Display
    touchdown: Touchdown
    # The bar as it was before, and with the new score; both can have rows above it.
    old: np.ndarray
    new: np.ndarray
    # Since the graphic started.
    seconds: float

    @property
    def scale(self) -> float:
        """How many pixels one of the plate has."""
        return find_scale(self.bar, self.width)

    @cached_property
    def team(self) -> Team:
        """The team that scored."""
        display = self.display
        if self.touchdown.by_away:
            return find_team(display.away_name, display.away_nickname)
        return find_team(display.home_name, display.home_nickname)

    @cached_property
    def paint(self) -> Paint:
        """How its side of the bar is painted, with the color that it has there."""
        away, home = paint_sides(self.bar, self.display, self.art)
        return away if self.touchdown.by_away else home

    @property
    def pair(self) -> Pair:
        """Its two colors, which go with the kind of logo that it has here."""
        match pick_art(self.team, self.art):
            case "helmet":
                return self.team.pnfl
            case "classic":
                return self.team.classic
        return self.team.modern

    @property
    def emblem(self) -> str | None:
        """The name of its helmet or logo among the pictures, None if it has none."""
        if not self.team.name:
            return None
        facing = "right" if self.touchdown.by_away else "left"
        return find_emblem(self.team.name, pick_art(self.team, self.art), facing)


@dataclass(frozen=True)
class Graphic:
    """How a network shows a touchdown. Lengths are in seconds."""

    # Paints the whole picture: the old bar at the start, the new one at the end.
    paint: Callable[[Scene], np.ndarray]
    lasts: float
    # How far anything of it reaches above the bar and below it.
    rise: float
    sink: float = 0
    # Whether the points change while it runs. If not, the bar comes back with the old
    # ones, and they change then, as after any score.
    has_points: bool = False


class Canvas(Board):
    """An empty picture as large as the scene's room, on which a graphic is painted."""

    def __init__(self, scene: Scene) -> None:
        room = scene.room
        self.picture = np.zeros((room.rows, room.columns, 4), np.float32)
        self.scale = scene.scale
        self.above, self.before = room.top, room.left
        self.size = self.picture.shape[:2]
        self._rows = bar_rows(scene.bar, scene.width)

    def lay_bar(self, bar: np.ndarray, opacity: float = 1) -> None:
        """Lay the old or the new bar where it belongs, with what is above it."""
        if opacity <= 0:
            return
        top = self.above + self._rows - len(bar)
        bar = bar[max(-top, 0) :]
        top = max(top, 0)
        layer = bar.astype(np.float32) * np.float32(opacity)
        layer[..., :3] *= bar[..., 3:] / np.float32(255)
        columns = slice(self.before, self.before + bar.shape[1])
        self._over((slice(top, top + len(bar)), columns), layer)
