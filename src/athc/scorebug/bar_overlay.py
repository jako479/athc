"""Show a network's score bar on top of the video."""

import time
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, replace

import numpy as np

from athc.scorebug.bars import (
    BARS,
    Bar,
    Layers,
    SideLook,
    bar_height,
    bar_rows,
    down_says,
    draw_layers,
    last_row_above,
    lay_on_ground,
    picture_rows,
    straight_rows,
    under_flag,
)
from athc.scorebug.changes import Change, Scene, pick
from athc.scorebug.display import (
    Display,
    Touchdown,
    clocks_of,
    is_same_but_clocks,
)
from athc.scorebug.kick.show import Show as KickShow
from athc.scorebug.kick.show import rows_above as rows_above_kick
from athc.scorebug.new_score.show import NewScore, Worker, find_scorer
from athc.scorebug.penalty.show import Show, rows_above
from athc.scorebug.picture import ABOVE, GAME_WIDTH, ON, Picture
from athc.scorebug.sheet import SCORE, Sheet
from athc.scorebug.touchdown.show import Show as TouchdownShow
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
    "penalty",
    "play",
    "away_has_ball",
    "week",
    "shows_league",
)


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


@dataclass(frozen=True)
class _Tinted:
    """A score as it was drawn with the looks that a flag gives the teams."""

    display: Display
    width: int
    looks: tuple[SideLook | None, SideLook | None]
    picture: np.ndarray


def _tint(
    bar: Bar,
    display: Display,
    width: int,
    art: str,
    looks: tuple[SideLook | None, SideLook | None],
) -> _Tinted:
    """Draw a score with other looks of the teams."""
    layers = draw_layers(bar, display, width, art, looks)
    return _Tinted(display, width, looks, layers.empty)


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
        # The touchdown that was last passed, whose graphic runs only once.
        self._scored: Touchdown | None = None
        # Whether a flag moved in the last picture.
        self._moved = False
        # What flies out of the bar in the last picture, and whether to its left.
        self._beside: tuple[np.ndarray, bool] | None = None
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
        # The flag that is up or goes away, the bar with the looks that it gives the
        # teams, and a newer one while that is drawn in the background.
        self._show: Show | None = None
        self._tinted: _Tinted | None = None
        self._tinting: Future[_Tinted] | None = None
        # The bar below a flag that moves, with newer clocks, while that is drawn there.
        self._drawing: Future[_Drawn] | None = None
        # The bar as it was last shown, with a flag if there was one.
        self._last: np.ndarray | None = None
        # The graphic that runs in place of the bar, and the bar with the new score for
        # after it, while that is drawn in the background and then.
        self._graphic: TouchdownShow | None = None
        self._coming: Future[_Drawn] | None = None
        self._new: _Drawn | None = None
        # The score that was last asked for, and the change to a new one.
        self._wanted: Display | None = None
        self._new_score: NewScore | None = None
        # The field goal tab and the wind.
        self._kick: KickShow | None = None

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
        """Return the rectangle on the screen that `show` takes for the same.

        A touchdown's graphic is not in it: that hides the bar, and needs more.
        """
        width = self._find_width(picture)
        height = picture_rows(self.bar, display, width)
        if display.flag or self._show is not None:
            least = bar_rows(self.bar, width) + rows_above(self.bar, width)
            height = max(height, least)
        if display.field_goal or display.wind or self._shows_kick:
            least = bar_rows(self.bar, width) + rows_above_kick(self.bar, width)
            height = max(height, least)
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
        graphic = self._find_graphic(display, self._find_width(picture))
        if graphic is not None:
            self._show_graphic(graphic, display, window, picture, cut_at, opacity)
            return
        kick = self._find_kick(display, picture)
        display = replace(display, touchdown=None, field_goal=None, wind=None)
        bar = self._last = self._find_picture(display, self._find_width(picture))
        width = bar.shape[1]
        bar, out = kick.paint(bar, display, time.monotonic())
        if self.edge != ON:
            bar = self._lay(bar)
        area = self._find_place(width, len(bar), window, picture, cut_at)
        left = area.left - out
        if self._beside is not None:
            beside, is_left = self._beside
            missing = len(bar) - len(beside)
            beside = np.pad(beside, ((missing, 0), (0, 0), (0, 0)))
            bar = np.hstack([beside, bar] if is_left else [bar, beside])
            left -= beside.shape[1] if is_left else 0
        room = bar.shape[1]
        if cut_at is not None:
            end = round(window.left + picture.left + cut_at * picture.scale)
            room = min(room, end - left)
        # The same picture as long as nothing is cut off, which the sheet then knows
        # at a glance.
        shown = bar if room >= bar.shape[1] else bar[:, : max(room, 0)]
        self.visible = True
        self.sheet.draw(SCORE, shown, left, area.top, opacity)

    @property
    def _shows_kick(self) -> bool:
        return self._kick is not None and self._kick.is_there

    def _find_kick(self, display: Display, picture: Picture) -> KickShow:
        """Return the field goal tab and the wind, as they are now.

        As a new down, they only come in on a bar that was there.
        """
        kick, last, width = self._kick, self._last, self._find_width(picture)
        was_there = self.visible and last is not None and last.shape[1] == width
        if kick is None or not was_there:
            middle = self.middle[0]
            nearer = min(middle, GAME_WIDTH - middle) * picture.scale
            free = nearer - width / 2
            kick = self._kick = KickShow(self.bar, width, self.art, free)
        # A flag that is still going away is in the way of what comes next.
        now, flag = time.monotonic(), self._show
        flag_leaves = was_there and flag is not None and not flag.is_over(now)
        kick.take(display, now, settled=not was_there, flag_leaves=flag_leaves)
        return kick

    def _find_graphic(self, display: Display, width: int) -> TouchdownShow | None:
        """Return the touchdown's graphic that runs now, None if there is none.

        As a new down, it only comes on a bar that was there, and it is over at once if
        the bar goes away or gets another size. Otherwise it runs to its end, also if
        nobody passes the touchdown any more.
        """
        now, touchdown = time.monotonic(), display.touchdown
        is_new = touchdown is not None and self._scored is None
        self._scored = touchdown
        last, graphic = self._last, self._graphic
        if not self.visible or last is None or last.shape[1] != width:
            self._end_graphic()
            return None
        if graphic is not None and not graphic.is_over(now):
            graphic.touchdown = touchdown or graphic.touchdown
            return graphic
        if graphic is not None:
            # The bar below it is the new one, so nothing is animated there but the
            # points, which are still the old ones.
            self._drawn = self._new or self._drawn
            self._run = self._show = self._kick = None
            if graphic.graphic.has_points:
                self._wanted = display
            self._end_graphic()
        if touchdown is None or not is_new:
            return None
        if self.edge != ON:
            last = self._lay(last)
        self._graphic = TouchdownShow(self.bar, width, self.art, touchdown, last)
        return self._graphic

    def _end_graphic(self) -> None:
        """Forget the graphic and what was drawn for after it."""
        self._graphic = self._coming = self._new = None

    def _show_graphic(
        self,
        graphic: TouchdownShow,
        display: Display,
        window: Rect,
        picture: Picture,
        cut_at: float | None,
        opacity: float,
    ) -> None:
        """Show a touchdown's graphic in place of the bar."""
        rows = bar_rows(self.bar, graphic.width)
        place = self._find_place(graphic.width, rows, window, picture, None)
        left = window.left + picture.left
        right = round(left + GAME_WIDTH * picture.scale)
        area = graphic.find_area(place, round(left), right)
        new = self._find_new(self._find_coming(graphic, display), graphic.width)
        now = time.monotonic()
        shown = graphic.paint(display, new, area, place.left, now)
        graphic.begin(time.monotonic())
        if cut_at is not None:
            end = round(left + cut_at * picture.scale)
            shown = shown[:, : max(end - area.left, 0)]
        self.visible = True
        self.sheet.draw(SCORE, shown, area.left, area.top, opacity)

    def _find_coming(self, graphic: TouchdownShow, display: Display) -> Display:
        """Return the score that the bar comes back with after a graphic."""
        before = self._wanted
        if graphic.graphic.has_points or display.flag or before is None:
            return display
        if find_scorer(before, display) is None:
            return display
        return replace(
            display, away_points=before.away_points, home_points=before.home_points
        )

    def _find_new(self, display: Display, width: int) -> np.ndarray:
        """Return the bar for after a graphic, drawn in the background.

        Until the first one is drawn it is the bar of before, which is what shows then.
        """
        wanted = replace(
            display,
            touchdown=None,
            flag=False,
            penalty=None,
            field_goal=None,
            wind=None,
        )
        if self._coming is not None and self._coming.done():
            # Out of its place first: one that failed must not fail again and again.
            coming, self._coming = self._coming, None
            self._new = coming.result()
        if self._coming is None and (self._new is None or self._new.display != wanted):
            self._coming = self.worker.submit(_draw, self.bar, wanted, width, self.art)
        assert self._last is not None
        new = self._last if self._new is None else self._new.layers.whole
        return new if self.edge == ON else self._lay(new)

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
        """Tell whether a new down, a flag or a new score is animated, until its end is
        drawn."""
        if not self.visible:
            return False
        show, kick = self._show, self._kick
        # A last picture comes after the end, with all of it and the newest clocks.
        return (
            self._run is not None
            or self._graphic is not None
            or self._new_score is not None
            or self._moved
            or (show is not None and show.is_moving(time.monotonic()))
            or (kick is not None and kick.has_moved)
        )

    def _find_picture(self, display: Display, width: int) -> np.ndarray:
        """Return the bar as it is to be now, with a new score on its way if there is
        one."""
        # First, as drawing it takes a while: what else is new then starts with it.
        new_score = self._find_new_score(display, width)
        picture = self._find_flagged(display, width)
        self._beside = None
        if new_score is None:
            return picture
        picture = new_score.paint(picture, time.monotonic())
        beside = new_score.paint_beyond(len(picture))
        if beside is not None:
            self._beside = beside, new_score.stage.is_away
        return picture

    def _find_new_score(self, display: Display, width: int) -> NewScore | None:
        """Return the change to a new score that is under way, None if there is none.

        As a new down, it only comes on a bar that was there. Under a flag, which can
        cover the score, the new one is just there.
        """
        drawn, before, self._wanted = self._drawn, self._wanted, display
        is_new = drawn is None or not self.visible or drawn.width != width
        if is_new or before is None or display.flag or self._show is not None:
            self._new_score = None
            return None
        scorer = find_scorer(before, display)
        if scorer is not None:
            self._new_score = NewScore(
                self.bar, width, self.art, before, display, scorer
            )
            return self._new_score
        new_score = self._new_score
        if new_score is None:
            return None
        is_other = before.points != display.points
        if is_other or new_score.is_over(time.monotonic()):
            # Taken back, or done.
            self._new_score = None
            return None
        new_score.take(display, self.worker)
        return new_score

    def _find_flagged(self, display: Display, width: int) -> np.ndarray:
        """Return the bar below a new score, with a flag if there is one."""
        now, before = time.monotonic(), self._drawn
        # As a new down, a flag only comes in on a bar that was there.
        is_new = before is None or not self.visible or before.width != width
        if is_new:
            self._show = self._tinted = self._tinting = self._drawing = None
        was_up = self._show is not None
        show = self._show = self._find_show(display, now, is_new)
        if show is not None and show.holds(now):
            display = replace(show.display, **clocks_of(display))
        below = self._find_below(display, now)
        if not is_new and self._is_new_there(show, was_up, below):
            # A new down is just there below a flag, which then uncovers it.
            self._drawn = None
        moves = show is not None and show.is_moving(now)
        if not moves:
            # What is still being drawn would be old by the time that it is used.
            self._tinting = self._drawing = None
        bar = self._find_settled(below) if moves else None
        if bar is None:
            bar = self._find_bar(below, width)
        drawn, self._moved = self._drawn, moves
        if show is None or drawn is None:
            self._tinted = None
            return bar
        tinted = self._find_tinted(show, drawn, moves)
        # Asked again, as the bar may have been drawn meanwhile.
        return show.paint(bar, drawn.layers, tinted, self.art, time.monotonic())

    def _find_show(self, display: Display, now: float, is_new: bool) -> Show | None:
        """Return the flag that is up or goes away now, None if there is none."""
        show = self._show
        if show is not None:
            show.take(display, now)
            if show.is_over(now):
                show = None
        if not display.flag or (show is not None and show.times(now).leaves is None):
            return show
        if not self.bar.flag_in_box:
            # A box that is just opening is open at once: so it can close right away,
            # as the flag comes up beside it.
            self._run = None
        return Show(self.bar, display, now, is_new)

    def _is_new_there(self, show: Show | None, was_up: bool, below: Display) -> bool:
        """Tell whether something new is below a flag that lies on it."""
        if self._drawn is None or self._run is not None or not self.bar.flag_in_box:
            return False
        return was_up and not is_same_but_clocks(self._drawn.display, below)

    def _find_below(self, display: Display, now: float) -> Display:
        """Return the score as it is drawn below a flag.

        A box that moves with the ball is closed as long as the flag is up, so there the
        bar has to know of it.
        """
        if self.bar.flag_in_box:
            return under_flag(self.bar, display)
        show = self._show
        is_closed = display.flag or (show is not None and show.keeps_down_closed(now))
        return replace(display, flag=is_closed, penalty=None)

    def _find_settled(self, display: Display) -> np.ndarray | None:
        """Return the bar below a flag that moves; None if more than a clock is new.

        Drawing it takes longer than a picture of the flag, so the last one stays until
        the new one is drawn in the background.
        """
        last = self._drawn
        if last is None or self._run is not None:
            return None
        if not is_same_but_clocks(last.display, display):
            return None
        if self._drawing is not None and self._drawing.done():
            # Out of its place first: one that failed must not fail again and again.
            drawing, self._drawing = self._drawing, None
            drawn = drawing.result()
            if is_same_but_clocks(drawn.display, display):
                last = self._drawn = drawn
        if last.display != display and self._drawing is None:
            self._drawing = self.worker.submit(
                _draw, self.bar, display, last.width, self.art
            )
        return last.layers.whole

    def _find_tinted(self, show: Show, drawn: _Drawn, moves: bool) -> np.ndarray | None:
        """Return the bar with the looks that a flag gives the teams, if it does.

        The newest clocks are drawn in the background while something moves.
        """
        looks = show.looks
        if looks == (None, None):
            return None
        if self._tinting is not None and self._tinting.done():
            tinting, self._tinting = self._tinting, None
            self._tinted = tinting.result()
        last, wanted = self._tinted, (drawn.display, drawn.width)
        if last is not None and (last.looks, last.width) == (looks, drawn.width):
            if last.display == drawn.display:
                return last.picture
            if moves and is_same_but_clocks(last.display, drawn.display):
                if self._tinting is None:
                    self._tinting = self.worker.submit(
                        _tint, self.bar, *wanted, self.art, looks
                    )
                return last.picture
        self._tinted = _tint(self.bar, *wanted, self.art, looks)
        return self._tinted.picture

    def _find_bar(self, display: Display, width: int) -> np.ndarray:
        """Return the bar itself: as drawn, or on its way to a new down."""
        before = self._drawn
        # A new down is just there if the bar was away or had another size.
        if before is None or not self.visible or before.width != width:
            self._run = before = None
        run, ahead = self._run, None
        if run is not None:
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
