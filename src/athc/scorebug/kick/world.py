"""The world feed's field goal tab.

It is the tab of a two-point play with other words. It rises from behind the bar over
the team that kicks, and sinks back, both as the tab of a penalty does: measured on a
field goal of 2026, the pictures of both are the same within about a pixel.
"""

from dataclasses import replace
from functools import lru_cache
from math import ceil
from typing import cast

import numpy as np

from athc.scorebug.bars import BARS, WORLD, Bar, Tab, _colored_tab, find_scale
from athc.scorebug.changes import at
from athc.scorebug.kick.parts import Canvas, Kick, Stage
from athc.scorebug.penalty.parts import Patch
from athc.scorebug.penalty.world import (
    NAME_GOES,
    TAB_COMES,
    TAB_GOES,
    TAB_RISES,
    TAB_SINKS,
)
from athc.scorebug.teams import Color

# That of a two-point play, which the league's version of the bar has as well.
TAB = cast(Tab, BARS[WORLD].two_point_tab)


def paint(canvas: Canvas, stage: Stage) -> None:
    """Lay the bar with its tab on the canvas."""
    since, leaves = stage.tab.since, stage.tab.leaves
    if since is not None:
        hidden, opacity, words = at(TAB_RISES, since), at(TAB_COMES, since), 1.0
        if leaves is not None:
            hidden = 1 - (1 - hidden) * (1 - at(TAB_SINKS, leaves))
            opacity *= at(TAB_GOES, leaves)
            words = at(NAME_GOES, leaves)
        if hidden < 1:
            _raise_tab(canvas, stage, hidden, opacity, words)
    canvas.lay_bar()


def _raise_tab(
    canvas: Canvas, stage: Stage, hidden: float, opacity: float, words: float
) -> None:
    """Lay the tab on the canvas with so much of it behind the bar.

    Its words fade sooner than the tab itself.
    """
    text = f"{stage.field_goal.yards}-YD FG ATT"
    over_away, color = stage.field_goal.by_away, stage.paint.color
    tab = _draw_tab(stage.bar, stage.width, over_away, color, text)
    if words < 1:
        plain = _draw_tab(stage.bar, stage.width, over_away, color, "")
        mixed = plain.pixels + (tab.pixels - plain.pixels) * np.float32(words)
        tab = Patch(mixed, tab.left, tab.top)
    down = hidden * TAB.rise
    above = (0, -TAB.rise - 1 / stage.scale, stage.width / stage.scale, 0)
    canvas.lay(tab, down=down, opacity=opacity, inside=above)


@lru_cache(maxsize=8)
def _draw_tab(bar: Bar, width: int, over_away: bool, color: Color, text: str) -> Patch:
    """Return the tab at rest with these words, where a two-point play has its own."""
    scale = find_scale(bar, width)
    size = max(round(TAB.width * scale), 1), ceil(TAB.rise * scale)
    pixels = np.asarray(_colored_tab(bar, replace(TAB, words=text), color, size, scale))
    left = round((TAB.away_left if over_away else TAB.home_left) * scale)
    return Patch(pixels.astype(np.float32), min(left, width - size[0]), -size[1])


KICK = Kick(
    paint,
    rise=TAB.rise,
    reach=0,
    tab=TAB_RISES[-1][0],
    tab_goes=TAB_SINKS[-1][0],
)
