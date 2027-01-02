"""ESPN's touchdown graphic.

The bar gets narrow and moves to one side: to the right if the visitors scored, to the
left if the home team did. Beside it lines of light run out from the edge of the
picture, and a wide box fades in between them, all white. TOUCHDOWN rises in it letter
by letter, in black, and the team's color runs through it. Then it all turns around: the
letters get white, and the box black, with the team's color at its ends. Later the
scorer's last name comes up there instead, with the first name on a small tab above. In
the end the box gets white and fades, and the bar goes back and gets wide again.

On TV the second text tells the yards and the kind of the touchdown, and the whole name
is on the tab, beside a picture of the player. None of these are known here.

Times are in pictures of the broadcast, 30 a second, since the last one with only the
bar. Places are in pixels of a 1080p broadcast, whose picture is 1920 wide: its rows
start with row 300. They are those with the visitors scoring. With the home team all is
mirrored but the letters, the logos and the corners.
"""

from collections.abc import Callable, Iterable
from copy import copy
from dataclasses import dataclass, replace
from functools import lru_cache, partial
from math import ceil, floor
from unicodedata import normalize

import cv2
import numpy as np
from PIL import Image, ImageDraw

from athc.scorebug.bars import (
    _LOGO_ITSELF,
    ALTERNATE_LOGOS,
    MODERN_LOGOS,
    Bar,
    SideLook,
    _Canvas,
    _soften,
    bar_rows,
    draw_layers,
    find_emblem,
    paint_sides,
)
from athc.scorebug.changes import Table, along, at
from athc.scorebug.colors import BLACK, pick_art, to_lab
from athc.scorebug.display import Display, Play
from athc.scorebug.logos import ALTERNATES, LOGOS
from athc.scorebug.penalty.parts import Letters, Patch, text_width, write_once
from athc.scorebug.teams import Color, find_team
from athc.scorebug.touchdown.parts import Graphic, Scene

WHITE: Color = (255, 255, 255)
RATE = 30
# How many pixels of the plate one of TV has, and the middle of TV's picture.
UNIT = 1 / 1.064
MIDDLE = 958
# The plate, and which row of TV its foot is in. That row stays where it is when all of
# it has to get smaller, as a bar larger than TV's has less room beside it.
PLATE_WIDE, PLATE_HIGH = 984, 107
BAR_FOOT = 755
# Half of TV's picture. All fits into ours as it does into that.
REACH = 958


def _by_picture(*values: float, first: float = 0) -> Table:
    """Return a table with a value for each picture of the broadcast."""
    return tuple((first + index, value) for index, value in enumerate(values))


def _part(whole: float, *values: float, first: float = 0) -> Table:
    """Return the same with each value as a part of a whole."""
    return _by_picture(*(value / whole for value in values), first=first)


# When the next text comes, when the box closes, and when the bar starts to go back.
ROLL, CLOSES, BACK = 100, 182, 190

# The narrow bar: where it starts and ends. Its two ends move there at different speed:
# how far the one beside the box is, and the other one, and how far they are back.
SMALL = (1286, 1866)
NEAR_GOES = _part(
    853,
    *(0, 16, 75, 168, 265, 350, 423, 485, 538, 584, 623, 658, 688, 714, 737, 757),
    *(775, 790, 803, 814, 824, 832, 839, 844, 848, 850, 852, 853),
)
FAR_GOES = _part(
    384,
    *(0, 13, 49, 95, 138, 174, 204, 230, 252, 271, 288, 302, 315, 326, 336, 344),
    *(352, 358, 364, 368, 373, 377, 379, 381, 382, 383, 384),
)
NEAR_BACK = _part(
    853,
    *(0, 14, 61, 130, 200, 261, 314, 370, 431, 490, 543, 589, 629, 663, 692, 718),
    *(741, 760, 777, 792, 805, 815, 824, 832, 838, 843, 846, 849, 851, 852, 853),
    first=BACK,
)
# It goes a little too far.
FAR_BACK = _part(
    384,
    *(0, 14, 61, 130, 200, 261, 312, 344, 358, 364, 367, 371, 374, 377, 380, 383, 386),
    *(388, 390, 391, 392, 393, 393, 392, 391, 390, 388, 387, 386, 385, 384),
    first=BACK,
)

# The narrow bar on the plate: how wide it is, where the middles of the logos and of the
# points are, from the end of their side, and how much smaller and lower they get.
NARROW = 545.6
LOGO_IN, LOGO_SIZE, LOGO_DOWN = 31, 0.7, 3
# How much of the plate a logo is drawn on, with so much more above and below it.
LOGO_PLATE = 320, 40
POINTS_IN, POINTS_SIZE, POINTS_DOWN = 125, 0.84, 7.5
# The box for the down and the one for the clocks, from where to where. Both lose this
# much, the second one the play clock. The clock itself is a little smaller then.
CENTER = (362, 622)
CENTER_LOSES = 41
TAB_FOOT = 43
TAB_ENDS = (392, 592)
PILL_ENDS = (440, 590)
PILL_PLAIN = 500
CLOCK_MIDDLE, CLOCK_SIZE = 303.5, 0.93
# The ends of the bar, which keep their shape.
CORNER = 30
# What lies on the bar, without its ground: left, top, right and foot. That of the
# visitors; the home team has it mirrored.
POINTS = (243, 19, 359, 75)
MARKER = (262, 0, 340, 12)
TIMEOUTS = (238, 75, 348, 93)
QUARTER = (379, 48, 435, 99)
CLOCK = (440, 48, 544, 99)
PLAY_CLOCK = (545, 48, 608, 99)
PLAY_CLOCK_MARK = (545, 48, 552, 99)
# How much of either end of the bar has the record on it.
RECORD_WIDE = 110

# How much of it is there: the timeouts, the play clock and the records go, and the
# network's own sign takes the place of the down. Later they come back.
TIMEOUTS_GO = _by_picture(1, 0.8, 0.6, 0.4, 0.2, 0, first=1)
PLAY_CLOCK_GOES = _by_picture(1, 0.7, 0.35, 0.1, 0, first=2)
RECORDS_GO = _by_picture(1, 0.85, 0.7, 0.55, 0.4, 0.28, 0.15, 0, first=10)
SIGN_COMES = _by_picture(0, 0.2, 0.4, 0.6, 0.8, 1, first=5)
OLD_POINTS_GO = _by_picture(1, 0.8, 0.6, 0.4, 0.2, 0, first=49)
NEW_POINTS_COME = _by_picture(0, 0.15, 0.3, 0.45, 0.6, 0.75, 0.9, 1, first=55)
RECORDS_COME = _by_picture(0, 0.15, 0.3, 0.5, 0.7, 0.85, 1, first=BACK + 12)
TIMEOUTS_COME = _by_picture(0, 0.2, 0.4, 0.6, 0.8, 1, first=BACK + 14)
PLAY_CLOCK_COMES = _by_picture(0, 0.1, 0.25, 0.4, 0.55, 0.7, 0.85, 1, first=BACK + 21)
SIGN_GOES = _by_picture(1, 0.8, 0.6, 0.4, 0.2, 0, first=BACK + 15)

# The box, with larger round corners on the upper right. It is as far from the bar as it
# ever is, so it moves with it.
BOX = (42, 624, 1270, 759)
RADIUS, LARGE_RADIUS = 5, 20
# What of the picture all of the box is painted in, with the tab and the letters.
AREA = (30, 560, 1290, 762)
# How far the two lines have come in from the edge of the picture.
UPPER_LINE: Table = (
    *((5, -100), (6, 63), (7, 273), (8, 447), (9, 593), (10, 709), (11, 810)),
    *((12, 901), (13, 985), (14, 1130), (15, 1300)),
)
LOWER_LINE: Table = (
    *((5, 0), (6, 195), (7, 409), (8, 582), (9, 720), (10, 839), (11, 937)),
    *((12, 1030), (13, 1090), (14, 1140), (15, 1300)),
)
LINE_WIDE = 4
BOX_COMES = _by_picture(0, 0.07, 0.25, 0.5, 0.9, 0.97, 1, first=12)
# How white it is: the rest is the ground with the team's color.
BOX_WHITE: Table = (
    *((34, 1), (35, 0.99), (36, 0.98), (38, 0.96), (40, 0.93), (42, 0.88)),
    *((44, 0.81), (46, 0.715), (48, 0.615), (50, 0.51), (52, 0.4), (54, 0.26)),
    *((55, 0.18), (56, 0.09), (57, 0)),
)
# In the end it is as white at once, and fades.
LAST_WHITE = 0.79
BOX_GOES = _by_picture(
    *(1, 1, 0.97, 0.91, 0.8, 0.64, 0.43, 0.245, 0.095, 0.02, 0), first=CLOSES
)

# The team's color in the box: how much of it there is so far from either end, in the
# middle row, and what comes on top of that toward the upper and the lower edge.
OUTER_MIDDLE: Table = (
    *((0, 0.96), (8, 0.93), (18, 0.89), (60, 0.72), (100, 0.47), (140, 0.25)),
    *((168, 0.16), (188, 0.1), (218, 0.06), (238, 0.03), (278, 0)),
)
INNER_MIDDLE: Table = (
    *((0, 0.92), (30, 0.85), (50, 0.72), (70, 0.58), (90, 0.47), (120, 0.33)),
    *((170, 0.14), (220, 0.05), (270, 0.02), (330, 0)),
)
UPPER: Table = (
    *((0, 0.07), (40, 0.05), (100, 0.44), (140, 0.31), (180, 0.3), (220, 0.22)),
    *((260, 0.18), (300, 0.12), (360, 0.08), (460, 0.03), (600, 0)),
)
UPPER_INNER: Table = (
    *((0, 0.08), (50, 0.15), (70, 0.27), (120, 0.33), (170, 0.3), (220, 0.25)),
    *((270, 0.15), (370, 0.06), (470, 0)),
)
UPPER_ROWS: Table = ((628, 1), (640, 0.75), (650, 0.4), (660, 0.15), (680, 0))
LOWER: Table = (
    *((0, 0.1), (60, 0.2), (100, 0.35), (160, 0.5), (260, 0.56), (460, 0.5)),
    *((560, 0.4), (660, 0.28), (760, 0.1), (900, 0.05), (1150, 0.06), (1228, 0.1)),
)
LOWER_ROWS: Table = (
    *((714, 0), (720, 0.05), (726, 0.18), (730, 0.34), (734, 0.55), (738, 0.82)),
    *((742, 1), (748, 1.35), (755, 1.75)),
)
# Its edges are the team's color as well, but lighter.
EDGE_WIDE, EDGE_LIGHT = 3.5, 0.3
# The team's color itself is a little lighter there than on the bar.
STRONGER, WHITER = 1.22, 0.08

# The logo at the outer end: as large as its room, black first, and then how much it has
# of its own colors.
LOGO, LOGO_ROOM = (135.5, 692), (126, 92)
LOGO_COMES: Table = (
    *((9, 0), (12, 0.06), (14, 0.13), (15, 0.2), (16, 0.33), (19, 0.38), (21, 0.42)),
    *((22, 0.5), (23, 0.63), (24, 0.8), (25, 0.95), (26, 1)),
)
LOGO_LIGHT: Table = ((25, 0), (26, 0.04), (29, 0.3), (38, 0.55), (47, 0.88), (54, 1))
# The faint one at the inner end, this much larger: dark on white and light on black.
MARK, MARK_SIZE = (1156, 692), 2.18
MARK_COMES: Table = ((14, 0), (17, 0.3), (19, 1), (21, 0.95), (24, 0.72), (30, 0.55))
MARK_DARK, MARK_LIGHT = 0.85, 0.45
# It fades toward the middle of the box.
MARK_FADES: Table = ((1010, 0.1), (1060, 0.45), (1110, 1))

# TOUCHDOWN, which has its middle here. Each letter comes after the one before it, from
# below the foot of the box: how much of it is there.
WORD = Letters(153, weight=700, width=40, size=144, open=468, gap=0.01)
WORD_MIDDLE, WORD_FOOT = 650, 755
TEXT = "TOUCHDOWN"
LETTER_AFTER = 0.5
LETTERS_RISE = _by_picture(0, 0.3, 0.45, 0.6, 0.72, 0.83, 0.9, 0.95, 0.98, 1, first=8)
WORD_COMES: Table = (
    *((13, 0), (14, 0.03), (15, 0.1), (16, 0.2), (17, 0.3), (18, 0.36), (19, 0.55)),
    *((20, 0.85), (21, 0.97), (22, 1)),
)
# How far the team's color has come through it, and then the gray, which gets white. The
# color gets lighter itself meanwhile.
COLOR_RUNS: Table = ((17, 100), (18.6, 270), (20.3, 440), (22.7, 710), (27, 1330))
GRAY_RUNS: Table = ((23, 110), (24.6, 270), (29, 710), (31, 850), (36, 950), (44, 1200))
RUNS_SOFT = 120
GRAY: Table = (
    *((24, 78), (26, 100), (28, 127), (30, 153), (32, 175), (34, 194), (36, 205)),
    *((38, 215), (40, 224), (44, 235), (48, 241), (57, 248)),
)
COLOR_WHITER: Table = ((27, 0), (30, 0.18), (34, 0.5), (38, 0.78), (42, 0.9), (50, 1))
# Its bevel: a rim that is partly gray, and behind that lighter or darker toward the
# light or away.
RIM, RIM_GRAY, RIM_SHARE = 2.5, 160, 0.4
BEVEL, BEVEL_LIGHT = 5, 80
WORD_GOES = _by_picture(1, 0.8, 0.43, 0, first=ROLL)

# The scorer's last name: how far below its place each letter still is, and how much
# later than the one before it each comes, unless there are too many of them.
NAME = Letters(79, weight=700, width=55, size=144, open=468, gap=0.02)
NAME_MIDDLE, NAME_FOOT = 651, 727
NAME_ROOM = 720
# A longer name is smaller, by as many steps of this height as it takes.
NAME_STEP = 4
# From this picture on it is drawn ahead, a letter in each.
NAME_AHEAD = 61
RISES = _by_picture(100, 75, 52, 32, 18, 9, 4, 1, 0)
RISES_AFTER, RISES_LAST = 0.5, 6
NAME_COMES = _by_picture(0, 0.2, 0.4, 0.65, 0.85, 1, first=ROLL)
# It spreads a little.
NAME_SPREADS: Table = ((5, 0.965), (12, 0.978), (20, 0.99), (30, 0.997), (40, 1))
GLOW, GLOW_LIGHT = 7, 0.42
# A letter with an accent is so much smaller, or that would reach into the edge.
WITH_ACCENT = 0.85
# The line that it stands on, and its faint mirror image below that.
FLOOR, FLOOR_FOOT = 745, 747
MIRROR, MIRROR_LIGHT = 7, 0.34
# A glint runs along that line, and draws it: where it is, from the left end of the box.
GLINT: Table = (
    *((1, 0), (2, 60), (3, 110), (4, 190), (5, 290), (6, 400), (7, 550), (8, 690)),
    *((9, 790), (10, 860), (11, 920), (12, 970), (13, 1000)),
)
GLINT_GOES: Table = ((11, 1), (15, 0))
GLINT_WIDE = 48
FLOOR_ENDS: Table = ((30, 0), (150, 0.55), (450, 0.9), (700, 0.75), (1020, 0))

# The tab with the first name: a gray strip first, then with the name, then in color.
FIRST = Letters(21.6, weight=700, width=100, gap=0.23)
TAB, TAB_DARKER = (569, 614), 0.86
# On TV the picture of the player is at its outer end: here it starts with the box.
FIRST_IN, FIRST_FOOT, FIRST_ROOM = 34, 602.5, 700
TAB_BEYOND, TAB_SOFT = 50, 34
TAB_COMES = _by_picture(0, 0.25, 0.6, 0.75, 0.9, 1, first=ROLL + 1)
TAB_GRAY = (128, 128, 130), 0.5
FIRST_COMES = _by_picture(0, 0.2, 0.6, 0.85, 1, first=ROLL + 7)
TAB_COLORS = _by_picture(0, 0.15, 0.5, 0.8, 1, first=ROLL + 9)
TAB_GOES = _by_picture(1, 0.75, 0.48, 0.2, 0, first=CLOSES + 1)
# White can be read on a color up to this lightness, of 100. The letters of TOUCHDOWN
# are larger, and can be lighter on the white box.
READABLE, VISIBLE = 55, 65

# Left, top, right and foot.
type Box = tuple[float, float, float, float]


@dataclass(frozen=True, eq=False)
class _Layer:
    """A small picture with its colors as strong as they are solid, and its place."""

    pixels: np.ndarray
    left: int
    top: int


@dataclass(frozen=True)
class _View:
    """Where the places of TV are in the picture."""

    # How many pixels one of TV has here, and where its middle and the bar's foot are.
    scale: float
    middle: float
    foot: float
    by_away: bool
    # How much smaller than on TV all is beside the bar.
    fit: float

    def column(self, x: float) -> float:
        """Return the column of a place, mirrored if the home team scored."""
        away = (x - MIDDLE) * self.scale
        return self.middle + (away if self.by_away else -away)

    def turn(self, left: float, right: float) -> tuple[float, float]:
        """Return the two ends of something in the box, from the left of its area."""
        if self.by_away:
            return left - AREA[0], right - AREA[0]
        return AREA[2] - right, AREA[2] - left


@dataclass(frozen=True, eq=False)
class _Bar:
    """What the narrow bar is put together from."""

    # The plate, with nothing where the two boxes and the timeouts are.
    plain: np.ndarray
    ground: np.ndarray
    # The same without the mark that is left of the play clock, and goes with it.
    unmarked: np.ndarray
    # The bar with the network's sign in the place of the down.
    signed: np.ndarray
    # What writes the records on a bar, and the colors of the two teams.
    writer: _Canvas
    colors: tuple[Color, Color]
    # The two logos, with the whole of what the bar cuts off, and how far above the bar
    # they start.
    logos: tuple[_Layer | None, _Layer | None]


@dataclass(frozen=True, eq=False)
class _Word:
    """TOUCHDOWN."""

    # Where its letters are, and the same without what is below the foot of the box.
    whole: np.ndarray
    shape: np.ndarray
    # The column of TV of each of its own.
    columns: np.ndarray
    # Where each letter starts and ends, and the last row.
    letters: tuple[tuple[int, int], ...]
    foot: int
    left: int
    top: int


@dataclass(frozen=True, eq=False)
class _Name:
    """The scorer, letter by letter, with the middle of each from that of the name."""

    letters: tuple[tuple[_Layer, _Layer, float], ...]
    # The tab without the name, in gray and in color, and the first name.
    gray: np.ndarray | None
    colored: np.ndarray | None
    first: _Layer | None


def paint(scene: Scene) -> np.ndarray:
    """Return the picture at this moment."""
    # A picture that is due at a time must not miss it by a rounding error.
    now = round(scene.seconds * RATE, 3)
    room = scene.room
    picture = np.zeros((room.rows, room.columns, 4), np.uint8)
    view = _find_view(scene)
    if now <= 0:
        # This is slow, and the next picture needs it already.
        _find_bar(scene)
    if not 0 < now < LASTS:
        _lay_whole(picture, scene, scene.old if now <= 0 else scene.new)
        return picture
    _prepare(scene, view, now)
    near, left, right = _find_ends(scene, view, now)
    _lay_box(picture, scene, view, near, now)
    _lay_bar(picture, scene, view, (left, right), now)
    return cv2.cvtColor(picture, cv2.COLOR_mRGBA2RGBA)


def _prepare(scene: Scene, view: _View, now: float) -> None:
    """Draw ahead of time what later pictures need, a little in each picture.

    What is missing is drawn when it is needed, as pictures can be skipped.
    """
    step, emblem = int(now), scene.emblem
    has_logo, color = emblem is not None, _find_color(scene.paint.color)
    jobs: dict[int, list[Callable[[], object]]] = {
        2: [partial(_draw_shapes, view)],
        10: [partial(_draw_word, view, has_logo)],
        11: [partial(_draw_relief, view, has_logo)],
        20: [partial(_shade, view)],
        22: [partial(_draw_dark, view, color, emblem)],
        50: [partial(_finish_word, view, has_logo)],
        60: [partial(_draw_last, view, color)],
    }
    for number in range(len(TEXT)):
        letter = partial(_draw_letter, view, has_logo, number)
        jobs.setdefault(number + 1, []).append(letter)
    if emblem is not None:
        jobs[1].append(partial(_draw_logo, view, emblem))
        jobs[3].append(partial(_draw_mark, view, emblem))
        jobs[4].append(partial(_draw_marked, view, emblem))
    for job in jobs.get(step, []):
        job()
    if NAME_AHEAD <= step < ROLL:
        ahead = _list_name(scene, view)
        if step - NAME_AHEAD < len(ahead):
            ahead[step - NAME_AHEAD]()


def _find_view(scene: Scene) -> _View:
    """Return how large all is, and where.

    A bar that is larger than TV's leaves less room beside it, so all gets smaller.
    """
    room = scene.room
    middle = room.left + scene.width / 2
    free = min(middle, room.columns - middle)
    usual = scene.scale * UNIT
    fit = min(free / (REACH * usual), 1)
    foot = room.top + bar_rows(scene.bar, scene.width)
    return _View(round(usual * fit, 6), middle, foot, scene.touchdown.by_away, fit)


def _lay_whole(picture: np.ndarray, scene: Scene, bar: np.ndarray) -> None:
    """Lay the bar where it belongs, with what is above it."""
    top = scene.room.top + bar_rows(scene.bar, scene.width) - len(bar)
    bar = bar[max(-top, 0) :]
    left, top = scene.room.left, max(top, 0)
    picture[top : top + len(bar), left : left + bar.shape[1]] = bar


def _find_ends(scene: Scene, view: _View, now: float) -> tuple[float, float, float]:
    """Return how far the end beside the box still is from its place, and both ends."""
    if now < BACK:
        near, far = at(NEAR_GOES, now), at(FAR_GOES, now)
    else:
        near, far = 1 - at(NEAR_BACK, now), 1 - at(FAR_BACK, now)
    whole = scene.room.left, scene.room.left + scene.width
    if not view.by_away:
        whole = whole[1], whole[0]
    inner, outer = (view.column(x) for x in SMALL)
    there = whole[0] + (inner - whole[0]) * near
    beyond = whole[1] + (outer - whole[1]) * far
    return there - inner, min(there, beyond), max(there, beyond)


def _put(
    picture: np.ndarray,
    pixels: np.ndarray,
    x: float,
    y: float,
    opacity: float = 1,
    size: float = 1,
    inside: tuple[int, int, int, int] | None = None,
) -> None:
    """Lay something on a picture, both with colors as strong as they are solid.

    Its upper left corner is at this place, between two pixels if need be.
    """
    high, wide = pixels.shape[:2]
    rows, columns = picture.shape[:2]
    left, top, right, foot = inside or (0, 0, columns, rows)
    left, top = max(left, floor(x), 0), max(top, floor(y), 0)
    right = min(right, ceil(x + wide * size), columns)
    foot = min(foot, ceil(y + high * size), rows)
    if opacity <= 0 or left >= right or top >= foot:
        return
    if size == 1 and x == int(x) and y == int(y):
        part = pixels[top - int(y) : foot - int(y), left - int(x) : right - int(x)]
    else:
        # Places are those of the middles of the pixels.
        off = (size - 1) / 2
        way = np.array(
            [[size, 0, x - left + off], [0, size, y - top + off]], np.float32
        )
        part = cv2.warpAffine(pixels, way, (right - left, foot - top))
    if opacity < 1:
        part = cv2.convertScaleAbs(part, alpha=opacity)
    below = picture[top:foot, left:right]
    free = cv2.bitwise_not(cv2.extractChannel(part, 3))
    below[:] = cv2.add(_times(below, free), part)


def _times(pixels: np.ndarray, share: np.ndarray) -> np.ndarray:
    """Return as much of a picture as there is of each pixel, from 0 to 255."""
    return cv2.multiply(pixels, cv2.merge([share] * 4), scale=1 / 255)


def _to_bytes(values: np.ndarray) -> np.ndarray:
    """Return colors as whole numbers."""
    # This rounds and cuts off as well, and is much faster than numpy.
    return cv2.convertScaleAbs(np.maximum(values, 0))


# The bar


def _find_bar(scene: Scene) -> _Bar:
    """Return the parts of the bar for the two teams."""
    display = replace(
        scene.display,
        touchdown=None,
        flag=False,
        penalty=None,
        down=None,
        to_go=None,
        away_has_ball=None,
        play=Play.KICKOFF,
        # These come from the finished bars.
        away_points=0,
        home_points=0,
        quarter=None,
        seconds_left=None,
        play_clock=None,
        play_clock_in_play=None,
        away_timeouts=None,
        home_timeouts=None,
        # These are not on this bar, or only with a down.
        week=None,
        shows_league=False,
        down_alone=False,
        # These are written on it while it moves.
        away_record="",
        home_record="",
    )
    return _draw_bar_parts(scene.bar, display, scene.width, scene.art)


@lru_cache(maxsize=2)
def _draw_bar_parts(bar: Bar, display: Display, width: int, art: str) -> _Bar:
    """Return the parts of the bar for the two teams."""
    away, home = (paint.color for paint in paint_sides(bar, display, art))
    nobody = replace(
        display, away_name="", home_name="", away_nickname="", home_nickname=""
    )
    looks = SideLook(color=away), SideLook(color=home)
    layers = draw_layers(bar, nobody, width, art, looks)
    rows, scale = bar_rows(bar, width), width / PLATE_WIDE
    ground = layers.ground[-rows:].copy()
    plain = ground.copy()
    first, last = _mirror(TIMEOUTS, False), _mirror(TIMEOUTS, True)
    _bridge(plain, scale, first)
    _bridge(plain, scale, last)
    _bridge(plain, scale, (CENTER[0] - 4, 0, CENTER[1] + 4, PLATE_HIGH))
    unmarked = ground.copy()
    _bridge(unmarked, scale, PLAY_CLOCK_MARK)
    return _Bar(
        plain,
        ground,
        unmarked,
        layers.whole[-rows:].copy(),
        _make_writer(bar, width),
        (away, home),
        (
            _draw_bar_logo(bar, display, width, art, False),
            _draw_bar_logo(bar, display, width, art, True),
        ),
    )


def _make_writer(bar: Bar, width: int) -> _Canvas:
    """Return what writes on a bar of this width, which it gets later."""
    # One row is enough, and quick.
    return _Canvas(bar, Image.new("RGBA", (PLATE_WIDE, 1)), width)


def _mirror(box: Box, is_home: bool) -> Box:
    """Return the place of something of the visitors, or that of the home team."""
    left, top, right, foot = box
    if not is_home:
        return box
    # The plate is mirrored around a place half a pixel left of its middle.
    return PLATE_WIDE - 1 - right, top, PLATE_WIDE - 1 - left, foot


def _cut(box: Box, scale: float) -> tuple[slice, slice]:
    """Return the rows and columns of pixels of a place on the plate."""
    left, top, right, foot = (round(each * scale) for each in box)
    return slice(top, foot), slice(left, right)


def _bridge(picture: np.ndarray, scale: float, box: Box) -> None:
    """Go over from what is left of a place to what is right of it."""
    rows, columns = _cut(box, scale)
    left, right = max(columns.start - 1, 0), min(columns.stop, picture.shape[1] - 1)
    share = np.linspace(0, 1, columns.stop - columns.start)[None, :, None]
    ends = picture[rows, left, None], picture[rows, right, None]
    picture[rows, columns] = np.rint(ends[0] * (1 - share) + ends[1] * share)


def _draw_bar_logo(
    bar: Bar, display: Display, width: int, art: str, is_home: bool
) -> _Layer | None:
    """Return a logo as the bar has it, but with all that the bar cuts off.

    A narrow bar has it smaller, and so cuts off less above and below.
    """
    name = display.home_name if is_home else display.away_name
    team = find_team(name, display.home_nickname if is_home else display.away_nickname)
    emblem = None
    if team.name:
        facing = "left" if is_home else "right"
        emblem = find_emblem(team.name, pick_art(team, art), facing)
    if emblem is None:
        return None
    side = bar.home if is_home else bar.away
    middle, size = side.helmet, (bar.emblem_width, side.helmet_height)
    if art == "modern" and emblem.startswith(MODERN_LOGOS):
        spot = LOGOS[bar.plate][team.name]
        zoom = spot.zoom
        if emblem.startswith(ALTERNATE_LOGOS):
            zoom *= ALTERNATES[team.name]
        middle = (spot.right if is_home else spot.left), spot.y
        size = bar.logo_size[0] * zoom, bar.logo_size[1] * zoom
    # Only a part of the plate, but with room above and below it. All is moved by whole
    # pixels, or the logo would jump when the finished bar takes over.
    scale, (wide, above) = width / PLATE_WIDE, LOGO_PLATE
    plate = Image.new("RGBA", (wide, PLATE_HIGH + 2 * above), (*BLACK, 255))
    columns = max(round(wide * scale), 1)
    # The shadow goes by how large the bar is.
    part = replace(bar, width=bar.width * columns / width)
    canvas = _Canvas(part, plate, columns).bare(BLACK)
    canvas.scale = scale
    left = round((middle[0] - wide / 2) * scale)
    down = round(above * scale)
    place = middle[0] - left / scale, middle[1] + down / scale
    canvas.emblem(emblem, place, size[1], width=size[0])
    box = canvas.image.getbbox() or (0, 0, 1, 1)
    pixels = np.asarray(canvas.image.crop(box).convert("RGBa"))
    pixels = cv2.copyMakeBorder(pixels, 1, 1, 1, 1, cv2.BORDER_CONSTANT)
    return _Layer(pixels, box[0] + left - 1, box[1] - down - 1)


def _lay_bar(
    picture: np.ndarray,
    scene: Scene,
    view: _View,
    ends: tuple[float, float],
    now: float,
) -> None:
    """Lay the bar between its two ends, as narrow as it is now."""
    scale, (left, right) = scene.scale, ends
    small = view.column(SMALL[0]), view.column(SMALL[1])
    least = abs(small[1] - small[0])
    gone = (scene.width - (right - left)) / (scene.width - least)
    size = 1 + (view.fit - 1) * min(max(gone, 0), 1)
    wide = (right - left) / size
    share = (PLATE_WIDE - wide / scale) / (PLATE_WIDE - NARROW)
    pixels = _build_bar(scene, round(wide), min(max(share, 0), 1), now)
    # Its ends are where they belong even if its width is rounded.
    x = (left + right - pixels.shape[1] * size) / 2
    y = view.foot - len(pixels) * size
    if size == 1:
        x, y = round(x), round(y)
    _put(picture, cv2.cvtColor(pixels, cv2.COLOR_RGBA2mRGBA), x, y, size=size)


def _build_bar(scene: Scene, wide: int, share: float, now: float) -> np.ndarray:
    """Return a bar that is this many pixels wide, and by this share a narrow one."""
    parts, scale = _find_bar(scene), scene.scale
    plain, rows = parts.plain, len(parts.plain)
    corner = round(CORNER * scale)
    between = plain[:, corner : plain.shape[1] - corner]
    between = cv2.resize(between, (wide - 2 * corner, rows))
    bar = cv2.hconcat([plain[:, :corner], between, plain[:, -corner:]])
    solid = cv2.extractChannel(bar, 3)
    old, new = scene.old[-rows:], scene.new[-rows:]
    shown = old if now < BACK else new
    width = wide / scale
    _lay_bar_logos(bar, parts, width, share, scale)
    records = at(RECORDS_GO, now) + at(RECORDS_COME, now)
    if records > 0:
        _write_records(bar, scene, parts, width, share, records)
    sign = at(SIGN_COMES, now) * at(SIGN_GOES, now)
    _lay_center(bar, parts, shown, sign, share, scale)
    points = (old, at(OLD_POINTS_GO, now)), (new, at(NEW_POINTS_COME, now))
    timeouts = at(TIMEOUTS_GO, now) + at(TIMEOUTS_COME, now)
    for is_home in (False, True):

        def column(x: float, is_home: bool = is_home) -> float:
            """Return a column of this side, so far from its end."""
            return width - 1 - x if is_home else x

        box = _mirror(POINTS, is_home)
        x = (POINTS[0] + POINTS[2]) / 2 * (1 - share) + POINTS_IN * share
        size, down = 1 + (POINTS_SIZE - 1) * share, POINTS_DOWN * share
        # The other team keeps its points.
        scored = is_home != scene.touchdown.by_away
        for source, opacity in points if scored else ((shown, 1),):
            way = column(x), down, size, opacity
            _add(bar, source, parts.ground, box, scale, way)
            way = column(x), 0, 1, opacity
            _add(bar, source, parts.ground, _mirror(MARKER, is_home), scale, way)
        x += (TIMEOUTS[0] + TIMEOUTS[2] - POINTS[0] - POINTS[2]) / 2
        way = column(x), 0, 1, timeouts
        _add(bar, shown, parts.plain, _mirror(TIMEOUTS, is_home), scale, way)
    clocks = at(PLAY_CLOCK_GOES, now) + at(PLAY_CLOCK_COMES, now)
    _lay_clocks(bar, parts, shown, clocks, share, scale)
    return cv2.merge([*cv2.split(bar)[:3], solid])


def _add(
    bar: np.ndarray,
    source: np.ndarray,
    ground: np.ndarray,
    box: Box,
    scale: float,
    way: tuple[float, float, float, float],
) -> None:
    """Lay on the bar what a finished one has in some place and its ground has not.

    The way tells where its middle column goes, how far down it goes, its size, and how
    solid it is. What is darker than its ground is darker here as well.
    """
    x, down, size, opacity = way
    if opacity <= 0:
        return
    rows, columns = _cut(box, scale)
    what = source[rows, columns, :3].astype(np.float32)
    what -= ground[rows, columns, :3]
    high, wide = what.shape[:2]
    # From where it is there, so that what has not moved is in the same pixels.
    moved = (x - (box[0] + box[2]) / 2) * scale
    left = columns.start + moved + wide * (1 - size) / 2
    top = rows.start + down * scale + high * (1 - size) / 2
    if size == 1:
        left = round(left)
        top = round(top)
    x0, x1 = max(floor(left), 0), min(ceil(left + wide * size), bar.shape[1])
    y0, y1 = max(floor(top), 0), min(ceil(top + high * size), len(bar))
    if x0 >= x1 or y0 >= y1:
        return
    off = (size - 1) / 2
    move = np.array([[size, 0, left - x0 + off], [0, size, top - y0 + off]], np.float32)
    what = cv2.warpAffine(what, move, (x1 - x0, y1 - y0))
    part = bar[y0:y1, x0:x1, :3]
    part[:] = _to_bytes(part + what * np.float32(opacity))


def _write_records(
    bar: np.ndarray,
    scene: Scene,
    parts: _Bar,
    width: float,
    share: float,
    opacity: float,
) -> None:
    """Write both records on the bar as it is now, as they are on a finished one.

    What is behind them goes by what of the logo is there.
    """
    display, scale = scene.display, scene.scale
    logos = np.zeros_like(bar)
    _lay_bar_logos(logos, parts, width, share, scale)
    itself = cv2.LUT(logos[..., 3], np.array(_LOGO_ITSELF, np.uint8))
    wide = min(ceil(RECORD_WIDE * scale), bar.shape[1])
    for side, text, color, columns in (
        (scene.bar.away, display.away_record, parts.colors[0], slice(0, wide)),
        (scene.bar.home, display.home_record, parts.colors[1], slice(-wide, None)),
    ):
        if not text:
            continue
        # It writes on a bar at its full width, of which only this end is used.
        whole = np.zeros((len(bar), scene.width, 4), np.uint8)
        whole[:, columns] = bar[:, columns]
        mask = np.zeros(whole.shape[:2], np.uint8)
        mask[:, columns] = itself[:, columns]
        writer = copy(parts.writer)
        writer.image, writer.logos = Image.fromarray(whole), Image.fromarray(mask)
        writer.draw = ImageDraw.Draw(writer.image)
        writer.record(side, text, color)
        written = np.asarray(writer.image)[:, columns]
        part = bar[:, columns]
        part[:] = cv2.addWeighted(written, opacity, part, 1 - opacity, 0)


def _lay_bar_logos(
    bar: np.ndarray, parts: _Bar, width: float, share: float, scale: float
) -> None:
    """Lay the two logos on the bar, which cuts off what is beyond its edge."""
    inside = tuple(round(each * scale) for each in (7, 6, width - 7, 98))
    size = 1 + (LOGO_SIZE - 1) * share
    for logo, is_home in zip(parts.logos, (False, True), strict=True):
        if logo is None:
            continue
        high, wide = logo.pixels.shape[:2]
        x = logo.left + wide / 2
        if is_home:
            # From the other end, which is where it is now.
            x += bar.shape[1] - parts.plain.shape[1]
            there = (width - LOGO_IN) * scale
        else:
            there = LOGO_IN * scale
        x += (there - x) * share
        y = logo.top + high / 2
        y += ((PLATE_HIGH / 2 - 2.5 + LOGO_DOWN - 1) * scale - y) * share
        left, top, right, foot = inside
        place = x - wide * size / 2, y - high * size / 2
        _put(bar, logo.pixels, *place, size=size, inside=(left, top, right, foot))


def _lay_center(
    bar: np.ndarray,
    parts: _Bar,
    shown: np.ndarray,
    sign: float,
    share: float,
    scale: float,
) -> None:
    """Lay the box for the down and the one for the clocks in the middle."""
    loses = CENTER_LOSES * share
    left, right = CENTER
    # At its full width each pixel is where the finished bar has it.
    first, last = (round(each * scale) for each in CENTER)
    wide = last - first - round(loses * scale)
    start = round(bar.shape[1] / 2 + (left + loses / 2 - PLATE_WIDE / 2) * scale)
    tab, _ = _cut((0, 0, 1, TAB_FOOT), scale)
    down = shown[tab]
    if not down.size:
        # So small a bar has no rows for it.
        return
    if sign > 0:
        down = cv2.addWeighted(parts.signed[tab], sign, down, 1 - sign, 0)
    ends = round((TAB_ENDS[0] - left) * scale)
    inner = first + ends + (last - first - wide) // 2
    place = bar[tab, start : start + wide]
    place[:, :ends] = down[:, first : first + ends]
    place[:, wide - ends :] = down[:, last - ends : last]
    place[:, ends : wide - ends] = down[:, inner : inner + wide - 2 * ends]
    pill = slice(tab.stop, len(bar))
    place, ground = bar[pill, start : start + wide], parts.ground[pill]
    ends = round((PILL_ENDS[0] - left) * scale), round((right - PILL_ENDS[1]) * scale)
    place[:] = ground[:, round(PILL_PLAIN * scale), None]
    place[:, : ends[0]] = ground[:, first : first + ends[0]]
    place[:, wide - ends[1] :] = ground[:, last - ends[1] : last]


def _lay_clocks(
    bar: np.ndarray,
    parts: _Bar,
    shown: np.ndarray,
    play_clock: float,
    share: float,
    scale: float,
) -> None:
    """Write the quarter and the clocks into their box."""
    middle = bar.shape[1] / scale / 2
    moved = middle - PLATE_WIDE / 2 + CENTER_LOSES / 2 * share
    x = (QUARTER[0] + QUARTER[2]) / 2 + moved
    _add(bar, shown, parts.ground, QUARTER, scale, (x, 0, 1, 1))
    x = (CLOCK[0] + CLOCK[2]) / 2 + middle - PLATE_WIDE / 2
    x += (CLOCK_MIDDLE + middle - NARROW / 2 - x) * share
    size = 1 + (CLOCK_SIZE - 1) * share
    _add(bar, shown, parts.ground, CLOCK, scale, (x, 0, size, 1))
    x = (PLAY_CLOCK[0] + PLAY_CLOCK[2]) / 2 + moved - CENTER_LOSES * share
    _add(bar, shown, parts.unmarked, PLAY_CLOCK, scale, (x, 0, 1, play_clock))


# The box


def _find_color(color: Color) -> Color:
    """Return a team's color as it is at the end of the box."""
    red, green, blue = (
        round(min(each * STRONGER, 255) * (1 - WHITER) + 255 * WHITER) for each in color
    )
    return red, green, blue


def _find_own(scene: Scene) -> Color:
    """Return the one of the team's two colors that the bar has, as the team has it.

    The bar has it darker. The letters and the tab do not.
    """
    own = to_lab(scene.paint.color)
    pair = scene.pair.primary, scene.pair.alternate
    return min(pair, key=lambda each: float(np.linalg.norm(to_lab(each) - own)))


def _darken(color: Color, most: float = READABLE) -> Color:
    """Return a color that is at most this light, to be told from white."""
    while to_lab(color)[0] > most:
        red, green, blue = (round(each * 0.95) for each in color)
        color = red, green, blue
    return color


def _find_size(view: _View) -> tuple[int, int]:
    """Return how many rows and columns of pixels the area of the box has."""
    left, top, right, foot = AREA
    return ceil((foot - top) * view.scale), ceil((right - left) * view.scale)


def _lay_box(
    picture: np.ndarray, scene: Scene, view: _View, near: float, now: float
) -> None:
    """Lay the box with all that is in it beside the bar."""
    # The bar goes back once it is gone.
    if now <= UPPER_LINE[0][0] or now >= BOX_GOES[-1][0]:
        return
    rows, columns = _find_size(view)
    area = np.zeros((rows, columns, 4), np.uint8)
    _lay_ground(area, scene, view, now)
    if now < LOWER_LINE[-1][0]:
        _draw_lines(area, view, near, now)
    # The name is not needed before, whether it is known or not.
    name = _find_name(scene, view) if now > ROLL else None
    opacity = at(WORD_GOES, now) if name else 1
    if now < CLOSES + 1:
        if name:
            _lay_floor(area, view, now)
        left = _wipe(view, columns, now)
        _lay_word(area, scene, view, opacity, left, now)
        if name:
            _lay_name(area, view, name, left, now)
    if name:
        _lay_tab(area, name, now)
    _lay_logo(area, scene, view, now)
    left = view.column(AREA[0] if view.by_away else AREA[2]) + near
    top = view.foot + (AREA[1] - BAR_FOOT) * view.scale
    # Nothing is there yet.
    x, y = round(left), round(top)
    first, above = max(-x, 0), max(-y, 0)
    there = picture[y + above : y + rows, x + first : x + columns]
    there[:] = area[above:, first:][: there.shape[0], : there.shape[1]]


def _lay_ground(area: np.ndarray, scene: Scene, view: _View, now: float) -> None:
    """Lay the ground of the box."""
    solid = at(BOX_COMES, now) * at(BOX_GOES, now)
    if solid <= 0:
        return
    white, color = at(BOX_WHITE, now), _find_color(scene.paint.color)
    if now >= CLOSES + 1:
        ground = _draw_last(view, color)
    elif white <= 0:
        ground = _draw_dark(view, color, scene.emblem)
    else:
        if scene.emblem is None:
            ground = np.full_like(area, 255)
        else:
            # The faint logo comes on white.
            mark, ground = at(MARK_COMES, now), _draw_marked(view, scene.emblem)
            ground = cv2.convertScaleAbs(ground, alpha=mark, beta=255 * (1 - mark))
        if white < 1:
            dark = _draw_dark(view, color, scene.emblem)
            ground = cv2.addWeighted(ground, white, dark, 1 - white, 0)
    shape, _ = _draw_shapes(view)
    if solid < 1:
        shape = cv2.convertScaleAbs(shape, alpha=solid)
    area[:] = _times(ground, shape)


def _draw_lines(area: np.ndarray, view: _View, near: float, now: float) -> None:
    """Draw the two lines of light that run in from the edge of the picture."""
    moved = near / view.scale * (1 if view.by_away else -1)
    for table, top in ((UPPER_LINE, BOX[1] + 1), (LOWER_LINE, BOX[3] - LINE_WIDE - 1)):
        end = min(at(table, now) - moved, BOX[2])
        if end <= BOX[0]:
            continue
        left, right = (
            max(round(each * view.scale), 0) for each in view.turn(BOX[0], end)
        )
        y0 = round((top - AREA[1]) * view.scale)
        y1 = max(round((top + LINE_WIDE - AREA[1]) * view.scale), y0 + 1)
        area[y0:y1, left:right] = 250


def _lay_logo(area: np.ndarray, scene: Scene, view: _View, now: float) -> None:
    """Lay the logo at the outer end, which is black before it has its colors."""
    solid = at(LOGO_COMES, now) * at(BOX_GOES, now)
    if scene.emblem is None or solid <= 0:
        return
    logo = _draw_logo(view, scene.emblem)
    light, pixels = at(LOGO_LIGHT, now), logo.pixels
    if light < 1:
        pixels = cv2.multiply(pixels, (light, light, light, 1.0))
    _put(area, pixels, logo.left, logo.top, solid)


def _wipe(view: _View, columns: int, now: float) -> np.ndarray | None:
    """Return how much of each column is left of the text when that goes at once."""
    if now <= CLOSES - 1:
        return None
    left, right = (each * view.scale for each in view.turn(400, 900))
    x = np.arange(columns) + 0.5
    part = (x - left) / (right - left)
    part = part if view.by_away else 1 - part
    gone = (now - CLOSES + 1) * 0.25 + max(now - CLOSES, 0) * 1.2
    return ((part - gone) / 0.07 + 0.5).clip(0, 1) * 225


def _lay_word(
    area: np.ndarray,
    scene: Scene,
    view: _View,
    opacity: float,
    left: np.ndarray | None,
    now: float,
) -> None:
    """Write TOUCHDOWN."""
    opacity *= at(WORD_COMES, now)
    if opacity <= 0:
        return
    has_logo = scene.emblem is not None
    word = _draw_word(view, has_logo)
    if now >= GRAY[-1][0]:
        pixels = _finish_word(view, has_logo)
    else:
        color, relief = _darken(_find_own(scene), VISIBLE), _draw_relief(view, has_logo)
        pixels = _color_word(word, relief, color, now)
    if left is not None:
        there = left[word.left : word.left + pixels.shape[1]]
        pixels = _times(pixels, _to_bytes(np.tile(there, (len(pixels), 1))))
    _put(area, pixels, word.left, word.top, opacity)


def _color_word(
    word: _Word, relief: tuple[np.ndarray, np.ndarray], color: Color, now: float
) -> np.ndarray:
    """Return it with the colors that run through it, as far as its letters are up."""
    x = word.columns
    team = ((at(COLOR_RUNS, now) - x) / RUNS_SOFT + 0.5).clip(0, 1)[:, None]
    gray = ((at(GRAY_RUNS, now) - x) / RUNS_SOFT + 0.5).clip(0, 1)[:, None]
    gray = np.maximum(gray, min(max((now - 44) / 6, 0), 1))
    whiter = at(COLOR_WHITER, now)
    ink = np.array(color) * (1 - whiter) + 235 * whiter
    colors = ink * team * (1 - gray) + at(GRAY, now) * gray
    pixels = cv2.repeat(colors.astype(np.float32)[None], len(word.shape), 1)
    pixels = cv2.add(cv2.multiply(pixels, relief[0]), relief[1])
    shape = word.shape
    if now < LETTERS_RISE[-1][0] + LETTER_AFTER * len(word.letters):
        shape = np.zeros_like(shape)
        for number, (left, right) in enumerate(word.letters):
            there = at(LETTERS_RISE, now - LETTER_AFTER * number)
            down = round(word.foot * (1 - there))
            part = word.shape[: word.foot - down, left:right]
            shape[down : word.foot, left:right] = part
    pixels = cv2.convertScaleAbs(cv2.max(pixels, 0))
    solid = cv2.cvtColor(pixels, cv2.COLOR_RGB2RGBA)
    return _times(solid, shape)


def _lay_floor(area: np.ndarray, view: _View, now: float) -> None:
    """Draw the line that the name stands on, behind the glint that runs on it."""
    left, _ = view.turn(BOX[0], BOX[2])
    x = (np.arange(area.shape[1]) + 0.5) / view.scale - left
    later = now - ROLL
    place = at(GLINT, later)
    line = along(FLOOR_ENDS, x) * ((place - x) / 20 + 0.5).clip(0, 1)
    glint = np.exp(-(((x - place) / GLINT_WIDE) ** 2)) * at(GLINT_GOES, later)
    y0, y1 = (round((y - AREA[1]) * view.scale) for y in (FLOOR, FLOOR_FOOT))
    _shine(area, y0, max(y1, y0 + 1), np.maximum(line, glint))
    # The glint is thicker than the line in its middle.
    over = max(round(1.5 * view.scale), 1)
    _shine(area, y0 - over, y0, glint**3)
    _shine(area, max(y1, y0 + 1), max(y1, y0 + 1) + over, glint**3)


def _shine(area: np.ndarray, top: int, foot: int, light: np.ndarray) -> None:
    """Make some rows lighter, each column by its own share."""
    part = area[top:foot].astype(np.float32)
    part += (part[..., 3:] - part) * light[None, :, None].astype(np.float32)
    area[top:foot] = _to_bytes(part)


def _lay_name(
    area: np.ndarray, view: _View, name: _Name, left: np.ndarray | None, now: float
) -> None:
    """Write the last name, whose letters come up one after the other."""
    later, scale = now - ROLL, view.scale
    opacity, spread = at(NAME_COMES, now), at(NAME_SPREADS, later)
    low, high = view.turn(NAME_MIDDLE, NAME_MIDDLE)
    middle = (low + high) / 2 * scale
    after = min(RISES_AFTER, RISES_LAST / max(len(name.letters), 1))
    clip = round((FLOOR - AREA[1]) * scale)
    start = round((BOX[1] + EDGE_WIDE - AREA[1]) * scale)
    end = round((BOX[3] - EDGE_WIDE - AREA[1]) * scale)
    for number, (letter, mirrored, x) in enumerate(name.letters):
        down = at(RISES, later - after * number) * scale
        if down >= RISES[0][1] * scale:
            continue
        lit = opacity
        place = middle + x * spread + letter.left
        if left is not None:
            lit *= left[min(max(round(middle + x), 0), len(left) - 1)] / 255
        inside = 0, start, area.shape[1], end if down > scale else clip
        _put(area, letter.pixels, place, letter.top + down, lit, inside=inside)
        floor_foot = round((FLOOR_FOOT - AREA[1]) * scale)
        inside = 0, floor_foot, area.shape[1], end
        mirror = lit * max(1 - down / (12 * scale), 0) * MIRROR_LIGHT
        _put(area, mirrored.pixels, place, mirrored.top, mirror, inside=inside)


def _lay_tab(area: np.ndarray, name: _Name, now: float) -> None:
    """Lay the tab with the first name on top of the box."""
    solid = at(TAB_COMES, now) * at(TAB_GOES, now)
    if name.gray is None or name.colored is None or name.first is None or solid <= 0:
        return
    color = at(TAB_COLORS, now)
    tab = name.gray if color <= 0 else name.colored
    if 0 < color < 1:
        tab = cv2.addWeighted(name.colored, color, name.gray, 1 - color, 0)
    _put(area, tab, 0, 0, solid)
    first = name.first
    solid = at(FIRST_COMES, now) * at(TAB_GOES, now)
    _put(area, first.pixels, first.left, first.top, solid)


@lru_cache(maxsize=2)
def _draw_shapes(view: _View) -> tuple[np.ndarray, np.ndarray]:
    """Return where the box is, and how much of each pixel is its edge, from 0 to 1."""
    shape = _draw_shape(view, 0)
    edge = shape - np.minimum(_draw_shape(view, EDGE_WIDE), shape)
    return shape, edge.astype(np.float32) / 255


@lru_cache(maxsize=2)
def _draw_dark(view: _View, color: Color, emblem: str | None) -> np.ndarray:
    """Return the box in a team's color, with its faint logo. It is solid everywhere."""
    dark = _tint(view, color)
    if emblem is not None:
        left, light, _ = _draw_mark(view, emblem)
        part = dark[:, left : left + light.shape[1]]
        part += (225 - part) * light[..., None] * MARK_LIGHT
    red, green, blue = (each + (255 - each) * EDGE_LIGHT for each in color)
    return _finish_box(view, dark, (red, green, blue))


@lru_cache(maxsize=2)
def _draw_marked(view: _View, emblem: str) -> np.ndarray:
    """Return the white box with the faint logo."""
    left, _, black = _draw_mark(view, emblem)
    marked = np.full((*_find_size(view), 4), 255, np.uint8)
    shades = _to_bytes(255 * (1 - black * MARK_DARK))
    marked[:, left : left + black.shape[1], :3] = shades[..., None]
    return marked


@lru_cache(maxsize=2)
def _draw_last(view: _View, color: Color) -> np.ndarray:
    """Return the box as it is when it closes."""
    last = np.minimum(_tint(view, color), 255) * np.float32(1 - LAST_WHITE)
    last += np.float32(255 * LAST_WHITE)
    return _finish_box(view, last, WHITE)


def _tint(view: _View, color: Color) -> np.ndarray:
    """Return the ground of the box in a team's color."""
    shade = _shade(view)
    return cv2.merge([shade * np.float32(each) for each in color])


def _finish_box(
    view: _View, colors: np.ndarray, lighter: tuple[float, float, float]
) -> np.ndarray:
    """Return the box with its edge, which is lighter, as a solid picture."""
    _, edge = _draw_shapes(view)
    there = edge > 0
    inside = colors[there]
    inside += (np.array(lighter, np.float32) - inside) * edge[there][:, None]
    colors[there] = inside
    return cv2.cvtColor(_to_bytes(colors), cv2.COLOR_RGB2RGBA)


def _draw_shape(view: _View, by: float) -> np.ndarray:
    """Return where the box is, this much smaller on each side."""
    finer, scale = 4, view.scale
    rows, columns = _find_size(view)
    left, right = view.turn(BOX[0], BOX[2])
    x0, x1 = (left + by) * scale * finer, (right - by) * scale * finer
    y0, y1 = ((BOX[1] - AREA[1] + by), (BOX[3] - AREA[1] - by))
    y0, y1 = y0 * scale * finer, y1 * scale * finer
    shape = np.zeros((rows * finer, columns * finer), np.uint8)
    corners = (
        (x0, y0, 1, 1, RADIUS),
        (x1, y0, -1, 1, LARGE_RADIUS),
        (x1, y1, -1, -1, RADIUS),
        (x0, y1, 1, -1, RADIUS),
    )
    outline = []
    for number, (x, y, right, down, radius) in enumerate(corners):
        radius = max(radius - by, 1) * scale * finer
        angles = np.radians(np.linspace(180, 270, 9) + 90 * number)
        outline += [
            (
                x + right * radius + radius * np.cos(angle),
                y + down * radius + radius * np.sin(angle),
            )
            for angle in angles
        ]
    cv2.fillPoly(shape, [np.round(np.array(outline)).astype(np.int32)], 255)
    return cv2.resize(shape, (columns, rows), interpolation=cv2.INTER_AREA)


def _find_places(view: _View) -> tuple[np.ndarray, np.ndarray]:
    """Return the column and the row of TV of each pixel, as if the visitors scored."""
    rows, columns = _find_size(view)
    x = (np.arange(columns) + 0.5) / view.scale
    x = AREA[0] + x if view.by_away else AREA[2] - x
    return x, AREA[1] + (np.arange(rows) + 0.5) / view.scale


@lru_cache(maxsize=1)
def _shade(view: _View) -> np.ndarray:
    """Return how much of the team's color each pixel of the box has."""
    x, y = _find_places(view)
    outer, inner = x - BOX[0], BOX[2] - x
    middle = along(OUTER_MIDDLE, outer) + along(INNER_MIDDLE, inner)
    upper = along(UPPER, outer) + along(UPPER_INNER, inner)
    shares = middle[None] + upper[None] * along(UPPER_ROWS, y)[:, None]
    shares = shares + along(LOWER, outer)[None] * along(LOWER_ROWS, y)[:, None]
    return np.minimum(shares, 1.08).astype(np.float32)


def _fit_logo(name: str, wide: float, high: float) -> np.ndarray:
    """Return a logo as large as its room in pixels, as strong as it is solid."""
    logo = _soften(name)
    box = logo.getbbox()
    logo = logo.crop(box) if box else logo
    part = min(wide / logo.width, high / logo.height)
    size = max(round(logo.width * part), 1), max(round(logo.height * part), 1)
    return np.asarray(logo.convert("RGBa").resize(size, Image.Resampling.BICUBIC))


def _find_middle(view: _View, place: tuple[float, float]) -> tuple[float, float]:
    """Return where a place is in the area of the box, in pixels."""
    left, right = view.turn(place[0], place[0])
    return (left + right) / 2 * view.scale, (place[1] - AREA[1]) * view.scale


@lru_cache(maxsize=2)
def _draw_logo(view: _View, name: str) -> _Layer:
    """Return the logo at the outer end."""
    wide, high = (each * view.scale for each in LOGO_ROOM)
    pixels = _fit_logo(name, wide, high)
    x, y = _find_middle(view, LOGO)
    left, top = x - pixels.shape[1] / 2, y - pixels.shape[0] / 2
    return _Layer(pixels, round(left), round(top))


@lru_cache(maxsize=1)
def _draw_mark(view: _View, name: str) -> tuple[int, np.ndarray, np.ndarray]:
    """Return where the faint logo makes the dark box lighter, and the white one darker.

    Its light parts do the one, and its dark parts the other. Only the columns that it
    has are there, and the first of them comes before.
    """
    wide, high = (each * view.scale * MARK_SIZE for each in LOGO_ROOM)
    logo = _fit_logo(name, wide, high)
    x, y = _find_middle(view, MARK)
    rows, columns = _find_size(view)
    start = round(x - logo.shape[1] / 2)
    left, right = max(start, 0), min(start + logo.shape[1], columns)
    area = np.zeros((rows, max(right - left, 1), 4), np.uint8)
    _put(area, logo, start - left, round(y - logo.shape[0] / 2))
    solid = area[..., 3].astype(np.float32) / 255
    shades = area[..., :3] @ np.array([0.3, 0.59, 0.11], np.float32)
    shades = shades / np.maximum(solid, 0.05)
    inside = shades[solid > 0.9]
    if not len(inside):
        return left, solid, solid
    least, most = np.percentile(inside, (8, 92))
    # A logo in one color is all light.
    least = min(least, most - 60)
    light = ((shades - least) / (most - least) * 3 - 0.6).clip(0, 1)
    fades = along(MARK_FADES, _find_places(view)[0]).astype(np.float32)
    fades = fades[left : left + area.shape[1]]
    # One that is all light would not be there on white.
    least = 0 if (light[solid > 0.9] < 0.5).any() else 0.3
    black = np.maximum(1 - light, least) * solid
    return left, light * solid * fades, black * fades


@lru_cache(maxsize=len(TEXT))
def _draw_letter(view: _View, has_logo: bool, number: int) -> _Layer:
    """Return where one letter of TOUCHDOWN is, as each takes long to draw.

    Without a logo beside it, the word is in the middle of the box.
    """
    middle = WORD_MIDDLE if has_logo else (BOX[0] + BOX[2]) / 2
    x, foot = _find_middle(view, (middle, WORD_FOOT))
    start = x / view.scale - text_width(TEXT, WORD) / 2
    letter, place = list(_place_letters(TEXT, WORD))[number]
    spot = start + place, foot / view.scale
    patch = write_once(view.scale, letter, WORD, spot, WHITE, before=0)
    return _Layer(_to_bytes(patch.pixels[..., 3]), patch.left, patch.top)


@lru_cache(maxsize=2)
def _draw_word(view: _View, has_logo: bool) -> _Word:
    """Return TOUCHDOWN."""
    drawn = [_draw_letter(view, has_logo, number) for number in range(len(TEXT))]
    whole, left, top = _join(drawn)
    letters = []
    for each in drawn:
        columns = np.flatnonzero(each.pixels.max(axis=0) > 0)
        first = each.left - left + int(columns[0])
        letters.append((first, first + int(columns[-1] - columns[0]) + 1))
    row = (np.arange(whole.shape[1]) + left + 0.5) / view.scale
    # The colors run from left to right, whoever scored.
    row += BOX[0] - view.turn(BOX[0], BOX[2])[0]
    _, foot = _find_middle(view, (WORD_MIDDLE, WORD_FOOT))
    last, shape = round(foot) - top, whole.copy()
    shape[last:] = 0
    return _Word(whole, shape, row, tuple(letters), last, left, top)


@lru_cache(maxsize=2)
def _draw_relief(view: _View, has_logo: bool) -> tuple[np.ndarray, np.ndarray]:
    """Return how much of its color each pixel of TOUCHDOWN has, and how much lighter
    it is then."""
    color, relief = _find_relief(_draw_word(view, has_logo).whole, view.scale)
    return cv2.merge([color] * 3), cv2.merge([relief] * 3)


@lru_cache(maxsize=2)
def _finish_word(view: _View, has_logo: bool) -> np.ndarray:
    """Return TOUCHDOWN as it is once it is white."""
    color, relief = _draw_relief(view, has_logo)
    done = _to_bytes(relief + color * np.float32(GRAY[-1][1]))
    shape = _draw_word(view, has_logo).shape
    return _times(cv2.cvtColor(done, cv2.COLOR_RGB2RGBA), shape)


def _place_letters(text: str, letters: Letters) -> Iterable[tuple[str, float]]:
    """Return each letter of a text and where it starts."""
    gap = letters.gap * letters.height
    for number, letter in enumerate(text):
        before = text_width(text[:number], letters) + gap if number else 0
        yield letter, before


def _join(letters: list[_Layer]) -> tuple[np.ndarray, int, int]:
    """Return where any of these letters is, and where that picture starts."""
    left, top = min(each.left for each in letters), min(each.top for each in letters)
    right = max(each.left + each.pixels.shape[1] for each in letters)
    foot = max(each.top + each.pixels.shape[0] for each in letters)
    shape = np.zeros((foot - top, right - left), np.uint8)
    for each in letters:
        high, wide = each.pixels.shape[:2]
        y, x = each.top - top, each.left - left
        part = shape[y : y + high, x : x + wide]
        np.maximum(part, each.pixels, out=part)
    return shape, left, top


def _find_relief(shape: np.ndarray, scale: float) -> tuple[np.ndarray, np.ndarray]:
    """Return how much of its color each pixel of raised letters keeps, and how much
    lighter or darker it is then."""

    def shrink(by: float) -> np.ndarray:
        """Return the letters thinner by so much all around."""
        size = 2 * max(round(by * scale), 1) + 1
        brush = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
        return cv2.erode(shape, brush).astype(np.float32) / 255

    solid, face = shape.astype(np.float32) / 255, shrink(RIM)
    soft = cv2.GaussianBlur(shrink(BEVEL), (0, 0), max(1.6 * scale, 0.3))
    down = cv2.Sobel(soft, cv2.CV_32F, 0, 1, ksize=3)
    right = cv2.Sobel(soft, cv2.CV_32F, 1, 0, ksize=3)
    # The light is on the upper left.
    slope = (down * 0.8 + right * 0.6) * scale / 2
    rim = (solid - face).clip(0, 1) * RIM_SHARE
    return 1 - rim, rim * RIM_GRAY + slope.clip(-0.4, 0.7) * face * BEVEL_LIGHT


def _find_names(scene: Scene) -> tuple[str, str]:
    """Return the scorer's first and last name as they are written, empty if not known.

    One name alone is the last one.
    """
    scorer = scene.touchdown
    first, last = (
        " ".join(each.upper().split()) for each in (scorer.first_name, scorer.last_name)
    )
    return (first, last) if last else ("", first)


def _find_tab_color(scene: Scene) -> Color:
    """Return the color of the tab."""
    red, green, blue = (round(each * TAB_DARKER) for each in _find_own(scene))
    return _darken((red, green, blue))


def _list_name(scene: Scene, view: _View) -> list[Callable[[], object]]:
    """Return what draws the parts of the scorer's name."""
    first, last = _find_names(scene)
    if not last:
        return []
    letters, foot = _fit_name(last)
    jobs: list[Callable[[], object]] = [
        partial(_draw_name_letter, view.scale, letter, letters, foot)
        for letter in dict.fromkeys(last.replace(" ", ""))
    ]
    if first:
        jobs.append(partial(_draw_tab, view, first, _find_tab_color(scene)))
    return jobs


def _find_name(scene: Scene, view: _View) -> _Name | None:
    """Return the scorer's name, None if it is not known."""
    first, last = _find_names(scene)
    if not last:
        return None
    return _draw_name(view, first, last, _find_tab_color(scene))


def _fit_name(last: str) -> tuple[Letters, float]:
    """Return what a last name is written in so that it fits, and where its foot is."""
    letters = NAME
    if normalize("NFD", last) != last:
        letters = replace(letters, height=NAME.height * WITH_ACCENT)
    wide = text_width(last, letters)
    if wide > NAME_ROOM:
        # Each height has a font of its own, which stays in memory, so there are few.
        high = floor(letters.height * NAME_ROOM / wide / NAME_STEP) * NAME_STEP
        letters = replace(letters, height=max(high, NAME_STEP))
    # A smaller one is in the same middle height.
    return letters, NAME_FOOT - AREA[1] - (NAME.height - letters.height) / 2


@lru_cache(maxsize=2)
def _draw_name(view: _View, first: str, last: str, color: Color) -> _Name:
    """Return the scorer's name, and the tab in a team's color."""
    letters, foot = _fit_name(last)
    wide, placed = text_width(last, letters), []
    for letter, start in _place_letters(last, letters):
        if letter != " ":
            drawn = _draw_name_letter(view.scale, letter, letters, foot)
            placed.append((*drawn, (start - wide / 2) * view.scale))
    if not first:
        return _Name(tuple(placed), None, None, None)
    return _Name(tuple(placed), *_draw_tab(view, first, color))


@lru_cache(maxsize=24)
def _draw_name_letter(
    scale: float, letter: str, letters: Letters, foot: float
) -> tuple[_Layer, _Layer]:
    """Return a letter of a last name, and its mirror image."""
    patch = write_once(scale, letter, letters, (0, foot), WHITE, before=0)
    return _light(patch, scale, foot)


def _light(patch: Patch, scale: float, foot: float) -> tuple[_Layer, _Layer]:
    """Return a letter with its glow, and its mirror image on the floor below it."""
    around = ceil(2 * GLOW * scale)
    shape = _to_bytes(patch.pixels[..., 3])
    shape = np.pad(shape, around)
    glow = cv2.GaussianBlur(shape, (0, 0), max(GLOW * scale, 0.3))
    lit = cv2.max(shape, cv2.convertScaleAbs(glow, alpha=GLOW_LIGHT))
    top = patch.top - around
    # What is above the foot of the letter comes below the line.
    strip = max(ceil(MIRROR * scale), 1)
    last = round(foot * scale) - top
    mirrored = shape[last - strip - 1 : last - 1][::-1]
    below = round((FLOOR_FOOT - AREA[1]) * scale)
    return (
        _Layer(cv2.merge([lit] * 4), patch.left - around, top),
        _Layer(cv2.merge([mirrored] * 4), patch.left - around, below),
    )


@lru_cache(maxsize=1)
def _draw_tab(
    view: _View, first: str, color: Color
) -> tuple[np.ndarray, np.ndarray, _Layer]:
    """Return the tab in gray and in color, and the name on it."""
    scale, room = view.scale, FIRST_ROOM
    wide = min(text_width(first, FIRST), room)
    x, before = BOX[0] + FIRST_IN - AREA[0], 0
    if not view.by_away:
        x, before = AREA[2] - AREA[0] - x, 1
    spot = x, FIRST_FOOT - AREA[1]
    patch = write_once(scale, first, FIRST, spot, WHITE, before=before, room=room)
    place, y = _find_places(view)
    # Nothing of it is further down.
    place, y = place - BOX[0], y[: ceil((TAB[1] + 1 - AREA[1]) * scale)]
    end = FIRST_IN + wide + TAB_BEYOND
    across = (place * scale + 0.5).clip(0, 1) * ((end - place) / TAB_SOFT).clip(0, 1)

    def rows(top: float, foot: float) -> np.ndarray:
        """Return how much of each row is between two of TV's."""
        inside = np.minimum(y - top, foot - y) * scale + 0.5
        return inside.clip(0, 1)

    line = rows(TAB[0], TAB[0] + 2.5)[:, None, None]
    down = rows(*TAB)
    layers = []
    for (ink, solid), light in ((TAB_GRAY, 0.5), ((color, 1), 0.65)):
        colors = np.array(ink, np.float32) * (1 - line * light) + 255 * line * light
        opacity = np.maximum(down * solid, line[:, 0, 0] * light)[:, None] * across
        colors = np.broadcast_to(colors, (*opacity.shape, 3)) * opacity[..., None]
        layers.append(_to_bytes(np.dstack([colors, opacity * 255]).astype(np.float32)))
    return layers[0], layers[1], _Layer(_to_bytes(patch.strong), patch.left, patch.top)


LASTS = BACK + 31
GRAPHIC = Graphic(paint, lasts=LASTS / RATE, rise=70, sink=5, has_points=True)
