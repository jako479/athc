"""The game's own scoreboard digits, pixel for pixel, and how a recording shrinks them.

The digits were recovered from real recordings by undoing the shrink. The
total-size 9 was never seen on a scoreboard in those games; it comes from an
earlier project's snapshot.
"""

from functools import cache

import numpy as np

from athc.scorebug.picture import GAME_HEIGHT, GAME_WIDTH, Image

# The game's window, title bar included, before the recording shrank it to
# GAME_WIDTH x GAME_HEIGHT.
WINDOW_WIDTH = 646
WINDOW_HEIGHT = 504

# Brightness against the green background.
BACKGROUND, INK, SHADOW = 0.0, 1.0, -0.2

QUARTER_DIGITS = (
    # 0
    (
        ".####.",
        "##..##",
        "##..##",
        "##..##",
        "##..##",
        "##..##",
        "##..##",
        "##..##",
        ".####.",
    ),
    # 1
    (
        "..##",
        ".###",
        "####",
        "..##",
        "..##",
        "..##",
        "..##",
        "..##",
        "..##",
    ),
    # 2
    (
        ".####.",
        "#...##",
        "....##",
        "....##",
        "...##.",
        "..##..",
        ".##...",
        "##....",
        "######",
    ),
    # 3
    (
        "######",
        "...##.",
        "..##..",
        ".####.",
        "....##",
        "....##",
        "....##",
        "#...##",
        ".####.",
    ),
    # 4
    (
        "...##.",
        "..###.",
        ".####.",
        "##.##.",
        "#..##.",
        "######",
        "...##.",
        "...##.",
        "...##.",
    ),
    # 5
    (
        "######",
        "##....",
        "##....",
        "#####.",
        "....##",
        "....##",
        "....##",
        "#...##",
        ".####.",
    ),
    # 6
    (
        "..###.",
        ".##...",
        "##....",
        "#####.",
        "##..##",
        "##..##",
        "##..##",
        "##..##",
        ".####.",
    ),
    # 7
    (
        "######",
        "....##",
        "....##",
        "....##",
        "...##.",
        "..##..",
        "..##..",
        "..##..",
        "..##..",
    ),
    # 8
    (
        ".####.",
        "##..##",
        "##..##",
        "##..##",
        ".####.",
        "##..##",
        "##..##",
        "##..##",
        ".####.",
    ),
    # 9
    (
        ".####.",
        "##..##",
        "##..##",
        "##..##",
        "##..##",
        ".#####",
        "....##",
        "...##.",
        ".###..",
    ),
)
TOTAL_DIGITS = (
    # 0
    (
        "...####..",
        "..##..##.",
        ".##....##",
        ".##....##",
        ".##....##",
        ".##....##",
        ".##....##",
        ".##....##",
        ".##....##",
        ".##....##",
        ".##....##",
        ".##....##",
        "..##..##.",
        "...####..",
    ),
    # 1
    (
        ".....##..",
        "....###..",
        "...####..",
        "..##.##..",
        ".....##..",
        ".....##..",
        ".....##..",
        ".....##..",
        ".....##..",
        ".....##..",
        ".....##..",
        ".....##..",
        ".....##..",
        ".....##..",
    ),
    # 2
    (
        "..#####..",
        ".##...##.",
        ".......##",
        ".......##",
        ".......##",
        ".......##",
        ".......##",
        "......##.",
        ".....##..",
        "....##...",
        "...##....",
        "..##.....",
        ".##......",
        ".########",
    ),
    # 3
    (
        ".########",
        ".......##",
        ".......##",
        "......##.",
        ".....##..",
        "....####.",
        ".......##",
        ".......##",
        ".......##",
        ".......##",
        ".......##",
        ".......##",
        ".##...##.",
        "..#####..",
    ),
    # 4
    (
        "......##.",
        ".....###.",
        "....####.",
        "...##.##.",
        "..##..##.",
        ".##...##.",
        "##....##.",
        "##....##.",
        "#########",
        "......##.",
        "......##.",
        "......##.",
        "......##.",
        "......##.",
    ),
    # 5
    (
        ".########",
        ".##......",
        ".##......",
        ".##......",
        ".##......",
        ".######..",
        "......##.",
        ".......##",
        ".......##",
        ".......##",
        ".......##",
        ".......##",
        ".##...##.",
        "..#####..",
    ),
    # 6
    (
        "...####..",
        "..##..##.",
        ".##......",
        ".##......",
        ".##......",
        ".######..",
        ".###..##.",
        ".##....##",
        ".##....##",
        ".##....##",
        ".##....##",
        ".##....##",
        "..##..##.",
        "...####..",
    ),
    # 7
    (
        ".########",
        ".......##",
        "......##.",
        "......##.",
        "......##.",
        ".....##..",
        ".....##..",
        ".....##..",
        "....##...",
        "....##...",
        "....##...",
        "...##....",
        "...##....",
        "...##....",
    ),
    # 8
    (
        "...####..",
        "..##..##.",
        ".##....##",
        ".##....##",
        ".##....##",
        "..##..##.",
        "...####..",
        "..##..##.",
        ".##....##",
        ".##....##",
        ".##....##",
        ".##....##",
        "..##..##.",
        "...####..",
    ),
    # 9
    (
        "...####..",
        "..##..##.",
        ".##....##",
        ".##....##",
        ".##....##",
        ".##....##",
        "..##..###",
        "...######",
        "......##.",
        "......##.",
        ".....##..",
        ".....##..",
        "....##...",
        "....##...",
    ),
)

# The clocks and the timeouts are drawn in lit dots, four across and five down. The
# patterns come from the game log creator.
DOT_DIGITS = (
    ("####", "#..#", "#..#", "#..#", "####"),
    ("...#", "...#", "...#", "...#", "...#"),
    ("####", "...#", "####", "#...", "####"),
    ("####", "...#", ".###", "...#", "####"),
    ("#..#", "#..#", "####", "...#", "...#"),
    ("####", "#...", "####", "...#", "####"),
    ("####", "#...", "####", "#..#", "####"),
    ("####", "...#", "...#", "...#", "...#"),
    ("####", "#..#", "####", "#..#", "####"),
    ("####", "#..#", "####", "...#", "...#"),
)
# The clock on the field has its own 1, 3 and 9.
FIELD_DIGITS = {
    1: ("..#.", ".##.", "..#.", "..#.", ".###"),
    3: ("####", "...#", "####", "...#", "####"),
    9: ("####", "#..#", "####", "...#", "####"),
}
# From one digit to the next on each clock, in game-window pixels.
SCOREBOARD_STEP, FIELD_STEP = 20, 18
# The same for the yards to go, which are as small as the timeouts.
TO_GO_STEP = 11


def _draw_dots(digit: int, *, size: int = 2, field: bool = False) -> Image:
    """Draw one digit in square dots of this size, with gaps of the same size."""
    rows = FIELD_DIGITS.get(digit) if field else None
    lit = np.array([[c == "#" for c in row] for row in rows or DOT_DIGITS[digit]])
    with_gaps = np.zeros((9, 7), bool)
    with_gaps[::2, ::2] = lit
    dots = np.where(with_gaps, INK, BACKGROUND)
    return dots.repeat(size, axis=0).repeat(size, axis=1)


def _draw_clock(number: int, kind: str) -> Image:
    field = kind == "field clock"
    tens, ones = (_draw_dots(digit, field=field) for digit in divmod(number, 10))
    if kind == "late clock":
        tens[:, :2] = BACKGROUND
    step = FIELD_STEP if field else SCOREBOARD_STEP
    gap = np.full((tens.shape[0], step - tens.shape[1]), BACKGROUND)
    return np.hstack([tens, gap, ones])


def draw_number(number: int, kind: str) -> Image:
    """Draw a number as the game does, before any shrinking.

    Timeouts have one digit; every other kind has two. A late clock is one whose first
    column of dots is not there yet.
    """
    if kind == "timeouts":
        return _draw_dots(number, size=1)
    if kind.endswith("clock"):
        return _draw_clock(number, kind)
    if kind == "to go":
        left, right = (_draw_dots(digit, size=1) for digit in divmod(number, 10))
        gap = np.full((left.shape[0], TO_GO_STEP - left.shape[1]), BACKGROUND)
        return np.hstack([left, gap, right])
    tens, ones = divmod(number, 10)
    if kind == "total":
        glyphs, step, shadow = TOTAL_DIGITS, 12, True
    else:
        # The small 1 is narrower than the other digits.
        glyphs, step, shadow = QUARTER_DIGITS, 6 if tens == 1 else 8, False
    width = step + len(glyphs[0][0]) + 1
    ink = np.zeros((len(glyphs[0]), width), bool)
    for digit, left in ((tens, 0), (ones, step)):
        pixels = np.array([[c == "#" for c in row] for row in glyphs[digit]])
        ink[:, left : left + pixels.shape[1]] |= pixels
    drawing = np.where(ink, INK, BACKGROUND)
    if shadow:
        drawing[:, 1:][ink[:, :-1] & ~ink[:, 1:]] = SHADOW
    return drawing


def _cubic(distance: float) -> float:
    d = abs(distance)
    if d <= 1:
        return 1.5 * d**3 - 2.5 * d**2 + 1
    return -0.5 * d**3 + 2.5 * d**2 - 4 * d + 2 if d < 2 else 0.0


@cache
def _shrink_matrix(
    out_size: int, in_size: int, start: int, count: int, shift: float
) -> Image:
    """Return the matrix that shrinks one axis, for output pixels start onwards."""
    ratio = in_size / out_size
    matrix = np.zeros((count, in_size))
    for row in range(count):
        center = (row + start + shift + 0.5) * ratio - 0.5
        first = max(int(center - 2 * ratio), 0)
        for pixel in range(first, min(int(center + 2 * ratio) + 2, in_size)):
            matrix[row, pixel] = _cubic((pixel - center) / ratio)
    return matrix / np.maximum(matrix.sum(axis=1, keepdims=True), 1e-9)


def shrink(
    drawings: Image,
    at: tuple[int, int],
    window: tuple[int, int, int, int],
    shift: tuple[float, float],
) -> Image:
    """Show drawings the way a recording does.

    at is the drawings' place in the game window; window is the area to return,
    as x, y, width, height in game coordinates; shift moves it by part of a pixel.
    """
    x, y, width, height = window
    left, top = at
    across = _shrink_matrix(GAME_WIDTH, WINDOW_WIDTH, x, width, shift[0])
    down = _shrink_matrix(GAME_HEIGHT, WINDOW_HEIGHT, y, height, shift[1])
    across = across[:, left : left + drawings.shape[-1]]
    down = down[:, top : top + drawings.shape[-2]]
    return down @ drawings @ across.T
