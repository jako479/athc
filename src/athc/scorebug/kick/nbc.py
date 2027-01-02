"""NBC's field goal tab, and its dome with the wind.

The tab is a longer end of the bar on the side of the team that kicks. Short lights run
along its coming edges, its color spreads from the logo outward in slats, and the
distance glides in after it. When it goes, the team's name shows for a moment as if cut
in glass. The dome opens from the middle above the clock. For both of them the circle
with the clocks gets smaller.
"""

from collections.abc import Iterator
from dataclasses import dataclass, replace
from functools import lru_cache
from itertools import pairwise

import cv2
import numpy as np

from athc.scorebug.bars import _luminance
from athc.scorebug.changes import NBC_WIDE, Table, along, at
from athc.scorebug.colors import Paint
from athc.scorebug.kick.parts import Canvas, Kick, Stage, Times, by_picture
from athc.scorebug.penalty import nbc as flag
from athc.scorebug.penalty.parts import (
    Board,
    Letters,
    Patch,
    text_width,
    write,
    write_once,
)
from athc.scorebug.teams import Color, find_team
from athc.scorebug.touchdown.nbc import Ready

# Places are in pixels of the plate, and across they are counted from the middle of the
# bar, which all of it is mirrored around. Tables go by the seconds since something
# began to come or to go, or by the places that their comment names.
WHITE: Color = (255, 255, 255)
INK: Color = (31, 33, 38)

# --- The circle with the clocks ---
# How large it is while the tab or the dome comes, and while they go.
TAB_SHRINKS = by_picture(
    *(1, 0.965, 0.935, 0.9, 0.865, 0.835, 0.8, 0.815, 0.85, 0.885, 0.9)
)
DOME_SHRINKS = by_picture(
    *(1, 0.965, 0.935, 0.9, 0.865, 0.835, 0.797, 0.805, 0.825, 0.845, 0.85)
)
TAB_GROWS = by_picture(
    *(0.9, 0.875, 0.85, 0.83, 0.8, 0.82, 0.855, 0.9, 0.95, 0.985, 1), first=2
)
DOME_GROWS = by_picture(
    *(0.85, 0.845, 0.835, 0.815, 0.8, 0.8, 0.825, 0.88, 0.925, 0.97, 0.995, 1), first=1
)
# The light in it, which flashes up on the way, and how much stronger that is on the
# side it runs in from or out to.
LIGHT_COMES = by_picture(
    *(0, 0.035, 0.065, 0.21, 0.11, 0.045, 0.03, 0.025, 0.02, 0.03, 0.045)
)
LIGHT_GOES = by_picture(
    *(0.045, 0.025, 0.012, 0.02, 0.027, 0.045, 0.11, 0.17, 0.055, 0.035, 0.02, 0)
)
LIGHT_SIDE = by_picture(0, 0.5, -0.5, 0, first=2)
# So far from its middle the box with the down is not behind it, and its rows.
BESIDE = 80
BELOW = (104, 136)

# --- The tab ---
# Its rows, which are those of the teams' part of the bar, and where its end is at the
# foot if there is room for all of it. The bar ends at the picture's own edge here, and
# so much is free beyond the tab at least.
TOP, FOOT = 32.8, 104.2
END = 881.5
EDGE = NBC_WIDE / 2
BEYOND = 6
# How far its end is further in, by the row.
CURVE: Table = tuple(
    zip(
        (
            *(32.8, 33.4, 34.4, 35.6, 37, 38.5, 40, 41.5, 43, 46, 49, 52, 55, 58, 61),
            *(64, 67, 70, 73, 76, 79, 82, 85, 88, 91, 94, 97, 100, 104.2),
        ),
        (
            *(102, 92, 84, 77.5, 72, 66.8, 62.3, 58.9, 55.8, 50.1, 45.6, 41.5, 37.7),
            *(33.7, 30.2, 27, 24.1, 21.3, 18.8, 16.4, 14.1, 11.9, 9.8, 7.9, 6, 4.2),
            *(2.4, 1.1, 0),
        ),
        strict=True,
    )
)
# Its text, where there is room for all of it: how wide that is at most, the rows that
# its end and the bar's are looked up in, and the least space to either of them.
NUMBER = Letters(34.5, weight=860, width=142, slant=-10, size=40, open=560)
HYPHEN = replace(NUMBER, weight=600)
WORDS = Letters(26.5, weight=680, width=151, slant=-10, size=40, open=603)
NUMBER_FOOT, WORDS_FOOT = 85, 82
TEXT_WIDE = 281
TEXT_GAP = 4
TEXT_ROWS = (85, 55)
TEXT_SPACE = (20, 14)
# Its middle is a little further in than that of the space.
TEXT_IN = 7.5
# Smaller than this it would be hard to read. Then the tab lies above the outer part of
# the half instead, behind the bar: so many rows higher, from here on, up to there.
LEAST = 0.5
HIGHER = 58
ABOVE = (292, 479)
ABOVE_SPACE = (16, 10)
# The text is then in the middle of what shows above the bar.
ABOVE_TEXT_UP = 6.5
# Its inner end is a part as round as the outer one.
ABOVE_ROUND = 0.25

# How solid it is, and its color: that of the team as strong as this in each row, then
# what the color turns into toward the foot, and a white light.
SOLID = 0.88
SHADE: Table = (
    (36, 0.95),
    (39, 0.93),
    (42, 0.9),
    (48, 0.87),
    (54, 0.84),
    (60, 0.79),
    (65, 0.71),
    (68, 0.67),
    (72, 0.67),
    (76, 0.7),
    (80, 0.77),
    (84, 0.84),
    (90, 0.93),
    (96, 1.08),
    (102, 1.18),
)
GLOW: Table = ((72, 0), (78, 0.05), (84, 0.13), (90, 0.3), (96, 0.55), (102, 1))
HAZE: Table = (
    (36, 0.09),
    (40, 0.06),
    (46, 0.02),
    (52, 0),
    (90, 0.01),
    (94, 0.03),
    (99, 0.08),
    (102, 0.11),
)
# It is darker where it meets the bar, by the distance from the middle, and lighter
# along its end, by how far that is: the most in the rows right above the dark ones.
MEETS: Table = ((440, 0.65), (486, 0.8), (496, 0.83), (540, 0.98), (560, 1))
ALONG_END: Table = (
    (0, 0.36),
    (13, 0.32),
    (25, 0.19),
    (37, 0.09),
    (50, 0.02),
    (86, -0.05),
    (141, -0.12),
    (200, -0.02),
    (241, 0),
)
END_ROWS: Table = ((34, 0.6), (50, 0.6), (62, 1), (76, 1), (88, 0.4), (96, 0.1))
# A white team's tab only has a part of this shading.
WHITE_SHADE = 0.3

# The lines along its edges: how thick and solid they are, how light, and how much of
# the team's color at its strongest is in them.
TOP_LINE = (2.9, 0.75, 204, 0.25)
END_LINE = (3.2, 0.95, 236, 0.3)
FOOT_LINE = (2.7, 0.85, 236, 0.5)

# How it comes. Places along its edges and in it are counted from its end inward, for a
# tab with room for all of it. A light runs from the end along the top to the logo.
RUN_HEAD = by_picture(-20, 26, 49, 86, 130, 171, 225, 322, 425, 480, first=4)
RUN_TAIL = by_picture(13, 22, 34, 51, 66, 92, 127, 146, 215, 268, 330, 700, first=5)
RUN_LIGHT = by_picture(0.85, 0.77, 0.68, 0.6, 0.625, 0.65, 0.675, 0.7, first=6)
RUN_ENDS = by_picture(6, 8, 10, 18, 23, 28, first=5)
# Another one from the logo along the foot, which leaves the line there.
FOOT_COMES = by_picture(440, 387, 322, 255, 181, 87, 8, -40, first=7)
FOOT_LIGHT = by_picture(0.45, 0.5, 0.55, 0.6, 0.9, 1, first=8)
# The end lights up from its foot, and the top after it.
END_COMES = by_picture(-44, 4, 112, 170, 700, first=12)
# How white the lines still are: the end, and the other two from and up to these places.
END_WHITE = by_picture(1, 0.767, 0.533, 0.3, 0.15, 0, first=18)
TOP_WHITE = by_picture(-20, 80, 180, 330, 385, 440, 570, 700, first=17)
FOOT_WHITE = by_picture(480, 400, 230, 125, 97, 49, 35, 16, -40, first=17)
# The slats, which have the shape of its end: how far they are apart. Further out than
# COMES has it there is nothing yet, and so much further in there is all of it.
SLATS = 54
COMES = by_picture(
    *(480, 400, 230, 120, 60, 25, -10, -20, -30, -90, -140, -170, -230, -260), first=10
)
COMES_FADE = by_picture(600, 540, 480, 450, 380, 330, 280, 250, first=12)
COMES_CURVE = 1.2
# Behind its full part a slat is at most this solid, and where that begins it has a
# light, so strong and so wide in shares of a slat.
SLATS_THIN = 0.8
SLATS_LIGHT = (0.34, 0.13)
# The full part grows by this power of how solid all of it is, and the thin one is so
# many times as long as what is then missing.
SLATS_FULL, SLATS_TAIL = 1.6, 2.5
# The light at its foot comes a little later.
FOOT_ROWS: Table = ((84, 0), (94, 1))
FOOT_LATE = by_picture(0.8, 0.825, 0.85, 0.875, 0.9, 0.95, 1, first=16)
TEXT_COMES = by_picture(
    *(0, 0.1, 0.3, 0.42, 0.55, 0.64, 0.71, 0.78, 0.85, 0.92, 0.97, 1), first=15
)
TEXT_GLIDES = by_picture(
    *(-35, -31.5, -28, -24, -19.5, -15, -11.5, -7.6, -4.8, -2.2, -1, 0), first=16
)
# The one above the bar comes up from behind it meanwhile, and goes back there.
RISES = by_picture(50, 42, 34, 27, 20, 15, 10, 7, 4, 2.667, 1.333, 0, first=11)
SINKS = by_picture(0, 2, 4, 9, 14, 23, 32, 42, 52, first=7)

# How it goes. What is further in than this is gone, and this much further out all of it
# is still there.
GOES = by_picture(
    *(800, 600, 545, 475, 405, 335, 275, 235, 185, 140, 90, 30, -10), first=5
)
GOES_FADE = 240
# It only breaks up into slats on the way.
GOES_SLATS = by_picture(0, 0.333, 0.667, 1, first=9)
TEXT_GOES = by_picture(1, 0.78, 0.62, 0.4, 0.22, 0, first=6)
TEXT_LEAVES = by_picture(0, 3.3, 6.6, 11, 15, first=7)
# The line at the foot goes with it, and then runs along it once more. The one at the
# top and the end runs back to the logo.
FOOT_GOES = by_picture(
    *(460, 405, 374, 341, 297, 242, 198, 165, 158, 440, 308, 258, 175, 114, 81, 45),
    *(26, 12, 2, -40),
    first=5,
)
TOP_GOES = by_picture(-26, -14, 98, 207, 319, 358, 419, 446, 468, 700, first=13)
LINES_WHITE = by_picture(0, 0.333, 1, first=12)

# The name of the team as if cut in glass: its letters, which are as narrow as this, or
# up to that if its room is small, and its foot. Then from where to where it is there,
# in shares of its width, and how strong it is.
NAME = Letters(57.5, font="impact.ttf", gap=0.02)
NAME_NARROW = (0.75, 0.55)
NAME_FOOT = 97.5
NAME_ROOM = 250
NAME_CUT = 2.6
NAME_COMES = by_picture(-0.2, 0.08, 0.24, 0.45, 0.64, 0.8, 0.92, 1.05, 1.2, first=13)
NAME_GOES = by_picture(-0.2, 0, 0.12, 0.42, 0.62, 0.8, 1.2, first=22)
NAME_STRONG = by_picture(
    *(0, 0.25, 0.4, 0.5, 0.512, 0.525, 0.537, 0.55, 0.567, 0.583, 0.6, 0.5, 0.38),
    *(0.25, 0.15, 0),
    first=13,
)
# A stronger light in it: where its middle is, and how far it reaches.
NAME_LIGHT = by_picture(0, 0.3, 0.55, 0.9, 0.75, 0.4, 0.15, 0, first=18)
NAME_LIT = (0.38, 0.2)
# An arrow on either side of it, which move apart: how far they are from it, when only
# their edge is there, and their shape.
ARROWS = 20.5 / 30, 26.5 / 30
ARROWS_IN = by_picture(13, 22, 42, 43, 66, 73, first=21)
ARROWS_OUT = by_picture(48, 58, 78, 79, 103, 108, first=21)
ARROWS_FULL = 22.5 / 30, 24.5 / 30
ARROW = ((-7, 0), (6.5, -6.5), (3.5, 0), (6.5, 6.5))
ARROW_ROW = 68.8

# --- The dome ---
# It has the shape of the arch of a flag, in the same dark blue for every team. Its
# colors by the row, and the light above its foot: how strong it is from the middle to
# the end, in shares of the way.
DOME_HALF = flag.HALVES[0]
DOME_SOLID = 0.94
DOME_COLORS = (
    (-24, (88, 104, 130)),
    (-22, (58, 72, 98)),
    (-20, (43, 56, 80)),
    (-18, (35, 47, 66)),
    (-15, (29, 39, 56)),
    (2, (32, 42, 58)),
    (6, (37, 48, 67)),
    (9, (46, 59, 84)),
    (12, (55, 71, 97)),
    (14, (62, 78, 104)),
    (18, (58, 77, 106)),
    (20, (72, 92, 118)),
    (22, (90, 108, 130)),
)
STREAK: Color = (172, 194, 226)
STREAK_ROWS: Table = ((12.5, 0), (14, 0.25), (15.2, 0.8), (16.2, 0.8), (17.8, 0))
STREAK_ACROSS: Table = (
    (0.25, 0.1),
    (0.4, 0.3),
    (0.6, 0.95),
    (0.8, 1),
    (0.9, 0.55),
    (0.97, 0),
)
# It is lighter toward its ends.
DOME_END: Table = ((0, 0.16), (20, 0.06), (45, 0))
DOME_EDGE: Color = (196, 207, 220)
DOME_EDGE_SOLID = 0.85
DOME_EDGE_THICK = 1.7
# Nearer to the middle than this its edge is only in the rows at its top.
DOME_STRAIGHT = 175
LABEL = Letters(20.3, weight=560, width=135, size=40, open=468, gap=0.03)
SPEED = Letters(20.3, weight=820, width=106, size=40, open=468)
LABEL_INK: Color = (194, 206, 228)
SPEED_INK: Color = (236, 241, 250)
LABEL_GAP = 13
WIND_FOOT = 5

# How it opens from the middle: how far to either side the white is, and the blue after
# it. Then how solid that white is, the texts, and the edge.
OPENS_WHITE = by_picture(-34, 14, 90, 162, 228, 262, 300, first=5)
OPENS = by_picture(-37, 17, 89, 161, 222, 262, 300, first=6)
WHITE_OPENS = by_picture(0.95, 0.9, 0.75, 0.42, 0.3, 0.15, 0, first=6)
TEXTS_COME = by_picture(0, 0.14, 0.3, 0.48, 0.6, 0.7, 0.8, 0.89, 0.95, 1, first=8)
EDGE_COMES = by_picture(0, 0.45, 0.575, 0.7, 0.8, 0.9, 1, first=8)
EDGE_FOOT_COMES = by_picture(-60, 60, 157, 279, 300, first=5)
STREAK_COMES = by_picture(0, 0.25, 0.5, 0.75, 1, first=9)
# A white gap opens in it in the same way and takes the texts along, which are faintly
# seen in it for a moment. The line at the top gets shorter then.
GAP_WHITE = by_picture(-10, 14, 92, 166, 224, 290, first=8)
GAP = by_picture(-23, 20, 90, 165, 240, 290, first=9)
WHITE_GAP = by_picture(0.9, 0.92, 0.72, 0.45, 0.15, 0, first=9)
TEXTS_LEFT = by_picture(0.6, 0.35, 0.22, 0.14, 0.07, 0, first=9)
EDGE_SHRINKS = by_picture(315, 285, 265, 186, 108, 47, 11, -41, first=12)
EDGE_FOOT_GOES = by_picture(1, 0.933, 0.867, 0.8, 0.575, 0.35, 0.175, 0, first=9)
OPENS_SOFT = 20
# The line at the top is stronger while it is alone.
EDGE_ALONE = by_picture(0, 0.333, 0.667, 1, first=10)
# The rings around the circle come and go as with a flag.
RING_COLOR: Color = (214, 222, 228)
RINGS_SOLID = 0.8
RING_THICK = 1.4
RINGS_WIDE = 100 * flag.WIDER


def paint(canvas: Canvas, stage: Stage) -> None:
    """Lay the bar with its tab and the dome on the canvas."""
    sheet = _Sheet(canvas, _change_circle(canvas, stage))
    if stage.tab.since is not None:
        _lay_tab(sheet, stage)
    if stage.blows.since is not None:
        _lay_dome(sheet, stage.blows, stage.wind.speed)
    sheet.lay_bar()
    canvas.picture = sheet.done()


class _Part(Board):
    """A picture that is a bar with what is around it, or only a part of that."""

    def __init__(
        self, picture: np.ndarray, scale: float, above: int, before: int = 0
    ) -> None:
        self.picture, self.scale, self.above = picture, scale, above
        self.before = before
        self.size = picture.shape[:2]


class _Sheet(_Part):
    """The canvas, whose colors are only as strong as they are solid until it is done.

    The bar is laid last, and only where something is. The rest of it stays as it is,
    which costs nothing.
    """

    def __init__(self, canvas: Canvas, bar: np.ndarray) -> None:
        super().__init__(canvas.picture, canvas.scale, canvas.above, canvas.before)
        self.bar = bar
        # The rows in which something is in each column, above and below this one.
        self._middle = self.above + round(sum(flag.BODY) / 2 * self.scale)
        self._top = np.full((2, self.size[1]), self.size[0])
        self._foot = np.zeros((2, self.size[1]), int)

    def _over(self, place: tuple[slice, slice], layer: np.ndarray) -> None:
        """Lay colors, already as strong as they are solid, on a part of the picture."""
        rows, columns = place
        cut = min(max(self._middle, rows.start), rows.stop)
        for half, (start, stop) in enumerate(((rows.start, cut), (cut, rows.stop))):
            if start == stop:
                continue
            top, foot = self._top[half, columns], self._foot[half, columns]
            below = self.picture[start:stop, columns]
            part = layer[start - rows.start : stop - rows.start]
            if ((top >= stop) | (foot <= start)).all():
                below[:] = part
            else:
                _mix(below, part)
            np.minimum(top, start, out=top)
            np.maximum(foot, stop, out=foot)

    def lay_columns(self, patch: Patch, there: np.ndarray) -> None:
        """Lay a patch, as far as each of its columns is there."""
        used = np.flatnonzero(there)
        if not len(used):
            return
        columns = slice(used[0], used[-1] + 1)
        pixels, there = patch.strong[:, columns], there[columns]
        if there.min() < 1:
            pixels = pixels * there[:, None]
        self.lay(Ready(pixels, patch.left + columns.start, patch.top))

    def lay_bar(self) -> None:
        """Lay the bar on all that is there."""
        top, left = self.size[0] - len(self.bar), self.before
        right = left + self.bar.shape[1]
        for rows, columns in self._find_boxes((left, right)):
            if left <= columns.start < right and rows.stop > top:
                rows = slice(max(rows.start, top), rows.stop)
                part = self.bar[rows.start - top :, columns.start - left :]
                wide, high = columns.stop - columns.start, rows.stop - rows.start
                bar = Patch(part[:high, :wide], 0, 0)
                self._over((rows, columns), bar.strong)

    def done(self) -> np.ndarray:
        """Return the picture."""
        whole = np.zeros((*self.size, 4), np.uint8)
        columns = slice(self.before, self.before + self.bar.shape[1])
        whole[self.size[0] - len(self.bar) :, columns] = self.bar
        for place in self._find_boxes():
            whole[place] = _finish(self.picture[place])
        return whole

    def _find_boxes(
        self, splits: tuple[int, ...] = ()
    ) -> Iterator[tuple[slice, slice]]:
        """Return the rows and columns in which something is, cut at these columns."""
        for top, foot in zip(self._top.copy(), self._foot.copy(), strict=True):
            cuts = np.flatnonzero(np.diff(top) | np.diff(foot)) + 1
            ends = sorted({0, *cuts.tolist(), *splits, len(top)})
            for start, stop in pairwise(ends):
                if top[start] < foot[start]:
                    yield slice(int(top[start]), int(foot[start])), slice(start, stop)


def _mix(below: np.ndarray, layer: np.ndarray) -> None:
    """Lay a layer on pixels, both with colors as strong as they are solid."""
    below *= 1 - layer[..., 3:] * np.float32(1 / 255)
    below += layer


def _finish(pixels: np.ndarray) -> np.ndarray:
    """Return pixels with colors that do not go by how solid they are any more."""
    colors = pixels[..., :3]
    colors *= 255 / np.maximum(pixels[..., 3:], np.float32(0.255))
    # This rounds and cuts off as well.
    return cv2.convertScaleAbs(pixels)


def _float(values: np.ndarray) -> np.ndarray:
    """Return the values as the pictures have them, which is faster."""
    return values.astype(np.float32)


def _paint(color: np.ndarray | Color, solid: np.ndarray) -> np.ndarray:
    """Return pixels of a color, as strong as they are solid, which is up to 1."""
    opaque = np.full((*np.shape(color)[:-1], 1), 255)
    return _float(np.concatenate([color, opaque], -1) * solid[..., None])


# --- The circle ---


def _change_circle(canvas: Canvas, stage: Stage) -> np.ndarray:
    """Return the bar with the circle with the clocks as large as it is now."""
    size, light, side = 1.0, 0.0, 0.0
    for times, shrinks, grows in (
        (stage.tab, TAB_SHRINKS, TAB_GROWS),
        (stage.blows, DOME_SHRINKS, DOME_GROWS),
    ):
        if times.since is None:
            continue
        if times.leaves is None:
            size = min(size, at(shrinks, times.since))
            light = max(light, at(LIGHT_COMES, times.since))
            side = at(LIGHT_SIDE, times.since) or side
        else:
            size = min(size, at(grows, times.leaves))
            light = max(light, at(LIGHT_GOES, times.leaves))
    if size == 1:
        return canvas.now
    left, right = (
        min(max(round((flag.MIDDLE + each * BESIDE) * canvas.scale), 0), stage.width)
        for each in (-1.05, 1.05)
    )
    bar = canvas.now.copy()
    above = canvas.above - (canvas.size[0] - len(bar))
    part = bar[:, left:right]
    place = canvas.scale, above, left
    circle = _cut_circle(*place, part.shape, part.tobytes())
    if circle is not None:
        bar[:, left:right] = _shrink(circle, size, light, side)
    return bar


@dataclass(frozen=True, eq=False)
class Circle:
    """The circle, cut out of a bar, and that bar with nothing in its place."""

    back: np.ndarray
    front: np.ndarray
    # What a light in it adds to that, and how far right of the middle each column is.
    light: np.ndarray
    across: np.ndarray
    # Where it starts in the bar, and its own middle from there.
    start: tuple[int, int]
    middle: tuple[float, float]


# It stays the same until the next step of the clocks.
@lru_cache(maxsize=2)
def _cut_circle(
    scale: float, above: int, left: int, shape: tuple[int, ...], raw: bytes
) -> Circle | None:
    """Cut the circle out of these columns of a bar, and let the bar go on behind it."""
    picture = np.zeros((shape[0], left + shape[1], 4), np.float32)
    picture[:, left:] = np.frombuffer(raw, np.uint8).reshape(shape)
    board = _Part(picture, scale, above)
    x, y, wide, high = flag.RIM
    spot = flag._find_spot(board, x - wide - 2, y - high, x + wide + 2, y + high)
    if spot.is_empty:
        return None
    strips = [_go_on_below(board, side) for side in (-1, 1)]
    cut = flag._map_edge(spot)
    pixels = picture[cut.own]
    # The light is behind the clocks, which are light.
    dark = 1 - pixels[..., :3].min(2) / 255
    pixels[..., 3] *= cut.edge
    picture[spot.place] = picture[cut.beside]
    picture[spot.place][..., 3] *= cut.there
    for strip in strips:
        flag._lay_behind(board, strip)
    front = Patch(pixels, 0, 0).strong
    there = _float(flag._map_circle(spot).inside * dark)[..., None]
    return Circle(
        Patch(picture[:, left:], 0, 0).strong,
        front,
        (front[..., 3:] - front) * there,
        _float(spot.across[0])[:, None],
        (spot.left - left, spot.top),
        (x * scale - spot.left, flag.RING[1] * scale + above - spot.top),
    )


@lru_cache(maxsize=2)
def _shrink(circle: Circle, size: float, light: float, side: float) -> np.ndarray:
    """Return the part of a bar with its circle as large as this, and a light in it."""
    lit = circle.light
    if side:
        lit = lit * (1 + side / flag.RIM[2] * circle.across)
    # It gets smaller around its own middle.
    right, down = (
        start + middle * (1 - size)
        for start, middle in zip(circle.start, circle.middle, strict=True)
    )
    way = np.array([[size, 0, right], [0, size, down]], np.float32)
    high, wide = circle.back.shape[:2]
    front = cv2.scaleAdd(lit, light, circle.front)
    front = cv2.warpAffine(front, way, (wide, high), flags=cv2.INTER_LINEAR)
    pixels = circle.back * (1 - front[..., 3:] * np.float32(1 / 255))
    pixels += front
    return _finish(pixels)


def _go_on_below(board: Board, side: int) -> flag.Layer:
    """Return the box with the down where a smaller circle does not hide it any more.

    It goes on up to the middle the way it is right beside the circle. A bar without the
    box on this side has nothing there.
    """
    ends = sorted((flag.MIDDLE, flag.MIDDLE + side * BESIDE))
    spot = flag._find_spot(board, ends[0], BELOW[0], ends[1], BELOW[1])
    if spot.is_empty:
        return flag.Layer(spot, np.zeros((0, 0, 4), np.float32))
    column = spot.left if side < 0 else spot.right - 1
    pixels = board.picture[spot.top : spot.foot, column : column + 1] / 255
    pixels[..., :3] *= 255 * pixels[..., 3:]
    return flag.Layer(spot, np.repeat(pixels, spot.right - spot.left, axis=1))


# --- The tab ---


@dataclass(frozen=True)
class Place:
    """Where the tab is, on a side that is -1 for the left and 1 for the right."""

    side: int
    # How far from the middle of the bar its end is at the foot, and its inner end if it
    # has one of its own. How many rows it is above its usual place.
    end: float
    start: float | None
    up: float
    # The middle of its text, how large that is, and how many rows that is higher.
    text: float
    size: float
    text_up: float = 0

    @property
    def stretch(self) -> float:
        """How many times as long the tab with room for all of it is."""
        start = flag.BAR_END[-1][1] if self.start is None else self.start
        return (END - flag.BAR_END[-1][1]) / max(self.end - start, 1)


@lru_cache(maxsize=8)
def _find_place(side: int, room: float) -> Place:
    """Return where the tab goes with this much room beside the bar.

    First the space around the text gets less, and then the text smaller. If that is too
    small the tab is above the bar.
    """
    end = min(END, EDGE + room - BEYOND)
    low, high = TEXT_ROWS
    left = at(flag.BAR_END, low) + TEXT_SPACE[0]
    right = end - at(CURVE, high) - TEXT_SPACE[1]
    size = min((right - left) / TEXT_WIDE, 1)
    if size >= LEAST:
        half = TEXT_WIDE * size / 2
        middle = min((left + right) / 2, right - half) - TEXT_IN * (size == 1)
        return Place(side, end, None, 0, middle, size)
    start, end = ABOVE
    left = start + ABOVE_SPACE[0]
    right = end - at(CURVE, high) - ABOVE_SPACE[1]
    size = (right - left) / TEXT_WIDE
    return Place(side, end, start, HIGHER, (left + right) / 2, size, ABOVE_TEXT_UP)


@dataclass(frozen=True)
class Look:
    """The colors of a team's tab."""

    color: Color
    # What it turns into at the foot.
    glow: Color
    ink: Color
    is_white: bool


def _find_look(paint: Paint) -> Look:
    """Return the colors of the tab of a team, whose text is one that can be read."""
    if paint.white is not None:
        return Look(paint.white.top, paint.white.foot, paint.white.ink, True)
    glow = paint.glow or paint.color
    ink = paint.down_ink or (240, 243, 248)
    # As dark as it is behind the text.
    shade = sum(at(SHADE, row) for row in (55, 68, 80)) / 3
    behind = max(_luminance(each) for each in (paint.color, glow)) * shade**2
    if (_luminance(ink) + 0.05) / (behind + 0.05) < 2.6:
        ink = INK
    return Look(paint.color, glow, ink, paint.is_white)


@dataclass(frozen=True)
class Line:
    """A line along an edge of the tab."""

    # The rows and columns of the tab's spot that it is in, and its pixels there.
    place: tuple[slice, slice]
    pixels: np.ndarray
    # What makes these white.
    whiter: np.ndarray


@dataclass(frozen=True)
class Glass:
    """The parts of a tab, as the pixels of one spot."""

    spot: flag.Spot
    body: np.ndarray
    # Its lines at the top, at the foot and along its end.
    top: Line
    foot: Line
    end: Line
    # How far each pixel is from the end, along the row, and how far each column is from
    # where that is at the foot: both as in a tab with room for all of it.
    inward: np.ndarray
    across: np.ndarray
    # The least of that in each column.
    lowest: np.ndarray
    # From here on the rows have the light at the foot, as much of it as this.
    low_from: int
    low: np.ndarray
    # How wide the slats are in it.
    slats: float


@lru_cache(maxsize=4)
def _make_glass(scale: float, place: Place, look: Look) -> Glass:
    """Draw the parts of a tab."""
    start = flag.BAR_END[0][1] if place.start is None else place.start
    sides = sorted((place.side * (start - 2), place.side * (place.end + 1)))
    rows = TOP - place.up - 1, FOOT - place.up + 1
    spot = flag._find_patch_spot(scale, sides[0], sides[1], rows)
    far, real = np.abs(spot.across), spot.down
    down = real + place.up
    inward = place.end - along(CURVE, down) - far
    edge = inward / flag._slope(CURVE, down)
    from_top, from_foot = down - TOP, FOOT - down
    shape = spot.inside(np.minimum(np.minimum(edge, from_top), from_foot))
    # Under the bar there is nothing of it: that is see-through.
    bar_end = along(flag.BAR_END, real) - 3
    bar_end = np.where(real < flag.BAR_END[0][0] + 1.5, -1, bar_end)
    shape = shape * spot.inside(far - bar_end)
    ends = edge
    if place.start is not None:
        begins = far - place.start - ABOVE_ROUND * along(CURVE, down)
        shape = shape * spot.inside(begins)
        ends = np.minimum(edge, begins)
    strong = np.array(look.glow) / max(*look.glow, 1)

    def line(inside: np.ndarray, kind: tuple[float, float, int, float]) -> Line:
        """Return the line along an edge that each pixel is this far inside of."""
        thick, most, light, share = kind
        # Less than a pixel is fainter instead.
        wide = max(thick, 1 / scale)
        solid = shape * spot.inside(wide - inside) * (thick / wide * most)
        used = [np.flatnonzero(solid.any(axis=axis)) for axis in (1, 0)]
        rows, columns = (
            slice(each[0], each[-1] + 1) if len(each) else slice(0, 0) for each in used
        )
        solid = solid[rows, columns]
        pixels = _paint(light * (1 - share + strong * share), solid)
        return Line((rows, columns), pixels, _paint(WHITE, solid) - pixels)

    low = along(FOOT_ROWS, down)
    low_from = int((low == 0).sum())
    return Glass(
        spot,
        _paint(_fill_glass(look, place, down, far, inward), shape * SOLID),
        # Where the end is, that has the line.
        line(np.where(edge > END_LINE[0], from_top, TOP_LINE[0] * 2), TOP_LINE),
        line(from_foot, FOOT_LINE),
        line(ends, END_LINE),
        _float(inward * place.stretch),
        _float((place.end - far[0]) * place.stretch),
        _float(inward.min(axis=0, initial=9999) * place.stretch),
        low_from,
        _float(low[low_from:])[..., None],
        SLATS * place.stretch,
    )


def _fill_glass(
    look: Look, place: Place, down: np.ndarray, far: np.ndarray, inward: np.ndarray
) -> np.ndarray:
    """Return the color of each pixel of a tab."""
    shade = along(SHADE, down) * np.ones_like(far)
    if place.start is None:
        shade = shade * along(MEETS, far)
    shade = shade * (1 + along(ALONG_END, inward) * along(END_ROWS, down))
    share = along(GLOW, down)
    if look.is_white:
        shade = 1 - (1 - np.minimum(shade, 1)) * WHITE_SHADE
        share = np.clip((down - TOP) / (FOOT - TOP), 0, 1)
    color, glow = np.array(look.color), np.array(look.glow)
    colors = color + (glow - color) * share[..., None]
    colors = np.minimum(colors * shade[..., None], 255)
    return colors + (255 - colors) * along(HAZE, down)[..., None]


def _lay_tab(sheet: _Sheet, stage: Stage) -> None:
    """Lay the tab as it is now."""
    place = _find_place(-1 if stage.field_goal.by_away else 1, stage.room)
    look = _find_look(stage.paint)
    since, leaves = stage.tab.since or 0, stage.tab.leaves
    if leaves is None:
        strong, glides = at(TEXT_COMES, since), at(TEXT_GLIDES, since)
        down = at(RISES, since)
    else:
        strong, glides = at(TEXT_GOES, leaves), at(TEXT_LEAVES, leaves)
        down = at(SINKS, leaves)
    down *= place.up > 0
    glides *= place.side * min(place.size * 1.2, 1)
    glass = _make_glass(sheet.scale, place, look)
    if glass.spot.is_empty:
        return
    pixels = _move_glass(glass, sheet.scale, since, leaves, place.up > 0)
    sheet.lay(Ready(pixels, glass.spot.left, glass.spot.top), down=down)
    for patch in _write_distance(sheet.scale, place, stage.field_goal.yards, look.ink):
        sheet.lay(patch, right=glides, down=down, opacity=strong)
    if leaves is not None and not place.up:
        _lay_name(sheet, stage, place, leaves)


def _move_glass(
    glass: Glass, scale: float, since: float, leaves: float | None, is_above: bool
) -> np.ndarray:
    """Return a tab that comes, is there or goes, without its text.

    Above the bar, its foot is only seen beyond the bar's end. So the line there has to
    wait for that along its own end, and goes with it.
    """
    across, inward = glass.across, glass.inward

    def up_to(table: Table, when: float, ends: float = 26) -> np.ndarray:
        """Return how much of each column is further out than a table has it."""
        return _float(np.clip((at(table, when) - across) / ends + 0.5, 0, 1))

    late, share = 1.0, 1.0
    if leaves is None:
        # From here inward it starts, and there all of it is there.
        starts = at(COMES, since)
        full = starts + at(COMES_FADE, since)
        late = at(FOOT_LATE, since)
        ends = at(RUN_ENDS, since)
        run = up_to(RUN_HEAD, since, ends) * (1 - up_to(RUN_TAIL, since, ends))
        end = up_to(END_COMES, since, 10)
        foot = (1 - up_to(FOOT_COMES, since, 60)) * at(FOOT_LIGHT, since)
        foot_white = up_to(FOOT_WHITE, since)
        run = run * at(RUN_LIGHT, since)
        top_white = np.maximum(run, 1 - up_to(TOP_WHITE, since, 60))
        end_white = at(END_WHITE, since)
        top = end = np.maximum(end, run)
    else:
        starts = at(GOES, leaves)
        full = starts - GOES_FADE
        share = at(GOES_SLATS, leaves)
        top = end = 1 - up_to(TOP_GOES, leaves)
        foot = up_to(FOOT_GOES, leaves, 50)
        top_white = foot_white = end_white = at(LINES_WHITE, leaves)
    if is_above:
        foot = np.minimum(foot, end)
    pixels = np.zeros_like(glass.body)
    lowest = glass.lowest
    if leaves is None:
        is_full, is_partly = lowest >= full, across > starts
    else:
        is_full, is_partly = across <= full, lowest < starts
    whole = _find_slice(is_full)
    pixels[:, whole] = glass.body[:, whole]
    partly = _find_slice(is_partly & ~is_full)
    solid = np.clip((inward[:, partly] - starts) / (full - starts), 0, 1)
    if leaves is None:
        solid = cv2.pow(solid, COMES_CURVE)
    there, light = _cut_slats(solid, inward[:, partly] / glass.slats, scale)
    if share < 1:
        there, light = there * share + solid * (1 - share), light * share
    body, part = glass.body[:, partly], pixels[:, partly]
    np.multiply(body, there[..., None], out=part)
    if late < 1:
        pixels[glass.low_from :] *= 1 - glass.low * (1 - late)
    shine = light[..., None] * body[..., 3:]
    part *= 1 - shine * np.float32(1 / 255)
    part += shine
    _lay_line(pixels, glass.top, top, top_white)
    _lay_line(pixels, glass.foot, foot, foot_white)
    _lay_line(pixels, glass.end, end, end_white)
    return pixels


def _find_slice(used: np.ndarray) -> slice:
    """Return the columns from the first to the last one that is used."""
    places = np.flatnonzero(used)
    return slice(places[0], places[-1] + 1) if len(places) else slice(0, 0)


def _lay_line(
    pixels: np.ndarray, line: Line, there: np.ndarray, white: np.ndarray | float
) -> None:
    """Lay a line on a tab, as far as each column has it, and as white."""
    rows, columns = line.place
    laid = line.pixels
    if isinstance(white, np.ndarray):
        laid = laid + line.whiter * white[columns, None]
    elif white > 0:
        laid = laid + line.whiter * white
    _mix(pixels[rows, columns], laid * there[columns, None])


def _cut_slats(
    solid: np.ndarray, inward: np.ndarray, scale: float
) -> tuple[np.ndarray, np.ndarray]:
    """Return how much of each pixel the slats have, and how much light is on them.

    They take as much of the space as it is solid there: each is full from its sharp
    edge toward the logo on, and then gets thinner. The pixels are so many slats inward.
    """
    across = np.floor(inward) + 1 - inward
    full = cv2.pow(solid, SLATS_FULL)
    ends = full + SLATS_TAIL * (solid - full)
    thin = np.clip((ends - across) / np.maximum(ends - full, 1e-3), 0, 1)
    there = np.where(across < full, np.float32(1), thin * SLATS_THIN)
    # The sharp edge is a pixel wide.
    sharp = np.clip(across * SLATS * scale, 0, 1)
    there *= sharp + (1 - sharp) * full
    there[solid >= 1] = 1
    strong, wide = SLATS_LIGHT
    light = np.clip(1 - np.abs(across - full) / wide, 0, 1)
    return there, light * (there * 4 * strong) * solid * (1 - solid)


def _write_distance(
    scale: float, place: Place, yards: int | None, ink: Color
) -> list[Patch]:
    """Return the number, its hyphen, and the words after it."""
    size = place.size
    parts = [
        (text, replace(letters, height=letters.height * size), foot)
        for text, letters, foot in (
            (str(yards), NUMBER, NUMBER_FOOT),
            ("-", HYPHEN, NUMBER_FOOT),
            ("YD ATT", WORDS, WORDS_FOOT),
        )
    ]
    wide = [text_width(text, letters) for text, letters, _ in parts]
    x = flag.MIDDLE + place.side * place.text - sum(wide) / 2 - TEXT_GAP * size
    middle = (TOP + FOOT) / 2
    patches = []
    for (text, letters, foot), each in zip(parts, wide, strict=True):
        # Smaller ones have the same middle.
        y = middle + (foot - middle) * size - place.up - place.text_up
        patches.append(write(scale, text, letters, (x, y), ink, 0))
        x += each + TEXT_GAP * size
    return patches


# --- The name in glass ---


@dataclass(frozen=True)
class Cut:
    """The name of a team as if cut in glass."""

    left: int
    top: int
    # How light each pixel is, and how much of that a strong light adds.
    light: np.ndarray
    strong: np.ndarray
    # In shares of its width, for each column: from the side of the logo on.
    across: np.ndarray
    # Half of its width.
    half: float


@lru_cache(maxsize=4)
def _cut_name(scale: float, name: str, side: int, middle: float, room: float) -> Cut:
    """Cut a name in glass: each letter is light along its edges, and clear inside."""
    wide, (usual, least) = text_width(name, NAME), NAME_NARROW
    narrow = min(max(room / wide, least), usual)
    # Smaller letters if narrow ones are not enough.
    size = min(room / (wide * narrow), 1)
    letters = replace(NAME, height=NAME.height * size)
    foot = NAME_FOOT - NAME.height * (1 - size) / 2
    drawn = write_once(scale, name, letters, (flag.MIDDLE, foot), WHITE).pixels[..., 3]
    wide *= narrow * size
    high, across = drawn.shape
    across = max(round(across * narrow), 1)
    solid = cv2.resize(drawn, (across, high), interpolation=cv2.INTER_AREA) / 255
    by = max(round(NAME_CUT * scale), 1)
    # How much of it is still letter this far up, down, left and right.
    upper, lower, before, after = (
        np.clip(solid - np.roll(solid, step * by, axis), 0, 1)
        for axis in (0, 1)
        for step in (1, -1)
    )
    light = np.maximum.reduce([upper * 0.75, lower, before * 0.55, after * 0.7])
    left = round((flag.MIDDLE + middle) * scale - across / 2)
    places = (left + np.arange(across) + 0.5) / scale - flag.MIDDLE - middle
    return Cut(
        left,
        round((foot - letters.height / 2) * scale - high / 2),
        _float(light + solid * 0.16),
        _float(np.maximum(light, solid * 0.3)),
        _float(side * places / wide + 0.5),
        wide / 2,
    )


def _lay_name(sheet: _Sheet, stage: Stage, place: Place, leaves: float) -> None:
    """Lay the name of the team where the tab was, and its two arrows."""
    strong = at(NAME_STRONG, leaves)
    display = stage.display
    city, nickname = (
        (display.away_name, display.away_nickname)
        if stage.field_goal.by_away
        else (display.home_name, display.home_nickname)
    )
    name = (nickname or find_team(city, nickname).name).upper()
    if strong <= 0 or not name:
        return
    middle = place.side * (place.text - 15 * place.size)
    room = NAME_ROOM * min((place.end - EDGE) / (END - EDGE), 1)
    cut = _cut_name(sheet.scale, name, place.side, middle, room)
    there = np.clip((at(NAME_COMES, leaves) - cut.across) / 0.25 + 0.5, 0, 1)
    there *= np.clip((cut.across - at(NAME_GOES, leaves)) / 0.25 + 0.5, 0, 1)
    at_middle, reach = NAME_LIT
    lit = np.exp(-(((cut.across - at_middle) / reach) ** 2)) * at(NAME_LIGHT, leaves)
    light = np.minimum((cut.light * strong + cut.strong * lit) * there, 0.95)
    sheet.lay(Ready(_paint(WHITE, light), cut.left, cut.top))
    if not ARROWS[0] <= leaves < ARROWS[1]:
        return
    is_full = ARROWS_FULL[0] <= leaves < ARROWS_FULL[1]
    for side, table in ((-place.side, ARROWS_IN), (place.side, ARROWS_OUT)):
        apart = at(table, leaves) * place.size
        arrow = _draw_arrow(sheet.scale, side, is_full)
        sheet.lay(arrow, right=flag.MIDDLE + middle + side * (cut.half + apart))


@lru_cache(maxsize=4)
def _draw_arrow(scale: float, side: int, is_full: bool) -> Patch:
    """Return an arrow that points to this side, or only its edge.

    It is drawn around the left edge of the bar. Its corners are its point, one of its
    wings, the notch between them, and the other.
    """
    corners = np.array(ARROW) * (-side, 1)
    point, wing, notch, other = corners
    rows = ARROW_ROW - 9, ARROW_ROW + 9
    spot = flag._find_patch_spot(scale, -flag.MIDDLE - 9, -flag.MIDDLE + 9, rows)
    x, y = spot.across + flag.MIDDLE, spot.down - ARROW_ROW

    def depth(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        """Return how far each pixel is on the inner side of an edge."""
        along_x, along_y = (b - a) / np.hypot(*(b - a))
        off = along_x * (y - a[1]) - along_y * (x - a[0])
        inner = corners.mean(axis=0) - a
        return off * np.sign(along_x * inner[1] - along_y * inner[0])

    behind = np.maximum(depth(wing, notch), depth(other, notch))
    inside = np.minimum(np.minimum(depth(point, wing), depth(point, other)), behind)
    solid = spot.inside(inside)
    if not is_full:
        solid = solid * (1 - spot.inside(inside - 1.3))
    return Ready(_paint(WHITE, solid * 245 / 255), spot.left, spot.top)


# --- The dome ---


@dataclass(frozen=True)
class Dome:
    """The parts of the dome, each cut in pieces that are not empty."""

    spot: flag.Spot
    body: tuple[Patch, ...]
    white: tuple[Patch, ...]
    edge: tuple[Patch, ...]
    streak: tuple[Patch, ...]
    foot: tuple[Patch, ...]


def _cut_pieces(spot: flag.Spot, pixels: np.ndarray) -> tuple[Patch, ...]:
    """Cut a part of the dome in its two ends and the halves between them."""
    far = spot.across[0]
    ends = np.searchsorted(far, (-DOME_STRAIGHT, 0, DOME_STRAIGHT)).tolist()
    pieces = []
    for start, stop in zip((0, *ends), (*ends, len(far)), strict=True):
        piece = pixels[:, start:stop]
        rows = _find_slice(np.asarray(piece[..., 3].any(axis=1)))
        if rows.stop:
            top = spot.top + int(rows.start)
            pieces.append(Ready(piece[rows].copy(), spot.left + start, top))
    return tuple(pieces)


@lru_cache(maxsize=2)
def _make_dome(scale: float) -> Dome:
    """Draw the parts of the dome."""
    top, foot = flag.ARCH
    half = DOME_HALF
    spot = flag._find_patch_spot(scale, -half, half, flag.ARCH)
    down, far = spot.down, np.abs(spot.across)
    end, slope = half - along(flag.ARCH_END, down), flag._slope(flag.ARCH_END, down)
    inward = np.minimum((end - far) / slope, np.minimum(down - top, foot - down))
    inner = (end - along(flag.ARCH_GAP, down) - far) / slope
    inner = np.minimum(inner, np.minimum(down - top, flag.ARCH_FOOT - down))
    color = flag._blend(DOME_COLORS, down) * np.ones_like(far)[..., None]
    light = along(DOME_END, (end - far) / slope)[..., None]
    color += (np.array(STREAK, np.float32) - color) * light
    shape, filled = spot.inside(inward), spot.inside(inner)
    streak = along(STREAK_ROWS, down) * along(STREAK_ACROSS, far / half) * filled
    # Less than a pixel is fainter instead.
    thin = max(1 / scale, DOME_EDGE_THICK)
    faint = DOME_EDGE_THICK / thin
    outer_line = np.clip(1.5 - inward / thin, 0, 1)
    inner_line = np.clip(1.3 - np.abs(inner) / thin, 0, 1) * (down > -8)
    line = np.maximum(outer_line, inner_line) * faint
    is_foot = down > flag.ARCH_FOOT - 2
    between = (1 - filled) * np.where(is_foot, 0.85, 0.4)
    line = np.maximum(line, between) * shape * DOME_EDGE_SOLID
    parts = (
        _paint(color, filled * DOME_SOLID),
        _paint(WHITE, shape * (down < flag.ARCH_FOOT)),
        _paint(DOME_EDGE, line * ~is_foot),
        _paint(STREAK, streak),
        _paint(DOME_EDGE, line * is_foot),
    )
    return Dome(spot, *(_cut_pieces(spot, part) for part in parts))


@lru_cache(maxsize=4)
def _write_wind(scale: float, speed: int) -> tuple[Patch, Patch]:
    """Return the texts of the dome."""
    label, number = "WIND SPEED:", f"{speed} MPH"
    wide = text_width(label, LABEL), text_width(number, SPEED)
    start = flag.MIDDLE - (sum(wide) + LABEL_GAP) / 2
    place = start + wide[0] + LABEL_GAP, WIND_FOOT
    return (
        write(scale, label, LABEL, (start, WIND_FOOT), LABEL_INK, 0),
        write(scale, number, SPEED, place, SPEED_INK, 0),
    )


def _lay_dome(sheet: _Sheet, times: Times, speed: int) -> None:
    """Lay the dome, as far as it is open, and the rings below it.

    It opens from the middle, and goes from there.
    """
    since, leaves = times.since or 0, times.leaves
    _lay_rings(sheet, since, leaves)
    dome = _make_dome(sheet.scale)
    far = _float(np.abs(dome.spot.across[0]))

    def within(table: Table, when: float) -> np.ndarray:
        """Return the columns up to where a table has it."""
        return _float(np.clip((at(table, when) - far) / OPENS_SOFT + 0.5, 0, 1))

    alone = np.zeros_like(far)
    if leaves is None:
        blue, ahead = within(OPENS, since), within(OPENS_WHITE, since)
        white = np.clip(ahead - blue, 0, 1) * at(WHITE_OPENS, since)
        streak = blue * at(STREAK_COMES, since)
        text = blue * at(TEXTS_COME, since)
        edge = np.full_like(far, at(EDGE_COMES, since))
        foot = within(EDGE_FOOT_COMES, since)
    else:
        ahead, nothing = within(GAP_WHITE, leaves), within(GAP, leaves)
        blue = streak = 1 - ahead
        white = np.clip(ahead - nothing, 0, 1) * at(WHITE_GAP, leaves)
        text = blue + ahead * at(TEXTS_LEFT, leaves)
        edge = within(EDGE_SHRINKS, leaves)
        alone = edge * at(EDGE_ALONE, leaves)
        foot = np.full_like(far, at(EDGE_FOOT_GOES, leaves))
    for patches, there in (
        (dome.body, blue),
        (dome.white, white),
        (dome.edge, edge),
        (dome.edge, alone),
        (dome.streak, streak),
        (dome.foot, foot),
        (_write_wind(sheet.scale, speed), text),
    ):
        for patch in patches:
            start = patch.left - dome.spot.left
            sheet.lay_columns(patch, there[start : start + patch.pixels.shape[1]])


def _lay_rings(sheet: _Sheet, since: float, leaves: float | None) -> None:
    """Lay the line around the smaller circle, and the rings that run out from it."""
    if leaves is None:
        line, line_solid = at(flag.LINE_OUT, since), at(flag.LINE_COMES, since)
        far, solid = at(flag.RIPPLES_OUT, since), at(flag.RIPPLES_COME, since)
    else:
        line, line_solid = at(flag.LINE_IN, leaves), at(flag.LINE_GOES, leaves)
        far, solid = at(flag.RIPPLES_IN, leaves), at(flag.RIPPLES_GO, leaves)
    if line_solid <= 0 and solid <= 0:
        return
    # The dome hides what is behind it, and the bar what is between its two edges.
    is_open = since >= OPENS[-1][0] and (leaves is None or leaves < GAP_WHITE[0][0])
    highest = flag.ARCH_FOOT if is_open else -flag.RISE
    # To the nearest row of pixels.
    half, (upper, lower) = 0.5 / sheet.scale, flag.BODY
    for rows in ((highest + half, upper - half), (lower + half, flag.LAST_ROW + 1)):
        out, seen = _map_out(sheet.scale, rows)
        # Less than a pixel is fainter instead.
        thick = max(1 / sheet.scale, RING_THICK)
        off = np.abs(out - line)
        rings = np.clip(1.2 - off / thick, 0, 1) * (RING_THICK / thick * line_solid)
        glow = np.clip(1 - off / flag.LINE_GLOW[0], 0, 1) * (out < line)
        rings = np.maximum(rings, glow * (flag.LINE_GLOW[1] * line_solid))
        if solid > 0:
            # The nearest of the three.
            apart = flag.RIPPLE_APART
            ring = np.clip(np.rint((far - out) / apart), 0, 2)
            ripples = np.clip(1.5 - np.abs(out - far + ring * apart) / 1.6, 0, 1)
            rings = np.maximum(rings, ripples * seen * (flag.RIPPLE_SOLID * solid))
        spot = flag._find_patch_spot(sheet.scale, -RINGS_WIDE, RINGS_WIDE, rows)
        pixels = _paint(RING_COLOR, rings * RINGS_SOLID)
        sheet.lay(Ready(pixels, spot.left, spot.top))


@lru_cache(maxsize=3)
def _map_out(scale: float, rows: tuple[float, float]) -> tuple[np.ndarray, np.ndarray]:
    """Return how far down a ring through each pixel reaches, and how much is seen."""
    spot = flag._find_patch_spot(scale, -RINGS_WIDE, RINGS_WIDE, rows)
    out, seen = flag._map_rings(spot)
    return _float(out), _float(seen)


KICK = Kick(
    paint,
    rise=flag.RISE,
    reach=END - EDGE + BEYOND,
    tab=28 / 30,
    tab_goes=28 / 30,
    wind=21 / 30,
    wind_goes=19 / 30,
)
