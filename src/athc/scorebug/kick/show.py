"""A field goal and the wind on a bar, from their first picture to their last."""

from dataclasses import dataclass, replace
from math import ceil

import numpy as np

from athc.scorebug.bars import Bar, draw_layers, find_scale
from athc.scorebug.display import Display, FieldGoal, Wind, is_same_but_clocks
from athc.scorebug.kick import cbs, espn, fox, nbc, netflix, prime, world
from athc.scorebug.kick.parts import Canvas, Kick, Stage, Times

# How much longer than it takes to come something has been there that was up before the
# bar was seen, in seconds: so it is surely at rest.
AT_REST = 1.0
# By the plate, so that the league's version of a bar does it as its network.
KICKS: dict[str, Kick] = {
    "cbs": cbs.KICK,
    "fox": fox.KICK,
    "nbc": nbc.KICK,
    "prime": prime.KICK,
    "espn": espn.KICK,
    "netflix": netflix.KICK,
    "world": world.KICK,
}


def rows_above(bar: Bar, width: int) -> int:
    """Return how many rows of pixels it needs above a bar drawn this wide."""
    return ceil(KICKS[bar.plate].rise * find_scale(bar, width))


class _Part:
    """The tab or the wind: since when it is there, and since when it goes."""

    def __init__(self, comes: float, goes: float) -> None:
        self.comes, self.goes = comes, goes
        self.since: float | None = None
        self.leaves: float | None = None

    def want(self, known: bool, now: float, settled: bool) -> None:
        """Let it come or go. One that is over before it has come in comes in first."""
        self.end(now)
        if not known:
            if self.since is not None and self.leaves is None:
                self.leaves = max(now, self.since + self.comes)
        elif self.since is None:
            self.since = now - (self.comes + AT_REST if settled else 0)
        elif self.leaves is not None and now < self.leaves:
            self.leaves = None  # it was only gone for a moment

    def end(self, now: float) -> None:
        """Be gone if all of it has gone away by now."""
        if self.leaves is not None and now >= self.leaves + self.goes:
            self.drop()

    def drop(self) -> None:
        """Be gone at once."""
        self.since = self.leaves = None

    @property
    def is_there(self) -> bool:
        return self.since is not None

    def is_moving(self, now: float) -> bool:
        if self.since is None:
            return False
        return self.leaves is not None or now < self.since + self.comes

    def times(self, now: float) -> Times:
        if self.since is None:
            return Times()
        is_going = self.leaves is not None and now >= self.leaves
        leaves = now - self.leaves if is_going and self.leaves is not None else None
        return Times(now - self.since, leaves)


@dataclass(frozen=True)
class _Painted:
    """A picture of it at rest, and what it was painted with."""

    bar: np.ndarray
    known: tuple[FieldGoal | None, Wind | None]
    picture: np.ndarray


class Show:
    """What a bar shows of a field goal and the wind, by what was known when."""

    def __init__(self, bar: Bar, width: int, art: str, free: float) -> None:
        self.bar, self.width, self.art = bar, width, art
        self.kick = KICKS[bar.plate]
        # The pixels beside the bar in the picture are those of the smaller side.
        self.room = min(self.kick.reach, max(free, 0) / find_scale(bar, width))
        self._tab = _Part(self.kick.tab, self.kick.tab_goes)
        self._blows = _Part(self.kick.wind, self.kick.wind_goes)
        self._field_goal = FieldGoal(True)
        self._wind = Wind(0)
        # Whether this wind has had its turn before the tab, and whether the tab waits.
        self._has_blown = self._tab_waits = False
        # The bar without what has to make room, and the score that it has.
        self._bare: tuple[Display, np.ndarray] | None = None
        self._last: _Painted | None = None
        # Whether it moved in the last picture, so that another one has to come.
        self.has_moved = False

    def take(
        self, display: Display, now: float, *, settled: bool, flag_leaves: bool = False
    ) -> None:
        """Take in what is known now.

        A flag takes the place of all of it, until the last of that flag is gone.
        """
        kick = self.kick
        self._tab.end(now)
        self._blows.end(now)
        if display.flag and kick.makes_way:
            self._tab.drop()
            self._blows.drop()
        has_flag = display.flag or flag_leaves
        field_goal = None if has_flag else display.field_goal
        if field_goal is not None and field_goal.yards is None:
            field_goal = field_goal if kick.needs_no_yards else None
        wind = None if has_flag or not kick.wind else display.wind
        if wind is None:
            self._has_blown = False
        wants_wind = wind is not None and not self._has_blown
        if kick.wind_first is not None and field_goal is not None and wants_wind:
            since = self._blows.since
            has_had_time = (
                since is not None and now >= since + kick.wind + kick.wind_first
            )
            if self._tab.is_there or settled or has_had_time:
                self._has_blown, wants_wind = True, False
        if kick.wind_first is not None and self._tab.is_there:
            # The last tab has to be gone first.
            wants_wind = False
        # What is there keeps its own text until it is gone.
        if wind is not None and (wants_wind or not self._blows.is_there):
            self._wind = wind
        self._blows.want(wants_wind, now, settled)
        if field_goal is not None:
            self._field_goal = field_goal
        has_no_place = kick.wind_first is not None and self._blows.is_there
        self._tab_waits = field_goal is not None and has_no_place
        self._tab.want(field_goal is not None and not has_no_place, now, settled)

    @property
    def is_there(self) -> bool:
        """Tell whether anything of it shows."""
        return self._tab.is_there or self._blows.is_there

    def is_moving(self, now: float) -> bool:
        """Tell whether the next picture looks another way without any news."""
        return self._tab.is_moving(now) or self._blows.is_moving(now)

    def paint(
        self, picture: np.ndarray, display: Display, now: float
    ) -> tuple[np.ndarray, int]:
        """Return the bar with all of it, and how many columns are left of the bar.

        At rest it is the very same picture again, which costs nothing.
        """
        moves = self.is_moving(now)
        self.has_moved = moves or self._tab_waits
        if not self.is_there:
            return picture, 0
        before = ceil(self.room * find_scale(self.bar, self.width))
        field_goal = self._field_goal if self._tab.is_there else None
        wind = self._wind if self._blows.is_there else None
        last = self._last
        # Pictures are never painted over, so it is enough that it is the same one.
        known = (field_goal, wind)
        is_same = last is not None and last.bar is picture and last.known == known
        if last is not None and is_same and not moves:
            return last.picture, before
        stage = Stage(
            self.bar,
            self.width,
            self.art,
            display,
            self._field_goal,
            self._wind,
            self._tab.times(now),
            self._blows.times(now),
            picture,
            self.room,
            self._find_bare(display),
        )
        canvas = Canvas(stage, self.kick)
        self.kick.paint(canvas, stage)
        painted = canvas.done()
        self._last = None if moves else _Painted(picture, known, painted)
        return painted, before

    def _find_bare(self, display: Display) -> np.ndarray | None:
        """Return the bar without what has to make room for the wind.

        The clocks on it can be old ones.
        """
        if self.kick.without is None or not self._blows.is_there:
            self._bare = None
            return None
        wanted = replace(self.kick.without(display), field_goal=None, wind=None)
        if self._bare is None or not is_same_but_clocks(self._bare[0], wanted):
            layers = draw_layers(self.bar, wanted, self.width, self.art)
            self._bare = wanted, layers.whole
        return self._bare[1]
