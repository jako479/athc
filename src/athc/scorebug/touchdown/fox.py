"""FOX's touchdown graphic.

The logo of the team that scored flashes up as an outline on the bar, and the bar goes
away. The logo is back large at the left end, and the letters of TOUCHDOWN come one by
one: each turns around itself, grows too large and settles. A dark ground and panels in
the team's color rise behind them. Two arrows pass upward and lift the logo, and a tag
with the scorer's name opens above the word. In the end all of it sinks out of the
picture, and the new bar is there behind it.

Everything was measured on three touchdowns of one broadcast. Times are in its pictures,
of 30 a second, where the logo first changes after picture 19. Places are in pixels of a
1080p broadcast: from its left edge, and from its foot, so that those above it are
negative. Our bar is larger than FOX's, and the graphic is as large on the whole picture
as on TV.
"""

import itertools
from collections.abc import Callable, Iterable
from copy import copy
from dataclasses import dataclass
from functools import lru_cache, partial
from math import ceil, cos, floor, radians, sin
from pathlib import PurePosixPath
from time import perf_counter
from typing import Self

import cv2
import numpy as np
from PIL import Image

from athc.scorebug.bars import MODERN_LOGOS, _soften, bar_rows, lay_on_ground
from athc.scorebug.changes import Table, along, at
from athc.scorebug.colors import to_lab
from athc.scorebug.logos import LOGOS
from athc.scorebug.penalty.parts import Letters, Point, text_width, write_once
from athc.scorebug.teams import Color
from athc.scorebug.touchdown.parts import Graphic, Scene

RATE = 30
# The pictures in which it starts and ends. Without a logo there is none to flash, and
# it starts when the bar goes.
STARTS, ENDS, PLAIN_STARTS = 19, 168, 38

# What takes longer than this, in seconds, was not drawn before.
SLOW = 0.001

# How large a pixel of TV is on the plate, as the game's picture has 616 units and the
# bar 373 of them: 1920 pixels are as wide as the picture.
PLATE = 871
UNIT = 616 / 373 * PLATE / 1920
TV_WIDE = 1920
WHITE: Color = (255, 255, 255)


def _by_picture(first: int, *values: float) -> Table:
    """Return a table with a value for each picture of the broadcast."""
    return tuple((first + index, value) for index, value in enumerate(values))


# How much of the logo on the bar is only an outline, how large that is, and how solid.
OUTLINED = _by_picture(19, 0, 1, 1, 1, 1, 0.5, 0, 0, 0, 0, 0, 0.9, 1)
OUTLINE_GROWS: Table = ((29, 1), (41, 1.17))
OUTLINE_SOLID = 0.75
# How the old bar goes, and how the new one is there behind what sinks.
BAR_GOES = _by_picture(39, 1, 0.93, 0.12, 0)
BAR_IS_BACK = _by_picture(161, 0, 0.5, 1)

# The letters of the word without their slant: the corners, each with how round it is,
# from the upper left corner of the letter. Then the same for what is open inside.
type Corners = tuple[tuple[float, float, float], ...]
ROUND_O: tuple[Corners, ...] = (
    ((0, -3, 38), (136, -3, 38), (136, 174, 38), (0, 174, 38)),
    ((52, 46, 4), (89, 46, 4), (89, 126, 4), (52, 126, 4)),
)
SHAPES: dict[str, tuple[Corners, ...]] = {
    "T": (
        (
            *((0, 0, 2), (137, 0, 2), (137, 34, 2), (121, 52, 2), (92, 52, 2)),
            *((92, 171, 2), (36, 171, 2), (36, 52, 2), (0, 52, 2)),
        ),
    ),
    "O": ROUND_O,
    "U": (
        (
            *((0, 0, 2), (55, 0, 2), (55, 118, 4), (84, 118, 4), (84, 0, 2)),
            *((135, 0, 2), (135, 174, 38), (0, 174, 38)),
        ),
    ),
    "C": (
        (
            *((0, 0, 38), (128, 0, 2), (128, 30, 2), (111, 49, 2), (53, 49, 4)),
            *((53, 119, 4), (122, 119, 2), (122, 171, 2), (0, 171, 38)),
        ),
    ),
    "H": (
        (
            *((0, 0, 2), (57, 0, 2), (57, 60, 2), (90, 60, 2), (90, 0, 2)),
            *((143, 0, 2), (143, 171, 2), (88, 171, 2), (88, 110, 2)),
            *((56, 110, 2), (56, 171, 2), (0, 171, 2)),
        ),
    ),
    "D": (
        ((0, 0, 2), (138, 0, 38), (138, 171, 38), (0, 171, 2)),
        ((54, 46, 3), (93, 46, 4), (93, 126, 4), (54, 126, 3)),
    ),
    "W": (
        (
            *((0, 0, 2), (61, 0, 2), (65, 92, 2), (86, 0, 2), (137, 0, 2)),
            *((149, 92, 2), (156, 0, 2), (217, 0, 2), (183, 171, 2)),
            *((120, 171, 2), (106, 92, 2), (89, 171, 2), (28, 171, 2)),
        ),
    ),
    "N": (
        (
            *((3, 0, 2), (64, 0, 2), (92, 62, 2), (92, 0, 2), (146, 0, 2)),
            *((146, 171, 2), (86, 171, 2), (59, 108, 2), (59, 171, 2)),
            *((0, 171, 2),),
        ),
    ),
}
# Where each of them starts at its foot, and how far it stays turned: those further to
# the left show more of their right side. The first ones also turn sooner than they
# grow, by so many pictures.
WORD: tuple[tuple[str, float, float, float], ...] = (
    *(("T", 285, 13, 1.8), ("O", 431, 11, 1.5), ("U", 587, 9, 1.1)),
    *(("C", 741, 6, 1), ("H", 879, 4, 0.9), ("D", 1032, 3, 0.5)),
    *(("O", 1182, 1, 0), ("W", 1329, 0, 0), ("N", 1549, 0, 0)),
)
WORD_TOP, WORD_HIGH, LEAN = -253, 171, 0.18
WORD_MIDDLE = WORD_TOP + WORD_HIGH / 2
# The whole word gets a little larger all the time, away from the left edge.
WORD_GROWS: Table = ((60, 0.99), (156, 1.003))
# When the first letter comes; each of the next is one picture later. Then how large one
# is by its age, and how far it is turned around its upright middle.
LETTERS_START = 41
GROWS = _by_picture(
    *(-1, 0, 0.2, 0.44, 0.69, 0.96, 1.23, 1.45, 1.51, 1.47, 1.38, 1.27, 1.19, 1.13),
    *(1.09, 1.06, 1.04, 1.025, 1.015, 1.005, 1, 1),
)
TURNS = _by_picture(
    *(0, -190, -165, -145, -122, -103, -85, -68, -55, -43, -31, -20, -10, -2, 3, 5),
    *(4, 2, 1, 0),
)
LETTER_TAKES = 20
# How deep a letter is, and how light its side is by how far that is turned.
DEEP = 54
SIDES: Table = (
    *((-190, 120), (-122, 150), (-100, 185), (-88, 238), (-60, 232), (-30, 205)),
    *((0, 175), (13, 150)),
)
# The same from its top to its foot, as shares.
SIDE_ROWS: Table = (
    *((0, 0.6), (0.06, 1), (0.45, 0.92), (0.72, 0.7), (0.77, 1), (0.95, 1.06)),
    (1, 0.8),
)
# From the edge of a letter inward: a thin dark line, the bright edge, its darker inner
# half, and the dark line around the color.
LINE, BRIGHT, BEVEL, RING = 1.3, 6.0, 8.5, 13.0
# How much further in a sharp corner can be than the edges beside it.
SHARPEST = 1.7
LINE_INK, BRIGHT_INK, BEVEL_INK, RING_INK, DARK_RING = 70, 244, 196, 66, 26
# How light the color is at the top of a letter and at its foot.
SHADES: Table = ((0, 0.76), (0.5, 0.9), (1, 1.06))
# Light that flashes up on the word: when, where, and how wide.
FLASHES: tuple[tuple[float, float, float], ...] = (
    *((58, 1120, -84), (71, 1236, -84), (93, 1585, -86), (112, 345, -250)),
    (133, 1365, -250),
)
FLASH_TAKES, FLASH_WIDE, FLASH_HIGH = 5, 46, 13

# How high the top of the dark ground is, and where its front part begins.
GROUND_RISES = _by_picture(46, 3, -26, -53, -81, -117, -163, -184, -188)
GROUND_TOP, FRONT = -188, -95
BACK_ROWS: Table = ((0, 22), (0.1, 28), (0.12, 36), (0.7, 41), (0.72, 33), (1, 36))
FRONT_ROWS: Table = ((0, 72), (0.3, 68), (1, 55))
# Lines on its front part: where each starts and ends, and how wide it is.
type Line = tuple[float, float, float, float, float]
SEAMS: tuple[Line, ...] = (
    *((1307, -89, 1739, -13, 3), (1376, -89, 1749, -21, 2), (1239, -74, 960, -13, 3)),
    *((1310, -89, 980, -18, 2), (1920, -92, 1739, -13, 3), (1920, -74, 1797, -18, 2)),
    *((960, -11, 1920, -8, 2), (663, -12, 960, -11, 2), (760, -95, 1010, -40, 2)),
)
LIGHTS: tuple[Line, ...] = (
    *((1023, -37, 1244, -79, 6), (1776, -32, 1898, -83, 6), (663, -21, 805, -21, 3)),
    (1902, -9, 1920, -9, 4),
)

# The panels behind the logo: their corners.
type Shape = tuple[Point, ...]
STRUT: Shape = ((-40, -454), (192, 0), (160, 0), (-40, -395))
PLATE_BEHIND: Shape = (
    *((190, -351), (495, -351), (600, -268), (645, -262), (645, 0), (190, 0)),
)
PLATE_EDGE: Shape = ((495, -351), (600, -268))
POST: Shape = ((645, -190), (663, -190), (663, -12), (655, 0), (645, 0))
UPPER_RIM: Shape = ((166, -422), (184, -437), (394, -427), (458, -300), (260, -290))
UPPER: Shape = ((197, -430), (391, -422), (448, -304), (270, -304))
OUTER_RIM: Shape = ((-40, -422), (182, -408), (392, 0), (-40, 0))
OUTER: Shape = ((-40, -413), (176, -400), (380, 0), (-40, 0))
LOWER: Shape = ((-40, -382), (154, 0), (-40, 0))
FOOT_PANEL: Shape = ((336, -130), (553, -130), (607, -48), (607, 0), (404, 0))
PANEL_RIM: Color = (74, 79, 80)
PANEL_DARK: Color = (38, 41, 42)
# How far the upper panels and the lower one are from their places when they come.
PANELS_RIGHT = _by_picture(48, -680, -185, -130, -12, 0)
PANELS_DOWN = _by_picture(48, -60, -50, -25, -4, 0)
FOOT_PANEL_DOWN = _by_picture(48, 190, 100, 36, 6, 0)

# The large logo: the most room for it, and its edges. Then, while it turns in from the
# left, its middle, how wide and how large it is, and how deep it looks.
LOGO_ROOM = (520, 390)
LOGO_EDGE, LOGO_RIM = 9, 17
LOGO_ACROSS = _by_picture(
    *(40, -330, -45, 115, 225, 300, 362, 374, 368, 357, 347, 339, 332, 328)
)
LOGO_DOWN: Table = ((41, -235), (45, -226), (47, -208), (49, -192), (53, -180))
LOGO_TURNS = _by_picture(40, 0.3, 0.35, 0.55, 0.74, 0.87, 0.96, 1)
LOGO_GROWS = _by_picture(40, 1, 1.05, 1.07, 1.08, 1.1, 1.12, 1.12, 1.1, 1.07, 1.04, 1)
LOGO_DEEP = 46
LOGO_SIDE = 92
# As wide as this all of it is, and the arrows that lift it.
LIFT_WIDE = 760
# Where it is once it is lifted: on TV the player comes there, in front of it.
LIFTED, LIFTED_ROOM = (238, -302), (400, 300)

# The two arrows that pass: their corners from the point of the upper one, how far the
# second is behind it, and where that point is. Nothing of them is above the last line.
ARROW: Shape = (*((0, 0), (250, 80), (250, 214), (0, 134), (-250, 214), (-250, 80)),)
ARROW_ACROSS, ARROW_BEHIND, ARROWS_END = 337, 208, -551
ARROWS_RISE = _by_picture(
    *(51, 10, -53, -103, -177, -239, -318, -398, -478, -554, -623, -684, -739, -776),
    *(-806, -846, -874, -900),
)

# The tag: where it starts, its rows, what is around its text, and how far it is open.
TAG_LEFT, TAG_TOP, TAG_FOOT, TAG_AROUND = 483, -334, -271, 15
TAG_INK: Color = (28, 30, 30)
TAG_OPENS = _by_picture(59, 0, 0.09, 0.3, 0.6, 0.82, 0.98, 1)
TAG_CLOSES = _by_picture(156, 1, 0.74, 0.5, 0.28, 0.09, 0)
NAME = Letters(41, weight=620, width=74, size=30, open=400, gap=0.042)
NAME_FOOT = -282
# A name that is longer than this is written smaller.
NAME_ROOM = 1120
# The small arrows that run out of it: how far the first is, of the way from the start
# of the tag to its last place; how far apart they are, of what they are in the end.
MARK: Shape = ((0, 0), (10, 0), (17, 22), (10, 45), (0, 45), (7, 22))
MARKS, MARK_GAP, MARK_TOP, MARKS_BESIDE = 4, 40.5, -325, 25
MARKS_RUN: Table = (
    *((57, 0.2), (60, 0.31), (62, 0.42), (64, 0.51), (66, 0.61), (68, 0.73)),
    *((70, 0.81), (72, 0.89), (74, 0.95), (78, 0.985), (82, 1), (147, 1)),
    *((150, 0.965), (152, 0.81), (154, 0.6)),
)
MARKS_SPREAD: Table = (
    *((64, 0), (66, 0.28), (70, 0.62), (74, 0.83), (78, 0.95), (82, 1)),
    *((147, 1), (150, 0.85), (152, 0.6), (154, 0.3)),
)
MARKS_SHOW: Table = ((57, 0), (59, 1), (152, 1), (154, 0))

# The bar that runs along under the word, twice: its rows, and its two ends.
RUNNER_TOP, RUNNER_FOOT, RUNNER_LEFT = -67, -51, 1081
RUNNERS: tuple[tuple[Table, Table], ...] = (
    (
        (
            *((74, 1081), (76, 1103), (78, 1153), (80, 1203), (82, 1250), (84, 1297)),
            *((86, 1345), (88, 1393), (90, 1441), (92, 1488), (94, 1540), (96, 1570)),
        ),
        (
            *((59, 1081), (60, 1098), (62, 1152), (64, 1214), (66, 1280), (68, 1354)),
            *((70, 1415), (72, 1458), (74, 1489), (76, 1511), (78, 1526), (80, 1538)),
            *((82, 1545), (84, 1551), (88, 1557), (92, 1561), (95, 1563)),
        ),
    ),
    (
        (
            *((128, 1081), (130, 1121), (132, 1225), (134, 1318), (136, 1400)),
            *((138, 1472), (140, 1531), (142, 1575), (144.5, 1603)),
        ),
        (
            *((110, 1081), (112, 1119), (114, 1178), (116, 1250), (118, 1322)),
            *((120, 1399), (122, 1458), (124, 1502), (126, 1533), (128, 1554)),
            *((130, 1569), (132, 1581), (134, 1589), (136, 1594), (138, 1598)),
            *((140, 1601), (144.5, 1603)),
        ),
    ),
)
# The groups of small marks that the first one leaves, and how far apart they are.
TICKS, TICKS_START, TICKS_GAP, TICK_GAP, TICK_WIDE = (5, 4), 1104, 105, 13, 3
TICKS_SPREAD: Table = (
    *((84, 0.55), (86, 0.67), (88, 0.8), (90, 0.88), (94, 0.96), (98, 1)),
)

# How far down the word and the ground are in the end, and the panels with the logo.
WORD_SINKS = _by_picture(159, 0, 17, 45, 92, 160, 224, 300, 380)
PANELS_SINK = _by_picture(159, 0, 4, 21, 60, 124, 224, 294, 348, 395, 560)

# The color of a team is at least as light as the first, so that it can be seen on the
# ground, and the lights on that as the second. A second color is taken for the small
# parts if it is as light as the third and so far from the first color, in CIELAB. The
# two arrows that pass are at least as light as the last.
LEAST, LEAST_LIGHT, CLEAR, APART, LEAST_ARROW = 30, 42, 45, 35, 20
SILVER: Color = (214, 218, 222)
# From this lightness on the ring is dark enough beside the color, and up to the second
# the stitches are white.
RING_FITS, STITCHES_FIT = 42, 72


@dataclass(frozen=True, eq=False)
class _Layer:
    """Something drawn, with its colors as strong as they are solid.

    Its place is where its upper left pixel is from the left edge and the foot.
    """

    pixels: np.ndarray
    left: float
    top: float


@dataclass(frozen=True)
class _Colors:
    """What is painted in the colors of the team."""

    main: Color
    # The small parts, and the two arrows that pass.
    accent: Color
    arrows: Color
    lights: Color


@dataclass(frozen=True)
class _Pose:
    """How something stands: its middle on TV, its size and how far it is turned."""

    across: float
    down: float
    size: float
    turned: float


class _Field:
    """The picture that is painted, with its colors as strong as they are solid."""

    def __init__(self, size: tuple[int, int], unit: float, foot: int) -> None:
        self.size, self.unit = size, unit
        self.picture = np.zeros((*size, 4), np.uint8)
        # The row of the foot of the bar, from which all places are measured.
        self.foot = foot

    def lay(
        self,
        layer: _Layer,
        right: float = 0,
        down: float = 0,
        *,
        until: float | None = None,
    ) -> None:
        """Lay something where it belongs, or so many pixels of TV beside that.

        It can be cut off at a column of TV.
        """
        x = round(layer.left + right * self.unit)
        y = round(layer.top + down * self.unit) + self.foot
        rows, columns = layer.pixels.shape[:2]
        most = self.size[1] if until is None else round(until * self.unit)
        y0, y1 = max(y, 0), min(y + rows, self.size[0])
        x0, x1 = max(x, 0), min(x + columns, self.size[1], most)
        if y0 >= y1 or x0 >= x1:
            return
        pixels = layer.pixels[y0 - y : y1 - y, x0 - x : x1 - x]
        self._over(y0, x0, pixels)

    def grow(self, layer: _Layer, size: float, down: float) -> None:
        """Lay something in another size, which it gets from the left edge."""
        top = (WORD_MIDDLE + down) * self.unit * (1 - size) + layer.top * size
        top += down * self.unit * size
        rows, columns = layer.pixels.shape[:2]
        left = layer.left * size
        box = (
            max(floor(left), 0),
            max(floor(top + self.foot), 0),
            min(ceil(left + columns * size) + 1, self.size[1]),
            min(ceil(top + self.foot + rows * size) + 1, self.size[0]),
        )
        place = left, top + self.foot
        pixels = _warp(layer.pixels, place, (size, size), box)
        if pixels is not None:
            self._over(box[1], box[0], pixels)

    def turn(self, layers: tuple[_Layer, ...], pose: _Pose, deep: float) -> None:
        """Lay something deep that is turned around its upright middle.

        It is given at its full width and at smaller ones, each half the one before,
        and its place is measured from its own middle.
        """
        size, wide = pose.size, cos(radians(pose.turned))
        if size <= 0.01:
            return
        reach = deep * size * self.unit * sin(radians(pose.turned))
        # The front is further to the left the more of the right side is seen. Of what
        # is turned away the back is seen, which is the front mirrored.
        shift = -reach / 2 if wide >= 0 else reach / 2
        wide = wide if abs(wide) > 0.02 else 0.02
        level, across = 0, abs(wide) * size
        while across <= 0.5 and level < len(layers) - 1:
            across, level = across * 2, level + 1
        layer = layers[level]
        across = across if wide > 0 else -across
        x, y = pose.across * self.unit, pose.down * self.unit + self.foot
        rows, columns = layer.pixels.shape[:2]
        half = columns * abs(across) / 2 + abs(reach) / 2 + 2
        high = rows * size / 2 + 2
        box = (
            max(floor(x - half), 0),
            max(floor(y - high), 0),
            min(ceil(x + half), self.size[1]),
            min(ceil(y + high), self.size[0]),
        )
        place = x + layer.left * across, y + layer.top * size
        sizes = across, size
        front = _warp(layer.pixels, (place[0] + shift, place[1]), sizes, box)
        if front is None:
            return
        # Most of the side is hidden behind the front, if it is cut off or not.
        rim = ceil(abs(reach) / 2) + 1
        wider = box[0] - rim, box[1], box[2] + rim, box[3]
        shape = _warp(cv2.extractChannel(layer.pixels, 3), place, sizes, wider)
        if shape is not None and abs(reach) >= 1:
            brush = np.ones((1, 2 * round(abs(reach) / 2) + 1), np.uint8)
            shape = cv2.dilate(shape, brush)[:, rim:-rim]
            places = (np.arange(box[1], box[3]) + 0.5 - y) / (rows * size) + 0.5
            light = at(SIDES, pose.turned) if deep == DEEP else LOGO_SIDE
            self._over(box[1], box[0], _light_side(shape, places, light))
        self._over(box[1], box[0], front)

    def lay_bar(self, bar: np.ndarray, left: int, opacity: float) -> None:
        """Lay a bar where it belongs."""
        if opacity <= 0:
            return
        pixels = _strengthen(bar)
        if opacity < 1:
            pixels = cv2.convertScaleAbs(pixels, alpha=opacity)
        self.lay(_Layer(pixels, left, -len(bar)))

    def _over(self, top: int, left: int, pixels: np.ndarray) -> None:
        """Lay pixels on a part of the picture."""
        rows, columns = pixels.shape[:2]
        below = self.picture[top : top + rows, left : left + columns]
        left_over = cv2.bitwise_not(cv2.extractChannel(pixels, 3))
        cv2.add(_times(below, left_over), pixels, dst=below)

    def done(self) -> np.ndarray:
        """Return the picture."""
        return cv2.cvtColor(self.picture, cv2.COLOR_mRGBA2RGBA)


def _times(pixels: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Return as much of a picture as a mask has of each pixel, from 0 to 255."""
    return cv2.multiply(pixels, cv2.merge([mask] * 4), scale=1 / 255)


def _strengthen(picture: np.ndarray) -> np.ndarray:
    """Return a picture with each color only as strong as it is solid."""
    return cv2.cvtColor(np.ascontiguousarray(picture), cv2.COLOR_RGBA2mRGBA)


def _warp(
    pixels: np.ndarray,
    place: Point,
    size: tuple[float, float],
    box: tuple[int, int, int, int],
) -> np.ndarray | None:
    """Return what is in a box of something that starts here, in another size."""
    x0, y0, x1, y1 = box
    if x0 >= x1 or y0 >= y1:
        return None
    # Places are those of the middles of the pixels.
    way = np.array(
        [
            [size[0], 0, place[0] - x0 + (size[0] - 1) / 2],
            [0, size[1], place[1] - y0 + (size[1] - 1) / 2],
        ],
        np.float32,
    )
    return cv2.warpAffine(pixels, way, (x1 - x0, y1 - y0))


def _light_side(shape: np.ndarray, places: np.ndarray, light: float) -> np.ndarray:
    """Return the side of something deep, with a dark line around it."""
    rows = (along(SIDE_ROWS, places) * light).clip(0, 255).astype(np.uint8)
    inside = cv2.erode(shape, np.ones((3, 3), np.uint8))
    line = cv2.subtract(shape, inside)
    rows = np.repeat(rows[:, None], shape.shape[1], axis=1)
    gray = cv2.multiply(inside, rows, scale=1 / 255)
    gray = cv2.add(gray, cv2.convertScaleAbs(line, alpha=0.3))
    return cv2.merge([gray, gray, gray, shape])


class _Sketch:
    """A picture on which the panels and the ground are drawn once."""

    def __init__(self, unit: float, box: tuple[float, float, float, float]) -> None:
        self.unit = unit
        self.left, self.top = floor(box[0] * unit), floor(box[1] * unit)
        size = ceil(box[3] * unit) - self.top, ceil(box[2] * unit) - self.left
        self.picture = np.zeros((*size, 4), np.float32)

    def _place(self, points: Iterable[Point]) -> np.ndarray:
        """Return places in 16ths of a pixel, as they are drawn with them."""
        there = np.array(list(points), np.float64) * self.unit
        return np.round((there - (self.left, self.top) - 0.5) * 16).astype(np.int32)

    def fill(
        self, points: Shape, color: Color, foot: Color | None = None, solid: float = 1
    ) -> None:
        """Fill a shape with a color, or from one to another downward."""
        places = self._place(points)
        mask, corner = self._find_mask([places], 1)
        cv2.fillPoly(mask, [places - 16 * np.array(corner)], 255, cv2.LINE_AA, 4)
        self._cover(mask, corner, color, foot, solid)

    def _find_mask(
        self, places: list[np.ndarray], around: int
    ) -> tuple[np.ndarray, tuple[int, int]]:
        """Return an empty mask for these places, and the pixel where it starts.

        It has so much around them, and nothing beyond the picture.
        """
        rows, columns = self.picture.shape[:2]
        every = np.concatenate(places)
        x0, y0 = (max(int(each) // 16 - around, 0) for each in every.min(axis=0))
        x1, y1 = (int(each) // 16 + around + 2 for each in every.max(axis=0))
        size = max(min(y1, rows) - y0, 1), max(min(x1, columns) - x0, 1)
        return np.zeros(size, np.uint8), (x0, y0)

    def draw(
        self,
        points: Shape,
        color: Color,
        wide: float,
        *,
        solid: float = 1,
        blur: float = 0,
        stitch: float = 0,
    ) -> None:
        """Draw a line through these points, or only stitches of such a length."""
        lines = [points]
        if stitch:
            lines = list(_cut(points, stitch))
        # A line thinner than a pixel is a faint one.
        thick = max(wide * self.unit, 0.2)
        places = [self._place(line) for line in lines]
        soft = max(blur * self.unit, 0.3) if blur else 0
        mask, corner = self._find_mask(places, ceil(thick / 2 + 4 * soft) + 2)
        places = [each - 16 * np.array(corner) for each in places]
        cv2.polylines(mask, places, False, 255, max(round(thick), 1), cv2.LINE_AA, 4)
        if blur:
            mask = cv2.GaussianBlur(mask, (0, 0), soft)
        self._cover(mask, corner, color, None, solid * min(thick, 1))

    def _cover(
        self,
        mask: np.ndarray,
        corner: tuple[int, int],
        color: Color,
        foot: Color | None,
        solid: float,
    ) -> None:
        """Lay a color on it as far as a mask tells, which starts at this pixel."""
        x, y, wide, high = cv2.boundingRect(mask)
        if not wide:
            return
        place = slice(y, y + high), slice(x, x + wide)
        share = mask[place] * np.float32(solid / 255)
        layer = np.empty((high, wide, 4), np.float32)
        layer[:] = (*color, 255)
        if foot is not None:
            down = np.linspace(0, 1, high, dtype=np.float32)[:, None, None]
            ends = np.array(color, np.float32), np.array(foot, np.float32)
            layer[..., :3] = ends[0] + down * (ends[1] - ends[0])
        x, y = x + corner[0], y + corner[1]
        part = self.picture[y : y + high, x : x + wide]
        part[:] = cv2.blendLinear(part, layer, 1 - share, share)

    def copy(self) -> Self:
        """Return the same, to draw more on it."""
        other = copy(self)
        other.picture = self.picture.copy()
        return other

    def done(self) -> _Layer:
        """Return it."""
        return _Layer(cv2.convertScaleAbs(self.picture), self.left, self.top)


def _cut(points: Shape, long: float) -> Iterable[Shape]:
    """Return stitches of this length along a line."""
    for (x0, y0), (x1, y1) in itertools.pairwise(points):
        whole = max(float(np.hypot(x1 - x0, y1 - y0)), 1)
        for start in np.arange(0, whole - long, 1.9 * long):
            ends = start / whole, (start + long) / whole
            first, last = ((x0 + (x1 - x0) * s, y0 + (y1 - y0) * s) for s in ends)
            yield first, last


def paint(scene: Scene) -> np.ndarray:
    """Return the picture at this moment."""
    now = scene.seconds * RATE + (STARTS if scene.emblem else PLAIN_STARTS)
    unit, colors = _find_unit(scene), _find_colors(scene)
    _prepare(scene, unit, colors)
    room = scene.room
    foot = room.top + bar_rows(scene.bar, scene.width)
    field = _Field((room.rows, room.columns), unit, foot)
    if scene.seconds <= 0 or now >= ENDS:
        field.lay_bar(scene.old if scene.seconds <= 0 else scene.new, room.left, 1)
        return field.done()
    if now < BAR_GOES[-1][0]:
        _lay_old_bar(field, scene, now)
    field.lay_bar(scene.new, room.left, at(BAR_IS_BACK, now))
    sinks = at(WORD_SINKS, now)
    ground = at(GROUND_RISES, now) - GROUND_TOP + sinks
    if ground < -GROUND_TOP:
        field.lay(_draw_ground(unit, field.size[1], colors.lights), 0, ground)
        _lay_runner(field, colors.accent, now, sinks)
    _lay_panels(field, scene, colors, now)
    _lay_tag(field, scene, colors.accent, now)
    _lay_word(field, colors.main, now, sinks)
    return field.done()


def _find_unit(scene: Scene) -> float:
    """Return how many of our pixels one of TV has.

    A large bar is almost as wide as the picture, so there all of it is smaller beside
    the bar.
    """
    return round(min(UNIT * scene.scale, scene.room.columns / TV_WIDE), 6)


def _prepare(scene: Scene, unit: float, colors: _Colors) -> None:
    """Draw ahead of time what later pictures need, a little in each picture."""
    steps, at_once = _find_steps(scene, unit, colors)
    for step in steps[: at_once + max(int(scene.seconds * RATE), 0)]:
        began = perf_counter()
        step()
        # One that was skipped is made up for, but only one in each picture. Those that
        # are drawn already take no time.
        if scene.seconds > 0 and perf_counter() - began > SLOW:
            return


def _find_steps(
    scene: Scene, unit: float, colors: _Colors
) -> tuple[list[Callable[[], object]], int]:
    """Return what draws each part, in the order in which they are needed.

    Then how many of them the first picture draws.
    """
    columns, emblem, name = scene.room.columns, scene.emblem, find_name(scene)
    # O is there twice.
    letters = [
        partial(_draw_letter, unit, letter, colors.main)
        for letter in dict.fromkeys(letter for letter, *_ in WORD)
    ]
    ground = [
        partial(_shade_ground, unit, columns),
        partial(_draw_ground, unit, columns, colors.lights),
    ]
    panels = [
        partial(draw, unit, colors)
        for draw in (_fill_panels, _stitch_panels, _draw_upper, _draw_foot_panel)
    ]
    last: list[Callable[[], object]] = [partial(_draw_arrow, unit, colors.arrows)]
    if emblem:
        last.append(partial(_draw_rest, unit, emblem, colors))
    if name:
        last.append(partial(_draw_tag, unit, name))
    last.append(partial(_draw_word, unit, colors.main))
    if emblem:
        spot = _find_spot(scene)
        outline = partial(_draw_outline, scene.scale, emblem, *spot)
        logo = partial(_draw_logo, unit, emblem)
        return [outline, logo, *letters, *ground, *panels, *last], 1
    # The bar goes at once, and the letters come after three pictures.
    first = [letters[0], panels[0], ground[0]]
    later = [*letters[1:5], ground[1], panels[1], *letters[5:7], panels[2]]
    later += [letters[7], panels[3]]
    return [*first, *later, *last], len(first)


def find_name(scene: Scene) -> str:
    """Return the scorer's name as it is written, empty if it is not known."""
    scorer = scene.touchdown
    return " ".join(f"{scorer.first_name} {scorer.last_name}".upper().split())


def _find_colors(scene: Scene) -> _Colors:
    """Return what is painted in which color."""
    return _pick_colors(scene.paint.color, scene.pair.alternate)


@lru_cache(maxsize=64)
def _pick_colors(own: Color, other: Color) -> _Colors:
    """Return the same for a team with these two colors."""
    main = _lift(own, LEAST)
    far = float(np.linalg.norm(to_lab(other) - to_lab(main))) >= APART
    if far and to_lab(other)[0] >= CLEAR:
        accent = other
    else:
        accent = main if to_lab(main)[0] >= CLEAR else SILVER
    arrows = _lift(other, LEAST_ARROW) if far else accent
    return _Colors(main, accent, arrows, _lift(own, LEAST_LIGHT))


def _lift(color: Color, least: float) -> Color:
    """Return a color, or a brighter one of its kind if it is darker than this."""
    strong = np.maximum(np.array(color, np.float64), 1)
    while to_lab(_round(strong))[0] < least:
        # One that cannot get any stronger gets whiter.
        strong = np.minimum(strong * 1.05 + (strong.max() >= 250) * 4, 255)
    return _round(strong)


def _round(color: np.ndarray) -> Color:
    """Return a color in whole numbers."""
    red, green, blue = (int(each) for each in color.clip(0, 255).round())
    return red, green, blue


def _shade(color: Color, by: float) -> Color:
    """Return a color so many times as light."""
    return _round(np.array(color) * by)


def _find_spot(scene: Scene) -> tuple[Point, tuple[float, float]]:
    """Return where the middle of the logo is on the bar, and the most room for it."""
    bar, by_away = scene.bar, scene.touchdown.by_away
    side, emblem = bar.away if by_away else bar.home, scene.emblem or ""
    if not emblem.startswith(MODERN_LOGOS):
        return side.helmet, (bar.emblem_width, side.helmet_height)
    spot = LOGOS[bar.plate][PurePosixPath(emblem).stem]
    wide, high = (each * spot.zoom for each in bar.logo_size)
    return (spot.left if by_away else spot.right, spot.y), (wide, high)


@lru_cache(maxsize=4)
def _draw_outline(
    scale: float, name: str, middle: Point, room: tuple[float, float]
) -> tuple[_Layer, _Layer]:
    """Return the outline of the logo on the bar, and all that the logo covers there.

    Their places are in pixels of the bar.
    """
    logo = _soften(name)
    fit = min(room[0] / logo.width, room[1] / logo.height) * scale
    size = max(round(logo.width * fit), 1), max(round(logo.height * fit), 1)
    around = ceil(9 * scale) + 2
    flat = np.asarray(logo.resize(size, Image.Resampling.LANCZOS).convert("RGBa"))
    flat = np.pad(flat, ((around, around), (around, around), (0, 0)))
    shape = cv2.extractChannel(flat, 3)
    reach = max(round(3 * scale), 1)
    brush = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * reach + 1,) * 2)
    small = np.ones((2, 2), np.uint8)
    wider = cv2.dilate(shape, brush)
    both = (shape, wider)
    lines = [cv2.morphologyEx(each, cv2.MORPH_GRADIENT, small) for each in both]
    # What is between two colors inside.
    inside = cv2.morphologyEx(flat[..., :3], cv2.MORPH_GRADIENT, small).max(axis=2)
    inside = cv2.convertScaleAbs(inside, alpha=0.8)
    lines = cv2.max(cv2.max(*lines), cv2.min(inside, cv2.erode(shape, small)))
    lines = cv2.convertScaleAbs(lines, alpha=OUTLINE_SOLID)
    left = round(middle[0] * scale - size[0] / 2) - around
    top = round(middle[1] * scale - size[1] / 2) - around
    covers = cv2.GaussianBlur(cv2.dilate(wider, brush), (0, 0), max(1.2 * scale, 0.5))
    return _Layer(cv2.merge([lines] * 4), left, top), _Layer(covers, left, top)


def _lay_old_bar(field: _Field, scene: Scene, now: float) -> None:
    """Lay the old bar, on which the logo turns into its outline and back."""
    share, left = at(OUTLINED, now), scene.room.left
    opacity = at(BAR_GOES, now)
    if share <= 0 or scene.emblem is None:
        field.lay_bar(scene.old, left, opacity)
        return
    outline, covers = _draw_outline(scene.scale, scene.emblem, *_find_spot(scene))
    bar = scene.old.copy()
    rows, columns = covers.pixels.shape
    # The bar can have rows above it.
    top = int(covers.top) + len(bar) - bar_rows(scene.bar, scene.width)
    start = int(covers.left)
    y0, x0 = max(top, 0), max(start, 0)
    y1, x1 = min(top + rows, len(bar)), min(start + columns, bar.shape[1])
    hole = covers.pixels[y0 - top : y1 - top, x0 - start : x1 - start]
    hole = hole[..., None] * np.float32(share / 255)
    part = bar[y0:y1, x0:x1].astype(np.float32)
    empty = np.zeros_like(bar)
    if bar[-1, 0, 3] == 255:
        # It has its field behind it, which is then seen instead.
        empty = lay_on_ground(scene.bar, empty)
        part += (empty[y0:y1, x0:x1] - part) * hole
    else:
        part[..., 3:] *= 1 - hole
    bar[y0:y1, x0:x1] = part.round().astype(np.uint8)
    field.lay_bar(bar, left, opacity)
    size = at(OUTLINE_GROWS, now)
    x = left + outline.left - columns * (size - 1) / 2
    y = field.foot - len(bar) + top - rows * (size - 1) / 2
    box = (
        max(floor(x), 0),
        max(floor(y), 0),
        min(ceil(x + columns * size), field.size[1]),
        min(ceil(y + rows * size), field.size[0]),
    )
    lines = _warp(outline.pixels, (x, y), (size, size), box)
    if lines is not None:
        lines = cv2.convertScaleAbs(lines, alpha=share * opacity)
        field.lay(_Layer(lines, box[0], box[1] - field.foot))


@lru_cache(maxsize=2)
def _shade_ground(unit: float, columns: int) -> _Sketch:
    """Return the dark ground without its lines. It must not be changed."""
    sketch = _Sketch(unit, (0, GROUND_TOP, columns / unit, 0))
    rows = (np.arange(len(sketch.picture)) + 0.5 + sketch.top) / unit
    back = along(BACK_ROWS, (rows - GROUND_TOP) / (FRONT - GROUND_TOP))
    light = np.where(rows < FRONT, back, along(FRONT_ROWS, 1 - rows / FRONT))
    # It is a little lighter in some places than in others.
    across = np.arange(sketch.picture.shape[1]) / unit / 97
    waves = np.outer(np.cos(rows / 31), np.sin(across))
    waves += np.outer(np.sin(rows / 31), np.cos(across))
    shade = (light[:, None] * (1 + 0.07 * waves)).astype(np.float32)
    colors = [shade * np.float32(each) for each in (0.98, 1, 1.03)]
    sketch.picture[:] = cv2.merge([*colors, np.full_like(shade, 255)])
    return sketch


@lru_cache(maxsize=2)
def _draw_ground(unit: float, columns: int, color: Color) -> _Layer:
    """Return the dark ground, as wide as the picture."""
    wide = columns / unit
    sketch = _shade_ground(unit, columns).copy()
    for start in np.arange(700, max(wide, 701), 310):
        slant = (start, GROUND_TOP + 12), (start + 34, GROUND_TOP + 12)
        foot = (start + 12, FRONT - 4), (start - 34, FRONT - 4)
        sketch.fill((*slant, *foot), (20, 21, 23), solid=0.55)
    for x0, y0, x1, y1, thick in SEAMS:
        end = wide if x1 == TV_WIDE and y0 == -11 else x1
        sketch.draw(((x0, y0), (end, y1)), (12, 12, 13), thick, solid=0.85)
    for x0, y0, x1, y1, thick in LIGHTS:
        line = (x0, y0), (x1, y1)
        sketch.draw(line, color, 2.2 * thick, solid=0.4, blur=5)
        sketch.draw(line, color, thick)
    return sketch.done()


def _draw_panels(unit: float, colors: _Colors) -> tuple[_Layer, _Layer]:
    """Return the panels beside the logo: the upper ones, and the one at the foot."""
    return _draw_upper(unit, colors), _draw_foot_panel(unit, colors)


@lru_cache(maxsize=2)
def _fill_panels(unit: float, colors: _Colors) -> _Sketch:
    """Return the upper panels without their lines. It must not be changed."""
    main = colors.main
    top, foot = _shade(main, 1.02), _shade(main, 0.8)
    rim, dark = PANEL_RIM, PANEL_DARK
    upper = _Sketch(unit, (0, -440, 670, 0))
    upper.fill(PLATE_BEHIND, (52, 54, 56), (36, 37, 39))
    upper.draw(PLATE_EDGE, colors.accent, 4)
    upper.fill(POST, colors.accent)
    upper.fill(UPPER_RIM, rim, dark)
    upper.fill(UPPER, top, foot)
    upper.fill(OUTER_RIM, rim, dark)
    upper.fill(OUTER, top, foot)
    upper.fill(STRUT, dark, (18, 19, 20))
    upper.fill(LOWER, _shade(main, 0.95), _shade(main, 1.04))
    return upper


def _find_panel_inks(main: Color) -> tuple[Color, Color]:
    """Return what the stitches on a panel and the light on it are drawn in."""
    thread = (236, 238, 238) if to_lab(main)[0] < STITCHES_FIT else (70, 72, 74)
    return thread, _round(np.array(main) * 0.6 + 102)


@lru_cache(maxsize=2)
def _stitch_panels(unit: float, colors: _Colors) -> _Sketch:
    """Return the same with their stitches. It must not be changed."""
    upper = _fill_panels(unit, colors).copy()
    thread, _ = _find_panel_inks(colors.main)
    for outline in (
        ((204, -424), (387, -416), (441, -306)),
        ((-20, -405), (171, -393), (370, -3)),
        ((-30, -424), (184, -4)),
        ((-20, -328), (142, -10)),
    ):
        upper.draw(outline, thread, 2, stitch=7, solid=0.9)
    return upper


@lru_cache(maxsize=2)
def _draw_upper(unit: float, colors: _Colors) -> _Layer:
    """Return the upper panels."""
    main, upper = colors.main, _stitch_panels(unit, colors).copy()
    _, light = _find_panel_inks(main)
    # Each is pressed in twice, and light falls on its upper edges.
    for points, wide in (
        (((222, -402), (366, -396), (416, -304)), 9),
        (((262, -376), (344, -372), (378, -304)), 6),
        (((0, -380), (150, -371), (338, -4)), 10),
        (((34, -350), (122, -343), (294, -6)), 7),
        (((-10, -200), (22, -186), (108, -16)), 8),
    ):
        lower = tuple((x + 3, y + 9) for x, y in points)
        upper.draw(lower, _shade(main, 0.55), wide, solid=0.5, blur=3)
        upper.draw(points, light, wide, solid=0.6, blur=2)
    return upper.done()


@lru_cache(maxsize=2)
def _draw_foot_panel(unit: float, colors: _Colors) -> _Layer:
    """Return the panel at the foot."""
    main = colors.main
    thread, light = _find_panel_inks(main)
    low = _Sketch(unit, (200, -130, 620, 0))
    low.fill(FOOT_PANEL, _shade(main, 0.8), _shade(main, 1.02))
    low.draw((*FOOT_PANEL[-1:], *FOOT_PANEL[:1]), PANEL_DARK, 14)
    low.draw(FOOT_PANEL[1:4], PANEL_RIM, 7)
    low.draw(((458, -96), (512, -12)), thread, 2, stitch=7, solid=0.9)
    low.draw(((542, -128), (592, -50), (592, 0)), thread, 2, stitch=7, solid=0.9)
    low.draw(((500, -110), (556, -20)), light, 12, solid=0.5, blur=4)
    return low.done()


@lru_cache(maxsize=2)
def _draw_logo(unit: float, name: str) -> tuple[tuple[_Layer, ...], float]:
    """Return the large logo with its edges, and how large it is once it is lifted."""
    logo = _soften(name)
    box = logo.getbbox()
    logo = logo.crop(box) if box else logo
    fit = min(LOGO_ROOM[0] / logo.width, LOGO_ROOM[1] / logo.height)
    lifted = min(LIFTED_ROOM[0] / logo.width, LIFTED_ROOM[1] / logo.height) / fit
    size = tuple(max(round(each * fit * unit), 1) for each in logo.size)
    flat = logo.convert("RGBa").resize((size[0], size[1]), Image.Resampling.BICUBIC)
    around = ceil(LOGO_RIM * unit) + 3
    pixels = np.pad(np.asarray(flat), ((around, around), (around, around), (0, 0)))
    shape = cv2.copyMakeBorder(
        cv2.extractChannel(pixels, 3), 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0
    )[1:-1, 1:-1]
    # How far each pixel is from the logo.
    away = cv2.distanceTransform((shape < 128).astype(np.uint8), cv2.DIST_L2, 5) / unit
    rim = ((LOGO_RIM - away) * unit + 0.5).clip(0, 1)
    edge = ((LOGO_EDGE - away) * unit + 0.5).clip(0, 1)
    rim *= 1 - shape * np.float32(1 / 255)
    shades = np.linspace(232, 168, len(shape), dtype=np.float32)[:, None]
    gray = (52 + (shades - 52) * edge) * rim
    gray, solid = (cv2.convertScaleAbs(each) for each in (gray, rim * 255))
    pixels = cv2.add(pixels, cv2.merge([gray, gray, gray, solid]))
    rows, columns = shape.shape
    return _halve(_Layer(pixels, -columns / 2, -rows / 2)), lifted


def _halve(layer: _Layer) -> tuple[_Layer, ...]:
    """Return something and narrower ones, each half as wide as the one before."""
    sizes = [layer]
    for _ in range(4):
        pixels = sizes[-1].pixels
        rows, columns = pixels.shape[:2]
        # An even number, so that it stays in the middle.
        if columns % 2:
            pixels = cv2.copyMakeBorder(pixels, 0, 0, 0, 1, cv2.BORDER_CONSTANT)
            columns += 1
        size = columns // 2, rows
        pixels = cv2.resize(pixels, size, interpolation=cv2.INTER_AREA)
        sizes.append(_Layer(pixels, sizes[-1].left / 2, layer.top))
    return tuple(sizes)


@lru_cache(maxsize=2)
def _draw_rest(unit: float, name: str, colors: _Colors) -> _Layer:
    """Return the panels with the lifted logo in front of them."""
    (upper, low), (logos, size) = _draw_panels(unit, colors), _draw_logo(unit, name)
    rows, columns = logos[0].pixels.shape[:2]
    high = ceil(max(-upper.top, rows * size / 2 - LIFTED[1] * unit)) + 2
    wide = max(upper.pixels.shape[1], ceil(LIFTED[0] * unit + columns * size / 2)) + 2
    field = _Field((high, wide), unit, high)
    field.lay(upper)
    field.lay(low)
    field.turn(logos, _Pose(*LIFTED, size, 0), LOGO_DEEP)
    return _Layer(field.picture, 0, -high)


@lru_cache(maxsize=2)
def _draw_arrow(unit: float, color: Color) -> _Layer:
    """Return one of the two arrows that pass. Its point is at the top."""
    box = ARROW_ACROSS - 250, 0, ARROW_ACROSS + 250, 214
    sketch = _Sketch(unit, box)
    shape = tuple((x + ARROW_ACROSS, y) for x, y in ARROW)
    sketch.fill(shape, _shade(color, 0.96), _round(np.array(color) * 0.93 + 14))
    return sketch.done()


def _lay_panels(field: _Field, scene: Scene, colors: _Colors, now: float) -> None:
    """Lay the panels, the logo in front of them, and the arrows that lift it."""
    sinks, unit = at(PANELS_SINK, now), field.unit
    rises = at(ARROWS_RISE, now)
    if now >= ARROWS_RISE[-1][0]:
        if scene.emblem:
            field.lay(_draw_rest(unit, scene.emblem, colors), down=sinks)
            return
        for layer in _draw_panels(unit, colors):
            field.lay(layer, down=sinks)
        return
    if now > PANELS_RIGHT[0][0]:
        upper, low = _draw_panels(unit, colors)
        field.lay(upper, at(PANELS_RIGHT, now), at(PANELS_DOWN, now))
        field.lay(low, 0, at(FOOT_PANEL_DOWN, now))
    passes = now > ARROWS_RISE[0][0]
    if scene.emblem and now > LOGO_ACROSS[0][0]:
        logos, _ = _draw_logo(unit, scene.emblem)
        turned = float(np.degrees(np.arccos(min(at(LOGO_TURNS, now), 1))))
        place = at(LOGO_ACROSS, now), at(LOGO_DOWN, now)
        pose = _Pose(*place, at(LOGO_GROWS, now), turned)
        if passes:
            _lift_logo(field, scene.emblem, colors, pose, rises)
        else:
            field.turn(logos, pose, LOGO_DEEP)
    if passes:
        arrow = _draw_arrow(unit, colors.arrows)
        for behind in (0, ARROW_BEHIND):
            _lay_arrow(field, arrow, rises + behind)


def _lay_arrow(field: _Field, arrow: _Layer, down: float) -> None:
    """Lay one of the two arrows that pass, as far as it is below their end."""
    if (down - ARROWS_END) * field.unit > 2:
        field.lay(arrow, down=down)
        return
    columns = min(round(LIFT_WIDE * field.unit), field.size[1])
    line, first = _mask_below(field, ARROWS_END, columns)
    top = round(arrow.top + down * field.unit) + field.foot
    gone = first - top
    if gone >= len(arrow.pixels):
        return
    pixels = arrow.pixels[max(gone, 0) :].copy()
    start = max(-gone, 0)
    left = round(arrow.left)
    part = pixels[: max(len(line) - start, 0), : max(columns - left, 0)]
    if part.size:
        mask = line[start : start + len(part), left : left + part.shape[1]]
        part[:] = _times(part, mask)
    place = top + max(gone, 0) - field.foot
    field.lay(_Layer(pixels, arrow.left, place))


def _lift_logo(
    field: _Field, name: str, colors: _Colors, pose: _Pose, rises: float
) -> None:
    """Lay the logo as it comes, and below the second arrow as it stays."""
    rest = _draw_rest(field.unit, name, colors)
    wide = min(max(rest.pixels.shape[1], round(LIFT_WIDE * field.unit)), field.size[1])
    line, first = _mask_below(field, rises + ARROW_BEHIND + 67, wide)
    below = field.picture[first:, :wide].copy()
    field.turn(_draw_logo(field.unit, name)[0], pose, LOGO_DEEP)
    # Below the line the logo is lifted, with the ground behind the panels.
    top = round(rest.top) + field.foot - first
    part = rest.pixels[max(-top, 0) :, :wide]
    place = slice(max(top, 0), None), slice(0, part.shape[1])
    solid = cv2.bitwise_not(cv2.extractChannel(part, 3))
    below[place] = cv2.add(_times(below[place], solid), part)
    # Only these rows have something of both.
    now, both = field.picture[first:, :wide], len(line)
    mixed = cv2.add(
        _times(now[:both], cv2.bitwise_not(line)), _times(below[:both], line)
    )
    now[:both], now[both:] = mixed, below[both:]


def _mask_below(field: _Field, top: float, columns: int) -> tuple[np.ndarray, int]:
    """Return what is below a line with the slants of the arrows, from 0 to 255.

    Only the rows with the line itself, and the first of them: all of it is below them.
    """
    wide = np.abs((np.arange(columns) + 0.5) / field.unit - ARROW_ACROSS)
    line = ((top + wide * 80 / 250) * field.unit + field.foot).astype(np.float32)
    # There is always a row, also if the line is beyond the picture.
    first = min(max(floor(line.min()) - 1, 0), field.size[0] - 1)
    last = min(max(ceil(line.max()) + 1, first + 1), field.size[0])
    inside = np.arange(first, last, dtype=np.float32)[:, None] + 1 - line[None]
    return cv2.convertScaleAbs(inside.clip(0, 1), alpha=255), first


def _lay_runner(field: _Field, color: Color, now: float, sinks: float) -> None:
    """Lay the bar that runs along under the word, and the marks that it leaves."""
    (left, right), (next_left, next_right) = (
        (at(starts, now), at(ends, now)) for starts, ends in RUNNERS
    )
    rows = RUNNER_TOP + sinks, RUNNER_FOOT + sinks
    spread = at(TICKS_SPREAD, now)
    for group in range(TICKS[0]):
        for mark in range(TICKS[1]):
            x = TICKS_START + (group * TICKS_GAP + mark * TICK_GAP) * spread
            if max(next_right, 0) < x < left - TICK_WIDE:
                _lay_box(field, color, x, x + TICK_WIDE, *rows)
    for start, end in ((left, right), (next_left, next_right)):
        _lay_box(field, color, start, end, *rows)


def _lay_box(
    field: _Field, color: Color, left: float, right: float, top: float, foot: float
) -> None:
    """Lay a plain box, with soft ends between two pixels."""
    if right - left < 0.5:
        return
    x0, x1 = left * field.unit, min(right * field.unit, field.size[1])
    start, end = floor(x0), ceil(x1)
    if start >= end:
        return
    pixels = np.arange(start, end)
    inside = np.minimum(pixels + 1, x1) - np.maximum(pixels, x0)
    rows = max(round((foot - top) * field.unit), 1)
    row = np.array([*color, 255]) * inside.clip(0, 1)[:, None]
    layer = np.repeat(row.round().astype(np.uint8)[None], rows, axis=0)
    field.lay(_Layer(layer, start, round(top * field.unit)))


@lru_cache(maxsize=4)
def _draw_tag(unit: float, name: str) -> tuple[_Layer, float]:
    """Return the tag with a name, and how wide it is on TV."""
    wide = min(text_width(name, NAME), NAME_ROOM)
    place = TAG_LEFT + TAG_AROUND, NAME_FOOT
    white = (244, 245, 245)
    text = write_once(unit, name, NAME, place, white, before=0, room=NAME_ROOM)
    # What is above some letters needs more room.
    rows = np.flatnonzero(text.pixels[..., 3].max(axis=1) > 60)
    highest = (text.top + rows[0]) / unit if len(rows) else 0
    top = min(TAG_TOP, highest - 6)
    right = TAG_LEFT + wide + 2 * TAG_AROUND
    sketch = _Sketch(unit, (TAG_LEFT, top, right, TAG_FOOT))
    sketch.picture[:] = (*TAG_INK, 255)
    y, x = text.top - sketch.top, text.left - sketch.left
    high, long = sketch.picture.shape[:2]
    part = text.strong[max(-y, 0) : high - y, max(-x, 0) : long - x]
    y, x = max(y, 0), max(x, 0)
    there = sketch.picture[y : y + part.shape[0], x : x + part.shape[1]]
    there *= 1 - part[..., 3:] / 255
    there += part
    return sketch.done(), wide + 2 * TAG_AROUND


@lru_cache(maxsize=2)
def _draw_mark(unit: float, color: Color) -> _Layer:
    """Return one of the small arrows beside the tag."""
    sketch = _Sketch(unit, (0, MARK_TOP, 18, MARK_TOP + 45))
    sketch.fill(tuple((x, y + MARK_TOP) for x, y in MARK), color)
    return sketch.done()


def _lay_tag(field: _Field, scene: Scene, color: Color, now: float) -> None:
    """Lay the tag with the scorer's name, and the small arrows that run out of it."""
    name = find_name(scene)
    opens = at(TAG_OPENS, now) * at(TAG_CLOSES, now)
    if not name:
        return
    tag, wide = _draw_tag(field.unit, name)
    if opens > 0:
        field.lay(tag, until=TAG_LEFT + wide * opens)
    shows = at(MARKS_SHOW, now)
    if shows <= 0:
        return
    mark = _draw_mark(field.unit, color)
    if shows < 1:
        faint = cv2.convertScaleAbs(mark.pixels, alpha=shows)
        mark = _Layer(faint, mark.left, mark.top)
    way = wide + MARKS_BESIDE + (MARKS - 1) * MARK_GAP
    first = TAG_LEFT + way * at(MARKS_RUN, now)
    gap = MARK_GAP * at(MARKS_SPREAD, now)
    # Those that are not out yet lie on each other.
    for number in range(MARKS if gap else 1):
        field.lay(mark, first - number * gap)


def _move_in(corners: Corners, by: float) -> Corners:
    """Return a shape whose edges are this much further in, with sharp corners."""
    moved = []
    for index, (x, y, radius) in enumerate(corners):
        before, after = corners[index - 1], corners[(index + 1) % len(corners)]
        here = np.array((x - before[0], y - before[1]))
        there = np.array((after[0] - x, after[1] - y))
        # What is inside is on the right of each edge.
        one, other = (
            np.array((-way[1], way[0])) / np.hypot(*way) for way in (here, there)
        )
        corner = (one + other) / (1 + float(one @ other))
        # A very sharp one would reach too far.
        corner *= min(SHARPEST / float(np.hypot(*corner)), 1)
        spot = np.array((x, y)) + corner * by
        moved.append((float(spot[0]), float(spot[1]), max(radius - by, 2)))
    return tuple(moved)


def _round_corners(corners: Corners) -> list[Point]:
    """Return the outline of a shape, with its corners as round as they are."""
    outline: list[Point] = []
    count = len(corners)
    for index, (x, y, radius) in enumerate(corners):
        ends = []
        for beside in (corners[index - 1], corners[(index + 1) % count]):
            way = np.array(beside[:2]) - (x, y)
            far = max(float(np.hypot(*way)), 1e-6)
            ends.append(np.array((x, y)) + way * min(radius / far, 0.5))
        start, end = ends
        for share in np.linspace(0, 1, 9 if radius > 5 else 3):
            # Almost an arc.
            one, other = (1 - share) ** 2, share**2
            middle = 2 * share * (1 - share) * 0.78
            whole = one + middle + other
            spot = (start * one + np.array((x, y)) * middle + end * other) / whole
            outline.append((float(spot[0]), float(spot[1])))
    return outline


@lru_cache(maxsize=32)
def _draw_letter(unit: float, letter: str, color: Color) -> tuple[_Layer, ...]:
    """Return a letter of the word from its middle, and the same in smaller widths."""
    finer = 3 if unit < 0.7 else 2
    large = unit * finer
    wide, around = _letter_wide(letter), 4
    lean = LEAN * WORD_HIGH / 2
    columns = 2 * ceil((wide / 2 + lean + around) * unit)
    rows = 2 * ceil((WORD_HIGH / 2 + around) * unit)

    def draw(picture: np.ndarray, by: float, ink: tuple[int, ...]) -> None:
        """Fill what is so far in from the edge of the letter."""
        places = []
        for number, shape in enumerate(SHAPES[letter]):
            # The edge of what is open inside goes the other way.
            outline = _round_corners(_move_in(shape, -by if number else by))
            there = np.array(outline) - (wide / 2, WORD_HIGH / 2)
            there[:, 0] -= LEAN * there[:, 1]
            there = there * large + (columns * finer / 2, rows * finer / 2)
            places.append(np.round((there - 0.5) * 16).astype(np.int32))
        cv2.fillPoly(picture, places, ink, cv2.LINE_8, 4)

    down = (np.arange(rows * finer) + 0.5) / (rows * finer)
    down = ((down - 0.5) * rows / unit / WORD_HIGH + 0.5).clip(0, 1)
    # It looks woven, a little more so toward its foot.
    y = np.cos(np.arange(rows * finer) / large * 2.3)
    x = np.cos(np.arange(columns * finer) / large * 2.3)
    shades, woven = along(SHADES, down), 0.035 * (0.35 + 0.65 * down)
    light = np.outer(shades * woven, x).astype(np.float32)
    light += (shades * (1 - woven * y)).astype(np.float32)[:, None]
    fill = [cv2.convertScaleAbs(light, alpha=each) for each in color]
    ring = RING_INK if to_lab(color)[0] >= RING_FITS else DARK_RING
    pixels = np.zeros((rows * finer, columns * finer, 4), np.uint8)
    for start, ink in (
        *((0, LINE_INK), (LINE, BRIGHT_INK), (BRIGHT, BEVEL_INK)),
        (BEVEL, ring),
    ):
        draw(pixels, start, (ink, ink, ink, 255))
    inside = np.zeros(pixels.shape[:2], np.uint8)
    draw(inside, RING, (255,))
    cv2.copyTo(cv2.merge([*fill, inside]), inside, pixels)
    pixels = cv2.resize(pixels, (columns, rows), interpolation=cv2.INTER_AREA)
    layer = _Layer(pixels, -columns / 2, -rows / 2)
    return _halve(layer)


def _letter_wide(letter: str) -> float:
    """Return how wide a letter is without its slant."""
    return max(x for x, _, _ in SHAPES[letter][0])


def _find_pose(number: int, age: float) -> _Pose:
    """Return how a letter of the word stands at this age, in pictures."""
    letter, left, turned, sooner = WORD[number]
    middle = left + _letter_wide(letter) / 2 + LEAN * WORD_HIGH / 2
    turned += at(TURNS, age + sooner)
    return _Pose(middle, WORD_MIDDLE, at(GROWS, age), turned)


@lru_cache(maxsize=2)
def _draw_word(unit: float, color: Color) -> _Layer:
    """Return the word once all of its letters are at rest."""
    size = ceil((WORD_HIGH + 24) * unit), ceil(1800 * unit)
    field = _Field(size, unit, -round((WORD_TOP - 12) * unit))
    for number, (letter, *_) in enumerate(WORD):
        pose = _find_pose(number, LETTER_TAKES)
        field.turn(_draw_letter(unit, letter, color), pose, DEEP)
    return _Layer(field.picture, 0, -field.foot)


def _lay_word(field: _Field, color: Color, now: float, sinks: float) -> None:
    """Lay TOUCHDOWN, whose letters come one by one."""
    age = now - LETTERS_START
    size = at(WORD_GROWS, now)
    if age >= LETTER_TAKES + len(WORD):
        field.grow(_draw_word(field.unit, color), size, sinks)
    elif age > -1:
        for number in range(len(WORD)):
            pose = _find_pose(number, age - number)
            pose = _Pose(pose.across * size, pose.down, pose.size * size, pose.turned)
            if pose.size > 0:
                letters = _draw_letter(field.unit, WORD[number][0], color)
                field.turn(letters, pose, DEEP)
    for when, across, down in FLASHES:
        light = 1 - abs(now - when) / FLASH_TAKES
        if light > 0:
            _flash(field, across * size, down, light)


def _flash(field: _Field, across: float, down: float, light: float) -> None:
    """Let light flash up at a place of the word."""
    unit = field.unit
    wide, high = max(FLASH_WIDE * unit, 1), max(FLASH_HIGH * unit, 1)
    x = np.arange(-ceil(2.4 * wide), ceil(2.4 * wide) + 1) / wide
    y = np.arange(-ceil(2.4 * high), ceil(2.4 * high) + 1) / high
    glow = np.exp(-(x[None] ** 2) - y[:, None] ** 2) * 215 * light
    glow = glow.astype(np.uint8)
    left, top = across * unit - len(x) // 2, down * unit - len(y) // 2
    field.lay(_Layer(cv2.merge([glow] * 4), left, top))


GRAPHIC = Graphic(paint, lasts=(ENDS - STARTS) / RATE, rise=217)
