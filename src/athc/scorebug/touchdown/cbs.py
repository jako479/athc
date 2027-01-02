"""CBS's touchdown graphic.

The logos leave the bar, a light edge runs around it, and it closes toward its middle,
where the team's logo comes up large. Behind it TOUCHDOWN grows in letters like neon
tubes, in glass of the team's color. They light up in white from the middle outward and
go dark again, and a plate with the scorer's name opens in front of them. All of it goes
from both ends inward, and the new bar opens from its own middle.

Two kinds of places are used here. What belongs to the bar is in pixels of its plate.
All else is in pixels of TV's picture of 1920 x 1080, counted from the middle of its
foot: there TV's bar is smaller than ours, but the graphic fills the picture as on TV.
Times are in pictures of the broadcast, 30 a second, since the last one with the whole
bar. All was measured on touchdowns of the Bengals and of the Titans.
"""

from dataclasses import dataclass
from functools import lru_cache
from math import ceil, floor

import cv2
import numpy as np
from PIL import Image

from athc.scorebug.bars import Bar, _soften, bar_rows, draw_layers
from athc.scorebug.changes import Table, along, at
from athc.scorebug.colors import to_lab
from athc.scorebug.display import Display
from athc.scorebug.penalty.parts import Letters, Patch, text_width, write_once
from athc.scorebug.teams import Color
from athc.scorebug.touchdown.parts import Graphic, Scene

RATE = 30
LASTS = 181
WHITE: Color = (255, 255, 255)
# How large a pixel of TV is on the plate: as the game's picture, of 1414 pixels of the
# plate, is to one of 1920.
UNIT = 1414 / 1920
# How far the graphic reaches up from the foot of TV's picture, and how far that is
# below the bar on the plate.
HIGH, SINK = 358, 4


def _by_picture(first: float, *values: float) -> Table:
    """Return a table with a value for each picture of the broadcast."""
    return tuple((first + index, value) for index, value in enumerate(values))


# --- The bar, in pixels of its plate ---
MIDDLE, BAR_HIGH = 407, 116
# Where the down and the clock are.
MIDDLE_BOX = (262, 552)
# The box of the logo of the visitors, of which that of the home team is the mirror
# image, and what of it has the record, which stays.
LOGO_BOX = (4, 0, 140, 116)
RECORD_BOX = (4, 88, 62, 116)
# Its logos are wiped out toward its ends, and move that way themselves. This is how
# far from the end the wipe is.
LOGOS_WIPED = _by_picture(0, 150, 122, 72, 45, 5, -30)
LOGOS_MOVE = _by_picture(0, 0, 7, 19, 23, 30)
# How strong the light edge is, and how far the ends of the bar are from its middle.
EDGE_COMES: Table = ((0, 0), (4, 1))
CLOSES: Table = (
    *((4, 407), (6, 397), (8, 388), (9, 382), (10, 375), (11, 367), (12, 357)),
    *((13, 346), (14, 330), (15, 252), (16, 120), (17, 0)),
)
# Inside it gets empty from its ends: how far from the middle that is, and how solid
# the texts in the middle are.
EMPTIES: Table = (
    *((8, 430), (9, 385), (10, 365), (11, 345), (12, 292), (13, 225), (14, 180)),
    *((15, 120), (16, 0)),
)
MIDDLE_GOES: Table = ((11, 1), (12, 0.75), (13, 0.25), (14, 0))
# Every end like an arrow is so much longer in its middle row.
POINT = 27
EMPTY: Color = (11, 11, 13)
# The new bar opens: the tips of its black ground, and how far behind them its texts
# begin. It is only black at first.
OPENS: Table = (
    *((153, 0), (154, 6), (155, 8), (156, 16), (157, 52), (158, 107), (159, 136)),
    *((160, 163), (161, 200), (162, 230), (163, 262), (164, 282), (165, 305)),
    *((166, 318), (167, 337), (168, 356), (169, 374), (170, 381), (171, 391)),
    *((172, 400), (173, 405), (175, 409), (181, 409)),
)
TEXTS_BEHIND: Table = ((160, 18), (165, 16), (168, 6), (171, 0))
TEXTS_COME = 159.5
# Its ends are straight again.
OPENS_POINT: Table = ((172, POINT), (174, 20), (180, 0))
# Its logos come out of its ends and move back a little. This is how far out they are.
NEW_LOGOS_COME: Table = ((165, 0), (166, 0.5), (167, 1))
NEW_LOGOS_MOVE: Table = ((165, 20), (167, 14), (169, 8), (172, 3), (175, 0))
# Thin arrows run ahead of it: how far, and how solid.
RUNNERS: tuple[float, ...] = (9, 20, 32)
RUNNERS_SHOW: Table = ((156, 0), (157, 0.9), (168, 0.9), (174, 0))

# --- The ground of the graphic, in pixels of TV from here on ---
# A little color at the foot of the picture, and a line of light that comes from both
# ends: how much of each half it has.
GROUND_COMES: Table = ((8, 0), (18, 1), (136, 1), (140, 0))
GROUND_HIGH, GROUND_SOLID = 130, 0.5
LINE_COMES: Table = ((4, 0), (13, 1))
# Two large arrows on each side: how far their tips are from the middle, how thick they
# are, and how solid.
ARROWS: Table = (
    *((8, 230), (10, 320), (12, 380), (13, 430), (14, 530), (15, 610), (17, 690)),
    *((20, 745), (30, 790), (36, 805)),
)
ARROWS_APART = 158
ARROWS_THICK: Table = ((9, 3), (12, 7), (17, 30))
ARROWS_SHOW: Table = ((8, 0), (10, 0.8), (136, 0.8), (140, 0))
ARROW_TIP, ARROW_REACHES, ARROW_LEAN = -112, 150, 0.72

# --- The logo ---
LOGO_PLACE, LOGO_ROOM = -134, (530, 440)
LOGO_COMES: Table = (
    *((10.5, 0), (11, 0.15), (12, 0.75), (13, 1), (30, 1), (31, 0.7), (32, 0.6)),
    *((34, 0.4), (36, 0.22), (38, 0.08), (39, 0)),
)
LOGO_GROWS: Table = (
    *((11, 0.5), (12, 0.64), (13, 0.72), (14, 0.77), (15, 0.81), (16, 0.85)),
    *((17, 0.9), (18, 0.94), (19, 0.96), (22, 0.985), (26, 1)),
)
# Its outline stays behind the letters, until it is undrawn.
RING_COMES: Table = ((30, 0), (37, 0.85))
RING_LEFT: Table = ((57, 1), (71, 0))

# --- The word ---
# Each letter: the left and the right end of its front, from the middle of the word.
WORD: tuple[tuple[str, float, float], ...] = (
    *(("T", -819, -675), ("O", -660, -486), ("U", -465, -312), ("C", -290, -129)),
    *(("H", -108, 42), ("D", 70, 220), ("O", 242, 414), ("W", 429, 645)),
    ("N", 676, 823),
)
LETTER_HIGH, LETTER_FOOT = 196, -51
LETTERS = Letters(LETTER_HIGH, weight=930, width=112, size=60)
# How far its letters are from the middle and how large they are, as a part of what they
# are at rest: they grow, come much closer when they are lit, fall back and go.
GROWS: Table = (
    *((18, 0.74), (21, 0.755), (22, 0.79), (23, 0.82), (24, 0.845), (25, 0.872)),
    *((26, 0.9), (27, 0.916), (28, 0.93), (29, 0.945), (30, 0.958), (32, 0.978)),
    *((34, 0.992), (36, 1), (60, 1), (61, 1.015), (62, 1.04), (63, 1.066)),
    *((64, 1.085), (65, 1.102), (66, 1.114), (68, 1.122), (70, 1.125), (72, 1.122)),
    *((73, 1.118), (74, 1.11), (75, 1.1), (76, 1.084), (77, 1.064), (78, 1.035)),
    *((79, 1), (80, 0.968), (81, 0.943), (82, 0.948), (83, 0.974), (84, 0.989)),
    *((86, 1), (136, 1), (148, 0.92)),
)
# It also gets closer to the middle row of its letters.
WORD_ROW = -147
# For each pair of letters, from the outer ones inward and the H by itself: when they
# come, light up, go dark and go away.
COMES: tuple[Table, ...] = (
    ((21, 0), (22, 0.2), (23, 0.6), (25, 1)),
    ((18, 0), (19, 0.35), (20, 0.15), (21, 0.6), (22, 1)),
    ((19, 0), (20, 0.3), (21, 0.2), (22, 0.7), (23, 1)),
    ((21, 0), (24, 1)),
    ((21, 0), (24, 1)),
)
LIGHTS = (60, 58, 56, 54, 53)
DARKENS = (79, 77, 75, 73, 72)
GOES = (134.5, 136.5, 139, 141, 142.5)
GOES_TAKES = 4
# Some light up again one by one: when, and from when to when they get dark again.
AGAIN: dict[int, tuple[float, float, float]] = {
    6: (90, 99, 108),
    7: (93, 103, 111),
    3: (94, 100, 109),
    1: (97, 104, 112),
    0: (114, 121, 129),
}
# They are blocks, whose backs are this much closer to the middle.
DEEP = 0.048
# Around a letter there is this much room for its light.
AROUND = 22
# What a letter is made of, by how far inside its edge a place is: how much of it is
# tube, which is almost white, and how much is glass. The rest is its rim.
TUBE: Table = ((6, 0), (8, 1), (10.5, 1), (12, 0), (13.5, 0), (14.5, 0.55), (16, 0))
GLASS: Table = ((10.5, 0), (12, 1))
# The same with its light on: all is white, but for a thin line and the glass.
LIT_LINE: Table = ((10.5, 0), (12, 0.45), (13.5, 0.45), (14.5, 0))
LIT_GLASS: Table = ((16, 0), (19, 1))
LIT_INK: Color = (209, 209, 222)
# A gleam on the glass.
GLEAM: Table = ((18, 0), (20, 1), (23, 1), (25.5, 0))
# A letter is drawn this many times as large at first.
FINER = 2
# What a place in it looks like is known for so many steps in each pixel.
STEPS = 8
# A color lighter than this is darkened, of 100, as its light could not be seen.
LIGHTEST = 68

# --- The plate with the name ---
PLATE = (-167, -53)
PLATE_HALF = 406
PLATE_OPENS: Table = (
    *((53, 0), (54, 14), (55, 80), (56, 114), (57, 142), (58, 168), (59, 212)),
    *((60, 238), (61, 262), (62, 291), (63, 322), (64, 332), (65, 346), (66, 364)),
    *((67, 380), (68, 396), (69, 404), (70, PLATE_HALF), (129, PLATE_HALF)),
    *((130, 394), (131, 385), (132, 374), (133, 360), (134, 347), (135, 340)),
    *((136, 309), (137, 142), (138, 47), (139, 13), (140, 0)),
)
PLATE_POINT: Table = ((70, 32), (76, 0))
PLATE_RUNNERS: Table = ((54, 0), (55, 1), (72, 1), (76, 0))
FIRST_NAME = Letters(36, weight=330, width=122, size=30, gap=0.06)
LAST_NAME = Letters(36, weight=820, width=122, size=30, gap=0.06)
NAME_FOOT, NAME_GAP, NAME_ROOM = -96, 14, 720
# In which pictures things are drawn ahead of their time: the first letter with its
# light on, the outline of the logo, the plate, and then the name.
LIT_DRAWN, RING_DRAWN, PLATE_DRAWN = 19, 28, 44


@dataclass(frozen=True)
class _Layer:
    """A small picture of bytes and the place of its upper left corner, in pixels.

    Its colors are only as strong as they are solid, which is fast to lay on others.
    """

    pixels: np.ndarray
    left: float
    top: float


class _Sheet:
    """The picture that is painted, with its colors as strong as they are solid."""

    def __init__(self, scene: Scene) -> None:
        room = scene.room
        self.size = room.rows, room.columns
        self.picture = np.zeros((*self.size, 4), np.uint8)
        # Where the bar is.
        self.left, self.top = room.left, room.top
        self.high = bar_rows(scene.bar, scene.width)
        # The middle of TV's foot, and how large one of its pixels is.
        self.middle = room.left + scene.width / 2
        self.foot = min(room.top + self.high + round(SINK * scene.scale), room.rows)
        self.unit = _find_unit(scene)

    def lay(
        self, layer: _Layer, size: float = 1, place: tuple[float, float] = (0, 0)
    ) -> None:
        """Lay a picture in another size, which it gets around the middle of the foot.

        The place, in pixels, is how far it is moved after that.
        """
        if size <= 0:
            return
        x = self.middle + layer.left * size + place[0]
        y = self.foot + layer.top * size + place[1]
        self.put(layer.pixels, x, y, size)

    def put(self, pixels: np.ndarray, x: float, y: float, size: float = 1) -> None:
        """Lay a picture with its upper left corner at this pixel."""
        high, wide = pixels.shape[:2]
        if size == 1:
            x, y = round(x), round(y)
        y0, y1 = max(floor(y), 0), min(ceil(y + high * size), self.size[0])
        x0, x1 = max(floor(x), 0), min(ceil(x + wide * size), self.size[1])
        if y0 >= y1 or x0 >= x1:
            return
        if size == 1:
            top, left = y0 - int(y), x0 - int(x)
            pixels = pixels[top : top + y1 - y0, left : left + x1 - x0]
        else:
            # Places are those of the middles of the pixels.
            off = (size - 1) / 2
            way = np.array(
                [[size, 0, x - x0 + off], [0, size, y - y0 + off]], np.float32
            )
            pixels = cv2.warpAffine(pixels, way, (x1 - x0, y1 - y0))
        place = slice(y0, y1), slice(x0, x1)
        self.picture[place] = _over(self.picture[place], pixels)

    def done(self) -> np.ndarray:
        """Return the picture."""
        return cv2.cvtColor(self.picture, cv2.COLOR_mRGBA2RGBA)


def _find_unit(scene: Scene) -> float:
    """Return how large a pixel of TV is here.

    A large bar is almost as wide as the picture, so there the graphic is smaller.
    """
    middle = scene.room.left + scene.width / 2
    half = min(middle, scene.room.columns - middle)
    return min(scene.scale * UNIT, half / 960)


def _over(below: np.ndarray, pixels: np.ndarray) -> np.ndarray:
    """Return one picture on another."""
    left = cv2.bitwise_not(cv2.extractChannel(pixels, 3))
    return cv2.add(_times(below, left), pixels)


def _times(pixels: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Return as much of a picture as a mask has of each pixel, from 0 to 255."""
    return cv2.multiply(pixels, cv2.merge([mask] * 4), scale=1 / 255)


def _faint(pixels: np.ndarray, opacity: float) -> np.ndarray:
    """Return a picture or a mask that is only so solid."""
    if opacity >= 1:
        return pixels
    return cv2.convertScaleAbs(pixels, alpha=max(opacity, 0))


def _tint(mask: np.ndarray, color: Color) -> np.ndarray:
    """Return a mask in a color."""
    parts = [cv2.convertScaleAbs(mask, alpha=each / 255) for each in color]
    return cv2.merge([*parts, mask])


def _mix(color: Color, other: Color, share: float) -> Color:
    """Return a color that is this far on its way to another."""
    red, green, blue = (
        round(one + (two - one) * share) for one, two in zip(color, other, strict=True)
    )
    return red, green, blue


def _draw_points(points: list[tuple[float, float]]) -> np.ndarray:
    """Return places in 16ths of a pixel, as OpenCV draws between pixels."""
    return np.round((np.array(points) - 0.5) * 16).astype(np.int32)


def _block(
    size: tuple[int, int], middle: float, half: float, point: float
) -> np.ndarray:
    """Return a mask of a block that ends in arrows, as high as the picture."""
    high, wide = size
    mask = np.zeros(size, np.uint8)
    if half <= 0:
        return mask
    # A block shorter than its arrows is lower as well.
    low = high / 2 * min(half / max(point, 1e-3), 1)
    inner, center = max(half - point, 0), high / 2
    if point < 0.5:
        x0, x1 = max(round(middle - half), 0), min(round(middle + half), wide)
        mask[:, x0:x1] = 255
        return mask
    outline = [
        *((middle - half, center), (middle - inner, center - low)),
        *((middle + inner, center - low), (middle + half, center)),
        *((middle + inner, center + low), (middle - inner, center + low)),
    ]
    cv2.fillPoly(mask, [_draw_points(outline)], 255, cv2.LINE_AA, 4)
    return mask


def _draw_arrows(
    pixels: np.ndarray,
    middle: float,
    half: float,
    point: float,
    color: Color,
    thick: float,
    opacity: float = 1,
) -> None:
    """Draw two thin arrows on a picture, this far out on both sides of the middle."""
    high, wide = pixels.shape[:2]
    around = max(round(thick), 1) + 2
    for side in (-1, 1):
        ends = middle + (half - point) * side, middle + half * side
        # Only the columns that it is in.
        x0 = max(floor(min(ends)) - around, 0)
        x1 = min(ceil(max(ends)) + around, wide)
        if x0 >= x1:
            continue
        mask = np.zeros((high, x1 - x0), np.uint8)
        line = [(ends[0] - x0, 0), (ends[1] - x0, high / 2), (ends[0] - x0, high)]
        cv2.polylines(
            mask, [_draw_points(line)], False, 255, around - 2, cv2.LINE_AA, 4
        )
        part = pixels[:, x0:x1]
        part[:] = _over(part, _tint(_faint(mask, opacity), color))


def _cut_block(pixels: np.ndarray, middle: float, half: float, point: float) -> None:
    """Empty a picture in place where such a block is not."""
    high, wide = pixels.shape[:2]
    x0, x1 = max(floor(middle - half) - 2, 0), min(ceil(middle + half) + 2, wide)
    if half <= 0 or x0 >= x1:
        pixels[:] = 0
        return
    pixels[:, :x0] = 0
    pixels[:, x1:] = 0
    mask = _block((high, wide), middle, half, point)
    # Between its arrows it is solid.
    left, right = ceil(middle - half + point) + 2, floor(middle + half - point) - 2
    parts = [(x0, x1)]
    if left < right:
        parts = [(x0, max(left, x0)), (min(right, x1), x1)]
    for start, end in parts:
        if start < end:
            part = pixels[:, start:end]
            part[:] = _times(part, mask[:, start:end])


def paint(scene: Scene) -> np.ndarray:
    """Return the picture at this moment."""
    now = scene.seconds * RATE
    _prepare(scene, now)
    sheet = _Sheet(scene)
    if now <= 0 or now >= LASTS:
        bar = scene.old if now <= 0 else scene.new
        _put_bar(sheet, cv2.cvtColor(bar, cv2.COLOR_RGBA2mRGBA))
        return sheet.done()
    if now >= CLOSES[-1][0]:
        _KEPT.pop(False, None)
    color = find_glass(scene)
    _lay_ground(sheet, color, now)
    if now < CLOSES[-1][0]:
        _close_bar(sheet, scene, now)
    _lay_ring(sheet, scene, now)
    _lay_word(sheet, color, now)
    _lay_logo(sheet, scene, now)
    _lay_plate(sheet, find_names(scene), now)
    if now > OPENS[0][0]:
        _open_bar(sheet, scene, now)
    if now >= LASTS - 1:
        # About the last picture.
        _KEPT.clear()
    return sheet.done()


def _prepare(scene: Scene, now: float) -> None:
    """Draw ahead of time what later pictures need, a little in each picture."""
    unit, emblem, step = round(_find_unit(scene), 6), scene.emblem, int(now)
    if step == 0:
        _take_apart(scene, new=False)
        # They take the longest, so they are not drawn while the bar moves.
        for text, left, right in WORD:
            _draw_shape(text, unit * FINER, right - left)
        if emblem is not None:
            _draw_logo(unit, emblem)
    elif step <= 2 * len(WORD):
        letter, colored = divmod(step - 1, 2)
        if colored:
            _draw_letter(unit, letter, find_glass(scene), lit=False)
        else:
            _find_block(unit, letter)
    elif 0 <= step - LIT_DRAWN < len(WORD):
        _draw_letter(unit, step - LIT_DRAWN, find_glass(scene), lit=True)
    elif step == RING_DRAWN and emblem is not None:
        _find_ring(unit, emblem)
    elif step == PLATE_DRAWN:
        _draw_plate(unit)
    elif step == PLATE_DRAWN + 1:
        _write_names(unit, *find_names(scene))
    elif step > RING_DRAWN:
        # All letters are drawn.
        _find_block.cache_clear()
        _draw_shape.cache_clear()


def find_names(scene: Scene) -> tuple[str, str]:
    """Return the scorer's first and last name as written, empty if not known."""
    scorer = scene.touchdown
    first, last = (
        " ".join(name.upper().split()) for name in (scorer.first_name, scorer.last_name)
    )
    return first, last


def find_glass(scene: Scene) -> Color:
    """Return the color of the glass: the team's, and never too light."""
    color = scene.pair.primary if scene.paint.is_white else scene.paint.color
    return _darken(color)


@lru_cache(maxsize=16)
def _darken(color: Color) -> Color:
    """Return a color that is dark enough for white light to be seen on it."""
    while to_lab(color)[0] > LIGHTEST:
        color = _mix(color, (0, 0, 0), 0.05)
    return color


# --- The bar ---


@dataclass(frozen=True)
class _BarParts:
    """A bar whose logos are apart, all with colors as strong as they are solid."""

    whole: np.ndarray
    # Without its logos.
    bare: np.ndarray
    # Its shape, with nothing in it.
    empty: np.ndarray
    # The logo of the visitors and that of the home team, and where each starts.
    logos: tuple[tuple[np.ndarray, int], ...]


# Of the old bar, which does not change, and the newest one. Pictures cannot be keys.
_KEPT: dict[bool, tuple[np.ndarray, _BarParts]] = {}


def _take_apart(scene: Scene, *, new: bool) -> _BarParts:
    """Return a bar in its parts, without the rows above it."""
    bar = scene.new if new else scene.old
    kept = _KEPT.get(new)
    if kept is not None and kept[0] is bar:
        return kept[1]
    rows = bar_rows(scene.bar, scene.width)
    whole = cv2.cvtColor(bar[len(bar) - rows :], cv2.COLOR_RGBA2mRGBA)
    ground = cv2.cvtColor(_find_ground(scene), cv2.COLOR_RGBA2mRGBA)
    bare, logos = whole.copy(), []
    for mirrored in (False, True):
        box, record = (
            _find_box(each, scene.scale, whole.shape[1], mirrored=mirrored)
            for each in (LOGO_BOX, RECORD_BOX)
        )
        text = whole[record].copy()
        bare[box] = ground[len(ground) - rows :][box]
        bare[record] = text
        differs = cv2.absdiff(whole[box], bare[box])[..., :3].max(axis=2)
        shape = (differs > 24).astype(np.uint8)
        # What of a logo has the color of the bar is inside it as well.
        outlines, _ = cv2.findContours(
            shape, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        shape = cv2.drawContours(np.zeros_like(shape), outlines, -1, 255, cv2.FILLED)
        shape = cv2.max(shape, cv2.convertScaleAbs(differs, alpha=255 / 24))
        logos.append((_times(whole[box], shape), box[1].start))
    empty = _tint(cv2.extractChannel(whole, 3), EMPTY)
    parts = _BarParts(whole, bare, empty, tuple(logos))
    _KEPT[new] = bar, parts
    return parts


def _find_box(
    box: tuple[float, float, float, float], scale: float, wide: int, *, mirrored: bool
) -> tuple[slice, slice]:
    """Return the rows and columns of a box on the plate, or of its mirror image."""
    x0, y0, x1, y1 = (round(each * scale) for each in box)
    if mirrored:
        x0, x1 = max(wide - x1, 0), wide - x0
    return slice(y0, y1), slice(x0, x1)


def _find_ground(scene: Scene) -> np.ndarray:
    """Return the bar of these two teams with nothing on it."""
    shown = scene.display
    # Only what the ground depends on, so that it is drawn only once.
    empty = Display(
        shown.away_name,
        0,
        shown.home_name,
        0,
        away_nickname=shown.away_nickname,
        home_nickname=shown.home_nickname,
    )
    return _draw_ground(scene.bar, empty, scene.width, scene.art)


@lru_cache(maxsize=2)
def _draw_ground(bar: Bar, display: Display, width: int, art: str) -> np.ndarray:
    """Return the bar with nothing on it."""
    return draw_layers(bar, display, width, art).ground


def _put_bar(sheet: _Sheet, bar: np.ndarray) -> None:
    """Lay a bar where it belongs, with what is above it."""
    sheet.put(bar, sheet.left, sheet.top + sheet.high - len(bar))


def _close_bar(sheet: _Sheet, scene: Scene, now: float) -> None:
    """Show the old bar as its logos leave, as it gets empty and closes."""
    parts, scale = _take_apart(scene, new=False), scene.scale
    wide = parts.bare.shape[1]
    middle, half = MIDDLE * scale, at(CLOSES, now) * scale
    extra = len(scene.old) - sheet.high
    if extra > 0 and now < 4:
        above = cv2.cvtColor(scene.old[:extra], cv2.COLOR_RGBA2mRGBA)
        sheet.put(_faint(above, 1 - now / 4), sheet.left, sheet.top - extra)
    # Only what is still to be seen of it.
    x0, x1 = max(floor(middle - half), 0), min(ceil(middle + half), wide)
    if x1 - x0 < 4:
        return
    shown, empty = parts.bare[:, x0:x1].copy(), parts.empty[:, x0:x1]
    if now < LOGOS_WIPED[-1][0]:
        _wipe_logos(shown, parts, scale, now, x0)
    goes, tips = at(MIDDLE_GOES, now), at(EMPTIES, now) * scale
    if goes < 1:
        box = (max(round(each * scale) - x0, 0) for each in MIDDLE_BOX)
        columns = slice(*box)
        shown[:, columns] = cv2.addWeighted(
            shown[:, columns], goes, empty[:, columns], 1 - goes, 0
        )
    if tips < wide / 2:
        _cut_block(shown, middle - x0, tips, POINT * scale)
        shown = _over(empty, shown)
        for number, color in enumerate((WHITE, (120, 124, 130))):
            out = tips + (13 + 20 * number) * scale
            _draw_arrows(shown, middle - x0, out, POINT * scale, color, 3 * scale, 0.5)
    _draw_edge(shown, at(EDGE_COMES, now), scale)
    sheet.put(shown, sheet.left + x0, sheet.top)


def _wipe_logos(
    shown: np.ndarray, parts: _BarParts, scale: float, now: float, first: int
) -> None:
    """Lay the logos on the old bar, as far as they are not wiped out yet.

    What is shown of the bar starts at its first column here.
    """
    high, wide = parts.bare.shape[:2]
    wiped, moves = at(LOGOS_WIPED, now) * scale, round(at(LOGOS_MOVE, now) * scale)
    gone = _block((high, wide), wide / 2, wide / 2 - wiped, POINT * scale)
    for (logo, start), side in zip(parts.logos, (-1, 1), strict=True):
        left = start + moves * side
        x0 = max(left, first)
        x1 = min(left + logo.shape[1], first + shown.shape[1])
        if x0 >= x1:
            continue
        there = cv2.bitwise_not(gone[:, x0:x1])
        pixels = _times(logo[:high, x0 - left : x1 - left], there[: len(logo)])
        place = slice(0, len(logo)), slice(x0 - first, x1 - first)
        shown[place] = _over(shown[place], pixels)


def _draw_edge(pixels: np.ndarray, strong: float, scale: float) -> None:
    """Draw a light edge around a part of a bar, with its light inside."""
    lights = []
    for size in pixels.shape[:2]:
        inside = np.minimum(np.arange(size), np.arange(size)[::-1]) + 0.5
        inside = inside.astype(np.float32) / scale
        line = np.clip(3.2 - inside, 0, 1)
        light = np.maximum(line, 0.45 * np.exp(-inside / 5)) * (strong * 255)
        lights.append(light.astype(np.uint8))
    down, across = lights
    light = np.maximum(down[:, None], across[None])
    # Its light does not reach the middle.
    rows, columns = (np.flatnonzero(each == 0) for each in lights)
    parts = [(slice(None), slice(None))]
    if len(rows) and len(columns):
        top, foot, left, right = rows[0], rows[-1] + 1, columns[0], columns[-1] + 1
        parts = [
            (slice(0, top), slice(None)),
            (slice(foot, None), slice(None)),
            (slice(top, foot), slice(0, left)),
            (slice(top, foot), slice(right, None)),
        ]
    for place in parts:
        part = pixels[place]
        if part.size:
            solid = cv2.extractChannel(part, 3)
            mask = cv2.multiply(light[place], solid, scale=1 / 255)
            part[:] = _over(part, _tint(mask, WHITE))


def _open_bar(sheet: _Sheet, scene: Scene, now: float) -> None:
    """Open the new bar from its middle, in the shape of a block with arrows."""
    parts, scale = _take_apart(scene, new=True), scene.scale
    high = len(parts.whole)
    middle = MIDDLE * scale
    half, point = at(OPENS, now) * scale, at(OPENS_POINT, now) * scale
    bar = parts.whole if now >= NEW_LOGOS_MOVE[-1][0] else parts.bare
    shown = parts.empty.copy()
    if now >= TEXTS_COME:
        behind = at(TEXTS_BEHIND, now) * scale
        texts = bar
        if behind > 0:
            texts = bar.copy()
            _cut_block(texts, middle, half - behind, point)
        shown = _over(shown, texts)
    _cut_block(shown, middle, half, point)
    show = at(RUNNERS_SHOW, now)
    if show > 0:
        # They are beyond the bar in the end.
        room = ceil(40 * scale)
        shown = cv2.copyMakeBorder(shown, 0, 0, room, room, cv2.BORDER_CONSTANT)
        accent = _mix(find_glass(scene), WHITE, 0.15)
        colors = (EMPTY, accent, EMPTY)
        for number, (out, color) in enumerate(zip(RUNNERS, colors, strict=True)):
            opacity = show * (1 - 0.25 * number)
            tips = half + out * scale
            thick = (3 - number * 0.8) * scale
            _draw_arrows(shown, middle + room, tips, point, color, thick, opacity)
        sheet.put(shown, sheet.left - room, sheet.top)
    else:
        sheet.put(shown, sheet.left, sheet.top)
    come = at(NEW_LOGOS_COME, now)
    if come > 0 and bar is parts.bare:
        out = at(NEW_LOGOS_MOVE, now) * scale
        for (logo, start), side in zip(parts.logos, (-1, 1), strict=True):
            sheet.put(_faint(logo, come), sheet.left + start + out * side, sheet.top)
    extra = len(scene.new) - high
    if extra > 0 and now > LASTS - 6:
        above = cv2.cvtColor(scene.new[:extra], cv2.COLOR_RGBA2mRGBA)
        shows = 1 - (LASTS - now) / 6
        sheet.put(_faint(above, shows), sheet.left, sheet.top - extra)


# --- The ground ---


def _lay_ground(sheet: _Sheet, color: Color, now: float) -> None:
    """Lay the color and the line at the foot of the picture, and the large arrows."""
    comes, shows = at(GROUND_COMES, now), at(ARROWS_SHOW, now)
    grows = max(at(GROWS, now), 1) if now < GOES[0] else 1
    if comes > 0:
        ground = _draw_ground_light(round(sheet.unit, 6), sheet.size[1], color)
        line = max(round(3 * sheet.unit), 1)
        pixels = _faint(ground, comes)
        reach = at(LINE_COMES, now)
        if reach < 1:
            half = sheet.size[1] / 2
            gap = slice(round(half * reach), round(half * (2 - reach)))
            pixels = pixels.copy()
            pixels[-line:, gap] = 0
        sheet.put(pixels, 0, sheet.foot - len(pixels))
    if shows <= 0:
        return
    tips, thick = at(ARROWS, now) * grows, at(ARROWS_THICK, now)
    dark = _mix((0, 0, 0), _mix(color, WHITE, 0.1), at(((11, 0), (17, 1)), now))
    for number in (0, 1):
        layer = _draw_arrow(
            round(sheet.unit, 6), round(thick, 1), dark, round(shows, 2)
        )
        for side in (-1, 1):
            pixels = layer.pixels if side < 0 else cv2.flip(layer.pixels, 1)
            x = sheet.middle + side * (tips + ARROWS_APART * number) * sheet.unit
            x -= 0 if side < 0 else pixels.shape[1]
            sheet.put(pixels, x, sheet.foot + layer.top)


@lru_cache(maxsize=2)
def _draw_ground_light(unit: float, columns: int, color: Color) -> np.ndarray:
    """Return the color at the foot of the picture, and the line of light in it."""
    rows = max(round(GROUND_HIGH * unit), 2)
    share = np.linspace(0, 1, rows, dtype=np.float32) ** 1.5 * GROUND_SOLID
    line = max(round(3 * unit), 1)
    colors = np.empty((rows, 1, 4), np.float32)
    colors[..., :3] = np.array(_mix(color, (10, 12, 16), 0.55), np.float32)
    colors[..., 3] = 255
    colors *= share[:, None, None]
    colors[-line:] = (*_mix(color, WHITE, 0.7), 255)
    colors[-line:] *= 0.85
    return np.repeat(colors.round().astype(np.uint8), columns, axis=1)


@lru_cache(maxsize=4)
def _draw_arrow(unit: float, thick: float, color: Color, opacity: float) -> _Layer:
    """Return a large arrow to the left. It gets weaker upward."""
    top, foot = (ARROW_TIP - ARROW_REACHES) * unit, 0.0
    high = max(round(foot - top), 2)
    tip = (ARROW_TIP * unit - top) / high
    lean, wide = ARROW_LEAN * unit, thick * unit
    reach = ARROW_REACHES * lean
    size = high, ceil(reach + wide) + 2
    mask = np.zeros(size, np.uint8)
    below = -ARROW_TIP * lean
    outline = [(0, tip * high), (reach, 0), (reach + wide, 0), (wide, tip * high)]
    outline += [(below + wide, high), (below, high)]
    cv2.fillPoly(mask, [_draw_points(outline)], 255, cv2.LINE_AA, 4)
    share = np.interp(np.arange(high) / high, (0, tip, 1), (0, 0.45, 1))
    strong = mask * share[:, None] * opacity
    return _Layer(_tint(strong.round().astype(np.uint8), color), 0, top)


# --- The logo ---


def _lay_logo(sheet: _Sheet, scene: Scene, now: float) -> None:
    """Show the logo large in the middle."""
    opacity = at(LOGO_COMES, now)
    if scene.emblem is None or opacity <= 0:
        return
    logo, size = _draw_logo(round(sheet.unit, 6), scene.emblem), at(LOGO_GROWS, now)
    pixels = _faint(logo.pixels, opacity)
    # It grows around its own middle.
    down = LOGO_PLACE * sheet.unit * (1 - size)
    sheet.lay(_Layer(pixels, logo.left, logo.top), size, (0, down))


@lru_cache(maxsize=2)
def _draw_logo(unit: float, name: str) -> _Layer:
    """Return a logo or helmet as large as its room allows."""
    logo = _soften(name)
    box = logo.getbbox()
    logo = logo.crop(box) if box else logo
    part = min(LOGO_ROOM[0] / logo.width, LOGO_ROOM[1] / logo.height) * unit
    size = max(round(logo.width * part), 1), max(round(logo.height * part), 1)
    solid = np.asarray(logo.convert("RGBa").resize(size, Image.Resampling.BICUBIC))
    # Resizing can make a color stronger than it is solid.
    solid = np.minimum(solid, solid[..., 3:])
    around = 2
    pixels = np.pad(solid, ((around, around), (around, around), (0, 0)))
    high, wide = pixels.shape[:2]
    return _Layer(pixels, -wide / 2, LOGO_PLACE * unit - high / 2)


@lru_cache(maxsize=2)
def _find_ring(unit: float, name: str) -> tuple[np.ndarray, ...]:
    """Return the outlines of the logo, in pixels from its upper left corner."""
    solid = cv2.extractChannel(_draw_logo(unit, name).pixels, 3)
    solid = cv2.GaussianBlur(solid, (0, 0), max(2 * unit, 0.5))
    _, shape = cv2.threshold(solid, 100, 255, cv2.THRESH_BINARY)
    outlines, _ = cv2.findContours(shape, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    return tuple(each for each in outlines if len(each) > 60 * unit)


def _lay_ring(sheet: _Sheet, scene: Scene, now: float) -> None:
    """Draw the thin outline that the logo leaves."""
    opacity, left = at(RING_COMES, now), at(RING_LEFT, now)
    if scene.emblem is None or opacity <= 0 or left <= 0:
        return
    unit = round(sheet.unit, 6)
    logo = _draw_logo(unit, scene.emblem)
    mask = np.zeros(logo.pixels.shape[:2], np.uint8)
    lines = [each[: ceil(len(each) * left)] for each in _find_ring(unit, scene.emblem)]
    thick = max(round(2 * unit), 1)
    cv2.polylines(mask, lines, left >= 1, 255, thick, cv2.LINE_AA)
    pixels = _tint(_faint(mask, opacity), WHITE)
    sheet.lay(_Layer(pixels, logo.left, logo.top))


# --- The word ---


def _lay_word(sheet: _Sheet, color: Color, now: float) -> None:
    """Write TOUCHDOWN, each letter as solid and as bright as it is now."""
    if not COMES[1][0][0] < now < GOES[-1] + GOES_TAKES:
        return
    size = at(GROWS, now)
    down = WORD_ROW * sheet.unit * (1 - size)
    # The outer letters lie on those closer to the middle, which their sides point to.
    for letter in sorted(range(len(WORD)), key=lambda each: -abs(each - 4)):
        pair = min(letter, len(WORD) - 1 - letter)
        opacity = at(COMES[pair], now)
        opacity *= 1 - min(max((now - GOES[pair]) / GOES_TAKES, 0), 1)
        if opacity <= 0:
            continue
        light = _find_light(letter, now)
        unit = round(sheet.unit, 6)
        layer = _draw_letter(unit, letter, color, lit=light >= 1)
        pixels = layer.pixels
        if 0 < light < 1:
            bright = _draw_letter(unit, letter, color, lit=True).pixels
            pixels = cv2.addWeighted(pixels, 1 - light, bright, light, 0)
        layer = _Layer(_faint(pixels, opacity), layer.left, layer.top)
        sheet.lay(layer, size, (0, down))


def _find_light(letter: int, now: float) -> float:
    """Return how bright a letter is, from 0 to 1."""
    pair = min(letter, len(WORD) - 1 - letter)
    if LIGHTS[pair] <= now < DARKENS[pair]:
        return 1
    if letter not in AGAIN:
        return 0
    lights, fades, dark = AGAIN[letter]
    if now < lights:
        return 0
    return min(max((dark - now) / (dark - fades), 0), 1)


@dataclass(frozen=True)
class _Block:
    """A letter before it gets its colors, FINER times as large. All are masks."""

    shape: np.ndarray
    # The same without soft edges.
    solid: np.ndarray
    # How far inside its edge each place is, in STEPS, and how much it gleams.
    places: np.ndarray
    gleam: np.ndarray
    # The front and its side, which goes back toward the middle of the word.
    whole: np.ndarray
    # Its real size, and the pixel where it starts.
    size: tuple[int, int]
    start: tuple[int, int]


@lru_cache(maxsize=9)
def _find_block(unit: float, letter: int) -> _Block:
    """Return a letter of the word at rest, without its colors."""
    text, left, right = WORD[letter]
    deep = -(left + right) / 2 * DEEP
    x0 = left + min(deep, 0) - AROUND
    x1 = right + max(deep, 0) + AROUND
    y0, y1 = LETTER_FOOT - LETTER_HIGH - AROUND, LETTER_FOOT + AROUND
    start = floor(x0 * unit), floor(y0 * unit)
    size = ceil(x1 * unit) - start[0], ceil(y1 * unit) - start[1]
    large = unit * FINER
    front = _draw_shape(text, large, right - left)
    # Where the front is in the whole picture, still so many times as large.
    x = round(left * large) - start[0] * FINER
    y = round((LETTER_FOOT - LETTER_HIGH) * large) - start[1] * FINER
    shape = np.zeros((size[1] * FINER, size[0] * FINER), np.uint8)
    part = shape[y : y + front.shape[0], x : x + front.shape[1]]
    part[:] = front[: part.shape[0], : part.shape[1]]
    _, solid = cv2.threshold(shape, 127, 255, cv2.THRESH_BINARY)
    inside = cv2.distanceTransform(solid, cv2.DIST_L2, 5)
    places = cv2.convertScaleAbs(inside, alpha=STEPS / large)
    gleam = cv2.multiply(
        cv2.LUT(places, _find_gleam()), _find_slopes(inside, large), scale=1 / 255
    )
    whole = _add_side(shape, deep * large, large)
    return _Block(shape, solid, places, gleam, whole, size, start)


def _find_slopes(inside: np.ndarray, large: float) -> np.ndarray:
    """Return where the edge that is nearest lies where the glass gleams."""
    high, wide = inside.shape
    # It is soft, so a part of the pixels is enough for a large one.
    less = max(int(large), 1)
    size = max(wide // less, 1), max(high // less, 1)
    small = cv2.resize(inside, size, interpolation=cv2.INTER_AREA) / less
    smooth = cv2.GaussianBlur(small, (0, 0), max(2 * large / less, 0.5))
    across = cv2.Sobel(smooth, cv2.CV_32F, 1, 0, scale=3 * 0.6 / 8)
    down = cv2.Sobel(smooth, cv2.CV_32F, 0, 1, scale=3 * 0.8 / 8)
    toward = cv2.resize(cv2.add(across, down), (wide, high))
    toward = np.maximum(np.abs(toward), np.float32(2.1))
    return cv2.convertScaleAbs(toward, alpha=255, beta=-2.1 * 255)


def _add_side(shape: np.ndarray, deep: float, large: float) -> np.ndarray:
    """Return the mask of a letter with its side."""
    steps = max(ceil(abs(deep) / large), 1)
    wide = shape.shape[1]
    whole = shape.copy()
    for number in range(1, steps + 1):
        way = round(deep * number / steps)
        here = slice(max(way, 0), min(wide + way, wide))
        there = slice(max(-way, 0), min(wide - way, wide))
        whole[:, here] = cv2.max(whole[:, here], shape[:, there])
    return whole


@lru_cache(maxsize=36)
def _draw_letter(unit: float, letter: int, color: Color, *, lit: bool) -> _Layer:
    """Return a letter of the word at rest, with its side and the light around it."""
    block = _find_block(unit, letter)
    face = _color_face(block, unit * FINER, color, lit=lit)
    side = _color_side(block.whole, color, lit=lit)
    whole = _shrink(_over(side, face), block.size)
    solid = cv2.extractChannel(whole, 3)
    glow = cv2.GaussianBlur(solid, (0, 0), (7 if lit else 5) * unit)
    light = _tint(
        _faint(glow, 0.75 if lit else 0.6),
        _mix(color, WHITE, 0.85 if lit else 0.2),
    )
    return _Layer(_over(_fade_edges(light, AROUND * unit), whole), *block.start)


def _shrink(pixels: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    """Return a picture in its real size."""
    return cv2.resize(pixels, size, interpolation=cv2.INTER_AREA)


def _fade_edges(pixels: np.ndarray, around: float) -> np.ndarray:
    """Return a picture that is empty at its edges, and not before."""
    shares = []
    for size in pixels.shape[:2]:
        inside = np.minimum(np.arange(size), np.arange(size)[::-1])
        share = (inside / max(around * 0.5, 1)).clip(0, 1) * 255
        shares.append(share.astype(np.uint8))
    return _times(pixels, np.minimum(shares[0][:, None], shares[1][None]))


@lru_cache(maxsize=16)
def _draw_shape(text: str, large: float, wide: float) -> np.ndarray:
    """Return the mask of a letter of this width, without anything around it.

    It must not be changed.
    """
    # It is smaller at first, as it is drawn finer than asked for anyway.
    patch = write_once(large / 2, text, LETTERS, (0, 0), WHITE)
    solid = patch.pixels[..., 3]
    # In a very small one no pixel is quite solid.
    enough = min(solid.max() / 2, 127)
    rows = np.flatnonzero(solid.max(axis=1) > enough)
    columns = np.flatnonzero(solid.max(axis=0) > enough)
    cut = solid[rows[0] : rows[-1] + 1, columns[0] : columns[-1] + 1]
    # Round letters are a little higher than the others, which all have to fit.
    size = max(round(wide * large), 1), max(round(LETTER_HIGH * large), 1)
    return cv2.resize(cut, size, interpolation=cv2.INTER_LINEAR).astype(np.uint8)


def _color_face(block: _Block, large: float, color: Color, *, lit: bool) -> np.ndarray:
    """Return the front of a letter: its rim, its tube and its glass."""
    shape = block.shape
    gleam = _faint(block.gleam, 0.6 if lit else 0.36)
    picture = cv2.LUT(cv2.merge([block.places] * 3), _find_colors(color, lit=lit))
    picture = cv2.add(picture, cv2.merge([gleam] * 3))
    # It is a little darker at its foot.
    light = np.linspace(1, 0.94 if lit else 0.84, len(shape))[:, None, None]
    shade = np.broadcast_to((light * 255).astype(np.uint8), picture.shape)
    picture = cv2.multiply(picture, shade.copy(), scale=1 / 255)
    _draw_clips(picture, block.solid, large, _mix(color, (50, 52, 62), 0.7))
    return _times(cv2.merge([picture, np.full_like(shape, 255)]), shape)


@lru_cache(maxsize=8)
def _find_colors(color: Color, *, lit: bool) -> np.ndarray:
    """Return the color of each place of a letter, by how far inside its edge it is."""
    places = np.arange(256) / STEPS
    if lit:
        first = WHITE
        steps = (
            (LIT_LINE, _mix(color, (150, 150, 165), 0.7)),
            (LIT_GLASS, LIT_INK),
        )
    else:
        first = _mix(color, WHITE, 0.28)
        steps = (GLASS, _mix(color, WHITE, 0.1)), (TUBE, _mix(color, WHITE, 0.82))
    colors = np.full((256, 3), first, float)
    for table, ink in steps:
        colors += (np.array(ink) - colors) * along(table, places)[:, None]
    return colors.round().astype(np.uint8)[:, None]


@lru_cache(maxsize=1)
def _find_gleam() -> np.ndarray:
    """Return how much each place of a letter can gleam."""
    places = np.arange(256) / STEPS
    return (along(GLEAM, places) * 255).astype(np.uint8)


def _draw_clips(
    picture: np.ndarray, solid: np.ndarray, large: float, ink: Color
) -> None:
    """Draw the small dark clips that hold the tubes."""
    shrink = np.ones((3, 3), np.uint8)
    line = cv2.erode(solid, shrink, iterations=max(round(9 * large), 1))
    outlines, _ = cv2.findContours(line, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    for outline in outlines:
        count = max(round(len(outline) / (150 * large)), 2)
        for number in range(count):
            x, y = outline[int((number + 0.35) / count * len(outline))][0]
            place = int(x), int(y)
            cv2.circle(picture, place, max(round(1.9 * large), 1), ink, cv2.FILLED)


def _color_side(whole: np.ndarray, color: Color, *, lit: bool) -> np.ndarray:
    """Return the side of a letter, which is darker at its top."""
    high, wide = whole.shape
    first, last = (0.3, 0.45) if lit else (0.05, 0.5)
    top, foot = (_mix(color, WHITE, share) for share in (first, last))
    if not lit:
        top, foot = (_mix(each, (46, 48, 54), 0.62) for each in (top, foot))
    share = np.linspace(0, 1, high, dtype=np.float32)[:, None]
    colors = np.array(top, np.float32) * (1 - share) + np.array(foot) * share
    row = np.concatenate([colors, np.full((high, 1), 255)], axis=1)
    block = np.repeat(row.round().astype(np.uint8)[:, None], wide, axis=1)
    return _times(block, whole)


# --- The plate with the name ---


def _lay_plate(sheet: _Sheet, names: tuple[str, str], now: float) -> None:
    """Open the plate with the scorer's name, and close it."""
    half = at(PLATE_OPENS, now)
    if not any(names) or half <= 0:
        return
    unit = round(sheet.unit, 6)
    plate = _draw_plate(unit)
    texts = _write_names(unit, *names)
    high, wide = plate.pixels.shape[:2]
    shown = _over(plate.pixels, texts)
    opening = now < PLATE_POINT[-1][0]
    point = at(PLATE_POINT, now) * unit if opening else 0
    if half < PLATE_HALF or point:
        shown = _times(shown, _block((high, wide), wide / 2, half * unit, point))
    if opening:
        show = at(PLATE_RUNNERS, now)
        for out, color, thick in (
            (0, WHITE, 5),
            (8, EMPTY, 6),
            (20, WHITE, 3),
            (34, EMPTY, 2),
        ):
            # None gets beyond where the plate ends.
            tips = min(half + out, PLATE_HALF - 2)
            _draw_arrows(
                shown, wide / 2, tips * unit, 32 * unit, color, thick * unit, show
            )
    elif half < PLATE_HALF:
        x0, x1 = (round(wide / 2 + half * unit * side) for side in (-1, 1))
        if x1 - x0 >= 4:
            part = shown[:, max(x0, 0) : x1].copy()
            _draw_edge(part, 0.95, unit)
            shown[:, max(x0, 0) : x1] = part
    sheet.lay(_Layer(shown, plate.left, plate.top))


@lru_cache(maxsize=2)
def _draw_plate(unit: float) -> _Layer:
    """Return the plate: black, a little lighter at its top and its ends."""
    high = max(round((PLATE[1] - PLATE[0]) * unit), 2)
    wide = max(round(2 * PLATE_HALF * unit), 2)
    down = np.linspace(1, 0, high, dtype=np.float32)[:, None]
    across = np.abs(np.linspace(-1, 1, wide, dtype=np.float32))[None]
    light = 6 + 24 * down + 20 * (across - 0.35).clip(0, 1)
    y = np.minimum(np.arange(high), np.arange(high)[::-1])[:, None] + 0.5
    x = np.minimum(np.arange(wide), np.arange(wide)[::-1])[None] + 0.5
    # How far inside its round corners each pixel is.
    radius = 9 * unit
    corner = np.hypot((radius - x).clip(0), (radius - y).clip(0))
    inside = np.where(corner > 0, radius - corner, np.minimum(x, y))
    line = (2.2 * unit - inside + 0.5).clip(0, 1)
    light += (205 - light) * line
    colors = cv2.convertScaleAbs(light)
    solid = ((inside + 0.5).clip(0, 1) * 255).astype(np.uint8)
    pixels = _times(cv2.merge([*[colors] * 3, np.full_like(colors, 255)]), solid)
    return _Layer(pixels, -wide / 2, PLATE[0] * unit)


@lru_cache(maxsize=2)
def _write_names(unit: float, first: str, last: str) -> np.ndarray:
    """Return the scorer's name, as large as the plate: thin, and then thick."""
    plate = _draw_plate(unit)
    pixels = np.zeros_like(plate.pixels)
    parts = [
        (text, letters)
        for text, letters in ((first, FIRST_NAME), (last, LAST_NAME))
        if text
    ]
    if not parts:
        return pixels
    wides = [text_width(text, letters) for text, letters in parts]
    whole = sum(wides) + NAME_GAP * (len(parts) - 1)
    size = min(NAME_ROOM / whole, 1)
    x = -whole / 2 * size
    # A smaller one has the same middle row.
    foot = NAME_FOOT - LAST_NAME.height / 2 * (1 - size)
    for (text, letters), wide in zip(parts, wides, strict=True):
        place = x / size, foot / size
        text_patch = write_once(unit * size, text, letters, place, WHITE, 0)
        _stamp(pixels, text_patch, plate)
        x += (wide + NAME_GAP) * size
    return pixels


def _stamp(pixels: np.ndarray, patch: Patch, plate: _Layer) -> None:
    """Lay a text on the picture of the plate."""
    text = cv2.convertScaleAbs(patch.strong)
    left, top = patch.left - round(plate.left), patch.top - round(plate.top)
    high, wide = pixels.shape[:2]
    y0, y1 = max(top, 0), min(top + text.shape[0], high)
    x0, x1 = max(left, 0), min(left + text.shape[1], wide)
    if y0 >= y1 or x0 >= x1:
        return
    place = slice(y0, y1), slice(x0, x1)
    text = text[y0 - top : y1 - top, x0 - left : x1 - left]
    pixels[place] = _over(pixels[place], text)


GRAPHIC = Graphic(
    paint, lasts=LASTS / RATE, rise=HIGH * UNIT - BAR_HIGH - SINK, sink=SINK
)
