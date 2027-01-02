"""Prime's field goal tab.

It grows out of the end of the bar beside the team that kicks. First the ledges of the
bar on that side take the team's color, faint slanted lines run outward where the tab
will be, and the logo slides in and back under a shade. Then the tab wipes out, all of
the bar's end gets the plain color, and the words slide out of the bar, fainter at
first. The tab glows along its edges until it is at rest. It goes back behind the bar,
faster and faster, the logo slides once more, and the ledges turn dark again.

Measured on three field goals that come in and three that go away. Our bar can be so
large that there is less room beside it than the tab needs: it is shorter then, and its
words get smaller if they have to. With almost no room it rises above the bar instead.

All places are those of the home team, and mirrored for the visitors. All times are in
pictures of the broadcast, of 30 a second.
"""

from dataclasses import dataclass, replace
from functools import lru_cache
from typing import Any

import cv2
import numpy as np

from athc.scorebug.bars import (
    Bar,
    _Canvas,
    _draw_emblem,
    _draw_tag,
    _is_wide,
    _open,
    _paint_plate,
    paint_sides,
)
from athc.scorebug.changes import Table, along, at
from athc.scorebug.display import Display
from athc.scorebug.kick.parts import Canvas, Kick, Stage
from athc.scorebug.new_score.prime import OUTER
from athc.scorebug.penalty.parts import (
    Letters,
    Patch,
    Point,
    fill,
    text_width,
    write_once,
)
from athc.scorebug.penalty.prime import (
    LINE_RUNS,
    LINES_START,
    LINES_THERE,
    LOWER_LINE,
    LOWER_RUNS,
    MIDDLE,
    UPPER_LINE,
    _join,
    _mirrored,
)
from athc.scorebug.teams import Color, find_team

WIDE = 2 * MIDDLE

# The tab from its top to its foot. Where its inner end is, the end of the bar, and its
# outer one: both are a little round. Places on it count from its middle row.
TOP, FOOT = 6.9, 85.7
MIDDLE_ROW = 46.5
INNER: Table = (
    *((7, 890.5), (21, 887.7), (29, 885.7), (37, 883), (45, 879.7), (53, 876.5)),
    *((61, 873.5), (69, 869.5), (77, 865.5), (86, 861)),
)
ENDS: Table = (
    *((7, 1181), (17.5, 1178.4), (25.5, 1176.1), (33.5, 1173.7), (41.5, 1170.7)),
    *((49.5, 1167.8), (57.5, 1164.4), (65.5, 1160.8), (73.5, 1157), (86, 1150)),
)
START, END = 879.2, 1169.0
REACH = 290

# How much of the picture behind it the tab covers, and the most light that it may have
# for its white words. How strong its color is for its team's, how much white is in it,
# and how much purer it is.
COVERS = 0.88
MOST_LIGHT = 0.14
PLAIN = (0.62, 0.02, 1.25)
# The same of what shines in the team's color, and how strong that is at least.
GLOW = (1, 0.13, 1.4)
GLOW_LEAST = 140
# How strong that is along the edges of the tab, and how far inward it goes.
EDGE_GLOWS = ((0.36, 15), (0.34, 13), (0.34, 40))
GLOW_FADES: Table = ((32, 1), (35, 0.94), (43, 0.67), (51, 0.3), (59, 0.05), (62, 0))

# The words, in white, and where the foot of each line is. The visitors' ones are a
# little further out.
INK: Color = (235, 238, 243)
NUMBER = Letters(27.6, 855, 104, -10, 31, 535, 0.036)
FG = Letters(24.8, 865, 108, -10, 31, 535, 0.024)
ATT = replace(FG, gap=0.107)
NUMBER_PLACE = (1024.6, 47.6)
WORDS = (("FG", FG, 980.0), ("ATT", ATT, 1052.3))
WORDS_FOOT = 77.7
AWAY_WORDS = 5
WORDS_MIDDLE = 48.8
# The least room at each side of them, and how small they may get.
MARGIN = 18
SMALLEST = 0.6

# How far the end of the tab is from its place, and how soft it is.
COMES_HOME: Table = (
    *((18, 290), (19, 135.2), (20, 79.3), (21, 51.6), (22, 35.3), (23, 24)),
    *((24, 15.6), (25, 10.1), (26, 6.1), (27, 3.5), (28, 1.7), (29, 0.8)),
    *((30, 0.4), (31, 0)),
)
COMES_AWAY: Table = (
    *((18, 290), (19, 210), (20, 139), (21, 92), (22, 61.5), (23, 39), (24, 23)),
    *((25, 13), (26, 6), (27, 2.6), (28, 1.3), (29, 0.6), (31, 0)),
)
COMES_SOFT: Table = (
    *((18, 50), (19, 45), (20, 14), (21, 14), (22, 6), (23, 5), (24, 3), (26, 2)),
    (28, 1),
)
COMES_SOLID: Table = ((18, 0.6), (19, 0.78), (20, 1))
COMES_SOLID_AWAY: Table = ((18, 0.7), (19, 0.95), (20, 1))
GOES: Table = (
    *((0, 0), (1, 1), (2, 3), (3, 5.7), (4, 10), (5, 15.5), (6, 23.5), (7, 33)),
    *((8, 45), (9, 59), (10, 85), (11, 113), (12, 156), (13, 222), (14, 292)),
)
GOES_SOFT: Table = ((9, 1), (10, 8), (11, 18), (12, 25), (13, 40))
GONE = 14
# How far the words are from their place, and how solid they are.
WORDS_COME: Table = (
    *((29, 128), (30, 102), (31, 80), (32, 61.2), (33, 47.1), (34, 37), (35, 29.2)),
    *((36, 23.1), (37, 18.2), (38, 14.2), (39, 11), (40, 8.2), (41, 6.1), (42, 4.5)),
    *((43, 3), (44, 2), (45, 1), (46, 0.5), (47, 0.25), (48, 0)),
)
WORDS_SOLID: Table = (
    *((29, 0), (30, 0.04), (31, 0.09), (32, 0.15), (33, 0.21), (34, 0.27)),
    *((36, 0.38), (39, 0.54), (42, 0.69), (45, 0.86), (47, 0.92), (48, 0.97)),
    *((49, 0.98), (57, 1)),
)
WORDS_GO: Table = (
    *((0, 0), (1, 1), (2, 3), (3, 5.9), (4, 10.2), (5, 16.5), (6, 24.7), (7, 36)),
    *((8, 51), (9, 71.5), (10, 102.5), (11, 150.2), (12, 222), (13, 300)),
)

# The slanted lines that run outward: since when each is there, how strong it is beside
# the tab, and where it is. Under the tab they still glow for a while.
LINES: tuple[tuple[float, float, Table], ...] = (
    (9, 0.08, ((9, 885), (10, 894), (11, 898), (14, 901), (18, 906), (22, 912))),
    (
        3,
        0.16,
        (
            *((7.5, 928.5), (8, 930), (9, 938), (10, 948), (11, 957), (12, 962)),
            *((13, 967), (14, 970), (16, 975), (18, 977.5), (20, 980), (26, 982)),
        ),
    ),
    (
        4,
        0.21,
        (
            *((9.5, 993), (10, 994), (11, 1002), (12, 1014), (13, 1023), (14, 1030)),
            *((15, 1036), (16, 1040), (18, 1045), (20, 1051), (22, 1055), (26, 1057)),
        ),
    ),
    (
        5,
        0.25,
        (
            *((11.5, 1058), (12, 1059), (13, 1065), (14, 1079), (15, 1090)),
            *((16, 1098), (17, 1105), (18, 1110), (20, 1118), (22, 1124), (29, 1129)),
        ),
    ),
    (
        6,
        0.23,
        (
            *((13.5, 1123.5), (14, 1124), (15, 1129), (16, 1143), (17, 1157)),
            *((18, 1167), (19, 1174), (21, 1182), (26, 1190)),
        ),
    ),
    (
        7,
        0.23,
        ((16, 1188), (17, 1189), (18, 1196), (19, 1209), (21, 1226), (26, 1243)),
    ),
)
LINE_WIDE = 4.2
# How far they lean to the left in each row.
LINE_LEAN = 0.3
# From where to where they are downward, with soft ends.
LINE_ENDS: Table = ((-12, 0), (16, 1), (92, 1), (115, 0))
BESIDE_FADES: Table = ((23, 1), (34, 0))
UNDER_GLOWS = 0.16
UNDER_FADES: Table = ((25, 1), (33, 0))

# The logo slides toward the points and back, this far. The visitors' goes further.
LOGO_COMES: Table = (
    *((5, 0), (6, 0.5), (7, 2), (8, 6), (9, 18), (10, 22), (11, 23.5), (13, 23.5)),
    *((14, 22), (15, 20), (16, 14), (17, 0)),
)
LOGO_GOES: Table = (
    *((14, 0), (15, 0.5), (16, 2), (17, 6), (18, 18), (19, 22), (20, 23.5)),
    *((23, 23.5), (24, 23), (25, 22.5), (26, 21.5), (27, 20), (28, 16), (29, 4.5)),
    *((30, 2), (31, 1), (32, 0)),
)
AWAY_FURTHER = 1.16
# It is drawn so much further in, where no part of it is beyond the end of the bar.
INWARD = 40
# The shade in the team's color over it while it comes: how strong, and how far it goes
# inward from the top, the foot, the points and the end of the bar.
SHADES: Table = (
    *((7, 0), (8, 0.12), (9, 0.35), (10, 0.55), (11, 0.75), (12, 0.9), (13, 1)),
    *((15, 1), (16, 0.9), (17, 0.2), (18, 0)),
)
SHADE_EDGES = ((0.6, 20), (0.97, 27), (0.85, 32), (0.7, 26))
# How much of the plain color is behind the logo and in the dark corner beside it, and
# how much of the light line between bar and tab is there.
PLAIN_COMES: Table = ((16, 0), (17, 0.15), (18, 0.5), (19, 1))
PATTERN_GOES: Table = ((13, 1), (14, 0.65), (15, 0.4), (16, 0.2), (17, 0))
CORNER_GOES: Table = ((13, 1), (14, 0.95), (15, 0.6), (16, 0.35), (17, 0.2), (18, 0))
LINE_GOES: Table = ((13, 1), (14, 0.75), (20, 0.5), (27, 0))
LINE_WHITE = 0.45
LINE_THICK = 1.5
# What shines at the foot of that plain color, as long as the tab glows.
FOOT_GLOW = 0.45

# The ledges above and below the bar, which turn into the team's color as those of a
# penalty turn gold: how light each of the shapes in them is, toward white or black.
LEDGE_SHADES = (0.35, -0.7, 0.06)
# How strong the glow on them is, as long as the tab has one.
LEDGE_GLOW = 0.7
# When they begin to turn dark again. They take as long as they took to come.
LEDGES_WAIT = 28

# The tab above the bar, for when there is no room beside it, with all in one line: its
# corners, how high it is, and its words: how high they are, and where each is.
RISE = 48
ABOVE = ((505.5, -46.5), (892.5, -46.5), (873.5, 2.2), (483, 2.2))
ABOVE_HIGH = 24.8
ABOVE_NUMBER = 610.0
ABOVE_WORDS = (("FG", 726.5), ("ATT", 802.0))
ABOVE_FOOT = -10.5
# How far they move upward, of their way out of the bar beside it.
ABOVE_WORDS_MOVE = 0.45

# When all of it is at rest, and when nothing of it is left.
COMES, LEAVES = 63, 33


@dataclass(frozen=True)
class _Moment:
    """How far all of it is, in pictures since it came and since it goes."""

    since: float
    leaves: float | None

    def pick(self, comes: Table, goes: Table) -> float:
        """Return the value of the table that counts now; 0 if it has none for going."""
        if self.leaves is None:
            return at(comes, self.since)
        return at(goes, self.leaves) if goes else 0

    @property
    def glow(self) -> float:
        """How much of the light along the edges of the tab is there."""
        return 0 if self.leaves is not None else at(GLOW_FADES, self.since)


@dataclass(frozen=True)
class _Places:
    """A part of the canvas, and where each of its pixels is for the home team."""

    part: tuple[slice, slice]
    x: np.ndarray
    y: np.ndarray
    scale: float

    @property
    def across(self) -> np.ndarray:
        """Where each pixel is on the middle row, along the slant of the tab."""
        lean = along(ENDS, self.y) - at(ENDS, MIDDLE_ROW)
        return self.x - lean.astype(np.float32)

    def until(self, edge: float | np.ndarray, soft: float = 0) -> np.ndarray:
        """Return how much of each pixel is before an edge on the middle row."""
        return self._sharpen(edge - self.across, soft)

    def after(self, edge: np.ndarray) -> np.ndarray:
        """Return how much of each pixel is after an edge, given for each row."""
        return self._sharpen(self.x - edge.astype(np.float32), 0)

    def between(self, top: float, foot: float) -> np.ndarray:
        """Return how much of each row is between these two."""
        inside = self._sharpen(self.y - top, 0)
        return np.minimum(inside, self._sharpen(foot - self.y, 0))

    def _sharpen(self, inside: np.ndarray, soft: float) -> np.ndarray:
        pixels = max(soft * self.scale, 1)
        share = inside * (self.scale / pixels) + 0.5
        return share.clip(0, 1).astype(np.float32)


def _find(
    canvas: Canvas, away: bool, left: float, top: float, right: float, foot: float
) -> _Places:
    """Return a part of the canvas between these places of the home team."""
    if away:
        left, right = WIDE - right, WIDE - left
    part = canvas.part(left, top, right, foot)
    rows, columns = (np.arange(each.start, each.stop) + 0.5 for each in part)
    x = ((columns - canvas.before) / canvas.scale).astype(np.float32)
    y = ((rows - canvas.above) / canvas.scale).astype(np.float32)
    return _Places(part, WIDE - x if away else x, y[:, None], canvas.scale)


def _lay(canvas: Canvas, places: _Places, color: np.ndarray, solid: np.ndarray) -> None:
    """Lay a color, which can be another one in each pixel, as solid as this."""
    layer = np.empty((*solid.shape, 4), np.float32)
    layer[..., :3] = color * solid[..., None]
    layer[..., 3] = solid * 255
    canvas._over(places.part, layer)


def _put(canvas: Canvas, places: _Places, color: np.ndarray, solid: np.ndarray) -> None:
    """Do the same where nothing is on the canvas yet, which is much faster."""
    picture = canvas.picture[places.part]
    picture[..., :3] = color
    picture[..., 3] = solid * 255


# The colors.


def _luminance(color: np.ndarray) -> float:
    """Return how light a color looks, from 0 to 1."""
    shares = color / 255
    linear = np.where(
        shares <= 0.04045, shares / 12.92, ((shares + 0.055) / 1.055) ** 2.4
    )
    return float(linear @ (0.2126, 0.7152, 0.0722))


@lru_cache(maxsize=8)
def _plain(color: Color) -> np.ndarray:
    """Return the color of the tab, which is dark enough for white words."""
    plain = _purify(color, max(*color, 1), *PLAIN)
    while _luminance(plain) > MOST_LIGHT:
        plain *= 0.97
    return plain


@lru_cache(maxsize=8)
def _glow(color: Color) -> np.ndarray:
    """Return what shines in the color of the team."""
    return _purify(color, max(*color, GLOW_LEAST), *GLOW)


def _purify(
    color: Color, most: int, strong: float, white: float, purer: float
) -> np.ndarray:
    """Return a color whose strongest part is a share of this, purer than it was."""
    shares = (np.array(color, np.float32) / max(*color, 1)) ** purer
    return shares * (most * strong * (1 - white)) + 255 * white


def _as_color(shades: np.ndarray) -> Color:
    red, green, blue = (round(float(each)) for each in shades)
    return red, green, blue


def _lighten(color: Color, share: float) -> Color:
    """Return the color so far on its way to white, or to black below 0."""
    end = 255 if share > 0 else 0
    red, green, blue = (round(each + (end - each) * abs(share)) for each in color)
    return red, green, blue


# The tab.


def paint(canvas: Canvas, stage: Stage) -> None:
    """Lay the bar with its tab on the canvas."""
    since, leaves = stage.tab.since, stage.tab.leaves
    if not since or (leaves is not None and leaves * 30 >= LEAVES):
        canvas.lay_bar()
        return
    moment = _Moment(since * 30, None if leaves is None else leaves * 30)
    away, color = stage.field_goal.by_away, stage.paint.color
    small = _find_size(stage)
    is_beside = small >= SMALLEST
    if is_beside:
        _paint_beside(canvas, stage, moment, small)
    else:
        _paint_above(canvas, stage, moment)
    canvas.lay_bar()
    _paint_ledges(canvas, moment, away, color)
    _paint_end(canvas, stage, moment, is_beside)


def _find_size(stage: Stage) -> float:
    """Return how large the words can be beside the bar, of their usual size."""
    room = END - START - _missing(stage) - 2 * MARGIN
    return min(room / _number_width(_number(stage)), 1)


@lru_cache(maxsize=8)
def _number_width(number: str) -> float:
    return text_width(number, NUMBER)


def _missing(stage: Stage) -> float:
    """Return how much shorter than usual the tab has to be."""
    return max(REACH - stage.room, 0)


def _number(stage: Stage) -> str:
    return f"{stage.field_goal.yards}-YARD"


def _paint_beside(canvas: Canvas, stage: Stage, moment: _Moment, small: float) -> None:
    """Paint the lines and the tab beside the bar, behind it."""
    away, color = stage.field_goal.by_away, stage.paint.color
    missing = _missing(stage)
    shorter = 1 - missing / REACH
    has_lines = _paint_lines(canvas, moment, away, color, shorter)
    left = moment.pick(COMES_AWAY if away else COMES_HOME, GOES) * shorter
    has_come = moment.since > COMES_HOME[0][0]
    if not has_come or (moment.leaves is not None and moment.leaves >= GONE):
        return
    places = _find(canvas, away, 855, TOP - 1, 1185, FOOT + 1)
    if not places.x.size or not places.y.size:
        return
    end = END - missing - left
    soft = moment.pick(COMES_SOFT, GOES_SOFT)
    comes = COMES_SOLID_AWAY if away else COMES_SOLID
    solid = places.until(end, soft) * places.between(TOP, FOOT)
    # Only what is beside the bar, whose own edge is a little see-through.
    solid *= places.after(along(INNER, places.y) - 1)
    light = _find_glow(places, moment, end, shorter)
    plain = _plain(color)
    shade = plain + (_glow(color) - plain) * light[..., None]
    strong = COVERS if moment.leaves is not None else COVERS * at(comes, moment.since)
    solid *= np.float32(strong)
    if has_lines:
        _lay(canvas, places, shade, solid)
    else:
        _put(canvas, places, shade, solid)
    _write_beside(canvas, stage, moment, small)


def _find_glow(
    places: _Places, moment: _Moment, end: float, shorter: float
) -> np.ndarray:
    """Return how much light there is on each pixel of the tab."""
    light = np.zeros((places.y.size, places.x.size), np.float32)
    if moment.glow:
        above, below, outer = EDGE_GLOWS
        across = places.across
        insides = places.y - TOP, FOOT - places.y, end - across
        for (strong, deep), inside in zip((above, below, outer), insides, strict=True):
            shines = strong * (1 - inside / deep).clip(0, 1) ** 1.5
            light = np.maximum(light, shines.astype(np.float32))
        light *= moment.glow
    if moment.leaves is None and (under := at(UNDER_FADES, moment.since)):
        lines = _find_lines(places, moment.since, shorter, is_under=True)
        light += lines * np.float32(UNDER_GLOWS * under)
    return light


def _find_lines(
    places: _Places, since: float, shorter: float, *, is_under: bool
) -> np.ndarray:
    """Return how strong the slanted lines are on each pixel."""
    across = places.x + LINE_LEAN * (places.y - MIDDLE_ROW)
    strongest = np.zeros_like(across)
    for comes, strong, places_then in LINES:
        if since < comes:
            continue
        place = START + (at(places_then, since) - START) * shorter
        line = np.exp(-0.5 * ((across - place) / LINE_WIDE) ** 2)
        strongest = np.maximum(strongest, line if is_under else line * strong)
    return strongest


def _paint_lines(
    canvas: Canvas, moment: _Moment, away: bool, color: Color, shorter: float
) -> bool:
    """Paint the lines that run where the tab will be; tell whether there are some."""
    if moment.leaves is not None or moment.since < LINES[1][0]:
        return False
    fades = at(BESIDE_FADES, moment.since)
    places = _find(canvas, away, 860, LINE_ENDS[0][0], WIDE + REACH, LINE_ENDS[-1][0])
    if not fades or not places.x.size or not places.y.size:
        return False
    solid = _find_lines(places, moment.since, shorter, is_under=False)
    solid *= (along(LINE_ENDS, places.y) * fades).astype(np.float32)
    _put(canvas, places, _glow(color), solid)
    return True


def _write_beside(canvas: Canvas, stage: Stage, moment: _Moment, small: float) -> None:
    """Write the words on the tab beside the bar, in the middle of it."""
    opacity = moment.pick(WORDS_SOLID, ((0, 1),))
    if not opacity:
        return
    away = stage.field_goal.by_away
    missing = _missing(stage)
    shorter = 1 - missing / REACH
    move = moment.pick(WORDS_COME, WORDS_GO) * shorter
    middle = NUMBER_PLACE[0] - missing / 2
    middle = WIDE - middle - AWAY_WORDS * shorter if away else middle

    usual = [(_number(stage), NUMBER, *NUMBER_PLACE)]
    usual += [(text, letters, x, WORDS_FOOT) for text, letters, x in WORDS]
    words = tuple(
        (
            text,
            replace(letters, height=letters.height * small),
            (
                middle + (x - NUMBER_PLACE[0]) * small,
                WORDS_MIDDLE + (foot - WORDS_MIDDLE) * small,
            ),
        )
        for text, letters, x, foot in usual
    )
    # The bar lies over what has not come out of it yet.
    right = move if away else -move
    canvas.lay(_write(stage.scale, words), right=right, opacity=opacity)


@lru_cache(maxsize=4)
def _write(scale: float, words: tuple[tuple[str, Letters, Point], ...]) -> Patch:
    """Return words, each around its own place, as one picture."""
    return _join([write_once(scale, *each, INK) for each in words])


def _paint_above(canvas: Canvas, stage: Stage, moment: _Moment) -> None:
    """Paint the tab above the bar, with the same times as beside it."""
    away, color = stage.field_goal.by_away, stage.paint.color
    left = moment.pick(COMES_AWAY if away else COMES_HOME, GOES) / REACH
    if left >= 1:
        return
    top, foot = ABOVE[0][1], ABOVE[2][1]
    down = left * (foot - top)
    shape = fill(stage.scale, _mirrored(ABOVE, away), (0, 0, 0))
    rows = (shape.top + np.arange(len(shape.pixels)) + 0.5) / stage.scale
    plain = _plain(color)
    light = np.zeros(len(rows), np.float32)
    if moment.glow:
        # Only its upper edge moves, and shines.
        strong, deep = EDGE_GLOWS[0]
        light[:] = strong * (1 - (rows - top - down) / deep).clip(0, 1) ** 1.5
        light *= moment.glow
    pixels = shape.pixels.copy()
    pixels[..., :3] = (plain + (_glow(color) - plain) * light[:, None])[:, None]
    inside = (0, top + down, WIDE, foot)
    strong = COVERS
    if moment.leaves is None:
        strong *= at(COMES_SOLID, moment.since)
    canvas.lay(replace(shape, pixels=pixels), opacity=strong, inside=inside)
    _write_above(canvas, stage, moment, inside)


def _write_above(
    canvas: Canvas,
    stage: Stage,
    moment: _Moment,
    inside: tuple[float, float, float, float],
) -> None:
    """Write the words on the tab above the bar, all in one line."""
    opacity = moment.pick(WORDS_SOLID, ((0, 1),))
    if not opacity:
        return
    down = moment.pick(WORDS_COME, WORDS_GO) * ABOVE_WORDS_MOVE
    if moment.leaves is not None:
        # They go down together with the tab.
        down = inside[1] - ABOVE[0][1]
    # The line reads the same way on both sides, so it is only moved as a whole.
    right = WIDE - 2 * sum(x for x, _ in ABOVE) / len(ABOVE)
    right = right if stage.field_goal.by_away else 0
    words = [(_number(stage), NUMBER, ABOVE_NUMBER)]
    words += [
        (text, letters, x)
        for (text, x), (_, letters, _) in zip(ABOVE_WORDS, WORDS, strict=True)
    ]
    patch = _write(
        stage.scale,
        tuple(
            (text, replace(letters, height=ABOVE_HIGH), (x + right, ABOVE_FOOT))
            for text, letters, x in words
        ),
    )
    canvas.lay(patch, down=down, opacity=opacity, inside=inside)


# What changes on the bar itself.


@lru_cache(maxsize=8)
def _ledge(scale: float, upper: bool, away: bool, color: Color) -> Patch:
    """Return one of the ledges of the bar on one side, in the team's color."""
    shapes = UPPER_LINE if upper else LOWER_LINE
    return _join(
        [
            fill(
                scale,
                _mirrored(corners, away),
                _lighten(color, light),
                opacity=opacity,
            )
            for (corners, _, opacity), light in zip(shapes, LEDGE_SHADES, strict=True)
        ]
    )


def _paint_ledges(canvas: Canvas, moment: _Moment, away: bool, color: Color) -> None:
    """Paint the ledges, as far as the color has run along them."""
    pictures = moment.since
    if moment.leaves is not None:
        pictures = min(pictures, LEDGES_WAIT - moment.leaves)
    seconds = LINES_START + pictures / 30
    if pictures <= 0:
        return
    for upper in (True, False):
        mask = None
        if seconds < LINES_THERE:
            mask = _run(canvas, seconds, 0 if upper else LOWER_RUNS)
        canvas.lay(_ledge(canvas.scale, upper, away, color), mask=mask)
        if moment.glow:
            lit = _ledge(canvas.scale, upper, away, _as_color(_glow(color)))
            canvas.lay(lit, opacity=moment.glow * LEDGE_GLOW, mask=mask)


def _run(canvas: Canvas, seconds: float, further_in: float) -> np.ndarray:
    """Return how much of each pixel the color has reached, from three places."""
    columns = np.arange(canvas.size[1]) + 0.5 - canvas.before
    beyond = np.abs(columns / canvas.scale - MIDDLE) + further_in
    reached = np.zeros(canvas.size[1], np.float32)
    for start, reaches in LINE_RUNS:
        inner = ((beyond - start) * canvas.scale + 0.5).clip(0, 1)
        outer = ((at(reaches, seconds) - beyond) * canvas.scale + 0.5).clip(0, 1)
        reached = np.maximum(reached, inner * outer)
    return np.broadcast_to(reached, canvas.size)


class _Inward(_Canvas):
    """A bar whose logos are drawn further in, so that none is cut off at its end."""

    def emblem(self, name: str, middle: Any, height: float, **rest: Any) -> None:
        x, y = middle
        inward = INWARD if x < MIDDLE else -INWARD
        super().emblem(name, (x + inward, y), height, **rest)


@dataclass(frozen=True)
class _End:
    """What the end of the bar with the logo is made of. Its colors are as strong as
    they are solid."""

    # Without the logo, and that alone.
    ground: np.ndarray
    logo: np.ndarray
    # How much of each pixel is not in the dark corner, and not under the record.
    beside_corner: np.ndarray
    beside_tag: np.ndarray


@lru_cache(maxsize=2)
def _draw_end(bar: Bar, names: Display, width: int, art: str, is_away: bool) -> _End:
    """Return the parts of the end of the bar, as large as the whole bar."""
    team = find_team(names.away_name, names.away_nickname)
    if not is_away:
        team = find_team(names.home_name, names.home_nickname)
    paints = paint_sides(bar, names, art)
    canvas = _Inward(
        replace(bar, logo_places=False), _paint_plate(bar, *paints, names), width
    )
    ground = _strengthen(np.asarray(canvas.image))
    size = canvas.image.size
    only = canvas.bare((0, 0, 0))
    only.outline = only.outline.point([255] * 256)
    side, facing = (bar.away, "right") if is_away else (bar.home, "left")
    _draw_emblem(only, side, team, facing, art, paints[0 if is_away else 1])
    places = _open(f"bars/{bar.plate}_logos.png").convert("L").resize(size)
    beside_tag = np.ones((size[1], size[0]), np.float32)
    record = names.away_record if is_away else names.home_record
    if record:
        tag = _draw_tag(bar, size, not is_away, _is_wide(not is_away, record))
        beside_tag -= (np.asarray(tag, np.float32)[..., 3] / 200).clip(0, 1)
    return _End(
        ground,
        _strengthen(np.asarray(only.image)),
        np.asarray(places, np.float32)[..., None] / 255,
        beside_tag,
    )


def _strengthen(picture: np.ndarray) -> np.ndarray:
    """Return a picture with its colors only as strong as they are solid."""
    strong = picture.astype(np.float32)
    strong[..., :3] *= strong[..., 3:] / 255
    return strong


def _names_of(display: Display) -> Display:
    """Return only what the end of the bar shows of a score."""
    return Display(
        display.away_name,
        0,
        display.home_name,
        0,
        away_nickname=display.away_nickname,
        home_nickname=display.home_nickname,
        away_record=display.away_record,
        home_record=display.home_record,
    )


def _paint_end(canvas: Canvas, stage: Stage, moment: _Moment, is_beside: bool) -> None:
    """Paint the end of the bar with the logo, and the line between bar and tab.

    Only a tab beside the bar makes the end plain, as if the two were one.
    """
    away, color = stage.field_goal.by_away, stage.paint.color
    pattern = corner = line = 0.0
    if is_beside:
        pattern = moment.pick(PLAIN_COMES, PATTERN_GOES)
        corner = moment.pick(PLAIN_COMES, CORNER_GOES)
        line = moment.pick(PLAIN_COMES, LINE_GOES)
    slides = moment.pick(LOGO_COMES, LOGO_GOES)
    shade = moment.pick(SHADES, ())
    if not (pattern or corner or line or slides or shade):
        return
    places = _find(canvas, away, 705, 7, 893, 86)
    if not places.x.size or not places.y.size:
        return
    there = places.after(along(OUTER, places.y) + 1)
    there = np.minimum(there, 1 - places.after(along(INNER, places.y)))
    below = canvas.picture[places.part]
    if pattern or corner or slides or shade:
        end = _draw_end(
            stage.bar, _names_of(stage.display), stage.width, stage.art, away
        )
        slides *= AWAY_FURTHER if away else 1
        painted = _mix_end(
            end, canvas, places, moment, color, (pattern, corner), slides
        )
        rows, columns = _on_bar(canvas, places)
        share = (there * end.beside_tag[rows, columns])[..., None]
        below += (painted - below) * share
    if line:
        places = _find(canvas, away, 857, 7, 893, 86)
        near = 1 - np.abs(places.x - along(INNER, places.y)) / LINE_THICK
        solid = (near * 1.5).clip(0, 1).astype(np.float32) * np.float32(line)
        light = np.array(_lighten(color, LINE_WHITE), np.float32)
        _lay(canvas, places, light, solid)


def _on_bar(canvas: Canvas, places: _Places) -> tuple[slice, slice]:
    """Return the rows and columns of the bar itself that a part of the canvas has."""
    rows, columns = places.part
    return (
        slice(rows.start - canvas.above, rows.stop - canvas.above),
        slice(columns.start - canvas.before, columns.stop - canvas.before),
    )


def _mix_end(
    end: _End,
    canvas: Canvas,
    places: _Places,
    moment: _Moment,
    color: Color,
    plain_shares: tuple[float, float],
    slides: float,
) -> np.ndarray:
    """Return the end of the bar with its ground, its logo and its dark corner."""
    away = bool(places.x.size > 1 and places.x[0] > places.x[-1])
    rows, columns = _on_bar(canvas, places)
    ground, beside = end.ground[rows, columns], end.beside_corner[rows, columns]
    pattern, corner = plain_shares

    plain = np.empty_like(ground)
    foot = ((places.y - 40) / 45).clip(0, 1) * FOOT_GLOW * moment.glow
    dark = _plain(color)
    plain[..., :3] = dark + (_glow(color) - dark) * foot[..., None]
    plain[..., 3] = 255

    logo = _slide(end.logo, canvas.scale, slides, away, (rows, columns))
    if pattern == corner == 1:
        # Only the light lines at the top and the foot are left of the ground.
        plain += (ground - plain) * (1 - places.between(8, 85)[..., None])
        return plain * (1 - logo[..., 3:] / 255) + logo

    shade = np.zeros((*ground.shape[:2], 1), np.float32)
    if strong := moment.pick(SHADES, ()):
        shade[..., 0] = _find_shade(places) * strong
    # The light lines at the top and the foot stay.
    inner = places.between(8, 85)[..., None]
    mixed = ground + (plain - ground) * (inner * np.float32(pattern))
    mixed = mixed * (1 - logo[..., 3:] / 255) + logo
    mixed += (plain - mixed) * (shade * inner)
    dark_corner = (1 - beside) * np.float32(1 - corner)
    mixed += (ground - mixed) * dark_corner
    mixed[..., :3] *= 255 / np.maximum(mixed[..., 3:], 1)
    return mixed


def _find_shade(places: _Places) -> np.ndarray:
    """Return how much of the logo is in the shade that comes from all edges."""
    insides = (
        places.y - TOP,
        FOOT - places.y,
        places.x - along(OUTER, places.y),
        along(INNER, places.y) - places.x,
    )
    lit = np.ones((places.y.size, places.x.size), np.float32)
    for (strong, deep), inside in zip(SHADE_EDGES, insides, strict=True):
        lost = (1.4 * (1 - inside.astype(np.float32) / deep)).clip(0, 1)
        lit *= 1 - strong * lost
    return 1 - lit


def _slide(
    logo: np.ndarray,
    scale: float,
    slides: float,
    away: bool,
    part: tuple[slice, slice],
) -> np.ndarray:
    """Return a part of the bar with the logo in it, so far toward the points."""
    rows, columns = part
    right = (slides - INWARD) * scale * (1 if away else -1)
    way = np.array([[1, 0, right - columns.start], [0, 1, -rows.start]], np.float32)
    size = columns.stop - columns.start, rows.stop - rows.start
    return cv2.warpAffine(logo, way, size, flags=cv2.INTER_LINEAR)


KICK = Kick(
    paint,
    rise=RISE,
    reach=REACH,
    tab=COMES / 30,
    tab_goes=LEAVES / 30,
)
