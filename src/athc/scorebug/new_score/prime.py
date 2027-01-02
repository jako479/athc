"""A new score on Prime: slanted stripes cut the old one away and uncover the new one.

The stripes have the plain color of the team. They open at three places and grow from
the middle of the bar outward, while the old points slide the same way, faster and
faster. Then the new points are uncovered the same way, and slide into their place,
slower and slower. At last the light and the dark of the ground come back. The visitors'
side mirrors it. There is no "+3" and no word, whatever was scored.

Measured on 12 scores of three games: touchdowns, a field goal, extra points and a
two-point play. Only a touchdown is different: its new points come later. All places
are those of the home team, on the row in the middle of the points.
"""

from dataclasses import dataclass
from functools import lru_cache
from math import ceil, floor

import numpy as np

from athc.scorebug.bars import Part, paint_sides
from athc.scorebug.changes import Table, along, at, lay, moved
from athc.scorebug.new_score.parts import ScoreChange, Stage

# The plate's width, by which the visitors' side is mirrored.
WIDE = 893
# What of it is painted over: the ground of the points, whose ends are slanted and a
# little round. Where they are on a row; the second is the line beside the logo.
COLUMNS = (580, 742)
ROWS = (7, 86)
INNER: Table = (
    *((8, 611), (18, 608.5), (28, 606), (38, 602.5), (48, 599.5), (58, 595.5)),
    *((68, 590.5), (78, 585.5), (86, 582)),
)
OUTER: Table = (
    *((8, 741), (18, 739), (28, 736), (38, 733), (48, 729), (58, 725)),
    *((68, 720.5), (78, 715), (86, 711)),
)
# How far the stripes lean to the left in each row, and the row of their places.
LEAN = 0.41
MIDDLE_ROW = 46.5
# How much stronger or weaker than the color of the ground that of the stripes is, by
# the strongest part of the color: the light on the ground shows most on dark ones.
STRENGTH: Table = ((45, 0.45), (100, 0.95))

# All times from here on are in pictures of the broadcast, of 30 a second, since the
# first stripe was there. The old points move a little before that.
EARLY = 3
ENDS = 41
# How much later a touchdown has the stripes that uncover the new points. Its old points
# move later as well, and its new ones, but not by as much.
LATER = 5
OLD_LATER = 4
NEW_LATER = 2

# How far the old points are from their place, and the new ones before they get there.
OLD_SLIDES: Table = (
    *((-3, 0), (-2, 0.4), (-1, 1), (0, 1.6), (1, 2.6), (2, 3.7), (3, 5.1), (4, 6.8)),
    *((5, 8.8), (6, 11.2), (7, 14.2), (8, 18), (9, 22.9), (10, 29.6), (11, 38)),
    (12, 48),
)
NEW_SLIDES: Table = (
    *((10, -36), (11, -31.8), (12, -28), (13, -24.7), (14, -21.8), (15, -19.3)),
    *((16, -17.2), (17, -15.5), (18, -13.8), (19, -12.2), (20, -10.8), (21, -9.5)),
    *((22, -8.4), (23, -7.4), (24, -6.3), (25, -5.5), (26, -4.75), (27, -4)),
    *((28, -3.5), (29, -2.8), (30, -2.3), (31, -1.8), (32, -1.5), (33, -1.25)),
    *((34, -0.8), (35, -0.6), (37, -0.2), (39, 0)),
)

# Every stripe is further out on the visitors' side, by this much. The last one to
# grow gets to the end of the ground a little sooner there.
AWAY = 9.5
LAST_AWAY: Table = ((10, 0), (11, 7))
# The one in the middle, which grows from a thin line.
MAIN_COMES: Table = ((-1, 0), (0, 1))
MAIN_LEFT: Table = ((0, 645.2), (2, 645.9), (4, 647.1), (6, 648.4), (8, 648.9))
MAIN_RIGHT: Table = (
    *((0, 648.4), (1, 649.1), (2, 661), (3, 675.9), (4, 683.9), (5, 689.7)),
    *((6, 691.3), (7, 692.8), (8, 698)),
)
MAIN_SOFT: Table = ((0, 1), (1, 2), (2, 9), (3, 9), (4, 6), (6, 3))
# A thin one further out, which the first one runs into.
OUTER_COMES: Table = ((0, 0), (1, 0.85), (5, 1))
OUTER_LEFT: Table = ((1, 690.5), (3, 692.3), (5, 693.2))
OUTER_RIGHT: Table = (
    *((1, 694.6), (3, 696.4), (5, 698.3), (7, 700.3), (9, 702.5), (10, 703.5)),
    *((11, 714.5), (12, 729.5), (13, 745)),
)
# Both are darker than the rest as long as they are thin: how much of it they lose.
MAIN_DARK: Table = ((0, 0.45), (1, 0.45), (2, 0))
OUTER_DARK: Table = ((1, 0.4), (3, 0.3), (5, 0.1), (6, 0))
# One from the inner end of the ground, and a faint line ahead of it.
LINE_COMES: Table = ((-1, 0), (0, 0.5), (3, 0.6), (4, 1))
LINE = (600, 602.8)
INNER_RIGHT: Table = (
    *((0, 575), (1, 587), (2, 589), (3, 593.5), (4, 604.5), (5, 615), (6, 630.6)),
    (7, 639.8),
    *((8, 644.6), (9, 646.7), (10, 648.4), (11, 658)),
)
INNER_SOFT: Table = (*((3, 6), (4, 8), (5, 13), (6, 14), (7, 8), (8, 4), (9, 2)),)
# Their edges on the ground are softer than on the points.
GROUND_SOFT = 5
SHARP = 1

# Where the new points show: again in the middle, a thin line further out, another one
# further in, and then from the inner end. This is further out for the visitors, too.
NEW_AWAY = 22
LINE_AWAY = 14.5
NEW_COMES: Table = ((10, 0), (11, 1))
NEW_LEFT: Table = ((11, 639.9), (13, 641.9), (15, 642.7), (17, 643.7), (20, 645.2))
NEW_RIGHT: Table = (
    *((11, 642.4), (12, 643.2), (13, 653.4), (14, 668.9), (15, 674.2), (16, 679.1)),
    *((17, 682.6), (18, 685.4), (19, 688), (20, 691), (21, 750)),
)
NEW_OUTER_COMES: Table = ((11, 0), (12, 0.3), (13, 1))
NEW_OUTER = (685.6, 688.8)
NEW_LINE = (600.2, 602.7)
NEW_INNER_RIGHT: Table = (
    *((13, 575), (14, 584), (15, 589), (16, 613.3), (17, 627), (18, 634)),
    *((19, 638.8), (20, 641.3), (21, 643.9), (22, 647)),
)
NEW_INNER_RIGHT_AWAY: Table = (
    *((13, 590), (14, 605.8), (15, 611), (16, 631.3), (17, 646.2), (18, 654.5)),
    *((19, 661), (20, 664.6), (21, 666.2), (22, 670)),
)
NEW_INNER_SOFT: Table = ((15, 2), (16, 6), (17, 3), (18, 1))

# The ground gets its dark ends back first, and then the light in its middle.
DARK_COMES: Table = (
    *((21, 0), (22, 0.26), (23, 0.38), (24, 0.5), (25, 0.64), (26, 0.73), (27, 0.8)),
    *((28, 0.88), (29, 0.93), (30, 0.97), (31, 1)),
)
LIGHT_COMES: Table = (
    *((29, 0), (30, 0.06), (32, 0.16), (34, 0.32), (36, 0.49), (38, 0.66), (39, 0.79)),
    *((40, 0.9), (41, 1)),
)


@dataclass(frozen=True)
class Ground:
    """The ground of a team's points."""

    place: tuple[slice, slice]
    # Where each of its pixels is between the stripes, and how much of it is ground.
    across: np.ndarray
    inside: np.ndarray


@lru_cache(maxsize=4)
def _find_ground(scale: float, size: tuple[int, int], is_away: bool) -> Ground:
    """Return the ground of the points of a team on a bar with this many pixels."""
    left, right = COLUMNS
    if is_away:
        left, right = WIDE - right, WIDE - left
    rows = slice(floor(ROWS[0] * scale), min(ceil((ROWS[1] + 1) * scale), size[0]))
    columns = slice(floor(left * scale), min(ceil(right * scale), size[1]))
    down = (np.arange(rows.start, rows.stop) + 0.5) / scale
    x = (np.arange(columns.start, columns.stop) + 0.5) / scale
    if is_away:
        x = WIDE - x
    inside = (x - along(INNER, down)[:, None]) * scale + 0.5
    inside = np.minimum(inside, (along(OUTER, down)[:, None] - x) * scale + 0.5)
    ends = np.minimum(down - ROWS[0], ROWS[1] - down) * scale + 0.5
    inside = np.minimum(inside, ends[:, None]).clip(0, 1).astype(np.float32)
    across = x + LEAN * (down[:, None] - MIDDLE_ROW)
    return Ground((rows, columns), across.astype(np.float32), inside)


@dataclass(frozen=True)
class _Stripes:
    """How much of each pixel is in a stripe; where they meet, they are one."""

    across: np.ndarray
    # How wide a pixel is, as no edge is sharper than that.
    pixel: float

    def between(
        self, left: float, right: float, soft: tuple[float, float]
    ) -> np.ndarray:
        """Return one stripe, whose edges are this soft."""
        starts, ends = (max(each, self.pixel) for each in soft)
        before = ((self.across - left) / starts + 0.5).clip(0, 1)
        return np.minimum(before, ((right - self.across) / ends + 0.5).clip(0, 1))


def _cover(
    stripes: _Stripes, picture: float, out: float, soft: float
) -> np.ndarray | float:
    """Return how much of each pixel the stripes over the old points cover."""
    if picture >= OUTER_RIGHT[-1][0]:
        return 1.0
    end = COLUMNS[0] - 20
    right, outer_right = at(MAIN_RIGHT, picture), at(OUTER_RIGHT, picture)
    if out:
        outer_right += at(LAST_AWAY, picture)
    main_soft, inner_soft = at(MAIN_SOFT, picture), at(INNER_SOFT, picture)
    left, outer_left = at(MAIN_LEFT, picture), at(OUTER_LEFT, picture)
    if picture >= MAIN_RIGHT[-1][0]:
        # The one in the middle has reached the thin one.
        right = outer_right
    inner = at(INNER_RIGHT, picture)
    edges = (
        (left, right, soft, max(main_soft, soft), at(MAIN_COMES, picture)),
        (outer_left, outer_right, soft, soft, at(OUTER_COMES, picture)),
        (*LINE, SHARP, SHARP, at(LINE_COMES, picture)),
        (end, inner, SHARP, max(inner_soft, soft), 1.0),
    )
    covered = np.zeros_like(stripes.across)
    for starts, ends, before, after, strong in edges:
        # A thin line has no room for soft edges.
        most = ends - starts
        each = stripes.between(
            starts + out, ends + out, (min(before, most), min(after, most))
        )
        covered = np.maximum(covered, each * strong)
    return covered


def _darken(stripes: _Stripes, picture: float, out: float) -> np.ndarray | float:
    """Return how much of its light each pixel keeps under the thin stripes."""
    main, outer = at(MAIN_DARK, picture), at(OUTER_DARK, picture)
    if picture < -1 or not (main or outer):
        return 1.0
    edges = (
        (MAIN_LEFT, MAIN_RIGHT, main * at(MAIN_COMES, picture)),
        (OUTER_LEFT, OUTER_RIGHT, outer * at(OUTER_COMES, picture)),
    )
    lost = np.zeros_like(stripes.across)
    for left, right, strong in edges:
        ends = at(left, picture) + out, at(right, picture) + out
        lost = np.maximum(lost, stripes.between(*ends, (SHARP, SHARP)) * strong)
    return 1 - lost[..., None]


def _uncover(stripes: _Stripes, picture: float, is_away: bool) -> np.ndarray | float:
    """Return how much of each pixel shows the new points."""
    inner = NEW_INNER_RIGHT_AWAY if is_away else NEW_INNER_RIGHT
    if picture >= inner[-1][0]:
        return 1.0
    out, line_out = (NEW_AWAY, LINE_AWAY) if is_away else (0, 0)
    comes, outer_comes = at(NEW_COMES, picture), at(NEW_OUTER_COMES, picture)
    left, right = at(NEW_LEFT, picture), at(NEW_RIGHT, picture)
    edges = (
        (left + out, right + out, SHARP, comes),
        (NEW_OUTER[0] + out, NEW_OUTER[1] + out, SHARP, outer_comes),
        (NEW_LINE[0] + line_out, NEW_LINE[1] + line_out, SHARP, comes),
        (COLUMNS[0] - 20, at(inner, picture), at(NEW_INNER_SOFT, picture), 1.0),
    )
    shown = np.zeros_like(stripes.across)
    for starts, ends, soft, strong in edges:
        each = stripes.between(starts, ends, (SHARP, soft))
        shown = np.maximum(shown, each * strong)
    return shown


def _stripe_color(stage: Stage) -> np.ndarray:
    """Return the plain color of the stripes."""
    paint = paint_sides(stage.bar, stage.after, stage.art)[0 if stage.is_away else 1]
    color = np.array(paint.color, np.float32)
    return (color * at(STRENGTH, max(paint.color))).clip(0, 255)


def paint(picture: np.ndarray, stage: Stage) -> np.ndarray:
    """Return the bar with the score on its way to the new one."""
    now = stage.seconds * 30 - EARLY
    is_touchdown = stage.gained >= 6
    ground = _find_ground(stage.scale, picture.shape[:2], stage.is_away)
    place, inside = ground.place, ground.inside[..., None]
    stripes = _Stripes(ground.across, 1 / stage.scale)
    color = _stripe_color(stage)
    bare = stage.without(Part.POINTS)[place].astype(np.float32)
    out = AWAY if stage.is_away else 0

    # Away from the plain color and back, apart for what is darker and lighter.
    away = bare[..., :3] - color
    dark, light = at(DARK_COMES, now), at(LIGHT_COMES, now)
    shown = bare.copy()
    shown[..., :3] = color + np.minimum(away, 0) * dark + np.maximum(away, 0) * light
    covered = _cover(stripes, now, out, GROUND_SOFT)
    if isinstance(covered, np.ndarray):
        shown[..., :3] += away * (1 - covered[..., None])
        shown[..., :3] *= _darken(stripes, now, out)
        left = 1 - _cover(stripes, now, out, SHARP)
        slides = at(OLD_SLIDES, now - OLD_LATER if is_touchdown else now)
        shown = _lay_points(shown, stage, place, stage.old, slides, left)
    new = now - LATER if is_touchdown else now
    if new > NEW_COMES[0][0]:
        slides = at(NEW_SLIDES, now - NEW_LATER if is_touchdown else now)
        uncovered = _uncover(stripes, new, stage.is_away)
        shown = _lay_points(shown, stage, place, stage.new, slides, uncovered)

    painted = picture.copy()
    below = painted[place].astype(np.float32)
    shown = below + (shown - below) * inside
    painted[place] = np.rint(shown).clip(0, 255).astype(np.uint8)
    return painted


def _lay_points(
    below: np.ndarray,
    stage: Stage,
    place: tuple[slice, slice],
    points: int,
    slides: float,
    opacity: np.ndarray | float,
) -> np.ndarray:
    """Return the ground with points on it, so far outward from their place."""
    text = stage.text(str(points))[place]
    if slides:
        right = -slides if stage.is_away else slides
        text = moved(text, right * stage.scale, 0)
    return lay(below, text, opacity)


NEW_SCORE = ScoreChange(paint, lambda points: (EARLY + ENDS) / 30)
