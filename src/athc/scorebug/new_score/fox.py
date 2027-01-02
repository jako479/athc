"""FOX's new score.

The old points fade out, and a white "+3" grows from a dot in their place to more than
their size. It glows in the team's color, and fades while it still grows. The old points
come back behind it as a pale ghost, which gets larger and more blurred until it is
gone. Meanwhile the new points fade in and grow to their size.

It was measured on two field goals, a touchdown, an extra point and a two-point play,
which are all alike but for the number.
"""

from functools import lru_cache
from math import ceil, floor

import cv2
import numpy as np

from athc.scorebug.bars import TEXT_EDGE_OPACITY, Part, bar_rows, paint_sides
from athc.scorebug.changes import Table, at
from athc.scorebug.new_score.parts import ScoreChange, Stage
from athc.scorebug.penalty.parts import Letters, fill, write
from athc.scorebug.teams import Color


def _by_picture(*places: tuple[float, float]) -> Table:
    """Return a table by seconds from one by pictures of a broadcast, of 30 a second."""
    return tuple((picture / 30, place) for picture, place in places)


LASTS = 1.15
# How solid the old points are, and the new ones.
OLD_SHOWS = _by_picture((0, 1), (1, 0.78), (2, 0.3), (2.8, 0.08), (3.6, 0))
NEW_SHOWS = _by_picture(
    *((21.4, 0), (22.6, 0.08), (23.6, 0.14), (24.6, 0.21), (25.6, 0.3), (26.6, 0.38)),
    *((27.6, 0.48), (28.6, 0.6), (29.6, 0.72), (30.6, 0.83), (31.6, 0.9), (32.6, 0.95)),
    *((33.6, 0.98), (34.5, 1)),
)
# The thin edge of half faded points is more solid than their inside: what is left to
# see through it is to this power of that.
RIM_POWER = 2
RIM = 2
# How large the new points are, of their size.
NEW_SIZES = _by_picture(
    *((21.8, 0.42), (22.8, 0.48), (23.8, 0.55), (24.8, 0.618), (25.8, 0.682)),
    *((26.8, 0.741), (27.8, 0.8), (28.8, 0.857), (29.8, 0.904), (30.8, 0.943)),
    *((31.8, 0.977), (32.8, 0.997), (33.5, 1)),
)
# They grow around a place this far from their middle: to the left of it, and above it.
NEW_GROWS_AT = (-8, -2.5)

# The "+3": how large it is, of the size of the points, and how solid. It grows evenly.
GAINED_SIZES = _by_picture((0.6, 0), (21, 1.22))
GAINED_SHOWS = _by_picture(
    *((1.9, 0), (2.9, 0.28), (3.9, 0.55), (4.9, 0.83), (5.9, 0.97), (6.5, 1)),
    *((16.4, 1), (17, 0.91), (18, 0.69), (19, 0.46), (20, 0.22), (20.9, 0)),
)
GAINED_INK: Color = (252, 250, 249)
GAINED_SOLID = 0.95
# Its middle beside that of the points, and how much higher it gets until it is as
# large as they are.
GAINED_MIDDLE = (-1, 2.8)
GAINED_RISES = 0.9
# It is drawn once, as large as it gets, in the letters of the points.
LARGEST = 1.22
DIGIT = Letters(70, 900, 102, size=50)
# FOX's plus is thinner and longer than the font's: its width and height, and how thick
# its upright and its level line are, all of the height of a digit.
PLUS = (0.71, 0.74)
PLUS_LINES = (0.232, 0.205)
# The room between it and each digit.
GAPS = {1: 0.166, 2: 0.082, 3: 0.103, 6: 0.13}
GAP = 0.11

# The glow is the "+3" itself, blurred this far, and this many times as strong.
GLOW_BLUR = 18
GLOW_SHOWS = _by_picture(
    *((2, 0), (3.5, 1), (5.6, 1.1), (7.6, 1), (10.6, 1.1), (14.6, 1.25)),
    *((16, 1.25), (17, 1.1), (18, 0.9), (19, 0.6), (20, 0.3), (21, 0)),
)
GLOW_MOST = 0.85

# The ghost of the old points: how large, how blurred and how solid it is. At first
# hardly more than the edge of it is there.
GHOST_SIZES = _by_picture(
    *((0, 1), (14.6, 1.02), (15.8, 1.12), (16.8, 1.3), (17.8, 1.48), (18.8, 1.63)),
    *((20.8, 1.85), (21.8, 1.96), (22.8, 2.08), (24.6, 2.22), (29, 2.4)),
)
GHOST_BLUR = _by_picture((14, 0.7), (17, 2.5), (20.8, 4.5), (22.8, 7), (25, 10))
GHOST_SHOWS = _by_picture(
    *((6, 0), (8, 0.02), (14.6, 0.03), (16.6, 0.08), (18.6, 0.14), (20.6, 0.15)),
    *((22.6, 0.11), (24.6, 0.06), (26.6, 0.03), (29, 0)),
)
GHOST_RIM = _by_picture((6, 0), (8, 0.07), (14.6, 0.08), (17.6, 0))

# The place that is painted over, from the middle of the points: toward the logo, toward
# the clock, and the rows of the bar. Glow and ghost fade out at its edges.
OUTWARD, INWARD = 112, 86
TOP, FOOT = 44, 176
FADES_OUTWARD, FADES_INWARD, FADES_DOWN = 30, 4, 12
# A bar with fewer pixels than this for each of its plate has more of it painted over:
# so many pixels to each side.
TINY = 0.2
TINY_ROOM = 10


def paint(picture: np.ndarray, stage: Stage) -> np.ndarray:
    """Return the bar with the score on its way to the new one."""
    scale, seconds = stage.scale, stage.seconds
    rows, columns = _find_place(stage)
    middle = (
        stage.side.score.middle[0] * scale - columns.start,
        stage.side.score.middle[1] * scale - rows.start,
    )
    bare = _strong(stage.without(Part.POINTS)[rows, columns])
    size = bare.shape[1], bare.shape[0]
    gained = _draw_gained(scale, stage.gained)
    # Drawn with the first picture already, so that no later one takes longer.
    new = stage.text(str(stage.new))[rows, columns]

    def grow(layer: np.ndarray) -> np.ndarray:
        """Return the "+3", or its shape, as large and where it is now."""
        share = at(GAINED_SIZES, seconds)
        right, down = GAINED_MIDDLE
        down -= GAINED_RISES * share
        place = middle[0] + right * scale, middle[1] + down * scale
        centre = layer.shape[1] / 2, layer.shape[0] / 2
        return _resized(layer, share / LARGEST, centre, place, size)

    old = _strong(stage.text(str(stage.old))[rows, columns])
    # Behind the bar, which hides them where it is solid, such as under the logo.
    behind = np.zeros_like(bare)
    shows = at(GHOST_SHOWS, seconds), at(GHOST_RIM, seconds)
    if max(shows):
        inside = _inside(old)
        shape = shows[0] * inside + shows[1] * _rim(inside, scale)
        shape = _resized(shape, at(GHOST_SIZES, seconds), middle, middle, size)
        shape = _blurred(shape, at(GHOST_BLUR, seconds) * scale)
        behind = _over(_tinted(shape, stage.bar.white), behind)
    strength = at(GLOW_SHOWS, seconds)
    if strength:
        glow = _blurred(grow(gained[..., 3] / 255), GLOW_BLUR * scale)
        color = paint_sides(stage.bar, stage.after, stage.art)[not stage.is_away].color
        glow = np.minimum(glow * strength, GLOW_MOST)
        behind = _over(_tinted(glow, color), behind)
    behind *= _fade_edges(size, scale, stage.is_away)[..., None]
    shown = _over(bare, behind)

    if share := at(OLD_SHOWS, seconds):
        shown = _over(_faded(old, share, scale), shown)
    if share := at(GAINED_SHOWS, seconds):
        shown = _over(grow(gained) * (share * GAINED_SOLID), shown)
    if share := at(NEW_SHOWS, seconds):
        new = _faded(_strong(new), share, scale)
        large = at(NEW_SIZES, seconds)
        if large < 1:
            to = [
                place + away * (1 - large) * scale
                for place, away in zip(middle, NEW_GROWS_AT, strict=True)
            ]
            new = _resized(new, large, middle, (to[0], to[1]), size)
        shown = _over(new, shown)
    painted = picture.copy()
    painted[rows, columns] = _plain(shown)
    return painted


def _find_place(stage: Stage) -> tuple[slice, slice]:
    """Return the rows and the columns of the bar that are painted over."""
    middle, scale = stage.side.score.middle[0], stage.scale
    before, after = (OUTWARD, INWARD) if stage.is_away else (INWARD, OUTWARD)
    top, foot = ceil(TOP * scale), floor(FOOT * scale)
    if scale < TINY:
        # The letters stop getting smaller there.
        top, foot = 0, bar_rows(stage.bar, stage.width)
        before, after = (max(room, TINY_ROOM / scale) for room in (before, after))
    left = max(ceil((middle - before) * scale), 0)
    right = min(floor((middle + after) * scale), stage.width)
    return slice(top, foot), slice(left, right)


@lru_cache(maxsize=4)
def _draw_gained(scale: float, points: int) -> np.ndarray:
    """Return the "+3" as large as it gets, in the middle of its picture."""
    large = scale * LARGEST
    high = DIGIT.height
    digit = write(large, str(points), DIGIT, (0, high / 2), GAINED_INK)
    found = np.flatnonzero((digit.pixels[..., 3] > 127).any(axis=0))
    first, last = (found[0], found[-1] + 1) if len(found) else (0, 1)
    wide, gap = PLUS[0] * high, GAPS.get(points, GAP) * high
    # From the middle of the whole text to where its plus starts.
    left = -(wide + gap + (last - first) / large) / 2
    upright, level = (line * high / 2 for line in PLUS_LINES)
    plus = left + wide / 2
    tall = PLUS[1] * high / 2
    size = 2 * ceil((high * 1.15) * large) + 2, 2 * ceil((high * 0.65) * large) + 2
    solid = np.zeros((size[1], size[0]), np.float32)
    for shape, shift in (
        (digit, round((left + wide + gap) * large) - digit.left - first),
        (
            fill(large, ((plus - upright, -tall), (plus + upright, tall)), GAINED_INK),
            0,
        ),
        (fill(large, ((left, -level), (left + wide, level)), GAINED_INK), 0),
    ):
        part = shape.pixels[..., 3]
        x, y = shape.left + shift + size[0] // 2, shape.top + size[1] // 2
        x0, y0 = max(x, 0), max(y, 0)
        part = part[y0 - y : size[1] - y, x0 - x : size[0] - x]
        under = solid[y0 : y0 + part.shape[0], x0 : x0 + part.shape[1]]
        np.maximum(under, part, out=under)
    # The soft dark edge that all texts of this bar have.
    wide_shape = cv2.dilate(solid, np.ones((3, 3), np.uint8))
    edge = cv2.GaussianBlur(wide_shape, (0, 0), max(scale, 0.7))
    dark = _tinted(edge * (TEXT_EDGE_OPACITY / 255 / 255), (0, 0, 0))
    return _over(_tinted(solid / 255, GAINED_INK), dark)


def _inside(layer: np.ndarray) -> np.ndarray:
    """Return the letters of a text without the soft dark edge around them."""
    return np.clip(
        (layer[..., 3] - TEXT_EDGE_OPACITY) / (255 - TEXT_EDGE_OPACITY), 0, 1
    )


def _rim(inside: np.ndarray, scale: float) -> np.ndarray:
    """Return the thin edge within letters."""
    reach = 2 * max(round(RIM * scale), 1) + 1
    tip = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (reach, reach))
    return inside - cv2.erode(inside, tip)


def _faded(layer: np.ndarray, share: float, scale: float) -> np.ndarray:
    """Return a text that is only so solid, and a little more at its edge."""
    if share == 1:
        return layer
    more = 1 - (1 - share) ** RIM_POWER - share
    return layer * (share + more * _rim(_inside(layer), scale))[..., None]


def _fade_edges(size: tuple[int, int], scale: float, is_away: bool) -> np.ndarray:
    """Return how much of what is behind the bar shows at each place."""
    wide, high = size
    across, down = (np.arange(length, dtype=np.float32) + 0.5 for length in size)
    outer, inner = across, wide - across
    if not is_away:
        outer, inner = inner, outer
    return np.minimum(
        np.minimum(outer / (FADES_OUTWARD * scale), inner / (FADES_INWARD * scale)),
        (np.minimum(down, high - down) / (FADES_DOWN * scale))[:, None],
    ).clip(0, 1)


def _resized(
    layer: np.ndarray,
    share: float,
    middle: tuple[float, float],
    place: tuple[float, float],
    size: tuple[int, int],
) -> np.ndarray:
    """Return a layer this many times as large, with its middle at this place."""
    share = max(share, 0.01)
    if share < 0.6:
        # Or some of its pixels would be skipped.
        layer = cv2.GaussianBlur(layer, (0, 0), 0.42 / share)
    # Pixels are counted by their middles here.
    right, down = (
        to - 0.5 - share * (own - 0.5) for to, own in zip(place, middle, strict=True)
    )
    way = np.array([[share, 0, right], [0, share, down]], np.float32)
    return cv2.warpAffine(layer, way, size, flags=cv2.INTER_LINEAR)


def _blurred(shape: np.ndarray, reach: float) -> np.ndarray:
    """Return a shape blurred this far, which is done on a small one if it is far."""
    if reach < 0.3:
        return shape
    high, wide = shape.shape
    fewer = max(int(reach / 3), 1)
    small = max(ceil(wide / fewer), 1), max(ceil(high / fewer), 1)
    if fewer > 1:
        shape = cv2.resize(shape, small, interpolation=cv2.INTER_AREA)
    # Nothing is beyond the edges.
    shape = cv2.GaussianBlur(
        shape, (0, 0), reach * small[0] / wide, borderType=cv2.BORDER_CONSTANT
    )
    if fewer > 1:
        shape = cv2.resize(shape, (wide, high), interpolation=cv2.INTER_LINEAR)
    return shape


def _tinted(shape: np.ndarray, color: Color) -> np.ndarray:
    """Return a shape, which is up to 1, as a layer in a color."""
    return cv2.merge([shape * light for light in (*color, 255)])


def _strong(layer: np.ndarray) -> np.ndarray:
    """Return a layer with each color only as strong as it is solid."""
    strong = layer.astype(np.float32)
    share = strong[..., 3] / 255
    return cv2.multiply(strong, cv2.merge([share, share, share, np.ones_like(share)]))


def _plain(strong: np.ndarray) -> np.ndarray:
    """Return such a layer as the pixels of a bar."""
    more = 255 / np.maximum(strong[..., 3], 1e-3)
    more = cv2.merge([more, more, more, np.ones_like(more)])
    return cv2.convertScaleAbs(cv2.multiply(strong, more))


def _over(front: np.ndarray, back: np.ndarray) -> np.ndarray:
    """Return two such layers in one, as the bar's own texts are laid on it.

    The bar is see-through, and stays so under what is not solid.
    """
    left = 1 - front[..., 3] / 255
    return cv2.add(front, cv2.multiply(back, cv2.merge([left] * 4)))


NEW_SCORE = ScoreChange(paint, lambda points: LASTS)
