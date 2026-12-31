"""Which look the score has and how big it is, remembered between runs."""

from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Self

from athc.scorebug.bars import ARTS, BARS, WORLD, WORLD_PNFL
from athc.scorebug.picture import GAME_WIDTH, ON, PLACES
from athc.scorebug.settings import load_last_used, save_last_used

BASIC = "basic"
STYLES = (BASIC, *BARS)
# The size goes from the smallest, which still shows, to where a style is as wide as the
# game. In between is the usual one.
LEAST, USUAL, MOST = 0, 100, 200
STEP = 2
# How big the smallest is: a part of a style's usual width. The world feed's bar is so
# wide and flat that it goes evenly from this part of the game's width to all of it.
SMALLEST_SHARE = 0.25
WIDE, WIDE_SMALLEST = (WORLD, WORLD_PNFL), 0.5
# How transparent the score is over a scoreboard that stays, in percent: from nothing at
# 0, which is solid, up to this, where it is gone; and how far one press goes.
GONE = 100
TRANSPARENCY_STEP = 1
# How wide the plain text gets with the longest names, such as San Francisco.
BASIC_WIDTH = 360


@dataclass
class Look:
    """The look in use. The size and the place are the same for every style."""

    style: str = BASIC
    size: int = USUAL
    # Whether it is above the game's picture, on it or under it.
    edge: str = ON
    # Which team pictures the bars have.
    logos: str = ARTS[0]
    # Whether the score stays away from the snap to the results of the play.
    hide_at_snap: bool = False
    # How transparent the score is over a scoreboard that stays: one percent for all
    # styles.
    transparency: int = 0
    # Whether the next step makes it more solid. Never remembered.
    _turns_solid: bool = field(default=False, compare=False, repr=False)
    # Never remembered, so the score always shows after a new start.
    hidden: bool = False

    @property
    def share(self) -> float:
        """How big the size makes the style in use, as a part of its usual width."""
        widest = GAME_WIDTH / self._usual_width
        if self.style in WIDE:
            return widest * (WIDE_SMALLEST + (1 - WIDE_SMALLEST) * self.size / MOST)
        if self.size <= USUAL:
            return SMALLEST_SHARE + (1 - SMALLEST_SHARE) * self.size / USUAL
        return 1 + (widest - 1) * (self.size - USUAL) / (MOST - USUAL)

    def zoom(self, steps: int) -> None:
        """Make the score bigger or, with fewer than no steps, smaller."""
        self.size = max(LEAST, min(self.size + steps * STEP, MOST))

    @property
    def _usual_width(self) -> float:
        """How wide the style in use is, in game coordinates."""
        return BASIC_WIDTH if self.style == BASIC else BARS[self.style].width

    def next_place(self) -> None:
        """Go to the next place further down; after the last one, start at the top."""
        self.edge = PLACES[(PLACES.index(self.edge) + 1) % len(PLACES)]

    def reset(self) -> None:
        """Go back to the usual size, on the picture."""
        self.size, self.edge = USUAL, ON

    def fade(self) -> None:
        """Go one step on with how transparent it is over the scoreboard.

        It starts solid, and turns around only at the ends.
        """
        if self.transparency in (0, GONE):
            self._turns_solid = self.transparency == GONE
        step = -TRANSPARENCY_STEP if self._turns_solid else TRANSPARENCY_STEP
        self.transparency = max(0, min(self.transparency + step, GONE))

    def next_logo(self) -> None:
        """Go to the next kind of team pictures, for every bar."""
        self.logos = ARTS[(ARTS.index(self.logos) + 1) % len(ARTS)]

    def next_style(self) -> None:
        """Go to the next style; after the last one, hide, and then start over."""
        if self.style == STYLES[-1] and not self.hidden:
            self.hidden = True
            return
        self.hidden = False
        self.style = STYLES[(STYLES.index(self.style) + 1) % len(STYLES)]

    def copy(self) -> Self:
        """Return the same look for another window, which then goes its own way.

        A hidden one shows there.
        """
        return replace(self, hidden=False)

    def is_like(self, other: Self) -> bool:
        """Tell whether both are the same but for hiding, which is never remembered."""
        return self.copy() == other.copy()

    def save(self, file: Path) -> None:
        """Keep it for the next run."""
        look = {
            "style": self.style,
            "logos": self.logos,
            "hide_at_snap": self.hide_at_snap,
            "transparency": self.transparency,
            "size": self.size,
            "edge": self.edge,
        }
        save_last_used(file, look)


def load_look(file: Path) -> Look:
    """Return the look of the last run, with the usual for whatever makes no sense."""
    saved, usual = load_last_used(file), Look()
    # Earlier versions kept how well it shows instead.
    shows = saved.get("scoreboard_visibility")
    if type(shows) is int:
        saved.setdefault("transparency", GONE - shows)

    def pick(name: str, *choices: str) -> str:
        return saved[name] if saved.get(name) in choices else getattr(usual, name)

    def number(name: str, least: int, most: int) -> int:
        value = saved.get(name)
        # A bool counts as an int in Python, and is no number here.
        if type(value) is int and least <= value <= most:
            return value
        return getattr(usual, name)

    return Look(
        pick("style", *STYLES),
        number("size", LEAST, MOST),
        pick("edge", *PLACES),
        pick("logos", *ARTS),
        saved.get("hide_at_snap") is True,
        number("transparency", 0, GONE),
    )
