"""Netflix's flag: the clock's box glows gold, and a strip opens above the bar.

All was measured on its broadcasts of 2026, picture by picture. Only how the strip goes
away was never seen: it does so the way it came.
"""

from dataclasses import dataclass, replace
from functools import lru_cache

import cv2
import numpy as np

from athc.scorebug.changes import Table, along, at
from athc.scorebug.display import Penalty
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

# A place, and the color there with how solid it is, from 0 to 1.
type Profile = tuple[tuple[float, float, float, float, float], ...]

WIDTH = 886
MIDDLE = WIDTH / 2
# How finely the box is looked at for each pixel, so that its edges are smooth.
FINE = 3

# The clock's box: left, top, right and bottom. Its foot is a curve, which ends at this
# row in the middle and further down at the sides.
BOX = (318, 5, 568, 107)
BOX_HALF = 123
BOX_FOOT, BOX_CURVE = 95.5, 0.0006
# From this row on the bar itself ends before that foot does.
BOX_ENDS = 88
# What stands in the down's place is there, and goes behind this row.
DOWN_BOX = (322, 7, 565, 45)
DOWN_FOOT = 42
# The box by its rows: without the color of a team, and lit by the flag.
DARK_ROWS: Profile = (
    (6, 34, 32, 32, 1),
    (26, 33, 33, 33, 1),
    (46, 39, 39, 39, 1),
    (62, 46, 43, 44, 1),
    (78, 54, 54, 54, 1),
    (90, 59, 58, 57, 1),
)
GOLD_ROWS: Profile = (
    (6, 35, 33, 30, 1),
    (18, 33, 31, 30, 1),
    (26, 37, 34, 30, 1),
    (34, 43, 39, 29, 1),
    (42, 54, 47, 24, 1),
    (50, 70, 59, 22, 1),
    (58, 90, 74, 20, 1),
    (66, 106, 86, 15, 1),
    (74, 122, 96, 11, 1),
    (82, 137, 105, 12, 1),
    (90, 145, 114, 13, 1),
)
# The same by the rows from the end of its foot: a light line, a dark one, and the band
# along the foot.
DARK_FOOT: Profile = (
    (-11.5, 59, 57, 58, 0),
    (-10.5, 63, 61, 62, 1),
    (-9, 46, 44, 45, 1),
    (-8, 37, 34, 35, 1),
    (-6, 59, 53, 54, 1),
    (-4, 90, 86, 86, 1),
)
GOLD_FOOT: Profile = (
    (-11.8, 145, 114, 13, 0),
    (-10.7, 184, 154, 62, 1),
    (-9.6, 100, 75, 14, 1),
    (-8.4, 70, 47, 4, 1),
    (-7, 83, 57, 9, 1),
    (-6, 103, 73, 15, 1),
    (-5, 146, 107, 28, 1),
    (-4, 177, 132, 28, 1),
    (-3, 201, 156, 28, 1),
    (-2, 226, 190, 68, 1),
    (-1, 234, 206, 96, 1),
)
# Where that band starts and ends.
BAND = (-6.4, -0.6)
# The dark edge at each side with the light line at its end, and the rows over which the
# two come out of the dark.
SIDE_EDGE, SIDE_LINE = 5.0, 5.5
SIDE_ROWS: Table = ((24, 0), (40, 0.5), (84, 1))
GOLD_EDGE, GOLD_LINE = (64, 42, 22), (62, 55, 60)
# The colors of the quarter, the clock and the play clock change at these columns. The
# clock throws a shadow on the gold: how dark, how soft, and how many rows further down.
CLOCK = (386, 505)
SHADE, SHADE_SIZE, SHADE_DOWN = 0.85, 4.5, 3

# The color of the team with the ball leaves the box, and the gold comes.
OWN_GOES: Table = ((0, 1), (0.033, 0.25), (0.067, 0))
GLOW_COMES: Table = ((0.067, 0), (0.334, 0.96), (0.4, 1))
GLOW_GOES: Table = (
    (0, 1),
    (0.033, 0.82),
    (0.067, 0.67),
    (0.1, 0.5),
    (0.133, 0.31),
    (0.167, 0.15),
    (0.2, 0.04),
    (0.234, 0),
)
# How far from the middle the band is gold.
BAND_OPENS: Table = (
    (0.04, 0),
    (0.067, 20),
    (0.1, 68),
    (0.133, 100),
    (0.167, 113),
    (0.2, 120),
    (0.234, 130),
)
# Where the gold starts once the home team is the guilty one, and over how many columns
# it gets to its full strength.
GLOW_MOVES: Table = (
    (0, 205),
    (0.167, 215),
    (0.2, 232),
    (0.234, 257),
    (0.267, 277),
    (0.3, 300),
    (0.334, 329),
    (0.367, 345),
    (0.4, 362),
    (0.434, 374),
    (0.467, 384),
    (0.5, 398),
    (0.534, 403),
    (0.667, 407),
)
GLOW_EDGE = 105

# The old down rolls down and fades, and FLAG fades in.
OLD_ROLLS: Table = (
    (0.033, 0),
    (0.067, 0.5),
    (0.1, 1),
    (0.133, 2),
    (0.167, 3.2),
    (0.2, 5.5),
    (0.234, 8),
    (0.267, 10),
    (0.3, 13),
)
OLD_GOES: Table = ((0.2, 1), (0.234, 0.74), (0.267, 0.37), (0.3, 0))
FLAG_LETTERS = Letters(17, 850, 120, 0, 71, 594, 0.04)
FLAG_PLACE = (441.7, 35)
FLAG_FOOT = 43.5
FLAG_COMES: Table = ((0.267, 0), (0.3, 0.17), (0.334, 0.57), (0.367, 0.89), (0.4, 1))
# It rolls down in turn, and the next down fades in.
FLAG_ROLLS: Table = (
    (0, 0),
    (0.033, 0.3),
    (0.067, 0.8),
    (0.1, 1.3),
    (0.133, 2.2),
    (0.167, 4),
    (0.2, 6.2),
    (0.234, 10),
    (0.267, 18),
    (0.3, 27),
)
NEW_ROLLS: Table = ((0.25, -5), (0.584, 0))
NEW_COMES: Table = ((0.25, 0), (0.584, 1))

# The triangle beside FLAG that points to the home team: its corners, its light around
# it, and how far it comes from inside. The other one is as far from the middle.
TRIANGLE = ((493, 18.8), (508, 27.1), (493, 35.4))
TRIANGLE_MIDDLE = 441.2
TRIANGLE_COLOR: Color = (245, 217, 8)
TRIANGLE_GLOW: Color = (215, 130, 0)
TRIANGLE_LIGHT, TRIANGLE_REACH = 0.72, 3.2
TRIANGLE_COMES: Table = ((0.267, 0), (0.3, 0.22), (0.334, 0.92), (0.367, 1))
TRIANGLE_STARTS: Table = (
    (0.3, 11),
    (0.334, 7.6),
    (0.367, 5.6),
    (0.4, 4.1),
    (0.434, 3.1),
    (0.467, 2.3),
    (0.5, 1.7),
    (0.534, 1),
    (0.567, 0.75),
    (0.634, 0.35),
    (0.701, 0),
)
# The left one comes from this much further.
LEFT_FARTHER = 1.36
# That of the innocent team fades, and the other one swings outward and back.
TRIANGLE_FADES: Table = (
    (0.033, 1),
    (0.067, 0.94),
    (0.1, 0.68),
    (0.133, 0.42),
    (0.167, 0.2),
    (0.2, 0),
)
TRIANGLE_SWINGS: Table = (
    (0.033, 0.1),
    (0.067, 0.3),
    (0.1, 0.9),
    (0.133, 1.7),
    (0.167, 2.7),
    (0.2, 3.9),
    (0.267, 6.1),
    (0.334, 8.1),
    (0.367, 8.5),
    (0.4, 8.6),
    (0.434, 8.3),
    (0.467, 7.6),
    (0.5, 6.4),
    (0.567, 3.8),
    (0.634, 0.8),
    (0.667, -0.2),
    (0.701, -1),
    (0.734, -1.4),
)
TRIANGLE_LEAVES: Table = (
    (0.033, 0.2),
    (0.067, 0.5),
    (0.1, 0.9),
    (0.133, 2),
    (0.167, 2.5),
    (0.2, 4),
)
TRIANGLE_GOES: Table = (
    (0.067, 1),
    (0.1, 0.95),
    (0.133, 0.68),
    (0.167, 0.48),
    (0.2, 0.2),
    (0.234, 0),
)

# The line around the bar lies on the faint one that it always has: its upper edge, its
# sides, and its curved foot, all at the outside. Its corners are round.
LINE_TOP, LINE_HALF = 1.0, 442.0
LINE_FOOT, LINE_CURVE = 92.5, 0.000109
LINE_RADIUS = 9.0
# From this row on it stays as it is while its upper edge rises.
LINE_PARTS = 14
# What lies there, by how many pixels it is inside of that edge: from where to where it
# is looked up, and how finely.
LINE_DEPTHS, LINE_STEP = (-8.0, 12.0), 0.05
GOLD_LINE_TOP: Profile = (
    (-1.5, 133, 124, 59, 0),
    (-0.5, 133, 124, 59, 0.1),
    (0.5, 205, 185, 60, 0.85),
    (1.5, 231, 205, 54, 1),
    (2.5, 207, 181, 27, 1),
    (3.5, 180, 148, 58, 1),
    (4.5, 131, 102, 16, 0.9),
    (5.5, 100, 76, 10, 0),
)
GOLD_LINE_SIDE: Profile = (
    (-0.5, 207, 200, 165, 0),
    (0.5, 207, 200, 165, 0.6),
    (1.5, 205, 196, 150, 1),
    (2.5, 164, 140, 4, 1),
    (3.5, 160, 138, 8, 1),
    (4.5, 135, 115, 50, 0.85),
    (5.5, 60, 42, 0, 0),
)
# A pale one goes all around, and another one right above the clock's box.
PALE_LINE: Profile = (
    (-0.7, 205, 196, 120, 0),
    (0.5, 205, 196, 120, 0.55),
    (1.7, 205, 196, 120, 0),
)
THIN_LINE: Profile = (
    (-1.5, 100, 69, 0, 0),
    (-0.5, 110, 78, 0, 0.55),
    (0, 252, 222, 108, 1),
    (1, 252, 222, 108, 1),
    (1.5, 120, 105, 60, 0.35),
    (2.5, 60, 55, 50, 0),
)
# Above the guilty team the line is thicker, and the more is outside.
THICK_LINE: Profile = (
    (-4, 99, 73, 13, 0),
    (-2.5, 99, 73, 13, 0.6),
    (-1.5, 148, 128, 66, 0.9),
    (-0.5, 200, 172, 58, 1),
    (0.5, 188, 164, 46, 1),
    (1.5, 100, 86, 40, 0.4),
    (2.5, 50, 42, 32, 0),
)
# It gets gold from the middle of its upper edge outward and down the sides: how strong,
# how far, and over how many pixels it ends. Around the middle only a pale line stays.
LINE_COMES: Table = (
    (0.167, 0),
    (0.2, 0.12),
    (0.234, 0.26),
    (0.267, 0.42),
    (0.3, 0.55),
    (0.334, 0.73),
    (0.367, 0.88),
    (0.4, 1),
)
LINE_REACHES: Table = (
    (0.2, 300),
    (0.267, 340),
    (0.334, 363),
    (0.4, 384),
    (0.434, 400),
    (0.467, 416),
    (0.534, 431),
    (0.6, 443),
    (0.667, 452),
    (0.767, 463),
    (0.867, 478),
    (1, 487),
    (1.13, 496),
)
LINE_ENDS: Table = ((0.434, 110), (0.6, 60))
LINE_STARTS: Table = (
    (0.434, 135),
    (0.5, 155),
    (0.6, 170),
    (0.734, 184),
    (0.934, 198),
)
LINE_BEGINS = 70
PALE_COMES: Table = ((0.267, 0), (0.5, 0.4), (0.734, 1))
PALE_BESIDE = 0.5
INNER_LINE = ((MIDDLE - 290, 5), (MIDDLE + 290, 6))
INNER_LINE_COLOR: Color = (152, 140, 98)
INNER_LINE_ENDS: Table = ((170, 0.8), (290, 0))
LINE_FADES: Table = (
    (0, 1),
    (0.033, 0.84),
    (0.067, 0.7),
    (0.1, 0.5),
    (0.133, 0.28),
    (0.167, 0.05),
    (0.2, 0),
)
LINE_GOES: Table = ((0, 1), (0.033, 0.63), (0.067, 0.17), (0.1, 0.03), (0.133, 0))
# Once the team is known, the line on its side gets gold from its lower corner up, and
# back to the middle: how far, and over how many pixels.
TEAM_REACHES: Table = (
    (0.234, -20),
    (0.3, 20),
    (0.334, 39),
    (0.4, 62),
    (0.434, 73),
    (0.467, 93),
    (0.5, 115),
    (0.567, 130),
    (0.634, 142),
    (0.701, 170),
    (0.801, 210),
    (0.901, 255),
    (1, 290),
    (1.101, 330),
    (1.201, 395),
    (1.301, 450),
    # Behind a long text it goes far over the other team.
    (1.434, 1100),
)
TEAM_ENDS = 40
TEAM_FOOT_COMES: Table = ((0.2, 0), (0.334, 0.5), (0.534, 0.8))
# How gold its upper edge is at the end, how thick, and how much of the pale line is
# left there, by the columns from the middle of the bar to the team's own side.
TEAM_LINE: Table = ((-60, 0), (-10, 0.35), (40, 0.75), (100, 1))
THICK_STARTS: Table = ((40, 0), (100, 1))
THICK_ENDS: Table = ((245, 1), (290, 0.4), (325, 0))
PALE_STAYS: Table = ((-110, 0.15), (-20, 1))

# The strip above the bar: how far its edge rises, and how dark it gets.
RISE = 28.0
STRIP_RISES: Table = (
    (0.334, 0),
    (0.367, 4),
    (0.4, 12),
    (0.434, 17.5),
    (0.467, 21),
    (0.5, 23),
    (0.534, 24.5),
    (0.567, 26),
    (0.634, 27),
    (0.701, 28),
)
STRIP_DARKENS: Table = ((0.334, 0.5), (0.367, 0.75), (0.4, 0.88), (0.5, 1))
# For so long it waits for the gold to go to the team, and by then the letters are in
# their places as well.
STRIP_WAITS, STRIP_OPEN = 0.334, 0.767
# How long both take to go away.
STRIP_GOES = 0.25
# What is further down than this is behind the bar.
STRIP_FOOT = 5.5
# Its color and how solid it is, by the columns from the other team's end.
STRIP_COLORS: Profile = (
    (0, 78, 74, 62, 0.23),
    (310, 80, 76, 66, 0.25),
    (360, 78, 75, 74, 0.49),
    (400, 71, 66, 65, 0.68),
    (440, 57, 55, 56, 0.79),
    (480, 42, 40, 40, 0.87),
    (520, 36, 35, 31, 0.9),
    (560, 33, 32, 30, 0.91),
    (720, 33, 33, 32, 0.96),
    (886, 33, 33, 32, 0.97),
)
# Beside and under the bar it fills what is left up to the line, by how many pixels it
# is inside of that.
STRIP_GAP: Table = ((0.5, 0), (1.5, 1))

LETTERS_RISE: Table = (
    (0.467, 20.5),
    (0.5, 16.8),
    (0.534, 11.5),
    (0.567, 8.3),
    (0.6, 4.9),
    (0.634, 3.4),
    (0.667, 2.3),
    (0.701, 1.5),
    (0.734, 0.7),
    (0.767, 0),
)
LETTERS_COME: Table = (
    (0.434, 0),
    (0.467, 0.13),
    (0.5, 0.41),
    (0.534, 0.67),
    (0.567, 0.96),
    (0.6, 1),
)
# A player who comes later.
PLAYER_COMES: Table = ((0, 0), (0.2, 1))
PLAIN = Letters(18, 715, 110, 0, 36, 465, 0.045)
NAME = Letters(18, 1000, 151, 0, 8, 501, 0.041)
LETTERS_COLOR: Color = (253, 184, 24)
LETTERS_FOOT = -1.0
# They end this far from the guilty team's end of the bar, and get no wider than this.
LETTERS_START = 13.5
LETTERS_ROOM = 760
# What stands between the position and the number, and before the penalty or after it:
# how wide it is, and its rows.
UPRIGHT, DASH = "|", "-"
MARKS = {UPRIGHT: (2, -20.5, 1.5), DASH: (10, -10.4, -6.8)}
# How much room there is beside each of them, and between any other two parts.
GAPS = {UPRIGHT: 9, DASH: 11, "": 19.5}
# The strip is as dark as it was measured behind letters this wide.
LETTERS_WIDE = 385


def paint(picture: np.ndarray, stage: Stage) -> np.ndarray:
    """Return the bar with the flag on it."""
    board = Board(picture, stage)
    _light_box(board, stage)
    _write_flag(board, stage)
    came = _find_strip(stage)
    opened = came
    if stage.times.leaves is not None:
        # It goes away the way it came.
        back = stage.times.leaves / STRIP_GOES * (STRIP_OPEN - STRIP_WAITS)
        opened = min(came, STRIP_OPEN) - back
    if opened > STRIP_WAITS:
        _open_strip(board, stage, opened, came)
    _draw_line(board, stage, opened)
    return board.done()


def _find_strip(stage: Stage) -> float:
    """Return how far the strip has come: the seconds since the penalty's name did.

    It does not wait for the gold if that is at the team already.
    """
    times = stage.times
    if times.name is None or stage.penalty.against_away is None:
        return 0
    early = max((times.team or 0) - times.name, 0)
    return times.name + min(early, STRIP_WAITS)


def _goes(stage: Stage, table: Table) -> float:
    """Return how much of something is left while all of it goes away."""
    return 1 if stage.times.leaves is None else at(table, stage.times.leaves)


def _side(stage: Stage) -> int:
    """Return 1 if the home team is guilty, -1 if the visitors are, 0 if not known."""
    if stage.times.team is None or stage.penalty.against_away is None:
        return 0
    return -1 if stage.penalty.against_away else 1


# The clock's box.


@dataclass(frozen=True)
class _Box:
    """The clock's box without its texts, in the pixels that it has on a bar."""

    place: tuple[slice, slice]
    # The columns on the plate.
    across: np.ndarray
    # Its colors without the glow and with it, and how much of each pixel is inside.
    dark: np.ndarray
    gold: np.ndarray
    shape: np.ndarray
    # How much of each pixel is the band along its foot.
    band: np.ndarray


def _look_up(profile: Profile, places: np.ndarray) -> np.ndarray:
    """Return the colors at these places, and how solid they are."""
    starts, *channels = zip(*profile, strict=True)
    looked = [np.interp(places, starts, channel) for channel in channels]
    return np.stack(looked, axis=-1).astype(np.float32)


@lru_cache(maxsize=4)
def _find_box(scale: float, above: int, rows: slice, columns: slice) -> _Box:
    """Return the box as the flag lights it, for a bar of this size."""
    high, wide = rows.stop - rows.start, columns.stop - columns.start
    x = (columns.start + (np.arange(wide * FINE) + 0.5) / FINE) / scale
    y = (rows.start - above + (np.arange(high * FINE) + 0.5) / FINE) / scale
    x, y = np.meshgrid(x, y)
    # The rows from the end of the foot, and the columns from the nearest side.
    low = y - BOX_FOOT - BOX_CURVE * (x - MIDDLE) ** 2
    side = BOX_HALF - np.abs(x - MIDDLE)
    dark, gold = (
        _lay_profile(_look_up(body, y)[..., :3], _look_up(foot, low))
        for body, foot in ((DARK_ROWS, DARK_FOOT), (GOLD_ROWS, GOLD_FOOT))
    )
    is_body = low < BAND[0]
    share = along(SIDE_ROWS, y) * is_body
    edge = (share * (side < SIDE_EDGE))[..., None]
    gold += (np.array(GOLD_EDGE, np.float32) - gold) * edge
    line = share * (np.abs(side - SIDE_LINE) < 0.5) * (low < GOLD_FOOT[1][0])
    gold += np.array(GOLD_LINE, np.float32) * line[..., None]
    shape = ((side > 0) & (y > BOX[1] + 1) & (low < BAND[1])).astype(np.float32)
    inside = _shrink(shape, high, wide)
    solid = np.maximum(inside, 1e-3)[..., None]
    dark, gold = (
        _shrink(colors * shape[..., None], high, wide) / solid
        for colors in (dark, gold)
    )
    band = _shrink(shape * ~is_body, high, wide) / solid[..., 0]
    across = (columns.start + np.arange(wide) + 0.5) / scale
    return _Box((rows, columns), across, dark, gold, inside, band)


def _lay_profile(colors: np.ndarray, profile: np.ndarray) -> np.ndarray:
    """Return colors with others on them, as solid as those are."""
    return colors + (profile[..., :3] - colors) * profile[..., 3:]


def _shrink(fine: np.ndarray, high: int, wide: int) -> np.ndarray:
    """Return a picture that is FINE times as large at its own size."""
    fine = fine.astype(np.float32)
    return cv2.resize(fine, (wide, high), interpolation=cv2.INTER_AREA)


def _light_box(board: Board, stage: Stage) -> None:
    """Take the color of a team out of the clock's box, and let it glow gold."""
    place = board.part(*BOX)
    if place[0].start >= place[0].stop or place[1].start >= place[1].stop:
        return
    box = _find_box(board.scale, board.above, *place)
    part = board.picture[place]
    ground, empty = (
        _cut(board, layer, place) for layer in (stage.layers.ground, stage.layers.empty)
    )
    words = _take_words(board, stage, part, empty)
    own = 1 - (1 - at(OWN_GOES, stage.times.flag)) * _goes(stage, GLOW_GOES)
    if own < 1:
        glow = _find_glow(stage, box)
        cover = _find_cover(stage, box, part, ground)
        shade = _find_shade(board.scale, box, cover)
        ground_color = ground[..., :3]
        aim = box.dark + (ground_color - box.dark) * own if own else box.dark.copy()
        is_solid = ground[..., 3] > 254
        gold = (glow * is_solid)[..., None]
        aim += (box.gold * shade[..., None] - aim) * gold
        share = (1 - cover) * (box.shape > 0)
        part[..., :3] += (aim - ground_color) * share[..., None]
        # The band reaches further down than the bar itself does.
        rows = slice(max(round((BOX_ENDS - BOX[1]) * board.scale) - 1, 0), None)
        below = (glow * box.shape * ~is_solid)[rows]
        _blend(part[rows], box.gold[rows], below)
    if words is not None:
        rows, columns, layer = words
        part[rows, columns, :3] += layer
        np.clip(part, 0, 255, out=part)


def _cut(board: Board, layer: np.ndarray, place: tuple[slice, slice]) -> np.ndarray:
    """Return the same part of a layer, which has no rows for what is above the bar."""
    rows, columns = place
    first = len(layer) - board.size[0]
    part = layer[rows.start + first : rows.stop + first, columns]
    return part.astype(np.float32)


def _take_words(
    board: Board, stage: Stage, part: np.ndarray, empty: np.ndarray
) -> tuple[slice, slice, np.ndarray] | None:
    """Take what stands in the down's place away, and return what of it is still seen.

    It is what it adds to the box, so that a logo or a new down on its way is right too.
    """
    times = stage.times
    top, left = (each.start for each in board.part(*BOX))
    rows, columns = (
        slice(each.start - start, each.stop - start)
        for each, start in zip(board.part(*DOWN_BOX), (top, left), strict=True)
    )
    words = part[rows, columns, :3] - empty[rows, columns, :3]
    part[rows, columns] = empty[rows, columns]
    if times.leaves is None:
        down, share = at(OLD_ROLLS, times.flag), at(OLD_GOES, times.flag)
    else:
        down, share = at(NEW_ROLLS, times.leaves), at(NEW_COMES, times.leaves)
    if share <= 0 or not words.size:
        return None
    if down:
        high, wide = words.shape[:2]
        way = np.array([[1, 0, 0], [0, 1, down * board.scale]], np.float32)
        words = cv2.warpAffine(words, way, (wide, high))
        # It goes behind the line above the clock.
        foot = DOWN_FOOT * board.scale + board.above - top - rows.start
        words *= np.clip(foot - np.arange(high), 0, 1)[:, None, None]
    return rows, columns, words * np.float32(share)


def _find_glow(stage: Stage, box: _Box) -> np.ndarray:
    """Return how gold each pixel of the box is."""
    times, side = stage.times, _side(stage)
    across = box.across - MIDDLE
    glow = np.full(len(across), at(GLOW_COMES, times.flag))
    wide = at(BAND_OPENS, times.flag)
    # Its ends are soft.
    band = np.clip((wide - np.abs(across)) / 8 + 0.5, 0, 1) * (wide > 0)
    if side and times.team is not None:
        first = at(GLOW_MOVES, times.team) - MIDDLE
        there = np.clip((across * side - first) / GLOW_EDGE, 0, 1)
        glow, band = glow * there, band * there
    both = (glow + (band - glow) * box.band) * _goes(stage, GLOW_GOES)
    return both.astype(np.float32)


def _find_cover(
    stage: Stage, box: _Box, part: np.ndarray, ground: np.ndarray
) -> np.ndarray:
    """Return how much of each pixel the clocks cover.

    They are drawn on the box already, so it is told by how far a pixel is from the
    color of the box on its way to that of the digits.
    """
    bar, scale = stage.bar, stage.scale
    inks = (bar.quarter.color, bar.clock.color, bar.play_clock.color)
    which = np.digitize(box.across, CLOCK)
    ink = np.array([each or bar.white for each in inks], np.float32)[which]
    way = np.abs(ink - ground[..., :3]).sum(axis=2)
    far = np.abs(part[..., :3] - ground[..., :3]).sum(axis=2)
    cover = np.clip(far / np.maximum(way, 1), 0, 1)
    late, left = bar.last_seconds, stage.display.play_clock
    if late is not None and left is not None and left <= late.start:
        # The red box behind the last seconds is no digit, but covers as much.
        x0, y0, x1, y1 = (round(each * scale) for each in late.corners)
        top, first = BOX[1] * scale, box.place[1].start
        red = part[..., 0] - part[..., 1] - (ground[..., 0] - ground[..., 1])
        rows = slice(max(round(y0 - top), 0), max(round(y1 - top) + 1, 0))
        columns = slice(max(x0 - first, 0), max(x1 - first + 1, 0))
        full = np.clip(red[rows, columns] / 40, 0, 1)
        cover[rows, columns] = np.maximum(cover[rows, columns], full)
    return cover


def _find_shade(scale: float, box: _Box, cover: np.ndarray) -> np.ndarray:
    """Return how light the gold is around the clock, which throws a shadow on it."""
    is_clock = (box.across > CLOCK[0]) & (box.across < CLOCK[1])
    shadow = cv2.GaussianBlur(cover * is_clock, (0, 0), max(SHADE_SIZE * scale, 0.1))
    lower = np.maximum(np.arange(len(cover)) - round(SHADE_DOWN * scale), 0)
    return (1 - SHADE * shadow[lower]).astype(np.float32)


def _blend(below: np.ndarray, colors: np.ndarray, share: np.ndarray) -> None:
    """Lay colors on a part of a picture, or on some of its pixels."""
    share = share[..., None].astype(np.float32)
    under = below[..., 3:] / 255 * (1 - share)
    solid = share + under
    mixed = colors * share + below[..., :3] * under
    below[..., :3] = mixed / np.maximum(solid, 1e-3)
    below[..., 3:] = solid * 255


# FLAG and its triangles.


def _write_flag(board: Board, stage: Stage) -> None:
    """Write FLAG above the clock, between the triangles."""
    times = stage.times
    inside = (BOX[0], 0, BOX[2], FLAG_FOOT)
    rolls = 0 if times.leaves is None else at(FLAG_ROLLS, times.leaves)
    if rolls < FLAG_ROLLS[-1][1]:
        letters = write(board.scale, "FLAG", FLAG_LETTERS, FLAG_PLACE, stage.bar.white)
        share = at(FLAG_COMES, times.flag)
        board.lay(letters, down=rolls, opacity=share, inside=inside)
    guilty = _side(stage)
    for side in (-1, 1):
        share = at(TRIANGLE_COMES, times.flag) * _goes(stage, TRIANGLE_GOES)
        out = -at(TRIANGLE_STARTS, times.flag) * (LEFT_FARTHER if side < 0 else 1)
        if guilty and times.team is not None:
            if side == guilty:
                out += at(TRIANGLE_SWINGS, times.team)
            else:
                share *= at(TRIANGLE_FADES, times.team)
        if times.leaves is not None:
            out += at(TRIANGLE_LEAVES, times.leaves)
        board.lay(_draw_triangle(board.scale, side), right=out * side, opacity=share)


@lru_cache(maxsize=8)
def _draw_triangle(scale: float, side: int) -> Patch:
    """Return the triangle that points to this side, with its light around it."""
    corners = tuple(
        (TRIANGLE_MIDDLE + (x - TRIANGLE_MIDDLE) * side, y) for x, y in TRIANGLE
    )
    bare = fill(scale, corners, TRIANGLE_COLOR)
    reach = TRIANGLE_REACH * scale
    edge = int(3 * reach) + 1
    solid = np.pad(bare.pixels[..., 3] / 255, edge)
    light = cv2.GaussianBlur(solid, (0, 0), max(reach, 0.1)) * TRIANGLE_LIGHT
    pixels = np.zeros((*solid.shape, 4), np.float32)
    _blend(pixels, np.array(TRIANGLE_GLOW, np.float32), light)
    _blend(pixels, np.array(TRIANGLE_COLOR, np.float32), solid)
    return Patch(pixels, bare.left - edge, bare.top - edge)


# The line around the bar.


@dataclass(frozen=True)
class _Line:
    """The pixels of the line around the bar and above the strip, one after another."""

    pixels: np.ndarray
    # The columns from the middle of the bar, and the rows on the plate.
    across: np.ndarray
    down: np.ndarray
    is_top: np.ndarray
    is_foot: np.ndarray
    # What can lie there: colors, and how solid they are.
    gold: np.ndarray
    pale: np.ndarray
    thin: np.ndarray
    thick: np.ndarray
    # How much of each is between the line and the bar.
    gap: np.ndarray


@lru_cache(maxsize=12)
def _soften(profile: Profile, scale: float) -> np.ndarray:
    """Return a line's colors and how solid they are, spread over whole pixels.

    There is one for each step from the outermost place to the innermost.
    """
    looked = _look_up(profile, np.arange(*LINE_DEPTHS, LINE_STEP))
    looked[..., :3] *= looked[..., 3:]
    spread = min(max(round(1 / scale / LINE_STEP), 1), len(looked))
    kernel = np.ones(spread) / spread
    channels = [np.convolve(each, kernel, mode="same") for each in looked.T]
    found = np.stack(channels, axis=-1)
    found[..., :3] /= np.maximum(found[..., 3:], 1e-3)
    return found.astype(np.float32)


@lru_cache(maxsize=8)
def _find_line(
    scale: float, size: tuple[int, int], above: int, top: float, is_upper: bool
) -> _Line:
    """Return where the line is on a bar of this size, if its upper edge is there.

    Only the part around that edge, or only the rest, which always stays the same.
    """
    rows, columns = size
    x = (np.arange(columns) + 0.5) / scale - MIDDLE
    y = (np.arange(rows) - above + 0.5) / scale
    foot = LINE_FOOT + LINE_CURVE * x**2
    near = (np.abs(x) > LINE_HALF - 8) | ((y > top - 5) & (y < top + 8))[:, None]
    near |= (np.abs(y[:, None] - foot) < 7) & (np.abs(x) > BOX_HALF + 2)
    near &= ((y > top - 5) & ((y < LINE_PARTS) == is_upper))[:, None]
    row, column = np.nonzero(near)
    x, y, foot = x[column], y[row], foot[column]
    beside = np.abs(x) - LINE_HALF + LINE_RADIUS
    upper, lower = top + LINE_RADIUS - y, y - foot + LINE_RADIUS
    depth = _find_depth(beside, np.maximum(upper, lower))
    is_top = upper >= np.maximum(beside, lower)
    first, last = LINE_DEPTHS
    which = ((depth - first) / LINE_STEP).round().astype(np.intp)
    which = which.clip(0, round((last - first) / LINE_STEP) - 1)
    top_gold, side_gold, pale, thin, thick = (
        _soften(each, scale)[which]
        for each in (GOLD_LINE_TOP, GOLD_LINE_SIDE, PALE_LINE, THIN_LINE, THICK_LINE)
    )
    gold = np.where(is_top[:, None], top_gold, side_gold)
    gap = along(STRIP_GAP, depth) * (y > STRIP_FOOT)
    is_foot = lower > np.maximum(beside, upper)
    return _Line(
        row * columns + column, x, y, is_top, is_foot, gold, pale, thin, thick, gap
    )


def _find_depth(beside: np.ndarray, beyond: np.ndarray) -> np.ndarray:
    """Return how far places are inside of the line, whose corners are round.

    They are given by how far they are beyond the middle of the nearest corner.
    """
    corner = np.hypot(np.maximum(beside, 0), np.maximum(beyond, 0))
    return LINE_RADIUS - corner - np.minimum(np.maximum(beside, beyond), 0)


def _draw_line(board: Board, stage: Stage, opened: float) -> None:
    """Draw the gold line around the bar, or around the strip and the guilty team."""
    top = round(LINE_TOP - at(STRIP_RISES, opened), 2)
    share = _find_pale(stage) * _goes(stage, LINE_GOES)
    board.lay(_draw_inner_line(board.scale), opacity=share)
    size = board.scale, board.size, board.above
    for line in (
        _find_line(*size, top, True),
        _find_line(*size, LINE_TOP, False),
    ):
        _draw_part(board, stage, line, top, opened)


def _draw_part(
    board: Board, stage: Stage, line: _Line, top: float, opened: float
) -> None:
    """Draw a part of the line, and what is between it and the bar."""
    flat = board.picture.reshape(-1, 4)
    side = _side(stage)
    if opened > STRIP_WAITS:
        strip = _find_strip_colors(line.across * side, _find_wider(stage))
        # Only where the bar leaves something open.
        share = line.gap * (1 - flat[line.pixels, 3] / 255)
        _dot(flat, line.pixels, strip, share * at(STRIP_DARKENS, opened))
    left = _goes(stage, LINE_GOES)
    if not left:
        return
    _dot(flat, line.pixels, line.pale, _share_pale(stage, line) * left)
    _dot(flat, line.pixels, line.gold, _share_gold(stage, line) * left)
    if side:
        share = _share_team(stage, line, top) * left
        own = line.across * side
        thick = along(THICK_STARTS, own + _find_wider(stage)) * line.is_top
        thick *= along(THICK_ENDS, own)
        _dot(flat, line.pixels, line.thin, share * (1 - thick))
        _dot(flat, line.pixels, line.thick, share * thick)


def _dot(
    flat: np.ndarray, pixels: np.ndarray, colors: np.ndarray, share: np.ndarray
) -> None:
    """Lay colors on single pixels of a picture."""
    share = share * colors[:, 3]
    there = np.flatnonzero(share > 0.004)
    if not there.size:
        return
    below = flat[pixels[there]]
    _blend(below, colors[there, :3], share[there])
    flat[pixels[there]] = below


def _find_pale(stage: Stage) -> float:
    """Return how strong the pale lines are."""
    return at(PALE_COMES, stage.times.flag)


def _share_pale(stage: Stage, line: _Line) -> np.ndarray:
    """Return how much of the pale line there is."""
    share = np.where(line.is_top, 1, PALE_BESIDE) * _find_pale(stage)
    side = _side(stage)
    if not side or stage.times.team is None:
        return share
    # Over the other team it goes with the gold.
    stays = along(PALE_STAYS, line.across * side + _find_wider(stage)) * line.is_top
    return share * (stays + (1 - stays) * at(LINE_FADES, stage.times.team))


def _share_gold(stage: Stage, line: _Line) -> np.ndarray:
    """Return how gold the line is before the guilty team is known."""
    times = stage.times
    strong = at(LINE_COMES, times.flag)
    if times.team is not None:
        strong *= at(LINE_FADES, times.team)
    if not strong:
        return np.zeros(len(line.pixels))
    reach, end = at(LINE_REACHES, times.flag), at(LINE_ENDS, times.flag)
    start = at(LINE_STARTS, times.flag)
    out = np.where(line.is_top, np.abs(line.across), LINE_HALF + line.down)
    inner = (out - start) / LINE_BEGINS + 0.5
    outer = (reach - out) / end + 0.5
    share = np.clip(np.minimum(inner, outer), 0, 1) * strong
    return share * ~line.is_foot


def _share_team(stage: Stage, line: _Line, top: float) -> np.ndarray:
    """Return how gold the line on the guilty team's side is."""
    seconds = stage.times.team or 0
    own = line.across * _side(stage)
    corner = LINE_FOOT + LINE_CURVE * LINE_HALF**2 - LINE_RADIUS
    # How far it is from the lower corner.
    far = np.where(line.is_top, corner - top + LINE_HALF - own, corner - line.down)
    share = np.clip((at(TEAM_REACHES, seconds) - far) / TEAM_ENDS + 0.5, 0, 1)
    share = np.where(line.is_foot, at(TEAM_FOOT_COMES, seconds), share)
    ends = along(TEAM_LINE, own + _find_wider(stage))
    return share * np.where(line.is_top, ends, own > 0)


@lru_cache(maxsize=4)
def _draw_inner_line(scale: float) -> Patch:
    """Return the pale line right above the clock's box, which ends softly."""
    line = fill(scale, INNER_LINE, INNER_LINE_COLOR)
    pixels = line.pixels.copy()
    across = (line.left + np.arange(pixels.shape[1]) + 0.5) / scale - MIDDLE
    pixels[..., 3] *= along(INNER_LINE_ENDS, np.abs(across)).astype(np.float32)
    return Patch(pixels, line.left, line.top)


# The strip above the bar.


@dataclass(frozen=True)
class _Word:
    """One part of what the strip says."""

    text: str
    letters: Letters
    is_player: bool = True
    # Where it starts, from the start of all of it.
    start: float = 0


@dataclass(frozen=True)
class _Says:
    """All that the strip says, how wide that is, and how much smaller it is written."""

    words: tuple[_Word, ...]
    wide: float
    size: float


@lru_cache(maxsize=16)
def _compose(penalty: Penalty, with_player: bool) -> _Says:
    """Return what the strip says, in the order of the guilty team's side."""
    title = [_Word(penalty.name.strip().upper(), PLAIN, is_player=False)]
    player = _name_player(penalty) if with_player else []
    dash = [_Word(DASH, PLAIN)] if player else []
    parts = [*title, *dash, *player]
    if not penalty.against_away:
        parts = [*player, *dash, *title]
    words, wide = [], 0.0
    for before, word in zip([None, *parts], parts, strict=False):
        if before is not None:
            wide += _find_gap(before.text, word.text)
        words.append(replace(word, start=wide))
        wide += _find_width(word)
    size = min(LETTERS_ROOM / max(wide, 1), 1)
    return _Says(tuple(words), wide * size, size)


def _name_player(penalty: Penalty) -> list[_Word]:
    """Return what is known of the player, such as "CB | 21  R. MOSS"."""
    first, last = (
        each.strip().upper() for each in (penalty.first_name, penalty.last_name)
    )
    name = f"{first[0]}. {last}" if first and last else first or last
    if not name:
        return []
    number = "" if penalty.number is None else str(penalty.number)
    leads = [each for each in (penalty.position.strip().upper(), number) if each]
    lead = [UPRIGHT] * (2 * len(leads) - 1) if leads else []
    lead[::2] = leads
    return [*(_Word(each, PLAIN) for each in lead), _Word(name, NAME)]


def _find_gap(before: str, after: str) -> float:
    """Return how much room there is between two parts."""
    for mark in (UPRIGHT, DASH):
        if mark in (before, after):
            return GAPS[mark]
    return GAPS[""]


def _find_width(word: _Word) -> float:
    """Return how wide a part is, in pixels of the plate."""
    if word.text in MARKS:
        return MARKS[word.text][0]
    return text_width(word.text, word.letters)


def _find_wider(stage: Stage) -> float:
    """Return how much further than measured the strip is dark, behind longer texts."""
    if stage.times.name is None:
        return 0
    wide = _compose(stage.penalty, False).wide
    if stage.times.player is not None:
        more = _compose(stage.penalty, True).wide - wide
        wide += more * at(PLAYER_COMES, stage.times.player)
    return max(round(wide - LETTERS_WIDE), 0)


def _find_strip_colors(own: np.ndarray, wider: float) -> np.ndarray:
    """Return the strip's colors, and how solid it is.

    The columns count from the middle of the bar to the guilty team's side.
    """
    return _look_up(STRIP_COLORS, own + MIDDLE + wider)


@lru_cache(maxsize=16)
def _draw_strip(scale: float, side: int, wider: float) -> Patch:
    """Return the strip when it is open, without what is behind the bar."""
    top = LINE_TOP - RISE
    first, last = (round(each * scale) for each in (top - 1, STRIP_FOOT))
    wide = max(round(WIDTH * scale), 1)
    x = (np.arange(wide) + 0.5) / scale - MIDDLE
    y = (np.arange(first, max(last, first + 1)) + 0.5) / scale
    beside = np.abs(x) - LINE_HALF + LINE_RADIUS
    depth = _find_depth(beside[None], (top + LINE_RADIUS - y)[:, None])
    pixels = np.repeat(_find_strip_colors(x * side, wider)[None], len(y), axis=0)
    pixels[..., 3] *= 255 * np.clip((depth - 0.5) * scale + 0.5, 0, 1)
    return Patch(pixels, 0, first)


def _open_strip(board: Board, stage: Stage, opened: float, came: float) -> None:
    """Draw the strip, and the letters that rise out of the bar."""
    inside = (0, LINE_TOP - RISE - 4, WIDTH, STRIP_FOOT)
    board.lay(
        _draw_strip(board.scale, _side(stage), _find_wider(stage)),
        down=RISE - at(STRIP_RISES, opened),
        opacity=at(STRIP_DARKENS, opened),
        inside=inside,
    )
    down, solid = at(LETTERS_RISE, opened), at(LETTERS_COME, opened)
    for patch, share in _find_letters(stage, came):
        board.lay(patch, down=down, opacity=solid * share, inside=inside)


def _find_letters(stage: Stage, came: float) -> list[tuple[Patch, float]]:
    """Return what the strip says, and how much of it there is."""
    scale, penalty, player = stage.scale, stage.penalty, stage.times.player
    title, _ = _write_all(scale, penalty, False)
    if player is None:
        return [(title, 1)]
    new_title, names = _write_all(scale, penalty, True)
    # One who was known when the letters came rises with them.
    share = 1 if came - player < LETTERS_COME[0][0] else at(PLAYER_COMES, player)
    if _compose(penalty, False).size == _compose(penalty, True).size:
        return [(title, 1), (names, share)]
    return [(title, 1 - share), (new_title, share), (names, share)]


@lru_cache(maxsize=16)
def _write_all(
    scale: float, penalty: Penalty, with_player: bool
) -> tuple[Patch, Patch]:
    """Return the name of the penalty and all that tells the player, in their places."""
    says = _compose(penalty, with_player)
    start = LETTERS_START
    if not penalty.against_away:
        start = WIDTH - LETTERS_START - says.wide
    title, player = (
        [
            _write_word(scale, word, start, says.size)
            for word in says.words
            if word.is_player is is_player
        ]
        for is_player in (False, True)
    )
    return _join(title), _join(player)


def _join(patches: list[Patch]) -> Patch:
    """Return letters that stand beside each other as one picture."""
    if not patches:
        return Patch(np.zeros((1, 1, 4), np.float32), 0, 0)
    left, top = min(each.left for each in patches), min(each.top for each in patches)
    right = max(each.left + each.pixels.shape[1] for each in patches)
    foot = max(each.top + each.pixels.shape[0] for each in patches)
    joined = np.zeros((foot - top, right - left, 4), np.float32)
    joined[..., :3] = LETTERS_COLOR
    for each in patches:
        high, wide = each.pixels.shape[:2]
        y, x = each.top - top, each.left - left
        solid = joined[y : y + high, x : x + wide, 3]
        np.maximum(solid, each.pixels[..., 3], out=solid)
    # Without the empty rows around them, which would only take time.
    rows = np.flatnonzero(joined[..., 3].any(axis=1))
    if not rows.size:
        return Patch(joined, left, top)
    return Patch(joined[rows[0] : rows[-1] + 1], left, top + int(rows[0]))


def _write_word(scale: float, word: _Word, start: float, size: float) -> Patch:
    """Return one part, written this much smaller around the same middle height."""
    left = round(start + word.start * size, 2)
    foot = LETTERS_FOOT - PLAIN.height * (1 - size) / 2
    if word.text in MARKS:
        wide, top, low = (each * size for each in MARKS[word.text])
        middle = foot - LETTERS_FOOT * size
        corners = ((left, middle + top), (left + wide, middle + low))
        return fill(scale, corners, LETTERS_COLOR)
    letters = word.letters
    if size < 1:
        letters = replace(letters, height=letters.height * size)
    return write(scale, word.text, letters, (left, foot), LETTERS_COLOR, before=0)


FLAG = Flag(
    paint,
    rise=RISE + 3,
    flag=1.13,
    name=0.767,
    team=1.434,
    player=0.2,
    leaves=0.584,
    needs_team=True,
)
