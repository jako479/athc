"""A new score on Netflix: everything rolls downward, like the drum of a counter.

The old score rolls out at the foot while "+6" comes in from the top; that goes on
slowly and rolls out as well, and the new score comes. Before the "+3" of a field goal
the team's logo and record fade, and FIELD GOAL has all of their place.

All was measured on a broadcast of 2026, picture by picture: on two field goals, on
touchdowns of both teams, on an extra point and on a two-point play. Only field goals
have words. No safety was found: it is like the two-point play here.
"""

from dataclasses import replace
from functools import lru_cache
from math import ceil, floor

import cv2
import numpy as np

from athc.scorebug.bars import Part, Words
from athc.scorebug.changes import Table, along, at
from athc.scorebug.new_score.parts import POINTS, ScoreChange, Stage

# The times of the tables here are in pictures, of which there are so many in a second.
PICTURES = 30
MIDDLE = 886 / 2

# How far down each text is, in pixels of the plate: the old score and the new one from
# where they stand, and the points between them from `GAIN_Y`.
OLD_ROLLS: Table = ((0, 0), (10, 16.5), (16, 44.3), (19, 55), (21, 62))
GAIN_ROLLS: Table = (
    (11, -53.5),
    (16, -27.8),
    (21.05, -8.3),
    (40.8, 4.2),
    (45.85, 14.8),
    (49, 42.8),
    (50, 50.8),
    (52, 64),
)
NEW_ROLLS: Table = (
    (45.4, -59),
    (47.95, -41),
    (50, -19.7),
    (54, -6.4),
    (56, -4.3),
    (58, -2.3),
    (60, -1.2),
    (63, 0),
)
LASTS = 63

# The same with the words, which take longer.
WORDS_OLD_ROLLS: Table = (
    (8.2, 0),
    (8.8, 1),
    (9.8, 3.5),
    (10.8, 7.5),
    (11.8, 12.6),
    (12.8, 18.5),
    (15.8, 38.3),
    (16.8, 44.8),
    (17.8, 50.5),
    (18.8, 55.5),
    (20, 61),
)
WORDS_ROLL: Table = (
    (11.8, -47),
    (13.8, -32.5),
    (14.8, -25.7),
    (15.8, -20.1),
    (16.8, -15.8),
    (18.8, -10),
    (20.8, -6.1),
    (22.8, -3.6),
    (24.8, -1.6),
    (26.8, 0),
    (34.8, 4),
    (36.8, 6),
    (38.8, 8.5),
    (39.8, 10.7),
    (40.8, 14),
    (41.8, 18.2),
    (42.8, 24.7),
    (43.8, 35),
    (44.8, 44.8),
    (45.8, 51.3),
    (46.8, 55),
    (47.8, 58),
    (50, 65),
)
WORDS_GAIN_ROLLS: Table = (
    (45, -0.9),
    (49.8, -0.4),
    (53.8, 0.3),
    (64.8, 1.5),
    (74.8, 2.1),
    (81.8, 13.1),
    (82.8, 16.4),
    (83.8, 20.1),
    (84.8, 25.1),
    (85.8, 39.3),
    (86.8, 52.8),
    (88, 64),
)
WORDS_NEW_ROLLS: Table = (
    (83.8, -65),
    (84.8, -52),
    (86.8, -25.5),
    (87.8, -19.75),
    (88.8, -14.25),
    (91.8, -7.25),
    (99.8, 0),
)
WORDS_LAST = 100
# How much there is of the logo, the record and the "+3".
LOGO_SHOWS: Table = (
    (0, 1),
    (0.8, 0.95),
    (4.8, 0.72),
    (8.8, 0.5),
    (12.8, 0.32),
    (16.8, 0.15),
    (18.8, 0.09),
    (21.8, 0.03),
    (24.8, 0),
    (33.8, 0),
    (36.8, 0.06),
    (38.8, 0.17),
    (40.8, 0.29),
    (43.8, 0.43),
    (45.8, 0.58),
    (47.8, 0.76),
    (49.8, 0.9),
    (51.8, 1),
)
RECORD_SHOWS: Table = (
    (0, 1),
    (0.8, 0.94),
    (4.8, 0.66),
    (8.8, 0.38),
    (10.8, 0.22),
    (12.8, 0.07),
    (14.3, 0),
    (44.8, 0),
    (45.8, 0.09),
    (50.8, 0.75),
    (52.8, 0.97),
    (53.8, 1),
)
GAIN_SHOWS: Table = ((44.9, 0), (49.9, 1))

# Where "+6" starts beside the clock's box, for each team, its height and its middle.
GAIN_X = (200.6, 604.6)
GAIN_HEIGHT, GAIN_Y = 38.4, 43.9
# The words: the middle for each team, the height and the middle height.
WORDS = "FIELD GOAL"
WORDS_X = (149.5, 735)
WORDS_HEIGHT, WORDS_Y = 25.3, 42.9
# Both are so many times wider for their height than the bar's own letters.
GAIN_WIDER, WORDS_WIDER = 1.11, 1.067
# The words are less solid at their two ends: by how far these are from the middle.
WORDS_ENDS = ((170, 180, 402, 417), (0.7, 1, 1, 0.74))

# Everything by how far from the middle of the bar it is, as the sides mirror each
# other. The place of the points, and that of all that is beyond the arrow.
POINTS_PLACE, WORDS_PLACE = (152, 252), (152, 436)
# Between the record and the logo.
LOGO_STARTS = 306
# Texts come from behind the upper edge, over these rows, and go behind a slanted line
# right above the timeouts. It is a little soft.
TOP = (7.3, 10.5)
FOOT: Table = (
    (168, 79.8),
    (183, 80.4),
    (218, 81.9),
    (233, 82.6),
    (266, 84.7),
    (343, 88.8),
    (400, 94),
    (420, 95.5),
)
FOOT_SOFT = 2.9
# While the logo is gone its place is lighter: by so much, and by some of its own color.
LIGHT, OWN_LIGHT = 24, 0.3
LIT: Table = (
    (245, 0),
    (260, 0.07),
    (277, 0.35),
    (297, 0.5),
    (317, 0.73),
    (337, 0.95),
    (357, 1),
    (377, 1),
    (397, 0.77),
    (417, 0.6),
)

# By how much that is for each shade. As light falls on it, what is white stays so.
SHADES = np.arange(256, dtype=np.float32)
LIGHTER = (LIGHT + OWN_LIGHT * SHADES) * (1 - SHADES / 255)

WITHOUT_ALL = POINTS | {Part.EMBLEM, Part.RECORD}


def paint(picture: np.ndarray, stage: Stage) -> np.ndarray:
    """Return the bar with the score on its way to the new one."""
    with_words = _has_words(stage.gained)
    now = stage.seconds * PICTURES
    place = _find_place(stage, WORDS_PLACE if with_words else POINTS_PLACE)
    cover = _find_cover(stage.scale, place[0].stop, place[1].start, place[1].stop)
    if with_words:
        box = _fade_side(stage, place, now)
    else:
        box = stage.without(Part.POINTS)[place].astype(np.float32)
    old, gain, new = (
        (WORDS_OLD_ROLLS, WORDS_GAIN_ROLLS, WORDS_NEW_ROLLS)
        if with_words
        else (OLD_ROLLS, GAIN_ROLLS, NEW_ROLLS)
    )
    if now < old[-1][0]:
        _roll(box, stage.text(str(stage.old)), place, cover, at(old, now) * stage.scale)
    if with_words and WORDS_ROLL[0][0] < now < WORDS_ROLL[-1][0]:
        words = Words((WORDS_X[not stage.is_away], WORDS_Y), WORDS_HEIGHT * WORDS_WIDER)
        shown = cover * _find_ends(stage.scale, place[1].start, place[1].stop)
        _squeeze(box, stage, WORDS, words, WORDS_WIDER, place, shown, WORDS_ROLL)
    if gain[0][0] < now < gain[-1][0]:
        words = replace(
            stage.side.score,
            middle=(GAIN_X[not stage.is_away], GAIN_Y),
            height=GAIN_HEIGHT * GAIN_WIDER,
            before=0,
            room=1000,
        )
        shown = cover * np.float32(at(GAIN_SHOWS, now)) if with_words else cover
        _squeeze(box, stage, f"+{stage.gained}", words, GAIN_WIDER, place, shown, gain)
    if now > new[0][0]:
        _roll(box, stage.text(str(stage.new)), place, cover, at(new, now) * stage.scale)
    painted = picture.copy()
    # This rounds as well, and is much faster than numpy.
    painted[place] = cv2.convertScaleAbs(box)
    return painted


def find_length(points: int) -> float:
    """Return how many seconds the change takes for so many points."""
    return (WORDS_LAST if _has_words(points) else LASTS) / PICTURES


def _has_words(points: int) -> bool:
    """Tell whether it was a field goal, the only score with words."""
    return points == 3


def _find_place(stage: Stage, across: tuple[float, float]) -> tuple[slice, slice]:
    """Return the rows and columns of a part of the side that scored."""
    rows, width = stage.without(Part.POINTS).shape[:2]
    near, far = across
    ends = (-far, -near) if stage.is_away else (near, far)
    left, right = ((MIDDLE + each) * stage.scale for each in ends)
    first = min(max(floor(left), 0), width - 1)
    return slice(0, rows), slice(first, max(min(ceil(right), width), first + 1))


def _find_beside(scale: float, left: int, right: int) -> np.ndarray:
    """Return how far from the middle of the bar these columns are, on its plate."""
    return np.abs((np.arange(left, right) + 0.5) / scale - MIDDLE)


@lru_cache(maxsize=4)
def _find_cover(scale: float, rows: int, left: int, right: int) -> np.ndarray:
    """Return how much of a text shows at each pixel: nothing beyond the edges."""
    row = ((np.arange(rows) + 0.5) / scale)[:, None]
    foot = along(FOOT, _find_beside(scale, left, right))[None]
    above = ((foot - row) / FOOT_SOFT + 0.5).clip(0, 1)
    below = ((row - TOP[0]) / (TOP[1] - TOP[0])).clip(0, 1)
    return (above * below).astype(np.float32)


@lru_cache(maxsize=4)
def _find_ends(scale: float, left: int, right: int) -> np.ndarray:
    """Return how solid the words are in each column."""
    beside = _find_beside(scale, left, right)
    return np.interp(beside, *WORDS_ENDS).astype(np.float32)


@lru_cache(maxsize=4)
def _find_light(scale: float, left: int, right: int) -> np.ndarray:
    """Return how much lighter each column gets without the logo."""
    light = along(LIT, _find_beside(scale, left, right))
    return light.astype(np.float32)[:, None]


def _fade_side(stage: Stage, place: tuple[slice, slice], now: float) -> np.ndarray:
    """Return the side without its points, its logo and record as far as they show."""
    box = stage.without(Part.POINTS)[place].astype(np.float32)
    logo, record = at(LOGO_SHOWS, now), at(RECORD_SHOWS, now)
    if min(logo, record) >= 1:
        return box
    columns = place[1].start, place[1].stop
    empty = stage.without(*WITHOUT_ALL)[place]
    bare = empty.astype(np.float32)
    beside = _find_beside(stage.scale, *columns)
    shows = np.where(beside < LOGO_STARTS, record, logo).astype(np.float32)[:, None]
    # The bar itself is as solid with them as without.
    if max(logo, record) > 0:
        bare += (box - bare) * shows
    light = cv2.LUT(empty[..., :3], LIGHTER)
    bare[..., :3] += light * (_find_light(stage.scale, *columns) * np.float32(1 - logo))
    return bare


def _roll(
    box: np.ndarray,
    text: np.ndarray,
    place: tuple[slice, slice],
    shown: np.ndarray,
    down: float,
    *,
    wider: float = 1,
    around: float = 0,
) -> None:
    """Lay a text so many pixels further down on a part of the bar.

    It can get lower, around a row that stays, so that it is wider for its height.
    """
    layer = text[place]
    share = layer[..., 3]
    if down or wider != 1:
        # The places are those of the middles of the pixels.
        stays = (around - 0.5) * (1 - 1 / wider)
        way = np.array([[1, 0, 0], [0, 1 / wider, stays + down]], np.float32)
        size = share.shape[1], share.shape[0]
        # Empty pixels have the color of the text as well, so only this one moves.
        share = cv2.warpAffine(share, way, size, flags=cv2.INTER_LINEAR)
    share = share * (shown * np.float32(1 / 255))
    color = layer[0, 0, :3].astype(np.float32)
    box[..., :3] += (color - box[..., :3]) * share[..., None]
    box[..., 3] += (255 - box[..., 3]) * share


def _squeeze(
    box: np.ndarray,
    stage: Stage,
    text: str,
    words: Words,
    wider: float,
    place: tuple[slice, slice],
    shown: np.ndarray,
    rolls: Table,
) -> None:
    """Lay a text on its way down that is wider for its height than the bar's own."""
    scale = stage.scale
    down = at(rolls, stage.seconds * PICTURES) * scale
    around = words.middle[1] * scale
    layer = stage.text(text, words)
    _roll(box, layer, place, shown, down, wider=wider, around=around)


NEW_SCORE = ScoreChange(paint, find_length, (POINTS, WITHOUT_ALL))
