"""A flag on a bar, from its first picture to its last."""

from dataclasses import dataclass
from math import ceil

import numpy as np

from athc.scorebug.bars import Bar, Layers, SideLook, bar_rows, find_scale
from athc.scorebug.display import Display, Penalty
from athc.scorebug.penalty import cbs, espn, fox, nbc, netflix, prime, world
from athc.scorebug.penalty.parts import Flag, Stage, Times

# How much longer than it takes to come a part has been there that was up before the bar
# was seen, in seconds: so it is surely at rest.
AT_REST = 1.0
# By the plate, so that the league's version of a bar has the flag of its network.
FLAGS = {
    "cbs": cbs.FLAG,
    "fox": fox.FLAG,
    "nbc": nbc.FLAG,
    "prime": prime.FLAG,
    "espn": espn.FLAG,
    "netflix": netflix.FLAG,
    "world": world.FLAG,
}


def rows_above(bar: Bar, width: int) -> int:
    """Return how many rows of pixels a flag needs above a bar drawn this wide."""
    return ceil(FLAGS[bar.plate].rise * find_scale(bar, width))


@dataclass(frozen=True)
class _Painted:
    """A picture of a flag at rest, and what it was painted with."""

    bar: np.ndarray
    layers: Layers
    tinted: np.ndarray | None
    display: Display
    picture: np.ndarray

    def is_from(
        self,
        bar: np.ndarray,
        layers: Layers,
        tinted: np.ndarray | None,
        display: Display,
    ) -> bool:
        """Tell whether it would be painted the same with these.

        Pictures are never painted over, so it is enough that they are the same ones.
        """
        same = self.bar is bar and self.layers is layers and self.tinted is tinted
        return same and self.display == display


class Show:
    """What a bar shows of one flag, by what was known of the penalty and when.

    Each part comes by itself as soon as it is known, but never before what it stands
    beside. What changes later is just there, and what is no longer known is gone.
    """

    def __init__(self, bar: Bar, display: Display, now: float, settled: bool) -> None:
        self.flag: Flag = FLAGS[bar.plate]
        self.bar = bar
        # One that was up before the bar was seen does not come in any more.
        self._settled = settled
        self._since = now - (self.flag.flag + AT_REST if settled else 0)
        self._name: float | None = None
        self._team: float | None = None
        self._player: float | None = None
        self._leaves: float | None = None
        # The last picture of it at rest.
        self._last: _Painted | None = None
        self.display = display
        self.penalty = Penalty()
        self.take(display, now)

    def take(self, display: Display, now: float) -> None:
        """Take in what is known now."""
        if display.flag and self.holds(now):
            self._leaves = None  # it was only gone for a moment
        if self._leaves is not None:
            return
        if not display.flag:
            # What had still to come does not come any more.
            self._name, self._team, self._player = (
                None if since is not None and since > now else since
                for since in (self._name, self._team, self._player)
            )
            # And what is coming is there first, as all of it would jump otherwise.
            self._leaves = max(now, *(end for end in self._ends() if end is not None))
            return
        self.display = display
        self.penalty = penalty = display.penalty or Penalty()
        flag = self.flag
        there = self._since + flag.flag
        has_team = penalty.against_away is not None
        has_name = bool(penalty.name) and (has_team or not flag.needs_team)
        self._name = self._start(self._name, has_name, there, flag.name, now)
        after = there if self._name is None else self._name
        self._team = self._start(
            self._team, has_team, after + flag.team_after, flag.team, now
        )
        # A number or a position alone says too little for the room that it takes.
        has_player = has_name and bool(penalty.last_name or penalty.first_name)
        self._player = self._start(
            self._player, has_player, after + flag.player_after, flag.player, now
        )
        self._settled = False

    def _start(
        self, since: float | None, known: bool, least: float, lasts: float, now: float
    ) -> float | None:
        """Return when a part starts to come, or has; None if it is not known."""
        if not known:
            return None
        if since is not None:
            return since
        return now - lasts - AT_REST if self._settled else max(least, now)

    def _ends(self) -> tuple[float | None, ...]:
        """Return when each part has come, or will have."""
        flag = self.flag
        parts = (
            (self._since, flag.flag),
            (self._name, flag.name),
            (self._team, flag.team),
            (self._player, flag.player),
        )
        return tuple(None if since is None else since + long for since, long in parts)

    def _is_coming(self, now: float) -> bool:
        """Tell whether a part has still to come, or is on its way."""
        return any(end is not None and now < end for end in self._ends())

    def holds(self, now: float) -> bool:
        """Tell whether the flag is over but stays until it has come in."""
        return self._leaves is not None and now < self._leaves

    def times(self, now: float) -> Times:
        """Return for how long each part has been there."""

        def ago(since: float | None) -> float | None:
            return None if since is None or since > now else now - since

        return Times(
            now - self._since,
            ago(self._name),
            ago(self._team),
            ago(self._player),
            ago(self._leaves),
        )

    def is_over(self, now: float) -> bool:
        """Tell whether all of it is gone."""
        return self._leaves is not None and now >= self._leaves + self.flag.leaves

    def keeps_down_closed(self, now: float) -> bool:
        """Tell whether the next down has to wait, as the flag is still in its way."""
        return self._leaves is not None and now < self._leaves + self.flag.down_after

    def is_moving(self, now: float) -> bool:
        """Tell whether the next picture can be another one without any news."""
        repeats = self.flag.repeats is not None and self._name is None
        return repeats or self._leaves is not None or self._is_coming(now)

    def _is_at_rest(self, times: Times, now: float) -> bool:
        """Tell whether this moment looks like all others until there is any news."""
        if self._leaves is not None or self._is_coming(now):
            return False
        repeats = self.flag.repeats
        return repeats is None or times.name is not None or not repeats(times)

    @property
    def looks(self) -> tuple[SideLook | None, SideLook | None]:
        """How the visitors and the home team look once the guilty one is known."""
        flag, against_away = self.flag, self.penalty.against_away
        if against_away is None or (flag.guilty is None and flag.other is None):
            return None, None
        if against_away:
            return flag.guilty, flag.other
        return flag.other, flag.guilty

    def paint(
        self,
        picture: np.ndarray,
        layers: Layers,
        tinted: np.ndarray | None,
        art: str,
        now: float,
    ) -> np.ndarray:
        """Return the bar with the flag on it, as it is now.

        At rest it is the very same picture again, which costs nothing.
        """
        times = self.times(now)
        is_at_rest = self._is_at_rest(times, now)
        made_of, last = (picture, layers, tinted, self.display), self._last
        if is_at_rest and last is not None and last.is_from(*made_of):
            return last.picture
        width = picture.shape[1]
        rows = bar_rows(self.bar, width) + rows_above(self.bar, width)
        missing = max(rows - len(picture), 0)
        # A tab of a two-point play can be there as well.
        empty = np.pad(picture, ((missing, 0), (0, 0), (0, 0)))
        stage = Stage(
            self.bar,
            width,
            art,
            self.display,
            self.penalty,
            layers,
            tinted,
            times,
        )
        painted = self.flag.paint(empty, stage)
        self._last = _Painted(*made_of, painted) if is_at_rest else None
        return painted
