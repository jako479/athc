"""Read the score from the green scoreboard strip of the play-calling screen.

The strip lists each team's points per quarter and its total. A read counts only
if every number is clear and the quarters add up to the total, for both teams, so
a half-drawn or smeared strip is rejected instead of guessed at.

The total is what gets displayed; the quarters are the double check.
"""

from collections.abc import Sequence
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

# Where the game draws each number, in game-window pixels before the recording
# shrank them: the four quarters and the total, for each team's row.
QUARTER_XS = (171, 203, 234, 266)
TOTAL_X = 300
QUARTER_YS = (239, 274)
TOTAL_YS = (239, 269)

# Highest number looked for in each place. No team scores 60 in a quarter, and
# leaving 60-99 out keeps a smeared 06 from passing for 86.
HIGHEST = {
    "quarter": 59,
    "total": 99,
    "timeouts": 3,
    "minutes": 15,
    "seconds": 59,
    "field minutes": 15,
    "field seconds": 59,
    "down": 4,
    "to go": 99,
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
    # The score screen writes its play clock as small as the yards to go.
    "board play clock": ("to go",),
    "high play clock": ("to go",),
}

# These are drawn in dots of a single pixel, which come out as anything from sharp dots
# to solid lines, depending on how the recording was shrunk. Blurring the picture and
# the drawings alike often makes them look the same again, so both ways are tried.
TINY = ("timeouts", "down", "to go", "board play clock", "high play clock")
TINY_BLUR = 0.7
# So much more than the number itself is needed for that.
BLUR_MARGIN = 4

# Small moves tried around each number's place, in pixels.
SHIFTS = (-0.8, -0.4, 0.0, 0.4, 0.8)

# How well a number must match, and how clearly the total must beat every other
# number: 1 is a perfect picture of it, 0 is a coin toss.
# In a bad stream the right numbers still match at 0.7 or so. What keeps wrong ones out
# is that the quarters must add up to the total.
MIN_MATCH = 0.55
MIN_LEAD = 0.10
# A screen that is only half drawn is sharp in one place and broken in another; a blurry
# one is soft all over. So a number that is not sharp counts only if the best one is not
# much better: this much, and more the softer the best one is.
SHARP = 0.85
MOST_UNEVEN, SOFTNESS = 0.05, 0.6
# A smeared 8 can look like a 0. A quarter this close between two numbers may be
# either; the total settles it.
TIE_LEAD = 0.10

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
    """The best guess for one number, its match and its lead on the next guess.

    could_be holds the best guess and any other number in a near tie with it.
    """

    value: int
    match: float
    lead: float
    could_be: tuple[int, ...]


def _normalize(images: Image) -> Image:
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
    return _normalize(np.stack(shifted, axis=1))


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
    seen = _normalize(area[top : top + height, left : left + width])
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
    ties = values[leads < TIE_LEAD].tolist()
    return NumberRead(value, float(matches[best]), float(leads.min()), (value, *ties))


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


def read_numbers(strip: Image) -> list[list[NumberRead]]:
    """Read both rows of numbers from an aligned strip, the total last."""
    return [
        [
            *(read_number(strip, "quarter", x, quarter_y) for x in QUARTER_XS),
            read_number(strip, "total", TOTAL_X, total_y),
        ]
        for quarter_y, total_y in zip(QUARTER_YS, TOTAL_YS, strict=True)
    ]


def confirm_total(quarters: Sequence[NumberRead], total: NumberRead) -> int | None:
    """Return the total if it is clear and the quarters add up to it."""
    if total.lead < MIN_LEAD:
        return None
    if min(number.match for number in (*quarters, total)) < MIN_MATCH:
        return None
    sums = map(sum, product(*(quarter.could_be for quarter in quarters)))
    return total.value if total.value in sums else None


def _is_whole(matches: Sequence[float]) -> bool:
    """Tell whether all numbers are about equally clear, so none is half drawn."""
    worst, best = min(matches), max(matches)
    return worst >= SHARP or best - worst <= MOST_UNEVEN + SOFTNESS * (1 - best)


def read_score(strip: Image) -> Score | None:
    """Read the score from an aligned strip.

    Returns None unless both teams' totals are beyond doubt.
    """
    rows = read_numbers(strip)
    if not _is_whole([number.match for row in rows for number in row]):
        return None
    away, home = (confirm_total(quarters, total) for *quarters, total in rows)
    if away is None or home is None:
        return None
    return Score(away, home)


def cut_names(frame: Image, aligned: Picture) -> tuple[Image, Image]:
    """Cut the visiting and the home team's name out of a frame, in the game's own
    pixels. The picture's place must be corrected by the scoreboard's labels."""
    pixels = aligned.in_game_pixels()
    away, home = (
        pixels.cut(frame, NAME_X, y, NAME_WIDTH, NAME_HEIGHT) for y in NAME_YS
    )
    return away, home
