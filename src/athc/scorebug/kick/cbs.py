"""CBS's field goal tab, and its strip with the wind.

The tab rises empty out of the half of the team that kicks, and then its letters blink
on. The strip rises as empty: chevrons in the teams' colors run outward in it, and two
white ones open from its middle and leave the words behind them. Both slide back down
behind the bar.
"""

from functools import lru_cache
from math import ceil, floor

import cv2
import numpy as np

from athc.scorebug.bars import paint_sides
from athc.scorebug.changes import CBS_MIDDLE, Table, along, at
from athc.scorebug.display import Wind
from athc.scorebug.kick.parts import Canvas, Kick, Stage, by_picture
from athc.scorebug.penalty.cbs import LEAN
from athc.scorebug.penalty.parts import Letters, Patch, fill, text_width, write
from athc.scorebug.teams import Color

# Rows and columns of a picture.
type Part = tuple[slice, slice]
# How many rows of a layer are turned into the colors of a picture at once.
ROWS_AT_ONCE = 8

WHITE: Color = (250, 250, 250)

# The tab over the visitors: its left, top and right. Over the home team it is mirrored
# around the middle of the bar. Only its upper outer corner is round.
TAB = (1.2, -40.5, 260)
ROUND = 8
# How far down behind the bar it goes: its round corners let it through.
BEHIND = 9
# It is as dark as this beside the team's color, and the game shows through.
TAB_DARKER = 0.72
TAB_SOLID = 0.74
# The light line at its top: how thick and how solid it is, and how much of that there
# is this far from the ends of the tab.
TAB_LINE = 2
TAB_LINE_SOLID = 0.29
TAB_LINE_FADES: Table = (
    (14, 0),
    (26, 0.15),
    (38, 0.36),
    (50, 0.64),
    (62, 0.86),
    (76, 1),
)
TAB_LETTERS = Letters(19.4, weight=790, width=95, size=40, open=520)
TAB_FOOT = -9.9
TAB_ROOM = 240
# How far it is below its place while it comes, and how solid its letters are then. At
# first it is so far down that the round corners of the bar do not show it either.
TAB_RISES = by_picture(
    *(50, 30.5, 21, 16.5, 12, 8.5, 6.3, 4.5, 3, 2.4, 1.5, 0.6, 0.3, 0.1, 0)
)
BLINKS = by_picture(
    *(0, 0.05, 0.22, 0.23, 0.12, 0.17, 0.45, 0.54, 0.43, 0.45, 0.8, 1), first=4
)
# The same while it goes, with its letters. A black one is behind it, which is slower.
TAB_SINKS = by_picture(
    *(0, 0.1, 0.25, 0.3, 0.45, 0.65, 1.05, 1.6, 2.2, 3.4, 5.1, 7.2, 11, 16.5, 24),
    *(32.5, 41, 50),
)
TAB_GOES = TAB_SINKS[-1][0]
BLACK_SINKS = by_picture(0, 1, 2.7, 5, 8.5, 13, 18, 26.5, 37.5, 50, first=8)
BLACK_SOLID = by_picture(0, 0.25, 0.4, 0.65, 0.9, 1, first=9)
BEHIND_TAB: Color = (20, 24, 20)

# The strip with the wind: its left, top and right.
STRIP = (17, -52.6, 797)
# How far down behind the bar it goes.
STRIP_BEHIND = 1
STRIP_COLOR: Color = (18, 17, 14)
STRIP_SOLID = 0.845
# How much white is on it by its rows, from its top down.
STRIP_SHINES: Table = (
    (0, 0.15),
    (4, 0.13),
    (6, 0.095),
    (8, 0.062),
    (11, 0.036),
    (15, 0.018),
    (22, 0),
)
# The line around it: how thick it is, and how solid by the same rows.
STRIP_LINE = 1.7
STRIP_LINE_SOLID: Table = (
    (0, 0.52),
    (8, 0.52),
    (14, 0.4),
    (20, 0.2),
    (28, 0.05),
    (34, 0),
)

# The wind is alone on it, so it is in the middle, where CBS has the title of its other
# strips. On TV it stands at the right, after WEATHER, the temperature and the rain.
WIND_LETTERS = Letters(16.6, weight=690, width=90, size=30, open=520)
WORDS_FOOT = -18.2

# The way in. The strip is this far below its place.
STRIP_RISES = by_picture(
    *(53.5, 43, 35.5, 28.3, 23, 18, 14, 11, 7.3, 4.3, 2.9, 1.3, 0.6, 0.2, 0)
)
LINE_COMES = by_picture(0, 0.1, 0.15, 0.25, 0.35, 0.42, 0.5, 0.6, 0.8, 1, first=5)
# The chevrons in the teams' colors point outward, with their points in this row. They
# are in places with the same distance from each other on both sides of the middle.
# Each opens from a line to fill its place, and closes to a line again.
POINT_ROW = -20
CHEVRON = 48
CHEVRONS = 8
# Where the middle of the first one is, from that of the strip, when it starts to open
# and when it has closed, and how much later the next one does both.
FIRST_CHEVRON = 40
OPENS = -1 / 30
OPENS_AFTER = 2 / 30
CLOSES = 10 / 30
CLOSES_AFTER = 1 / 30
CHEVRONS_UNTIL = CLOSES + CHEVRONS * CLOSES_AFTER + 2 / 30
# The first one is weak and narrow.
FIRST_SOLID = 0.38
FIRST_WIDE = 0.6
CHEVRON_OPENS = by_picture(0, 2, 7, 12.5, 34, 46, CHEVRON + 1)
CHEVRON_CLOSES = by_picture(CHEVRON + 1, 46, 35, 11, 3, 0.8, 0, first=-4)
CHEVRON_DRIFTS = by_picture(0, 6, 13, 15, 16, first=-4)
# The two white ones: how far their points are from the middle, and how far the inner
# edges of those are. The sides of these are steeper.
WHITE_LEAN = 0.42
WHITE_FRONT = by_picture(
    *(0, 33.5, 61.5, 123, 268.5, 341.5, 373, 385.5, 386.5, 388, 389, 390, 391.5, 393),
    *(395, 397, 399, 401, 403, 405),
    first=11,
)
WHITE_BACK = by_picture(
    *(0, 18, 30.5, 75, 204, 272, 307, 330, 351, 366, 374.7, 381.4, 385.6, 388.5, 391),
    *(394, 396.5, 399, 401.5, 405),
    first=11,
)
WHITE_FROM, WHITE_UNTIL = 11 / 30, 30 / 30
# The light behind and ahead of them: how strong it is, and how much of that is there
# so far from them.
GLOW_BEHIND = by_picture(0, 0.15, 0.24, 0.32, 0.42, 0.36, 0.25, 0.12, 0, first=11)
GLOW_AHEAD = by_picture(0, 0.12, 0.17, 0.17, 0.17, 0.15, 0.1, 0, first=11)
BEHIND_FADES: Table = ((0, 1), (8, 0.7), (16, 0.53), (32, 0.3), (48, 0.14), (64, 0))
AHEAD_FADES: Table = ((0, 1), (10, 0.7), (30, 0.25), (50, 0))
# The wind fades in with its letters closer to each other: how far apart they are.
WIND_COMES = by_picture(0, 0.06, 0.17, 0.3, 0.5, 0.65, 0.8, 0.95, 1, first=13)
WIND_SPREADS = by_picture(
    *(0.66, 0.7, 0.78, 0.826, 0.865, 0.895, 0.92, 0.94, 0.953, 0.965, 0.976, 0.982),
    *(0.988, 0.994, 0.997, 1),
    first=14,
)
# The way out: all of it sinks as it is.
STRIP_SINKS = by_picture(
    *(0, 0.2, 0.4, 0.9, 1.5, 2.4, 3.4, 4.9, 6.7, 9.2, 11.3, 15.2, 19.3, 24.8, 31.2),
    *(38, 45.3, 53.5),
)
STRIP_GOES = STRIP_SINKS[-1][0]


def paint(canvas: Canvas, stage: Stage) -> None:
    """Lay the bar on the canvas, with the tab and the strip behind it."""
    _raise_strip(canvas, stage)
    _raise_tab(canvas, stage)
    canvas.lay_bar()


def _mirror(x: float) -> float:
    """Return the same place on the other side of the bar."""
    return 2 * CBS_MIDDLE - x


def _raise_tab(canvas: Canvas, stage: Stage) -> None:
    """Raise the tab with the distance over the team that kicks, or let it sink."""
    since, leaves, yards = stage.tab.since, stage.tab.leaves, stage.field_goal.yards
    if since is None or yards is None or (leaves is not None and leaves >= TAB_GOES):
        return
    down = at(TAB_RISES, since)
    if leaves is not None:
        down = max(down, at(TAB_SINKS, leaves))
    by_away, scale = stage.field_goal.by_away, stage.scale
    left, top, right = TAB
    if not by_away:
        left, right = _mirror(right), _mirror(left)
    part = canvas.part(left, top - 1, right, BEHIND)
    if _is_empty(part):
        return
    paint = stage.paint
    tab = _draw_tab(scale, paint.color, by_away)
    layer = _cut(canvas, part, tab.strong, tab, down)
    if leaves is not None:
        # What is under the tab is taken away, as it would shine through.
        shape = _shape_tab(scale, BEHIND_TAB, by_away)
        black = _cut(canvas, part, shape.strong, shape, at(BLACK_SINKS, leaves))
        free = (1 - layer[..., 3:] * np.float32(1 / (255 * TAB_SOLID))).clip(0)
        black *= free * np.float32(at(BLACK_SOLID, leaves))
        layer = _lay_over(black, layer)
    solid = at(BLINKS, since)
    if solid > 0:
        place = (left + right) / 2, TAB_FOOT
        ink = paint.down_ink or WHITE
        words = f"{yards}-YD ATTEMPT"
        text = write(scale, words, TAB_LETTERS, place, ink, room=TAB_ROOM)
        letters = _cut(canvas, part, text.strong, text, down)
        layer = _lay_over(layer, letters * np.float32(solid))
    _put(canvas, part, layer)


# All that comes and goes is first put together in a small layer, and only then laid on
# the canvas: on that each thing would cost much more time. The colors in a layer are
# only as strong as they are solid.


def _is_empty(part: Part) -> bool:
    """Tell whether a part of a picture has no pixels, as on a tiny bar."""
    return any(each.start >= each.stop for each in part)


def _cut(
    canvas: Canvas, part: Part, pixels: np.ndarray, patch: Patch, down: float
) -> np.ndarray:
    """Return what a part of the canvas would have of a patch that is this far down."""
    rows, columns = part
    x = patch.left + canvas.before - columns.start
    y = patch.top + canvas.above + down * canvas.scale - rows.start
    way = np.array([[1, 0, x], [0, 1, y]], np.float32)
    size = columns.stop - columns.start, rows.stop - rows.start
    return cv2.warpAffine(pixels, way, size, flags=cv2.INTER_LINEAR)


def _lay_over(layer: np.ndarray, other: np.ndarray) -> np.ndarray:
    """Lay another layer on one, and return that."""
    layer *= 1 - other[..., 3:] * np.float32(1 / 255)
    layer += other
    return layer


def _put(canvas: Canvas, part: Part, layer: np.ndarray) -> None:
    """Lay a layer on a part of the canvas, on which there mostly is nothing yet."""
    below = canvas.picture[part]
    if below[..., 3].any():
        under = below.copy()
        under[..., :3] *= under[..., 3:] * np.float32(1 / 255)
        layer = _lay_over(under, layer)
    # A few rows at a time fit in the processor's own memory: that is much faster.
    for first in range(0, len(layer), ROWS_AT_ONCE):
        rows = slice(first, first + ROWS_AT_ONCE)
        some = layer[rows]
        strong = np.float32(255) / np.maximum(some[..., 3], np.float32(0.255))
        strong = cv2.merge([strong, strong, strong, np.ones_like(strong)])
        np.multiply(some, strong, out=below[rows])


def _shape_tab(scale: float, color: Color, by_away: bool, solid: float = 1) -> Patch:
    """Return the tab without its line. Only its outer end is cut to its length."""
    left, top, right = TAB
    # The other corners are far enough away not to be seen.
    ends = (left, right + 2 * ROUND)
    if not by_away:
        ends = _mirror(ends[1]), _mirror(ends[0])
    corners = (ends[0], top), (ends[1], BEHIND + 2 * ROUND)
    return fill(scale, corners, color, radius=ROUND, opacity=solid)


@lru_cache(maxsize=8)
def _draw_tab(scale: float, color: Color, by_away: bool) -> Patch:
    """Return the tab in a team's color, without its letters."""
    red, green, blue = (round(each * TAB_DARKER) for each in color)
    shape = _shape_tab(scale, (red, green, blue), by_away, TAB_SOLID)
    down, across = _find_places(shape, scale)
    left, top, right = TAB
    if not by_away:
        left, right = _mirror(right), _mirror(left)
    ends = np.minimum(across - left, right - across)
    rows = ((top + TAB_LINE - down) * scale + 0.5).clip(0, 1)
    light = TAB_LINE_SOLID * rows[:, None] * along(TAB_LINE_FADES, ends)
    return Patch(_whiten(shape.pixels, light), shape.left, shape.top)


def _find_places(patch: Patch, scale: float) -> tuple[np.ndarray, np.ndarray]:
    """Return where the middles of a patch's rows and columns are on the plate."""
    rows, columns = (np.arange(size) + 0.5 for size in patch.pixels.shape[:2])
    return (rows + patch.top) / scale, (columns + patch.left) / scale


def _whiten(pixels: np.ndarray, light: np.ndarray) -> np.ndarray:
    """Return a shape with so much white laid on each of its pixels."""
    return _lay_color(pixels, WHITE, light * (pixels[..., 3] > 0))


def _lay_color(pixels: np.ndarray, color: Color, share: np.ndarray) -> np.ndarray:
    """Return a shape with a color on it, which is as solid as this on each pixel."""
    share = share[..., None].astype(np.float32)
    below = pixels[..., 3:] / 255 * (1 - share)
    solid = below + share
    colors = pixels[..., :3] * below + np.array(color, np.float32) * share
    return np.concatenate([colors / np.maximum(solid, 1e-3), solid * 255], axis=2)


def _raise_strip(canvas: Canvas, stage: Stage) -> None:
    """Raise the strip with the wind, or let it sink."""
    since, leaves = stage.blows.since, stage.blows.leaves
    if since is None or (leaves is not None and leaves >= STRIP_GOES):
        return
    down = at(STRIP_RISES, since)
    if leaves is not None:
        down = max(down, at(STRIP_SINKS, leaves))
    strip = _draw_strip(stage.scale)
    left = strip.left + canvas.before
    top = floor(strip.top + canvas.above + down * canvas.scale)
    foot = canvas.part(0, 0, 0, STRIP_BEHIND)[0].stop
    part = slice(top, foot), slice(left, left + strip.pixels.shape[1])
    if _is_empty(part):
        return
    words = _say_wind(stage.wind)
    if since < WHITE_UNTIL:
        # Nothing is done for the rows that are still behind the bar.
        layer = _draw_coming(stage, words, since, foot - top)
    else:
        layer = _draw_rest(stage.scale, words)
    _put(canvas, part, _cut(canvas, part, layer, strip, down))


def _say_wind(wind: Wind) -> str:
    """Return the words for the wind."""
    parts = "WIND:", wind.direction.upper(), str(wind.speed), "MPH"
    return " ".join(part for part in parts if part)


def _shape_strip(scale: float, color: Color, thinner: float = 0) -> Patch:
    """Return the strip in a color, or what is inside a line around it."""
    left, top, right = STRIP
    corners = (left + thinner, top + thinner), (right - thinner, 2 * ROUND)
    return fill(scale, corners, color, radius=ROUND - thinner)


@lru_cache(maxsize=4)
def _draw_strip(scale: float) -> Patch:
    """Return the empty strip without the line around it, as far down as it is seen."""
    shape = _shape_strip(scale, STRIP_COLOR)
    seen = shape.pixels[: max(round(STRIP_BEHIND * scale) - shape.top, 1)]
    pixels = seen.copy()
    pixels[..., 3] *= STRIP_SOLID
    strip = Patch(pixels, shape.left, shape.top)
    rows = _find_places(strip, scale)[0] - STRIP[1]
    shine = along(STRIP_SHINES, rows)[:, None] * (seen[..., 3] / 255)
    return Patch(_lay_color(pixels, WHITE, shine), shape.left, shape.top)


@lru_cache(maxsize=4)
def _draw_line(scale: float) -> tuple[Patch, ...]:
    """Return the line around the strip, which fades on its sides down to the bar.

    It is in three parts, its top and its sides, as nothing is between those.
    """
    shape, inner = (_shape_strip(scale, WHITE, each) for each in (0, STRIP_LINE))
    pixels = shape.pixels.copy()
    high, wide = inner.pixels.shape[:2]
    top, left = inner.top - shape.top, inner.left - shape.left
    part = pixels[top : top + high, left : left + wide, 3]
    part -= np.minimum(inner.pixels[: len(part), : part.shape[1], 3], part)
    rows = _find_places(shape, scale)[0] - STRIP[1]
    pixels[..., 3] *= along(STRIP_LINE_SOLID, rows)[:, None]
    corner = ceil(ROUND * scale) + 1
    last = max(pixels.shape[1] - corner, corner)
    return (
        Patch(pixels[:corner], shape.left, shape.top),
        Patch(pixels[corner:, :corner], shape.left, shape.top + corner),
        Patch(pixels[corner:, last:], shape.left + last, shape.top + corner),
    )


@lru_cache(maxsize=2)
def _draw_rest(scale: float, words: str) -> np.ndarray:
    """Return a layer with the strip at rest."""
    layer = _draw_strip(scale).strong.copy()
    _write_words(layer, scale, words, WHITE_UNTIL)
    for line in _draw_line(scale):
        _stamp(layer, scale, line)
    return layer


def _draw_coming(stage: Stage, words: str, since: float, rows: int) -> np.ndarray:
    """Return a layer with the upper rows of the strip while things move on it."""
    scale = stage.scale
    layer = _draw_strip(scale).strong[:rows].copy()
    if since < CHEVRONS_UNTIL:
        _lay_chevrons(layer, stage, since)
    _write_words(layer, scale, words, since)
    if since > WHITE_FROM:
        _lay_white(layer, scale, since)
    for line in _draw_line(scale):
        _stamp(layer, scale, line, opacity=at(LINE_COMES, since))
    return layer


@lru_cache(maxsize=4)
def _draw_sheet(scale: float, color: Color) -> np.ndarray:
    """Return a layer of the strip's size that is all in one color."""
    size = _draw_strip(scale).pixels.shape[:2]
    return np.full((*size, 4), (*color, 255), np.float32)


def _tint(
    layer: np.ndarray, scale: float, part: Part, color: Color, share: np.ndarray
) -> None:
    """Lay a color on a part of a layer of the strip, as solid as this on each pixel."""
    if _is_empty(part):
        return
    sheet = _draw_sheet(scale, color)[part]
    layer[part] = cv2.blendLinear(layer[part], sheet, 1 - share, share)


def _stamp(
    layer: np.ndarray, scale: float, patch: Patch, right: float = 0, opacity: float = 1
) -> None:
    """Lay a white patch on a layer of the strip, this much further to the right."""
    if opacity <= 0:
        return
    strip, solid = _draw_strip(scale), patch.pixels[..., 3]
    x = patch.left - strip.left + right * scale
    first, top = floor(x), patch.top - strip.top
    if x != first:
        way = np.array([[1, 0, x - first], [0, 1, 0]], np.float32)
        solid = cv2.warpAffine(solid, way, (solid.shape[1] + 1, solid.shape[0]))
    rows, columns = layer.shape[:2]
    y0, x0 = max(top, 0), max(first, 0)
    y1, x1 = min(top + solid.shape[0], rows), min(first + solid.shape[1], columns)
    if y0 < y1 and x0 < x1:
        share = solid[y0 - top : y1 - top, x0 - first : x1 - first]
        part = slice(y0, y1), slice(x0, x1)
        _tint(layer, scale, part, WHITE, share * np.float32(opacity / 255))


@lru_cache(maxsize=4)
def _find_out(scale: float, lean: float) -> np.ndarray:
    """Return how far out the point of a chevron is when it reaches each pixel."""
    down, across = _find_places(_draw_strip(scale), scale)
    beside = np.abs(across - CBS_MIDDLE) + lean * np.abs(down - POINT_ROW)[:, None]
    return beside.astype(np.float32)


@lru_cache(maxsize=4)
def _find_shape(scale: float) -> np.ndarray:
    """Return how much of each pixel is in the strip, which has round corners."""
    solid = _shape_strip(scale, WHITE).pixels[..., 3] / 255
    return solid[: len(_draw_strip(scale).pixels)].astype(np.float32)


def _find_columns(scale: float, near: float, far: float) -> tuple[slice, slice]:
    """Return the columns of the strip so far from its middle, on its left and right.

    They also have all rows of a chevron whose point is there.
    """
    strip = _draw_strip(scale)
    size, half = strip.pixels.shape[1], round(CBS_MIDDLE * scale) - strip.left
    # The furthest that an edge is behind its point, and a pixel for its smooth end.
    near -= LEAN * (POINT_ROW - STRIP[1]) + 1 / scale
    far += 1 / scale
    places = CBS_MIDDLE - far, CBS_MIDDLE - near, CBS_MIDDLE + near, CBS_MIDDLE + far
    x0, x1, x2, x3 = (round(each * scale) - strip.left for each in places)
    return (
        slice(min(max(x0 - 1, 0), half), min(max(x1 + 1, 0), half)),
        slice(min(max(x2 - 1, half), size), min(max(x3 + 1, half), size)),
    )


def _between(out: np.ndarray, inner: float, outer: float, scale: float) -> np.ndarray:
    """Return how much of each pixel is between two edges with a point."""
    inside = (out - np.float32(inner)) * np.float32(scale) + np.float32(0.5)
    before = np.float32((outer - inner) * scale + 1) - inside
    return inside.clip(0, 1) * before.clip(0, 1)


def _lay_chevrons(layer: np.ndarray, stage: Stage, seconds: float) -> None:
    """Lay the chevrons in the teams' colors on a layer of the strip."""
    scale, rows = stage.scale, len(layer)
    bands = _find_bands(seconds)
    if not bands:
        return
    out = _find_out(scale, LEAN)[:rows]
    share = np.zeros_like(out)
    for inner, outer, solid in bands:
        for columns in _find_columns(scale, inner, outer):
            band = _between(out[:, columns], inner, outer, scale) * np.float32(solid)
            share[:, columns] = np.maximum(share[:, columns], band)
    near, far = bands[0][0], bands[-1][1]
    if seconds > WHITE_FROM:
        # The white ones leave nothing of them behind.
        front = at(WHITE_FRONT, seconds)
        ahead = _find_out(scale, WHITE_LEAN)[:rows]
        for columns in _find_columns(scale, near, max(front, near)):
            share[:, columns] *= _between(ahead[:, columns], front, 2 * far, scale)
        near = max(near, front)
    sides = paint_sides(stage.bar, stage.display, stage.art)
    shape = _find_shape(scale)[:rows]
    for columns, side in zip(_find_columns(scale, near, far), sides, strict=True):
        part = slice(0, rows), columns
        _tint(layer, scale, part, side.color, share[part] * shape[part])


def _find_bands(seconds: float) -> list[tuple[float, float, float]]:
    """Return where each chevron starts and ends, from the middle, and how solid it is.

    They come one after the other from the middle outward.
    """
    bands = []
    for number in range(CHEVRONS):
        closes = seconds - CLOSES - number * CLOSES_AFTER
        opened = at(CHEVRON_OPENS, seconds - OPENS - number * OPENS_AFTER)
        wide = min(opened, at(CHEVRON_CLOSES, closes)) / 2
        if wide <= 0:
            continue
        middle = FIRST_CHEVRON + number * CHEVRON + at(CHEVRON_DRIFTS, closes)
        solid = 1.0
        if number == 0:
            solid, wide = FIRST_SOLID, wide * FIRST_WIDE
        bands.append((middle - wide, middle + wide, solid))
    return bands


def _lay_white(layer: np.ndarray, scale: float, seconds: float) -> None:
    """Lay the white chevrons and their light on a layer of the strip."""
    rows = len(layer)
    inner, outer = at(WHITE_BACK, seconds), at(WHITE_FRONT, seconds)
    behind, ahead = at(GLOW_BEHIND, seconds), at(GLOW_AHEAD, seconds)
    near = inner - (BEHIND_FADES[-1][0] if behind else 0)
    far = outer + (AHEAD_FADES[-1][0] if ahead else 0)
    for columns in _find_columns(scale, near, far):
        part = slice(0, rows), columns
        out = _find_out(scale, WHITE_LEAN)[part]
        share = _between(out, inner, outer, scale)
        for strong, fades, beyond in (
            (behind, BEHIND_FADES, inner - out),
            (ahead, AHEAD_FADES, out - outer),
        ):
            if strong:
                light = along(fades, beyond) * (strong * (beyond > 0))
                share = np.maximum(share, light.astype(np.float32))
        _tint(layer, scale, part, WHITE, share * _find_shape(scale)[part])


def _write_words(layer: np.ndarray, scale: float, words: str, since: float) -> None:
    """Write the wind on a layer of the strip."""
    solid, apart = at(WIND_COMES, since), at(WIND_SPREADS, since) - 1
    if solid <= 0:
        return
    if not apart:
        place = CBS_MIDDLE, WORDS_FOOT
        _stamp(layer, scale, write(scale, words, WIND_LETTERS, place, WHITE), 0, solid)
        return
    for letter, x in _place_letters(words):
        # Each letter moves away from the middle.
        place = CBS_MIDDLE + x, WORDS_FOOT
        text = write(scale, letter, WIND_LETTERS, place, WHITE)
        _stamp(layer, scale, text, x * apart, solid)


@lru_cache(maxsize=8)
def _place_letters(words: str) -> tuple[tuple[str, float], ...]:
    """Return each letter, and how far its middle is from that of all of them."""
    whole = text_width(words, WIND_LETTERS)
    return tuple(
        (
            letter,
            text_width(words[:number], WIND_LETTERS)
            + (text_width(letter, WIND_LETTERS) - whole) / 2,
        )
        for number, letter in enumerate(words)
        if letter != " "
    )


KICK = Kick(
    paint,
    rise=53.5,
    reach=0,
    tab=BLINKS[-1][0],
    tab_goes=TAB_GOES,
    wind=WHITE_UNTIL,
    wind_goes=STRIP_GOES,
    wind_first=4.0,
)
