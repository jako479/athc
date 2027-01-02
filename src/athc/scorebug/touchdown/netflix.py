"""Netflix's touchdown graphic.

The bar opens from its middle outward until it is gone. A light in the team's color
comes up from the foot, and in it a line that turns out to be a sign, seen from below.
While it turns to the front, a drum of white letters comes at the viewer and shrinks
back onto it, and its letters stop from the middle outward: TOUCHDOWN. Later the sign
turns over to its other side, which has the scorer. In the end it comes closer and sinks
out of the picture, and the new bar fades in.

Everything was measured on two touchdowns of the 49ers and two of the Rams. The sign is
a flat box in space, so most numbers say how it stands there.
"""

import unicodedata
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from functools import lru_cache, partial
from math import ceil, cos, floor, radians, sin
from time import perf_counter

import cv2
import numpy as np
from PIL import Image

from athc.scorebug.bars import _soften, bar_rows
from athc.scorebug.changes import Table, along, at
from athc.scorebug.colors import are_alike, to_lab
from athc.scorebug.penalty.parts import Letters, Point, text_width, write_once
from athc.scorebug.teams import Color
from athc.scorebug.touchdown.parts import Graphic, Room, Scene

type Place = tuple[float, float, float]

# The pictures of a broadcast, 30 a second. All times here are counted in them.
RATE = 30
WHITE: Color = (238, 237, 238)
MIDDLE, FOOT = 443, 112
RISE, SINK = 175, 7

# --- The old bar goes, and the new one comes ---
# How far it is open to each side of its middle, and how soft its new ends are.
BAR_OPENS: Table = ((0, 0), (1, 125), (2, 210), (3, 281), (4, 345), (5, 410), (6, 465))
BAR_SOFT = 14
BAR_COMES: Table = ((161, 0), (175, 1))

# --- The sign ---
# How wide, high and thick it is, and how round its corners are.
SIGN_WIDE, SIGN_HIGH, SIGN_THICK = 1090, 195, 50
SIGN_ROUND = 15
RIM = 6
# From how far away it is seen at its usual size, which is further while it turns over.
AWAY: Table = ((58, 1100), (63, 2400), (70, 2400), (78, 1100))
# How large it is, in which row its middle is, and how thick it has become.
SIZES: Table = (
    *((9, 0.99), (11, 1.015), (13, 1.05), (15, 1.118), (16, 1.164), (17, 1.224)),
    *((18, 1.314), (19, 1.4), (20, 1.46), (21, 1.533), (22, 1.619), (23, 1.652)),
    *((24, 1.658), (25, 1.627), (26, 1.55), (27, 1.468), (28, 1.406), (29, 1.342)),
    *((30, 1.28), (31, 1.228), (32, 1.192), (33, 1.162), (34, 1.136), (36, 1.1)),
    *((37, 1.076), (39, 1.054), (42, 1.033), (45, 1.011), (51, 0.994), (57, 0.977)),
    *((154, 0.977), (155, 0.983), (156, 1.001), (157, 1.022), (158, 1.054)),
    *((159, 1.104), (160, 1.186), (161, 1.287), (162, 1.41)),
)
ROWS: Table = (
    *((9, 86), (11, 80), (12, 70), (13, 74), (14, 89), (15, 97), (16, 92)),
    *((17, 76), (18, 64), (19, 47), (20, 35), (21, 27), (22, 20), (23, 11), (24, 2)),
    *((25, -4), (26, -7), (28, -10), (30, -16), (33, -19), (39, -21), (154, -20)),
    *((155, -14), (156, -5), (157, 7), (158, 22), (159, 41), (160, 85), (161, 150)),
    (162, 300),
)
THICK: Table = (
    *((9, 4), (10, 7), (11, 12), (12, 20), (13, 28), (14, 38), (15, 44)),
    (16, SIGN_THICK),
)
# How many degrees its upper edge leans back. At 90 only its foot is seen, and from
# there on its other side.
LEANS: Table = (
    *((9, -89.5), (12, -89.5), (13, -88), (14, -82), (15, -70), (16, -50)),
    *((17, -35), (18, -20), (19, -8), (20, 3), (21, 12), (22, 20), (23, 25)),
    *((24, 28), (25, 29), (26, 27), (27, 24), (28, 21), (29, 18.5), (30, 17)),
    (32, 15.4),
)
TURNS_OVER: Table = (
    *((58, 15.4), (60, 17), (61, 20), (62, 25), (63, 33), (64, 46), (65, 62)),
    *((66, 87), (67, 115), (68, 136), (69, 151), (70, 164), (71, 174), (72, 182)),
    *((73, 188), (75, 193), (78, 195.4)),
)
# How bright its front and its other side are, from the left to the right.
FRONT_LIGHT: Table = ((-545, 0.72), (-300, 0.66), (60, 0.7), (330, 1), (545, 1.05))
BACK_LIGHT: Table = ((-545, 1.0), (-380, 0.92), (100, 0.82), (545, 0.9))
SIGN_COMES: Table = ((8, 0), (9.5, 1))
# Between these it stands still, if it does not turn over.
RESTS, LEAVES = 57, 154
# The light that flashes over its front before that is gone, and over its other side.
FLASHES: Table = ((62, 0), (63, 0.06), (64, 0.2), (65, 0.72), (66, 1), (66.01, 0.5))
FLASH_ENDS: Table = ((66.01, 0.5), (67, 0.3), (68, 0.16), (70, 0.04), (73, 0))

# --- TOUCHDOWN ---
WORD = "TOUCHDOWN"
WORD_HIGH = 131
WORD_LETTERS = Letters(WORD_HIGH, 690, 45, 0, 144, 505)
# From the middle of the sign.
WORD_PLACE = (-12, 1)
WORD_WIDE = 789
# How far in front of the sign the letters start and end.
WORD_BACK, WORD_FRONT = 2, 17
# How much larger than the sign they are, and how much lower.
WORD_SIZES: Table = (
    *((16, 2.4), (17, 2.2), (19, 1.8), (21, 1.45), (23, 1.22), (24, 1.15)),
    *((25, 1.09), (26, 1.055), (27, 1.025), (30, 1)),
)
WORD_DOWN: Table = (
    *((16, 155), (17, 140), (19, 80), (21, 48), (23, 27), (25, 20), (27, 13)),
    (30, 0),
)
WORD_COMES: Table = ((18.5, 0), (21.5, 1))
# When a letter stands still, by how far it is from the middle.
SETTLES: Table = ((0, 24.5), (40, 24.5), (130, 26), (222, 28.5), (307, 31), (390, 34))
# For each picture before that: how much further out it is, how many degrees it is
# turned, and how long it is there at all.
SPREADS, SPINS, SPINS_MOST = 0.021, 2.6, 30
LETTER_FIRST, LETTER_TAKES = 7.5, 2

# The drum's other sides, by how far they are from its middle: from where to where
# they are there.
DRUM_COMES: Table = ((15, 0), (16, 1))
DRUM_FROM: Table = (
    *((20, 0), (21, 20), (22, 60), (23, 120), (24, 155), (25, 200), (26, 250)),
    *((27, 300), (28, 350), (29, 410), (30, 470)),
)
DRUM_TO: Table = ((25, 1000), (26, 800), (27, 640), (28, 560), (29, 500), (30, 470))
DRUM_SOFT = 70
# How much closer its ends are, and how fast it turns.
DRUM_BENDS, DRUM_MOST, DRUM_TURNS = 75, 160, 9
# The thin lines in its middle stay there.
MIDDLE_LINES = 10.0
DRUM_OUT = 1300
DRUM_MIST = 9

# --- The logo on the front, and the other side with the scorer ---
LOGO, LOGO_ROOM, LOGO_FRONT = (-545, -7), (186, 142), 32
LOGO_COMES: Table = ((26, 0), (28, 1))
# It is so high and at most so wide, and the sign cuts it off.
LARGE_LOGO, LARGE_LOGO_ROOM = (373, 0), (400, 238)
FIRST = Letters(20, 700, 84, 0, 40, 468, 0.1)
LAST = Letters(82, 700, 26, 0, 144, 478, 0.045)
NAME_LEFT, NAME_ROOM = -355, 500
# Their feet. There is no label with a position below them, so they are a little lower
# than on TV. One name alone is in the middle.
FIRST_FOOT, LAST_FOOT, ALONE_FOOT = -37, 52, 41
# Where the last name has an accent, both make room for it.
ACCENT_UP, ACCENT_DOWN = 9, 13

# --- Light ---
# It comes up from the foot first, and then lies around the sign.
CURTAIN: Table = ((5.5, 0), (9, 0.5), (13, 0.85), (20, 1), (27, 0.85), (36, 0))
HAZE: Table = (
    *((16, 0), (24, 0.8), (36, 0.95), (60, 0.8), (67, 0.9), (74, 0.9), (100, 0.6)),
    *((154, 0.6), (161, 0)),
)
CURTAIN_HALF, CURTAIN_SOFT, CURTAIN_MOST = 560, 240, 0.8
CURTAIN_ROWS: Table = ((-172, 0), (-110, 0.3), (0, 0.72), (110, 1))
HAZE_MOST, HAZE_REACH = 0.9, 84
LIGHT_ENDS = 10

SPARKS = 46
SPARKS_FIRST, SPARKS_LAST, SPARK_LASTS = 16, 140, 16

# How dark a sign has to be for white letters, how light its edge, both in CIELAB.
SIGN_LIGHTEST, EDGE_DARKEST, EDGE_LIGHT = 47, 45, 76
# The sign is lit: so much brighter than the bar, up to this.
SIGN_GAIN, SIGN_BRIGHT = 1.8, 220
LIGHT_GAIN, LIGHT_BRIGHT = 2.6, 250

# What is slow is drawn ahead, in each picture until this many seconds are over. The
# other side of the sign waits until the drum is gone, which takes long itself.
AHEAD_TAKES = 0.002
# So many rows at a time are painted: much faster than all at once, as the memory for
# them is used again and again.
AT_ONCE = 32
BACK_AHEAD = 31

LASTS = BAR_COMES[-1][0]


@dataclass(frozen=True)
class _Colors:
    """What the sign is painted with."""

    sign: Color
    edge: Color
    light: Color


@dataclass(frozen=True, eq=False)
class _Sheet:
    """A flat picture, whose colors are only as strong as they are solid."""

    pixels: np.ndarray
    # Where it starts on the sign, from its middle, and the size of a pixel there.
    left: float
    top: float
    across: float
    down: float
    # How many pixels at each side have all that is on it, if its middle is empty.
    rim: int | None = None


@dataclass(frozen=True)
class _Pose:
    """How something stands in space."""

    size: float
    lean: float
    row: float
    away: float

    def see(self, x: Place, y: Place, start: Place) -> np.ndarray:
        """Return the matrix that takes a flat thing to where it is seen.

        It starts at a place, and one step right and one down on it go so far in space.
        """
        c, s = cos(radians(self.lean)), sin(radians(self.lean))
        space = np.array([x, y, start]).T
        across, down, near = space
        high, near = c * down - s * near, s * down + c * near
        deep = np.array([0, 0, self.away / self.size]) - near
        return np.array(
            [
                self.away * across + MIDDLE * deep,
                self.away * high + self.row * deep,
                deep,
            ]
        )


@dataclass(frozen=True)
class _View:
    """What a picture is like, whatever is painted on it."""

    room: Room
    scale: float
    # How large the sign is, of its usual size, and the row of the bar's foot.
    fits: float
    foot: int

    @property
    def size(self) -> float:
        """How many pixels one of the sign has."""
        return round(self.scale * self.fits, 6)


class _Field:
    """The picture that is painted, with its colors as strong as they are solid."""

    def __init__(self, view: _View, ground: np.ndarray | None) -> None:
        room, size = view.room, view.size
        self.size = room.rows, room.columns
        empty = ground is None
        self.picture = np.zeros((*self.size, 4), np.uint8) if empty else ground
        self.left, self.top = room.left, room.top
        # From the plate to this picture: smaller around the middle of the bar's foot.
        self.to_pixels = np.array(
            [
                [size, 0, room.left + MIDDLE * (view.scale - size)],
                [0, size, room.top + view.foot * (1 - view.fits)],
                [0, 0, 1],
            ]
        )

    def places(self, pose: _Pose, points: np.ndarray) -> np.ndarray:
        """Return where points in space are in this picture, one in each row."""
        seen = pose.see((1, 0, 0), (0, 1, 0), (0, 0, 0))
        deep = pose.see((0, 0, 1), (0, 0, 0), (0, 0, 0))[:, :1]
        way = self.to_pixels @ np.hstack([seen[:, :2], deep, seen[:, 2:]])
        found = np.hstack([points, np.ones((len(points), 1))]) @ way.T
        return found[:, :2] / found[:, 2:]

    def stand(
        self,
        sheet: _Sheet,
        pose: _Pose,
        near: float = 0,
        *,
        opacity: float = 1,
        turned: float = 0,
        around: float = 0,
    ) -> None:
        """Lay a sheet that is parallel to the sign, so far in front of its middle.

        It can be turned so many degrees around an upright line at this place.
        """
        c, s = cos(radians(turned)), sin(radians(turned))
        out = sheet.left - around
        self.lay(
            sheet.pixels,
            pose.see(
                (sheet.across * c, 0, sheet.across * s),
                (0, sheet.down, 0),
                (around + out * c, sheet.top, near + out * s),
            ),
            opacity,
            sheet.rim,
        )

    def lay(
        self,
        pixels: np.ndarray,
        way: np.ndarray,
        opacity: float = 1,
        rim: int | None = None,
    ) -> None:
        """Lay pixels where this matrix takes them on the plate.

        Those that are further than the rim from every side are empty.
        """
        if opacity <= 0.004:
            return
        high, wide = pixels.shape[:2]
        way = self.to_pixels @ way
        across, down = _find_corners(way, 0, 0, wide, high)
        rows, columns = self.size
        x0, x1 = max(floor(across.min()), 0), min(ceil(across.max()) + 1, columns)
        y0, y1 = max(floor(down.min()), 0), min(ceil(down.max()) + 1, rows)
        if x0 >= x1 or y0 >= y1:
            return
        # Places are those of the middles of the pixels.
        way = way @ np.array([[1, 0, 0.5], [0, 1, 0.5], [0, 0, 1]])
        parts = [(x0, y0, x1, y1)]
        if rim is not None:
            across, down = _find_corners(way, rim, rim, wide - rim, high - rim)
            left, right = ceil(max(across[[0, 3]])) + 1, floor(min(across[1:3])) - 1
            top, foot = ceil(max(down[:2])) + 1, floor(min(down[2:])) - 1
            left, right = max(left, x0), min(right, x1)
            top, foot = max(top, y0), min(foot, y1)
            if left < right and top < foot:
                parts = [(x0, y0, x1, top), (x0, foot, x1, y1)]
                parts += [(x0, top, left, foot), (right, top, x1, foot)]
        for x0, y0, x1, y1 in parts:
            if x0 >= x1 or y0 >= y1:
                continue
            move = np.array([[1, 0, -x0 - 0.5], [0, 1, -y0 - 0.5], [0, 0, 1]])
            layer = cv2.warpPerspective(pixels, move @ way, (x1 - x0, y1 - y0))
            self.over(slice(y0, y1), slice(x0, x1), layer, opacity)

    def over(
        self, rows: slice, columns: slice, layer: np.ndarray, opacity: float = 1
    ) -> None:
        """Lay pixels on a part of the picture."""
        _cover(self.picture[rows, columns], layer, opacity)

    def lay_bar(
        self,
        bar: np.ndarray,
        rows: int,
        opacity: float = 1,
        mask: np.ndarray | None = None,
    ) -> None:
        """Lay a bar where it belongs, as much as a mask has of each of its columns."""
        if opacity <= 0:
            return
        top = self.top + rows - len(bar)
        bar, top = bar[max(-top, 0) :], max(top, 0)
        pixels = cv2.cvtColor(bar, cv2.COLOR_RGBA2mRGBA)
        if mask is not None:
            pixels = _times(pixels, np.repeat(mask[None], len(pixels), axis=0))
        columns = slice(self.left, self.left + bar.shape[1])
        self.over(slice(top, top + len(bar)), columns, pixels, opacity)

    def done(self) -> np.ndarray:
        """Return the picture."""
        return cv2.cvtColor(self.picture, cv2.COLOR_mRGBA2RGBA)


def _cover(below: np.ndarray, layer: np.ndarray, opacity: float = 1) -> None:
    """Lay a layer on a picture of the same size."""
    for first in range(0, len(layer), AT_ONCE):
        part, above = below[first : first + AT_ONCE], layer[first : first + AT_ONCE]
        if opacity < 1:
            above = cv2.convertScaleAbs(above, alpha=opacity)
        left = cv2.bitwise_not(cv2.extractChannel(above, 3))
        part[:] = cv2.add(_times(part, left), above)


def _times(pixels: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Return as much of a picture as a mask has of each pixel, from 0 to 255."""
    return cv2.multiply(pixels, cv2.merge([mask] * 4), scale=1 / 255)


def _find_corners(
    way: np.ndarray, left: float, top: float, right: float, foot: float
) -> tuple[np.ndarray, np.ndarray]:
    """Return where a matrix takes the corners of a rectangle: clockwise, from the
    upper left one."""
    corners = [[left, right, right, left], [top, top, foot, foot], [1, 1, 1, 1]]
    ends = way @ np.array(corners)
    return ends[0] / ends[2], ends[1] / ends[2]


def paint(scene: Scene) -> np.ndarray:
    """Return the picture at this moment."""
    now = scene.seconds * RATE
    rows = bar_rows(scene.bar, scene.width)
    view = _find_view(scene)
    if now <= 0 or now >= LASTS:
        field = _Field(view, None)
        field.lay_bar(scene.old if now <= 0 else scene.new, rows)
        return field.done()
    colors = find_colors(scene)
    _prepare(scene, view, colors, now)
    field = _Field(view, _light_up(view, colors.light, now))
    if now < BAR_OPENS[-1][0]:
        field.lay_bar(scene.old, rows, mask=_open_bar(scene, at(BAR_OPENS, now)))
    field.lay_bar(scene.new, rows, at(BAR_COMES, now))
    if SIGN_COMES[0][0] < now < SIZES[-1][0]:
        _lay_sign(field, scene, view, colors, now)
        _draw_sparks(field, view.size, colors, now)
    return field.done()


def _find_view(scene: Scene) -> _View:
    """Return what the picture is like."""
    foot = bar_rows(scene.bar, scene.width) - 1
    return _View(scene.room, scene.scale, find_fit(scene), foot)


def _prepare(scene: Scene, view: _View, colors: _Colors, now: float) -> None:
    """Draw ahead of time what later pictures need, a little in each picture."""
    started = perf_counter()
    for draw in _list_parts(scene, view, colors, now):
        # What is there already takes no time.
        draw()
        if perf_counter() - started > AHEAD_TAKES:
            return


def _list_parts(
    scene: Scene, view: _View, colors: _Colors, now: float
) -> Iterator[Callable[[], object]]:
    """Return what draws all that is slow, in the order in which it is needed."""
    size, emblem = view.size, scene.emblem
    yield partial(_draw_curtain, view, colors.light)
    yield partial(_draw_plate, size, colors.sign, 0)
    yield partial(_draw_rim, size, colors.edge)
    yield partial(_draw_haze, view, colors.light)
    for number in range(len(WORD)):
        yield partial(_write_word, size, number)
        yield partial(_draw_letter, size, number)
    yield partial(_draw_word, size)
    yield partial(_draw_shadow, size)
    if emblem is not None:
        yield partial(_draw_logo, size, emblem, *LOGO, *LOGO_ROOM)
    name = find_name(scene)
    if now < BACK_AHEAD or name == ("", ""):
        return
    yield partial(_draw_plate, size, colors.sign, 1)
    if emblem is not None:
        yield partial(_draw_logo, size, emblem, *LARGE_LOGO, *LARGE_LOGO_ROOM)
    for line in _place_name(name, emblem is not None):
        for letter, letters, place in line:
            yield partial(_write_letter, size, letter, letters, place)
    yield partial(_draw_back, size, colors, name, emblem)


def find_name(scene: Scene) -> tuple[str, str]:
    """Return the scorer's first and last name as they are written.

    One name alone is the last one. Both are empty if none is known.
    """
    scorer = scene.touchdown
    first, last = (
        " ".join(each.upper().split()) for each in (scorer.first_name, scorer.last_name)
    )
    return (first, last) if last else ("", first)


def find_fit(scene: Scene) -> float:
    """Return how large the sign can be, of its usual size.

    A large bar is almost as wide as the picture, so there it has less room than on TV.
    """
    room, scale = scene.room, scene.scale
    middle = room.left + MIDDLE * scale
    left = SIGN_WIDE / 2 if scene.emblem is None else LOGO_ROOM[0] / 2 - LOGO[0]
    # What is at its foot is a little closer, and so larger.
    left, right = ((each + 12) * 1.07 for each in (left, SIGN_WIDE / 2))
    return min(middle / (left * scale), (room.columns - middle) / (right * scale), 1)


def _find_growth(scene: Scene) -> float:
    """Return how much closer the sign comes before it is at rest, of TV's way.

    It is never wider than the picture, which has less room for it than TV's.
    """
    room, fits = scene.room, scene.scale * find_fit(scene)
    middle = room.left + MIDDLE * scene.scale
    most = 2 * min(middle, room.columns - middle) / (SIGN_WIDE * fits)
    largest = max(size for when, size in SIZES if when < TURNS_OVER[0][0])
    return min(max((most - 1) / (largest - 1), 0), 1)


def find_colors(scene: Scene) -> _Colors:
    """Return what the sign is painted with for the team that scored."""
    return _pick_colors(scene.paint.color, scene.pair.alternate)


@lru_cache(maxsize=64)
def _pick_colors(own: Color, other: Color) -> _Colors:
    """Return the colors of a sign for a team with these two."""
    sign = _brighten(own, SIGN_GAIN, SIGN_BRIGHT)
    while to_lab(sign)[0] > SIGN_LIGHTEST:
        sign = _mix(sign, (0, 0, 0), 0.04)
    edge = _brighten(other, 2, 246)
    if are_alike(own, other) or are_alike(sign, edge):
        edge = WHITE
    elif to_lab(edge)[0] < EDGE_DARKEST:
        while to_lab(edge)[0] < EDGE_LIGHT:
            edge = _mix(edge, (255, 255, 255), 0.05)
    return _Colors(sign, edge, _brighten(own, LIGHT_GAIN, LIGHT_BRIGHT))


def _brighten(color: Color, most: float, until: float) -> Color:
    """Return a color so many times as bright, but not brighter than this."""
    return _mix((0, 0, 0), color, max(min(most, until / max(*color, 1)), 1))


def _mix(one: Color, other: Color, share: float) -> Color:
    """Return a color that has so much of the other one."""
    red, green, blue = (
        min(round(a + (b - a) * share), 255) for a, b in zip(one, other, strict=True)
    )
    return red, green, blue


def _open_bar(scene: Scene, wide: float) -> np.ndarray:
    """Return how much is left of each column of the bar that is open so far."""
    columns = scene.old.shape[1]
    away = np.abs((np.arange(columns) + 0.5) / scene.scale - MIDDLE) - wide
    return _to_bytes(away / BAR_SOFT + 0.5)


def _to_bytes(shares: np.ndarray) -> np.ndarray:
    """Return shares from 0 to 1 as whole numbers up to 255."""
    return (shares * 255 + 0.5).clip(0, 255).astype(np.uint8)


# --- Light and sparks ---


def _light_up(view: _View, color: Color, now: float) -> np.ndarray | None:
    """Return a picture with the light, on which the rest is painted, or None."""
    # It is never quite still.
    first, second = at(CURTAIN, now), at(HAZE, now) * (1 + 0.05 * sin(now / 9))
    if first <= 0:
        if second <= 0:
            return None
        return cv2.convertScaleAbs(_draw_haze(view, color), alpha=second)
    curtain = _draw_curtain(view, color)
    if second <= 0:
        return cv2.convertScaleAbs(curtain, alpha=first)
    return cv2.addWeighted(curtain, first, _draw_haze(view, color), second, 0)


def _find_places(view: _View) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return how far each column is from the middle, each row, and how light it is.

    The light goes out just above the foot of the picture.
    """
    room, scale = view.room, view.scale
    across = (np.arange(room.columns) + 0.5 - room.left) / scale - MIDDLE
    down = (np.arange(room.rows) + 0.5 - room.top) / scale
    return across, down, ((down[-1] - down) / LIGHT_ENDS).clip(0, 1)


@lru_cache(maxsize=1)
def _draw_curtain(view: _View, color: Color) -> np.ndarray:
    """Return the light from the foot."""
    across, down, ends = _find_places(view)
    sides = (CURTAIN_HALF + CURTAIN_SOFT / 2 - np.abs(across)) / CURTAIN_SOFT
    # Faint beams in it, which are the same each time.
    beams = np.random.default_rng(7).uniform(0.78, 1, 90)
    sides = sides.clip(0, 1) * np.interp(across, np.linspace(-620, 620, 90), beams)
    rows = along(CURTAIN_ROWS, down) * ends * CURTAIN_MOST
    rows, sides = (each.astype(np.float32) for each in (rows, sides))
    pale = _mix(color, (255, 255, 255), 0.18)
    return np.concatenate([_tint(part[:, None] * sides, pale) for part in _split(rows)])


@lru_cache(maxsize=1)
def _draw_haze(view: _View, color: Color) -> np.ndarray:
    """Return the light around the sign."""
    (across, down, ends), fits = _find_places(view), view.fits
    row = FOOT + (at(ROWS, TURNS_OVER[0][0]) - FOOT) * fits
    beside = np.maximum(np.abs(across) - SIGN_WIDE / 2 * fits + 20, 0) / HAZE_REACH
    above = np.maximum(np.abs(down - row) - SIGN_HIGH / 2 * fits + 20, 0) / HAZE_REACH
    rest = ((down + RISE) / 30).clip(0, 1) * ends * HAZE_MOST
    beside, above, rest = (each.astype(np.float32) for each in (beside, above, rest))
    pale = _mix(color, (255, 255, 255), 0.08)
    parts = []
    for some, light in zip(_split(above), _split(rest), strict=True):
        # How far away to the power of 1.5, from its square.
        away = cv2.pow(beside * beside + (some * some)[:, None], 0.75)
        parts.append(_tint(cv2.exp(-away) * light[:, None], pale))
    return np.concatenate(parts)


def _split(rows: np.ndarray) -> list[np.ndarray]:
    """Return rows in parts that are painted one after the other."""
    return [rows[each : each + AT_ONCE] for each in range(0, len(rows), AT_ONCE)]


def _tint(shares: np.ndarray, color: Color) -> np.ndarray:
    """Return a picture in a color that is so solid."""
    shades = [cv2.convertScaleAbs(shares, alpha=each) for each in (*color, 255)]
    return cv2.merge(shades)


@lru_cache(maxsize=1)
def _throw_sparks() -> np.ndarray:
    """Return the sparks: when each flies off, from where, how fast and for how long."""
    chance = np.random.default_rng(11)
    starts = SPARKS_FIRST + (SPARKS_LAST - SPARKS_FIRST) * np.sort(
        chance.uniform(0, 1, SPARKS) ** 2.2
    )
    sides = np.where(chance.uniform(0, 1, SPARKS) < 0.65, -1, 1)
    across = sides * chance.uniform(430, 640, SPARKS)
    return np.stack(
        [
            starts,
            across,
            chance.uniform(-60, 70, SPARKS),
            sides * chance.uniform(0.5, 4.5, SPARKS),
            chance.uniform(-7, -2, SPARKS),
            chance.uniform(0.6, 1.4, SPARKS) * SPARK_LASTS,
        ],
        axis=1,
    )


def _draw_sparks(field: _Field, size: float, colors: _Colors, now: float) -> None:
    """Draw the sparks that are in the air."""
    color = _mix(colors.edge, (255, 150, 40), 0.5)
    thick = max(round(1.6 * size), 1)
    for starts, x, y, right, down, lasts in _throw_sparks():
        age = now - starts
        if not 0 < age < lasts:
            continue
        # They fall a little after a while.
        place = np.array([x + right * age, y + down * age + 0.12 * age**2, 1])
        way = np.array([right, down + 0.24 * age, 0])
        place[0] += MIDDLE
        ends = (field.to_pixels @ np.stack([place, place + way * 1.4]).T)[:2].T
        solid = min((1 - age / lasts) * 2, 1)
        one, other = (tuple(int(each * 16) for each in end) for end in ends)
        ink = tuple(each * solid for each in (*color, 255))
        cv2.line(field.picture, one, other, ink, thick, cv2.LINE_AA, 4)


# --- The sign ---


@dataclass(frozen=True, eq=False)
class _Sign:
    """The parts of a sign."""

    front: _Sheet
    rim: _Sheet
    # Its walls, from the back to the front.
    outside: _Sheet
    inside: _Sheet
    white: _Sheet
    # As large as the sign: the light that flashes on it.
    flash: _Sheet


def _lay_sign(
    field: _Field, scene: Scene, view: _View, colors: _Colors, now: float
) -> None:
    """Lay the sign as it stands now, and what is on it."""
    name = find_name(scene)
    turns = name != ("", "") and now > TURNS_OVER[0][0]
    if RESTS <= now < LEAVES and not turns:
        # Nothing of it moves, and so it is drawn only once.
        left, top, whole = _draw_rest(view, colors, scene.emblem)
        high, wide = whole.shape[:2]
        field.over(slice(top, top + high), slice(left, left + wide), whole)
        return
    lean = at(TURNS_OVER, now) if turns else at(LEANS, now)
    away = at(AWAY, now) if turns else AWAY[0][1]
    size = at(SIZES, now)
    if size > 1:
        size = 1 + (size - 1) * _find_growth(scene)
    if lean <= 90:
        pose = _Pose(size, lean, at(ROWS, now), away)
        flash = at(FLASHES, now) if turns else 0
        _lay_front(field, view.size, colors, scene.emblem, pose, now, flash)
        return
    pose = _Pose(size, lean - 180, at(ROWS, now), away)
    sign = _draw_sign(view.size, colors)
    flash = at(FLASH_ENDS, now)
    plate = _draw_back(view.size, colors, name, scene.emblem)
    _lay_box(field, sign, plate, pose, SIGN_THICK / 2, flash)
    field.stand(sign.flash, pose, SIGN_THICK / 2, opacity=flash)


@lru_cache(maxsize=1)
def _draw_rest(
    view: _View, colors: _Colors, emblem: str | None
) -> tuple[int, int, np.ndarray]:
    """Return the sign with TOUCHDOWN at rest, and the column and row it starts in."""
    field = _Field(view, None)
    pose = _Pose(at(SIZES, RESTS), at(LEANS, RESTS), at(ROWS, RESTS), AWAY[0][1])
    _lay_front(field, view.size, colors, emblem, pose, RESTS, 0)
    left, top, wide, high = cv2.boundingRect(cv2.extractChannel(field.picture, 3))
    return left, top, field.picture[top : top + high, left : left + wide].copy()


def _lay_front(
    field: _Field,
    size: float,
    colors: _Colors,
    emblem: str | None,
    pose: _Pose,
    now: float,
    flash: float,
) -> None:
    """Lay the sign with its front: the logo and TOUCHDOWN."""
    sign, half = _draw_sign(size, colors), at(THICK, now) / 2
    _lay_box(field, sign, sign.front, pose, half, flash, at(SIGN_COMES, now))
    if emblem is not None:
        logo = _draw_logo(size, emblem, *LOGO, *LOGO_ROOM)
        field.stand(logo, pose, LOGO_FRONT, opacity=at(LOGO_COMES, now))
    if pose.lean < 80:
        _lay_word(field, size, colors, pose, now)
    field.stand(sign.flash, pose, half, opacity=flash)


def _lay_box(
    field: _Field,
    sign: _Sign,
    plate: _Sheet,
    pose: _Pose,
    half: float,
    flash: float,
    opacity: float = 1,
) -> None:
    """Lay a sign without what stands out from it. It is twice this half thick."""
    is_open = abs(pose.lean) < 88
    if is_open:
        field.stand(plate, pose, opacity=opacity)
    # Its foot is seen from outside and its top from inside, or the other way round.
    outer = SIGN_HIGH / 2 if pose.lean > 0 else -SIGN_HIGH / 2
    _lay_wall(field, sign.inside, pose, -outer, 0, half, opacity)
    _lay_wall(field, sign.outside, pose, outer, -half, half, opacity)
    if flash:
        _lay_wall(field, sign.white, pose, outer, -half, half, flash)
    if is_open:
        field.stand(sign.rim, pose, half, opacity=opacity)


def _lay_wall(
    field: _Field,
    sheet: _Sheet,
    pose: _Pose,
    row: float,
    back: float,
    front: float,
    opacity: float,
) -> None:
    """Lay one of the sign's two long walls, from its back to its front."""
    deep = (front - back) / len(sheet.pixels)
    way = pose.see((sheet.across, 0, 0), (0, 0, deep), (sheet.left, row, back))
    field.lay(sheet.pixels, way, opacity)


@lru_cache(maxsize=2)
def _draw_sign(size: float, colors: _Colors) -> _Sign:
    """Return the parts of a sign in the colors of a team."""
    front = _draw_plate(size, colors.sign, 0)
    inside = cv2.extractChannel(front, 3)
    return _Sign(
        front=_as_sheet(front, size),
        rim=_draw_rim(size, colors.edge),
        outside=_as_wall(
            [
                (_mix(colors.sign, (255, 255, 255), 0.75), 0.9),
                (_mix(colors.sign, (0, 0, 0), 0.35), 0.85),
                (colors.sign, 0.8),
                (_mix(colors.sign, (255, 255, 255), 0.25), 0.8),
                (colors.edge, 1),
                (_mix(colors.edge, (255, 255, 255), 0.55), 1),
                (_mix(colors.edge, (255, 255, 255), 0.35), 1),
                (_mix(colors.edge, (120, 50, 0), 0.25), 1),
            ]
        ),
        inside=_as_wall(
            [
                (_mix(colors.sign, (0, 0, 0), 0.3), 0.9),
                (_mix(colors.edge, (255, 255, 255), 0.6), 0.9),
                (_mix(colors.edge, (255, 255, 255), 0.8), 0.95),
            ]
        ),
        white=_as_wall([((250, 244, 232), 0.9)] * 2),
        flash=_as_sheet(cv2.merge([inside] * 4), size),
    )


@lru_cache(maxsize=2)
def _draw_rim(size: float, color: Color) -> _Sheet:
    """Return the edge of a sign."""
    bright = _mix(color, (255, 255, 255), 0.18)

    def paint_rows(away: np.ndarray, _: np.ndarray, down: np.ndarray) -> np.ndarray:
        line = _to_solid(-away * size) * _to_solid((away + RIM) * size)
        # A bright line in its middle, and it is darker on both sides of that.
        light = np.minimum(np.abs(away + RIM / 2) / (RIM / 2), 1)
        light = (1 - 0.32 * light * light) * (0.98 - 0.08 * down) * line
        shades = [cv2.convertScaleAbs(light, alpha=each) for each in bright]
        return cv2.merge([*shades, cv2.convertScaleAbs(line, alpha=255)])

    # Where the line ends inside the round corners, and one pixel more.
    rim = ceil(SIGN_ROUND * size) + 2
    return replace(_as_sheet(_paint_side(size, paint_rows), size), rim=rim)


def _to_solid(inside: np.ndarray) -> np.ndarray:
    """Return how solid pixels are that are so far inside an edge, from 0 to 1."""
    return (inside + 0.5).clip(0, 1)


def _paint_side(
    size: float, paint_rows: Callable[[np.ndarray, np.ndarray, np.ndarray], np.ndarray]
) -> np.ndarray:
    """Return a picture as large as a side of the sign, which is painted in rows.

    For some rows it gets how far each pixel is from the edge, below 0 inside, where
    the columns are on the sign, and where the rows are, from -1 to 1.
    """
    wide, high = round(SIGN_WIDE * size) + 2, round(SIGN_HIGH * size) + 2
    across = (np.arange(wide) + 0.5 - wide / 2) / size
    down = np.abs(np.arange(high) + 0.5 - high / 2) / size - SIGN_HIGH / 2
    x = (np.abs(across) - SIGN_WIDE / 2 + SIGN_ROUND).astype(np.float32)[None]
    y = (down + SIGN_ROUND).astype(np.float32)[:, None]
    shares = np.linspace(-1, 1, high, dtype=np.float32)[:, None]
    columns = np.flatnonzero(x[0] > 0)
    picture = np.empty((high, wide, 4), np.uint8)
    for first in range(0, high, AT_ONCE):
        rows = slice(first, first + AT_ONCE)
        away = np.maximum(x, y[rows])
        # Only the corners are round.
        corner = np.hypot(x[:, columns], np.maximum(y[rows], 0))
        away[:, columns] = np.where(y[rows] > 0, corner, away[:, columns])
        picture[rows] = paint_rows(away - SIGN_ROUND, across, shares[rows])
    return picture


def _as_sheet(pixels: np.ndarray, size: float) -> _Sheet:
    """Return a picture that has its middle in the middle of the sign."""
    high, wide = pixels.shape[:2]
    return _Sheet(pixels, -wide / 2 / size, -high / 2 / size, 1 / size, 1 / size)


def _as_wall(bands: list[tuple[Color, float]]) -> _Sheet:
    """Return a wall with bands in these colors, and how solid each is."""
    rows = [[*(each * solid for each in color), 255 * solid] for color, solid in bands]
    pixels = np.repeat(np.array(rows, np.float32)[:, None], 8, axis=1)
    pixels = np.repeat(pixels, 4, axis=0).round().astype(np.uint8)
    wide = SIGN_WIDE - SIGN_ROUND
    return _Sheet(pixels, -wide / 2, 0, wide / 8, 1)


@lru_cache(maxsize=3)
def _draw_plate(size: float, color: Color, side: int) -> np.ndarray:
    """Return the ground of one side: glass with fine ribs, lit unevenly."""
    chance = np.random.default_rng(3 + side)
    streaks = chance.uniform(0, 1, 130)

    def paint_rows(
        away: np.ndarray, across: np.ndarray, down: np.ndarray
    ) -> np.ndarray:
        streaked = np.interp(across, np.linspace(-560, 560, 130), streaks)
        ribs = 0.05 + 0.05 * np.cos(across * 2 * np.pi / 5.6)
        if side == 0:
            # The right end is the brightest, and it is dark behind the word's foot.
            light = along(FRONT_LIGHT, across)
            middle = np.exp(-(((across + 120) / 300) ** 2))
            dark = middle * (0.35 + 0.5 * streaked)
        else:
            light = along(BACK_LIGHT, across)
            dark = 0.12 + 0.25 * streaked
        light, dark, ribs = (each.astype(np.float32) for each in (light, dark, ribs))
        level = (light - 0.06 * down) * (1 - (0.5 + 0.5 * down) * dark) - ribs
        # Darker along its edge, which stands before it.
        level *= 0.45 + 0.55 * (-(away + RIM) / 9).clip(0, 1)
        solid = _to_solid(-away * size)
        glow = ((level - 0.95) * 90).clip(0, 40) * solid
        level *= solid
        # Nothing is below 0, and too much is cut off.
        shades = [np.maximum(level * each + glow, 0) for each in color]
        solid = cv2.convertScaleAbs(solid, alpha=255)
        return cv2.merge([*(cv2.convertScaleAbs(each) for each in shades), solid])

    return _paint_side(size, paint_rows)


@lru_cache(maxsize=2)
def _draw_back(
    size: float, colors: _Colors, name: tuple[str, str], emblem: str | None
) -> _Sheet:
    """Return the sign's other side, with the scorer and the large logo."""
    plate = _draw_plate(size, colors.sign, 1).copy()
    high, wide = plate.shape[:2]
    inside = cv2.extractChannel(plate, 3)
    if emblem is not None:
        logo = _draw_logo(size, emblem, *LARGE_LOGO, *LARGE_LOGO_ROOM)
        x, y = logo.left * size + wide / 2, logo.top * size + high / 2
        _put(plate, logo.pixels, x, y, inside)
    for line in _place_name(name, emblem is not None):
        whole = _join([_write_letter(size, *each) for each in line], ceil(8 * size) + 1)
        shadow = cv2.GaussianBlur(whole.solid, (0, 0), max(2.5 * size, 0.3))
        shade = np.zeros_like(shadow)
        shadow = cv2.merge([shade] * 3 + [cv2.convertScaleAbs(shadow, alpha=0.6)])
        white = [cv2.convertScaleAbs(whole.solid, alpha=each / 255) for each in WHITE]
        for pixels in shadow, cv2.merge([*white, whole.solid]):
            _put(plate, pixels, whole.left + wide / 2, whole.top + high / 2, inside)
    return _as_sheet(plate, size)


@lru_cache(maxsize=2)
def _place_name(
    name: tuple[str, str], has_logo: bool
) -> tuple[tuple[tuple[str, Letters, Point], ...], ...]:
    """Return each letter of each part of a name, its looks and where it starts."""
    first, last = name
    parts = unicodedata.normalize("NFD", last)
    accent = any(unicodedata.combining(each) for each in parts)
    lines = [(last, LAST, (LAST_FOOT if first else ALONE_FOOT) + ACCENT_DOWN * accent)]
    if first:
        lines.append((first, FIRST, FIRST_FOOT - ACCENT_UP * accent))
    room = NAME_ROOM if has_logo else SIGN_WIDE / 2 - NAME_LEFT - 50
    placed = []
    for text, letters, foot in lines:
        # One that is too long is written smaller, around the same middle height.
        part = min(room / text_width(text, letters), 1)
        foot -= letters.height * (1 - part) / 2
        smaller = replace(letters, height=letters.height * part)
        gap = letters.gap * letters.height
        ends = range(1, len(text))
        starts = [0, *(text_width(text[:end], letters) + gap for end in ends)]
        placed.append(
            tuple(
                (letter, smaller, (NAME_LEFT + start * part, foot))
                for letter, start in zip(text, starts, strict=True)
                if letter != " "
            )
        )
    return tuple(placed)


def _put(
    below: np.ndarray, pixels: np.ndarray, left: float, top: float, inside: np.ndarray
) -> None:
    """Lay pixels on a side of the sign, without what is beyond it."""
    x, y = round(left), round(top)
    rows, columns = below.shape[:2]
    high, wide = pixels.shape[:2]
    y0, y1, x0, x1 = max(y, 0), min(y + high, rows), max(x, 0), min(x + wide, columns)
    if y0 >= y1 or x0 >= x1:
        return
    layer = pixels[y0 - y : y1 - y, x0 - x : x1 - x]
    _cover(below[y0:y1, x0:x1], _times(layer, inside[y0:y1, x0:x1]))


@lru_cache(maxsize=4)
def _draw_logo(
    size: float, name: str, x: float, y: float, wide: float, high: float
) -> _Sheet:
    """Return a logo or helmet with its middle here, as large as its room allows."""
    logo = _soften(name)
    box = logo.getbbox()
    logo = logo.crop(box) if box else logo
    part = min(wide * size / logo.width, high * size / logo.height)
    pixels = max(round(logo.width * part), 1), max(round(logo.height * part), 1)
    solid = np.asarray(logo.convert("RGBa").resize(pixels, Image.Resampling.BICUBIC))
    solid = np.pad(solid, ((1, 1), (1, 1), (0, 0)))
    left, top = x - solid.shape[1] / 2 / size, y - solid.shape[0] / 2 / size
    return _Sheet(solid, left, top, 1 / size, 1 / size)


# --- TOUCHDOWN ---


@dataclass(frozen=True, eq=False)
class _Shape:
    """How solid each pixel of something written is, and the pixel where it starts."""

    solid: np.ndarray
    left: int
    top: int


@dataclass(frozen=True, eq=False)
class _Letter:
    """A thick letter: its front, its gray sides, and where its middle is."""

    front: _Sheet
    sides: _Sheet
    middle: float
    settles: float


@lru_cache(maxsize=48)
def _write_letter(size: float, letter: str, letters: Letters, place: Point) -> _Shape:
    """Return a letter that starts at this place, without the empty pixels around it."""
    patch = write_once(size, letter, letters, place, WHITE, before=0)
    solid = cv2.convertScaleAbs(patch.pixels[..., 3])
    x, y, wide, high = cv2.boundingRect(solid)
    solid = solid[y : y + high, x : x + wide].copy()
    return _Shape(solid, patch.left + x, patch.top + y)


def _join(shapes: list[_Shape], around: int) -> _Shape:
    """Return letters in one picture, with so many empty pixels around them."""
    left = min(each.left for each in shapes) - around
    top = min(each.top for each in shapes) - around
    right = max(each.left + each.solid.shape[1] for each in shapes) + around
    foot = max(each.top + each.solid.shape[0] for each in shapes) + around
    whole = np.zeros((foot - top, right - left), np.uint8)
    for each in shapes:
        high, wide = each.solid.shape
        y, x = each.top - top, each.left - left
        part = whole[y : y + high, x : x + wide]
        np.maximum(part, each.solid, out=part)
    return _Shape(whole, left, top)


@lru_cache(maxsize=1)
def _place_word() -> tuple[tuple[str, float, float], ...]:
    """Return each letter of TOUCHDOWN, where it starts and how wide it is."""
    widths = [text_width(letter, WORD_LETTERS) for letter in WORD]
    gap = (WORD_WIDE - sum(widths)) / (len(WORD) - 1)
    placed, x = [], WORD_PLACE[0] - WORD_WIDE / 2
    for letter, wide in zip(WORD, widths, strict=True):
        placed.append((letter, x, wide))
        x += wide + gap
    return tuple(placed)


def _write_word(size: float, number: int) -> _Shape:
    """Return the shape of one letter of TOUCHDOWN."""
    letter, x, _ = _place_word()[number]
    place = x, WORD_PLACE[1] + WORD_HIGH / 2
    return _write_letter(size, letter, WORD_LETTERS, place)


@lru_cache(maxsize=2 * len(WORD))
def _draw_letter(size: float, number: int) -> _Letter:
    """Return one letter of TOUCHDOWN."""
    _, x, wide = _place_word()[number]
    middle = x + wide / 2
    settles = at(SETTLES, abs(middle - WORD_PLACE[0]))
    return _Letter(*_carve([_write_word(size, number)], size), middle, settles)


@lru_cache(maxsize=2)
def _draw_word(size: float) -> tuple[_Sheet, _Sheet]:
    """Return the front and the sides of all of TOUCHDOWN, which is faster to lay."""
    return _carve([_write_word(size, number) for number in range(len(WORD))], size)


@lru_cache(maxsize=2)
def _draw_shadow(size: float) -> _Sheet:
    """Return the shadow of TOUCHDOWN on the sign."""
    shapes = [_write_word(size, number) for number in range(len(WORD))]
    whole = _join(shapes, ceil(14 * size))
    shape = cv2.GaussianBlur(whole.solid, (0, 0), max(5 * size, 0.3))
    none = np.zeros_like(shape)
    pixels = cv2.merge([none, none, none, cv2.convertScaleAbs(shape, alpha=0.7)])
    return _Sheet(pixels, whole.left / size, whole.top / size, 1 / size, 1 / size)


def _carve(shapes: list[_Shape], size: float) -> tuple[_Sheet, _Sheet]:
    """Return the front of letters, with edges that catch the light, and their sides."""
    whole = _join(shapes, ceil(6 * size) + 2)
    shape = whole.solid.astype(np.float32) * np.float32(1 / 255)
    soft = cv2.GaussianBlur(shape, (0, 0), max(1.6 * size, 0.3))
    step = max(round(1.5 * size), 1)
    # Light comes from above on the left, and is a little weaker further down.
    slope = soft - np.roll(soft, (-step, -step), (0, 1))
    down = (np.arange(len(shape)) + 0.5 + whole.top) / size - WORD_PLACE[1]
    rows = (0.97 - 0.06 * down / (2 * WORD_HIGH)).astype(np.float32)[:, None]
    light = (0.915 * rows + slope * 0.2).clip(0.62, 1)
    face = cv2.convertScaleAbs(light * shape, alpha=255)
    side = cv2.convertScaleAbs(shape * rows, alpha=0.76 * 255)
    # No more than the letters themselves, as all that is empty takes time.
    inner = slice(ceil(6 * size) + 1, -ceil(6 * size) - 1)
    place = (whole.left + inner.start) / size, (whole.top + inner.start) / size
    front, sides = (
        cv2.merge([each, each, each, whole.solid])[inner, inner].copy()
        for each in (face, side)
    )
    return _Sheet(front, *place, 1 / size, 1 / size), _Sheet(
        sides, *place, 1 / size, 1 / size
    )


def _lay_word(
    field: _Field, size: float, colors: _Colors, sign: _Pose, now: float
) -> None:
    """Lay TOUCHDOWN on the sign: first as a drum that turns, and then at rest."""
    drum = at(DRUM_COMES, now)
    if drum <= 0:
        return
    larger = at(WORD_SIZES, now)
    row = sign.row + at(WORD_DOWN, now) * sign.size
    pose = replace(sign, size=sign.size * larger, row=row)
    if now < DRUM_FROM[-1][0]:
        _lay_drum(field, colors, pose, now, drum)
    if now >= SETTLES[-1][1]:
        front, sides = _draw_word(size)
        field.stand(_draw_shadow(size), pose, 1)
        for near in (WORD_BACK + 2, WORD_BACK + 9):
            field.stand(sides, pose, near)
        field.stand(front, pose, WORD_FRONT)
        return
    there = at(WORD_COMES, now)
    # Those further out are closer, and lie on the others.
    word = [_draw_letter(size, number) for number in range(len(WORD))]
    for letter in sorted(word, key=lambda each: abs(each.middle)):
        _lay_letter(field, letter, pose, now, there)


def _lay_letter(
    field: _Field, letter: _Letter, pose: _Pose, now: float, there: float
) -> None:
    """Lay a letter that may still move."""
    early = max(letter.settles - now, 0)
    opacity = there * min(max((LETTER_FIRST - early) / LETTER_TAKES, 0), 1)
    if opacity <= 0:
        return
    side = 1 if letter.middle > WORD_PLACE[0] else -1
    turned = min(early * SPINS, SPINS_MOST) * side
    out = letter.middle * (1 + SPREADS * early)
    bend = DRUM_BENDS * (out / 560) ** 2 * min(early / 8, 1)
    layers: list[tuple[_Sheet, float]] = [(letter.front, WORD_FRONT)]
    if opacity == 1:
        layers.insert(0, (letter.sides, (WORD_BACK + WORD_FRONT) / 2))
    for sheet, near in layers:
        moved = replace(sheet, left=sheet.left - letter.middle + out)
        near += bend
        field.stand(moved, pose, near, opacity=opacity, turned=turned, around=out)


@lru_cache(maxsize=1)
def _cut_drum() -> tuple[tuple[float, float, float, float], ...]:
    """Return the drum's other sides: from where to where each goes, and its shade.

    The last number is how much of it is the color of the sign. Below 0 it is white,
    and something dark is mirrored in it.
    """
    chance = np.random.default_rng(5)
    sides = [(0.0, 4.0, 0.95, 1.0), (4.0, 7.0, 0.97, 0.0), (7.0, 10.0, 0.9, 1.0)]
    out = MIDDLE_LINES
    while out < DRUM_OUT:
        wide = float(chance.uniform(9, 46))
        sides.append((out, out + wide, float(chance.uniform(0.92, 1)), 0.0))
        out += wide
        kind = chance.uniform()
        if kind < 0.45:
            # Two gaps between letters, through which the sign is seen.
            for _ in range(2):
                sides.append((out, out + 6, 0.8, 1.0))
                sides.append((out + 6, out + 15, 0.97, 0.0))
                out += 15
        elif kind < 0.6:
            sides.append((out, out + 44, 0.97, -1.0))
            out += 44
    return tuple(sides)


def _lay_drum(
    field: _Field, colors: _Colors, pose: _Pose, now: float, opacity: float
) -> None:
    """Lay the sides of the letters that turn by, from the settled letters outward."""
    first, last = at(DRUM_FROM, now), at(DRUM_TO, now)
    turned = max(DRUM_TO[0][0] - now, 0) * DRUM_TURNS
    spots, inks, mirrors = [], [], []
    half = WORD_HIGH / 2
    sides = _cut_drum()
    if turned:
        # What has turned away from the middle leaves a white side there.
        sides = (*sides, (MIDDLE_LINES - turned, MIDDLE_LINES, 0.97, 0.0))
    for start, end, shade, tint in sides:
        by = 0 if end <= MIDDLE_LINES and start >= 0 else turned
        one, other = start + by, end + by
        solid = min((other - first) / DRUM_SOFT, 1) if first else 1.0
        if solid <= 0 or one > last:
            continue
        solid *= opacity
        ink = [
            shade * (250 + (each - 250) * max(tint, 0)) * solid for each in colors.sign
        ]
        for side in (-1, 1):
            for x in (one, other):
                near = WORD_FRONT + min(DRUM_BENDS * (x / 560) ** 2, DRUM_MOST)
                across = WORD_PLACE[0] + side * x
                spots += [(across, -half, near), (across, half, near)]
            inks.append((*ink, 255 * solid))
            mirrors.append(tint < 0)
    if not spots:
        return
    places = field.places(pose, np.array(spots)).reshape(-1, 4, 2)
    rows, columns = field.size
    y0 = min(max(floor(places[..., 1].min()) - 2, 0), rows)
    y1 = min(max(ceil(places[..., 1].max()) + 2, 0), rows)
    if y1 <= y0:
        return
    layer = np.zeros((y1 - y0, columns, 4), np.uint8)
    places[..., 1] -= y0
    corners = (places[:, [0, 2, 3, 1]].clip(-4000, 8000) * 16).round()
    corners = np.ascontiguousarray(corners, np.int32)
    for corner, ink in zip(corners, inks, strict=True):
        cv2.fillConvexPoly(layer, corner, ink, cv2.LINE_8, 4)
    mist = max(round(DRUM_MIST * field.to_pixels[0, 0]), 1)
    # Its middle is empty once the first letters stand still.
    ends = [
        (floor(each.min()) - mist, ceil(each.max()) + mist)
        for each in (places[0::2, :, 0], places[1::2, :, 0])
    ]
    if ends[0][1] >= ends[1][0]:
        ends = [(ends[0][0], ends[1][1])]
    for start, end in ends:
        part = slice(max(start, 0), min(max(end, 0), columns))
        if part.start < part.stop:
            layer[:, part] = cv2.blur(layer[:, part], (mist, 1))
    for place, dark in zip(places, mirrors, strict=True):
        if dark:
            _mirror(layer, place, colors.sign)
    for start, end in ends:
        part = slice(max(start, 0), min(max(end, 0), columns))
        if part.start < part.stop:
            field.over(slice(y0, y1), part, layer[:, part])


def _mirror(layer: np.ndarray, corners: np.ndarray, color: Color) -> None:
    """Draw what is mirrored in a side with these corners: something dark, not sharp."""
    (x0, y0), (x1, y1) = corners.min(axis=0), corners.max(axis=0)
    left, right, top, foot = (round(float(each)) for each in (x0, x1, y0, y1))
    if top < 0 or right - left < 2 or foot - top < 2 or right <= 0:
        return
    spot = cv2.resize(_draw_mirror(color), (right - left, foot - top))
    part = layer[top:foot, max(left, 0) : right]
    if part.size:
        high, wide = part.shape[:2]
        spot = spot[:high, max(-left, 0) :][:, :wide]
        part[:] = cv2.multiply(part, spot, scale=1 / 255)


@lru_cache(maxsize=2)
def _draw_mirror(color: Color) -> np.ndarray:
    """Return how much is left of a white side in which something is mirrored."""
    places = np.linspace(-1, 1, 48)
    away = np.hypot(places[None] * 1.05, places[:, None] * 0.72)
    dark = ((1 - away) * 1.6).clip(0, 1)
    dark = dark * dark * (3 - 2 * dark) * 0.85
    shades = [1 - dark * (1 - each * 0.28 / 255) for each in color]
    solid = np.full(dark.shape, 255, np.uint8)
    return cv2.merge([*(_to_bytes(each) for each in shades), solid])


GRAPHIC = Graphic(paint, lasts=LASTS / RATE, rise=RISE, sink=SINK)
