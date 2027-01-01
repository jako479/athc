"""Show a network's score bar on top of the video."""

import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, replace
from typing import Any, Protocol

import numpy as np

from athc.scorebug.bars import (
    BARS,
    Bar,
    Layers,
    bar_height,
    bar_rows,
    down_says,
    draw_layers,
    last_row_above,
    lay_on_ground,
    picture_rows,
    straight_rows,
)
from athc.scorebug.changes import Change, Scene, pick
from athc.scorebug.display import Display
from athc.scorebug.picture import ABOVE, GAME_WIDTH, ON, Picture
from athc.scorebug.sheet import SCORE, Sheet
from athc.scorebug.windows import Rect

# In pixels, for the smallest size in a tiny window.
LEAST_WIDTH = 10
# Seconds after a new third down by which its distance can be read.
DISTANCE_BY = 1.5
# What of a score stands in the down's place, or tells who has the ball.
OF_THE_DOWN = (
    "down",
    "to_go",
    "down_alone",
    "flag",
    "play",
    "away_has_ball",
    "week",
    "shows_league",
)


class Worker(Protocol):
    """Draws in the background."""

    def submit(self, do: Callable[..., Any], /, *how: Any) -> Future[Any]: ...


@dataclass(frozen=True)
class _Drawn:
    """A score as it was drawn, this many pixels wide."""

    display: Display
    width: int
    layers: Layers


@dataclass
class _Run:
    """A change that is under way."""

    change: Change
    scene: Scene
    since: float
    # The bar before and after it with something new on it, such as another clock, while
    # that is drawn in the background.
    drawing: Future[tuple[_Drawn, _Drawn]] | None = None
    # A text that has to wait for the end, and the bar with it, drawn there as well.
    waits: Display | None = None
    ahead: Future[_Drawn] | None = None


def _with_down_of(display: Display, other: Display) -> Display:
    """Return a score with what another one has in the down's place."""
    return replace(display, **{name: getattr(other, name) for name in OF_THE_DOWN})


def _draw(bar: Bar, display: Display, width: int, art: str) -> _Drawn:
    """Draw a score, in all the layers that a change needs."""
    layers = draw_layers(bar, display, width, art)
    _finish(layers)
    return _Drawn(display, width, layers)


def _finish(layers: Layers) -> None:
    """Draw what is only drawn when it is asked for."""
    _ = layers.text, layers.marks, layers.play_clock


def _draw_before(
    bar: Bar, change: Change, before: _Drawn, after: Display, art: str
) -> _Drawn:
    """Return the bar before a change; with the clocks of now if they show there."""
    old, display = before.display, _with_down_of(after, before.display)
    seen = replace(display, **{name: getattr(old, name) for name in change.unseen})
    if seen == old or not change.shows_old_clocks:
        return before
    return _draw(bar, display, before.width, art)


def _draw_both(
    bar: Bar, change: Change, before: _Drawn, after: Display, art: str
) -> tuple[_Drawn, _Drawn]:
    """Draw a new score in the middle of a change."""
    old = _draw_before(bar, change, before, after, art)
    return old, _draw(bar, after, before.width, art)


def find_width(width: float, scale: float) -> int:
    """Return how many pixels wide a bar is on the screen; its width is in game
    coordinates."""
    return max(round(width * scale), LEAST_WIDTH)


class BarOverlay:
    """A network's score bar, drawn in the one window over the picture."""

    def __init__(
        self,
        style: str,
        art: str,
        size: float = 1.0,
        *,
        sheet: Sheet,
    ) -> None:
        self.change(style, art, size)
        # The window that it is drawn in, which is not its own.
        self.sheet = sheet
        self.handle = sheet.handle
        # The last bar beside the picture, without its field and with it.
        self._laid: tuple[np.ndarray, np.ndarray] | None = None
        # Whether it is drawn.
        self.visible = False
        # Draws a new clock while a change goes on, which must not wait for it. It only
        # starts when it is first used.
        self._pool = ThreadPoolExecutor(max_workers=1)
        self.worker: Worker = self._pool

    def change(
        self,
        style: str,
        art: str,
        size: float,
        edge: str = ON,
    ) -> None:
        """Take another look, size or place, from the next time it is shown."""
        self.bar = BARS[style]
        self.art = art
        # In game coordinates, and never wider than the game.
        self.width = min(self.bar.width * size, GAME_WIDTH)
        height = bar_height(self.bar, self.width)
        # On the picture; beside it, the middle is as far to the right.
        self.middle = self.bar.center_x, self.bar.bottom - height / 2
        self.move_to(edge)
        # What was drawn last, and is to be seen, or will be when the change is over.
        self._drawn: _Drawn | None = None
        self._run: _Run | None = None

    def move_to(self, edge: str) -> None:
        """Go above the picture, on it or under it, from the next time it is shown."""
        self.edge = edge

    def needs(self, window: Rect, picture: Picture, edge: str) -> Rect:
        """Return the rectangle that the bar takes above the picture or under it.

        Without what hangs over the picture, and without what a two-point play has above
        the bar. A bar that stays apart from the picture is that much further from it.
        """
        width = self._find_width(picture)
        middle = window.left + picture.left + self.middle[0] * picture.scale
        left = round(middle - width / 2)
        line = round(window.top + picture.find_edge(edge))
        apart = self.bar.apart
        if edge == ABOVE:
            lower = last_row_above(self.bar, width)
            return Rect(left, line - apart - lower, width, lower)
        upper, _ = straight_rows(self.bar, width)
        return Rect(left, line + apart, width, bar_rows(self.bar, width) - upper)

    def _find_width(self, picture: Picture) -> int:
        """Return how many pixels wide the bar is on the screen."""
        return find_width(self.width, picture.scale)

    def area(
        self,
        display: Display,
        window: Rect,
        picture: Picture,
        cut_at: float | None = None,
    ) -> Rect:
        """Return the rectangle on the screen that `show` takes for the same."""
        width = self._find_width(picture)
        height = picture_rows(self.bar, display, width)
        return self._find_place(width, height, window, picture, cut_at)

    def body_area(
        self,
        display: Display,
        window: Rect,
        picture: Picture,
        cut_at: float | None = None,
    ) -> Rect:
        """Return the part of that rectangle that another window must not cover."""
        area = self.area(display, window, picture, cut_at)
        width = self._find_width(picture)
        rows = bar_rows(self.bar, width)
        # Where the bar itself starts, below what a two-point play has above it.
        top = area.top + area.height - rows
        if self.bar.is_free_beyond:
            upper, lower = straight_rows(self.bar, width)
            return Rect(area.left, top + upper, area.width, max(lower - upper, 1))
        if self.edge == ABOVE:
            # What is above the bar needs no room there, so it may lie on the taskbar.
            return Rect(area.left, top, area.width, rows)
        return area

    def _find_place(
        self,
        width: int,
        height: int,
        window: Rect,
        picture: Picture,
        cut_at: float | None,
    ) -> Rect:
        """Return where a picture of the bar goes on the screen."""
        middle = window.left + picture.left + self.middle[0] * picture.scale
        left, rows = round(middle - width / 2), bar_rows(self.bar, width)
        # Where the bar itself starts. What a two-point play has above it must not move
        # it.
        if self.edge == ON:
            bottom = window.top + picture.top + self.bar.bottom * picture.scale
            top = round(bottom) - rows
        else:
            beside = self.needs(window, picture, self.edge)
            is_above = self.edge == ABOVE
            top = beside.top if is_above else beside.top + beside.height - rows
        top -= height - rows
        shown = width
        if cut_at is not None:
            end = round(window.left + picture.left + cut_at * picture.scale)
            shown = min(width, end - left)
        return Rect(left, top, shown, height)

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
        bar = self._find_picture(display, self._find_width(picture))
        if self.edge != ON:
            bar = self._lay(bar)
        height, width = bar.shape[:2]
        area = self._find_place(width, height, window, picture, cut_at)
        # The same picture as long as nothing is cut off, which the sheet then knows
        # at a glance.
        shown = bar if area.width >= width else bar[:, : max(area.width, 0)]
        self.visible = True
        self.sheet.draw(SCORE, shown, area.left, area.top, opacity)

    def _lay(self, picture: np.ndarray) -> np.ndarray:
        """Return the bar on its field, if it has one, which is laid only once."""
        if self._laid is None or self._laid[0] is not picture:
            laid = lay_on_ground(self.bar, picture)
            self._laid = picture, laid
        return self._laid[1]

    @property
    def alone_for(self) -> float:
        """Seconds that a new third down stands alone, before its distance comes.

        As long as that can still be read in time after the network's change.
        """
        distance = Display("", 0, "", 0, down=3, to_go=1)
        change = pick(self.bar, replace(distance, down_alone=True), distance)
        assert change is not None
        return DISTANCE_BY - change.readable

    @property
    def is_changing(self) -> bool:
        """Tell whether the animation of a new down runs, until its end is drawn."""
        return self.visible and self._run is not None

    def _find_picture(self, display: Display, width: int) -> np.ndarray:
        """Return the bar as it is to be now: as drawn, or on its way to a new down."""
        before = self._drawn
        # A new down is just there if the bar was away or had another size.
        if before is None or not self.visible or before.width != width:
            self._run = before = None
        run, ahead = self._run, None
        # And a penalty always is.
        if run is not None and not display.flag:
            seconds = time.monotonic() - run.since
            self._take_in(run, display, seconds)
            if seconds < run.change.lasts:
                self._go_on(run, display, seconds)
                return run.change.paint(run.scene, seconds)
            before = self._drawn
            if run.waits == display:
                ahead = run.ahead
        self._run = None
        if ahead is not None and not ahead.cancel():
            # Drawn, or almost.
            self._drawn = ahead.result()
        elif self._drawn is None or (self._drawn.display, self._drawn.width) != (
            display,
            width,
        ):
            layers = draw_layers(self.bar, display, width, self.art)
            self._drawn = _Drawn(display, width, layers)
        if before is None:
            return self._drawn.layers.whole
        return self._start(before, self._drawn)

    def _start(self, before: _Drawn, after: _Drawn) -> np.ndarray:
        """Return the bar at the start of a change, or after it if there is none."""
        change = pick(self.bar, before.display, after.display)
        if change is None:
            return after.layers.whole
        before = _draw_before(self.bar, change, before, after.display, self.art)
        scene = Scene(
            self.bar,
            after.width,
            self.art,
            before.display,
            after.display,
            before.layers,
            after.layers,
            after.layers.whole,
        )
        # Now, as there is no time for it later.
        _finish(before.layers)
        _finish(after.layers)
        picture = change.paint(scene, 0)
        # Asked only now, as drawing takes longer than a step of the change.
        self._run = _Run(change, scene, time.monotonic())
        return picture

    def _go_on(self, run: _Run, display: Display, seconds: float) -> None:
        """Let a change go on to a newer score, once that is drawn in the background."""
        scene, wanted = run.scene, display
        # Another text only comes in the same change if the old one is still there.
        waits = down_says(self.bar, display) != down_says(self.bar, scene.after) and (
            seconds >= run.change.gone
            or pick(self.bar, scene.before, display) != run.change
        )
        if waits:
            display = _with_down_of(display, scene.after)
        if run.drawing is not None:
            return
        if display != scene.after:
            before = _Drawn(scene.before, scene.width, scene.old)
            run.drawing = self.worker.submit(
                _draw_both, self.bar, run.change, before, display, self.art
            )
            self._take_in(run, wanted, seconds)
        elif waits and wanted != run.waits:
            if run.ahead is not None:
                run.ahead.cancel()
            run.waits = wanted
            run.ahead = self.worker.submit(
                _draw, self.bar, wanted, scene.width, self.art
            )

    def _take_in(self, run: _Run, wanted: Display, seconds: float) -> None:
        """Use what was drawn in the background, if that is done and still wanted."""
        if run.drawing is None or not run.drawing.done():
            return
        drawing, run.drawing = run.drawing, None
        before, after = drawing.result()
        now, *others = (
            down_says(self.bar, each)
            for each in (after.display, run.scene.after, wanted)
        )
        if now != others[0] and (now != others[1] or seconds >= run.change.gone):
            return  # not wanted any more, or too late, so that it waits for the end
        self._drawn = after
        run.scene = replace(
            run.scene,
            before=before.display,
            after=after.display,
            old=before.layers,
            new=after.layers,
            now=after.layers.whole,
        )

    def hide(self) -> None:
        """Draw nothing any more. The window stays, and is painted empty."""
        # Only its own drawing goes: by now another style may be drawn in its place.
        if self.visible:
            self.visible = False
            self.sheet.draw(SCORE, None)

    def close(self) -> None:
        """End its work for good. The window is not its own, and stays."""
        self.visible = False
        self._pool.shutdown(wait=False, cancel_futures=True)
