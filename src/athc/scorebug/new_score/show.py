"""A new score on a bar, from its first picture to its last."""

from collections.abc import Callable
from concurrent.futures import Future
from dataclasses import replace
from typing import Any, Protocol

import numpy as np

from athc.scorebug.bars import Bar, SideLook, bar_rows, draw_layers
from athc.scorebug.display import Display, is_same_but_clocks
from athc.scorebug.new_score import cbs, espn, fox, nbc, netflix, prime, world
from athc.scorebug.new_score.parts import Parts, ScoreChange, Stage

# The most points that can come at once: a touchdown with a two-point play, if the score
# between them was never seen. More than that is another place in the video.
MOST_POINTS = 8
# By the plate, so that the league's version of a bar does it as its network.
CHANGES: dict[str, ScoreChange] = {
    "cbs": cbs.NEW_SCORE,
    "fox": fox.NEW_SCORE,
    "nbc": nbc.NEW_SCORE,
    "prime": prime.NEW_SCORE,
    "espn": espn.NEW_SCORE,
    "netflix": netflix.NEW_SCORE,
    "world": world.NEW_SCORE,
}


class Worker(Protocol):
    """Draws in the background."""

    def submit(self, do: Callable[..., Any], /, *how: Any) -> Future[Any]: ...


def find_scorer(before: Display, after: Display) -> bool | None:
    """Tell whether the visitors scored between these two; None if nobody did.

    That is so as well if it cannot be one score of the same game.
    """
    if (before.away_name, before.home_name) != (after.away_name, after.home_name):
        return None
    away = after.away_points - before.away_points
    home = after.home_points - before.home_points
    if min(away, home) != 0 or not 0 < max(away, home) <= MOST_POINTS:
        return None
    return away > 0


def _teams_of(display: Display) -> tuple[str, ...]:
    """Return the names of both teams: the color of one can depend on the other."""
    return (
        display.away_name,
        display.away_nickname,
        display.home_name,
        display.home_nickname,
    )


def _draw_bare(
    bar: Bar,
    display: Display,
    width: int,
    art: str,
    is_away: bool,
    without: tuple[Parts, ...],
) -> dict[Parts, np.ndarray]:
    """Draw the bar itself without parts of the side that scored."""
    bare, rows = {}, bar_rows(bar, width)
    for parts in without:
        look = SideLook(hides=parts)
        looks = (look, None) if is_away else (None, look)
        bare[parts] = draw_layers(bar, display, width, art, looks).whole[-rows:]
    return bare


class NewScore:
    """The change to a new score that is under way on a bar."""

    def __init__(
        self,
        bar: Bar,
        width: int,
        art: str,
        before: Display,
        after: Display,
        is_away: bool,
    ) -> None:
        self.change = CHANGES[bar.plate]
        bare = _draw_bare(bar, after, width, art, is_away, self.change.without)
        self.stage = Stage(bar, width, art, before, after, is_away, 0, bare)
        self.lasts = self.change.lasts(self.stage.gained)
        # It starts with its first picture, as all that is drawn before takes a while.
        self._since: float | None = None
        self._drawing: tuple[Display, Future[dict[Parts, np.ndarray]]] | None = None

    def is_over(self, now: float) -> bool:
        """Tell whether all of it has been seen."""
        return self._since is not None and now >= self._since + self.lasts

    def take(self, display: Display, worker: Worker) -> None:
        """Go on with something else new on the bar, once that is drawn in the
        background. The clocks are not on the side of a team."""
        stage = self.stage
        if self._drawing is not None and self._drawing[1].done():
            (drawn, drawing), self._drawing = self._drawing, None
            news: dict[str, Any] = {"after": drawn, "bare": drawing.result()}
            if _teams_of(drawn) != _teams_of(stage.after):
                # A name was read or put right, so what was drawn is of another team.
                news |= {"texts": {}, "emblems": []}
            self.stage = stage = replace(stage, **news)
        if self._drawing is None and not is_same_but_clocks(display, stage.after):
            drawing = worker.submit(
                _draw_bare,
                stage.bar,
                display,
                stage.width,
                stage.art,
                stage.is_away,
                self.change.without,
            )
            self._drawing = display, drawing

    def paint(self, picture: np.ndarray, now: float) -> np.ndarray:
        """Return the bar with the score on its way to the new one."""
        if self._since is None:
            self._since = now
        self.stage = replace(self.stage, seconds=now - self._since)
        # A two-point play can have something above the bar.
        rows = bar_rows(self.stage.bar, self.stage.width)
        painted = self.change.paint(picture[-rows:], self.stage)
        above = picture[:-rows]
        return np.concatenate([above, painted]) if len(above) else painted

    def paint_beyond(self, rows: int) -> np.ndarray | None:
        """Return what flies out of the bar beside the team that scored, if anything
        does, for a picture of the bar with this many rows."""
        paint = self.change.paint_beyond
        if paint is None:
            return None
        beside = paint(self.stage)
        return np.pad(beside, ((rows - len(beside), 0), (0, 0), (0, 0)))
