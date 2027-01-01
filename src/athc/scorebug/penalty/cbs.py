"""CBS's flag.

A yellow box opens over the down from its middle. The name of the penalty rises out of
it, the half of the guilty team is wiped yellow, and the player slides out above it.
"""

from functools import lru_cache
from itertools import pairwise

import cv2
import numpy as np
from PIL import Image, ImageDraw

from athc.scorebug.bars import SideLook, shows_picture, team_color
from athc.scorebug.changes import (
    CBS_MIDDLE,
    Table,
    along,
    at,
    find_between,
    find_ring,
)
from athc.scorebug.display import Penalty
from athc.scorebug.penalty.parts import (
    BLACK,
    FINER,
    Board,
    Flag,
    Letters,
    Patch,
    Point,
    Stage,
    fill,
    text_width,
    write,
)
from athc.scorebug.teams import Color, find_team

# How long one picture of the broadcast is there.
PICTURE = 0.033

YELLOW: Color = (238, 212, 8)
# The seam around the yellow as it opens and closes, and its ring of light.
SEAM: Color = (171, 151, 3)
BRIGHT: Color = (248, 245, 4)
# The ring is that of CBS's new downs. So much of its light is enough for that, as the
# yellow is so bright by itself.
ENOUGH_LIGHT = 0.155
# The light line at the top of the box.
LIGHT: Color = (252, 236, 62)
LIGHT_ROWS = 1.5
LIGHT_SOLID = 0.8
WHITE: Color = (252, 252, 252)

# The box: its left, top, right and foot, and how far its ends are from its middle.
BOX = (262, 0, 551, 57)
BOX_ENDS = 146
FLAG_LETTERS = Letters(27.6, weight=820, width=82, size=54, open=523, gap=0.075)
# The middle of the word and the foot of its letters.
FLAG_PLACE = (406.7, 41.3)
# Of its letters, the one that stays in its place while the others move.
FLAG_STAYS = 2
# The word of the old down fades before the seam opens there, and gets a little wider.
SEAM_AFTER = 0.157
# How far from the middle the seam is then. The yellow itself is there a picture later.
OPENS: Table = (
    (0, 0),
    (0.033, 1),
    (0.067, 5),
    (0.1, 9.5),
    (0.133, 17),
    (0.167, 28),
    (0.2, 48),
    (0.234, 95),
    (0.244, 128),
    (0.267, 140),
    (0.3, 146),
)
OLD_TEXT: Table = (
    (0, 1),
    (0.033, 0.88),
    (0.067, 0.82),
    (0.1, 0.76),
    (0.133, 0.7),
    (0.167, 0.62),
    (0.2, 0.55),
    (0.234, 0.46),
    (0.267, 0.4),
    (0.3, 0.33),
    (0.367, 0.25),
)
OLD_WIDER: Table = ((0.067, 1), (0.2, 1.01), (0.3, 1.035), (0.367, 1.06))
# How solid FLAG is, and how much further from each other its letters are. Seconds
# count from the seam.
FLAG_COMES: Table = (
    (0.15, 0),
    (0.177, 0.1),
    (0.21, 0.24),
    (0.244, 0.38),
    (0.277, 0.5),
    (0.31, 0.65),
    (0.344, 0.81),
    (0.377, 0.94),
    (0.41, 1),
)
FLAG_SPREADS: Table = (
    (0.21, -9),
    (0.244, -6.7),
    (0.277, -4.3),
    (0.31, -3),
    (0.344, -2.4),
    (0.377, -1.85),
    (0.41, -1.5),
    (0.444, -1.25),
    (0.477, -1.05),
    (0.544, -0.8),
    (0.61, -0.6),
    (0.71, -0.35),
    (0.777, -0.27),
    (0.877, -0.15),
    (1, 0),
)
# The same when it goes. Then the box closes from both ends, the seam one picture later.
FLAG_GOES: Table = (
    (0, 1),
    (0.017, 0.92),
    (0.1, 0.77),
    (0.2, 0.57),
    (0.3, 0.38),
    (0.35, 0.26),
    (0.4, 0.14),
    (0.434, 0.07),
    (0.467, 0),
)
FLAG_PARTS: Table = (
    (0.067, 0),
    (0.133, 0.15),
    (0.167, 0.25),
    (0.2, 0.45),
    (0.234, 0.65),
    (0.267, 0.95),
    (0.3, 1.2),
    (0.334, 1.6),
    (0.367, 2.1),
    (0.4, 2.8),
    (0.45, 4),
)
CLOSES: Table = (
    (0.2, 146),
    (0.234, 143),
    (0.267, 140),
    (0.3, 136),
    (0.334, 129),
    (0.367, 118),
    (0.4, 100),
    (0.416, 83),
    (0.434, 50),
    (0.448, 15),
    (0.467, 5),
    (0.5, 0),
)
# The down's box closes like that as well, just before the yellow is over it. This is
# what is left at its ends.
OLD_CLOSES_AFTER = 0.033
GONE: Color = (40, 40, 42)

# The tab with the name of the penalty: its left, top and right, and its round corners.
# The game shows through it a little. The line around it fades toward its foot.
NAME_TAB = (262.2, -50.7, 551)
ROUND = 8
NAME_COLOR: Color = (218, 194, 12)
NAME_SOLID = 0.85
LINE: Color = (252, 246, 10)
# That line is thicker at first. At the top it is not quite as thick as on the sides.
NAME_LINE: Table = (
    (0.234, 6.5),
    (0.334, 5.8),
    (0.467, 4.8),
    (0.534, 4),
    (0.6, 3.5),
    (0.7, 2.9),
    (0.87, 2.3),
)
NAME_LETTERS = Letters(20.3, weight=940, width=71, size=18, open=505, gap=0.075)
NAME_PLACE = (406.1, -13.5)
NAME_ROOM = 268
# How far the tab and its text are below their places while they rise.
NAME_RISES: Table = (
    (0, 51.7),
    (0.033, 47.4),
    (0.067, 35),
    (0.1, 21.4),
    (0.133, 14.8),
    (0.167, 8.7),
    (0.2, 5.2),
    (0.234, 3.2),
    (0.267, 2.3),
    (0.3, 1.3),
    (0.334, 0.7),
    (0.4, 0.3),
    (0.467, 0),
)
NAME_TEXT_RISES: Table = (
    (0.033, 38),
    (0.067, 27),
    (0.1, 18),
    (0.133, 11),
    (0.167, 7),
    (0.2, 5),
    (0.234, 3),
    (0.267, 2),
    (0.3, 1),
    (0.4, 0),
)
# How far down both tabs are when they go, and a black one behind them.
SINKS: Table = (
    (0.067, 0),
    (0.1, 1.5),
    (0.133, 4),
    (0.167, 6),
    (0.2, 9.5),
    (0.234, 14.5),
    (0.267, 22),
    (0.284, 28),
    (0.3, 40),
    (0.317, 52),
)
BEHIND_SINKS: Table = (
    (0.117, 0),
    (0.15, 2),
    (0.184, 4.5),
    (0.217, 7.5),
    (0.25, 12),
    (0.284, 20),
    (0.3, 27),
    (0.317, 39.5),
    (0.334, 52),
)
BEHIND: Color = (8, 8, 12)
BEHIND_SOLID: Table = ((0.184, 0.4), (0.217, 0.6), (0.25, 0.9), (0.284, 1))
# How much higher the name then is in its tab, and the player's tab is beside that.
LAGS = 1.3

# All of a team is as it is for the home team; for the visitors it is mirrored around
# the middle of the bar. The player's tab starts behind that of the name.
PLAYER_TAB = (530, -50.7, 797)
PLAYER_FROM = 551.5
PLAYER_LINE = (1.3, 0.55)
# Below his name the color of the team is darker than below his position and number.
PLAYER_DARKER = 0.84
PLAYER_PARTS = 744
PLAYER_LETTERS = Letters(14.5, weight=685, width=81, size=35, open=538, gap=0.04)
# Where his names start at most and where they end, also without a position and a
# number; and the middle of those two.
NAMES_START = 560
NAMES_END = 738
NAMES_END_ALONE = 782
POSITION = 769
POSITION_ROOM = 42
# The feet of two lines, and of a single one.
LINES = (-26.5, -7.5)
SINGLE_LINE = (-17,)
# How far the end of the tab is from its place as it slides out. That end cuts off the
# tab at first, which is this far from its own place, with what is written on it.
PLAYER_END: Table = (
    (0, 246),
    (0.033, 246),
    (0.067, 194),
    (0.1, 113),
    (0.133, 68),
    (0.167, 47),
    (0.2, 37),
    (0.234, 29),
    (0.267, 23),
    (0.3, 18),
    (0.334, 14),
    (0.367, 11),
    (0.4, 8),
    (0.434, 6),
    (0.467, 5),
    (0.5, 3.4),
    (0.534, 2.3),
    (0.567, 1.3),
    (0.634, 0.5),
    (0.7, 0),
)
PLAYER_SLIDES: Table = (
    (0.033, 220),
    (0.067, 150),
    (0.1, 87),
    (0.133, 54),
    (0.167, 42),
    (0.2, 33),
    (0.234, 26),
    (0.267, 21),
    (0.3, 16),
    (0.334, 13),
    (0.367, 10),
    (0.4, 7.5),
    (0.434, 6),
    (0.467, 4),
    (0.5, 3),
    (0.534, 2),
    (0.567, 1),
    (0.634, 0.5),
    (0.7, 0),
)

# The half of a team: its first and last column and its foot, with its edges.
HALF = (554, 814)
HALF_FOOT = 117
# The bar gets darker toward its foot, but this yellow is the same all over: how much
# lighter than the bar it is in each row.
HALF_LIGHTER: Table = ((0, 0.96), (36, 1), (54, 1.06), (72, 1.1), (114, 1.12))
# It is wiped by an arrow's point, in the middle row, and each row further up or down is
# so much behind it. How far out the point is, from the middle of the bar.
MIDDLE_ROW = 56.5
LEAN = 0.5
WIPES: Table = (
    (0, 146),
    (0.033, 190.5),
    (0.067, 226),
    (0.1, 254),
    (0.133, 278.7),
    (0.167, 300),
    (0.2, 320),
    (0.234, 337),
    (0.267, 352),
    (0.3, 366),
    (0.334, 376.5),
    (0.367, 384.5),
    (0.4, 392.5),
    (0.434, 399),
    (0.467, 404.5),
    (0.5, 410),
    (0.534, 414.5),
    (0.567, 418.5),
    (0.6, 422),
    (0.667, 427.5),
    (0.767, 439),
)
# Behind the point, yellow light is on all of it. It goes in bands with the shape of the
# point, one after the other: where the first ends, and how wide the others are.
GLOW: Color = (250, 222, 3)
GLOW_MOST: Color = (252, 246, 255)
FIRST_BAND = 178
BAND = 50.2
BANDS = 6
# At its inner edge each has a light line: how much stronger that is at most, and how
# much of that there is so far out.
BAND_LINE = 0.13
BAND_LINES: Table = ((1, 1), (3, 0.7), (5.5, 0))
# How strong the light gets, when the first band is without any, how much later each
# next one is, and how fast they fade, in a second.
GLOWS: Table = (
    (0.067, 0),
    (0.1, 0.19),
    (0.133, 0.38),
    (0.167, 0.575),
    (0.2, 0.765),
    (0.234, 0.915),
)
GLOW_GONE = 0.447
GLOW_STEP = 0.1
GLOW_FADES = 2.76
# The same when the half is wiped back. The light is there from the start.
BACK_AFTER = 0.267
BACK_MOST = 0.8
BACK_GONE = 0.215
BACK_FADES = 2.88


def paint(picture: np.ndarray, stage: Stage) -> np.ndarray:
    """Return the bar with the flag on it."""
    if stage.times.flag <= 0:
        return picture
    board = Board(picture, stage)
    _wipe_team(board, stage)
    _lay_name(board, stage)
    _lay_player(board, stage)
    _paint_box(board, stage)
    return board.done()


def _paint_box(board: Board, stage: Stage) -> None:
    """Paint the yellow box with FLAG over the down."""
    since, leaves = stage.times.flag - SEAM_AFTER, stage.times.leaves
    inner, outer = at(OPENS, since - PICTURE), at(OPENS, since)
    solid, apart = at(FLAG_COMES, since), at(FLAG_SPREADS, since)
    if leaves is not None:
        inner = min(inner, at(CLOSES, leaves))
        outer = min(outer, at(CLOSES, leaves - PICTURE))
        solid *= at(FLAG_GOES, leaves)
        apart += at(FLAG_PARTS, leaves)
    elif outer < BOX_ENDS:
        _close_down(board, stage)
    if outer <= 0:
        return
    _open_box(board, inner, outer, since)
    limits = CBS_MIDDLE - inner, BOX[1], CBS_MIDDLE + inner, BOX[3]
    if not apart:
        word = write(board.scale, "FLAG", FLAG_LETTERS, FLAG_PLACE, BLACK)
        board.lay(word, opacity=solid, inside=limits)
        return
    for number, letter in enumerate(_flag_letters(board.scale)):
        right = apart * (number - FLAG_STAYS)
        board.lay(letter, right=right, opacity=solid, inside=limits)


def _open_box(board: Board, inner: float, outer: float, since: float) -> None:
    """Paint the yellow as far out from the middle as this, and the seam around it.

    A ring of light runs over it, which is there this long after the seam opens.
    """
    left, top, right, foot = BOX
    # One more, so that the smooth edge of the last one is there.
    here = board.part(left - 1, top, right + 1, foot + 1)
    box, pixel = board.picture[here], 1 / board.scale
    down, across = _find_places(board, here)
    beyond = across - CBS_MIDDLE
    yellow = np.empty_like(box)
    yellow[:] = (*YELLOW, 255)
    light = np.array((*LIGHT, 255), np.float32)
    line = LIGHT_SOLID * find_between(down, top, top + LIGHT_ROWS, pixel)
    yellow += (light - yellow) * line[:, None, None]
    ring = np.minimum(find_ring(np.abs(beyond), down, since, pixel) / ENOUGH_LIGHT, 1)
    if ring.any():
        bright = np.array((*BRIGHT, 255), np.float32)
        yellow += (bright - yellow) * ring[..., None]
    rows = find_between(down, top, foot, pixel)[:, None]
    ends = find_between(across, left, right, pixel)
    seam = np.array((*SEAM, 255), np.float32)
    for edge, color in ((outer, seam), (inner, yellow)):
        share = rows * np.minimum(find_between(beyond, -edge, edge, pixel), ends)
        box += (color - box) * share[..., None]


def _find_places(
    board: Board, here: tuple[slice, slice]
) -> tuple[np.ndarray, np.ndarray]:
    """Return where the middles of these rows and columns are on the plate."""
    rows, columns = (np.arange(each.start, each.stop) + 0.5 for each in here)
    return (rows - board.above) / board.scale, columns / board.scale


@lru_cache(maxsize=4)
def _flag_letters(scale: float) -> tuple[Patch, ...]:
    """Return the letters of FLAG, each by itself so that they can move apart."""
    middle, foot = FLAG_PLACE
    start = middle - text_width("FLAG", FLAG_LETTERS) / 2
    gap = FLAG_LETTERS.gap * FLAG_LETTERS.height
    before = [text_width("FLAG"[:number], FLAG_LETTERS) + gap for number in (1, 2, 3)]
    return tuple(
        write(scale, letter, FLAG_LETTERS, (start + place, foot), BLACK, before=0)
        for letter, place in zip("FLAG", (0, *before), strict=True)
    )


def _close_down(board: Board, stage: Stage) -> None:
    """Fade the old down in its box, and begin to close that from its ends.

    CBS's own logo, which is there on a kickoff, stays until the yellow is over it.
    """
    seconds, scale = stage.times.flag, board.scale
    here = board.part(*stage.bar.down_box[0], *stage.bar.down_box[2])
    box = board.picture[here]
    if not box.size or shows_picture(stage.bar, stage.display):
        return
    empty = _cut(board, stage.layers.empty, here)
    # Whatever is there, also in the middle of a change to another down.
    text, wider = box - empty, at(OLD_WIDER, seconds)
    if wider > 1:
        middle = CBS_MIDDLE * scale - here[1].start
        way = np.array([[wider, 0, middle * (1 - wider)], [0, 1, 0]], np.float32)
        text = cv2.warpAffine(text, way, (text.shape[1], text.shape[0]))
    box[:] = (empty + text * at(OLD_TEXT, seconds)).clip(0, 255)
    since = seconds - OLD_CLOSES_AFTER
    beyond = _find_places(board, here)[1] - CBS_MIDDLE
    for edge, color in (
        (at(CLOSES, since), box[..., :3] * (SEAM[0] / YELLOW[0])),
        (at(CLOSES, since - PICTURE), np.array(GONE, np.float32)),
    ):
        outside = (1 - find_between(beyond, -edge, edge, 1 / scale))[:, None]
        box[..., :3] += (color - box[..., :3]) * outside


def _cut(board: Board, other: np.ndarray, here: tuple[slice, slice]) -> np.ndarray:
    """Return the same part of another picture of the bar, by how far it is up."""
    missing = board.size[0] - len(other)
    rows = slice(here[0].start - missing, here[0].stop - missing)
    return other[rows, here[1]].astype(np.float32)


def _lay_name(board: Board, stage: Stage) -> None:
    """Lay the tab with the name of the penalty above the box."""
    seconds, leaves = stage.times.name, stage.times.leaves
    if seconds is None:
        return
    sunk = 0 if leaves is None else at(SINKS, leaves)
    rises = at(NAME_RISES, seconds)
    down = max(rises, sunk)
    left, top, right = NAME_TAB
    inside = left, top - 1, right, 0
    # In steps, as each of them has to be drawn.
    tab = _name_tab(board.scale, round(at(NAME_LINE, seconds) * 2) / 2)
    if leaves is not None and leaves < BEHIND_SINKS[-1][0]:
        behind = max(rises, at(BEHIND_SINKS, leaves))
        if behind < down:
            _lay_behind(board, stage, tab, down, behind)
    if leaves is not None and leaves >= SINKS[-1][0]:
        return
    board.lay(tab, down=down, inside=inside)
    name = stage.penalty.name.upper()
    text = write(board.scale, name, NAME_LETTERS, NAME_PLACE, BLACK, room=NAME_ROOM)
    board.lay(text, down=max(at(NAME_TEXT_RISES, seconds), sunk - LAGS), inside=inside)


@lru_cache(maxsize=16)
def _name_tab(scale: float, thick: float) -> Patch:
    """Return the tab of the name with a line around it that is this thick."""
    left, top, right = NAME_TAB
    corners = (left, top), (right, 2 * ROUND)
    color = fill(scale, corners, NAME_COLOR, radius=ROUND, opacity=NAME_SOLID)
    return _join([color, _line(scale, corners, thick, 1)])


def _lay_behind(
    board: Board, stage: Stage, tab: Patch, down: float, behind: float
) -> None:
    """Lay the black tab that is seen over the others when they go, this far down.

    It does not shine through the one with the name, which is further down.
    """
    times = stage.times
    left, top, right = NAME_TAB
    if times.player is not None and stage.penalty.against_away is not None:
        end = PLAYER_TAB[2] - at(PLAYER_END, times.player)
        if stage.penalty.against_away:
            left = min(left, _mirror(end))
        else:
            right = max(right, end)
    rows, columns = board.size
    place = tab.left, tab.top + board.above + down * board.scale
    way = np.array([[1, 0, place[0]], [0, 1, place[1]]], np.float32)
    over = cv2.warpAffine(tab.pixels[..., 3], way, (columns, rows))
    free = 1 - np.minimum(over / (255 * NAME_SOLID), 1)
    black = fill(board.scale, ((left, top), (right, 2 * ROUND)), BEHIND, radius=ROUND)
    inside = left, top, right, min(top + down + ROUND, 0)
    solid = at(BEHIND_SOLID, times.leaves or 0)
    board.lay(black, down=behind, opacity=solid, inside=inside, mask=free)


def _lay_player(board: Board, stage: Stage) -> None:
    """Lay the tab with the player above the half of his team."""
    away, times = stage.penalty.against_away, stage.times
    leaves = times.leaves or 0
    if times.player is None or away is None or leaves >= SINKS[-1][0]:
        return
    down = max(at(SINKS, leaves) - LAGS, 0)
    slides = at(PLAYER_SLIDES, times.player)
    left, top, right = PLAYER_TAB
    start, end = PLAYER_FROM, right - at(PLAYER_END, times.player) + 0.5
    if end <= start:
        return
    if away:
        left, right = _mirror(right), _mirror(left)
        start, end = _mirror(end), _mirror(start)
    board.lay(
        _player_tab(board.scale, _find_color(stage), stage.penalty, left, right),
        right=slides if away else -slides,
        down=down,
        inside=(start, top - 1, end, 0),
    )


def _find_color(stage: Stage) -> Color:
    """Return the color that the guilty team has on the bar."""
    display = stage.display
    city, nickname = display.home_name, display.home_nickname
    if stage.penalty.against_away:
        city, nickname = display.away_name, display.away_nickname
    return team_color(stage.bar, find_team(city, nickname), stage.art)


@lru_cache(maxsize=4)
def _player_tab(
    scale: float, color: Color, penalty: Penalty, left: float, right: float
) -> Patch:
    """Return the tab between these columns in this color, with the player on it."""
    red, green, blue = (round(each * PLAYER_DARKER) for each in color)
    corners = (left, PLAYER_TAB[1]), (right, 2 * ROUND)
    tab = [fill(scale, corners, (red, green, blue), radius=ROUND)]
    if penalty.position or penalty.number is not None:
        # The same tab once more, but only its end.
        whole = fill(scale, corners, color, radius=ROUND)
        parts = _mirror(PLAYER_PARTS) if penalty.against_away else PLAYER_PARTS
        column = round(parts * scale) - whole.left
        first, second = (0, column) if penalty.against_away else (column, None)
        pixels = whole.pixels[:, first:second]
        tab.append(Patch(pixels, whole.left + first, whole.top))
    line = _line(scale, corners, *PLAYER_LINE)
    return _join([*tab, line, *_player_texts(scale, penalty)])


def _player_texts(scale: float, penalty: Penalty) -> list[Patch]:
    """Return what is known of the player, as it is written on his tab."""
    away = bool(penalty.against_away)
    number = "" if penalty.number is None else str(penalty.number)
    beside = [each.upper() for each in (penalty.position, number) if each]
    names = [each.upper() for each in (penalty.first_name, penalty.last_name) if each]
    end = NAMES_END if beside else NAMES_END_ALONE
    # His names end there, or start there above the visitors.
    lines = [(*line, end, 0 if away else 1, end - NAMES_START) for line in _rows(names)]
    lines += [(*line, POSITION, 0.5, POSITION_ROOM) for line in _rows(beside)]
    return [
        write(
            scale,
            text,
            PLAYER_LETTERS,
            (_mirror(x) if away else x, foot),
            WHITE,
            before=before,
            room=room,
        )
        for text, foot, x, before, room in lines
    ]


def _rows(texts: list[str]) -> list[tuple[str, float]]:
    """Return each text with its foot: a single one is in the middle of the tab."""
    feet = LINES if len(texts) > 1 else SINGLE_LINE
    return list(zip(texts, feet, strict=False))


def _join(patches: list[Patch]) -> Patch:
    """Return patches in one, each laid on those before it."""
    left = min(each.left for each in patches)
    top = min(each.top for each in patches)
    right = max(each.left + each.pixels.shape[1] for each in patches)
    foot = max(each.top + each.pixels.shape[0] for each in patches)
    joined = np.zeros((foot - top, right - left, 4), np.float32)
    for each in patches:
        high, wide = each.pixels.shape[:2]
        y, x = each.top - top, each.left - left
        below = joined[y : y + high, x : x + wide]
        share = each.pixels[..., 3:] / 255
        solid = each.pixels[..., 3:] + below[..., 3:] * (1 - share)
        colors = each.pixels[..., :3] * each.pixels[..., 3:]
        colors += below[..., :3] * below[..., 3:] * (1 - share)
        below[..., :3] = colors / np.maximum(solid, 1e-3)
        below[..., 3:] = solid
    return Patch(joined, left, top)


def _mirror(x: float) -> float:
    """Return the same place on the other side of the bar."""
    return 2 * CBS_MIDDLE - x


@lru_cache(maxsize=16)
def _line(
    scale: float, corners: tuple[Point, Point], thick: float, opacity: float
) -> Patch:
    """Return the line around a tab, which fades on its sides down to the bar."""
    (left, top), (right, foot) = corners
    solid = fill(scale, corners, LINE, radius=ROUND)
    high, wide = solid.pixels.shape[:2]
    inner = Image.new("L", (wide * FINER, high * FINER))
    large = scale * FINER
    x0, x1 = (x - solid.left / scale for x in (left + thick, right - thick))
    y0 = top + 0.65 * thick + 0.7 - solid.top / scale
    if x0 < x1:
        # It has no lower end here.
        box = x0 * large, y0 * large, x1 * large, (foot - top) * 2 * large
        radius = max(ROUND - thick, 1) * large
        ImageDraw.Draw(inner).rounded_rectangle(box, radius, fill=255)
    around = 1 - np.asarray(inner.reduce(FINER), np.float32) / 255
    rows = (np.arange(high) + 0.5 + solid.top) / scale
    fades = np.interp(rows, (top + ROUND, 0), (1, 0))[:, None]
    pixels = solid.pixels.copy()
    pixels[..., 3] *= (around * fades * opacity).astype(np.float32)
    return Patch(pixels, solid.left, solid.top)


def _wipe_team(board: Board, stage: Stage) -> None:
    """Wipe the half of the guilty team yellow, or back to its own colors."""
    seconds, away = stage.times.team, stage.penalty.against_away
    if seconds is None or away is None or stage.tinted is None:
        return
    left, right = (_mirror(HALF[1]), _mirror(HALF[0])) if away else HALF
    here = board.part(left, 0, right, HALF_FOOT)
    half, scale = board.picture[here], board.scale
    if not half.size:
        return
    out = _find_out(scale, here[1].start, half.shape[:2])
    own = half.copy()
    yellow = _cut(board, stage.tinted, here)
    down = _find_places(board, here)[0]
    lighter = along(HALF_LIGHTER, down).astype(np.float32)
    yellow[..., :3] *= lighter[:, None, None]
    light = at(GLOWS, seconds)
    bands = _find_bands(seconds - GLOW_GONE, GLOW_FADES, light)
    _wipe(half, yellow, bands, out, seconds, scale)
    if stage.times.leaves is not None and stage.times.leaves > BACK_AFTER:
        back = stage.times.leaves - BACK_AFTER
        bands = _find_bands(back - BACK_GONE, BACK_FADES, BACK_MOST)
        _wipe(half, own, bands, out, back, scale)


def _find_bands(since: float, fades: float, most: float) -> list[float]:
    """Return how strong the light is in each band, this long after the first went."""
    left = (number * GLOW_STEP - since for number in range(BANDS))
    return [min(max(each * fades, 0), most) for each in left]


@lru_cache(maxsize=4)
def _find_out(scale: float, left: int, shape: tuple[int, int]) -> np.ndarray:
    """Return where the arrow's point is when it reaches each pixel of a half."""
    rows, columns = (np.arange(size, dtype=np.float32) + 0.5 for size in shape)
    across = np.abs((columns + left) / scale - CBS_MIDDLE)
    down = np.abs(rows / scale - MIDDLE_ROW)
    return across + LEAN * down[:, None]


def _find_light(bands: list[float], scale: float) -> Table:
    """Return how strong the light is by how far out it is, with lines in between."""
    # As soft as a pixel, but not wider than a part of the band.
    soft = min(0.5 / scale, BAND / 4)
    table: list[tuple[float, float]] = []
    for number, (inner, outer) in enumerate(pairwise(bands)):
        edge = FIRST_BAND + number * BAND
        line = min(outer, BAND_LINE)
        table.append((edge - soft, inner))
        table += [(edge + soft + far, outer + line * part) for far, part in BAND_LINES]
    return tuple(table)


def _wipe(
    half: np.ndarray,
    other: np.ndarray,
    bands: list[float],
    out: np.ndarray,
    seconds: float,
    scale: float,
) -> None:
    """Show another picture of a half, with light on it, where the point has been."""
    # Each color by itself, which is much faster.
    colors = [other[..., number] for number in range(4)]
    if any(bands):
        light = along(_find_light(bands, scale), out).astype(np.float32)
        colors = [*_light_up(colors[:3], light), colors[3]]
    share = np.clip((at(WIPES, seconds) - out) * scale + 0.5, 0, 1)
    for number, color in enumerate(colors):
        there = half[..., number]
        there += (color - there) * share


def _light_up(colors: list[np.ndarray], light: np.ndarray) -> list[np.ndarray]:
    """Return the red, green and blue with this much of the yellow light on them.

    It takes the blue of a color away, as it would be white instead of yellow. What is
    white or gray keeps it, such as the score.
    """
    red, green, blue = colors
    least = np.minimum(np.minimum(red, green), blue)
    most = np.maximum(np.maximum(red, green), blue)
    tint = np.minimum(2 - 2 * least / np.maximum(most, 1), 1)
    lit = [red, green, blue * (1 - light * tint)]
    return [
        np.minimum(one + light * more, np.maximum(color, limit))
        for color, one, more, limit in zip(colors, lit, GLOW, GLOW_MOST, strict=True)
    ]


FLAG = Flag(
    paint,
    rise=52,
    flag=1.2,
    name=0.87,
    team=0.95,
    player=0.7,
    leaves=1.05,
    team_after=0.47,
    player_after=0.47,
    guilty=SideLook(color=YELLOW, ink=BLACK, gray=True, lighter=1.25),
)
