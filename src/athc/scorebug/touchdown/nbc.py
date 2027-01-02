"""NBC's touchdown graphic.

The circle with the clock turns white, and lights up in the color of the team, while the
two halves of the bar go away outward from it. Out of that light comes TOUCHDOWN in
thick letters, from the middle one outward: each comes from behind, closer than it
belongs, and settles. Then the name of the scorer comes over it letter by letter. On its
way out the word does the same backward, and the bar opens again from the circle.
"""

import unicodedata
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from functools import cached_property, lru_cache
from math import ceil, floor

import cv2
import numpy as np
from PIL import Image

from athc.scorebug.bars import Bar, _soften, draw_layers
from athc.scorebug.changes import NBC_WIDE, Table, along, at
from athc.scorebug.colors import to_lab
from athc.scorebug.display import Display
from athc.scorebug.penalty.nbc import BAR_END, RIM
from athc.scorebug.penalty.parts import FINER, Letters, Patch, text_width, write_once
from athc.scorebug.teams import Color
from athc.scorebug.touchdown.parts import Canvas, Graphic, Scene

# Places are in pixels of the plate. Times are in pictures of the broadcast, 30 a
# second, since the graphic began, or since what their comment names. Measured on two
# touchdowns of the Lions and two of the Vikings.
PICTURES = 30
MIDDLE = NBC_WIDE / 2
WHITE: Color = (255, 255, 255)
RISE, SINK = 158, 7
# Nothing ends in a hard edge below: under the bar all gets weaker, down to this row.
LAST_ROW = 146

# --- When each part begins ---
# The word, by when its last letters are the closest, and the name.
WORD_PEAK = 27
NAME_STARTS = 31
LOGO_STARTS = 25
# The word begins to leave. Before that all of it stands still for three seconds.
LEAVES = 130
# The circle is back as a small ring.
OPENS = LEAVES + 13
LASTS = OPENS + 23

# --- The bar goes ---
# How white the circle gets, and how much there is of what was in it.
CIRCLE_WHITE: Table = (
    (0, 0),
    (1, 0.25),
    (2, 0.45),
    (3, 0.65),
    (4, 0.82),
    (8, 0.86),
    (9, 0.7),
    (10, 0.4),
    (11, 0.15),
    (12, 0),
)
CIRCLE_GOES: Table = ((0, 1), (4, 1), (6, 0.5), (8, 0))
CIRCLE_TINT: Color = (226, 236, 238)
# The light in it, and how large that is.
LIGHT_COMES: Table = (
    (3, 0),
    (4, 0.15),
    (5, 0.4),
    (6, 0.8),
    (8, 1),
    (17, 1),
    (20, 0.6),
    (24, 0),
)
LIGHT_GROWS: Table = ((3, 0.15), (5, 0.3), (7, 0.65), (10, 1), (20, 1.1), (24, 1.2))
# A thin ring runs out from it: how far down it is from its middle, and how strong.
RING_OUT: Table = (
    (7, 62),
    (8, 66),
    (10, 73),
    (14, 78),
    (16, 82),
    (20, 86),
    (26, 92),
)
RING_COMES: Table = ((7, 0), (9, 0.6), (16, 0.55), (20, 0.35), (26, 0))
# The innermost place of what is left of the halves, from the middle, where their foot
# is; further up it is closer, as the ends of the bar are.
EDGE_OUT: Table = (
    (4, -170),
    (6, -60),
    (8, 40),
    (10, 112),
    (12, 136),
    (13, 164),
    (14, 193),
    (15, 228),
    (17, 266),
    (18, 309),
    (19, 360),
    (20, 411),
    (21, 480),
)
# From there on it gets solid, in stripes this far from each other.
EDGE_SOFT, STRIPES = 160, 55
# The end of the bar: how far it reaches where the bar's foot is. It is left as a line,
# which moves on a little.
END = 472
END_OUT: Table = ((18, 472), (20, 477), (22, 491), (26, 532))
END_LEFT: Table = ((17, 0), (19, 0.7), (22, 0.6), (26, 0))
TOP_LEFT: Table = ((4, 0), (8, 0.3), (18, 0.22), (26, 0))
# The rows of the lines along the bar's upper edge and its foot.
TOP_LINE, FOOT_LINE = (32.5, 35), (102, 105.5)
# The texts stay whole for longer. These are the parts of a half that they are in: how
# far out from the middle, and the rows.
PARTS = {
    "score": (40, 200, 30, 88),
    "marks": (40, 200, 88, 106),
    "name": (200, 312, 30, 106),
    "logo": (312, 481, 0, 106),
    "down": (0, 490, 106, 140),
}
TEXTS_GO: dict[str, tuple[Table, Table]] = {
    "score": (((10, 1), (12, 0)), ((14, 1), (17, 0))),
    "marks": (((4, 1), (8, 0)), ((4, 1), (8, 0))),
    "name": (((14, 1), (17, 0)), ((14, 1), (17, 0))),
    "logo": (((16, 1), (19, 0)), ((16, 1), (19, 0))),
    "down": (((0, 1), (5, 0)), ((0, 1), (5, 0))),
}
# They also move outward a little.
TEXTS_OUT: Table = ((11, 0), (17, 17))
# What stood above the bar, such as a flag, only fades.
ABOVE_GOES: Table = ((0, 1), (5, 0))

# --- The bar comes ---
# In pictures since the small ring came: how large the circle is, how solid, and how
# much of the white line around it there is.
CIRCLE_GROWS: Table = (
    (0, 0.08),
    (1, 0.13),
    (2, 0.18),
    (3, 0.28),
    (4, 0.42),
    (5, 0.58),
    (6, 0.72),
    (7, 0.82),
    (8, 0.89),
    (9, 0.95),
    (10, 0.98),
    (11, 1),
)
CIRCLE_FILLS: Table = ((4, 0), (6, 0.35), (9, 0.65), (11, 1))
LINE_LEFT: Table = ((0, 0.6), (1, 1), (10, 1), (14, 0))
LINE_WIDE = 2.6
# How far the halves are solid, and how far the first of the light stripes before them
# is.
FILLS: Table = (
    (10, 40),
    (11, 126),
    (12, 150),
    (13, 210),
    (14, 274),
    (15, 322),
    (16, 380),
    (17, 470),
    (18, 540),
    (19, 640),
)
STRIPE_OUT: Table = (
    (10, 110),
    (11, 205),
    (12, 310),
    (13, 370),
    (14, 425),
    (15, 450),
    (16, 470),
    (18, 474),
)
STRIPE_LEFT: Table = ((10, 1), (15, 1), (17, 0.5), (20, 0))
STRIPE_WIDE, STRIPES_FADE = 8, 560
# The names first, then the logos, and the points on the left last.
TEXTS_COME: dict[str, tuple[Table, Table]] = {
    "score": (((19, 0), (21.5, 1)), ((14.5, 0), (18, 1))),
    "marks": (((11, 0), (12, 1)), ((11, 0), (12, 1))),
    "name": (((15, 0), (17, 0.5), (19, 1)), ((15, 0), (17, 0.5), (19, 1))),
    "logo": (((16, 0), (18, 0.7), (20, 1)), ((16, 0), (18, 0.7), (20, 1))),
    "down": (((19, 0), (22, 1)), ((19, 0), (22, 1))),
}

# --- The word ---
# The letters as they stand: where each starts, from the middle of the word, and its
# outlines, from its lower left corner up. The second outline is the hole in it.
type Outline = tuple[tuple[float, float], ...]
WORD_MIDDLE, WORD_FOOT, WORD_HIGH = 477.5, 101, 109
HOLE: Outline = ((19, 19.5), (36, 19.5), (36, 87.5), (19, 87.5))
LETTER_O: tuple[Outline, ...] = (
    ((10, 0), (44, 0), (54, 10), (54, 99), (44, 109), (10, 109), (0, 99), (0, 10)),
    HOLE,
)
LETTER_T: tuple[Outline, ...] = (
    (
        (17.5, 0),
        (40.5, 0),
        (40.5, 87),
        (58, 87),
        (58, 109),
        (0, 109),
        (0, 87),
        (17.5, 87),
    ),
)
LETTER_U: tuple[Outline, ...] = (
    (
        (10, 0),
        (44, 0),
        (54, 10),
        (54, 109),
        (35.5, 109),
        (35.5, 19.5),
        (18.5, 19.5),
        (18.5, 109),
        (0, 109),
        (0, 10),
    ),
)
LETTER_C: tuple[Outline, ...] = (
    (
        (10, 0),
        (44, 0),
        (54, 10),
        (54, 30),
        (36, 30),
        (36, 19.5),
        (19, 19.5),
        (19, 87.5),
        (36, 87.5),
        (36, 79),
        (54, 79),
        (54, 99),
        (44, 109),
        (10, 109),
        (0, 99),
        (0, 10),
    ),
)
LETTER_H: tuple[Outline, ...] = (
    (
        (0, 0),
        (20, 0),
        (20, 45.5),
        (35, 45.5),
        (35, 0),
        (55, 0),
        (55, 109),
        (35, 109),
        (35, 65),
        (20, 65),
        (20, 109),
        (0, 109),
    ),
)
LETTER_D: tuple[Outline, ...] = (
    ((0, 0), (44, 0), (54, 10), (54, 99), (44, 109), (0, 109)),
    HOLE,
)
LETTER_W: tuple[Outline, ...] = (
    (
        (12, 0),
        (32, 0),
        (39, 40),
        (46, 0),
        (66, 0),
        (78, 109),
        (58.5, 109),
        (51, 50),
        (44, 89),
        (34, 89),
        (27, 50),
        (19.5, 109),
        (0, 109),
    ),
)
LETTER_N: tuple[Outline, ...] = (
    (
        (0, 0),
        (19, 0),
        (19, 60),
        (39, 0),
        (59, 0),
        (59, 109),
        (40, 109),
        (40, 49),
        (20, 109),
        (0, 109),
    ),
)
WORD = (
    (-294.5, LETTER_T),
    (-232.5, LETTER_O),
    (-168, LETTER_U),
    (-103.7, LETTER_C),
    (-40, LETTER_H),
    (24, LETTER_D),
    (89, LETTER_O),
    (148.5, LETTER_W),
    (237, LETTER_N),
)
# How much later each letter does what the middle one does, by how many letters it is
# away from that: on its way in, when it lights up, and on its way out. The light and
# the way out begin with the outer ones.
LATER_IN = (0, 1, 2, 4.5, 6)
LATER_LIT = (4.5, 3.5, 2.5, 1.5, 0)
LATER_OUT = (4, 3, 2, 0.8, -0.2)
# How close a letter is, which makes it larger and moves it outward, by when it is the
# closest. Before the last one it is gone.
COMES: Table = (
    (-5, 0.7),
    (-4, 0.9),
    (-3, 1.08),
    (-2, 1.22),
    (-1, 1.38),
    (0, 1.45),
    (1, 1.39),
    (2, 1.33),
    (4, 1.24),
    (6, 1.155),
    (8, 1.075),
    (10, 1.03),
    (12, 1),
)
GOES: Table = (
    (-3, 1),
    (-2, 1.04),
    (-1, 1.1),
    (0, 1.19),
    (1, 1.14),
    (2, 1.05),
    (3, 0.97),
    (4, 0.89),
    (6, 0.87),
)
COMES_SOLID: Table = ((-5, 0), (-3.5, 1))
GOES_SOLID: Table = ((6, 1), (6.2, 0))
# When the outer letters are the closest on their way out, since it began.
OUT_PEAK = 3
# A letter is light as it comes, then deep in its color, and then it lights up: since
# it was the closest, and since the outer letters begin to light up.
COMES_LIT: Table = ((0, 1), (3, 0))
LIT_STARTS = 32.5
GETS_LIT: Table = ((0, 0), (1.5, 1))
GOES_LIT: Table = ((-2.5, 1), (-1, 0))
CLOSEST = 1.45
# The back of a letter is this much smaller than its face, toward the foot of the
# word's middle. Its sides get darker on the way there.
BACK, SIDE_PARTS = 0.8, 10
SIDE_LIGHT: Table = ((0, 0.8), (0.2, 0.5), (0.5, 0.2), (1, 0.03))
# The edge of a face, and the light line inside that.
EDGE, EDGE_LIGHT = 2, 1

# Under it there is a white line, with light and lightning below: how far they reach to
# either side, and the rows.
LINE_HALF, LINE_ROWS = 275, (102.3, 105.3)
SMOKE_ROWS = (104, LAST_ROW)
SMOKE: Table = ((104, 0.95), (108, 0.75), (118, 0.6), (132, 0.35), (146, 0))
SMOKE_ENDS: Table = ((0, 1), (180, 0.9), (250, 0.4), (280, 0.12), (305, 0))
SMOKE_COMES: Table = ((-6, 0), (0, 1))
# As the word goes, its light is not wider than what is left of it.
SMOKE_GOES: Table = ((3, 1), (9, 0.75), (11, 0.5), (13, 0.3), (14, 0.1))
SMOKE_FADES: Table = ((9, 1), (14, 0))

# --- The name ---
# The last name and the first name, their feet, and how much further right the first
# one starts, for its slant.
LAST_LETTERS = Letters(64, weight=850, width=65, slant=-10, gap=-0.07)
FIRST_LETTERS = Letters(38.5, weight=850, width=65, slant=-10, gap=-0.07)
LAST_FOOT, FIRST_FOOT, FIRST_RIGHT = -12, -79, 12
# How much higher the first name is over an accent of the last one.
ACCENT_HIGH = 23
NAME_COLOR: Color = (246, 249, 250)
# The logo stands where the player does: its largest size, its foot, and the space
# between it and the name. Both together are not wider than this.
LOGO_SIZE, LOGO_FOOT, LOGO_GAP, GROUP_ROOM = (190, 128), 6, 16, 600
# Every letter comes with light in the team's color, out of turn: when, by its place.
LETTER_TURNS = (3, 0, 5, 1.5, 6.5, 2.5, 4.5, 0.8, 5.8, 3.6, 1, 6)
LETTER_COMES: Table = ((0, 0), (1, 0.7), (2, 1))
LETTER_LIGHT: Table = ((0, 0), (0.5, 1), (2, 0.8), (5, 0))
LETTER_FROM: Table = ((0, 20), (2, 0))
# Once all are there, the whole name flashes: since the first letter.
NAME_DIMS: Table = ((7.5, 1), (8, 0.25), (9, 0.4), (11, 1))
NAME_FLASH: Table = ((7, 0), (8, 1), (11, 0))
# It flickers on its way out, the first name before the last one: since that began.
FIRST_GOES: Table = ((-1, 1), (0, 0.2), (1, 1), (2, 0.6), (3, 0))
FIRST_FLASH: Table = ((-1, 0), (0, 1), (1, 0.7), (3, 0.9), (4, 0))
LAST_GOES: Table = ((1, 1), (2, 1), (3, 0.1), (4, 1), (5, 0.3), (6, 0))
LAST_FLASH: Table = ((1, 0), (2, 1), (3, 1), (4, 0.2), (5, 0.3), (6, 0.8), (7.5, 0))
# The same for the logo, which grows a little as it comes.
LOGO_COMES: Table = ((0, 0), (2, 0.6), (5, 1))
LOGO_LIGHT: Table = ((0, 0), (1.5, 1), (4, 0.8), (9, 0))
LOGO_SIZES: Table = ((0, 0.8), (3, 1.02), (7, 1))
LOGO_GOES: Table = ((3, 1), (7, 0))
LOGO_FLASH: Table = ((1, 0), (4, 1), (8, 0))

# --- The colors ---
# The word is in the first color of the team that is at least this light. That one is
# then made as light as the second number, if that can be done, and the third at least.
LIGHT_ENOUGH, LIGHT_WORD, LEAST_WORD = 36, 60, 50
# How much of what makes a darker color dull is taken out of it before.
LESS_DULL = 0.8
# How dark its sides are at most.
DARK_SIDES = 27


@dataclass(frozen=True)
class Ready(Patch):
    """A patch whose colors are already as strong as they are solid."""

    @cached_property
    def strong(self) -> np.ndarray:
        """The same, as it is."""
        return self.pixels


class Sheet(Canvas):
    """A canvas that is faster for many layers.

    Its colors are only as strong as they are solid until it is done, and only the part
    that something was laid on is looked at then.
    """

    def __init__(self, scene: Scene) -> None:
        super().__init__(scene)
        self._used: list[tuple[slice, slice]] = []

    def _over(self, place: tuple[slice, slice], layer: np.ndarray) -> None:
        """Lay colors, already as strong as they are solid, on a part of the picture."""
        below = self.picture[place]
        left = cv2.addWeighted(layer[..., 3], -1 / 255, layer[..., 3], 0, 1)
        below *= cv2.merge((left, left, left, left))
        below += layer
        self._used.append(place)

    def done(self) -> np.ndarray:
        """Return the picture."""
        whole = np.zeros(self.picture.shape, np.uint8)
        if not self._used:
            return whole
        rows, columns = zip(*self._used, strict=True)
        box = tuple(
            slice(min(each.start for each in part), max(each.stop for each in part))
            for part in (rows, columns)
        )
        # This rounds and cuts off as well. Nothing in it is below zero.
        under = self.picture[self.above + self._rows :]
        rows_under = (np.arange(len(under)) + 0.5) / max(len(under), 1)
        under *= (1 - rows_under).astype(np.float32)[:, None, None]
        used = cv2.convertScaleAbs(self.picture[box])
        whole[box] = cv2.cvtColor(used, cv2.COLOR_mRGBA2RGBA)
        return whole


@dataclass(frozen=True)
class Look:
    """The colors of a team's word."""

    # The faces of the letters once they are lit, and before.
    lit: Color
    deep: Color
    side: Color
    top: Color
    light: Color


def paint(scene: Scene) -> np.ndarray:
    """Return the picture at this moment."""
    canvas = Sheet(scene)
    now = scene.seconds * PICTURES
    _prepare(scene)
    if now <= 0:
        canvas.lay_bar(scene.old)
    elif now >= LASTS:
        canvas.lay_bar(scene.new)
    else:
        if now < EDGE_OUT[-1][0] + 6:
            _close_bar(canvas, scene, now)
        if WORD_PEAK - 11 < now < OPENS + 1:
            _paint_name(canvas, scene, now)
            _paint_word(canvas, scene, now)
        if now > OPENS:
            _open_bar(canvas, scene, now - OPENS)
    return canvas.done()


def _prepare(scene: Scene) -> None:
    """Begin to draw in the background what takes a while, before it is needed."""
    scorer = scene.touchdown
    key = scene.width, scene.room, scene.team, scene.art, scorer
    if key not in _prepared:
        _prepared.append(key)
        _WORKER.submit(_draw_ahead, scene)


def _draw_ahead(scene: Scene) -> None:
    """Draw all that is kept, in the order in which it is needed."""
    _paint_light(Sheet(scene), scene, 10)
    _find_ground(scene)
    for now in (WORD_PEAK, LEAVES - 1):
        _paint_word(Sheet(scene), scene, now)
    _paint_name(Sheet(scene), scene, NAME_STARTS + 2)


_WORKER = ThreadPoolExecutor(1)
# What was drawn ahead last: more than one, as several windows can have one at once.
_prepared: deque[object] = deque(maxlen=8)


# --- The colors ---


def _scaled(color: Color, by: float) -> Color:
    """Return a color so many times as light."""
    red, green, blue = (min(round(each * by), 255) for each in color)
    return red, green, blue


def _mix(one: Color, other: Color, share: float) -> Color:
    """Return a color with so much of another one in it."""
    red, green, blue = (
        round(a + (b - a) * share) for a, b in zip(one, other, strict=True)
    )
    return red, green, blue


def _light_up(color: Color) -> Color:
    """Return a color as light as the word needs it."""
    if to_lab(color)[0] < LIGHT_WORD:
        # Otherwise a dull red would turn pink. Grays stay as they are.
        most, least = max(*color, 1), min(color)
        less = LESS_DULL * least * (most - least) / most
        red, green, blue = (round(each - less) for each in color)
        color = red, green, blue
    while to_lab(color)[0] < LIGHT_WORD and max(color) < 245:
        color = _scaled(color, 1.04)
    while to_lab(color)[0] < LEAST_WORD:
        color = _mix(color, WHITE, 0.04)
    return _mix(color, WHITE, 0.08)


@lru_cache(maxsize=16)
def _pick_look(colors: tuple[Color, ...]) -> Look:
    """Return how the word is painted for a team with these colors, the bar's first."""
    lightness = [float(to_lab(color)[0]) for color in colors]
    enough = [number for number, each in enumerate(lightness) if each >= LIGHT_ENOUGH]
    best = enough[0] if enough else int(np.argmax(lightness))
    lit = _light_up(colors[best])
    red, green, blue = (round(255 * (each / 255) ** 1.7) for each in lit)
    side = colors[0]
    while to_lab(side)[0] > DARK_SIDES:
        side = _scaled(side, 0.93)
    top = _mix(_scaled(side, 1.5), (150, 150, 160), 0.35)
    return Look(lit, (red, green, blue), side, top, _mix(lit, WHITE, 0.05))


def _find_look(scene: Scene) -> Look:
    """Return the colors of the word for the team that scored."""
    paint, pair = scene.paint, scene.pair
    # A white side says nothing about the team.
    first = () if paint.is_white else (paint.color,)
    return _pick_look((*first, pair.primary, pair.alternate))


# --- The bar ---


@lru_cache(maxsize=4)
def _draw_ground(bar: Bar, display: Display, width: int, art: str) -> np.ndarray:
    """Return the bar with nothing on it."""
    return draw_layers(bar, display, width, art).ground


def _find_ground(scene: Scene) -> np.ndarray:
    """Return the bar of these two teams with nothing on it."""
    shown = scene.display
    # Only what the ground depends on, so that it is drawn only once.
    empty = Display(
        shown.away_name,
        0,
        shown.home_name,
        0,
        1,
        0,
        0,
        0,
        None,
        None,
        None,
        None,
        away_nickname=shown.away_nickname,
        home_nickname=shown.home_nickname,
    )
    return _draw_ground(scene.bar, empty, scene.width, scene.art)


@lru_cache(maxsize=4)
def _find_places(
    scale: float, rows: int, columns: int, above: int, before: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return what the places of the bar in a picture of this size are like.

    How far out each pixel is, counted where the foot of the bar is, as its ends are
    further in the higher they are; how much of each is in the circle; and how far each
    is from the middle of that, in heights of it.
    """
    down = (np.arange(rows, dtype=np.float32) + 0.5 - above) / scale
    across = (np.arange(columns, dtype=np.float32) + 0.5 - before) / scale
    far = np.abs(across - MIDDLE) + (END - along(BAR_END, down))[:, None]
    x, y, wide, high = RIM
    from_middle = np.hypot((across - x) / wide, ((down - y) / high)[:, None]) * high
    inside = ((high - from_middle) * scale + 0.5).clip(0, 1)
    return (
        far.astype(np.float32),
        inside.astype(np.float32),
        from_middle.astype(np.float32),
    )


def _places(canvas: Canvas) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return these for a canvas."""
    rows, columns = canvas.size
    return _find_places(canvas.scale, rows, columns, canvas.above, canvas.before)


def _rows(canvas: Canvas, top: float, foot: float) -> np.ndarray:
    """Return how much of each row of the canvas is between two places."""
    down = np.arange(canvas.size[0]) + 0.5 - canvas.above
    upper = (down - top * canvas.scale + 0.5).clip(0, 1)
    lower = (foot * canvas.scale - down + 0.5).clip(0, 1)
    return (upper * lower).astype(np.float32)


def _lay_color(
    canvas: Canvas, place: tuple[slice, slice], color: np.ndarray, share: np.ndarray
) -> None:
    """Lay a color, or one for each column, on a part of the canvas."""
    if not share.size:
        return
    if color.ndim == 1:
        layer = cv2.merge([share * np.float32(each) for each in (*color, 255)])
    else:
        layer = np.empty((*share.shape, 4), np.float32)
        layer[..., :3] = color * share[..., None]
        layer[..., 3] = 255 * share
    patch = Ready(layer, place[1].start - canvas.before, place[0].start - canvas.above)
    canvas.lay(patch)


def _bar_place(canvas: Canvas, scene: Scene) -> tuple[slice, slice]:
    """Return where the bar itself is on the canvas."""
    rows = len(_find_ground(scene))
    top, left = canvas.above, canvas.before
    return slice(top, top + rows), slice(left, left + scene.width)


def _lay_halves(
    canvas: Canvas,
    scene: Scene,
    bar: np.ndarray,
    solid: np.ndarray,
    texts: dict[str, tuple[float, float]],
    out: float = 0,
) -> None:
    """Lay the two halves of a bar without the circle, and what is written on them.

    The ground is only as solid as the mask of the bar's place has it, and each text as
    much as it is told for the left half and for the right one.
    """
    ground = _find_ground(scene)
    place = _bar_place(canvas, scene)
    beside = 1 - _places(canvas)[1][place]
    bar = bar[len(bar) - len(ground) :]
    written = cv2.transform(cv2.absdiff(bar, ground), np.ones((1, 4), np.float32))
    solid = (solid * beside).astype(np.float32)
    # A text takes the place of the ground, as the bar is not quite solid. Once it moves
    # away from there, it lies on it.
    patches = []
    for name, shares in texts.items():
        near, far, top, foot = PARTS[name]
        rows = slice(round(top * canvas.scale), round(foot * canvas.scale))
        for share, way in zip(shares, (-1, 1), strict=True):
            if share <= 0:
                continue
            ends = sorted((MIDDLE + way * near, MIDDLE + way * far))
            left, right = (max(round(each * canvas.scale), 0) for each in ends)
            box = rows, slice(left, right)
            # What differs from the ground is written there. A little is enough.
            there = (written[box] * np.float32(share / 10)).clip(None, share)
            moves = out * way if name in ("score", "name") else 0
            solid[box] *= 1 - there * np.float32(max(1 - abs(moves) / 4, 0))
            there *= beside[box]
            if not there.size:
                continue
            part = _strengthen(bar[box]) * cv2.merge((there, there, there, there))
            patches.append((box, part, moves))
    layer = _strengthen(ground) * cv2.merge((solid, solid, solid, solid))
    for box, part, moves in patches:
        if not moves:
            layer[box] += part
    canvas.lay(Ready(layer, 0, 0))
    for (rows, columns), part, moves in patches:
        if moves:
            canvas.lay(Ready(part, columns.start, rows.start), right=moves)


def _strengthen(picture: np.ndarray) -> np.ndarray:
    """Return a picture with its colors only as strong as they are solid."""
    return cv2.cvtColor(picture, cv2.COLOR_RGBA2mRGBA).astype(np.float32)


def _now(
    tables: dict[str, tuple[Table, Table]], now: float
) -> dict[str, tuple[float, float]]:
    """Return the values of the tables of all texts."""
    return {name: (at(a, now), at(b, now)) for name, (a, b) in tables.items()}


def _side_color(scene: Scene, canvas: Canvas) -> np.ndarray:
    """Return a light color for the lines of each half, for each column."""
    ground = _find_ground(scene)
    row = ground[min(round(60 * canvas.scale), len(ground) - 1)]
    lines = np.empty((canvas.size[1], 3), np.float32)
    half = canvas.before + scene.width // 2
    for part, place in ((slice(0, half), 180), (slice(half, None), NBC_WIDE - 180)):
        color = row[round(place * canvas.scale), :3].astype(np.float32)
        lines[part] = color * 0.65 + 255 * 0.45
    return lines


def _close_bar(canvas: Canvas, scene: Scene, now: float) -> None:
    """Paint the old bar on its way out."""
    place = _bar_place(canvas, scene)
    far, _, _ = _places(canvas)
    edge = at(EDGE_OUT, now)
    above = scene.old[: len(scene.old) - (place[0].stop - place[0].start)]
    if len(above):
        layer = above.astype(np.float32)
        canvas.lay(Patch(layer, 0, -len(above)), opacity=at(ABOVE_GOES, now))
    if edge < END:
        beyond = far[place] - np.float32(edge)
        solid = (beyond / EDGE_SOFT).clip(0, 1)
        stripes = (beyond % STRIPES) / STRIPES - 0.5
        solid = (solid + stripes * 3 * solid * (1 - solid)).clip(0, 1)
        # Its foot stays whole as far as anything of it is left.
        foot = _rows(canvas, *FOOT_LINE)[place[0], None]
        solid = np.maximum(solid, foot * (beyond / 6).clip(0, 1))
        out = at(TEXTS_OUT, now)
        _lay_halves(canvas, scene, scene.old, solid, _now(TEXTS_GO, now), out)
    _lay_lines(canvas, scene, at(TOP_LEFT, now), at(END_OUT, now), at(END_LEFT, now))
    _close_circle(canvas, scene, now)
    _paint_light(canvas, scene, now)


def _lay_lines(
    canvas: Canvas, scene: Scene, top: float, end: float, strength: float
) -> None:
    """Paint what is left of the bar's outline: its upper edge, and its two ends."""
    far, inside, _ = _places(canvas)
    colors = _side_color(scene, canvas)
    if top > 0:
        rows, columns = canvas.part(0, TOP_LINE[0] - 1, NBC_WIDE, TOP_LINE[1] + 1)
        line = _rows(canvas, *TOP_LINE)[rows, None] * (far[rows, columns] < END) * top
        share = (line * (1 - inside[rows, columns])).astype(np.float32)
        _lay_color(canvas, (rows, columns), colors[columns], share)
    if strength <= 0:
        return
    for left, right in ((-75, 150), (NBC_WIDE - 150, NBC_WIDE + 75)):
        rows, columns = canvas.part(left, TOP_LINE[0], right, FOOT_LINE[1])
        curve = np.exp(-(((far[rows, columns] - np.float32(end)) / 3.2) ** 2))
        curve *= np.float32(strength)
        _lay_color(canvas, (rows, columns), colors[columns], curve)


def _cut_circle(canvas: Canvas, scene: Scene, bar: np.ndarray) -> Ready:
    """Return the circle of a bar, with nothing around it."""
    place = _bar_place(canvas, scene)
    x, _, wide, _ = RIM
    left, right = (round((x + way * wide) * canvas.scale) for way in (-1, 1))
    bar = bar[len(bar) - (place[0].stop - place[0].start) :, left:right]
    inside = _places(canvas)[1][place][:, left:right, None]
    return Ready(_strengthen(bar) * inside, left, 0)


def _close_circle(canvas: Canvas, scene: Scene, now: float) -> None:
    """Paint the old circle, which turns white and goes."""
    shown, white = at(CIRCLE_GOES, now), at(CIRCLE_WHITE, now)
    if shown > 0:
        canvas.lay(_cut_circle(canvas, scene, scene.old), opacity=shown)
    if white > 0:
        place = _bar_place(canvas, scene)
        inside = _places(canvas)[1][place] * np.float32(white)
        _lay_color(canvas, place, np.array(CIRCLE_TINT, np.float32), inside)


def _open_bar(canvas: Canvas, scene: Scene, now: float) -> None:
    """Paint the new bar on its way in, so many pictures since its ring came."""
    place = _bar_place(canvas, scene)
    far, _, _ = _places(canvas)
    if now > FILLS[0][0]:
        reach = far[place]
        solid = ((at(FILLS, now) + 60 - reach) / EDGE_SOFT).clip(0, 1)
        _lay_halves(canvas, scene, scene.new, solid, _now(TEXTS_COME, now))
        _lay_stripes(canvas, scene, now)
    size = at(CIRCLE_GROWS, now)
    circle = _cut_circle(canvas, scene, scene.new)
    canvas.lay(circle, size=size, opacity=at(CIRCLE_FILLS, now))
    line = at(LINE_LEFT, now)
    if line > 0:
        _lay_ring(canvas, scene, RIM[3] * size - LINE_WIDE / 2, LINE_WIDE, line)


def _lay_stripes(canvas: Canvas, scene: Scene, now: float) -> None:
    """Paint the light stripes that run out before the new bar."""
    strength = at(STRIPE_LEFT, now)
    if strength <= 0:
        return
    far, inside, _ = _places(canvas)
    rows, columns = canvas.part(0, TOP_LINE[0], NBC_WIDE, FOOT_LINE[1])
    behind = at(STRIPE_OUT, now) - far[rows, columns]
    phase = behind % STRIPES
    wave = ((STRIPE_WIDE - np.abs(phase - STRIPE_WIDE)) / STRIPE_WIDE).clip(0, 1)
    wave *= (behind > 0) * (1 - behind / STRIPES_FADE).clip(0, 1) * strength
    line = _rows(canvas, *TOP_LINE)[rows, None] * (behind > STRIPES) * strength * 0.5
    wave = np.maximum(wave, line)
    share = (wave * (1 - inside[rows, columns])).astype(np.float32)
    _lay_color(canvas, (rows, columns), _side_color(scene, canvas)[columns], share)


def _lay_ring(
    canvas: Canvas,
    scene: Scene,
    out: float,
    wide: float,
    strength: float,
    wobble: float = 0,
) -> None:
    """Paint a white ring around the middle of the circle, this far out."""
    x, y, rim_wide, high = RIM
    most = (out + 3 * wide + wobble + 2) / high
    across, down = most * rim_wide, most * high
    place = canvas.part(x - across, y - down, x + across, y + down)
    from_middle = _places(canvas)[2][place]
    if not from_middle.size:
        return
    off = from_middle - np.float32(out)
    if wobble:
        angle = np.linspace(0, 1, off.shape[1], dtype=np.float32)
        off = off + wobble * np.sin(angle * 31) * np.linspace(-1, 1, len(off))[:, None]
    pixel = 1 / canvas.scale
    share = ((wide / 2 + pixel / 2 - np.abs(off)) / pixel).clip(0, 1)
    if wobble:
        share = np.exp(-((off / wide) ** 2))
    share = share * strength
    tint = np.array(_mix(_find_look(scene).light, WHITE, 0.75), np.float32)
    _lay_color(canvas, place, tint, share.astype(np.float32))


# --- The light ---


@lru_cache(maxsize=2)
def _draw_light(scale: float, color: Color) -> Ready:
    """Return the light in the circle: a white core, its glow, a streak and a haze."""
    half, high = 330, 150
    across = (np.arange(-ceil(half * scale), ceil(half * scale)) + 0.5) / scale
    down = ((np.arange(-ceil(high * scale), ceil(high * scale)) + 0.5) / scale)[:, None]

    def glow(wide: float, tall: float) -> np.ndarray:
        return np.exp(-((across / wide) ** 2) - (down / tall) ** 2)

    core = glow(34, 17)
    share = 1 - (1 - 0.95 * glow(62, 50)) * (1 - 0.5 * glow(190, 4))
    share = 1 - (1 - share) * (1 - 0.3 * glow(170, 75))
    # It is gone before the patch ends.
    share *= ((1 - np.abs(across) / half) / 0.3).clip(0, 1)
    share *= ((1 - np.abs(down) / high) / 0.3).clip(0, 1)
    share = np.maximum(share, core)
    colors = np.array(color, np.float32) * (1 - core[..., None]) + 255 * core[..., None]
    layer = np.concatenate([colors * share[..., None], 255 * share[..., None]], axis=2)
    x, y = RIM[0] * scale, RIM[1] * scale
    left, top = round(x - len(across) / 2), round(y - len(down) / 2)
    return Ready(layer.astype(np.float32), left, top)


def _paint_light(canvas: Canvas, scene: Scene, now: float) -> None:
    """Paint the light in the circle, and the thin ring that runs out from it."""
    strength = at(LIGHT_COMES, now)
    if strength > 0:
        light = _draw_light(canvas.scale, _find_look(scene).light)
        canvas.lay(light, size=at(LIGHT_GROWS, now), opacity=strength)
    ring = at(RING_COMES, now)
    if ring > 0:
        _lay_ring(canvas, scene, at(RING_OUT, now), 2.2, ring, wobble=1.2)


# --- The word ---


@lru_cache(maxsize=16)
def _shape_face(
    scale: float, outlines: tuple[Outline, ...]
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return the shape of a letter as large as it gets, and that without its edge, and
    without the light line inside the edge. There is a pixel of nothing around it."""
    large = scale * CLOSEST * FINER
    wide = max(x for x, _ in outlines[0])
    size = ceil(WORD_HIGH * large / FINER) + 2, ceil(wide * large / FINER) + 2
    shape = np.zeros((size[0] * FINER, size[1] * FINER), np.uint8)
    corners = [
        np.array([(x * large, (WORD_HIGH - y) * large) for x, y in outline]) + FINER
        for outline in outlines
    ]
    cv2.fillPoly(shape, [np.round(each).astype(np.int32) for each in corners], 255)
    shapes: list[cv2.typing.MatLike] = [shape]
    for by in (EDGE, EDGE + EDGE_LIGHT):
        around = max(round(by * large), 1) * 2 + 1
        shapes.append(cv2.erode(shape, np.ones((around, around), np.uint8)))
    whole, face, inner = (
        cv2.resize(each, size[::-1], interpolation=cv2.INTER_AREA)[..., None]
        * np.float32(1 / 255)
        for each in shapes
    )
    return whole, face, inner


@lru_cache(maxsize=32)
def _draw_face(
    scale: float, outlines: tuple[Outline, ...], color: Color, edge: Color
) -> np.ndarray:
    """Return the face of a letter as large as it gets, its colors already as strong."""
    whole, face, inner = _shape_face(scale, outlines)
    rows, columns = whole.shape[:2]
    down = np.linspace(0, 1, rows, dtype=np.float32)[:, None, None]
    across = np.linspace(0, 1, columns, dtype=np.float32)[None, :, None]
    # It is a little lighter toward its foot, and toward its left side.
    shade = 0.93 + 0.1 * down + 0.06 * (1 - across)
    plain = (np.array(color, np.float32) * shade).clip(0, 255)
    bright = plain * 0.65 + 255 * 0.35
    picture = np.empty((rows, columns, 4), np.float32)
    picture[..., :3] = np.array(edge, np.float32) * (whole - face)
    picture[..., :3] += bright * (face - inner) + plain * inner
    picture[..., 3:] = 255 * whole
    return picture


# Only the word at rest is used again. One that moves is another one in each picture.
@lru_cache(maxsize=2)
def _draw_word(
    scale: float,
    look: Look,
    sizes: tuple[float, ...],
    lights: tuple[float, ...],
    solid: tuple[float, ...],
) -> Ready:
    """Return the word with each letter this close, this light and this solid."""
    most = CLOSEST + 0.02
    left, top = floor((WORD_MIDDLE - 300 * most) * scale), floor(-60 * scale)
    right, foot = ceil((WORD_MIDDLE + 300 * most) * scale), ceil(WORD_FOOT * scale) + 1
    board = np.zeros((foot - top, right - left, 4), np.uint8)
    middle = WORD_MIDDLE * scale - left, WORD_FOOT * scale - top
    order = sorted(range(len(WORD)), key=lambda each: sizes[each])
    for number in order:
        if solid[number] > 0.5:
            _draw_sides(board, scale, look, middle, WORD[number], sizes[number])
    picture = board.astype(np.float32)
    edge = _mix(look.side, (110, 110, 125), 0.3)
    for number in order:
        if solid[number] <= 0:
            continue
        start, outlines = WORD[number]
        deep = _draw_face(scale, outlines, look.deep, edge)
        lit = _draw_face(scale, outlines, look.lit, edge)
        light = lights[number]
        face = lit if light >= 1 else deep
        if 0 < light < 1:
            face = cv2.addWeighted(lit, light, deep, 1 - light, 0)
        size = sizes[number]
        x = middle[0] + start * size * scale
        y = middle[1] - WORD_HIGH * size * scale
        part = size / CLOSEST
        _lay_face(picture, face, x - part, y - part, part, solid[number])
    return Ready(picture, left, top)


def _lay_face(
    picture: np.ndarray, face: np.ndarray, x: float, y: float, size: float, solid: float
) -> None:
    """Lay the face of a letter with its upper left corner at this pixel."""
    left, top = max(floor(x), 0), max(floor(y), 0)
    right = min(ceil(x + face.shape[1] * size) + 1, picture.shape[1])
    foot = min(ceil(y + face.shape[0] * size) + 1, picture.shape[0])
    if right <= left or foot <= top:
        return
    way = np.array([[size, 0, x - left], [0, size, y - top]], np.float32)
    layer = cv2.warpAffine(face, way, (right - left, foot - top))
    layer *= np.float32(solid)
    below = picture[top:foot, left:right]
    below *= 1 - layer[..., 3:] * np.float32(1 / 255)
    below += layer


def _draw_sides(
    board: np.ndarray,
    scale: float,
    look: Look,
    middle: tuple[float, float],
    letter: tuple[float, tuple[Outline, ...]],
    size: float,
) -> None:
    """Draw the sides of a letter, which go back toward the middle of the word."""
    start, outlines = letter
    for part in reversed(range(SIDE_PARTS)):
        near, far = (1 - (1 - BACK) * each / SIDE_PARTS for each in (part, part + 1))
        strength = at(SIDE_LIGHT, part / (SIDE_PARTS - 1))
        for outline in outlines:
            corners = np.array([(start + x, -y) for x, y in outline]) * size * scale
            following = np.roll(corners, -1, axis=0)
            quads = np.stack(
                [corners * near, following * near, following * far, corners * far], 1
            )
            # OpenCV takes places in parts of a pixel as whole numbers.
            quads = np.round((quads + middle) * 16).astype(np.int32)
            for quad, color in zip(quads, _color_sides(look, outline), strict=True):
                drawn = [each * strength for each in color]
                cv2.fillConvexPoly(board, quad, (*drawn, 255), cv2.LINE_AA, shift=4)


@lru_cache(maxsize=32)
def _color_sides(look: Look, outline: Outline) -> tuple[Color, ...]:
    """Return the color of the side behind each line of an outline.

    The more a line goes across, the more light its side has.
    """
    return tuple(
        _mix(look.side, look.top, abs(x1 - x0) / max(np.hypot(x1 - x0, y1 - y0), 1e-3))
        for (x0, y0), (x1, y1) in zip(outline, (*outline[1:], outline[0]), strict=True)
    )


def _find_letters(
    now: float,
) -> tuple[tuple[float, ...], tuple[float, ...], tuple[float, ...]]:
    """Return how close each letter is, how light and how solid."""
    sizes, lights, solid = [], [], []
    last = len(WORD) // 2
    for number in range(len(WORD)):
        away = abs(number - last)
        if now >= LEAVES:
            since = now - LEAVES - OUT_PEAK - LATER_OUT[away]
            size, light = at(GOES, since), at(GOES_LIT, since)
            there = at(GOES_SOLID, since)
        else:
            since = now - WORD_PEAK + LATER_IN[last] - LATER_IN[away]
            size, there = at(COMES, since), at(COMES_SOLID, since)
            lit = at(GETS_LIT, now - LIT_STARTS - LATER_LIT[away])
            light = max(at(COMES_LIT, since), lit)
        sizes.append(round(size, 3))
        lights.append(round(light, 2))
        solid.append(round(there, 2))
    return tuple(sizes), tuple(lights), tuple(solid)


@lru_cache(maxsize=4)
def _draw_lightning(scale: float) -> tuple[np.ndarray, np.ndarray]:
    """Return two strips of bent light lines and clouds, which move over each other."""
    top, foot = SMOKE_ROWS
    rows, columns = ceil((foot - top) * scale), ceil(1000 * scale)
    chance = np.random.default_rng(7)
    strips = []
    for _ in range(2):
        noise = np.zeros((rows, columns), np.float32)
        for down, across, share in ((3, 14, 0.6), (6, 36, 0.28), (12, 90, 0.12)):
            small = chance.random((down, across), np.float32)
            size = columns, rows
            noise += share * cv2.resize(small, size, interpolation=cv2.INTER_CUBIC)
        strips.append(noise)
    return strips[0], strips[1]


def _paint_smoke(canvas: Canvas, scene: Scene, now: float) -> None:
    """Paint the line under the word, and the light with its lightning below."""
    wide, strength = 1.0, at(SMOKE_COMES, now - WORD_PEAK)
    if now >= LEAVES:
        wide = at(SMOKE_GOES, now - LEAVES)
        strength = at(SMOKE_FADES, now - LEAVES)
    if strength <= 0:
        return
    light = np.array(_find_look(scene).light, np.float32)
    half = SMOKE_ENDS[-1][0] * wide
    place = canvas.part(WORD_MIDDLE - half, SMOKE_ROWS[0], WORD_MIDDLE + half, LAST_ROW)
    rows, columns = (each.stop - each.start for each in place)
    if not rows or not columns:
        return
    across = np.abs(np.linspace(-half, half, columns)) / wide
    down = (np.arange(rows) + 0.5) / canvas.scale + SMOKE_ROWS[0]
    ends = along(SMOKE_ENDS, across).astype(np.float32)
    first, second = _draw_lightning(canvas.scale)
    moves = canvas.scale * now
    one = _cut_strip(first, round(moves * 0.9), rows, columns)
    other = _cut_strip(second, round(-moves * 0.7), rows, columns)
    cloud = (one + other) * 0.5
    bolts = (1 - np.abs(one - other) * 14).clip(0, 1)
    share = (0.3 + 1.1 * cloud) * along(SMOKE, down).astype(np.float32)[:, None]
    share = (share + 0.6 * bolts * (share > 0) * _fading(rows)).clip(0, 1)
    share *= ends * np.float32(strength)
    white = (bolts * 0.5)[..., None]
    _lay_color(canvas, place, light * (1 - white) + 255 * white, share)
    line = LINE_HALF * wide
    top, foot = LINE_ROWS
    strip = canvas.part(WORD_MIDDLE - line, top, WORD_MIDDLE + line, foot)
    columns = strip[1].stop - strip[1].start
    ends = (1 - np.abs(np.linspace(-1, 1, columns))) * 5
    solid = np.tile(ends.clip(0, 1) * strength, (strip[0].stop - strip[0].start, 1))
    tint = np.array(_mix(_find_look(scene).light, WHITE, 0.7), np.float32)
    _lay_color(canvas, strip, tint, solid.astype(np.float32))


def _fading(rows: int) -> np.ndarray:
    """Return shares that go to nothing downward."""
    return np.linspace(1, 0, rows, dtype=np.float32)[:, None]


def _cut_strip(strip: np.ndarray, start: int, rows: int, columns: int) -> np.ndarray:
    """Return a part of a strip, which goes back and forth when it is at its end."""
    room = max(strip.shape[1] - columns, 1)
    start = abs((start + room) % (2 * room) - room)
    return strip[:rows, start : start + columns]


def _paint_word(canvas: Canvas, scene: Scene, now: float) -> None:
    """Paint TOUCHDOWN with the light under it."""
    _paint_smoke(canvas, scene, now)
    canvas.lay(_draw_word(canvas.scale, _find_look(scene), *_find_letters(now)))


# --- The name and the logo ---


@dataclass(frozen=True)
class Name:
    """A first or last name, whole and letter by letter, with the light around it."""

    whole: Patch
    light: Patch
    letters: tuple[tuple[Patch, Patch], ...]


@dataclass(frozen=True)
class Group:
    """What stands over the word."""

    first: Name | None
    last: Name | None
    logo: tuple[Patch, Patch] | None


@lru_cache(maxsize=2)
def _draw_group(
    scale: float, first: str, last: str, emblem: str | None, light: Color
) -> Group:
    """Return the logo and the names, side by side over the middle of the word."""
    if not last:
        # A single name is the large one.
        first, last = "", first
    first, last = first.upper(), last.upper()
    logo = None if emblem is None else _fit_logo(emblem, scale)
    logo_wide = 0 if logo is None else logo.shape[1] / scale
    gap = LOGO_GAP if logo is not None and last else 0
    room = GROUP_ROOM - logo_wide - gap
    large, wide = _fit_name(last, LAST_LETTERS, room)
    small, first_wide = _fit_name(first, FIRST_LETTERS, room - FIRST_RIGHT)
    wide = max(wide, first_wide + FIRST_RIGHT if first else 0)
    left = WORD_MIDDLE - (logo_wide + gap + wide) / 2
    start = left + logo_wide + gap
    # Smaller letters stay as close to the first name as the others.
    raised = (LAST_LETTERS.height - large.height) / 2
    first_foot = FIRST_FOOT - (ACCENT_HIGH if _has_accent(last) else 0)
    return Group(
        _draw_name(scale, first, small, (start + FIRST_RIGHT, first_foot), light),
        _draw_name(scale, last, large, (start, LAST_FOOT - raised), light),
        None if logo is None else _light_logo(logo, left * scale, scale, light),
    )


def _has_accent(text: str) -> bool:
    """Tell whether anything stands above a capital of this text, as in "É"."""
    above = 230  # Unicode's number for marks there
    marks = unicodedata.normalize("NFD", text)
    return any(unicodedata.combining(each) == above for each in marks)


def _fit_name(text: str, letters: Letters, room: float) -> tuple[Letters, float]:
    """Return the letters with which a name fits into its room, and how wide it is.

    One that is too long is written smaller.
    """
    wide = text_width(text, letters) if text else 0.0
    if wide <= room:
        return letters, wide
    return replace(letters, height=letters.height * room / wide), room


def _draw_name(
    scale: float, text: str, letters: Letters, place: tuple[float, float], light: Color
) -> Name | None:
    """Return a name that starts at this place, None for an empty one."""
    if not text:
        return None
    x, foot = place
    whole = write_once(scale, text, letters, place, NAME_COLOR, 0)
    parts = []
    for number, letter in enumerate(text):
        if letter == " ":
            continue
        # Its end is where it is with all the letters before it.
        ends = text_width(text[: number + 1], letters)
        start = x + ends - text_width(letter, letters)
        patch = write_once(scale, letter, letters, (start, foot), NAME_COLOR, 0)
        parts.append((patch, _light_around(patch, scale, light)))
    return Name(_shade(whole, scale), _light_around(whole, scale, light), tuple(parts))


def _spread(patch: Patch, by: float, soft: float) -> tuple[np.ndarray, int]:
    """Return how solid a patch is, wider and softer, and the room added around it."""
    room = ceil(by + 2.5 * soft)
    shape = cv2.copyMakeBorder(
        patch.pixels[..., 3].copy(), room, room, room, room, cv2.BORDER_CONSTANT
    )
    around = max(round(by), 0) * 2 + 1
    shape = cv2.dilate(shape, np.ones((around, around), np.uint8))
    return cv2.GaussianBlur(shape, (0, 0), max(soft, 0.3)), room


def _light_around(patch: Patch, scale: float, color: Color) -> Patch:
    """Return light in this color around a patch, and white light on it."""
    shape, room = _spread(patch, 2 * scale, 5 * scale)
    near, more = _spread(patch, 2 * scale, 1.2 * scale)
    cut = more - room
    near = (
        near[cut : len(near) - cut, cut : near.shape[1] - cut]
        if cut > 0
        else cv2.copyMakeBorder(near, -cut, -cut, -cut, -cut, cv2.BORDER_CONSTANT)
    )
    pixels = np.empty((*shape.shape, 4), np.float32)
    white = np.zeros_like(shape)
    high, wide = patch.pixels.shape[:2]
    white[room : room + high, room : room + wide] = patch.pixels[..., 3] / 255 * 0.45
    pixels[..., :3] = np.array(color, np.float32) * (1 - white[..., None])
    pixels[..., :3] += 255 * white[..., None]
    pixels[..., 3] = np.maximum(shape * 0.75, near * 0.9)
    return Patch(pixels, patch.left - room, patch.top - room)


def _shade(patch: Patch, scale: float) -> Patch:
    """Return a patch on a soft shadow of its own."""
    shape, room = _spread(patch, scale, 3 * scale)
    high, wide = patch.pixels.shape[:2]
    pixels = np.zeros((*shape.shape, 4), np.float32)
    shadow = shape * 0.6
    solid = np.zeros_like(shape)
    inner = slice(room, room + high), slice(room, room + wide)
    solid[inner] = patch.pixels[..., 3]
    total = solid + shadow * (1 - solid / 255)
    pixels[inner][..., :3] = patch.pixels[..., :3]
    pixels[..., :3] *= (solid / np.maximum(total, 1e-3))[..., None]
    pixels[..., 3] = total
    return Patch(pixels, patch.left - room, patch.top - room)


def _fit_logo(name: str, scale: float) -> np.ndarray:
    """Return a logo or helmet as large as there is room for it, without its margin."""
    logo = _soften(name)
    logo = logo.crop(logo.getchannel("A").getbbox())
    wide, high = (each * scale for each in LOGO_SIZE)
    part = min(wide / logo.width, high / logo.height)
    size = max(round(logo.width * part), 1), max(round(logo.height * part), 1)
    small = logo.convert("RGBa").resize(size, Image.Resampling.LANCZOS)
    return np.asarray(small.convert("RGBA")).astype(np.float32)


def _light_logo(
    logo: np.ndarray, left: float, scale: float, light: Color
) -> tuple[Patch, Patch]:
    """Return the logo at its place, and the light around it."""
    patch = Patch(logo, round(left), round(LOGO_FOOT * scale) - len(logo))
    return _shade(patch, scale), _light_around(patch, scale, light)


def _paint_name(canvas: Canvas, scene: Scene, now: float) -> None:
    """Paint the logo and the scorer's name over the word."""
    scorer = scene.touchdown
    light = _find_look(scene).light
    group = _draw_group(
        canvas.scale, scorer.first_name, scorer.last_name, scene.emblem, light
    )
    if group.logo is not None:
        _paint_logo(canvas, group.logo, now)
    for name, goes, flash in (
        (group.first, FIRST_GOES, FIRST_FLASH),
        (group.last, LAST_GOES, LAST_FLASH),
    ):
        if name is None:
            continue
        if now >= LEAVES - 1:
            since = now - LEAVES
            canvas.lay(name.light, opacity=at(flash, since))
            canvas.lay(name.whole, opacity=at(goes, since))
        elif now >= NAME_STARTS:
            _paint_letters(canvas, name, now - NAME_STARTS)


def _paint_logo(canvas: Canvas, logo: tuple[Patch, Patch], now: float) -> None:
    """Paint the logo, which comes and goes with light."""
    picture, light = logo
    if now >= LEAVES:
        since = now - LEAVES
        solid, shine, size = at(LOGO_GOES, since), at(LOGO_FLASH, since), 1.0
    else:
        since = now - LOGO_STARTS
        solid, shine = at(LOGO_COMES, since), at(LOGO_LIGHT, since)
        size = at(LOGO_SIZES, since)
    canvas.lay(picture, size=size, opacity=solid)
    canvas.lay(light, size=size, opacity=shine)


def _paint_letters(canvas: Canvas, name: Name, since: float) -> None:
    """Paint a name on its way in, so many pictures after its first letter."""
    if since >= NAME_DIMS[1][0]:
        canvas.lay(name.light, opacity=at(NAME_FLASH, since))
        canvas.lay(name.whole, opacity=at(NAME_DIMS, since))
        return
    for number, (letter, light) in enumerate(name.letters):
        own = since - LETTER_TURNS[number % len(LETTER_TURNS)]
        if own <= 0:
            continue
        right = at(LETTER_FROM, own)
        canvas.lay(light, right=right, opacity=at(LETTER_LIGHT, own))
        canvas.lay(letter, right=right, opacity=at(LETTER_COMES, own))


GRAPHIC = Graphic(paint, lasts=LASTS / PICTURES, rise=RISE, sink=SINK)
