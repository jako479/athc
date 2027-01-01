"""The world feed's flag.

Yellow pushes the down out of its box, and FLAG fades in there. The penalty's name is on
a yellow tab that rises from behind the bar, over the guilty team. No player is shown.
"""

from functools import lru_cache

import cv2
import numpy as np

from athc.scorebug.changes import Table, along, at, lay_above
from athc.scorebug.penalty.parts import (
    Board,
    Flag,
    Letters,
    Patch,
    Stage,
    fill,
    text_width,
    write,
)
from athc.scorebug.teams import Color

YELLOW: Color = (249, 217, 0)
# What is written on it: almost black, but reddish, which shows while it fades.
INK: Color = (23, 2, 0)

# The colors of the yellow box by its rows: lightest at the top, darkest below the
# middle. They are the same in all three flags that were measured.
BOX_SHADES: tuple[tuple[float, Color], ...] = (
    (0, (243, 228, 85)),
    (3, (246, 227, 70)),
    (5, (250, 226, 50)),
    (8, (250, 222, 26)),
    (12, (246, 217, 8)),
    (16, (239, 210, 0)),
    (20, (231, 202, 0)),
    (24, (221, 193, 0)),
    (28, (212, 185, 0)),
    (31, (204, 178, 0)),
    (33, (196, 169, 0)),
    (35, (183, 154, 0)),
    (37, (179, 151, 0)),
    (40, (176, 148, 0)),
    (44, (181, 152, 0)),
    (48, (189, 158, 0)),
    (52, (198, 162, 0)),
    (57, (207, 168, 0)),
    (62, (213, 171, 0)),
    (64, (207, 167, 0)),
    (66, (184, 153, 0)),
    (68, (165, 142, 0)),
    (70, (150, 131, 0)),
    (73, (140, 123, 0)),
)
# Those of the tab, which only gets darker close to the bar.
TAB_SHADES: tuple[tuple[float, Color], ...] = (
    (-22, YELLOW),
    (-20, (245, 214, 0)),
    (-18, (235, 207, 0)),
    (-15, (221, 194, 0)),
    (-12, (213, 184, 0)),
    (-9, (197, 172, 0)),
    (-6, (184, 161, 0)),
    (-3, (176, 154, 0)),
    (0, (168, 147, 0)),
)


def _by_picture(*values: float, first: float = 0) -> Table:
    """Return a table with a value for each picture of a broadcast, of 30 a second."""
    return tuple(((first + number) / 30, value) for number, value in enumerate(values))


# How far the old box is pushed to the right, with what is written on it. It gets faster
# until the new one, which gets slower, takes its place at once.
PUSHED = _by_picture(0, 0.5, 2, 5, 10, 18, 29, 44, 63, 88, 118, 152, 197, 248)
# A down is pushed out ahead of its box; the week stays on it.
DOWN_PUSHED = _by_picture(0, 3, 11.5, 28, 55, 96, 150, 317)
# The yellow is not there from the start: until then the box is only longer.
YELLOW_COMES = _by_picture(0, 0.6, 0.91, 1, first=5)
# How much of the box the new one covers, and how solid it is.
COVERED = _by_picture(248, 271, 288, 300, 308, 313, 316, 317, first=11)
COVER_COMES = _by_picture(0, 0.45, 0.78, 1, first=11)
WORD_COMES = _by_picture(0, 0.28, 0.49, 0.65, 0.8, 0.93, 0.98, 1, first=17)

# The way out is the same, with the next down in the new box: how much of the place that
# box fills. This began between two pictures of the broadcast.
GOES = 0.65
UNCOVERED = _by_picture(
    *(0, 86, 135, 175, 208, 236.5, 260, 278.5, 291, 301, 308.5, 313, 315.5, 317),
    first=5 + GOES,
)
YELLOW_GOES = _by_picture(1, 0.68, 0.04, 0, first=10 + GOES)

# How much of the tab is still behind the bar, and how solid it is.
TAB_RISES = _by_picture(
    *(1, 0.85, 0.73, 0.605, 0.48, 0.39, 0.31, 0.235, 0.175, 0.13, 0.09, 0.055, 0.04),
    *(0.025, 0.015, 0.005, 0),
)
TAB_COMES = _by_picture(0, 0.28, 0.77, 0.96, 1)
TAB_SINKS = _by_picture(
    *(0, 0.017, 0.05, 0.09, 0.16, 0.26, 0.375, 0.545, 0.73, 1), first=GOES
)
TAB_GOES = _by_picture(1, 0.33, 0, first=7 + GOES)
NAME_GOES = _by_picture(1, 0.95, 0.78, 0.56, 0.35, 0.1, 0, first=3 + GOES)

# The middle of the word is a little left of the box's, as on TV. Its letters are
# narrower there than the font has them, and far apart.
WORD = Letters(30.4, font="segoeuib.ttf", gap=0.36)
WORD_PLACE = (1312, 51.9)
NARROWER = 0.865
# A name of one word is a little larger than the two lines of a longer one. The feet of
# the lines are above the bar, and so is the upper edge of the tab.
ONE_LINE = Letters(20, font="segoeuib.ttf")
TWO_LINES = Letters(19, font="segoeuib.ttf", gap=0.02)
FEET = (-43, -13)
ONE_HIGH, TWO_HIGH = 47, 76.5
RADIUS = 5
# How far down behind the bar the tab is drawn.
BEHIND = 2
# What is free beside a line that fills the tab.
MARGIN = 12


def paint(picture: np.ndarray, stage: Stage) -> np.ndarray:
    """Return the bar with the flag and the name of the penalty on it."""
    leaves = stage.times.leaves
    if leaves is not None and leaves >= FLAG.leaves:
        return picture
    board = Board(picture, stage)
    _paint_box(board, stage)
    _write_flag(board, stage)
    _raise_tab(board, stage)
    return board.done()


def _paint_box(board: Board, stage: Stage) -> None:
    """Push the down out of its box with yellow, or the yellow with the next down."""
    left, right = stage.bar.down_box[0][0], stage.bar.down_box[1][0]
    first = int(left * board.scale)
    place = slice(board.above, None), slice(first, None)
    box = board.picture[place][..., :3]
    empty = stage.layers.empty[-len(box) :, first:, :3].astype(np.float32)
    # A row of the box has one color, so what differs from it is what is written there.
    written = box - empty
    ground = empty[:, empty.shape[1] // 2, None]
    columns = np.arange(box.shape[1]) + first
    # The box starts within a pixel, which is partly yellow as well.
    inside = (columns + 1 - left * board.scale).clip(0, 1)

    def before(edge: float) -> np.ndarray:
        """Return how much of each column is left of this place in the box."""
        return ((left + edge) * board.scale - columns).clip(0, 1)

    flag, leaves = stage.times.flag, stage.times.leaves
    new = at(COVER_COMES, flag)
    old = at(YELLOW_COMES, flag) * before(at(PUSHED, flag))
    yellow = old * (1 - new) + before(at(COVERED, flag)) * new
    if leaves is None:
        has_down = stage.display.down is not None and stage.display.to_go is not None
        pushed = at(DOWN_PUSHED if has_down else PUSHED, flag)
        solid = 1 - new
    else:
        pushed = at(UNCOVERED, leaves) - (right - left)
        solid = 1
        yellow = yellow * (1 - before(_find_edge(leaves))) * at(YELLOW_GOES, leaves)
    share = (yellow * inside)[None, :, None]
    shades = _box_shades(len(box), board.scale)
    box[:] = empty + (shades - ground) * share
    box += _shifted(written, pushed * board.scale) * solid


def _find_edge(leaves: float) -> float:
    """Return where in the box the yellow starts while it goes away."""
    return max(at(PUSHED, leaves), at(UNCOVERED, leaves))


def _shifted(written: np.ndarray, right: float) -> np.ndarray:
    """Return what is written in the box this many pixels further to the right."""
    way = np.array([[1, 0, right], [0, 1, 0]], np.float32)
    return cv2.warpAffine(written, way, (written.shape[1], written.shape[0]))


@lru_cache(maxsize=8)
def _box_shades(rows: int, scale: float) -> np.ndarray:
    """Return the yellow of each row of pixels of the box."""
    return _shades(BOX_SHADES, (np.arange(rows) + 0.5) / scale - 0.5)


def _shades(table: tuple[tuple[float, Color], ...], rows: np.ndarray) -> np.ndarray:
    """Return the color that a table has at each of these rows of the plate."""
    channels = [
        along(tuple((row, color[channel]) for row, color in table), rows)
        for channel in range(3)
    ]
    return np.stack(channels, axis=1).astype(np.float32)[:, None]


def _write_flag(board: Board, stage: Stage) -> None:
    """Fade FLAG in. It goes away with its box, and the next one covers it."""
    left, top = stage.bar.down_box[0]
    right, foot = stage.bar.down_box[2]
    opacity, pushed = at(WORD_COMES, stage.times.flag), 0.0
    leaves = stage.times.leaves
    if leaves is not None:
        opacity *= at(YELLOW_GOES, leaves)
        pushed = at(PUSHED, leaves)
        left += _find_edge(leaves)
    place = (left, top, right, foot)
    board.lay(_draw_word(stage.scale), right=pushed, opacity=opacity, inside=place)


@lru_cache(maxsize=8)
def _draw_word(scale: float) -> Patch:
    """Return FLAG as it is at rest."""
    word = write(scale, "FLAG", WORD, WORD_PLACE, INK)
    # Toward its own middle. Places are those of the middles of the pixels.
    middle = WORD_PLACE[0] * scale - word.left - 0.5
    way = np.array([[NARROWER, 0, middle * (1 - NARROWER)], [0, 1, 0]], np.float32)
    rows, columns = word.pixels.shape[:2]
    pixels = cv2.warpAffine(word.pixels, way, (columns, rows))
    pixels[..., :3] = INK
    return Patch(pixels, word.left, word.top)


def _raise_tab(board: Board, stage: Stage) -> None:
    """Raise the tab with the penalty's name over the guilty team, or let it sink."""
    since, leaves = stage.times.name, stage.times.leaves
    lines = break_name(stage.penalty.name)
    tab = stage.bar.two_point_tab
    if since is None or not lines or stage.penalty.against_away is None or tab is None:
        return
    left = tab.away_left if stage.penalty.against_away else tab.home_left
    high = ONE_HIGH if len(lines) == 1 else TWO_HIGH
    hidden, opacity, name = at(TAB_RISES, since), at(TAB_COMES, since), 1.0
    if leaves is not None:
        hidden = 1 - (1 - hidden) * (1 - at(TAB_SINKS, leaves))
        opacity *= at(TAB_GOES, leaves)
        name = at(NAME_GOES, leaves)
    if hidden >= 1 or opacity <= 0:
        return
    down = hidden * high
    # It is behind the bar, whose upper edge is a little see-through.
    edge = board.part(0, 0, left + tab.width + 1, BEHIND)
    bar = board.picture[edge].copy()
    board.picture[edge] = 0
    place = (left - 1, -high - 1, left + tab.width + 1, BEHIND)
    shape = _draw_tab(stage.scale, left, tab.width, high)
    board.lay(shape, down=down, opacity=opacity, inside=place)
    letters = ONE_LINE if len(lines) == 1 else TWO_LINES
    middle, room = left + tab.width / 2, tab.width - 2 * MARGIN
    for line, foot in zip(reversed(lines), reversed(FEET), strict=False):
        text = write(stage.scale, line, letters, (middle, foot), INK, room=room)
        board.lay(text, down=down, opacity=opacity * name, inside=place)
    board.picture[edge] = lay_above(board.picture[edge], bar)


@lru_cache(maxsize=32)
def break_name(name: str) -> tuple[str, ...]:
    """Return the lines of a penalty's name: two if it has more than one word.

    They are as alike in width as they can be.
    """
    words = name.upper().split()
    if len(words) < 2:
        return tuple(words)
    breaks = (
        (" ".join(words[:count]), " ".join(words[count:]))
        for count in range(1, len(words))
    )
    return min(breaks, key=_difference)


def _difference(lines: tuple[str, str]) -> float:
    """Return how much wider one of two lines is than the other."""
    one, other = (text_width(line, TWO_LINES) for line in lines)
    return abs(one - other)


@lru_cache(maxsize=8)
def _draw_tab(scale: float, left: float, width: float, high: float) -> Patch:
    """Return the tab as it is at rest. Its lower corners are behind the bar."""
    corners = (left, -high), (left + width, 2 * RADIUS)
    shape = fill(scale, corners, YELLOW, radius=RADIUS)
    rows = (np.arange(len(shape.pixels)) + shape.top + 0.5) / scale - 0.5
    pixels = shape.pixels.copy()
    pixels[..., :3] = _shades(TAB_SHADES, rows)
    return Patch(pixels, shape.left, shape.top)


FLAG = Flag(
    paint,
    rise=TWO_HIGH + 0.5,
    flag=24 / 30,
    name=16 / 30,
    team=0,
    player=0,
    leaves=UNCOVERED[-1][0],
    needs_team=True,
)
