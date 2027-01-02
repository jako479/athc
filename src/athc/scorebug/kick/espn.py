"""ESPN's field goal tab: a dark strip on top of the bar, over the team that kicks.

A plain white strip grows up out of the bar. The words come on it, white on white, and
then it turns dark under them. It goes the same way backward and faster: it turns white,
until the words drown in it, and sinks back into the bar. ESPN never shows the wind.

Everything was measured picture by picture on ESPN's own broadcasts. The bar is a little
larger there than its plate, so the places here are theirs divided by 1.064. At rest it
is the tab that the bar has on a two-point play, with other words.
"""

from functools import lru_cache
from math import ceil

import cv2
import numpy as np
from PIL import Image, ImageOps

from athc.scorebug.bars import _open, _paint
from athc.scorebug.changes import at
from athc.scorebug.kick.parts import Canvas, Kick, Stage, by_picture
from athc.scorebug.penalty.parts import BLACK, Letters, Patch, fill, write
from athc.scorebug.teams import Color

# Where it starts over the visitors and over the home team, how wide it is, and how far
# it rises above the bar.
AWAY_LEFT, HOME_LEFT = 19, 638
WIDTH, RISE = 327, 41

# How far it is still down in the bar, how white it is, and how solid its words are.
RISES = by_picture(RISE, 38.8, 26.1, 17.5, 11.7, 7.1, 3.9, 2.1, 0.4, 0)
TURNS_DARK = by_picture(
    *(1, 0.985, 0.96, 0.915, 0.83, 0.73, 0.615, 0.49, 0.33, 0.175, 0.01, 0), first=5
)
WORDS_COME = by_picture(0, 0.3, 0.5, 0.75, 0.95, 1, first=4)
# The same when it goes. At the very end it fades as well.
SINKS = by_picture(0, 0, 0.3, 1.4, 3.2, 6.1, 10.1, 14.4, 20.1, 26.8, 34.4, RISE)
TURNS_WHITE = by_picture(0, 0.205, 0.6, 0.867, 0.98, 1)
WORDS_GO = by_picture(1, 1, 0.95, 0.75, 0.35, 0)
FADES = by_picture(1, 0.85, 0.38, 0, first=8)

WHITE: Color = (248, 248, 248)
# The white leaves the line along its top free. That gets darker, and as dark a line
# shows on both sides of it.
LINE = 2.2
BESIDE = 1.3
LINE_DARK = 0.55
ROUND = 2

WORDS = "{}-YARD ATTEMPT"
LETTERS = Letters(16.9, 728, 102, size=13.5, open=446, gap=0.043)
WORDS_COLOR: Color = (255, 255, 255)
# The middle and the foot of the words, from the tab's upper left corner.
WORDS_MIDDLE, WORDS_FOOT = 164.3, 30.7
# The dark edge around the letters: how wide and how solid it is.
EDGE, EDGE_DARK = 1.6, 0.8


def paint(canvas: Canvas, stage: Stage) -> None:
    """Lay the bar on the canvas, and its tab as far as it is out of it."""
    canvas.lay_bar()
    since, leaves = stage.tab.since, stage.tab.leaves
    if since is None:
        return
    if leaves is None:
        down, white = at(RISES, since), at(TURNS_DARK, since)
        words, solid = at(WORDS_COME, since), 1.0
    else:
        down, white = at(SINKS, leaves), at(TURNS_WHITE, leaves)
        words, solid = at(WORDS_GO, leaves), at(FADES, leaves)
    if down >= RISE or solid <= 0:
        return
    left = AWAY_LEFT if stage.field_goal.by_away else HOME_LEFT
    scale = canvas.scale
    # What is still down in the bar does not show.
    above = (left - 2 * BESIDE, -RISE - 1, left + WIDTH + 2 * BESIDE, 0)
    text = WORDS.format(stage.field_goal.yards)
    place = left + WORDS_MIDDLE, WORDS_FOOT - RISE
    layers = (
        (_draw_tab(scale, stage.paint.color, stage.field_goal.by_away), 1.0),
        (_draw_line(scale, left), LINE_DARK * white),
        (_draw_white(scale, left), white),
        # Hardly anything of the dark edge is left as soon as the tab is gray.
        (_draw_edge(scale, text, place), EDGE_DARK * words * (1 - white) ** 3),
        (write(scale, text, LETTERS, place, WORDS_COLOR), words),
    )
    for patch, opacity in layers:
        canvas.lay(patch, down=down, opacity=opacity * solid, inside=above)


@lru_cache(maxsize=4)
def _draw_tab(scale: float, color: Color, over_away: bool) -> Patch:
    """Return the tab of a two-point play without its words.

    Over the home team it is turned around, as there.
    """
    tab = np.asarray(_open("bars/espn_two_point.png"))
    team = np.asarray(_open("bars/espn_two_point_team.png").convert("L"))[..., None]
    colors = _paint(tab[..., :3].astype(np.float32), team / np.float32(255), color)
    picture = Image.fromarray(np.dstack([colors.astype(np.uint8), tab[..., 3]]))
    if not over_away:
        picture = ImageOps.mirror(picture)
    rows = ceil(RISE * scale)
    size = max(round(WIDTH * scale), 1), rows
    pixels = np.asarray(picture.resize(size, Image.Resampling.LANCZOS), np.float32)
    left = round((AWAY_LEFT if over_away else HOME_LEFT) * scale)
    return Patch(pixels, left, -rows)


def _draw_line(scale: float, left: float) -> Patch:
    """Return the dark that shows along the top and both sides of the white."""
    corners = (left - BESIDE, -RISE), (left + WIDTH + BESIDE, 0)
    return fill(scale, corners, BLACK, radius=ROUND)


def _draw_white(scale: float, left: float) -> Patch:
    """Return the white that lies on the tab."""
    # Its lower corners, which are as round, are down in the bar.
    corners = (left, LINE - RISE), (left + WIDTH, 2 * ROUND)
    return fill(scale, corners, WHITE, radius=ROUND)


@lru_cache(maxsize=4)
def _draw_edge(scale: float, text: str, place: tuple[float, float]) -> Patch:
    """Return the dark edge around the letters."""
    words = write(scale, text, LETTERS, place, BLACK)
    size = 2 * max(round(EDGE * scale), 1) + 1
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
    pixels = words.pixels.copy()
    pixels[..., 3] = cv2.dilate(pixels[..., 3], kernel)
    return Patch(pixels, words.left, words.top)


# The tab needs room above the bar, and none beside it.
KICK = Kick(paint, rise=RISE, reach=0, tab=16 / 30, tab_goes=11 / 30)
