"""Prime's touchdown graphic.

The team's logo flashes up over the middle of the bar, a dark shield grows behind it,
and the bar goes away in curved strips, from the middle outward. Lines of light in the
team's color run out to both sides. TOUCHDOWN grows in front of the shield, and the
scorer's name lights up above it, letter by letter. In the end all of it goes away in
strips as well, and the new bar slides out from behind its own middle.

Everything was measured on two touchdowns of one broadcast. Rows are those of TV, which
has its bar higher up than ours: all but the bar itself is drawn LIFT higher.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import lru_cache, partial
from math import ceil, exp, floor

import cv2
import numpy as np
from PIL import Image

from athc.scorebug.bars import _soften, bar_rows
from athc.scorebug.changes import Table, along, at
from athc.scorebug.colors import to_lab
from athc.scorebug.penalty.parts import (
    Letters,
    Patch,
    Point,
    fill,
    text_width,
    write_once,
)
from athc.scorebug.teams import Color
from athc.scorebug.touchdown.parts import Canvas, Graphic, Scene

LIFT = 28
MIDDLE = 446.5
# The pictures of a broadcast, 30 a second. All times here are counted in them.
RATE = 30

# Every strip and every line has the same lean: how much further out it is in a row than
# in row 96, where all of them are measured from the middle.
LEAN: Table = ((-44, 38), (-24, 35), (16, 25), (56, 12), (96, 0), (136, -13))

# The strips in which the old bar goes: where each starts, and how far it is open.
BAR_STRIPS: tuple[tuple[float, Table], ...] = (
    (-200, ((1, -200), (2, 45), (4, 90), (6, 102))),
    (
        127,
        (
            *((1, 127), (2, 131), (4, 133), (5, 154), (6, 167), (7, 180), (8, 222)),
            *((9, 249), (10, 272), (11, 285), (12, 289)),
        ),
    ),
    (
        289,
        (
            *((2, 289), (3, 293), (4, 296), (5, 317), (6, 355), (7, 362), (8, 375)),
            *((10, 385), (12, 407)),
        ),
    ),
)
BAR_GOES: Table = ((10, 1), (13, 0))

# Those in which the graphic goes: the middle, and then one beside the other. First
# there is only a slit, and later it opens outward.
CORE_OPENS: Table = (
    *((116, -200), (117, 20), (118, 110), (119, 145), (120, 170), (121, 185)),
    *((122, 197), (123, 205), (125, 208)),
)
STRIP_WIDE = 107
SLIT = 3
SLIT_FIRST = 117
STRIPS_OPEN = (122, 119.5, 128.5, 125, 132, 130.5, 131, 132, 131)
STRIP_OPENS: Table = ((0, 0), (1, 30), (2, 62), (3, 80), (4, 93), (5, 101), (6, 107))
ALL_GOES: Table = ((132, 1), (135, 0))

# The lines of light. One more comes with each picture, and each stays where it is until
# it is pushed a little further out.
LINES = 16
LINE_FIRST, LINE_GAP = 133, 67.25
LINE_COMES = 8
LINE_PUSHED, PUSHED_GAP = 7.7, 2.2
LINE_GONE, GONE_GAP = 24, 2.35
PUSH, PUSH_TIME = 0.1125, 4.6
# How wide a line and the light around it are.
LINE_WIDE, LINE_THIN, LIGHT = 12.5, 8, 15
LINE_ROWS: Table = (
    *((-60, 0), (-44, 0.08), (-34, 0.19), (-24, 0.33), (-14, 0.48), (-4, 0.62)),
    *((6, 0.78), (26, 1)),
)

# The dark ground: how far out it reaches, how dark it is, and that by its rows.
GROUND_REACHES: Table = ((13, 60), (15, 130), (24, 380), (31, 540), (48, 1100))
GROUND_SOFT = 90
GROUND_COMES: Table = ((13, 0), (17, 0.55), (48, 0.8), (82, 1))
GROUND_ROWS: Table = (
    *((-90, 0), (-50, 0.1), (-10, 0.33), (30, 0.56), (70, 0.74), (106, 0.84)),
    (136, 0.88),
)
# Thin darker lines on it.
GROUND_LINE_GAP, GROUND_LINE_WIDE, GROUND_LINE = 104, 7, 0.22

# The shield: how wide it is at each time. Its shape has a width of 1 around SHIELD.
SHIELD = (444, 7)
SHIELD_WIDE: Table = (
    *((1, 20), (2, 50), (3, 95), (4, 135), (5, 168), (6, 196), (7, 215), (8, 232)),
    *((9, 245), (10, 258), (11, 270), (12, 280), (15, 300), (18, 312), (24, 330)),
    *((28, 337), (82, 340), (116, 341)),
)
SHIELD_DRAWN = 340
SHIELD_COMES: Table = ((1, 0), (2, 1))
# Half of it, from the middle of its top to its tip.
SHIELD_HALF: tuple[Point, ...] = (
    *((0, -0.424), (0.42, -0.424), (0.443, -0.418), (0.458, -0.404), (0.467, -0.38)),
    *((0.48, -0.313), (0.493, -0.2), (0.5, -0.081), (0.494, 0.03), (0.477, 0.104)),
    *((0.45, 0.2), (0.42, 0.264), (0.365, 0.38), (0.26, 0.548), (0.13, 0.69)),
    (0, 0.8),
)
# What is in it: a dark frame and the ground inside that, each as a part of its size.
FRAME, INSIDE = 0.83, 0.64
FRAME_INK: Color = (20, 17, 19)
# Lines of light on it, on the right half and as they are mirrored on the left.
SHIELD_LINES: tuple[tuple[Point, ...], ...] = (
    ((0.48, -0.31), (0.395, -0.31)),
    ((0.5, -0.13), (0.437, -0.13), (0.418, 0.06)),
    ((0.49, 0.06), (0.45, 0.06), (0.4, 0.28)),
    ((0.16, -0.21), (0.18, -0.13), (0.29, -0.13), (0.26, 0.08)),
    ((0.06, 0.02), (0.08, -0.08), (0.24, -0.08), (0.17, 0.4)),
)
# It is darker behind the texts.
SHIELD_LIGHT: Table = ((27, 1), (34, 0.5))

# The logo flashes twice before it stays, and once more when it goes.
LOGO = (447, 1)
LOGO_ROOM = (252, 222)
LOGO_COMES: Table = ((0, 0), (1, 0.95), (2, 0), (3, 0.85), (4, 0.1), (5, 1))
LOGO_GOES: Table = ((25, 1), (26, 0.9), (27, 0), (28, 0.55), (29, 0))
LOGO_GROWS: Table = ((1, 0.88), (5, 0.9), (12, 1), (24, 1.12), (29, 1.14))
LOGO_BLURS: Table = ((8, 0), (12, 1), (18, 3), (24, 6))
# Without a name it stays in the upper part of the shield, where the name would be.
LOGO_ALONE = (444, -74)
LOGO_RISES: Table = ((24, 0), (26, 0.15), (29, 0.7), (32, 0.95), (35, 1))
LOGO_ALONE_ROOM = (200, 108)

# The letters are round and even on TV: the font's round ones have to be wider for that,
# and the others narrower.
WEIGHT, SLANT, OPTICAL = 760, -10, 60
ROUND, HALF_ROUND, NARROW = 110, 99, 78
WIDTHS = {**dict.fromkeys("OCGQ", ROUND), **dict.fromkeys("DS", HALF_ROUND)}
WHITE: Color = (241, 240, 241)
BLACK: Color = (0, 0, 0)
# The black edge around the letters, and the shadow around that.
EDGE, SHADOW = 7, 7

WORD = "TOUCHDOWN"
WORD_HIGH, WORD_GAP = 121, 0.085
WORD_PLACE = (453, 58.5)
WORD_COMES: Table = ((25, 0), (25.9, 1))
WORD_WIDE: Table = (
    *((26, 0.33), (27, 0.385), (28, 0.5), (29, 0.6), (30, 0.665), (31, 0.72)),
    *((32, 0.76), (33, 0.794), (34, 0.82), (35, 0.842), (36, 0.861), (37, 0.88)),
    *((38, 0.894), (39, 0.905), (40, 0.912), (41, 0.92), (45, 0.94), (50, 0.952)),
    *((82, 1), (116, 1.035), (136, 1.05)),
)
WORD_TALL: Table = (
    *((26, 0.4), (28, 0.55), (30, 0.72), (32, 0.81), (34, 0.85), (36, 0.868)),
    *((40, 0.912), (41, 0.92), (45, 0.94), (50, 0.952), (82, 1), (116, 1.035)),
    (136, 1.05),
)
# While it grows fast it is blurred: this much of its width.
WORD_RUSH: Table = ((26, 0), (27, 0.07), (28, 0.13), (29, 0.1), (31, 0.04), (33, 0))

RUSH_STEPS = 6

NAME_HIGH, NAME_GAP = 61, 0.04
NAME_PLACE = (446, -65)
NAME_ROOM = 1010
# How far the texts reach to each side at their largest, with their shadow.
TEXTS_REACH = 590
NAME_COMES: Table = ((30, 0), (31, 1))
NAME_GROWS: Table = ((31, 0.895), (40, 0.905), (82, 1), (116, 1.077), (136, 1.11))
# At first its letters are only dark glass in a black edge. They light up in no order
# from the first of these times until the second, and each takes so long.
GLASS = 0.4
LETTERS_FIRST, LETTERS_LAST, LETTER_TAKES = 30, 43, 2.5
# The bar between the name and the word.
RULE = (446, -21)
RULE_SIZE = (1038, 8)
RULE_INK: Color = (40, 38, 40)
RULE_GROWS: Table = ((32, 0), (36, 0.4), (39, 0.745), (42, 0.84), (48, 0.93), (82, 1))

# Before they go, the texts get out of focus.
TEXT_BLURS: Table = ((106, 0), (116, 3), (120, 5), (132, 8))

# What is slow is drawn ahead of its time: the letters of the name in so many pictures,
# which are over at this one, and the texts out of focus from a later one on.
NAME_STEPS = 9
NAME_AHEAD = len(WORD) + 1 + NAME_STEPS
BLUR_AHEAD = 50

# The new bar: its middle fades in, and its sides come out from behind it.
MIDDLE_COMES: Table = ((118, 0), (119.5, 1))
SIDES_COME: Table = ((119, 0), (121, 1))
SIDES_BEHIND: Table = (
    *((119, 300), (122, 231), (125, 164), (128, 141), (131, 96), (134, 62)),
    *((137, 36), (139, 18), (141, 6), (143, 0)),
)
# Where its middle is at its top and its foot.
MIDDLE_BOX = ((293, 7), (309, 55))

# A color that is not lively enough for light gives way to the team's other one. What is
# left is made as bright as the second number.
LIVELY, BRIGHT = 90, 225


@dataclass(frozen=True)
class _Layer:
    """A small picture of bytes, and the pixel of the bar where it starts.

    Its colors are only as strong as they are solid, which is fast to lay on others.
    """

    pixels: np.ndarray
    left: int
    top: int


def _flatten(patch: Patch) -> _Layer:
    """Return a patch as such a picture."""
    return _Layer(cv2.convertScaleAbs(patch.strong), patch.left, patch.top)


class _Field:
    """The picture that is painted, with its colors as strong as they are solid."""

    def __init__(self, scene: Scene, ground: np.ndarray | None) -> None:
        room = scene.room
        self.size = room.rows, room.columns
        if ground is None:
            self.picture = np.zeros((*self.size, 4), np.uint8)
        else:
            self.picture = ground.copy()
        self.scale = scene.scale
        self.left, self.top = room.left, room.top

    def grow(
        self,
        layer: _Layer,
        around: Point,
        wide: float,
        tall: float,
        opacity: float = 1,
        light: float = 1,
    ) -> None:
        """Lay something in another size, which it gets around this place of TV's."""
        if opacity <= 0 or wide <= 0 or tall <= 0:
            return
        scale = self.scale
        x = around[0] * scale * (1 - wide) + layer.left * wide + self.left
        y = around[1] * scale * (1 - tall) + layer.top * tall
        y += self.top - LIFT * scale
        high, long = layer.pixels.shape[:2]
        rows, columns = self.size
        y0, y1 = max(floor(y), 0), min(ceil(y + high * tall) + 1, rows)
        x0, x1 = max(floor(x), 0), min(ceil(x + long * wide) + 1, columns)
        if y0 >= y1 or x0 >= x1:
            return
        # Places are those of the middles of the pixels.
        way = np.array(
            [
                [wide, 0, x - x0 + (wide - 1) / 2],
                [0, tall, y - y0 + (tall - 1) / 2],
            ],
            np.float32,
        )
        pixels = cv2.warpAffine(layer.pixels, way, (x1 - x0, y1 - y0))
        if light != 1:
            pixels = cv2.multiply(pixels, (light, light, light, 1.0))
        if opacity < 1:
            pixels = cv2.convertScaleAbs(pixels, alpha=opacity)
        self._over(slice(y0, y1), slice(x0, x1), pixels)

    def lay_bar(
        self,
        bar: np.ndarray,
        rows: int,
        opacity: float = 1,
        right: int = 0,
        mask: np.ndarray | None = None,
    ) -> None:
        """Lay a bar where it belongs or beside that, as much as a mask has of it."""
        top, left = self.top + rows - len(bar), self.left + right
        y0, x0 = max(top, 0), max(left, 0)
        y1 = min(top + len(bar), self.size[0])
        x1 = min(left + bar.shape[1], self.size[1])
        if opacity <= 0 or y0 >= y1 or x0 >= x1:
            return
        pixels = cv2.cvtColor(bar, cv2.COLOR_RGBA2mRGBA)
        pixels = pixels[y0 - top : y1 - top, x0 - left : x1 - left]
        if mask is not None:
            pixels = _times(pixels, mask[y0:y1, x0:x1])
        if opacity < 1:
            pixels = cv2.convertScaleAbs(pixels, alpha=opacity)
        self._over(slice(y0, y1), slice(x0, x1), pixels)

    def add(self, pixels: np.ndarray) -> None:
        """Lay something as large as the picture on it."""
        self._over(slice(None), slice(None), pixels)

    def keep(self, mask: np.ndarray) -> None:
        """Keep only as much of the picture as a mask has."""
        self.picture = _times(self.picture, mask)

    def _over(self, rows: slice, columns: slice, pixels: np.ndarray) -> None:
        """Lay pixels on a part of the picture."""
        below = self.picture[rows, columns]
        left = cv2.bitwise_not(cv2.extractChannel(pixels, 3))
        self.picture[rows, columns] = cv2.add(_times(below, left), pixels)

    def done(self) -> np.ndarray:
        """Return the picture."""
        return cv2.cvtColor(self.picture, cv2.COLOR_mRGBA2RGBA)


def _times(pixels: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Return as much of a picture as a mask has of each pixel, from 0 to 255."""
    return cv2.multiply(pixels, cv2.merge([mask] * 4), scale=1 / 255)


@dataclass(frozen=True, eq=False)
class _Ground:
    """What is the same in every picture of one size."""

    # For each pixel: where its color is in a row that goes outward from the middle.
    across: np.ndarray
    down: np.ndarray
    # How far out from the middle each place of that row is.
    places: np.ndarray
    # By the rows of the picture.
    lines: np.ndarray
    dark: np.ndarray
    # Where the middle of the new bar is, and everything else.
    middle: np.ndarray
    sides: np.ndarray

    def spread(self, row: np.ndarray) -> np.ndarray:
        """Return a picture of what goes outward from the middle in such a row."""
        return cv2.remap(_to_bytes(row)[None], self.across, self.down, cv2.INTER_LINEAR)


def _to_bytes(shares: np.ndarray) -> np.ndarray:
    """Return shares from 0 to 1 as whole numbers up to 255."""
    return (shares * 255 + 0.5).clip(0, 255).astype(np.uint8)


@lru_cache(maxsize=4)
def _find_ground(rows: int, columns: int, left: int, top: int, scale: float) -> _Ground:
    """Return it for a picture of this size, in which the bar starts here."""
    down = (np.arange(rows) + 0.5 - top) / scale
    across = np.abs((np.arange(columns) + 0.5 - left) / scale - MIDDLE)
    leans = along(LEAN, down + LIFT)
    places = np.arange(-60, across.max() + 62, 1 / max(scale, 0.25))
    step = places[1] - places[0]
    out = (across[None] - leans[:, None] - places[0]) / step
    (x0, y0), (x1, y1) = MIDDLE_BOX
    edge = MIDDLE - (x0 + (down - y0) * (x1 - x0) / (y1 - y0))
    middle = ((edge[:, None] - across[None]) * scale + 0.5).clip(0, 1)
    return _Ground(
        out.astype(np.float32),
        np.zeros((rows, columns), np.float32),
        places,
        _to_bytes(np.tile(along(LINE_ROWS, down + LIFT)[:, None], columns)),
        _to_bytes(np.tile(along(GROUND_ROWS, down + LIFT)[:, None], columns)),
        _to_bytes(middle),
        _to_bytes(1 - middle),
    )


def paint(scene: Scene) -> np.ndarray:
    """Return the picture at this moment."""
    now = scene.seconds * RATE
    _prepare(scene, now)
    if now <= 0 or scene.seconds >= GRAPHIC.lasts:
        canvas = Canvas(scene)
        canvas.lay_bar(scene.old if now <= 0 else scene.new)
        return canvas.done()
    ground, color = _ground_of(scene), find_light(scene)
    lies = BAR_GOES[-1][0] <= now < ALL_GOES[-1][0]
    field = _Field(scene, _darken(ground, now) if lies else None)
    rows = bar_rows(scene.bar, scene.width)
    if now < BAR_GOES[-1][0]:
        field.lay_bar(scene.old, rows, at(BAR_GOES, now))
        field.keep(_keep(ground, _bar_opens(now), scene.scale))
    if now < ALL_GOES[-1][0]:
        _draw_lines(field, ground, color, now)
        _lay_shield(field, scene, color, now)
        _lay_texts(field, scene, now)
        if now > CORE_OPENS[0][0]:
            field.keep(_keep(ground, _all_opens(now), scene.scale, at(ALL_GOES, now)))
    _bring_bar(field, scene, ground, now)
    return field.done()


def _ground_of(scene: Scene) -> _Ground:
    """Return what is the same in every picture of this size."""
    room = scene.room
    scale = round(scene.scale, 6)
    return _find_ground(room.rows, room.columns, room.left, room.top, scale)


def _prepare(scene: Scene, now: float) -> None:
    """Draw ahead of time what later pictures need, a little in each picture."""
    scale, name, emblem = scene.scale, find_name(scene), scene.emblem
    if now < 1:
        _ground_of(scene)
        _draw_shield(scale, find_light(scene))
        if emblem is not None:
            _draw_logo(scale, emblem, 0)
    step = int(now) - 1
    if 0 <= step < len(WORD):
        _write_word(scale)[step]()
    elif step == len(WORD):
        _draw_word(scale, 0)
    elif name and len(WORD) < step < NAME_AHEAD:
        for write_one in _write_name(scale, name)[step - len(WORD) - 1 :: NAME_STEPS]:
            write_one()
    elif name and step == NAME_AHEAD:
        _light_letters(scale, name)
    elif name and step == NAME_AHEAD + 1:
        _draw_name(scale, name, 0)
    if emblem is not None and step % 2 and step // 2 < LOGO_BLURS[-1][1]:
        _draw_logo(scale, emblem, step // 2 + 1)
    blur, which = divmod(int(now) - BLUR_AHEAD, 3)
    if 0 <= blur < TEXT_BLURS[-1][1]:
        if which == 0:
            _draw_word(scale, blur + 1)
        elif which == 1 and name:
            _draw_name(scale, name, blur + 1)


def find_name(scene: Scene) -> str:
    """Return the scorer's name as it is written, empty if it is not known."""
    scorer = scene.touchdown
    return " ".join(f"{scorer.first_name} {scorer.last_name}".upper().split())


def find_light(scene: Scene) -> Color:
    """Return the color of the light: the liveliest that the team has, and bright."""
    return _pick_light(scene.paint.color, scene.pair.alternate)


@lru_cache(maxsize=64)
def _pick_light(own: Color, other: Color) -> Color:
    """Return the team's own color if it is lively enough, otherwise the livelier."""
    lively = [max(each) - min(each) for each in (own, other)]
    if max(lively) < LIVELY / 2:
        # Black, gray and white: the lighter one.
        color = max(own, other, key=lambda each: to_lab(each)[0])
    else:
        color = own if lively[0] >= min(LIVELY, lively[1]) else other
    most = max(*color, 1)
    if most < BRIGHT:
        color = tuple(round(each * BRIGHT / most) for each in color)
    red, green, blue = color
    return red, green, blue


def _bar_opens(now: float) -> list[tuple[float, float]]:
    """Return where the old bar is gone: from where to where, outward."""
    return [(start, at(table, now)) for start, table in BAR_STRIPS]


def _all_opens(now: float) -> list[tuple[float, float]]:
    """Return where the graphic is gone."""
    gone = [(-200.0, at(CORE_OPENS, now))]
    for number, opens in enumerate(STRIPS_OPEN):
        start = CORE_OPENS[-1][1] + STRIP_WIDE * number
        slit = SLIT * min(max(now - SLIT_FIRST - number + 1, 0), 1)
        gone.append((start, start + max(at(STRIP_OPENS, now - opens), slit)))
    return gone


def _keep(
    ground: _Ground, gone: list[tuple[float, float]], scale: float, most: float = 1
) -> np.ndarray:
    """Return how much is left of each pixel, from 0 to 255."""
    left = np.full(len(ground.places), most, np.float32)
    for start, end in gone:
        inside = np.minimum(ground.places - start, end - ground.places) * scale + 0.5
        left *= 1 - inside.clip(0, 1) * min(max((end - start) * scale, 0), 1)
    return ground.spread(left)


def _darken(ground: _Ground, now: float) -> np.ndarray:
    """Return an empty picture whose foot is dark, from the middle outward."""
    return _draw_dark(ground, at(GROUND_REACHES, now), round(at(GROUND_COMES, now), 2))


@lru_cache(maxsize=2)
def _draw_dark(ground: _Ground, reaches: float, strong: float) -> np.ndarray:
    """Return such a ground that reaches so far outward. It must not be changed."""
    places = ground.places
    row = ((reaches - places) / GROUND_SOFT + 0.5).clip(0, 1)
    beside = np.abs(places % GROUND_LINE_GAP - GROUND_LINE_GAP / 2)
    line = (GROUND_LINE_WIDE / 2 + 0.5 - beside).clip(0, 1) * (places > 200)
    dark = ground.spread(row * (1 - GROUND_LINE + GROUND_LINE * line))
    dark = cv2.multiply(dark, ground.dark, scale=strong / 255)
    none = np.zeros_like(dark)
    return cv2.merge([none, none, none, dark])


def _draw_lines(field: _Field, ground: _Ground, color: Color, now: float) -> None:
    """Draw the lines of light on both sides."""
    if now >= LINE_GONE + GONE_GAP * LINES:
        return
    places = ground.places
    light = np.array(color, np.float32)
    row = np.zeros((len(places), 4), np.float32)
    for number in range(LINES):
        solid, age, place = _find_line(number, now)
        if solid <= 0 or place > places[-1] + 3 * LIGHT:
            continue
        away = np.abs(places - place)
        half = (LINE_WIDE + (LINE_THIN - LINE_WIDE) * age) / 2
        core = ((half - away) / 2.5 + 0.5).clip(0, 1) * solid
        glow = np.exp(-((away / LIGHT) ** 2)) * 0.55 * solid
        # New lines are brighter than those that are about to go.
        bright = light + (255 - light) * 0.22 * (1 - age)
        layer = np.empty_like(row)
        share = core + glow * (1 - core)
        layer[:, :3] = bright * core[:, None]
        layer[:, :3] += light * 0.5 * (glow * (1 - core))[:, None]
        layer[:, 3] = share * 255
        row = row * (1 - share)[:, None] + layer
    if row[:, 3].any():
        field.add(_times(ground.spread(row / 255), ground.lines))


def _find_line(number: int, now: float) -> tuple[float, float, float]:
    """Return how solid a line is, how old from 0 to 1, and where it is."""
    rest = LINE_FIRST + LINE_GAP * number
    pushed = LINE_PUSHED + PUSHED_GAP * number
    gone = LINE_GONE + GONE_GAP * number
    solid = min(max(now - LINE_COMES - number + 1, 0), 1)
    solid *= min(max((gone - now) / 6, 0), 1)
    since = max(now - pushed, 0)
    place = rest * (1 + PUSH * (1 - exp(-since / PUSH_TIME)))
    return solid, min(since / (gone - pushed), 1), place


def _lay_shield(field: _Field, scene: Scene, color: Color, now: float) -> None:
    """Lay the shield and the logo in front of it."""
    size = at(SHIELD_WIDE, now) / SHIELD_DRAWN
    shield = _draw_shield(scene.scale, color)
    light = at(SHIELD_LIGHT, now)
    field.grow(shield, SHIELD, size, size, at(SHIELD_COMES, now), light)
    if scene.emblem is None:
        return
    size, opacity, rises = at(LOGO_GROWS, now), at(LOGO_COMES, now), 0.0
    blur = round(at(LOGO_BLURS, now))
    if find_name(scene):
        opacity *= at(LOGO_GOES, now)
    elif now > LOGO_RISES[0][0]:
        rises = at(LOGO_RISES, now)
        blur = round(blur * (1 - rises))
        high, wide = _draw_logo(scene.scale, scene.emblem, 0).pixels.shape[:2]
        fits = min(LOGO_ALONE_ROOM[0] / wide, LOGO_ALONE_ROOM[1] / high) * scene.scale
        size += (fits - size) * rises
    logo = _draw_logo(scene.scale, scene.emblem, blur)
    right, down = (
        (there - here) * rises for here, there in zip(LOGO, LOGO_ALONE, strict=True)
    )
    way = round(right * scene.scale), round(down * scene.scale)
    logo = _moved(logo, *way) if rises else logo
    around = LOGO[0] + way[0] / scene.scale, LOGO[1] + way[1] / scene.scale
    field.grow(logo, around, size, size, opacity)


def _moved(layer: _Layer, right: int, down: int) -> _Layer:
    """Return a layer so many pixels further to the right and down."""
    return _Layer(layer.pixels, layer.left + right, layer.top + down)


def _lay_texts(field: _Field, scene: Scene, now: float) -> None:
    """Write TOUCHDOWN, and the scorer above it."""
    scale, name = scene.scale, find_name(scene)
    blur, fits = round(at(TEXT_BLURS, now)), _find_fit(scene)
    if name:
        high = RULE_SIZE[1] / 2
        corners = (
            (RULE[0] - RULE_SIZE[0] / 2, RULE[1] - high),
            (RULE[0] + RULE_SIZE[0] / 2, RULE[1] + high),
        )
        rule = _flatten(fill(scale, corners, RULE_INK))
        field.grow(rule, RULE, at(RULE_GROWS, now) * fits, 1, 0.8)
    _lay_word(field, scale, blur, now, fits)
    opacity = at(NAME_COMES, now)
    if not name or opacity <= 0:
        return
    size = at(NAME_GROWS, now) * fits
    if now >= LETTERS_LAST + LETTER_TAKES:
        whole = _draw_name(scale, name, blur)
        field.grow(whole, NAME_PLACE, size, size)
        return
    glass, letters = _light_letters(scale, name)
    field.grow(glass, NAME_PLACE, size, size, opacity)
    for starts, letter in letters:
        lit = min((now - starts) / LETTER_TAKES, 1)
        field.grow(letter, NAME_PLACE, size, size, lit)


def _find_fit(scene: Scene) -> float:
    """Return how large the texts can be, of their usual size.

    A large bar is almost as wide as the picture, so there they have less room than on
    TV.
    """
    room = scene.room
    middle = room.left + WORD_PLACE[0] * scene.scale
    return min(min(middle, room.columns - middle) / (TEXTS_REACH * scene.scale), 1)


def _lay_word(field: _Field, scale: float, blur: int, now: float, fits: float) -> None:
    """Write TOUCHDOWN, which is blurred to both sides while it grows fast."""
    wide, tall = at(WORD_WIDE, now) * fits, at(WORD_TALL, now) * fits
    opacity = at(WORD_COMES, now)
    if opacity <= 0:
        return
    word, rush = _draw_word(scale, blur), at(WORD_RUSH, now)
    if rush <= 0:
        field.grow(word, WORD_PLACE, wide, tall, opacity)
        return
    # Each lies on those before it, so that all count about the same in the end.
    for number in range(RUSH_STEPS):
        size = wide * (1 + rush * (number / (RUSH_STEPS - 1) - 0.5))
        field.grow(word, WORD_PLACE, size, tall, opacity / (number + 1) ** 0.8)


def _bring_bar(field: _Field, scene: Scene, ground: _Ground, now: float) -> None:
    """Bring the new bar: its middle, and its sides out from behind it."""
    if now <= MIDDLE_COMES[0][0]:
        return
    rows = bar_rows(scene.bar, scene.width)
    field.lay_bar(scene.new, rows, at(MIDDLE_COMES, now), mask=ground.middle)
    behind, opacity = at(SIDES_BEHIND, now), at(SIDES_COME, now)
    half = scene.new.shape[1] // 2
    sides = scene.new.copy()
    first = field.top + rows - len(sides), field.left
    part = ground.sides[first[0] :, first[1] :][: len(sides), : sides.shape[1]]
    sides[..., 3] = cv2.multiply(scene.new[..., 3], part, scale=1 / 255)
    left, right = sides[:, :half], sides[:, half:]
    way = round(behind * scene.scale)
    field.lay_bar(left, rows, opacity, way, ground.sides)
    field.lay_bar(right, rows, opacity, half - way, ground.sides)


@lru_cache(maxsize=8)
def _draw_shield(scale: float, color: Color) -> _Layer:
    """Return the shield in a color, as wide as it is drawn."""
    wide = SHIELD_DRAWN * scale
    around = ceil(wide * 0.52) + 1
    size = ceil(wide * 0.82) + around + 1, 2 * around
    outline = [*SHIELD_HALF, *((-x, y) for x, y in reversed(SHIELD_HALF))]

    def places(points: Iterable[Point], part: float = 1) -> np.ndarray:
        """Return places of a shield in 16ths of a pixel, as it is drawn with them."""
        there = np.array(list(points)) * part
        # A smaller one has as much of a frame above it as beside it.
        there[:, 1] -= 0.02 * (1 - part)
        return np.round((there * wide + around - 0.5) * 16).astype(np.int32)

    def shape(part: float) -> np.ndarray:
        """Return the shield as such a part of itself, from 0 to 1."""
        picture = np.zeros(size, np.uint8)
        cv2.fillPoly(picture, [places(outline, part)], 255, cv2.LINE_AA, 4)
        return picture[..., None].astype(np.float32) / 255

    def strokes() -> np.ndarray:
        """Return the lines of light on both halves."""
        picture = np.zeros(size, np.uint8)
        both = [
            places((x * side, y) for x, y in line)
            for line in SHIELD_LINES
            for side in (1, -1)
        ]
        thick = max(round(1.8 * scale), 1)
        cv2.polylines(picture, both, False, 255, thick, cv2.LINE_AA, 4)
        return picture[..., None].astype(np.float32) / 255

    tint = np.array(color, np.float32)
    whole, frame, inside = shape(1), shape(FRAME), shape(INSIDE)
    lines = strokes() * (1 - (frame - inside).clip(0, 1))
    near, far = (
        cv2.GaussianBlur(lines, (0, 0), max(sigma * scale, 0.3))[..., None]
        for sigma in (4, 16)
    )
    glow = (0.13 + near * 1.1 + far * 2.2).clip(0, 0.62)
    colors = tint * glow
    colors += (np.array(FRAME_INK, np.float32) - colors) * (frame - inside).clip(0, 1)
    colors += (tint * 0.5 + 127 - colors) * lines * 0.85
    # A black edge, drawn as what is left around a slightly smaller one.
    colors *= 1 - (whole - shape(0.982)).clip(0, 1)
    pixels = np.concatenate([colors, whole * 255], axis=2).astype(np.float32)
    left = floor(SHIELD[0] * scale) - around
    return _flatten(Patch(pixels, left, floor(SHIELD[1] * scale) - around))


@lru_cache(maxsize=8)
def _draw_logo(scale: float, name: str, blur: int) -> _Layer:
    """Return a logo or helmet this much out of focus, as large as its room allows."""
    if blur:
        return _blurred(_draw_logo(scale, name, 0), blur * scale)
    logo = _soften(name)
    box = logo.getbbox()
    logo = logo.crop(box) if box else logo
    part = min(LOGO_ROOM[0] * scale / logo.width, LOGO_ROOM[1] * scale / logo.height)
    size = max(round(logo.width * part), 1), max(round(logo.height * part), 1)
    solid = np.asarray(logo.convert("RGBa").resize(size, Image.Resampling.BICUBIC))
    left = round(LOGO[0] * scale - size[0] / 2) - 1
    top = round(LOGO[1] * scale - size[1] / 2) - 1
    return _Layer(np.pad(solid, ((1, 1), (1, 1), (0, 0))), left, top)


def _blurred(layer: _Layer, blur: float) -> _Layer:
    """Return something out of focus, for which it gets larger."""
    around = ceil(2.5 * blur)
    wider = cv2.copyMakeBorder(
        layer.pixels, around, around, around, around, cv2.BORDER_CONSTANT
    )
    pixels = cv2.GaussianBlur(wider, (0, 0), blur)
    return _Layer(pixels, layer.left - around, layer.top - around)


@lru_cache(maxsize=32)
def _place_letters(
    text: str, height: float, gap: float
) -> tuple[tuple[tuple[str, Letters, float], ...], float]:
    """Return each letter, what it is written in and where it starts; then the end."""
    placed, x = [], 0.0
    for letter in text:
        wide = WIDTHS.get(letter, NARROW)
        letters = Letters(height, WEIGHT, wide, SLANT, OPTICAL)
        placed.append((letter, letters, x))
        x += text_width(letter, letters) + gap * height
    return tuple(placed), x - gap * height


# Letters are written ahead, one by one, and kept until the whole text is put together.
_write_letter = lru_cache(maxsize=32)(write_once)


def _write_all(
    scale: float, text: str, height: float, gap: float, place: Point
) -> list[Callable[[], Patch]]:
    """Return what writes each letter of a text that has its middle here."""
    placed, wide = _place_letters(text, height, gap)
    start, foot = place[0] - wide / 2, place[1] + height / 2
    return [
        partial(
            _write_letter, scale, letter, letters, (start + x, foot), WHITE, before=0
        )
        for letter, letters, x in placed
    ]


def _write_word(scale: float) -> list[Callable[[], Patch]]:
    """Return what writes each letter of TOUCHDOWN."""
    return _write_all(scale, WORD, WORD_HIGH, WORD_GAP, WORD_PLACE)


def _compose(letters: list[Patch], scale: float, ink: float = 1) -> _Layer:
    """Return letters in one picture, with their black edge and its shadow."""
    around = ceil((EDGE + 2 * SHADOW) * scale) + 2
    left = min(each.left for each in letters) - around
    top = min(each.top for each in letters) - around
    right = max(each.left + each.pixels.shape[1] for each in letters) + around
    foot = max(each.top + each.pixels.shape[0] for each in letters) + around
    shape = np.zeros((foot - top, right - left), np.uint8)
    for each in letters:
        high, wide = each.pixels.shape[:2]
        y, x = each.top - top, each.left - left
        part = shape[y : y + high, x : x + wide]
        np.maximum(part, cv2.convertScaleAbs(each.pixels[..., 3]), out=part)
    reach = 2 * round(EDGE * scale) + 1
    spot = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (reach, reach))
    edge = cv2.GaussianBlur(cv2.dilate(shape, spot), (0, 0), max(scale, 0.3))
    shadow = cv2.GaussianBlur(edge, (0, 0), max(SHADOW * scale, 0.3))
    solid = cv2.max(edge, cv2.convertScaleAbs(shadow, alpha=0.7))
    if ink < 1:
        # Glass: what is behind it shows through the letters, but not the edge.
        through = cv2.convertScaleAbs(shape, alpha=1 - ink)
        solid = cv2.multiply(solid, cv2.bitwise_not(through), scale=1 / 255)
        shape = np.zeros_like(shape)
    colors = [cv2.convertScaleAbs(shape, alpha=each / 255) for each in WHITE]
    return _Layer(cv2.merge([*colors, cv2.max(solid, shape)]), left, top)


@lru_cache(maxsize=9)
def _draw_word(scale: float, blur: int) -> _Layer:
    """Return TOUCHDOWN, this much out of focus."""
    if blur:
        return _blurred(_draw_word(scale, 0), blur * scale)
    return _compose([write_one() for write_one in _write_word(scale)], scale)


def _write_name(scale: float, name: str) -> list[Callable[[], Patch]]:
    """Return what writes each letter of a name, smaller if that is too long."""
    _, wide = _place_letters(name, NAME_HIGH, NAME_GAP)
    height = NAME_HIGH * min(NAME_ROOM / wide, 1)
    return _write_all(scale, name, height, NAME_GAP, NAME_PLACE)


@lru_cache(maxsize=9)
def _draw_name(scale: float, name: str, blur: int) -> _Layer:
    """Return the scorer's name, this much out of focus."""
    if blur:
        return _blurred(_draw_name(scale, name, 0), blur * scale)
    return _compose([write_one() for write_one in _write_name(scale, name)], scale)


@lru_cache(maxsize=4)
def _light_letters(
    scale: float, name: str
) -> tuple[_Layer, tuple[tuple[float, _Layer], ...]]:
    """Return a name as glass, and its letters with the time when each lights up."""
    letters = [write_one() for write_one in _write_name(scale, name)]
    glass = _compose(letters, scale, GLASS)
    written = [
        _flatten(each)
        for letter, each in zip(name, letters, strict=True)
        if letter != " "
    ]
    # In steps of about 0.62 of the whole, no two that follow each other are close.
    order = [(number * 0.618 + 0.5) % 1 for number in range(len(written))]
    length = LETTERS_LAST - LETTERS_FIRST
    return glass, tuple(
        (LETTERS_FIRST + length * share, each)
        for share, each in zip(order, written, strict=True)
    )


GRAPHIC = Graphic(paint, lasts=SIDES_BEHIND[-1][0] / RATE, rise=170, sink=8)
