"""Prime's flag.

A shield opens in the down's box and wipes it yellow, its mark beside that turns gold,
and gold lines run along the edges of the bar. The penalty and the player stand on a
black tab above the guilty team, and the lines stay on its side only.

What is beside the middle is given for the home team, and mirrored for the visitors.
"""

from dataclasses import replace
from functools import lru_cache

import numpy as np

from athc.scorebug.changes import Table, along, at
from athc.scorebug.penalty.parts import (
    BLACK,
    Board,
    Flag,
    Letters,
    Patch,
    Point,
    Stage,
    fill,
    text_width,
    write,
)
from athc.scorebug.teams import Color

# Places downward and the color there.
type Shades = tuple[tuple[float, Color], ...]

# Of the whole bar.
MIDDLE = 446.5

# The wipe. All of its edges have the shape of a shield around one point, which is so
# much higher than half its width. Each goes by how far from that point it is at the top
# of the box. Then how wide the shield is from its own top, 0, to its tip, 1.
SHIELD = (441.5, 31.5)
SHIELD_HIGH = 2.06
SHIELD_WIDE: Table = (
    (0.25, 1),
    (0.358, 0.975),
    (0.414, 0.95),
    (0.49, 0.9),
    (0.572, 0.845),
    (0.622, 0.81),
    (0.673, 0.735),
    (0.736, 0.65),
    (0.8, 0.52),
    (0.9, 0.27),
    (1, 0),
)
BOX_TOP = 7
# How far the shield itself has grown, and two stripes that are ahead of it: where each
# starts, and how far it reaches.
WIPE: Table = (
    (0, 0),
    (0.033, 16),
    (0.067, 34.5),
    (0.1, 44),
    (0.133, 48.5),
    (0.167, 52),
    (0.2, 55),
    (0.234, 67.5),
    (0.267, 75.5),
    (0.3, 80.5),
    (0.334, 82.5),
    (0.367, 84.5),
)
STRIPES: tuple[tuple[float, Table], ...] = (
    (
        83.5,
        (
            (0.033, 83.5),
            (0.067, 86.5),
            (0.1, 86.5),
            (0.133, 91.5),
            (0.167, 99.5),
            (0.2, 104.5),
            (0.234, 108.5),
            (0.267, 110.5),
            (0.3, 113.5),
            (0.334, 114.5),
            (0.4, 114.5),
            (0.434, 120.5),
            (0.467, 127.5),
            (0.5, 131.5),
            (0.534, 134.5),
            (0.567, 139),
        ),
    ),
    (
        138,
        (
            (0.1, 138),
            (0.133, 140),
            (0.3, 140),
            (0.334, 146.5),
            (0.367, 158),
            (0.4, 200),
        ),
    ),
)
# Thin lines between them, when they come, and how solid they are.
THIN_LINES = ((59.5, 0.033), (112.5, 0.1))
THIN = 0.7
WIPED = 0.567
# No edge is further away than this in the box or the mark.
WIDEST = 260

# So much wider than the box is the yellow one, to cover its soft edges.
WIDER = 0.8
# The colors of the box from its top to its foot, when it opens and at rest, and how far
# it is on its way to those.
YELLOW: Shades = (
    (7, (180, 150, 60)),
    (10, (226, 200, 55)),
    (13, (231, 222, 54)),
    (28, (237, 229, 45)),
    (30, (235, 219, 30)),
    (33, (230, 204, 10)),
    (52, (231, 200, 15)),
    (53, (214, 188, 100)),
)
ORANGE: Shades = (
    (7, (181, 146, 88)),
    (8, (170, 134, 72)),
    (10, (193, 150, 50)),
    (13, (225, 165, 52)),
    (15, (234, 174, 54)),
    (28, (235, 175, 50)),
    (30, (222, 159, 30)),
    (32, (213, 146, 12)),
    (52, (212, 145, 15)),
    (53, (222, 172, 104)),
)
TURNS_ORANGE: Table = (
    (0.033, 0.9),
    (0.067, 0),
    (0.2, 0.05),
    (0.334, 0.15),
    (0.434, 0.34),
    (0.534, 0.52),
    (0.634, 0.7),
    (0.734, 0.86),
    (0.8, 1),
)

# FLAG, whose letters come one by one from the right, the first ones the furthest: how
# much of that way each has, and how solid it is. Until then its outline shows.
FLAG_LETTERS = Letters(30, 907, 122, -10, 34, 451)
FLAG_FOOT = 46.4
# Where each letter starts.
WORD = (("F", 426.3), ("L", 451.8), ("A", 479), ("G", 507.9))
LETTER_WAYS = (1, 0.55, 0.25, 0.1)
LETTERS_COME: Table = (
    (0.233, 11),
    (0.267, 9),
    (0.3, 6.6),
    (0.334, 4.6),
    (0.367, 3.6),
    (0.4, 2),
    (0.434, 1.2),
    (0.467, 0.8),
    (0.5, 0.4),
    (0.534, 0),
)
LETTERS_SOLID: tuple[Table, ...] = (
    (
        (0.233, 0),
        (0.267, 0.7),
        (0.3, 0),
        (0.334, 0.8),
        (0.367, 0),
        (0.4, 0.95),
        (0.434, 1),
    ),
    (
        (0.334, 0),
        (0.367, 0.75),
        (0.4, 0),
        (0.434, 0.8),
        (0.467, 0),
        (0.5, 1),
    ),
    (
        (0.267, 0),
        (0.3, 0.65),
        (0.334, 0),
        (0.367, 0.75),
        (0.4, 0),
        (0.434, 1),
    ),
    (
        (0.434, 0),
        (0.467, 0.75),
        (0.5, 0),
        (0.534, 0.85),
        (0.567, 0),
        (0.6, 1),
    ),
)
# When the outline of each comes, and how solid it is.
OUTLINES = (0.267, 0.28, 0.317, 0.317)
OUTLINE = 0.35
# The upper half of the box is lighter, and so are the letters there.
HALF = 30.5
INKS: tuple[tuple[float, float, Color], ...] = (
    (7, HALF, (64, 54, 62)),
    (HALF, 53.5, (30, 20, 22)),
)
# How far down it rolls out at the foot of the box.
WORD_GOES: Table = (
    (0, 0),
    (0.033, 3),
    (0.067, 4.5),
    (0.1, 7.5),
    (0.133, 11.5),
    (0.167, 18),
    (0.2, 31.5),
    (0.234, 40),
)
# Then the same wipe uncovers the next down, so much faster than it came.
UNCOVERS = 0.2
FASTER = 1.9

# The mark beside the box: where it is, its gold, how light a pixel is that has none of
# it and one that has all, and how much of it there is.
MARK = ((300, 12), (370, 12), (380, 48), (307.5, 48))
GOLD: Color = (229, 174, 18)
DARK, LIGHT = 75, 180
MARK_TURNS: Table = (
    (0, 0),
    (0.033, 1),
    (0.067, 0.5),
    (0.1, 1),
    (0.133, 0.5),
    (0.167, 1),
    (0.2, 0.5),
    (0.234, 1),
)

# The lines at the edges of the bar: a faint glow, a dark line around, and the gold.
UPPER_LINE = (
    (((487, 0), (871, 1.3), (871, 4), (487, 3)), (152, 118, 34), 0.5),
    (
        ((488, 1.6), (643, 2.4), (871, 2.9), (867.5, 7.2), (643, 7.6), (485.5, 6.9)),
        (88, 65, 0),
        1,
    ),
    (
        ((489, 2.8), (643, 3.5), (869.5, 4), (866.5, 7.1), (643, 6.8), (487, 6.1)),
        (226, 207, 88),
        1,
    ),
)
LOWER_LINE = (
    (
        (
            (446.5, 88),
            (533, 89),
            (643, 90.5),
            (743, 92.8),
            (824, 95),
            (824, 97),
            (743, 94.5),
            (643, 92),
            (533, 90.5),
            (446.5, 89.5),
        ),
        (140, 110, 50),
        0.6,
    ),
    (
        (
            (446.5, 84.9),
            (690, 84.9),
            (690, 85.5),
            (828.5, 85.5),
            (824.5, 95),
            (743, 92.8),
            (643, 90.6),
            (533, 89),
            (446.5, 88.3),
        ),
        (92, 66, 0),
        1,
    ),
    (
        (
            (446.5, 86),
            (643, 86),
            (743, 85.3),
            (827, 85.3),
            (823, 94),
            (743, 91.7),
            (643, 89.5),
            (533, 87.9),
            (446.5, 87.2),
        ),
        (234, 213, 40),
        1,
    ),
)
# They run from the middle outward, from three places at once: how far from the middle
# of the bar each part starts, and how far it reaches. Those of the lower line are
# further in.
LINE_RUNS: tuple[tuple[float, Table], ...] = (
    (
        0,
        (
            (0.334, 40),
            (0.367, 124.5),
            (0.4, 159.5),
            (0.434, 184.5),
            (0.467, 199.5),
            (0.5, 209.5),
            (0.534, 216.5),
            (0.567, 221.5),
            (0.6, 225),
        ),
    ),
    (
        224.5,
        (
            (0.334, 224.5),
            (0.367, 228),
            (0.5, 228),
            (0.534, 252.5),
            (0.567, 283.5),
            (0.6, 299.5),
            (0.634, 309.5),
            (0.667, 315.5),
            (0.7, 321.5),
            (0.734, 327),
        ),
    ),
    (
        326.5,
        (
            (0.334, 326.5),
            (0.367, 331.5),
            (0.4, 331.5),
            (0.434, 353.5),
            (0.467, 381.5),
            (0.5, 399.5),
            (0.534, 409.5),
            (0.567, 415.5),
            (0.6, 426),
        ),
    ),
)
LOWER_RUNS = 22
LINES_START = 0.334
LINES_THERE = 0.734
# They go the same way back: those of the other team so long after the name comes, and
# all of them so long after the flag begins to go if there is a tab.
OTHER_WAITS = 0.133
LINES_WAIT = 0.1

# The tab, its colors downward, and its lighter part. Its foot is behind the bar. The
# real one reaches 3 pixels over the end of the bar.
TAB_TOP, TAB_FOOT = -46.5, 2.2
TAB = ((505.5, TAB_TOP), (892.5, TAB_TOP), (873.5, TAB_FOOT), (483, TAB_FOOT))
TAB_SHADES: Shades = (
    (-46, (12, 9, 6)),
    (-36, (6, 5, 4)),
    (-10, (6, 5, 5)),
    (-4, (18, 10, 5)),
    (-1, (46, 26, 3)),
    (1, (74, 51, 0)),
)
TAB_LIGHT = ((690, TAB_TOP), (892.5, TAB_TOP), (877, -5), (757, -26))
TAB_LIGHTER: Color = (28, 23, 5)
# The lines along its sides and its top, and how solid they are along the bar.
SIDES = (
    ((505, TAB_TOP), (507, TAB_TOP), (484.5, TAB_FOOT), (482.5, TAB_FOOT)),
    ((891.5, TAB_TOP), (893, TAB_TOP), (874, TAB_FOOT), (872.5, TAB_FOOT)),
)
TOP = ((505, -47.1), (893, -47.1), (892.3, -45.7), (504.5, -45.7))
FRAME: Color = (140, 134, 130)
FRAME_FADES: Table = ((500, 1), (700, 0.6), (880, 0.25))
# How far the tab leans outward in each row upward.
LEAN = 0.47
# How far its frame, the tab in it and the text still are from their places.
FRAME_RISES: Table = (
    (0, 49),
    (0.033, 35.5),
    (0.067, 24.5),
    (0.1, 18.5),
    (0.133, 13.5),
    (0.167, 10.5),
    (0.2, 8),
    (0.234, 5.5),
    (0.267, 4.5),
    (0.3, 3.5),
    (0.367, 2),
    (0.467, 0.5),
    (0.534, 0),
)
TAB_RISES: Table = (
    (0.234, 49),
    (0.267, 41),
    (0.3, 27),
    (0.334, 18),
    (0.367, 12),
    (0.4, 8),
    (0.434, 5),
    (0.467, 3),
    (0.5, 1.5),
    (0.534, 0.5),
    (0.567, 0),
)
TEXT_RISES: Table = (
    (0.234, 52),
    (0.267, 43),
    (0.3, 31.5),
    (0.334, 21.5),
    (0.367, 14.5),
    (0.4, 9.5),
    (0.434, 6.5),
    (0.467, 4.5),
    (0.5, 3),
    (0.534, 2),
    (0.567, 1.3),
    (0.6, 0.5),
    (0.634, 0),
)
TAB_FALLS: Table = (
    (0.033, 0),
    (0.067, 0.5),
    (0.1, 1.5),
    (0.133, 2),
    (0.167, 3.5),
    (0.2, 5),
    (0.234, 6.5),
    (0.267, 9.5),
    (0.3, 12.5),
    (0.334, 17),
    (0.367, 22),
    (0.4, 28),
    (0.434, 34),
    (0.467, 40.5),
    (0.5, 49),
)

# The player over the name of the penalty, and that alone in the middle of the tab. Each
# row is in the middle of the tab at its own height.
NUMBER_LETTERS = Letters(19, 790, 87, 0, 29, 472, -0.03)
PLAYER_LETTERS = Letters(19, 830, 122, 0, 36, 459, 0.045)
NAME_LETTERS = Letters(17.8, 663, 100, 0, 70, 600, -0.01)
PLAYER_PLACE = (693.5, -23.5)
NAME_PLACE = (683.3, -1)
NAME_ALONE = (688.5, -13.2)
TEXT: Color = (232, 177, 40)
ROOM = 350
# The line between number and name: the room it takes and where in it it is, how wide it
# is, how far under the top of the letters it starts and under their foot it ends, and
# its color.
BAR_ROOM, BAR_PLACE = 14.5, 6.8
BAR = 1.9
BAR_FROM, BAR_TO = 0.5, 0.2
BAR_COLOR: Color = (205, 172, 90)
# How long a player who comes later takes.
PLAYER_COMES = 0.2

LEAVES = 0.5


def paint(picture: np.ndarray, stage: Stage) -> np.ndarray:
    """Return the bar with the flag on it."""
    board = Board(picture, stage)
    times = stage.times
    if times.flag > 0 and (times.leaves is None or times.leaves < LEAVES):
        _paint_tab(board, stage)
        _paint_box(board, stage)
        _paint_word(board, stage)
        _paint_lines(board, stage)
    return board.done()


def _across(x: float, away: bool | None) -> float:
    """Return a place on the home team's side, or the visitors' one opposite it."""
    return 2 * MIDDLE - x if away else x


def _mirrored(corners: tuple[Point, ...], away: bool | None) -> tuple[Point, ...]:
    """Return the corners of a shape on the home team's side, or on the other one."""
    return tuple((_across(x, away), y) for x, y in corners)


def _shade(patch: Patch, scale: float, shades: Shades) -> np.ndarray:
    """Return the pixels of a patch in the colors that the rows of the plate have."""
    rows = (patch.top + np.arange(len(patch.pixels)) + 0.5) / scale - 0.5
    places, colors = zip(*shades, strict=True)
    pixels = patch.pixels.copy()
    for channel, values in enumerate(zip(*colors, strict=True)):
        pixels[..., channel] = np.interp(rows, places, values)[:, None]
    return pixels


def _join(patches: list[Patch]) -> Patch:
    """Return patches on top of each other, the last one uppermost, as one."""
    left, top = min(each.left for each in patches), min(each.top for each in patches)
    right = max(each.left + each.pixels.shape[1] for each in patches)
    foot = max(each.top + len(each.pixels) for each in patches)
    joined = np.zeros((foot - top, right - left, 4), np.float32)
    for each in patches:
        y, x = each.top - top, each.left - left
        high, wide = each.pixels.shape[:2]
        below = joined[y : y + high, x : x + wide]
        share = each.pixels[..., 3:] / 255
        under = below[..., 3:] / 255 * (1 - share)
        solid = share + under
        colors = each.pixels[..., :3] * share + below[..., :3] * under
        below[..., :3] = colors / np.maximum(solid, 1e-3)
        below[..., 3:] = solid * 255
    return Patch(joined, left, top)


# The wipe over the box.


@lru_cache(maxsize=16)
def _rings(scale: float, left: int, top: int, right: int, foot: int) -> np.ndarray:
    """Return for each pixel which edge is there, by its place at the top of the box."""
    halves = np.arange(0.5, WIDEST, 0.5)

    def reach(y: float) -> np.ndarray:
        """Return how far to the side shields of all these sizes are in a row."""
        down = (y - SHIELD[1]) / (halves * SHIELD_HIGH) + 0.5
        return np.where((down < 0) | (down > 1), -1, halves * along(SHIELD_WIDE, down))

    # A shield that does not get up to the top of the box goes by its full width.
    tops = reach(BOX_TOP)
    tops = np.where(tops < 0, halves, tops)
    away = np.abs((np.arange(left, right) + 0.5) / scale - SHIELD[0])
    rows = (np.arange(top, foot) + 0.5) / scale
    return np.array([np.interp(away, reach(y), tops) for y in rows], np.float32)


def _wiped(board: Board, seconds: float) -> np.ndarray:
    """Return how much of each pixel of the whole picture the wipe has reached."""
    wiped = np.zeros(board.size, np.float32)
    if seconds <= 0:
        return wiped
    if seconds >= WIPED:
        return wiped + 1
    rows, columns = board.part(290, 5, 606, 58)
    place = columns.start, rows.start - board.above, columns.stop
    rings = _rings(board.scale, *place, rows.stop - board.above)

    def between(start: float, end: float) -> np.ndarray:
        inner = ((rings - start) * board.scale + 0.5).clip(0, 1)
        return inner * ((end - rings) * board.scale + 0.5).clip(0, 1)

    share = between(-WIDEST, at(WIPE, seconds))
    for start, reaches in STRIPES:
        # Less than that would be a broken line.
        if (end := at(reaches, seconds)) > start + 0.5:
            share = np.maximum(share, between(start, end))
    for ring, comes in THIN_LINES:
        if seconds >= comes:
            share = np.maximum(share, between(ring - 1, ring + 1) * THIN)
    wiped[rows, columns] = share
    return wiped


@lru_cache(maxsize=16)
def _box(scale: float, corners: tuple[Point, ...]) -> tuple[Patch, Patch]:
    """Return the box as it opens, and at rest."""
    wider = tuple((x + (WIDER if x > SHIELD[0] else -WIDER), y) for x, y in corners)
    shape = fill(scale, wider, BLACK)
    one, other = (
        replace(shape, pixels=_shade(shape, scale, shades))
        for shades in (YELLOW, ORANGE)
    )
    return one, other


def _paint_box(board: Board, stage: Stage) -> None:
    """Paint the box and the mark beside it."""
    times = stage.times
    there = _wiped(board, times.flag)
    if times.leaves is not None:
        there = there * (1 - _wiped(board, (times.leaves - UNCOVERS) * FASTER))
    # A banner can lie over the mark, also as the next thing that is there.
    covered = stage.display.play in stage.bar.no_down_picture
    covered = covered or times.leaves is not None
    if covered:
        _uncover(board, stage, there)
    _paint_mark(board, stage, there if covered else None)
    first, last = _box(stage.scale, stage.bar.down_box)
    turned = at(TURNS_ORANGE, times.flag)
    pixels = first.pixels * (1 - turned) + last.pixels * turned
    board.lay(replace(first, pixels=pixels), mask=there)


def _uncover(board: Board, stage: Stage, there: np.ndarray) -> None:
    """Show the mark again where a banner over it and the box is wiped away."""
    box = stage.bar.no_down_box
    if box is None:
        return
    ground = _cut(stage, fill(stage.scale, box, BLACK))
    board.lay(ground, mask=there)


def _cut(stage: Stage, shape: Patch) -> Patch:
    """Return what the bar without a down has inside a shape."""
    empty = stage.layers.empty
    rows, columns = empty.shape[:2]
    high, wide = shape.pixels.shape[:2]
    left, top = max(shape.left, 0), max(shape.top, 0)
    right, foot = min(shape.left + wide, columns), min(shape.top + high, rows)
    pixels = empty[top:foot, left:right].astype(np.float32)
    inside = slice(top - shape.top, foot - shape.top), slice(left - shape.left, None)
    solid = shape.pixels[inside][:, : pixels.shape[1], 3:]
    pixels[..., 3:] *= solid / 255
    return Patch(pixels, left, top)


def _paint_mark(board: Board, stage: Stage, there: np.ndarray | None) -> None:
    """Turn the network's mark gold, by how light each pixel of it is."""
    mark = _cut(stage, fill(stage.scale, MARK, BLACK))
    light = mark.pixels[..., :3].max(2)
    mark.pixels[..., 3] *= ((light - DARK) / (LIGHT - DARK)).clip(0, 1)
    mark.pixels[..., :3] = GOLD
    board.lay(mark, opacity=at(MARK_TURNS, stage.times.flag), mask=there)


# The word in it.


@lru_cache(maxsize=64)
def _letter(scale: float, number: int, ink: Color, outline: bool) -> Patch:
    """Return one letter of FLAG in its place, or only its outline."""
    letter, left = WORD[number]
    patch = write(scale, letter, FLAG_LETTERS, (left, FLAG_FOOT), ink, 0)
    if not outline:
        return patch
    pixels = patch.pixels.copy()
    # Only the pixels that the letter covers in part.
    solid = pixels[..., 3] / 255
    pixels[..., 3] = solid * (1 - solid) * 4 * 255
    return replace(patch, pixels=pixels)


def _paint_word(board: Board, stage: Stage) -> None:
    """Paint FLAG, whose letters come one by one."""
    times = stage.times
    down = 0 if times.leaves is None else at(WORD_GOES, times.leaves)
    if down >= WORD_GOES[-1][1]:
        return
    right = at(LETTERS_COME, times.flag)
    for top, foot, ink in INKS:
        inside = (360, top, 610, foot)
        for number, way in enumerate(LETTER_WAYS):
            solid = at(LETTERS_SOLID[number], times.flag)
            move = {"right": right * way, "down": down, "inside": inside}
            board.lay(_letter(stage.scale, number, ink, False), opacity=solid, **move)
            if solid < 1 and times.flag >= OUTLINES[number]:
                outline = _letter(stage.scale, number, ink, True)
                board.lay(outline, opacity=OUTLINE * (1 - solid), **move)


# The gold lines along the edges of the bar.


@lru_cache(maxsize=32)
def _line(scale: float, upper: bool, away: bool) -> Patch:
    """Return one of the lines on one side of the bar."""
    return _join(
        [
            fill(scale, _mirrored(corners, away), color, opacity=opacity)
            for corners, color, opacity in (UPPER_LINE if upper else LOWER_LINE)
        ]
    )


def _paint_lines(board: Board, stage: Stage) -> None:
    """Paint the lines, as far as they have run on each side."""
    times, guilty = stage.times, stage.penalty.against_away
    for away in (True, False):
        seconds = times.flag
        if times.team is not None and guilty is not None and away is not guilty:
            seconds = min(seconds, LINES_THERE + OTHER_WAITS - times.team)
        if times.leaves is not None:
            wait = 0 if times.name is None else LINES_WAIT
            seconds = min(seconds, LINES_THERE + wait - times.leaves)
        if seconds <= LINES_START:
            continue
        for upper in (True, False):
            mask = None
            if seconds < LINES_THERE:
                mask = _run(board, seconds, 0 if upper else LOWER_RUNS)
            board.lay(_line(stage.scale, upper, away), mask=mask)


def _run(board: Board, seconds: float, further_in: float) -> np.ndarray:
    """Return how much of each pixel the lines have reached."""
    columns = (np.arange(board.size[1]) + 0.5) / board.scale
    away = np.abs(columns - MIDDLE) + further_in
    reached = np.zeros(board.size[1], np.float32)
    for start, reaches in LINE_RUNS:
        inner = ((away - start) * board.scale + 0.5).clip(0, 1)
        outer = ((at(reaches, seconds) - away) * board.scale + 0.5).clip(0, 1)
        reached = np.maximum(reached, inner * outer)
    return np.broadcast_to(reached, board.size)


# The tab with the penalty and the player.


@lru_cache(maxsize=16)
def _tab(scale: float, away: bool | None) -> tuple[Patch, Patch, Patch]:
    """Return the tab, the lines along its sides, and the one along its top."""
    shape = fill(scale, _mirrored(TAB, away), BLACK)
    dark = replace(shape, pixels=_shade(shape, scale, TAB_SHADES))
    light = fill(scale, _mirrored(TAB_LIGHT, away), TAB_LIGHTER)
    sides = _join([fill(scale, _mirrored(each, away), FRAME) for each in SIDES])
    top = fill(scale, _mirrored(TOP, away), FRAME)
    return _join([dark, light]), _fade(sides, scale, away), _fade(top, scale, away)


def _fade(patch: Patch, scale: float, away: bool | None) -> Patch:
    """Return a part of the frame, fainter toward the end of the bar."""
    columns = (patch.left + np.arange(patch.pixels.shape[1]) + 0.5) / scale
    pixels = patch.pixels.copy()
    places = 2 * MIDDLE - columns if away else columns
    pixels[..., 3] *= along(FRAME_FADES, places)
    return replace(patch, pixels=pixels)


def _paint_tab(board: Board, stage: Stage) -> None:
    """Paint the tab above the guilty team, with what is known of the penalty."""
    times, away = stage.times, stage.penalty.against_away
    if times.name is None or away is None:
        return
    falls = 0 if times.leaves is None else at(TAB_FALLS, times.leaves)
    tab, sides, top = _tab(stage.scale, away)
    frame = at(FRAME_RISES, times.name) + falls
    board.lay(sides, inside=(0, TAB_TOP + frame, 2 * MIDDLE, TAB_FOOT))
    inside = (0, TAB_TOP + at(TAB_RISES, times.name) + falls, 2 * MIDDLE, TAB_FOOT)
    board.lay(tab, inside=inside)
    lean = LEAN if away else -LEAN
    board.lay(top, right=frame * lean, down=frame, inside=(0, -60, 900, TAB_FOOT))
    down = at(TEXT_RISES, times.name) + falls
    for patch, opacity in _texts(stage):
        board.lay(patch, down=down, opacity=opacity, inside=inside)


def _texts(stage: Stage) -> list[tuple[Patch, float]]:
    """Return what stands on the tab, and how solid each part of it is."""
    times, penalty = stage.times, stage.penalty
    name = penalty.name.upper()
    if times.player is None or times.name is None:
        return [(_name(stage.scale, name, NAME_ALONE, penalty.against_away), 1)]
    # One that was known together with the penalty comes with it.
    late = times.player < times.name
    there = min(times.player / PLAYER_COMES, 1) if late else 1
    texts = [
        (each, there)
        for each in _player(
            stage.scale, *player_says(stage), bool(penalty.against_away)
        )
    ]
    texts.append((_name(stage.scale, name, NAME_PLACE, penalty.against_away), there))
    if there < 1:
        alone = _name(stage.scale, name, NAME_ALONE, penalty.against_away)
        texts.append((alone, 1 - there))
    return texts


def _name(scale: float, name: str, place: Point, away: bool | None) -> Patch:
    """Return the name of the penalty."""
    x, foot = place
    return write(scale, name, NAME_LETTERS, (_across(x, away), foot), TEXT, room=ROOM)


def player_says(stage: Stage) -> tuple[str, str]:
    """Return the number and the name of the player; empty is what is not known."""
    penalty = stage.penalty
    number = "" if penalty.number is None else str(penalty.number)
    return number, (penalty.last_name or penalty.first_name).upper()


@lru_cache(maxsize=32)
def _player(scale: float, number: str, name: str, away: bool) -> tuple[Patch, ...]:
    """Return the row with the player: the number, a line and the name."""
    letters = PLAYER_LETTERS
    middle, foot = _across(PLAYER_PLACE[0], away), PLAYER_PLACE[1]
    if not number:
        return (write(scale, name, letters, (middle, foot), TEXT, room=ROOM),)
    first = text_width(number, NUMBER_LETTERS)
    wide = first + BAR_ROOM + text_width(name, letters)
    # Smaller around the same middle height if it is too long.
    small = min(ROOM / wide, 1)
    foot -= letters.height * (1 - small) / 2
    left, right = middle - wide * small / 2, middle + wide * small / 2
    bar = left + (first + BAR_PLACE) * small
    height = letters.height * small
    corners = (
        (bar - BAR / 2, foot - height + BAR_FROM),
        (bar + BAR / 2, foot + BAR_TO),
    )
    digits = replace(NUMBER_LETTERS, height=height)
    return (
        write(scale, number, digits, (left, foot), TEXT, 0),
        fill(scale, corners, BAR_COLOR),
        write(scale, name, replace(letters, height=height), (right, foot), TEXT, 1),
    )


FLAG = Flag(
    paint,
    rise=48,
    flag=0.8,
    name=0.65,
    team=0.55,
    player=PLAYER_COMES,
    leaves=LEAVES,
    needs_team=True,
)
