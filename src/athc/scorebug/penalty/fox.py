"""FOX's flag: a yellow box above the clock, which gets wide for the penalty.

Measured on the flags of a game of the 2026 season.
"""

from dataclasses import dataclass, replace
from functools import lru_cache

import cv2
import numpy as np

from athc.scorebug.changes import Table, along, at
from athc.scorebug.display import Penalty
from athc.scorebug.penalty.parts import (
    BLACK,
    Board,
    Flag,
    Letters,
    Patch,
    Stage,
    Times,
    fill,
    text_width,
    write,
)
from athc.scorebug.teams import Color

# The middle of the box, its rows, half its width and its two lower corners.
MIDDLE, CENTER = 437.1, 23.1
TOP, FOOT = 1.7, 44.7
HALF, WIDE_HALF = 117.5, 351.4
CORNER = 4.5
# Its color by rows: red, green and blue.
YELLOW: tuple[Table, Table, Table] = (
    ((2, 246), (12, 243), (24, 242)),
    ((2, 182), (12, 190), (24, 197)),
    ((2, 46), (12, 14), (24, 38)),
)
# How large it is while it comes, and while it goes away alone or with a penalty. Then
# its middle also sinks.
COMES: Table = (
    (0.067, 0),
    (0.1, 0.012),
    (0.133, 0.06),
    (0.167, 0.145),
    (0.2, 0.315),
    (0.234, 0.557),
    (0.25, 0.68),
    (0.267, 0.766),
    (0.3, 0.889),
    (0.334, 0.962),
    (0.367, 0.987),
    (0.434, 1),
)
GOES: Table = (
    (0, 1),
    (0.033, 0.962),
    (0.067, 0.906),
    (0.1, 0.804),
    (0.133, 0.63),
    (0.167, 0.387),
    (0.2, 0.2),
    (0.234, 0.072),
    (0.267, 0.017),
    (0.3, 0),
)
WIDE_GOES: Table = (
    (0, 1),
    (0.033, 0.978),
    (0.067, 0.924),
    (0.1, 0.847),
    (0.133, 0.759),
    (0.167, 0.659),
    (0.2, 0.554),
    (0.234, 0.449),
    (0.267, 0.341),
    (0.3, 0.238),
    (0.334, 0.14),
    (0.367, 0.06),
    (0.4, 0),
)
SINKS = 10.8

# The light arrows that run outward from the word: when the first ones start, and how
# long after them the next. Then where they end and begin, from the middle of the box at
# the height of their points, how much further out that is a row above or below it, and
# how strong they are.
ARROWS_START, ARROWS_EVERY = 0.334, 2.0
ARROWS_END: Table = ((0, 54), (1, 180))
ARROWS_BEGIN: Table = (
    (0, 51),
    (0.1, 58),
    (0.2, 62.8),
    (0.3, 66.8),
    (0.367, 67.8),
    (0.4, 69.8),
    (0.434, 74.9),
    (0.6, 103.6),
    (0.667, 113.6),
    (0.734, 121.9),
    (0.834, 131),
    (0.9, 140),
)
ARROWS_SLANT = 0.85
ARROWS_SHOW: Table = ((0, 0.2), (0.067, 0.9), (0.1, 1), (0.867, 1), (0.9, 0))
# How much weaker their ends are than their points, and how far from the middle of the
# box they begin to be and how far they are then as weak as that.
ARROWS_WEAK: Table = ((0.1, 1), (0.133, 0.8), (0.234, 0.5), (0.434, 0.12), (0.5, 0))
ARROWS_ENDS = (9, 18)
# They fade where they are once the penalty is named, and are gone at once when the flag
# goes away.
ARROWS_FADE: Table = ((0.067, 1), (0.234, 0))
ARROWS_STAY = 0.05
ARROWS: Color = (251, 235, 184)
# How soft their edges are.
ARROWS_SOFT = 2

# Half the width of the box while it gets wide.
WIDENS: Table = (
    (0, HALF),
    (0.033, 118.5),
    (0.067, 121),
    (0.1, 126),
    (0.133, 134),
    (0.167, 145),
    (0.2, 160),
    (0.234, 179),
    (0.267, 200),
    (0.3, 221.5),
    (0.334, 242.5),
    (0.367, 262),
    (0.4, 279.5),
    (0.434, 294),
    (0.467, 306),
    (0.5, 317),
    (0.534, 326),
    (0.567, 334),
    (0.601, 340),
    (0.634, 345.5),
    (0.667, 349),
    (0.734, WIDE_HALF),
)
# When the word jumps aside for the name, and how that fades in. Both are as much later
# for a long name as the box takes to be this much wider than it on each side.
JUMPS, AROUND = 0.35, 8
NAME_SHOWS: Table = (
    (0.334, 0),
    (0.367, 0.05),
    (0.534, 0.3),
    (0.734, 0.583),
    (0.868, 0.739),
    (1.001, 0.87),
    (1.135, 0.976),
    (1.168, 1),
)
# How large the name is while it goes for the player, and the player while he comes.
NAME_GOES: Table = (
    (0, 1),
    (0.033, 0.993),
    (0.067, 0.966),
    (0.1, 0.915),
    (0.133, 0.825),
    (0.167, 0.682),
    (0.2, 0.484),
    (0.234, 0.294),
    (0.267, 0.157),
    (0.3, 0.07),
    (0.334, 0.02),
    (0.367, 0),
)
PLAYER_COMES: Table = (
    (0.367, 0),
    (0.4, 0.015),
    (0.434, 0.055),
    (0.467, 0.133),
    (0.5, 0.283),
    (0.534, 0.525),
    (0.567, 0.748),
    (0.6, 0.882),
    (0.634, 0.95),
    (0.667, 0.988),
    (0.7, 1),
)

# Their letters, and how far two words of each are apart.
WORD = Letters(24, 929, 113, size=144, open=522, gap=0.063)
NAME, NAME_SPACE = Letters(26.5, 896, 67.5, size=93, open=575, gap=0.087), 10
PLAYER = Letters(22.3, 1000, 151, size=22, open=396, gap=-0.03)
PLAYER_SPACE, POSITION_SPACE = 5.5, 9.3
# The thin line between two texts: its width, its height and how far it is from them.
LINE_WIDE, LINE_HIGH, LINE_APART = 3.8, 25.8, 16.3
# The widest that all of it can be.
ROOM = 670

# The ground behind the score of the guilty team: where it starts at the clock and ends
# under the logo, from the middle between the teams, its foot, how high it is, and how
# solid it is at its foot. It fades to nothing at its top.
TEAMS_MIDDLE = 436.5
GROUND_COLUMNS = (73, 350)
GROUND_FOOT, GROUND_HIGH, GROUND_SOLID = 140.3, 102, 0.755
GROUND: Color = (246, 182, 6)
# How high it is, of all of it, while it rises and when it sinks again.
GROUND_RISES: Table = (
    (0, 0),
    (0.033, 0.01),
    (0.067, 0.06),
    (0.1, 0.12),
    (0.133, 0.18),
    (0.167, 0.25),
    (0.2, 0.32),
    (0.234, 0.42),
    (0.267, 0.54),
    (0.3, 0.64),
    (0.334, 0.7),
    (0.367, 0.78),
    (0.4, 0.84),
    (0.434, 0.89),
    (0.467, 0.94),
    (0.5, 0.98),
    (0.534, 1),
)
GROUND_SINKS: Table = (
    (0.409, 1),
    (0.442, 0.97),
    (0.475, 0.9),
    (0.509, 0.49),
    (0.542, 0.12),
    (0.576, 0.02),
    (0.609, 0),
)
# The strip behind its timeouts: its columns and rows, and when it comes and goes.
STRIP_COLUMNS, STRIP_ROWS = (72, 350), (144.7, 167)
STRIP_SOLID = 0.95
STRIP: Color = (236, 173, 17)
STRIP_COMES, STRIP_GOES = 0.4, 0.5


@dataclass(frozen=True)
class Text:
    """Some words in the same letters, and how far they are apart."""

    words: tuple[str, ...]
    letters: Letters
    space: float = 0


@dataclass(frozen=True)
class Box:
    """The yellow box: half its width, its size of its own, and how far it has sunk."""

    half: float
    size: float
    sinks: float


@dataclass(frozen=True)
class Arrows:
    """The light arrows: where they begin and end, and how strong they are."""

    begin: float
    end: float
    opacity: float
    # How much weaker their ends are.
    weak: float


FLAG_TEXT = Text(("FLAG",), WORD)


def paint(picture: np.ndarray, stage: Stage) -> np.ndarray:
    """Return the bar with the flag on it."""
    board, times = Board(picture, stage), stage.times
    _light_up(board, stage)
    box = _find_box(stage)
    if box.size <= 0:
        return board.done()
    board.lay(_draw_box(board.scale, box, _find_arrows(stage)))
    name = FLAG_TEXT, _name_penalty(stage.penalty)
    seconds = 0 if times.name is None else times.name - _find_late(name)
    if seconds < JUMPS:
        _lay_text(board, box, (FLAG_TEXT,), 1)
        return board.done()
    player = times.player or 0
    _lay_text(board, box, name, at(NAME_GOES, player), at(NAME_SHOWS, seconds))
    _lay_text(board, box, _name_player(stage.penalty), at(PLAYER_COMES, player))
    return board.done()


def _find_box(stage: Stage) -> Box:
    """Return the box as it is now."""
    times = stage.times
    size = at(COMES, times.flag)
    half = HALF if times.name is None else at(WIDENS, times.name)
    if times.leaves is None:
        return Box(half, size, 0)
    if times.name is None:
        return Box(half, size * at(GOES, times.leaves), 0)
    left = at(WIDE_GOES, times.leaves)
    return Box(half, size * left, SINKS * (1 - left))


def _find_arrows(stage: Stage) -> Arrows | None:
    """Return the arrows as they are now, None if there are none."""
    times = stage.times
    if times.flag < ARROWS_START or (times.leaves or 0) > ARROWS_STAY:
        return None
    seconds = (times.flag - ARROWS_START) % ARROWS_EVERY
    opacity = at(ARROWS_SHOW, seconds)
    if times.name is not None:
        opacity *= at(ARROWS_FADE, times.name)
    if opacity <= 0:
        return None
    begin, end = (at(table, seconds) for table in (ARROWS_BEGIN, ARROWS_END))
    return Arrows(begin, end, opacity, at(ARROWS_WEAK, seconds))


def _has_arrows(times: Times) -> bool:
    """Tell whether arrows run over the box of a flag without a name right now."""
    seconds = (times.flag - ARROWS_START) % ARROWS_EVERY
    return times.flag >= ARROWS_START and at(ARROWS_SHOW, seconds) > 0


def _find_late(texts: tuple[Text, ...]) -> float:
    """Return how much later than others these come, as the box must be wide enough."""
    wide, less = _measure(texts)
    times, halves = zip(*WIDENS, strict=True)
    return max(float(np.interp(wide * less / 2 + AROUND, halves, times)) - JUMPS, 0)


def _name_penalty(penalty: Penalty) -> Text:
    """Return the name of the penalty."""
    return Text(tuple(penalty.name.upper().split()), NAME, NAME_SPACE)


def _name_player(penalty: Penalty) -> tuple[Text, ...]:
    """Return what is known of the player: number and position, then his name."""
    number = "" if penalty.number is None else str(penalty.number)
    first, last = penalty.first_name.strip(), penalty.last_name.strip()
    if first and last:
        first = f"{first[0]}."
    place = f"{number} {penalty.position}".upper().split()
    name = f"{first} {last}".upper().split()
    texts = (place, POSITION_SPACE), (name, PLAYER_SPACE)
    return tuple(Text(tuple(words), PLAYER, space) for words, space in texts if words)


def _shape(
    scale: float, corners: tuple[float, float, float, float], radius: float
) -> Patch:
    """Return a rectangle with round lower corners, without a color yet."""
    left, top, right, foot = (each * scale for each in corners)
    radius = min(radius * scale, (right - left) / 2, foot - top)
    x0, y0 = int(np.floor(left)), int(np.floor(top))
    columns = np.arange(x0, max(int(np.ceil(right)), x0 + 1), dtype=np.float32)
    rows = np.arange(y0, max(int(np.ceil(foot)), y0 + 1), dtype=np.float32)
    across = np.minimum(columns + 1, right) - np.maximum(columns, left)
    down = np.minimum(rows + 1, foot) - np.maximum(rows, top)
    solid = across.clip(0, 1) * down.clip(0, 1)[:, None]
    # How far each pixel is out in a corner, from the middle of its circle.
    out = np.maximum(left + radius - columns - 0.5, columns + 0.5 - right + radius)
    below = np.maximum(rows + 0.5 - foot + radius, 0)[:, None]
    rounded = (radius + 0.5 - np.hypot(out.clip(0), below)).clip(0, 1)
    solid = np.where((out > 0) & (below > 0), np.minimum(solid, rounded), solid)
    pixels = np.zeros((*solid.shape, 4), np.float32)
    pixels[..., 3] = solid * 255
    return Patch(pixels, x0, y0)


@lru_cache(maxsize=8)
def _draw_box(scale: float, box: Box, arrows: Arrows | None) -> Patch:
    """Return the yellow box with the arrows that run over it."""
    half, size, center = box.half * box.size, box.size, CENTER + box.sinks
    top, foot = (center + (each - CENTER) * size for each in (TOP, FOOT))
    corners = MIDDLE - half, top, MIDDLE + half, foot
    patch = _shape(scale, corners, CORNER * size)
    high, wide = patch.pixels.shape[:2]
    # Where each pixel is on the box at its full size.
    rows = (patch.top + 0.5 + np.arange(high)) / scale
    rows = CENTER + (rows - center) / size
    for channel, table in enumerate(YELLOW):
        patch.pixels[..., channel] = along(table, rows)[:, None]
    if arrows is not None:
        columns = (patch.left + 0.5 + np.arange(wide)) / scale
        out, above = np.abs(columns - MIDDLE) / size, np.abs(rows - CENTER)[:, None]
        place = out + ARROWS_SLANT * above
        soft = ARROWS_SOFT + 1 / (scale * size)
        edges = place - arrows.begin, arrows.end - place
        light = np.prod([(each / soft + 0.5).clip(0, 1) for each in edges], axis=0)
        light *= 1 - arrows.weak * np.interp(above, ARROWS_ENDS, (0, 1))
        # Not on what the box gains when it widens.
        light = (light * (out < HALF) * arrows.opacity)[..., None]
        colors = patch.pixels[..., :3]
        colors += (np.array(ARROWS, np.float32) - colors) * light
    return patch


@lru_cache(maxsize=16)
def _write_texts(scale: float, texts: tuple[Text, ...]) -> tuple[Patch, ...]:
    """Return texts in the middle of the box, with a thin line between two of them."""
    wide, less = _measure(texts)
    x, patches = MIDDLE - wide * less / 2, []
    for text in texts:
        if patches:
            x += LINE_APART * less
            rise = LINE_HIGH * less / 2
            corners = (x, CENTER - rise), (x + LINE_WIDE * less, CENTER + rise)
            patches.append(fill(scale, corners, BLACK))
            x += (LINE_WIDE + LINE_APART) * less
        letters = replace(text.letters, height=text.letters.height * less)
        foot = CENTER + letters.height / 2
        for word in text.words:
            patches.append(write(scale, word, letters, (x, foot), BLACK, 0))
            x += (text_width(word, text.letters) + text.space) * less
        x -= text.space * less
    return tuple(patches)


@lru_cache(maxsize=16)
def _measure(texts: tuple[Text, ...]) -> tuple[float, float]:
    """Return how wide texts are with the lines between them, and how much has to go."""
    wide = (len(texts) - 1) * (LINE_WIDE + 2 * LINE_APART)
    for text in texts:
        wide += sum(text_width(word, text.letters) for word in text.words)
        wide += (len(text.words) - 1) * text.space
    return wide, min(ROOM / wide, 1)


def _lay_text(
    board: Board, box: Box, texts: tuple[Text, ...], size: float, opacity: float = 1
) -> None:
    """Lay texts on the box, this large. All but the first one can be see-through."""
    size *= box.size
    if size <= 0 or not texts:
        return
    for index, patch in enumerate(_write_texts(board.scale, texts)):
        high, wide = patch.pixels.shape[:2]
        # From the middle of the box to that of the patch, in pixels.
        across = patch.left + wide / 2 - MIDDLE * board.scale
        down = patch.top + high / 2 - CENTER * board.scale
        pixels, still = patch.pixels, size
        while still < 0.5 and min(pixels.shape[:2]) > 1:
            # So that no stroke gets lost between two pixels.
            rows, columns = pixels.shape[:2]
            even = ((0, rows % 2), (0, columns % 2), (0, 0))
            pixels = np.pad(pixels, even, mode="edge")
            pixels = cv2.resize(pixels, None, fx=0.5, fy=0.5, interpolation=3)
            still *= 2
        rows, columns = pixels.shape[:2]
        board.lay(
            Patch(pixels, 0, 0),
            right=MIDDLE + (across * size - columns / 2) / board.scale,
            down=CENTER + box.sinks + (down * size - rows / 2) / board.scale,
            size=still,
            opacity=opacity if index else 1,
        )


def _light_up(board: Board, stage: Stage) -> None:
    """Lay the yellow ground of the guilty team under its score, and the strip."""
    times, against_away = stage.times, stage.penalty.against_away
    if times.team is None or against_away is None:
        return
    leaves = times.leaves or 0
    high = GROUND_HIGH * at(GROUND_RISES, times.team) * at(GROUND_SINKS, leaves)
    if high > 0:
        _lay_under(board, _draw_ground(board.scale, against_away, high))
    # FOX marks the team with the ball there, so the other one never gets it.
    has_ball = stage.display.away_has_ball in (None, against_away)
    if has_ball and times.team >= STRIP_COMES and leaves < STRIP_GOES:
        _lay_under(board, _draw_strip(board.scale, against_away))


@lru_cache(maxsize=4)
def _draw_ground(scale: float, over_away: bool, high: float) -> Patch:
    """Return the ground behind the score, this high, which fades out upward."""
    rows = GROUND_FOOT - high, GROUND_FOOT
    patch = _shape(scale, _place(GROUND_COLUMNS, rows, over_away), 0)
    places = (patch.top + 0.5 + np.arange(len(patch.pixels))) / scale
    fades = (1 - (GROUND_FOOT - places) / high).clip(0, 1)
    patch.pixels[..., 3] *= fades[:, None] * GROUND_SOLID
    patch.pixels[..., :3] = GROUND
    return patch


@lru_cache(maxsize=4)
def _draw_strip(scale: float, over_away: bool) -> Patch:
    """Return the strip behind the timeouts."""
    patch = _shape(scale, _place(STRIP_COLUMNS, STRIP_ROWS, over_away), CORNER)
    patch.pixels[..., 3] *= STRIP_SOLID
    patch.pixels[..., :3] = STRIP
    return patch


def _place(
    columns: tuple[float, float], rows: tuple[float, float], over_away: bool
) -> tuple[float, float, float, float]:
    """Return the corners of what is this far from the middle, over one of the teams."""
    near, far = columns
    left, right = (-far, -near) if over_away else (near, far)
    return TEAMS_MIDDLE + left, rows[0], TEAMS_MIDDLE + right, rows[1]


def _lay_under(board: Board, patch: Patch) -> None:
    """Lay a patch under the bar, so that it shows where the bar is see-through."""
    left, top = max(patch.left, 0), max(patch.top + board.above, 0)
    layer = patch.pixels[top - patch.top - board.above :, left - patch.left :]
    place = board.picture[top : top + len(layer), left : left + layer.shape[1]]
    layer = layer[: place.shape[0], : place.shape[1]]
    front = place[..., 3:] / 255
    back = layer[..., 3:] * (1 - front) / 255
    both = front + back
    mixed = place[..., :3] * front + layer[..., :3] * back
    place[..., :3] = mixed / np.maximum(both, 1e-3)
    place[..., 3:] = both * 255


FLAG = Flag(
    paint,
    rise=0,
    flag=0.434,
    name=1.45,
    team=0.534,
    player=0.7,
    leaves=0.61,
    team_after=0.4,
    player_after=2.23,
    repeats=_has_arrows,
    down_after=0.3,
)
