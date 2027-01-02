"""NBC's new score: the old one blinks, then rolls up to the new one.

It rolls through every number between them, slowly at first, then fast, and a little too
far at the end. NBC writes no word and no "+3".

Measured picture by picture on two games of the 2026 season: a try, a touchdown and
field goals of both teams. Times are in pictures, 30 a second.
"""

from math import ceil, floor

import cv2
import numpy as np

from athc.scorebug.bars import Part
from athc.scorebug.changes import Table, along, at, lay, moved
from athc.scorebug.new_score.parts import ScoreChange, Stage

PICTURES = 30
# How solid the old score is in each of the first pictures. After them it is all there.
BLINK = (1, 0, 0.97, 0.07, 0.91, 0.2)
# How far apart two numbers are on the roll.
APART = 70
# This far from its place nothing of a number is seen.
HIDDEN = 56
# How far the roll has come, by how many points were scored: pictures and rows.
ROLLS: dict[int, Table] = {
    1: (
        *((9, 0), (10, 1), (11, 2), (12, 4), (13, 6), (14, 8), (15, 12), (16, 17)),
        *((17, 25.7), (18, 40), (19, 61), (20, 73), (21, 78), (24, 78), (25, 75)),
        *((26, 74), (27, 73), (28, 72), (29, 71), (30, 71), (31, 70)),
    ),
    3: (
        *((9, 0), (10, 2), (11, 4), (12, 8), (13, 13), (14, 20), (15, 29)),
        *((16, 41.2), (17, 59), (18, 89), (19, 142), (20, 192), (21, 213), (22, 217)),
        *((23, 217), (24, 216), (25, 215.7), (26, 214.7), (27, 213.7), (28, 212.2)),
        *((29, 211.2), (30, 210.7), (31, 210)),
    ),
    6: (
        *((9, 0), (10, 0.9), (11, 2.4), (12, 5.8), (13, 8.5), (14, 13.5), (15, 18.5)),
        *((16, 26.1), (17, 34.1), (18, 44.7), (19, 54.3), (20, 67.9), (21, 88)),
        *((22, 115), (23, 153), (24, 200), (25, 261), (26, 341), (27, 391), (28, 416)),
        *((29, 426), (30, 427), (32, 427), (33, 426), (34, 425), (36, 424), (37, 423)),
        *((38, 422), (39, 421.7), (40, 421), (41, 420)),
    ),
}
# How much of the numbers is seen on each row: they go under the line at the top of the
# bar and the one above the time-outs, which shine through.
SEEN: Table = (
    *((33.4, 0), (33.6, 0.6), (36, 0.68), (38.2, 1)),
    *((93.5, 1), (94.5, 0.7), (95.5, 0.1), (95.6, 0)),
)
# The part of the bar that they are in, from the middle of the points to each side. The
# circle begins right beside it.
ACROSS = 48
# From how far around it the ground behind a digit is taken.
BLUR = 12


def _find_roll(points: int) -> tuple[Table, float]:
    """Return the roll that was measured for about as many points, and how many times
    as far this one goes."""
    like = next((known for known in ROLLS if known >= points), max(ROLLS))
    return ROLLS[like], points / like


def lasts(points: int) -> float:
    """Return how many seconds it takes until the new score stands still."""
    return _find_roll(points)[0][-1][0] / PICTURES


def paint(picture: np.ndarray, stage: Stage) -> np.ndarray:
    """Return the bar with the score on its way to the new one."""
    time, scale = stage.seconds * PICTURES, stage.scale
    roll, share = _find_roll(stage.gained)
    rolled = at(roll, time) * share
    # The pictures of the blink do not go over into each other.
    nearest = round(time)
    solid = BLINK[nearest] if nearest < len(BLINK) else 1
    if time < roll[0][0]:
        # Each text takes a while to draw: one in each step, before they are needed.
        stage.text(str(min(stage.old + nearest, stage.new)))

    middle = stage.side.score.middle[0]
    top, foot = floor(SEEN[0][0] * scale), ceil(SEEN[-1][0] * scale)
    rows = slice(top, foot)
    columns = slice(
        max(floor((middle - ACROSS) * scale), 0), ceil((middle + ACROSS) * scale)
    )
    shown = _find_ground(picture, stage, (rows, columns))
    seen = along(SEEN, (np.arange(top, foot) + 0.5) / scale).astype(np.float32)
    solid = np.broadcast_to(seen[:, None] * solid, shown.shape[:2])
    for number in range(stage.old, stage.new + 1):
        down = (number - stage.old) * APART - rolled
        if abs(down) < HIDDEN:
            text = stage.text(str(number))[:, columns]
            shown = lay(shown, moved(text, 0, down * scale)[rows], solid)
    painted = picture.copy()
    painted[rows, columns] = np.rint(shown).astype(np.uint8)
    return painted


def _find_ground(
    picture: np.ndarray, stage: Stage, place: tuple[slice, slice]
) -> np.ndarray:
    """Return what is behind the points now.

    The bar without them has the ground of the end. While a new down comes in, that of
    the team with the ball still has to change: so it is taken from beside the digits.
    """
    bare = stage.without(Part.POINTS)[place]
    texts = (stage.text(str(points))[place] for points in (stage.old, stage.new))
    beside = np.logical_and(*(text[..., 3] == 0 for text in texts))[..., None]
    differs = (picture[place].astype(np.float32) - bare) * beside
    if not differs.any():
        return bare
    # Behind a digit it is as in the same row around it.
    reach = 2 * ceil(ACROSS * stage.scale) + 1
    size, far = (reach, 1), BLUR * stage.scale
    spread = cv2.GaussianBlur(differs, size, far, sigmaY=1)
    share = cv2.GaussianBlur(beside.astype(np.float32), size, far, sigmaY=1)
    around = spread / np.maximum(share, 1e-3)[..., None]
    return (bare + np.where(beside, differs, around)).clip(0, 255)


NEW_SCORE = ScoreChange(paint, lasts)
