"""ESPN's new score.

The old points fade out. A smaller "+3" is there at once, white with a glow around it,
and grows to the size of the points while the glow goes out. It fades away, and the new
points fade in quickly at first and then slowly, while they grow a little. The triangle
above the points and the time-outs below them stay. It is the same for every score.
"""

from math import floor

import cv2
import numpy as np

from athc.scorebug.bars import Part
from athc.scorebug.changes import Table, at
from athc.scorebug.new_score.parts import ScoreChange, Stage
from athc.scorebug.penalty.parts import Patch, fill
from athc.scorebug.teams import Color

WHITE: Color = (255, 255, 255)


def _by_picture(*values: float, first: float = 0) -> Table:
    """Return a table with a value for each picture of a broadcast, of 30 a second."""
    return tuple(((first + number) / 30, value) for number, value in enumerate(values))


# How solid everything is, and how large, of the size that the points have. A field goal
# and two extra points were measured, which differ by less than a picture.
OLD_GOES = _by_picture(1, 0.98, 0.935, 0.885, 0.81, 0.72, 0.615, 0.48, 0.29, 0)
GAIN_GROWS = _by_picture(
    *(0.636, 0.683, 0.733, 0.772, 0.81, 0.843, 0.875, 0.903, 0.926, 0.946, 0.966),
    *(0.976, 0.986, 0.993, 1),
    first=9,
)
GAIN_GOES = _by_picture(1, 0.985, 0.94, 0.84, 0.645, 0.4, 0, first=18)
GLOW_GOES = _by_picture(
    *(1, 0.985, 0.94, 0.91, 0.855, 0.745, 0.66, 0.545, 0.43, 0.26, 0.115, 0.02, 0),
    first=9,
)
NEW_GROWS = _by_picture(
    *(0.905, 0.913, 0.919, 0.926, 0.934, 0.941, 0.948, 0.956, 0.963, 0.968, 0.973),
    *(0.977, 0.981, 0.984, 0.987, 0.99, 0.993, 0.995, 0.996, 0.997, 0.998, 0.999, 1),
    first=24,
)
NEW_COMES = _by_picture(
    *(0.09, 0.228, 0.322, 0.409, 0.469, 0.521, 0.575, 0.619, 0.66, 0.698, 0.733),
    *(0.769, 0.803, 0.833, 0.866, 0.89, 0.912, 0.933, 0.947, 0.961, 0.97, 0.976),
    *(0.983, 0.992, 0.998, 1),
    first=24,
)
# One takes the place of the other at once: halfway between two pictures, so that it
# never depends on how a time was rounded.
GAIN_POPS = 8.5 / 30
NEW_STARTS = 23.5 / 30
LASTS = NEW_COMES[-1][0]

# What is painted over, from the middle of the points: it ends before the box with the
# clocks on one side, the triangle above and the time-outs below.
LEFT, RIGHT, TOP, FOOT = -62, 52, 16, 82
# ESPN's plus is wider and much thinner than that of the digits' font: how wide and high
# it is, and its two strokes. It is as far above the foot as half a digit is high.
PLUS = 35.5
ACROSS, DOWN = 6.9, 7.8
# The room between it and the digit, and how far left of the middle of the points that
# of both together is. This is the same for both teams.
GAP = 4.3
FURTHER_LEFT = 7
# How far the glow reaches, how solid it can get, and how soon it is that solid where
# there is much of the letters around.
REACH = 5.6
GLOWS = 0.48
DENSE = 4

# The rows and columns of a rectangle of the bar.
type Box = tuple[slice, slice]


def paint(picture: np.ndarray, stage: Stage) -> np.ndarray:
    """Return the bar with the score on its way to the new one."""
    painted = picture.copy()
    if stage.seconds >= LASTS:
        return painted
    box = _find_box(stage, picture.shape)
    ground = stage.without(Part.POINTS)[box].astype(np.float32)
    if stage.seconds < GAIN_POPS:
        shown = _write(ground, stage, box, stage.old, at(OLD_GOES, stage.seconds), 1)
    elif stage.seconds < NEW_STARTS:
        shown = _write_gain(ground, stage, box)
    else:
        solid, size = (at(table, stage.seconds) for table in (NEW_COMES, NEW_GROWS))
        shown = _write(ground, stage, box, stage.new, solid, size)
    painted[box] = cv2.convertScaleAbs(shown).reshape(painted[box].shape)
    return painted


def _find_box(stage: Stage, shape: tuple[int, ...]) -> Box:
    """Return the place of the points, which has at least one pixel."""
    middle = stage.side.score.middle[0]
    edges = (TOP, FOOT, shape[0]), (middle + LEFT, middle + RIGHT, shape[1])
    starts = [min(round(edge[0] * stage.scale), edge[2] - 1) for edge in edges]
    ends = [min(round(edge[1] * stage.scale), edge[2]) for edge in edges]
    rows, columns = (
        slice(start, max(end, start + 1))
        for start, end in zip(starts, ends, strict=True)
    )
    return rows, columns


def _write(
    ground: np.ndarray, stage: Stage, box: Box, points: int, solid: float, size: float
) -> np.ndarray:
    """Return the place of the points with these in it."""
    text = stage.text(str(points))
    shape = text[box][..., 3].astype(np.float32) * np.float32(solid / 255)
    if size != 1:
        shape = _placed(shape, size, _middle(stage, box), (0, 0))
    return _lay(ground, text[0, 0, :3], shape)


def _write_gain(ground: np.ndarray, stage: Stage, box: Box) -> np.ndarray:
    """Return the place of the points with how many were scored, and its glow."""
    solid = at(GAIN_GOES, stage.seconds)
    size, glow = at(GAIN_GROWS, stage.seconds), at(GLOW_GOES, stage.seconds)
    digit = stage.text(str(stage.gained))
    letters = digit[box][..., 3].astype(np.float32) / 255
    left, right = _find_ink(letters, box, stage)
    # The plus and the digit go where the middle of both is where it has to be.
    start = -FURTHER_LEFT - (PLUS + GAP + right - left) / 2
    move = (start + PLUS + GAP - left) * stage.scale, 0
    middle = _middle(stage, box)
    letters = _placed(letters, size, middle, move)
    plus = _draw_plus(stage)
    corner = plus.left - box[1].start, plus.top - box[0].start
    move = corner[0] + start * stage.scale, corner[1]
    shape = plus.pixels[..., 3] / 255
    letters = np.maximum(letters, _placed(shape, size, middle, move, letters.shape))
    shown = _lay(ground, digit[0, 0, :3], letters * np.float32(solid))
    if glow > 0:
        light = 1 - np.exp(-DENSE * _blur(letters, REACH * stage.scale))
        shown = _lay(shown, np.array(WHITE), light * np.float32(GLOWS * glow))
    return shown


def _middle(stage: Stage, box: Box) -> tuple[float, float]:
    """Return the middle of the points, from the corner of their rectangle."""
    across, down = stage.side.score.middle
    return across * stage.scale - box[1].start, down * stage.scale - box[0].start


def _find_ink(shape: np.ndarray, box: Box, stage: Stage) -> tuple[float, float]:
    """Return where a text starts and ends, from the middle of the points."""
    written = np.flatnonzero(shape.max(axis=0) > 0.5)
    if not len(written):
        return 0, 0
    middle = _middle(stage, box)[0]
    left, right = int(written[0]), int(written[-1]) + 1
    return (left - middle) / stage.scale, (right - middle) / stage.scale


def _draw_plus(stage: Stage) -> Patch:
    """Return the plus in its full size, which starts at the middle of the points."""
    middle, down = stage.side.score.middle
    half, across, wide = PLUS / 2, ACROSS / 2, DOWN / 2
    # Around its middle, from the upper end of it.
    corners = (
        *((-wide, -half), (wide, -half), (wide, -across), (half, -across)),
        *((half, across), (wide, across), (wide, half), (-wide, half)),
        *((-wide, across), (-half, across), (-half, -across), (-wide, -across)),
    )
    places = tuple((middle + half + x, down + y) for x, y in corners)
    return fill(stage.scale, places, WHITE)


def _placed(
    shape: np.ndarray,
    size: float,
    middle: tuple[float, float],
    move: tuple[float, float],
    room: tuple[int, ...] | None = None,
) -> np.ndarray:
    """Return a shape moved by so many pixels, and then in another size around a
    place."""
    # The places of pixels are those of their middles.
    across, down = (
        size * by + (place - 0.5) * (1 - size)
        for by, place in zip(move, middle, strict=True)
    )
    way = np.array([[size, 0, across], [0, size, down]], np.float32)
    rows, columns = room or shape.shape
    return cv2.warpAffine(shape, way, (columns, rows), flags=cv2.INTER_LINEAR)


def _blur(shape: np.ndarray, reach: float) -> np.ndarray:
    """Return how much of a shape is around each pixel.

    It is found on a smaller picture if the bar is large, which takes less time.
    """
    less = max(floor(reach / REACH), 1)
    rows, columns = shape.shape
    if less > 1:
        small = max(columns // less, 1), max(rows // less, 1)
        shape = cv2.resize(shape, small, interpolation=cv2.INTER_AREA)
    shape = cv2.GaussianBlur(
        shape, (0, 0), max(reach / less, 0.1), borderType=cv2.BORDER_CONSTANT
    )
    return cv2.resize(shape, (columns, rows)) if less > 1 else shape


def _lay(ground: np.ndarray, color: np.ndarray, shape: np.ndarray) -> np.ndarray:
    """Return a part of the bar with a shape of one color on it."""
    full = np.append(color, 255).astype(np.float32)
    return ground + (full - ground) * shape[..., None]


NEW_SCORE = ScoreChange(paint, lambda points: LASTS)
