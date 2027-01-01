"""ESPN's flag: yellow comes down over the box for the down, and a strip on top of the
bar names the penalty, the team and the player.

The ends of the bar tell the guilty team: its own turns yellow, and the other one gray.
Everything was measured picture by picture on ESPN's own broadcasts. The bar is a little
larger there than its plate, so the places here are theirs divided by 1.064.
"""

from dataclasses import dataclass, replace
from functools import lru_cache
from math import ceil

import cv2
import numpy as np

from athc.scorebug.bars import SideLook
from athc.scorebug.changes import Table, along, at
from athc.scorebug.display import Display, Penalty
from athc.scorebug.penalty.parts import (
    BLACK,
    FINER,
    Board,
    Flag,
    Letters,
    Patch,
    Point,
    Stage,
    Times,
    fill,
    text_width,
    write,
)
from athc.scorebug.teams import Color, find_team

# Rows or columns of the plate and the color there, in order.
type Shades = tuple[tuple[float, Color], ...]
# Left, top, right and foot of a place on the plate.
type Box = tuple[float, float, float, float]

# The column that both halves of the bar mirror each other around.
MIDDLE = 491.5

# How far the yellow has come down, of the height of the box, and how solid it is.
GROWS: Table = (
    (0, 0.37),
    (0.033, 0.405),
    (0.067, 0.44),
    (0.1, 0.485),
    (0.133, 0.545),
    (0.167, 0.605),
    (0.2, 0.68),
    (0.234, 0.77),
    (0.267, 0.87),
    (0.3, 0.97),
    (0.333, 1),
)
YELLOW_COMES: Table = (
    (0, 0),
    (0.033, 0.12),
    (0.067, 0.24),
    (0.1, 0.37),
    (0.133, 0.48),
    (0.167, 0.59),
    (0.2, 0.7),
    (0.234, 0.8),
    (0.267, 0.89),
    (0.3, 0.97),
    (0.333, 1),
)
# A box goes back up the same way, whether it is the old one or the yellow one.
SHRINKS: Table = (
    (0, 1),
    (0.033, 0.97),
    (0.067, 0.945),
    (0.1, 0.9),
    (0.133, 0.85),
    (0.167, 0.78),
    (0.2, 0.7),
    (0.234, 0.61),
    (0.267, 0.5),
    (0.3, 0.38),
)
YELLOW_GOES: Table = (
    (0, 1),
    (0.067, 0.985),
    (0.1, 0.955),
    (0.133, 0.93),
    (0.167, 0.9),
    (0.2, 0.84),
    (0.234, 0.72),
    (0.267, 0.61),
    (0.3, 0.42),
    (0.333, 0),
)
OLD_BOX_GOES: Table = (
    (0, 1),
    (0.033, 0.95),
    (0.067, 0.88),
    (0.1, 0.8),
    (0.133, 0.71),
    (0.167, 0.5),
    (0.2, 0.18),
    (0.234, 0),
)
# A text fades on top of the yellow, and ESPN's logo, which is there at a kick, below.
OLD_TEXT_GOES: Table = (
    (0, 1),
    (0.077, 0.99),
    (0.11, 0.97),
    (0.143, 0.935),
    (0.177, 0.88),
    (0.21, 0.79),
    (0.244, 0.66),
    (0.277, 0.45),
    (0.31, 0.13),
    (0.325, 0),
)
OLD_LOGO_GOES: Table = (
    (0, 1),
    (0.033, 0.98),
    (0.067, 0.955),
    (0.1, 0.9),
    (0.133, 0.83),
    (0.167, 0.74),
    (0.2, 0.62),
    (0.234, 0.45),
    (0.267, 0.2),
    (0.3, 0),
)
NEW_TEXT_COMES: Table = (
    (0.133, 0),
    (0.167, 0.18),
    (0.2, 0.38),
    (0.234, 0.58),
    (0.267, 0.72),
    (0.3, 0.85),
    (0.333, 1),
)
WORD_COMES: Table = (
    (0.067, 0),
    (0.1, 0.05),
    (0.133, 0.11),
    (0.167, 0.17),
    (0.2, 0.23),
    (0.234, 0.33),
    (0.267, 0.48),
    (0.3, 0.72),
    (0.317, 1),
)
WORD_GOES: Table = (
    (0, 1),
    (0.033, 0.9),
    (0.067, 0.8),
    (0.1, 0.7),
    (0.133, 0.61),
    (0.167, 0.5),
    (0.2, 0.4),
    (0.234, 0.28),
    (0.267, 0.15),
    (0.3, 0.05),
    (0.333, 0),
)

WORD = "FLAG"
WORD_LETTERS = Letters(22, 744, 94, size=80, open=523, gap=0.059)
WORD_PLACE = 492.1, 33.7
WORD_COLOR: Color = (8, 3, 10)

# A box grows and shrinks from this row on. Its sides are those of the box for the down.
BOX_TOP = 5
BOX_CORNERS: tuple[Point, ...] = (
    (358, BOX_TOP),
    (358, 6.5),
    (366, 8.5),
    (371, 12),
    (374, 19),
    (375.5, 30),
    (378, 37),
    (385, 40.8),
    (598, 40.8),
    (605, 37),
    (607.5, 30),
    (609, 19),
    (612, 12),
    (617, 8.5),
    (625, 6.5),
    (625, BOX_TOP),
)
# What is under one that shrinks.
BOX_BLACK: Color = (20, 19, 20)
# All of it, and the part that never has any text: only a picture with a ground of its
# own, as ESPN's logo is, changes anything there.
BOX: Box = (350, BOX_TOP, 633, 42)
BESIDE_TEXT: Box = (386, 12, 400, 30)
# The red of the yellow by column. The green is a little less, and there is no blue.
YELLOW_COLUMNS: Table = (
    (376, 200),
    (385, 221),
    (395, 212),
    (410, 192),
    (428, 190),
    (445, 210),
    (462, 234),
    (480, 243),
    (505, 243),
    (522, 236),
    (540, 212),
    (557, 191),
    (572, 192),
    (588, 211),
    (600, 217),
    (608, 212),
)
YELLOW_GREEN = 0.965
# Its light and dark edges by row, and how much of the yellow itself they hide.
YELLOW_EDGES: Shades = (
    (5, (105, 97, 0)),
    (6, (165, 156, 0)),
    (7, (243, 234, 24)),
    (8, (249, 243, 36)),
    (9, (220, 212, 0)),
    (36, (185, 177, 0)),
    (37, (193, 186, 0)),
    (38, (219, 213, 28)),
    (39, (211, 200, 55)),
    (40, (180, 172, 10)),
)
YELLOW_HIDDEN: Table = (
    (8.4, 1),
    (9, 0.5),
    (9.8, 0),
    (33, 0),
    (35, 0.3),
    (36.5, 0.7),
    (37.5, 1),
)
# The edge of the bar above the box lights up with it, and a little beyond its sides.
LIGHT_ROWS: Shades = (
    (2.5, (170, 163, 110)),
    (3.5, (200, 192, 120)),
    (5, (150, 142, 60)),
)
LIGHT_COLUMNS: Table = (
    (285, 0),
    (330, 0.45),
    (352, 0.7),
    (380, 0.85),
    (603, 0.85),
    (640, 0.6),
    (698, 0),
)

# How far the two ends of the bar are on their way to their other colors.
GUILTY_COMES: Table = (
    (0, 0),
    (0.033, 0.12),
    (0.067, 0.29),
    (0.1, 0.51),
    (0.133, 0.7),
    (0.167, 0.86),
    (0.2, 0.95),
    (0.233, 1),
)
OTHER_COMES: Table = (
    (0, 0),
    (0.033, 0.04),
    (0.067, 0.17),
    (0.1, 0.38),
    (0.133, 0.61),
    (0.167, 0.84),
    (0.2, 0.96),
    (0.233, 1),
)
ENDS_GO: Table = (
    (0, 0),
    (0.033, 0.08),
    (0.067, 0.21),
    (0.1, 0.4),
    (0.133, 0.61),
    (0.167, 0.83),
    (0.2, 0.98),
    (0.233, 1),
)
# How much of each column belongs to the visitors. The home team's are mirrored, and
# the box for the down and the clocks between them are nobody's.
END_COLUMNS: Table = ((342, 1), (354, 0))
GUILTY = SideLook(color=(152, 143, 0))
OTHER = SideLook(color=(101, 100, 101), gray=True, lighter=1.3)
# The edges of the bar are much lighter on the guilty side than its color makes them.
# These are the places over the home team.
TOP_EDGE: Shades = (
    (0.2, (140, 135, 20)),
    (2, (205, 200, 65)),
    (3, (242, 236, 45)),
    (5, (252, 246, 60)),
)
TOP_EDGE_COLUMNS: Table = ((604, 0), (640, 0.75), (900, 0.8), (955, 0.7), (970, 0))
FOOT_EDGE: Shades = (
    (98.5, (170, 160, 40)),
    (100, (235, 220, 80)),
    (101.5, (200, 190, 60)),
)
FOOT_EDGE_COLUMNS: Table = ((700, 0), (800, 0.45), (900, 0.8), (955, 0.8), (970, 0))

# The strip on top of the bar: how high it has come out of it, all in white, and how
# much of that white is still there, with the black strip and its words below.
STRIP_LEFT, STRIP_TOP, STRIP_RIGHT, STRIP_FOOT = 18.2, -39.3, 964.8, 0.5
RISES: Table = (
    (0, 0),
    (0.033, 7),
    (0.067, 17),
    (0.1, 24.5),
    (0.133, 29.3),
    (0.167, 33),
    (0.2, 35.8),
    (0.234, 37.4),
    (0.267, 38.4),
    (0.3, 39.3),
)
WHITE_GOES: Table = (
    (0.167, 1),
    (0.2, 0.975),
    (0.234, 0.945),
    (0.267, 0.885),
    (0.3, 0.8),
    (0.334, 0.695),
    (0.367, 0.585),
    (0.4, 0.455),
    (0.434, 0.295),
    (0.467, 0.09),
    (0.5, 0),
)
WHITE_COMES: Table = (
    (0, 0),
    (0.033, 0.465),
    (0.067, 0.76),
    (0.1, 0.95),
    (0.133, 1),
)
SINKS: Table = (
    (0, 39.3),
    (0.033, 39),
    (0.067, 37.4),
    (0.1, 36),
    (0.133, 33.2),
    (0.167, 29.5),
    (0.2, 25),
    (0.234, 19.8),
    (0.267, 14),
    (0.3, 6.5),
    (0.333, 0),
)
STRIP_GOES: Table = ((0.267, 1), (0.3, 0.6), (0.333, 0))
STRIP_ROWS: Shades = (
    (-39.3, (150, 147, 100)),
    (-38.5, (190, 189, 95)),
    (-37.9, (202, 202, 90)),
    (-37.1, (120, 121, 25)),
    (-36.4, BLACK),
    (-12.3, BLACK),
    (-9.8, (23, 17, 0)),
    (-7.5, (35, 32, 0)),
    (-4.1, (50, 49, 0)),
    (-3.2, (54, 52, 0)),
    (-2.3, (73, 72, 0)),
    (-1.3, (88, 87, 0)),
    (-0.4, (122, 120, 56)),
    (0.5, (135, 132, 72)),
)
WHITE_ROWS: Shades = (
    (-39.3, (235, 235, 190)),
    (-38, (254, 255, 220)),
    (-36, (248, 248, 247)),
    (-3, (248, 248, 248)),
    (-1.5, (255, 255, 255)),
    (0, (234, 232, 234)),
)
# The gray edges at its two ends: the columns where each starts and stops.
STRIP_ENDS = ((STRIP_LEFT, 23.6), (961.3, STRIP_RIGHT))
STRIP_END_COLOR: Color = (136, 136, 143)

# The guilty team comes before the name. If both get known at once, the strip waits for
# so many seconds.
STRIP_AFTER = 0.5
# How long the words take to go over to others when more gets known.
WORDS_GO_OVER = 0.2
# Two times that are not further apart than this are the same.
SAME = 1e-6


@dataclass(frozen=True)
class Kind:
    """How one kind of the words on the strip is written."""

    letters: Letters
    foot: float


# Words of one kind, or the player with his number: an arrow is between two of these.
type Group = tuple[tuple[Kind, str], ...]

PENALTY = Kind(Letters(20.9, 735, 106, size=62, open=418, gap=0.098), -9.4)
TEAM = Kind(Letters(16.7, 480, 98, size=46, open=520, gap=0.05), -11.4)
NUMBER = Kind(Letters(13.8, 540, 100, size=51, open=477, gap=0.05), -13.5)
PLAYER = Kind(Letters(16.8, 610, 102, size=51, open=477, gap=0.089), -11.4)
WORDS_COLOR: Color = (254, 254, 254)
# All of them get smaller around this row if they are too long for the room.
WORDS_LEVEL = -19.8
WORDS_ROOM = 900
# The width, top and foot of an arrow, and the room on either side of it.
ARROW = (10.8, -32.3, -8.3)
ARROW_ROOM = 13.5
# Its colors from its left to its point.
ARROW_SHADES: Shades = (
    (0, (20, 18, 0)),
    (0.14, (50, 50, 0)),
    (0.23, (81, 81, 12)),
    (0.32, (96, 95, 5)),
    (0.4, (121, 120, 30)),
    (0.5, (145, 143, 2)),
    (0.7, (166, 162, 20)),
    (0.85, (188, 184, 50)),
    (1, (218, 215, 90)),
)
# How far the box around a number reaches beyond it, its top and its foot. So there is
# more room before the number, and after it.
NUMBER_BOX = (5.6, -34, -10.5)
NUMBER_BOX_COLOR: Color = (20, 20, 21)
NUMBER_ROOM = (3.7, 18.8)


def paint(picture: np.ndarray, stage: Stage) -> np.ndarray:
    """Return the bar with the flag on it."""
    if stage.times.flag <= 0:
        return picture
    times = _until_it_leaves(stage.times)
    board = Board(picture, stage)
    _show_ends(board, stage, times)
    _show_flag(board, stage, times)
    _show_strip(board, stage, times)
    return board.done()


def _until_it_leaves(times: Times) -> Times:
    """Return how long each part had been there when all of it began to go away.

    So nothing goes on coming then, and what was not there yet never comes.
    """
    leaves = times.leaves
    if leaves is None:
        return times

    def before(since: float | None) -> float | None:
        return None if since is None or since <= leaves else since - leaves

    return Times(
        max(times.flag - leaves, 0),
        before(times.name),
        before(times.team),
        before(times.player),
        leaves,
    )


def _going(table: Table, leaves: float | None) -> float:
    """Return the value of a table for going away: its first one until then."""
    return at(table, 0 if leaves is None else leaves)


def _finer(start: int, count: int, scale: float) -> np.ndarray:
    """Return the places on the plate of the FINER parts of so many pixels."""
    return (start + (np.arange(count * FINER) + 0.5) / FINER) / scale


def _mean(values: np.ndarray) -> np.ndarray:
    """Return the values of the pixels from those of their FINER parts."""
    return values.reshape(-1, FINER, *values.shape[1:]).mean(axis=1)


def _shade(shades: Shades, places: np.ndarray) -> np.ndarray:
    """Return the color at each of these places."""
    starts, colors = zip(*shades, strict=True)
    channels = [np.interp(places, starts, each) for each in zip(*colors, strict=True)]
    return np.stack(channels, axis=1)


@lru_cache(maxsize=32)
def _band(scale: float, box: Box, rows: Shades, columns: Table | None = None) -> Patch:
    """Return an upright rectangle whose color goes by its rows.

    How solid it is can go by its columns.
    """
    left, top, right, foot = box
    patch = fill(scale, ((left, top), (right, foot)), BLACK)
    pixels = patch.pixels.copy()
    high, wide = pixels.shape[:2]
    pixels[..., :3] = _mean(_shade(rows, _finer(patch.top, high, scale)))[:, None]
    if columns is not None:
        pixels[..., 3] *= _mean(along(columns, _finer(patch.left, wide, scale)))
    return replace(patch, pixels=pixels)


def _light(scale: float, rows: Shades, columns: Table, *, mirrored: bool) -> Patch:
    """Return a light along an edge of the bar, as strong as its columns tell."""
    if mirrored:
        columns = tuple((2 * MIDDLE - x, value) for x, value in reversed(columns))
    box = columns[0][0], rows[0][0], columns[-1][0], rows[-1][0]
    return _band(scale, box, rows, columns)


def _show_ends(board: Board, stage: Stage, times: Times) -> None:
    """Turn the guilty team's end of the bar yellow, and the other one gray."""
    against_away = stage.penalty.against_away
    if times.team is None or against_away is None or stage.tinted is None:
        return
    stays = 1 - _going(ENDS_GO, times.leaves)
    guilty = at(GUILTY_COMES, times.team) * stays
    other = at(OTHER_COMES, times.team) * stays
    if guilty <= 0:
        return
    away, home = (guilty, other) if against_away else (other, guilty)
    places = (np.arange(board.size[1]) + 0.5) / board.scale
    share = away * along(END_COLUMNS, places)
    share += home * along(END_COLUMNS, 2 * MIDDLE - places)
    # Both are the same bar, and as solid everywhere: only the colors go over.
    bar = board.picture[board.above :]
    tinted = stage.tinted[len(stage.tinted) - len(bar) :]
    bar += (tinted - bar) * share.astype(np.float32)[:, None]
    for rows, columns in (
        (TOP_EDGE, TOP_EDGE_COLUMNS),
        (FOOT_EDGE, FOOT_EDGE_COLUMNS),
    ):
        light = _light(board.scale, rows, columns, mirrored=against_away)
        board.lay(light, opacity=guilty)


def _show_flag(board: Board, stage: Stage, times: Times) -> None:
    """Lay the yellow on the box for the down, and the word on it."""
    flag, leaves, scale = times.flag, times.leaves, board.scale
    old_text = None
    if leaves is not None:
        _bring_text(board, stage, leaves)
    elif flag < GROWS[-1][0]:
        old_text = _clear_box(board, stage, flag)
    solid = at(YELLOW_COMES, flag) * _going(YELLOW_GOES, leaves)
    size = min(at(GROWS, flag), _going(SHRINKS, leaves))
    light = _light(scale, LIGHT_ROWS, LIGHT_COLUMNS, mirrored=False)
    board.lay(light, opacity=solid)
    board.lay(_shrink(_yellow(scale), scale, size), opacity=solid)
    if old_text is not None:
        board.lay(old_text, opacity=at(OLD_TEXT_GOES, flag))
    word = write(scale, WORD, WORD_LETTERS, WORD_PLACE, WORD_COLOR)
    board.lay(word, opacity=at(WORD_COMES, flag) * _going(WORD_GOES, leaves))


@lru_cache(maxsize=16)
def _yellow(scale: float) -> Patch:
    """Return the yellow box at rest."""
    patch = fill(scale, BOX_CORNERS, BLACK)
    pixels = patch.pixels.copy()
    high, wide = pixels.shape[:2]
    rows = _finer(patch.top, high, scale)
    hidden = _mean(along(YELLOW_HIDDEN, rows))[:, None, None]
    red = _mean(along(YELLOW_COLUMNS, _finer(patch.left, wide, scale)))
    plain = np.stack([red, red * YELLOW_GREEN, np.zeros_like(red)], axis=1)
    edges = _mean(_shade(YELLOW_EDGES, rows))[:, None]
    pixels[..., :3] = plain * (1 - hidden) + edges * hidden
    return replace(patch, pixels=pixels)


def _shrink(patch: Patch, scale: float, size: float) -> Patch:
    """Return a box with this much of its height. Its top stays where it is."""
    if size >= 1:
        return patch
    # An empty row below it, so that its foot stays as soft as it is.
    pixels = np.pad(patch.pixels, ((0, 1), (0, 0), (0, 0)), mode="edge")
    pixels[-1, :, 3] = 0
    first = patch.top + 0.5
    down = (1 - size) * (BOX_TOP * scale - first)
    way = np.array([[1, 0, 0], [0, size, down]], np.float32)
    high, wide = pixels.shape[:2]
    pixels = cv2.warpAffine(pixels, way, (wide, high), borderMode=cv2.BORDER_REPLICATE)
    return replace(patch, pixels=pixels)


def _cut(board: Board, layer: np.ndarray, place: tuple[slice, slice]) -> np.ndarray:
    """Return the part of a layer of the bar that is in this place on the board."""
    missing = board.size[0] - len(layer)
    rows, columns = place
    return layer[rows.start - missing : rows.stop - missing, columns]


def _has_picture(board: Board, stage: Stage) -> bool:
    """Tell whether ESPN's logo on its own ground is in the down's place."""
    place = board.part(*BESIDE_TEXT)
    whole, empty = stage.layers.whole, stage.layers.empty
    return bool((_cut(board, whole, place) != _cut(board, empty, place)).any())


def _clear_box(board: Board, stage: Stage, flag: float) -> Patch | None:
    """Let the old box shrink until only a black one is left.

    Its text is then missing, and is returned: it fades on top of the yellow.
    """
    below = fill(board.scale, BOX_CORNERS, BOX_BLACK)
    if _has_picture(board, stage):
        board.lay(below, opacity=1 - at(OLD_LOGO_GOES, flag))
        return None
    high, wide = below.pixels.shape[:2]
    top = below.top + board.above
    place = slice(top, top + high), slice(below.left, below.left + wide)
    colors = _cut(board, stage.layers.empty, place)[..., :3]
    pixels = below.pixels.copy()
    pixels[: colors.shape[0], : colors.shape[1], :3] = colors
    board.lay(below)
    old = _shrink(replace(below, pixels=pixels), board.scale, at(SHRINKS, flag))
    board.lay(old, opacity=at(OLD_BOX_GOES, flag))
    place = board.part(*BOX)
    text = _cut(board, stage.layers.text, place).astype(np.float32)
    return Patch(text, place[1].start, place[0].start - board.above)


def _bring_text(board: Board, stage: Stage, leaves: float) -> None:
    """Let what comes after the flag fade in, in its box."""
    share = at(NEW_TEXT_COMES, leaves)
    if _has_picture(board, stage):
        board.lay(fill(board.scale, BOX_CORNERS, BOX_BLACK), opacity=1 - share)
        return
    place = board.part(*BOX)
    empty = _cut(board, stage.layers.empty, place)[..., :3].astype(np.float32)
    box = board.picture[place][..., :3]
    box += (empty - box) * (1 - share)


def _strip_since(name: float, team: float | None) -> float:
    """Return for how long the strip has been coming, by when the name got known.

    It lets the guilty team go first, but only if that one is not later than the name.
    """
    if team is None or team < name - SAME:
        return name
    return min(name, team - STRIP_AFTER)


def _show_strip(board: Board, stage: Stage, times: Times) -> None:
    """Show the strip on top of the bar, with its words."""
    if times.name is None or not stage.penalty.name:
        return
    # Drawn before anything moves, as it takes a while the first time.
    lines = [
        (_write_words(board.scale, words), opacity)
        for words, opacity in _find_words(stage, times)
    ]
    since, leaves = _strip_since(times.name, times.team), times.leaves
    high = min(at(RISES, since), _going(SINKS, leaves))
    if high <= 0:
        return
    white = max(at(WHITE_GOES, since), _going(WHITE_COMES, leaves))
    # The tab of a two-point play is there too, and a little higher.
    board.picture[: board.above, :, 3] *= 1 - min(high / -STRIP_TOP, 1)
    scale, down = board.scale, -STRIP_TOP - high
    strip = STRIP_LEFT, STRIP_TOP, STRIP_RIGHT, STRIP_FOOT
    # What has not come out of the bar yet is not to be seen on it.
    foot = ceil(STRIP_FOOT * scale) / scale
    shown = STRIP_LEFT - 2, STRIP_TOP - 2, STRIP_RIGHT + 2, foot
    if white < 1:
        board.lay(_band(scale, strip, STRIP_ROWS), down=down, inside=shown)
        for left, right in STRIP_ENDS:
            end = fill(scale, ((left, -37), (right, -1)), STRIP_END_COLOR)
            board.lay(end, down=down, inside=shown)
        for patches, opacity in lines:
            for patch in patches:
                board.lay(patch, opacity=opacity)
    white *= _going(STRIP_GOES, leaves)
    board.lay(_band(scale, strip, WHITE_ROWS), down=down, inside=shown, opacity=white)


def _find_words(
    stage: Stage, times: Times
) -> tuple[tuple[tuple[Group, ...], float], ...]:
    """Return the words on the strip, and how solid they are.

    When the team or the player gets known after the name, the words go over to those
    with that part.
    """
    parts = times.team, times.player
    known = (part is not None for part in parts)
    words = _pick_words(stage.display, stage.penalty, *known)
    name = times.name or 0
    late = [part for part in parts if part is not None and part < name - SAME]
    newest = min(late, default=WORDS_GO_OVER)
    if newest >= WORDS_GO_OVER:
        return ((words, 1),)
    before = (part is not None and part > newest + SAME for part in parts)
    old = _pick_words(stage.display, stage.penalty, *before)
    share = newest / WORDS_GO_OVER
    return (old, 1 - share), (words, share)


def _pick_words(
    display: Display, penalty: Penalty, has_team: bool, has_player: bool
) -> tuple[Group, ...]:
    """Return the words on the strip. What is not known is left out."""
    groups: list[Group] = [((PENALTY, penalty.name.upper()),)]
    if has_team and penalty.against_away is not None:
        city, nickname = display.home_name, display.home_nickname
        if penalty.against_away:
            city, nickname = display.away_name, display.away_nickname
        team = find_team(city, nickname).name
        if team:
            groups.append(((TEAM, team.upper()),))
    player = f"{penalty.first_name} {penalty.last_name}".strip().upper()
    if has_player and player:
        number = () if penalty.number is None else ((NUMBER, str(penalty.number)),)
        groups.append((*number, (PLAYER, player)))
    return tuple(groups)


def _smaller(row: float, size: float) -> float:
    """Return where a row of the words is when they are this much of their size."""
    return WORDS_LEVEL + (row - WORDS_LEVEL) * size


@lru_cache(maxsize=16)
def _write_words(scale: float, groups: tuple[Group, ...]) -> tuple[Patch, ...]:
    """Return the words on the strip, with the arrows between them, in its middle."""
    x = 0.0
    words: list[tuple[float, Kind, str]] = []
    arrows = []
    for group in groups:
        if words:
            arrows.append(x + ARROW_ROOM)
            x += 2 * ARROW_ROOM + ARROW[0]
        for kind, text in group:
            x += NUMBER_ROOM[0] if kind is NUMBER else 0
            words.append((x, kind, text))
            x += text_width(text, kind.letters)
            x += NUMBER_ROOM[1] if kind is NUMBER else 0
    size = min(WORDS_ROOM / x, 1)
    start = MIDDLE - x * size / 2
    patches = [_arrow(scale, start + left * size, size) for left in arrows]
    for left, kind, text in words:
        place = start + left * size, _smaller(kind.foot, size)
        letters = replace(kind.letters, height=kind.letters.height * size)
        if kind is NUMBER:
            around, top, foot = NUMBER_BOX
            right = place[0] + text_width(text, letters) + around * size
            upper = place[0] - around * size, _smaller(top, size)
            box = upper, (right, _smaller(foot, size))
            patches.append(fill(scale, box, NUMBER_BOX_COLOR))
        patches.append(write(scale, text, letters, place, WORDS_COLOR, before=0))
    return tuple(patches)


def _arrow(scale: float, left: float, size: float) -> Patch:
    """Return an arrow between two words, which gets lighter toward its point."""
    wide = ARROW[0] * size
    top, foot = (_smaller(row, size) for row in ARROW[1:])
    middle, back = (top + foot) / 2, left + wide * 0.52
    corners = (
        (left, top),
        (back, top),
        (left + wide, middle),
        (back, foot),
        (left, foot),
    )
    patch = fill(scale, corners, BLACK)
    pixels = patch.pixels.copy()
    places = (_finer(patch.left, pixels.shape[1], scale) - left) / wide
    pixels[..., :3] = _mean(_shade(ARROW_SHADES, places))
    return replace(patch, pixels=pixels)


FLAG = Flag(
    paint,
    rise=40,
    flag=0.333,
    name=1,
    team=0.233,
    player=WORDS_GO_OVER,
    leaves=0.333,
    guilty=GUILTY,
    other=OTHER,
)
