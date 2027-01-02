"""Read the score from the green scoreboard strip of the play-calling screen.

Each team's total counts if it is clear. The points of the quarters beside it are not
read: nothing needs them.
"""

from dataclasses import dataclass, replace
from functools import cache
from itertools import product

import cv2
import numpy as np

from athc.scorebug.picture import (
    GAME_HEIGHT,
    GAME_WIDTH,
    Image,
    Picture,
    load_image,
)
from athc.scorebug.video.digits import WINDOW_HEIGHT, WINDOW_WIDTH, draw_number, shrink

# The strip, in game coordinates.
STRIP_X, STRIP_Y, STRIP_WIDTH, STRIP_HEIGHT = 4, 216, 608, 68

# Where the "QTR: 1 2 3 4 TOTAL" row was cut from, and its two fixed words.
LABELS_X, LABELS_Y = 122, 242
QTR_WORD = slice(0, 31)
TOTAL_WORD = slice(154, 194)
LABEL_SLACK = 4
# Every limit is low, for blurry streams, but about 0.1 above the closest wrong match on
# any frame of two whole games. For these words that was 0.45.
MIN_LABEL_MATCH = 0.55
# The most the two words may drift apart, in pixels: about 1% of size error.
MAX_LABEL_SPREAD = 2.0

# Where the game draws each team's total, in game-window pixels before the recording
# shrank it.
TOTAL_X = 300
TOTAL_YS = (239, 269)

# Highest number looked for in each place.
HIGHEST = {
    "total": 99,
    "timeouts": 3,
    "minutes": 15,
    "seconds": 59,
    "field minutes": 15,
    "field seconds": 59,
    "down": 4,
    "to go": 99,
    "yard line": 50,
    "wind": 45,
    "play clock": 45,
    "board play clock": 45,
    # The same one after a time-out.
    "high play clock": 90,
}
# How each kind is drawn, if not under its own name. On a new scoreboard, part of the
# seconds can show up a frame late, which would make 11 of 41, so both looks count.
LOOKS = {
    "minutes": ("clock",),
    "seconds": ("clock", "late clock"),
    "field minutes": ("field clock",),
    "field seconds": ("field clock",),
    "play clock": ("field clock",),
    "down": ("timeouts",),
    "yard line": ("to go",),
    # As small as the points of the quarters.
    "wind": ("quarter",),
    # The score screen writes its play clock as small as the yards to go.
    "board play clock": ("to go",),
    "high play clock": ("to go",),
}

# These are drawn in dots of a single pixel, which come out as anything from sharp dots
# to solid lines, depending on how the recording was shrunk. Blurring the picture and
# the drawings alike often makes them look the same again, so both ways are tried.
TINY = (
    "timeouts",
    "down",
    "to go",
    "yard line",
    "board play clock",
    "high play clock",
)
TINY_BLUR = 0.7
# So much more than the number itself is needed for that.
BLUR_MARGIN = 4

# Small moves tried around each number's place, in pixels.
SHIFTS = (-0.8, -0.4, 0.0, 0.4, 0.8)

# How well a total must match, and how clearly it must beat every other number: 1 is a
# perfect picture of it, 0 is a coin toss. On 2979 pictures of scoreboards of four games
# every total was right. The worst one matched at 0.79, with a lead of 0.44.
MIN_MATCH = 0.60
MIN_LEAD = 0.25

# Where the team names are, with some room around them, in the game's own pixels.
NAME_X, NAME_WIDTH, NAME_HEIGHT = 2, 112, 24
NAME_YS = (206, 247)


@dataclass(frozen=True)
class Score:
    """Points of the visiting team (top row) and the home team (bottom row)."""

    away: int
    home: int


@dataclass(frozen=True)
class NumberRead:
    """The best guess for one number, its match and its lead on the next guess."""

    value: int
    match: float
    lead: float


def normalize(images: Image) -> Image:
    """Flatten the images on the last two axes to rows of zero mean and length 1."""
    rows = images.reshape(*images.shape[:-2], -1).astype(np.float32)
    rows = rows - rows.mean(axis=-1, keepdims=True)
    length = np.linalg.norm(rows, axis=-1, keepdims=True)
    return rows / np.maximum(length, 1e-6)


def _blur(image: Image) -> Image:
    return cv2.GaussianBlur(
        image.astype(np.float32), (0, 0), TINY_BLUR, borderType=cv2.BORDER_REPLICATE
    )


def _window(kind: str, x: int, y: int) -> tuple[int, int, int, int]:
    """Return the area around a number, in game coordinates."""
    height, width = draw_number(0, LOOKS.get(kind, (kind,))[0]).shape
    x_ratio, y_ratio = GAME_WIDTH / WINDOW_WIDTH, GAME_HEIGHT / WINDOW_HEIGHT
    return (
        round(x * x_ratio) - 1,
        round(y * y_ratio) - 1,
        round(width * x_ratio) + 2,
        round(height * y_ratio) + 2,
    )


@cache
def _numbers(kind: str, x: int, y: int, *, blurred: bool = False) -> Image:
    """Return every number as it looks in this place: number, shift, pixels.

    A kind with two looks has every number twice.
    """
    looks = LOOKS.get(kind, (kind,))
    drawings = [
        draw_number(n, look) for look in looks for n in range(HIGHEST[kind] + 1)
    ]
    width = max(drawing.shape[1] for drawing in drawings)
    padded = np.array([np.pad(d, ((0, 0), (0, width - d.shape[1]))) for d in drawings])
    left, top, width, height = _window(kind, x, y)
    more = BLUR_MARGIN if blurred else 0
    window = left - more, top - more, width + 2 * more, height + 2 * more
    shifted = [
        shrink(padded, (x, y), window, shift) for shift in product(SHIFTS, SHIFTS)
    ]
    if more:
        shifted = [
            np.stack([_blur(number)[more:-more, more:-more] for number in numbers])
            for numbers in shifted
        ]
    return normalize(np.stack(shifted, axis=1))


def read_number(
    area: Image, kind: str, x: int, y: int, corner: tuple[int, int] = (STRIP_X, STRIP_Y)
) -> NumberRead:
    """Read the number at this place in the game window.

    corner is the top left corner of area, in game coordinates.
    """
    read = _read_number(area, kind, x, y, corner)
    if kind not in TINY:
        return read
    blurred = _read_number(_blur(area), kind, x, y, corner, blurred=True)
    best = max(read, blurred, key=lambda each: each.lead)
    # If the two ways see different numbers, neither can be trusted.
    return best if read.value == blurred.value else replace(best, lead=0.0)


def _read_number(
    area: Image,
    kind: str,
    x: int,
    y: int,
    corner: tuple[int, int],
    *,
    blurred: bool = False,
) -> NumberRead:
    left, top, width, height = _window(kind, x, y)
    left, top = left - corner[0], top - corner[1]
    numbers = _numbers(kind, x, y, blurred=blurred)
    seen = normalize(area[top : top + height, left : left + width])
    per_shift = numbers @ seen
    matches = per_shift.max(axis=1)
    best = int(matches.argmax())
    closest = numbers[np.arange(len(numbers)), per_shift.argmax(axis=1)]
    # How far ahead the best would be if the picture of it were perfect.
    perfect = 1 - closest @ closest[best]
    leads = (matches[best] - matches) / np.maximum(perfect, 1e-6)
    values = np.arange(len(numbers)) % (HIGHEST[kind] + 1)
    value = int(values[best])
    leads[values == value] = np.inf
    return NumberRead(value, float(matches[best]), float(leads.min()))


def _peak(before: float, middle: float, after: float) -> float:
    """Return how far the true peak lies from the middle one of three samples."""
    bend = before - 2 * middle + after
    return 0.0 if bend >= 0 else float(np.clip((before - after) / (2 * bend), -1, 1))


def _find_word(strip: Image, word: slice) -> tuple[float, float] | None:
    """Return how far a label word is off its usual place, to part of a pixel."""
    template = load_image("labels.png")[:, word]
    height, width = template.shape
    x = LABELS_X + word.start - STRIP_X - LABEL_SLACK
    y = LABELS_Y - STRIP_Y - LABEL_SLACK
    area = strip[y : y + height + 2 * LABEL_SLACK, x : x + width + 2 * LABEL_SLACK]
    matches = cv2.matchTemplate(area, template, cv2.TM_CCOEFF_NORMED)
    row, column = np.unravel_index(int(matches.argmax()), matches.shape)
    if matches[row, column] < MIN_LABEL_MATCH:
        return None
    around = np.pad(matches, 1, mode="edge")[row : row + 3, column : column + 3]
    return (
        float(column) - LABEL_SLACK + _peak(*around[1]),
        float(row) - LABEL_SLACK + _peak(*around[:, 1]),
    )


def align(strip: Image, picture: Picture) -> Picture | None:
    """Correct the picture's place by the scoreboard's labels.

    Returns None if the labels are not there, so this is no score screen.
    """
    qtr, total = _find_word(strip, QTR_WORD), _find_word(strip, TOTAL_WORD)
    if qtr is None or total is None:
        return None
    if abs(qtr[0] - total[0]) > MAX_LABEL_SPREAD or abs(qtr[1] - total[1]) > 1:
        return None
    qtr_x = LABELS_X + (QTR_WORD.start + QTR_WORD.stop) / 2
    total_x = LABELS_X + (TOTAL_WORD.start + TOTAL_WORD.stop) / 2
    stretch = (total[0] - qtr[0]) / (total_x - qtr_x)
    scale = picture.scale * (1 + stretch)
    middle_y = LABELS_Y + load_image("labels.png").shape[0] / 2
    off_y = (qtr[1] + total[1]) / 2
    return Picture(
        picture.left + picture.scale * (qtr_x + qtr[0]) - scale * qtr_x,
        picture.top + picture.scale * (middle_y + off_y) - scale * middle_y,
        scale,
    )


def cut_strip(frame: Image, picture: Picture) -> Image:
    """Cut the scoreboard strip's area out of a frame."""
    return picture.cut(frame, STRIP_X, STRIP_Y, STRIP_WIDTH, STRIP_HEIGHT)


def read_score(strip: Image) -> Score | None:
    """Read the score from an aligned strip; None unless both totals are clear."""
    totals = [read_number(strip, "total", TOTAL_X, y) for y in TOTAL_YS]
    if any(each.match < MIN_MATCH or each.lead < MIN_LEAD for each in totals):
        return None
    away, home = (each.value for each in totals)
    return Score(away, home)


def cut_names(frame: Image, aligned: Picture) -> tuple[Image, Image]:
    """Cut the visiting and the home team's name out of a frame, in the game's own
    pixels. The picture's place must be corrected by the scoreboard's labels."""
    pixels = aligned.in_game_pixels()
    away, home = (
        pixels.cut(frame, NAME_X, y, NAME_WIDTH, NAME_HEIGHT) for y in NAME_YS
    )
    return away, home
