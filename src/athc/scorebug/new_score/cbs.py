"""CBS's new score.

An arrow's point of light runs over the team's half, from the clock to its outer end.
The old points fade into how many were scored, and the logo is cut up by more arrows and
turns into the team's short name. Arrows fly on out of the bar. Then the number rolls up
and the new points roll in, and at last the logo comes back.
"""

from functools import lru_cache

import cv2
import numpy as np

from athc.scorebug.bars import FLEX_HEAVY, Part, Words, bar_rows, paint_sides
from athc.scorebug.changes import (
    CBS_MIDDLE,
    Place,
    Table,
    along,
    at,
    find_between,
    moved,
)
from athc.scorebug.new_score.parts import ScoreChange, Stage
from athc.scorebug.penalty.cbs import (
    GLOW_FADES,
    HALF,
    LEAN,
    MIDDLE_ROW,
    find_bands,
    find_light,
    find_out,
)
from athc.scorebug.teams import Color, find_team

# The tables count from a little earlier, as the light cannot be seen at first.
START = 0.067
LASTS = 2.333

# How solid the old points are. All that slides does so outward, from the clock to the
# end of the bar, or inward if it is below 0.
OLD_FADES: Table = (
    (0.167, 1),
    (0.2, 0.87),
    (0.233, 0.77),
    (0.267, 0.65),
    (0.3, 0.54),
    (0.333, 0.43),
    (0.367, 0.31),
    (0.4, 0.2),
    (0.433, 0.09),
    (0.467, 0),
)
OLD_SLIDES: Table = (
    (0.133, 0),
    (0.167, 1),
    (0.2, 3.1),
    (0.233, 6.3),
    (0.267, 10.3),
    (0.3, 15.1),
    (0.333, 19.7),
    (0.367, 24.9),
    (0.4, 29.5),
    (0.467, 38),
)
# How many points were scored: the plus and the number each have a place of their own.
# The plus is smaller than the plus of the points would be, and higher up.
PLUS_HEIGHT = 49
PLUS_MIDDLES = {True: (183.5, 34.5), False: (575.5, 34.5)}
NUMBER_MIDDLES = {True: 225, False: 620.5}
NUMBER_HIGHER = 1
GAINED_SLIDES: Table = (
    (0.3, -38),
    (0.333, -30),
    (0.367, -22),
    (0.4, -15),
    (0.433, -10.5),
    (0.467, -7.5),
    (0.5, -5.2),
    (0.533, -3.8),
    (0.567, -2.5),
    (0.6, -1.7),
    (0.633, -1),
    (0.667, -0.5),
    (0.7, -0.2),
    (0.767, 0),
)
PLUS_COMES: Table = (
    (0.267, 0),
    (0.3, 0.08),
    (0.333, 0.16),
    (0.367, 0.25),
    (0.4, 0.35),
    (0.433, 0.46),
    (0.467, 0.61),
    (0.5, 0.72),
    (0.533, 0.8),
    (0.567, 0.89),
    (0.6, 1),
)
NUMBER_COMES: Table = (
    (0.333, 0),
    (0.367, 0.1),
    (0.4, 0.2),
    (0.433, 0.33),
    (0.467, 0.46),
    (0.5, 0.6),
    (0.533, 0.73),
    (0.567, 0.86),
    (0.6, 0.95),
    (0.633, 1),
)
# How far up it is as it rolls out, and how far down the new points are.
GAINED_RISES: Table = (
    (0.8, 0),
    (0.833, 0.2),
    (0.867, 0.4),
    (0.9, 0.7),
    (0.933, 1.1),
    (0.967, 1.9),
    (1, 2.6),
    (1.033, 3.6),
    (1.067, 4.7),
    (1.1, 6.4),
    (1.133, 8.5),
    (1.167, 11.1),
    (1.2, 14.6),
    (1.233, 20.5),
    (1.267, 29.5),
    (1.3, 67),
    (1.333, 90),
)
NEW_RISES: Table = (
    (1.133, 97),
    (1.167, 93),
    (1.2, 88),
    (1.233, 80),
    (1.267, 62),
    (1.3, 33.5),
    (1.333, 20.5),
    (1.367, 14.2),
    (1.4, 10.4),
    (1.433, 7.9),
    (1.467, 5.9),
    (1.5, 4.3),
    (1.533, 3.2),
    (1.567, 2.2),
    (1.6, 1.4),
    (1.633, 0.9),
    (1.667, 0.5),
    (1.7, 0.2),
    (1.767, 0),
)
NEW_COMES: Table = (
    (1.133, 0),
    (1.167, 0.1),
    (1.2, 0.2),
    (1.233, 0.3),
    (1.267, 0.41),
    (1.3, 0.51),
    (1.333, 0.62),
    (1.367, 0.72),
    (1.4, 0.82),
    (1.433, 0.93),
    (1.467, 1),
)

# The team's short name, where the logo was.
NAMES = {
    is_away: Words((x, 50), 44, room=126, font=FLEX_HEAVY, closer=0.03)
    for is_away, x in ((True, 74), (False, 740.5))
}
# The soft light around its letters: how wide, and how strong.
NAME_GLOW = (4, 1)
NAME_SLIDES: Table = (
    (0.467, -29),
    (0.5, -24),
    (0.533, -19.4),
    (0.567, -15.7),
    (0.6, -12),
    (0.633, -8.8),
    (0.667, -6.4),
    (0.7, -4.8),
    (0.733, -3.8),
    (0.767, -3.2),
    (0.833, -2.3),
    (0.9, -1.7),
    (1, -1.1),
    (1.1, -0.7),
    (1.233, -0.3),
    (1.4, 0),
    (1.667, 0),
    (1.7, 0.3),
    (1.733, 0.9),
    (1.767, 2),
    (1.8, 4),
    (1.833, 7),
    (1.867, 11.5),
    (1.9, 17.5),
    (1.933, 26),
    (1.967, 36),
    (2, 48),
)
NAME_GOES: Table = (
    (1.667, 1),
    (1.7, 0.99),
    (1.733, 0.97),
    (1.767, 0.91),
    (1.8, 0.84),
    (1.833, 0.76),
    (1.867, 0.66),
    (1.9, 0.55),
    (1.933, 0.42),
    (1.967, 0.24),
    (2, 0.07),
    (2.033, 0),
)
# The logo slides out with the old points, and settles in its place after it came back.
LOGO_SLIDES: Table = (
    (0.167, 0),
    (0.2, 0.4),
    (0.233, 1),
    (0.267, 1.7),
    (0.3, 2.7),
    (0.333, 4.1),
    (0.367, 5.9),
    (0.4, 8.2),
    (0.433, 11.5),
    (0.467, 15.5),
    (0.5, 20),
    (0.533, 25),
)
LOGO_SETTLES: Table = (
    (1.867, -18),
    (1.9, -15),
    (1.933, -12.1),
    (1.967, -10.2),
    (2, -6.6),
    (2.033, -4.5),
    (2.067, -3.6),
    (2.1, -2.6),
    (2.133, -2.1),
    (2.167, -1.8),
    (2.2, -1.5),
    (2.233, -1.1),
    (2.267, -0.7),
    (2.3, -0.4),
    (2.333, -0.3),
    (2.4, 0),
)

# What is seen of the logo and the name, in pieces with the shape of an arrow's point.
# Each is between its inner and its outer edge. An edge is where the point is, from the
# middle of the bar, in the middle row; each row further up or down is further behind.
# This far out the whole half is past.
ALL = 445
type Piece = tuple[Table, Table]
LOGO_GONE: tuple[Piece, ...] = (
    (
        (
            (0.367, 262),
            (0.4, 313),
            (0.433, 366),
            (0.467, 385),
            (0.5, 400),
            (0.533, 420),
            (0.567, ALL),
        ),
        ((0, ALL),),
    ),
    (
        ((0.4, 312), (0.433, 335), (0.467, 363), (0.5, 374), (0.533, 383)),
        ((0.4, 312), (0.433, 363), (0.467, 378), (0.5, 382), (0.533, 383)),
    ),
    (
        ((0.367, 262), (0.4, 285), (0.433, 311), (0.467, 330)),
        ((0.367, 262), (0.4, 309), (0.433, 323), (0.467, 330)),
    ),
)
NAME_COMES: tuple[Piece, ...] = (
    (
        ((0, 0),),
        (
            (0.4, 228),
            (0.433, 238),
            (0.467, 250),
            (0.5, 288),
            (0.533, 305),
            (0.567, 363),
            (0.6, 374),
            (0.633, 385),
            (0.667, ALL),
        ),
    ),
    (
        ((0.433, 255), (0.467, 258), (0.5, 303), (0.533, 323), (0.567, 363)),
        ((0.433, 255), (0.467, 264), (0.5, 313), (0.533, 333), (0.567, 363)),
    ),
    (
        ((0.5, 345), (0.533, 366), (0.567, 376), (0.6, 384), (0.633, 390)),
        ((0.5, 346), (0.533, 373), (0.567, 400), (0.6, ALL)),
    ),
)
LOGO_COMES: tuple[Piece, ...] = (
    (
        ((0, 0),),
        (
            (1.833, 262),
            (1.867, 275),
            (1.9, 288),
            (1.933, 316),
            (1.967, 359),
            (2, 385),
            (2.033, ALL),
        ),
    ),
    (
        ((1.867, 300), (1.9, 308), (1.933, 324), (1.967, 359)),
        ((1.867, 300), (1.9, 316), (1.933, 337), (1.967, 359)),
    ),
    (
        ((1.9, 345), (1.933, 363), (1.967, 365), (2, 388)),
        ((1.9, 346), (1.933, 367), (1.967, ALL)),
    ),
)
# The logo is not there in between.
LOGO_AWAY = (0.567, 1.867)

# How far out the light's point is, and how strong the light gets behind it, when the
# first of its bands is without any.
WIPES: Table = (
    (0.067, 205),
    (0.1, 240),
    (0.133, 268),
    (0.167, 292),
    (0.2, 313),
    (0.233, 333),
    (0.267, 348),
    (0.3, 361),
    (0.333, 374),
    (0.367, 387),
    (0.4, 396),
    (0.433, 404),
    (0.467, 411),
    (0.5, 417),
    (0.533, 421),
    (0.567, 425),
    (0.6, 428),
    (0.667, 436),
    (0.733, ALL),
)
LIGHTS: Table = (
    (0.067, 0),
    (0.1, 0.21),
    (0.133, 0.38),
    (0.167, 0.55),
    (0.2, 0.74),
    (0.233, 0.9),
)
LIGHT_GONE = 0.487
LIGHT_OVER = 1.05
# It makes the team's color that much stronger, up to this.
BRIGHTEST = 246

# The arrows that fly out of the bar. For each: when, how far out its point is, and how
# wide its line in the team's color and the black one behind that are.
type Arrow = tuple[tuple[float, float, float, float], ...]
BEYOND = 200
ARROW_BLACK: Color = (4, 6, 8)
# Where they fade at their ends: rows of the bar.
ARROW_ROWS: Table = ((0, 0), (4, 1), (109, 1), (114, 0))
ARROWS: tuple[Arrow, ...] = (
    (
        (0.5, 5, 0, 0),
        (0.533, 10.6, 0, 1.6),
        (0.567, 19.5, 0, 5),
        (0.6, 26, 8, 0),
        (0.633, 33, 6, 10),
        (0.667, 39, 8, 10),
        (0.7, 46, 0, 11),
        (0.733, 57, 4, 7),
        (0.767, 56, 2, 5),
        (0.8, 53, 0, 4),
        (0.833, 51, 0, 0),
    ),
    (
        (0.533, 48, 0, 0),
        (0.567, 54, 0, 1.2),
        (0.6, 59, 0, 3),
        (0.633, 63, 5, 1),
        (0.667, 67, 6, 5),
        (0.7, 71, 3, 5),
        (0.733, 79, 5, 6),
        (0.767, 83, 0, 10),
        (0.8, 85, 0, 5),
        (0.833, 94, 2, 7),
        (0.867, 90, 0, 5),
        (0.9, 88, 0, 1),
        (0.933, 87, 0, 0),
    ),
    (
        (0.567, 90, 0, 0),
        (0.6, 94, 0, 1.2),
        (0.633, 98, 0, 1.8),
        (0.667, 99, 4, 0),
        (0.7, 102, 1, 3),
        (0.733, 105, 3, 3),
        (0.767, 109, 2, 5),
        (0.8, 113, 4, 5),
        (0.833, 117, 0, 7),
        (0.867, 119, 0, 5),
        (0.9, 125, 2, 3),
        (0.933, 130, 3, 6),
        (0.967, 128, 0, 4),
        (1, 125, 0, 2.8),
        (1.033, 124, 0, 1),
        (1.067, 123, 0, 0),
    ),
    (
        (0.633, 2, 0, 0),
        (0.667, 9, 2, 6),
        (0.7, 18, 3, 5),
        (0.733, 14, 0, 3),
        (0.767, 12, 0, 0),
    ),
    (
        (0.633, 131, 0, 0),
        (0.667, 135, 0, 1.2),
        (0.7, 136, 0.8, 0),
        (0.733, 138, 0, 2),
        (0.767, 140, 1, 2),
        (0.8, 142, 1, 3),
        (0.833, 144, 0, 3),
        (0.867, 145, 1, 3),
        (0.9, 150, 2, 3),
        (0.933, 152, 1, 5),
        (0.967, 154, 0, 5),
        (1, 157, 0, 3.4),
        (1.033, 158, 0, 1.4),
        (1.067, 159, 0, 0),
    ),
    (
        (0.733, 172, 0, 0),
        (0.767, 173, 0, 0.8),
        (0.8, 174, 0, 1.4),
        (0.867, 177, 0, 1.6),
        (0.933, 179, 1.2, 0.4),
        (0.967, 182, 0, 2),
        (1, 182, 0, 3),
        (1.033, 184, 0, 3.4),
        (1.1, 188, 0, 3.4),
        (1.133, 190, 0, 3),
        (1.167, 191, 0, 1.6),
        (1.2, 192, 0, 0),
    ),
    (
        (0.933, 171, 0, 0),
        (0.967, 171, 1.2, 0),
        (1, 171, 2.4, 0),
        (1.033, 168, 2, 2),
        (1.067, 167, 1, 3.4),
        (1.1, 163, 1, 3.4),
        (1.133, 161, 0, 3),
        (1.167, 159, 0, 1.2),
        (1.2, 158, 0, 0),
    ),
)


def paint(picture: np.ndarray, stage: Stage) -> np.ndarray:
    """Return the bar with the score on its way to the new one."""
    here = _find_half(stage)
    seconds, scale = stage.seconds + START, stage.scale
    bare = stage.without(Part.POINTS, Part.EMBLEM)[here][..., :3].astype(np.float32)
    if not bare.size:
        return picture.copy()
    half = bare.copy()
    _lay_points(half, stage, here, seconds)
    out = find_out(scale, here[1].start, half.shape[:2])
    if seconds < LIGHT_OVER:
        _light_up(half, bare, out, seconds, scale)
    _lay_logo(half, stage, here, out, seconds)
    _lay_name(half, stage, here, out, seconds)
    painted = picture.copy()
    # This rounds and cuts off as well.
    painted[here][..., :3] = cv2.convertScaleAbs(half.clip(0))
    return painted


def _find_half(stage: Stage) -> Place:
    """Return the place of the half of the team that scored."""
    left, right = HALF
    if stage.is_away:
        left, right = 2 * CBS_MIDDLE - right, 2 * CBS_MIDDLE - left
    columns = slice(round(left * stage.scale), round(right * stage.scale))
    return slice(0, bar_rows(stage.bar, stage.width)), columns


def _lay_points(half: np.ndarray, stage: Stage, here: Place, seconds: float) -> None:
    """Lay the old points, those that were scored and the new ones on the half."""
    old, new = stage.text(str(stage.old)), stage.text(str(stage.new))
    _lay_text(
        half, stage, old[here], at(OLD_FADES, seconds), right=at(OLD_SLIDES, seconds)
    )
    score = stage.side.score
    plus = Words(PLUS_MIDDLES[stage.is_away], PLUS_HEIGHT, color=score.color)
    place = NUMBER_MIDDLES[stage.is_away], score.middle[1] - NUMBER_HIGHER
    number = Words(place, score.height, color=score.color)
    slides, rises = at(GAINED_SLIDES, seconds), at(GAINED_RISES, seconds)
    for text, words, comes in (
        ("+", plus, PLUS_COMES),
        (str(stage.gained), number, NUMBER_COMES),
    ):
        # All of them are drawn for the first picture, so that no later one waits.
        layer = stage.text(text, words)[here]
        solid = at(comes, seconds) if rises < GAINED_RISES[-1][1] else 0
        _lay_text(half, stage, layer, solid, right=slides, down=-rises)
    solid, rises = at(NEW_COMES, seconds), at(NEW_RISES, seconds)
    _lay_text(half, stage, new[here], solid, down=rises)


def _lay_text(
    half: np.ndarray,
    stage: Stage,
    layer: np.ndarray,
    solid: float,
    *,
    right: float = 0,
    down: float = 0,
) -> None:
    """Lay a text this far outward and down from its place on the half."""
    if not solid:
        return
    _mix(half, layer[0, 0, :3], _move(stage, layer[..., 3], right, down) * solid)


def _move(stage: Stage, shape: np.ndarray, outward: float, down: float) -> np.ndarray:
    """Return how much of each pixel a text covers once it is moved."""
    shape = shape.astype(np.float32) / 255
    if not outward and not down:
        return shape
    right = (-outward if stage.is_away else outward) * stage.scale
    way = np.array([[1, 0, right], [0, 1, down * stage.scale]], np.float32)
    return cv2.warpAffine(shape, way, shape.shape[::-1], flags=cv2.INTER_LINEAR)


def _mix(half: np.ndarray, color: np.ndarray, share: np.ndarray) -> None:
    """Lay a color, or a picture, on this much of each pixel of the half."""
    # Only where there is anything of it, which takes much less time.
    rows, columns = (np.flatnonzero(share.max(axis=axis)) for axis in (1, 0))
    if not len(rows):
        return
    box = slice(rows[0], rows[-1] + 1), slice(columns[0], columns[-1] + 1)
    colors, color = half[box], color.astype(np.float32)
    if color.ndim == 3:
        color = color[box]
    colors += (color - colors) * share[box][..., None].astype(np.float32)


def _light_up(
    half: np.ndarray, bare: np.ndarray, out: np.ndarray, seconds: float, scale: float
) -> None:
    """Lay the light on the half, as far as its point is.

    It is the one of CBS's flag, but in the team's color.
    """
    bands = find_bands(seconds - LIGHT_GONE, GLOW_FADES, at(LIGHTS, seconds))
    light = ((at(WIPES, seconds) - out) * scale + 0.5).clip(0, 1)
    if bands[0] == bands[-1]:
        # The bands cannot be told apart yet.
        light *= bands[0]
    else:
        light *= along(find_light(bands, scale), out).astype(np.float32)
    lit = np.minimum(half + bare * light[..., None], BRIGHTEST)
    np.maximum(half, lit, out=half)


def _find_seen(
    pieces: tuple[Piece, ...], out: np.ndarray, seconds: float, scale: float
) -> np.ndarray:
    """Return how much of each pixel can be seen of something in these pieces."""
    seen = np.zeros_like(out)
    for inner, outer in pieces:
        edges = at(inner, seconds), at(outer, seconds)
        if edges[1] > edges[0]:
            near, far = (((edge - out) * scale + 0.5).clip(0, 1) for edge in edges)
            seen += far - near
    return seen.clip(0, 1)


def _lay_logo(
    half: np.ndarray, stage: Stage, here: Place, out: np.ndarray, seconds: float
) -> None:
    """Lay what there is of the team's helmet or logo on the half."""
    emblem = stage.emblem[here]
    gone, back = LOGO_AWAY
    if gone <= seconds <= back:
        return
    goes = seconds < gone
    slides = at(LOGO_SLIDES if goes else LOGO_SETTLES, seconds) * stage.scale
    layer = moved(emblem, -slides if stage.is_away else slides, 0)
    pieces = LOGO_GONE if goes else LOGO_COMES
    seen = _find_seen(pieces, out, seconds, stage.scale)
    colors, record = layer[..., :3], stage.record
    if record is not None:
        # It is written over the logo.
        written = record[here][..., 3:].astype(np.float32) / 255
        colors = colors + (record[0, 0, :3] - colors) * written
    _mix(half, colors, layer[..., 3] * seen / 255)


def _lay_name(
    half: np.ndarray, stage: Stage, here: Place, out: np.ndarray, seconds: float
) -> None:
    """Lay what there is of the team's short name on the half, with its soft light."""
    team = stage.after
    name, nickname = team.home_name, team.home_nickname
    if stage.is_away:
        name, nickname = team.away_name, team.away_nickname
    # Drawn for the first picture as well.
    layer = stage.text(find_team(name, nickname).short, NAMES[stage.is_away])[here]
    solid = at(NAME_GOES, seconds)
    if seconds <= NAME_COMES[1][0][0][0] or not solid:
        return
    shape = _move(stage, layer[..., 3], at(NAME_SLIDES, seconds), 0)
    soft, strength = NAME_GLOW
    glow = cv2.GaussianBlur(shape, (0, 0), max(soft * stage.scale, 0.1))
    shape = np.maximum(shape, glow * strength) * solid
    if seconds < NAME_COMES[0][1][-1][0]:
        shape *= _find_seen(NAME_COMES, out, seconds, stage.scale)
    _mix(half, layer[0, 0, :3], shape)


def paint_beyond(stage: Stage) -> np.ndarray:
    """Return the arrows beside the bar, next to the team that scored."""
    seconds, scale = stage.seconds + START, stage.scale
    wide, rows = max(round(BEYOND * scale), 1), bar_rows(stage.bar, stage.width)
    beside = np.zeros((rows, wide, 4), np.uint8)
    lines = [_find_lines(arrow, seconds) for arrow in ARROWS]
    if not any(color or black for _, color, black in lines):
        return beside
    place, ends = _find_beyond(scale, rows, wide)
    shares = [np.zeros_like(place), np.zeros_like(place)]
    for point, color, black in lines:
        for share, far, thick in (
            (shares[0], point, color),
            (shares[1], point - color, black),
        ):
            if thick:
                share += find_between(place, far - thick, far, 1 / scale)
    solid = (shares[0] + shares[1]).clip(1e-3, None)
    paints = paint_sides(stage.bar, stage.after, stage.art)
    team = np.array(paints[0 if stage.is_away else 1].color, np.float32)
    black = np.array(ARROW_BLACK, np.float32)
    share = (shares[0] / solid)[..., None]
    beside[..., :3] = np.rint(black + (team - black) * share)
    beside[..., 3] = np.rint(solid.clip(0, 1) * ends * 255)
    return beside[:, ::-1] if stage.is_away else beside


def _find_lines(arrow: Arrow, seconds: float) -> tuple[float, float, float]:
    """Return where the point of an arrow is, and how wide its two lines are."""
    times, *values = zip(*arrow, strict=True)
    if not times[0] < seconds < times[-1]:
        return 0, 0, 0
    point, color, black = (float(np.interp(seconds, times, each)) for each in values)
    return point, color, black


@lru_cache(maxsize=4)
def _find_beyond(scale: float, rows: int, wide: int) -> tuple[np.ndarray, np.ndarray]:
    """Return where an arrow's point is when it reaches each pixel beside the bar.

    And how much of an arrow is there in each row.
    """
    down = (np.arange(rows, dtype=np.float32) + 0.5) / scale
    across = (np.arange(wide, dtype=np.float32) + 0.5) / scale
    place = across + LEAN * np.abs(down - MIDDLE_ROW)[:, None]
    return place.astype(np.float32), along(ARROW_ROWS, down)[:, None]


NEW_SCORE = ScoreChange(
    paint,
    lambda points: LASTS,
    without=(frozenset({Part.POINTS, Part.EMBLEM}),),
    paint_beyond=paint_beyond,
)
