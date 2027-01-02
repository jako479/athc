"""What the networks' new scores share: what each one is, and what it is painted with.

Places are in pixels of the bar's plate, which are those of a 1080p picture, and times
in seconds since the last picture with the old score as it was.
"""

from collections.abc import Callable
from dataclasses import dataclass, field, replace

import numpy as np

from athc.scorebug.bars import (
    Bar,
    Part,
    Side,
    Words,
    draw_emblem,
    draw_on_side,
    find_scale,
    paint_sides,
    record_color,
)
from athc.scorebug.display import Display

# What is left out of the side of the team that scored.
type Parts = frozenset[Part]

POINTS: Parts = frozenset({Part.POINTS})


@dataclass(frozen=True)
class Stage:
    """All that a network's new score is painted with."""

    bar: Bar
    width: int
    art: str
    # The score with the points from before, and as it is now.
    before: Display
    after: Display
    # Whether the visitors scored.
    is_away: bool
    seconds: float
    # The bar of now without parts of the side that scored.
    bare: dict[Parts, np.ndarray]
    # Every text that was drawn for it so far: they are the same in every picture.
    texts: dict[tuple[str, Words | None], np.ndarray] = field(default_factory=dict)
    # The team's helmet or logo, once it was asked for.
    emblems: list[np.ndarray] = field(default_factory=list)

    @property
    def scale(self) -> float:
        """How many pixels one of the plate has."""
        return find_scale(self.bar, self.width)

    @property
    def side(self) -> Side:
        """Where the things of the team that scored go."""
        return self.bar.away if self.is_away else self.bar.home

    @property
    def old(self) -> int:
        """The points that the team had."""
        return points_of(self.before, self.is_away)

    @property
    def new(self) -> int:
        """The points that it has now."""
        return points_of(self.after, self.is_away)

    @property
    def gained(self) -> int:
        """How many it scored."""
        return self.new - self.old

    def without(self, *parts: Part) -> np.ndarray:
        """Return the bar of now without these parts of the side that scored.

        Only what the network asked for in `ScoreChange.without` is there: each takes
        too long to draw for a step of a change.
        """
        return self.bare[frozenset(parts)]

    @property
    def emblem(self) -> np.ndarray:
        """The team's helmet or logo alone, as large as the bar itself."""
        if not self.emblems:
            self.emblems.append(
                draw_emblem(
                    self.bar, self.after, self.width, self.art, is_away=self.is_away
                )
            )
        return self.emblems[0]

    @property
    def record(self) -> np.ndarray | None:
        """The team's wins and losses alone, in their place; None if it shows none."""
        text = self.after.away_record if self.is_away else self.after.home_record
        words = self.side.record
        if not text or words is None:
            return None
        paint = paint_sides(self.bar, self.after, self.art)[0 if self.is_away else 1]
        ink = paint.record_ink or words.color or record_color(self.bar, paint.color)
        return self.text(text, replace(words, color=ink))

    def text(self, text: str, words: Words | None = None) -> np.ndarray:
        """Return a text alone, as large as the bar itself, in the team's ink.

        It is where its points are, and looks like them, if no other words are given.
        """
        drawn = self.texts.get((text, words))
        if drawn is None:
            drawn = draw_on_side(
                self.bar,
                self.after,
                self.width,
                self.art,
                is_away=self.is_away,
                text=text,
                words=words,
            )
            self.texts[text, words] = drawn
        return drawn


@dataclass(frozen=True)
class ScoreChange:
    """How a network goes from one score to the next."""

    # Paints it on the bar as it is now, which has the new points already. It paints
    # over the points of the team that scored for as long as it lasts.
    paint: Callable[[np.ndarray, Stage], np.ndarray]
    # How long it takes, by how many points were scored.
    lasts: Callable[[int], float]
    # Which bars without a part of that side it needs.
    without: tuple[Parts, ...] = (POINTS,)
    # Paints what flies out of the bar beside the team that scored: a picture with the
    # bar's own rows, and as wide as it flies.
    paint_beyond: Callable[[Stage], np.ndarray] | None = None


def points_of(display: Display, is_away: bool) -> int:
    """Return the points of the visitors or the home team."""
    return display.away_points if is_away else display.home_points
