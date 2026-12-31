"""How each network brings in a new down.

Every change was measured picture by picture on the network's own broadcasts. Its
numbers are in tables: seconds since the start, and what there is then. Places are in
pixels of the bar's plate, which are those of a 1080p picture. Opacity and strength go
from 0 to 1.
"""

from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import cache, cached_property, lru_cache, partial
from itertools import pairwise

import cv2
import numpy as np

from athc.scorebug.bars import (
    Bar,
    Layers,
    Side,
    bar_rows,
    down_color,
    down_says,
    down_shape,
    draw_banner,
    draw_rows,
    find_scale,
    has_box,
    shown_ball,
    shows_picture,
)
from athc.scorebug.display import Display
from athc.scorebug.teams import Color

# Seconds and value, in order. Between two of them the value goes in a straight line;
# before the first and after the last it stays.
type Table = tuple[tuple[float, float], ...]
# Rows and columns of the bar itself.
type Place = tuple[slice, slice]

# How far around an arrow of the team with the ball its soft edges reach.
ARROW_EDGE = 2
# How that of the team that had the ball fades, and how the other one comes.
# Measured on Netflix.
ARROW_GOES: Table = (
    (0, 1),
    (0.033, 0.78),
    (0.067, 0.44),
    (0.1, 0.22),
    (0.133, 0.11),
    (0.167, 0.04),
    (0.2, 0),
)
ARROW_COMES: Table = (
    (0, 0),
    (0.033, 0.06),
    (0.067, 0.12),
    (0.1, 0.31),
    (0.133, 0.56),
    (0.167, 0.81),
    (0.2, 1),
)
# Where Netflix's box in the middle glows in the color of the team with the ball, and
# how it goes over to another one.
GLOW = (318, 37, 568, 105)
GLOWS_OVER: Table = ((0, 0), (0.333, 1))


def at(table: Table, seconds: float) -> float:
    """Return the value of a table at this time."""
    times, values = zip(*table, strict=True)
    return float(np.interp(seconds, times, values))


def along(table: Table, places: np.ndarray) -> np.ndarray:
    """Return the values of a table that goes by places and not by seconds."""
    starts, values = zip(*table, strict=True)
    return np.interp(places, starts, values)


def moved(layer: np.ndarray, right: float, down: float) -> np.ndarray:
    """Return a layer this many pixels further to the right and down, or parts of one.

    What leaves it is gone.
    """
    way = np.array([[1, 0, right], [0, 1, down]], np.float32)
    return _warp(layer, way, (layer.shape[1], layer.shape[0]))


def _warp(layer: np.ndarray, way: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    """Return a layer in another place or size, cut to so many columns and rows."""
    solid = layer.astype(np.float32)
    # By how solid each pixel is, so that nothing gets the color of an empty one.
    solid[..., :3] *= solid[..., 3:] / 255
    solid = cv2.warpAffine(solid, way, size, flags=cv2.INTER_LINEAR)
    solid[..., :3] /= np.maximum(solid[..., 3:], 1e-3) / 255
    return solid


def lay(
    picture: np.ndarray, layer: np.ndarray, opacity: float | np.ndarray = 1
) -> np.ndarray:
    """Return a picture with a layer on it, the way that a text is drawn on a bar."""
    share = layer[..., 3:] * (_wide(opacity) / np.float32(255))
    laid = picture.astype(np.float32)
    laid[..., :3] += (layer[..., :3] - laid[..., :3]) * share
    laid[..., 3:] += (255 - laid[..., 3:]) * share
    return laid


def write(
    box: np.ndarray, text: np.ndarray, opacity: float | np.ndarray = 1
) -> np.ndarray:
    """Return a box with a text on it, or with what a logo adds to its colors."""
    if text.shape[2] == 4:
        return lay(box, text, opacity)
    written = box.astype(np.float32)
    written[..., :3] += text * _wide(opacity)
    return written.clip(0, 255)


def mix(one: np.ndarray, other: np.ndarray, share: float | np.ndarray) -> np.ndarray:
    """Return a picture this far on its way to another one.

    Where one of them is empty, the other only gets more or less solid.
    """
    share = _wide(share)
    parts = one[..., 3:] * (1 - share), other[..., 3:] * share
    solid = (parts[0] + parts[1]).astype(np.float32)
    colors = one[..., :3] * parts[0] + other[..., :3] * parts[1]
    return np.concatenate([colors / np.maximum(solid, 1e-3), solid], axis=2)


def lay_above(picture: np.ndarray, layer: np.ndarray, opacity: float = 1) -> np.ndarray:
    """Return a picture with a layer on it, the way that an arrow is drawn on a bar.

    Where the bar is see-through, it stays so under the edges of the arrow.
    """
    front = layer.astype(np.float32)
    front[..., 3] *= opacity
    return _lay_under(front, picture)


def join(one: np.ndarray, other: np.ndarray) -> np.ndarray:
    """Return two layers in one, where they do not lie on each other."""
    return np.where(one[..., 3:] > other[..., 3:], one, other)


def _wide(share: float | np.ndarray) -> float | np.ndarray:
    """Return the shares of pixels so that they count for each of their channels."""
    return share[..., None] if isinstance(share, np.ndarray) else share


@dataclass(frozen=True)
class Scene:
    """All that a change is made of."""

    bar: Bar
    width: int
    art: str
    before: Display
    after: Display
    old: Layers
    new: Layers
    # The whole bar as it is now, with the newest clocks.
    now: np.ndarray

    @cached_property
    def scale(self) -> float:
        """How many pixels one of the plate has."""
        return find_scale(self.bar, self.width)

    @cached_property
    def rows(self) -> int:
        """How many rows the bar itself has: a picture can have more above it."""
        return bar_rows(self.bar, self.width)

    @cached_property
    def old_parts(self) -> tuple[np.ndarray, np.ndarray]:
        """The bar with its box before the change, and what `write` puts there."""
        return self._part(self.old, self.before)

    @cached_property
    def new_parts(self) -> tuple[np.ndarray, np.ndarray]:
        """The same after the change."""
        return self._part(self.new, self.after)

    def _part(self, layers: Layers, display: Display) -> tuple[np.ndarray, np.ndarray]:
        """Return a bar with its box, and what is written there.

        A network's logo comes with a box of its own, which counts as the box here. The
        logo itself is what it adds to that, as it has shadows as well.
        """
        letters = LOGO_LETTERS.get(self.bar.plate)
        if letters is None or not shows_picture(self.bar, display):
            return layers.empty, layers.text
        box = layers.whole.copy()
        here = self.cut(box, self.find(*letters))
        # Behind its letters the box goes on from one side of them to the other.
        share = np.linspace(0, 1, here.shape[1], dtype=np.float32)[:, None]
        here[:] = np.rint(here[:, :1] * (1 - share) + here[:, -1:] * share)
        return box, (layers.whole.astype(np.float32) - box)[..., :3]

    def cut(self, picture: np.ndarray, place: Place) -> np.ndarray:
        """Return a part of the bar itself."""
        return picture[-self.rows :][place]

    @cached_property
    def shape(self) -> np.ndarray:
        """How much of each pixel is the box for the down, before or after."""
        shapes = (
            down_shape(self.bar, each, self.width) for each in (self.before, self.after)
        )
        return np.maximum(*shapes)

    @cached_property
    def written(self) -> np.ndarray:
        """Where the box is and what is written there, before or after."""
        all_of_it = slice(None), slice(None)
        texts = (self.cut(each.text, all_of_it) for each in (self.old, self.new))
        return (self.shape > 0) | np.logical_or(*(text[..., 3] > 0 for text in texts))

    @cached_property
    def box(self) -> Place:
        """The rectangle around all of that."""
        return _around(self.written)

    @cached_property
    def goes_over(self) -> bool:
        """Whether the bar shows that another team has the ball, or none."""
        return self.had_ball is not self.has_ball

    @cached_property
    def had_ball(self) -> bool | None:
        """Whether the visitors had the ball, as the bar showed it."""
        return shown_ball(self.bar, self.before)

    @cached_property
    def has_ball(self) -> bool | None:
        """Whether the visitors have it now."""
        return shown_ball(self.bar, self.after)

    @cached_property
    def plain(self) -> np.ndarray:
        """Which pixels show the plate itself, with nothing drawn on it."""
        whole = slice(None), slice(None)
        now, plate = (self.cut(each, whole) for each in (self.now, self.new.ground))
        return (now == plate).all(axis=2)

    def find_arrow(self, side: Side) -> Place:
        """Return the place of a team's arrow."""
        assert side.ball is not None and self.bar.arrow_size is not None
        (x, y), (width, height) = side.ball, self.bar.arrow_size
        across, down = width / 2 + ARROW_EDGE, height / 2 + ARROW_EDGE
        return self.find(x - across, y - down, x + across, y + down)

    def find_marker(self, side: Side) -> Place:
        """Return the place of the triangle above a team's score, with its glow."""
        assert self.bar.ball_marker is not None
        x, (width, height, top) = side.score.middle[0], self.bar.ball_marker
        edge = ARROW_EDGE
        return self.find(x - width, top - edge, x + width, top + height + edge)

    def find_fox_box(self, over_away: bool) -> Place:
        """Return the place of FOX's box on one side, with room for how it closes."""
        left = _fox_left(over_away)
        beyond = FOX_BEYOND + ARROW_EDGE
        right, foot = left + FOX_WIDE + beyond, FOX_ROWS + FOX_SOFT
        return self.find(left - beyond, 0, right, foot)

    @property
    def circle(self) -> Place:
        """The place of NBC's circle."""
        x, y, across, down = NBC_CIRCLE
        return self.find(x - across, y - down, x + across, y + down)

    @cached_property
    def outside_circle(self) -> np.ndarray:
        """Which pixels are not in NBC's circle, where the clocks are."""
        x, y, across, down = (value * self.scale for value in NBC_CIRCLE)
        rows, columns = np.ogrid[: self.rows, : self.width]
        beyond = ((columns + 0.5 - x) / across) ** 2 + ((rows + 0.5 - y) / down) ** 2
        return beyond > 1

    def find(self, left: float, top: float, right: float, bottom: float) -> Place:
        """Return the part of the bar between these places on the plate."""
        rows = slice(max(int(top * self.scale), 0), int(np.ceil(bottom * self.scale)))
        return rows, slice(
            max(int(left * self.scale), 0), int(np.ceil(right * self.scale))
        )


@dataclass(frozen=True)
class Change:
    """How a network goes from what stands in the down's place to something else."""

    # In seconds: all of it, when nothing of the old text is left, and when the new one
    # can be read.
    lasts: float
    gone: float
    readable: float
    # Paints the whole bar as it is this long after the start.
    paint: Callable[[Scene, float], np.ndarray]
    # Whether it also shows what the old bar has of the clocks and scores. That one then
    # has to go on with them as well, but for those that are not seen there.
    shows_old_clocks: bool = False
    unseen: tuple[str, ...] = ()


def _around(part: np.ndarray) -> Place:
    """Return the rectangle around these pixels; all of the bar if there are none."""
    if not part.any():
        return slice(None), slice(None)
    # asarray changes nothing: it tells the type checker that these are arrays.
    return tuple(  # type: ignore[return-value]
        slice(int(line.argmax()), len(line) - int(line[::-1].argmax()))
        for line in (np.asarray(part.any(axis=1)), np.asarray(part.any(axis=0)))
    )


def _moves_box(bar: Bar, before: Display, after: Display) -> bool:
    """Tell whether the box for the down goes over to the other side with the ball, or
    away before a kick, or comes back after it.

    While nobody has the ball it is on the side of the home team.
    """
    if bar.away_down is None:
        return False
    there, now = (has_box(bar, each) for each in (before, after))
    if there and now:
        return bool(shown_ball(bar, before)) != bool(shown_ball(bar, after))
    return there or now


def _fox_left(over_away: bool) -> float:
    """Return where FOX's box starts over this team."""
    return FOX_AWAY if over_away else FOX_HOME


class _Board:
    """The bar as it is now, on which a change paints its own part."""

    def __init__(self, scene: Scene) -> None:
        self.picture = scene.now.copy()
        self._scene = scene

    def put(self, place: Place, painted: np.ndarray, part: np.ndarray | bool) -> None:
        """Put a picture in its place, but only this part of it."""
        there = self._scene.cut(self.picture, place)
        np.copyto(
            there,
            np.rint(painted).astype(np.uint8),
            where=part[..., None] if isinstance(part, np.ndarray) else part,
        )


@dataclass(frozen=True)
class _Way:
    """How a text goes or comes: how far it is from its place, and how solid."""

    right: Table = ((0, 0),)
    down: Table = ((0, 0),)
    opacity: Table = ((0, 1),)

    def take(self, scene: Scene, text: np.ndarray, seconds: float) -> np.ndarray:
        """Return what there is of a text in the box."""
        right, down = (
            at(table, seconds) * scene.scale for table in (self.right, self.down)
        )
        layer = moved(scene.cut(text, scene.box), right, down)
        layer[..., 3] *= at(self.opacity, seconds)
        return layer


def _move_texts(
    scene: Scene,
    seconds: float,
    *,
    gone: float,
    old: _Way,
    new: _Way,
    foot: float | None = None,
    glow: Table | None = None,
) -> np.ndarray:
    """Paint a change whose texts only move and fade, in a box that stays as it is.

    A foot is the row at which the old text goes behind the box. A glow tells how far
    the color of the team with the ball is on its way to that of the other one.
    """
    board = _Board(scene)
    box = _go_over(board, scene, seconds, gone, glow)
    inside = _find_inside(scene, box)
    if seconds < gone:
        shown = inside
        if foot is not None:
            # A picture that reaches further down is not cut off before it moves.
            _, lowest = _rows_of(scene.cut(scene.old.text, scene.box))
            rows = np.arange(len(box)) + (scene.box[0].start or 0)
            row = max(foot * scene.scale, lowest + (scene.box[0].start or 0))
            shown = inside * np.clip(row - rows, 0, 1)[:, None]
        box = lay(box, old.take(scene, scene.old.text, seconds), shown)
    box = lay(box, new.take(scene, scene.new.text, seconds), inside)
    board.put(scene.box, box, scene.written[scene.box])
    return board.picture


def _rows_of(text: np.ndarray) -> tuple[int, int]:
    """Return the first row of a text and the one after its last."""
    rows = _around(text[..., 3] > 0)[0]
    return rows.start or 0, rows.stop or 0


def _find_ground(scene: Scene, seconds: float, gone: float) -> np.ndarray:
    """Return the box without a text.

    It keeps the yellow of a penalty, or the color of the team that had the ball, until
    the old text is gone.
    """
    is_other = scene.goes_over or shows_picture(scene.bar, scene.before)
    is_old = seconds < gone and (scene.before.flag or is_other)
    box, _ = scene.old_parts if is_old else scene.new_parts
    return scene.cut(box, scene.box)


def _go_over(
    board: _Board, scene: Scene, seconds: float, gone: float, glow: Table | None
) -> np.ndarray:
    """Let the arrow and the glow go over to another team; return the box as it is."""
    box = _find_ground(scene, seconds, gone)
    if not scene.goes_over:
        return box
    if glow is not None:
        share, place = at(glow, seconds), scene.find(*GLOW)
        if not (scene.before.flag and seconds < gone):
            old, new = (each.empty for each in (scene.old, scene.new))
            box = mix(scene.cut(old, scene.box), scene.cut(new, scene.box), share)
        old, now = (scene.cut(each, place) for each in (scene.old.whole, scene.now))
        board.put(place, mix(old, now, share), True)
    _fade_arrows(board, scene, seconds, gone)
    return box


def _find_inside(scene: Scene, box: np.ndarray) -> np.ndarray:
    """Return how much of each pixel is inside the box, where texts can be seen."""
    return scene.shape[scene.box] * (box[..., 3] > 0)


@dataclass(frozen=True)
class _Light:
    """How ESPN's box gets lighter and goes back, and what of the texts is there."""

    light: Table
    old: Table
    new: Table
    # When all else that tells who has the ball goes over, such as the triangle.
    turns: float
    # How far the box is on its way to its new color. Without it, it turns at once.
    color: Table | None = None


def _light_up(scene: Scene, seconds: float, *, gone: float, how: _Light) -> np.ndarray:
    """Paint ESPN's change: the box gets lighter, and the texts change meanwhile.

    While it is at its lightest, it turns to the color of the other team, and the
    triangle above the score goes over.
    """
    board = _Board(scene)
    # The yellow of a penalty goes with its text.
    turns = gone if scene.before.flag else how.turns
    if how.color is None:
        box = _find_ground(scene, seconds, turns)
    else:
        old, new = (
            scene.cut(each, scene.box) for each, _ in (scene.old_parts, scene.new_parts)
        )
        box = mix(old, new, at(how.color, seconds))
    if scene.goes_over and seconds < turns:
        _keep_color(board, scene)
        _keep_markers(board, scene)
    inside = _find_inside(scene, box)
    # Its ends get lighter than its middle, and so does its upper edge.
    down, across = (
        (np.arange(line.start or 0, line.stop) + 0.5) / scene.scale
        for line in (slice(each.start, each.stop or 0) for each in scene.box)
    )
    beyond = np.abs(across - ESPN_MIDDLE)
    ends, edges = along(ESPN_ENDS, beyond), along(ESPN_EDGES, down)
    lightest = np.maximum(ends[None], edges[:, None])
    done = at(how.light, seconds)
    light = done * lightest * inside
    lit = box.astype(np.float32)
    # The middle of the real box is darker than that of ours, which shows here.
    bright = lit[..., :3].max(axis=2)
    # Single pixels of its rim are much brighter than the rest of it.
    bright /= max(float(np.percentile(bright * inside, 99)), 1)
    shade = np.maximum(
        along(ESPN_SHADES, beyond)[None], (edges[:, None] > 0).astype(np.float32)
    )
    darker = (shade / np.maximum(bright, 1e-3)).clip(0, 1)
    lit[..., :3] *= (1 - (1 - darker) * done * inside)[..., None]
    lit[..., :3] += (255 - lit[..., :3]) * light[..., None]
    for (under, text), opacity in (
        (scene.old_parts, how.old),
        (scene.new_parts, how.new),
    ):
        text = scene.cut(text, scene.box)
        if text.shape[2] == 3:
            # What the logo adds to its black box is less on a lighter one.
            black = scene.cut(under, scene.box)[..., :3].astype(np.float32)
            text = text * (255 - lit[..., :3]) / np.maximum(255 - black, 1)
        lit = write(lit, text, at(opacity, seconds))
    board.put(scene.box, lit, scene.written[scene.box])
    return board.picture


def _show_logo(scene: Scene, seconds: float) -> np.ndarray:
    """Paint ESPN's change to its logo, which comes in under the old text."""
    board = _Board(scene)
    (old_box, old_text), (new_box, logo) = scene.old_parts, scene.new_parts
    if scene.goes_over and seconds < ESPN_BLACK[-1][0] / 2:
        _keep_color(board, scene)
        _keep_markers(board, scene)
    new, old = (scene.cut(each, scene.box) for each in (new_box, old_box))
    box = mix(new, old, at(ESPN_BLACK, seconds))
    box = write(box, scene.cut(logo, scene.box), at(ESPN_LOGO, seconds))
    box = write(box, scene.cut(old_text, scene.box), at(ESPN_UNDER, seconds))
    board.put(scene.box, box, scene.written[scene.box])
    return board.picture


def _keep_color(board: _Board, scene: Scene) -> None:
    """Leave the plate in the color of the team that had the ball, all over the bar."""
    whole = slice(None), slice(None)
    board.put(whole, scene.cut(scene.old.ground, whole), scene.plain)


def _keep_markers(board: _Board, scene: Scene) -> None:
    """Leave the triangle above a score where it was."""
    for side in (scene.bar.away, scene.bar.home):
        place = scene.find_marker(side)
        board.put(place, scene.cut(scene.old.whole, place), True)


def _write_logo(scene: Scene, seconds: float, *, gone: float) -> np.ndarray:
    """Paint Netflix's change to its logo, which is written stroke by stroke."""
    board = _Board(scene)
    box = _go_over(board, scene, seconds, gone, GLOWS_OVER)
    rows, columns = scene.box
    if seconds < gone:
        text = scene.cut(scene.old.text, scene.box)
        first, last = _rows_of(text)
        left = first + (last - first) * (1 - at(NETFLIX_WIPED, seconds))
        down = np.arange(len(text))[:, None]
        box = lay(box, text, np.broadcast_to((left - down).clip(0, 1), text.shape[:2]))
    shown = scene.cut(scene.new.text, scene.box).astype(np.float32)
    written = _find_written(scene.width, scene.rows)[rows, columns]
    shown[..., 3] *= ((seconds - written) / NETFLIX_STROKE + 1).clip(0, 1)
    first = max(round(NETFLIX_COLUMNS[1] * scene.scale) - (columns.start or 0), 0)
    shown[:, :first, 3] *= at(NETFLIX_FIRST, seconds)
    box = lay(box, moved(shown, at(NETFLIX_SLIDES, seconds) * scene.scale, 0))
    board.put(scene.box, box, scene.written[scene.box])
    return board.picture


@lru_cache(maxsize=4)
def _find_written(width: int, rows: int) -> np.ndarray:
    """Return at how many seconds the pen gets to each pixel of Netflix's logo."""
    columns, lines = (
        (np.arange(pixels) + 0.5) * full / pixels
        for pixels, full in ((width, NETFLIX_SIZE[0]), (rows, NETFLIX_SIZE[1]))
    )
    top, foot = NETFLIX_ROWS
    down = ((lines - top) / (foot - top)).clip(0, 1)[:, None]
    written = np.zeros((rows, width), np.float32)
    for (left, right), strokes in zip(
        pairwise(NETFLIX_COLUMNS[1:]), NETFLIX_STROKES, strict=True
    ):
        letter = (columns >= left) & (columns < right)
        across = ((columns[letter] - left) / (right - left))[None]
        # Of all the strokes that a pixel is on, the first one named.
        part = np.full((rows, across.shape[1]), np.inf, np.float32)
        for stroke in reversed(strokes):
            when = stroke(across, down)
            part = np.where(np.isinf(when), part, when)
        written[:, letter] = part
    return written


def _shrink_banner(scene: Scene, seconds: float) -> np.ndarray:
    """Paint Prime's change to its banner, whose words shrink into their place."""
    board = _Board(scene)
    if seconds >= PRIME_SIZES[-1][0]:
        return board.picture
    # Asked for before the change starts, as drawing them takes longer than a step.
    banner = draw_banner(scene.bar, scene.width)
    texts = draw_rows(scene.bar, scene.width, PRIME_LARGE)
    if seconds <= 0:
        before = scene.cut(scene.old.whole, scene.box)
        board.put(scene.box, before, scene.written[scene.box])
        return board.picture
    rows, columns = scene.box
    corner = columns.start or 0, rows.start or 0
    box = scene.cut(scene.new.empty, scene.box)
    size = len(box[0]), len(box)
    x, y = (value * scene.scale for value in PRIME_MIDDLE)

    def way(shape: tuple[int, ...], scale: float, right: float, down: float):
        """Return how a layer gets to this size, with its middle at this place."""
        high, wide = shape[:2]
        half = (scale - 1) / 2  # a pixel's place is that of its middle
        return np.array(
            [
                [scale, 0, right - corner[0] - wide * scale / 2 + half],
                [0, scale, down - corner[1] - high * scale / 2 + half],
            ],
            np.float32,
        )

    ground = scene.cut(banner, scene.box)
    grown = at(PRIME_GROWS, seconds)
    if grown != 1:
        high, wide = banner.shape[:2]
        right, down = (
            middle + (half - middle) * grown
            for middle, half in ((x, wide / 2), (y, high / 2))
        )
        ground = _warp(banner, way(banner.shape, grown, right, down), size)
    box = lay(box, ground)
    larger = at(PRIME_SIZES, seconds)
    shift = at(PRIME_SHIFTS, seconds) * scene.scale
    inside = ground[..., 3] / np.float32(255)
    for number, row in enumerate(texts):
        middle_x, middle_y = (value * scene.scale for value in row.middle)
        # The first row comes from the left, the second one from the right.
        right = x + (middle_x - x) * larger + (shift if number else -shift)
        down = y + (middle_y - y) * larger
        there = way(row.words.shape, larger / PRIME_LARGE, right, down)
        solid = cv2.warpAffine(row.words, there, size, flags=cv2.INTER_LINEAR)
        beside = cv2.warpAffine(row.beside, there, size, flags=cv2.INTER_LINEAR)
        solid = solid + beside * at(PRIME_BESIDE, seconds)
        share = (solid * inside)[..., None]
        box[..., :3] += (np.array(row.color, np.float32) - box[..., :3]) * share
    # Letters drawn at their real size are up to a pixel off, so it ends softly.
    box = mix(box, scene.cut(scene.now, scene.box), at(PRIME_ENDS, seconds))
    board.put(scene.box, box, scene.written[scene.box])
    return board.picture


def _move_marks(scene: Scene, seconds: float, *, gone: float) -> np.ndarray:
    """Paint NBC's change: its arrows leave with the old text, and come back."""
    board = _Board(scene)
    if scene.goes_over:
        _fade_name_mark(board, scene, seconds, comes=False)
        _fade_name_mark(board, scene, seconds - gone, comes=True)
    box = _find_ground(scene, seconds, gone).astype(np.float32)
    # Once the new text is there its arrows are beside it, however wide it is.
    written = np.flatnonzero(scene.cut(scene.new.text, scene.box)[..., 3].any(axis=0))
    half = np.ptp(written) / 2 / scene.scale if len(written) else 0
    room = min((NBC_REACH - half + NBC_OVERLAP) / at(NBC_NEW_INWARD, NBC_THERE), 1)
    beside = at(((0.4, 1), (NBC_THERE, max(room, 0))), seconds)
    for layers, inward, opacity in (
        (scene.old, at(NBC_OLD_INWARD, seconds), NBC_OLD_MARKS),
        (scene.new, at(NBC_NEW_INWARD, seconds) * beside, NBC_NEW_MARKS),
    ):
        share = at(opacity, seconds)
        if share:
            marks = scene.cut(layers.marks, scene.box)
            box = lay_above(box, _move_in(scene, marks, inward), share)
    for layers, opacity in ((scene.old, NBC_OLD), (scene.new, NBC_NEW)):
        box = lay(box, scene.cut(layers.text, scene.box), at(opacity, seconds))
    board.put(scene.box, box, scene.written[scene.box])
    return board.picture


def _swap_strips(scene: Scene, seconds: float, *, opens_at: float) -> np.ndarray:
    """Paint NBC's change with the ball: one strip fades out, and the other one in.

    Before a kick there is only the first of the two, and after it only the second.

    The rest of each half goes along with its strip, but for the circle between them.
    """
    board = _Board(scene)
    middle = scene.width // 2
    for layers, closed, over_away, tables, since in (
        (scene.old, scene.now, scene.had_ball, NBC_CLOSES, 0),
        (scene.new, scene.old.whole, scene.has_ball, NBC_OPENS, opens_at),
    ):
        display = scene.before if layers is scene.old else scene.after
        if not has_box(scene.bar, display):
            # Without a strip there is only the arrow beside the name.
            if scene.goes_over:
                comes = layers is scene.new
                _fade_name_mark(board, scene, seconds - since, comes=comes)
            continue
        texts, marks, light, there, up, blur = (
            at(table, seconds - since) for table in tables
        )
        half = slice(0, middle) if over_away else slice(middle, scene.width)
        place = slice(0, scene.rows), half
        half_now = scene.cut(closed, place)
        # The circle has another edge where a strip ends at it.
        rows, columns = scene.circle
        ends = (columns.start, middle) if over_away else (middle, columns.stop)
        in_half = rows, slice(*ends)
        other = scene.new if layers is scene.old else scene.old
        without, with_it = (scene.cut(each.ground, in_half) for each in (other, layers))
        in_circle = scene.plain[in_half] & ~scene.outside_circle[in_half]
        board.put(in_half, mix(without, with_it, there), in_circle)
        if there:
            shape = down_shape(scene.bar, display, scene.width)
            down = _around(shape > 0)
            whole = layers.empty[-scene.rows :].astype(np.float32)
            strip = whole[down]
            strip[..., :3] += light * shape[down][..., None]
            strip = lay_above(strip.clip(0, 255), scene.cut(layers.marks, down), marks)
            whole[down] = lay(strip, scene.cut(layers.text, down), texts)
            strip = whole[place]
            line = round(NBC_LINE * scene.scale)
            half_now, high = strip.copy(), slice(0, line)
            if there != 1:
                half_now[high] = mix(scene.cut(closed, place)[high], strip[high], there)
            low = slice(line, None)
            # The smallest bar has no row under the line.
            if (up or blur) and len(strip[low]):
                half_now[low] = _push_in(
                    strip[low], up * scene.scale, blur * scene.scale
                )
        board.put(place, half_now, scene.outside_circle[place])
    return board.picture


def _fade_name_mark(
    board: _Board, scene: Scene, seconds: float, *, comes: bool
) -> None:
    """Let NBC's arrow beside a name fade, or that of the other team come."""
    visitors = scene.has_ball if comes else scene.had_ball
    if visitors is None:
        return
    left, top, right, foot = NBC_NAME_MARK
    if visitors:
        left, right = NBC_WIDE - right, NBC_WIDE - left
    place = scene.find(left, top, right, foot)
    now, before = (scene.cut(each, place) for each in (scene.now, scene.old.whole))
    if comes:
        board.put(place, mix(before, now, at(ARROW_COMES, seconds)), True)
    else:
        board.put(place, mix(now, before, at(ARROW_GOES, seconds)), True)


def _push_in(strip: np.ndarray, up: float, blur: float) -> np.ndarray:
    """Return NBC's strip pushed up like a drawer, under the line above it.

    It is blurred over as many rows as it moves in one picture.
    """
    pushed = moved(strip, 0, -up)
    rows = 2 * round(blur / 2) + 1
    if rows > 1:
        pushed[..., :3] *= pushed[..., 3:]
        pushed = cv2.blur(pushed, (1, rows), borderType=cv2.BORDER_REPLICATE)
        pushed[..., :3] /= np.maximum(pushed[..., 3:], 1e-3)
    # Its lower rows are wider, but it never reaches over the end of the bar.
    pushed[..., 3] = np.minimum(pushed[..., 3], strip[..., 3])
    return pushed


def _close_and_open(scene: Scene, seconds: float, *, lasts: float) -> np.ndarray:
    """Paint FOX's change with the ball: its box closes, and opens on the other side.

    Before a kick it only closes, and after it, it only opens.
    """
    board = _Board(scene)
    for layers, display, closed, over_away, closes in (
        (scene.old, scene.before, scene.now, scene.had_ball, seconds),
        (scene.new, scene.after, scene.old.whole, scene.has_ball, lasts - seconds),
    ):
        if not has_box(scene.bar, display):
            continue
        place = scene.find_fox_box(bool(over_away))
        under = scene.cut(closed, place)
        if closes < FOX_CLOSED:
            under = _lay_under(under, _close(scene, layers, bool(over_away), closes))
        board.put(place, under, True)
    return board.picture


def _close(scene: Scene, layers: Layers, over_away: bool, seconds: float) -> np.ndarray:
    """Return FOX's box alone, this long after it started to close."""
    place = scene.find_fox_box(over_away)
    # From the outer edge of the box toward the clock, whichever side it is on.
    across = (np.arange(scene.width)[place[1]] + 0.5) / scene.scale
    across -= _fox_left(over_away)
    if not over_away:
        across = FOX_WIDE - across
    color, white, ends = (
        at(table, seconds) for table in (FOX_COLOR, FOX_WHITE, FOX_ENDS)
    )
    pixel = 1 / scene.scale
    colored = _find_between(across, -FOX_BEYOND, color, pixel)
    edge = _find_between(across, white, ends, pixel)
    slides = at(FOX_SLIDES, seconds) * scene.scale * (1 if over_away else -1)
    box = moved(_take_box(scene, layers, over_away), slides, 0)
    # As high as the box in its middle.
    high = scene.cut(layers.empty, place)[:, len(across) // 2, 3]
    solid = box[..., 3] * colored, high[:, None] * edge
    closing = np.empty_like(box)
    closing[..., 3] = solid[0] + solid[1]
    share = (solid[1] / np.maximum(closing[..., 3], 1e-3))[..., None]
    closing[..., :3] = box[..., :3] * (1 - share) + np.array(FOX_EDGE) * share
    # The white covers the letters, but for a moment they are there with nothing behind.
    text = moved(scene.cut(layers.text, place), slides, 0)
    there = _find_between(across, -FOX_BEYOND, ends, pixel) - edge
    text[..., 3] *= there * at(FOX_LETTERS, seconds)
    return _lay_under(text, closing)


def _take_box(scene: Scene, layers: Layers, over_away: bool) -> np.ndarray:
    """Return FOX's box with its play clock, but without its text and without the logo.

    That one reaches into its lowest rows, and stays while the box moves.
    """
    place = scene.find_fox_box(over_away)
    box = scene.cut(layers.ground, place).copy()
    above = slice(0, int(np.ceil(FOX_LOGO * scene.scale)))
    box[above] = scene.cut(layers.empty, place)[above]
    return box


def _lay_under(picture: np.ndarray, layer: np.ndarray) -> np.ndarray:
    """Return a picture with a layer behind it, which shows where it is not solid."""
    front = picture[..., 3:].astype(np.float32)
    back = layer[..., 3:] * (1 - front / 255)
    solid = front + back
    colors = picture[..., :3] * front + layer[..., :3] * back
    return np.concatenate([colors / np.maximum(solid, 1e-3), solid], axis=2)


def _move_in(scene: Scene, marks: np.ndarray, inward: float) -> np.ndarray:
    """Return NBC's two arrows this much closer to the middle between them.

    They are further apart around the longer words of a two-point play. Then they also
    go further, so that they still meet.
    """
    columns = np.flatnonzero(marks[..., 3].any(axis=0))
    if not len(columns) or not inward:
        return marks
    middle = (columns[0] + columns[-1] + 1) // 2
    apart = (columns[-1] + 1 - columns[0]) / scene.scale - NBC_MARK
    by = inward * scene.scale * apart / (2 * NBC_REACH)
    left, right = marks.copy(), marks.copy()
    left[:, middle:, 3] = right[:, :middle, 3] = 0
    left, right = moved(left, by, 0), moved(right, -by, 0)
    return join(left, right)


def _wipe_from_middle(scene: Scene, seconds: float, *, gone: float) -> np.ndarray:
    """Paint CBS's change: a seam opens over the old text, and a ring runs after it.

    Both go outward from the middle of the box.
    """
    board = _Board(scene)
    if scene.goes_over and seconds < gone:
        _keep_color(board, scene)
    (new_box, logo), (old_box, old_text) = scene.new_parts, scene.old_parts
    new = scene.cut(new_box, scene.box).astype(np.float32)
    rows, columns = new.shape[:2]
    across = np.arange(columns) + 0.5 + (scene.box[1].start or 0)
    beyond = across / scene.scale - CBS_MIDDLE
    down = (np.arange(rows) + 0.5 + (scene.box[0].start or 0)) / scene.scale

    def within(edge: float | np.ndarray) -> np.ndarray:
        """Return how much of each pixel is not further out than this, on both sides."""
        share = _find_between(beyond, -edge, edge, 1 / scene.scale)
        return np.broadcast_to(share, (rows, columns))

    inner = new.copy()
    ring = _find_ring(np.abs(beyond), down, seconds, 1 / scene.scale)
    bright = np.minimum(new[..., :3] * CBS_BRIGHTER, 255)
    inner[..., :3] += (bright - inner[..., :3]) * ring[..., None]
    text = logo
    if not shows_picture(scene.bar, scene.after):
        text = scene.new.spread_text(at(CBS_SPREAD, seconds))
    inner = write(inner, scene.cut(text, scene.box), at(CBS_NEW, seconds))
    if seconds < gone:
        seam = new.copy()
        seam[..., :3] *= CBS_SEAM
        old = write(*(scene.cut(each, scene.box) for each in (old_box, old_text)))
        inner = mix(seam, inner, within(at(CBS_INNER, seconds)))
        inner = mix(old, inner, within(at(CBS_OUTER, seconds)))
    board.put(scene.box, inner, scene.written[scene.box])
    return board.picture


def _find_ring(
    beyond: np.ndarray, down: np.ndarray, seconds: float, pixel: float
) -> np.ndarray:
    """Return how much there is of CBS's ring at each pixel.

    By how far each column is from the middle of the box, and by its rows.
    """
    # It is further out in the middle row than at the top and the foot.
    out = (1 - np.abs(down / (CBS_ROWS / 2) - 1).clip(0, 1))[:, None]
    ring = np.zeros((len(down), len(beyond)))
    if seconds <= CBS_SOFT_BAND[0][0]:
        return ring
    times, strengths = zip(*CBS_SOFT_BAND, strict=True)
    now = [np.interp(seconds, times, each) for each in zip(*strengths, strict=True)]
    places = beyond - CBS_LEAN * out
    starts = CBS_BANDS[0][0]
    ring += np.interp(beyond - CBS_SOFT_LEAN * out, CBS_SOFT_PLACES, now)
    ring *= _find_between(places, -starts, starts, pixel)
    for number, (left, right, table) in enumerate(CBS_BANDS):
        strength = at(table, seconds)
        if not strength:
            continue
        slope = 1.0
        if not number and seconds > 0.534:
            slope = 1 - CBS_SLOPE + 2 * CBS_SLOPE * (places - left) / (right - left)
        band = _find_between(places, left, right, pixel)
        ring += band * np.clip(strength * slope, 0, 1)
    return ring


def _find_between(
    places: np.ndarray,
    left: float | np.ndarray,
    right: float | np.ndarray,
    pixel: float,
) -> np.ndarray:
    """Return how much of each pixel, of this width, lies between two edges."""
    ends = np.minimum(right, places + pixel / 2)
    return (ends - np.maximum(left, places - pixel / 2)).clip(0, pixel) / pixel


def _cover_with_stripes(scene: Scene, seconds: float, *, gone: float) -> np.ndarray:
    """Paint Prime's change: two stripes run over the box, and fade on the new text."""
    board = _Board(scene)
    box = _find_ground(scene, seconds, gone)
    # A banner is wider than the box for the down, which the stripes stay in.
    inside = down_shape(scene.bar, scene.after, scene.width)[scene.box]
    box = lay(box, scene.cut(scene.old.text, scene.box), at(PRIME_OLD, seconds))
    rows, columns = box.shape[:2]
    across = (np.arange(columns) + 0.5 + (scene.box[1].start or 0)) / scene.scale
    down = (np.arange(rows) + 0.5 + (scene.box[0].start or 0)) / scene.scale
    # Each pixel's place at the height that the tables are for.
    place = across + PRIME_LEAN * (down - PRIME_ROW)[:, None]

    def between(left: float, right: float, soft: float = 0) -> np.ndarray:
        """Return how much of each pixel is between two leaning edges."""
        return _find_between(place, left, right, max(soft, 1 / scene.scale)) * inside

    color = np.array(down_color(scene.bar, scene.after, scene.art), np.float32)
    upper = down < PRIME_HALF
    stripe = np.empty((rows, columns, 4), np.float32)
    stripe[..., :3] = np.minimum(color + PRIME_LIGHTER * upper[:, None], 255)[:, None]
    stripe[..., 3] = 255
    second, first = (
        (at(left, seconds), at(right, seconds))
        for left, right in (
            (PRIME_SECOND_LEFT, PRIME_SECOND_RIGHT),
            (PRIME_FIRST_LEFT, PRIME_FIRST_RIGHT),
        )
    )
    for (left, right), opacity in (
        ((-1000, second[0]), PRIME_BEFORE),
        (second, PRIME_SECOND),
        (first, PRIME_FIRST),
    ):
        share = between(left, right, PRIME_SOFT) * at(opacity, seconds)
        box = lay(box, stripe, share)
    # A light line on the left edge of the second one, and between them once they are
    # close together.
    lines = [second[0]]
    if first[0] - second[1] < 2 * PRIME_LINE:
        lines.append((first[0] + second[1]) / 2)
    white = np.full_like(stripe, 255)
    for x in lines if seconds > PRIME_SECOND_LEFT[0][0] else ():
        line = between(x - PRIME_LINE / 2, x + PRIME_LINE / 2)
        box = lay(box, white, line * at(PRIME_SECOND, seconds) / 2)
    box = lay(box, PRIME_NEW.take(scene, scene.new.text, seconds), inside)
    board.put(scene.box, box, scene.written[scene.box])
    return board.picture


def _fade_arrows(board: _Board, scene: Scene, seconds: float, gone: float) -> None:
    """Let the arrow of the team that had the ball fade, and then the other's come."""
    for side, visitors in ((scene.bar.away, True), (scene.bar.home, False)):
        if side.ball is None:
            continue
        place = scene.find_arrow(side)
        now, before = (
            scene.cut(picture, place) for picture in (scene.now, scene.old.whole)
        )
        if scene.has_ball is visitors:
            share = at(ARROW_COMES, seconds - gone)
            board.put(place, mix(before, now, share), True)
        elif scene.had_ball is visitors:
            share = at(ARROW_GOES, seconds)
            board.put(place, mix(now, before, share), True)


def _move(lasts: float, gone: float, readable: float, **how) -> Change:
    """Return a change whose texts move and fade."""
    return Change(lasts, gone, readable, partial(_move_texts, gone=gone, **how))


# The box of ESPN gets lighter and goes back.
ESPN_LIGHT: Table = (
    (0, 0),
    (0.033, 0.26),
    (0.067, 0.43),
    (0.1, 0.6),
    (0.133, 0.74),
    (0.167, 0.88),
    (0.2, 1),
    (0.267, 1),
    (0.3, 0.98),
    (0.334, 0.9),
    (0.367, 0.82),
    (0.4, 0.74),
    (0.434, 0.67),
    (0.467, 0.6),
    (0.5, 0.54),
    (0.534, 0.43),
    (0.567, 0.35),
    (0.6, 0.23),
    (0.634, 0.15),
    (0.667, 0),
)
# How far on its way to white each place is at the lightest: by how far it is from the
# column in the middle of the box, but at least so much by its row. So it stays shaded.
ESPN_MIDDLE = 491.5
ESPN_ENDS: Table = (
    (40, 0.48),
    (58, 0.56),
    (71, 0.61),
    (85, 0.67),
    (98, 0.75),
    (112, 0.74),
)
ESPN_EDGES: Table = ((11, 0.7), (14, 0), (37, 0), (40, 0.55))
# And how bright each place may be then without that light, against the ends of the box.
ESPN_SHADES: Table = (
    (45, 0.545),
    (58, 0.6),
    (71, 0.66),
    (85, 0.78),
    (98, 0.9),
    (112, 1),
)
ESPN_OLD: Table = (
    (0, 1),
    (0.033, 0.85),
    (0.067, 0.73),
    (0.1, 0.58),
    (0.133, 0.4),
    (0.167, 0.23),
    (0.2, 0),
)
ESPN_NEW: Table = (
    (0.2, 0),
    (0.234, 0.05),
    (0.267, 0.34),
    (0.3, 0.62),
    (0.334, 0.76),
    (0.367, 0.92),
    (0.4, 1),
)
# Its logo and the black of its box come in under the old text: how much there is of the
# logo, of the color that the box had, and of the text.
ESPN_LOGO: Table = (
    (0, 0),
    (0.033, 0.3),
    (0.067, 0.5),
    (0.1, 0.7),
    (0.133, 0.9),
    (0.167, 1),
)
ESPN_BLACK: Table = (
    (0, 1),
    (0.033, 0.6),
    (0.067, 0.5),
    (0.1, 0.3),
    (0.133, 0.1),
    (0.167, 0),
)
ESPN_UNDER: Table = ((0.1, 1), (0.133, 0.8), (0.167, 0.35), (0.2, 0))
_ESPN_LOGO = Change(0.2, 0.2, 0.2, _show_logo)
_ESPN_PLAIN = _Light(ESPN_LIGHT, ESPN_OLD, ESPN_NEW, 0.217)
_ESPN = Change(0.667, 0.2, 0.367, partial(_light_up, gone=0.2, how=_ESPN_PLAIN))
_ESPN_OVER = Change(0.667, 0.2, 0.367, partial(_light_up, gone=0.2, how=_ESPN_PLAIN))
# From the logo back to a text it is another one: the black box first turns gray, and
# gets the team's color only while the logo fades.
_ESPN_FROM_LOGO = _Light(
    light=(
        (0, 0),
        (0.033, 0.05),
        (0.067, 0.19),
        (0.1, 0.33),
        (0.133, 0.47),
        (0.167, 0.6),
        (0.2, 0.69),
        (0.234, 0.77),
        (0.267, 0.77),
        (0.3, 0.75),
        (0.334, 0.73),
        (0.367, 0.66),
        (0.4, 0.59),
        (0.434, 0.51),
        (0.467, 0.4),
        (0.5, 0.31),
        (0.534, 0.22),
        (0.567, 0.11),
        (0.6, 0),
    ),
    old=(
        (0, 1),
        (0.067, 0.97),
        (0.1, 0.9),
        (0.133, 0.76),
        (0.167, 0.6),
        (0.2, 0.42),
        (0.234, 0.15),
        (0.267, 0.05),
        (0.3, 0),
    ),
    new=((0.167, 0), (0.2, 0.1), (0.234, 0.5), (0.267, 0.7), (0.3, 1)),
    turns=0.267,
    color=(
        (0.167, 0),
        (0.2, 0.15),
        (0.234, 0.2),
        (0.267, 0.42),
        (0.3, 0.77),
        (0.334, 0.89),
        (0.5, 0.94),
        (0.6, 1),
    ),
)
_ESPN_BACK = Change(0.6, 0.3, 0.3, partial(_light_up, gone=0.3, how=_ESPN_FROM_LOGO))
_ESPN_BACK_OVER = Change(
    0.6, 0.3, 0.3, partial(_light_up, gone=0.3, how=_ESPN_FROM_LOGO)
)

# Where the letters are on the logos that have a box of their own.
LOGO_LETTERS = {"cbs": (284, 5, 532, 54), "espn": (434, 11, 550, 37)}

# How far NBC's two arrows are from their places, toward the middle between them, and
# how solid they and the texts are.
NBC_OLD_INWARD: Table = (
    (0.067, 0),
    (0.1, 3),
    (0.133, 4),
    (0.167, 7),
    (0.2, 10),
    (0.234, 15),
    (0.267, 20),
    (0.3, 24),
    (0.334, 26),
    (0.367, 28),
)
NBC_OLD_MARKS: Table = ((0.334, 1), (0.4, 0))
NBC_NEW_INWARD: Table = (
    (0.367, 106),
    (0.4, 62),
    (0.434, 54),
    (0.467, 47),
    (0.5, 42),
    (0.534, 34),
    (0.567, 28),
    (0.6, 23),
    (0.634, 18.5),
    (0.667, 15.5),
    (0.7, 12.5),
    (0.734, 10),
    (0.767, 8),
    (0.8, 6.5),
    (0.834, 5),
    (0.867, 4),
    (0.934, 3),
    (0.967, 2),
    (1.03, 0),
)
# They are not there before.
NBC_NEW_MARKS: Table = ((0.366, 0), (0.367, 1))
NBC_OLD: Table = ((0.3, 1), (0.334, 0.4), (0.367, 0))
NBC_NEW: Table = ((0.4, 0), (0.434, 0.1), (0.467, 1))
# How wide one of the arrows is, and how far each is from the middle beside a down.
NBC_MARK = 16
NBC_REACH = 106
# When the new text is all there, and how far its arrows then still are over its ends.
NBC_THERE = 0.467
NBC_OVERLAP = 3
_NBC = Change(1.03, 0.367, 0.467, partial(_move_marks, gone=0.367))
_NBC_OVER = Change(1.03, 0.367, 0.467, partial(_move_marks, gone=0.367))


# CBS's box: the column of its middle and its height. From the middle outward, the outer
# and the inner edge of its seam, and how dark the seam is.
CBS_MIDDLE = 407
CBS_ROWS = 59
CBS_OUTER: Table = (
    (0, 0),
    (0.033, 1),
    (0.067, 5),
    (0.1, 9.5),
    (0.133, 17),
    (0.167, 28),
    (0.2, 48),
    (0.234, 95),
    (0.267, 140),
    (0.3, 146),
)
CBS_INNER: Table = (
    (0.033, 0),
    (0.067, 2),
    (0.1, 5.5),
    (0.133, 9.5),
    (0.167, 16),
    (0.2, 26),
    (0.234, 46),
    (0.267, 95),
    (0.3, 146),
)
CBS_SEAM = 0.76
# Its ring is made of bands, which are there one after the other and fade so too: where
# each starts and ends at the top and the foot of the box, how much further out it is in
# the middle row, and how much there is of it. At its full strength the box is this much
# brighter.
CBS_LEAN = 13
CBS_BRIGHTER = 2
CBS_BANDS: tuple[tuple[float, float, Table], ...] = (
    (
        93,
        114,
        (
            (0.267, 0),
            (0.3, 0.54),
            (0.334, 1),
            (0.534, 1),
            (0.567, 0.93),
            (0.6, 0.78),
            (0.634, 0.6),
            (0.667, 0.47),
            (0.7, 0.34),
            (0.734, 0.22),
            (0.767, 0.15),
            (0.8, 0.06),
            (0.834, 0),
        ),
    ),
    (
        114,
        134,
        (
            (0.367, 0),
            (0.4, 1),
            (0.7, 1),
            (0.734, 0.77),
            (0.767, 0.55),
            (0.8, 0.41),
            (0.834, 0.24),
            (0.867, 0.17),
            (0.9, 0.1),
            (0.934, 0.03),
            (0.967, 0),
        ),
    ),
    (
        134,
        200,
        (
            (0.467, 0),
            (0.5, 1),
            (0.767, 1),
            (0.8, 0.95),
            (0.834, 0.74),
            (0.867, 0.54),
            (0.9, 0.42),
            (0.934, 0.26),
            (0.967, 0.16),
            (1.0, 0.04),
            (1.034, 0),
        ),
    ),
)
# The first of these fades from its inner edge outward, by up to so much.
CBS_SLOPE = 0.2
# Inside them is a soft one: its strength at these places, at these times. It leans
# less.
CBS_SOFT_LEAN = 9
CBS_SOFT_PLACES = (57, 64, 70, 76, 82, 88, 93)
CBS_SOFT_BAND: tuple[tuple[float, tuple[float, ...]], ...] = (
    (0.234, (0, 0, 0, 0, 0, 0, 0)),
    (0.267, (0, 0.1, 0.13, 0.21, 0.26, 0.25, 0.25)),
    (0.3, (0, 0.13, 0.27, 0.47, 0.54, 0.54, 0.54)),
    (0.334, (0, 0.16, 0.36, 0.7, 0.91, 1, 1)),
    (0.367, (0, 0.12, 0.3, 0.63, 0.86, 0.98, 1)),
    (0.4, (0, 0.08, 0.23, 0.52, 0.74, 0.92, 1)),
    (0.434, (0, 0.05, 0.17, 0.42, 0.6, 0.8, 0.95)),
    (0.467, (0, 0.04, 0.12, 0.34, 0.48, 0.66, 0.8)),
    (0.5, (0, 0.03, 0.1, 0.26, 0.38, 0.52, 0.65)),
    (0.534, (0, 0.02, 0.07, 0.18, 0.28, 0.38, 0.5)),
    (0.567, (0, 0.01, 0.05, 0.14, 0.2, 0.28, 0.36)),
    (0.6, (0, 0, 0.03, 0.07, 0.11, 0.17, 0.24)),
    (0.634, (0, 0, 0.01, 0.05, 0.07, 0.12, 0.15)),
    (0.667, (0, 0, 0, 0.03, 0.05, 0.07, 0.1)),
    (0.7, (0, 0, 0, 0.01, 0.02, 0.03, 0.05)),
    (0.734, (0, 0, 0, 0, 0, 0, 0)),
)
CBS_NEW: Table = (
    (0.167, 0),
    (0.2, 0.15),
    (0.234, 0.3),
    (0.267, 0.45),
    (0.3, 0.57),
    (0.334, 0.7),
    (0.367, 0.83),
    (0.4, 0.98),
    (0.434, 1),
)
CBS_SPREAD: Table = (
    (0.267, 0.85),
    (0.3, 0.9),
    (0.334, 0.93),
    (0.367, 0.945),
    (0.4, 0.95),
    (0.434, 0.96),
    (0.5, 0.97),
    (0.6, 0.98),
    (0.7, 0.986),
    (0.8, 0.993),
    (0.9, 1),
)
_CBS = Change(1.034, 0.3, 0.4, partial(_wipe_from_middle, gone=0.3))
_CBS_OVER = Change(1.034, 0.3, 0.4, partial(_wipe_from_middle, gone=0.3))

# Prime's two stripes: their edges at one row, how far they lean to the left in each row
# below it, and how solid they are; also what is left of the second one. Then their
# color, which is lighter in the upper half of the box, how soft their edges are, and
# how wide the light lines on them.
PRIME_ROW = 14
PRIME_LEAN = 0.34
PRIME_FIRST_LEFT: Table = (
    (0, 493),
    (0.033, 475),
    (0.067, 490),
    (0.1, 501),
    (0.133, 510),
    (0.167, 519),
    (0.2, 526),
    (0.234, 531),
    (0.267, 535),
    (0.3, 537),
    (0.334, 539),
    (0.367, 540),
    (0.4, 542),
    (0.434, 544),
    (0.467, 546),
)
PRIME_FIRST_RIGHT: Table = ((0, 493), (0.033, 511), (0.067, 569), (0.1, 640))
PRIME_SECOND_LEFT: Table = (
    (0.067, 360),
    (0.1, 389),
    (0.133, 395),
    (0.167, 401),
    (0.2, 405),
    (0.234, 409),
    (0.267, 413),
    (0.3, 416),
    (0.334, 419),
    (0.367, 421),
    (0.4, 423),
    (0.434, 425),
    (0.467, 429),
)
PRIME_SECOND_RIGHT: Table = (
    (0.033, 360),
    (0.067, 380),
    (0.1, 457),
    (0.133, 490),
    (0.167, 508),
    (0.2, 520),
    (0.234, 527),
    (0.267, 530),
    (0.3, 534),
    (0.334, 536),
    (0.367, 540),
    (0.4, 542),
    (0.434, 544),
    (0.467, 546),
)
PRIME_BEFORE: Table = (
    (0.067, 0),
    (0.1, 0.87),
    (0.133, 0.82),
    (0.167, 0.76),
    (0.2, 0.68),
    (0.234, 0.57),
    (0.267, 0.44),
    (0.3, 0.32),
    (0.334, 0.17),
    (0.367, 0.03),
    (0.4, 0),
)
PRIME_SECOND: Table = (
    (0.2, 1),
    (0.234, 0.95),
    (0.267, 0.89),
    (0.3, 0.83),
    (0.334, 0.72),
    (0.367, 0.61),
    (0.4, 0.44),
    (0.434, 0.26),
    (0.467, 0.11),
    (0.5, 0),
)
PRIME_FIRST: Table = (
    (0.1, 1),
    (0.133, 0.97),
    (0.167, 0.95),
    (0.2, 0.89),
    (0.234, 0.83),
    (0.267, 0.72),
    (0.3, 0.61),
    (0.334, 0.44),
    (0.367, 0.3),
    (0.4, 0.16),
    (0.434, 0),
)
PRIME_HALF = 30.5
PRIME_LIGHTER = 24
PRIME_SOFT = 6
PRIME_LINE = 4
# Its banner: how large its words are and how far each of the two rows still is from its
# place, how much there is of the words that are repeated beside them, and how large the
# banner itself is. All of it is around its middle.
PRIME_MIDDLE = (446.5, 30.7)
PRIME_LARGE = 1.8
PRIME_SIZES: Table = (
    (0.567, 1.8),
    (0.6, 1.7),
    (0.634, 1.6),
    (0.667, 1.45),
    (0.7, 1.25),
    (0.734, 1.2),
    (0.767, 1.1),
    (0.8, 1.05),
    (0.934, 1),
)
PRIME_SHIFTS: Table = (
    (0.033, 89),
    (0.067, 70),
    (0.1, 55),
    (0.133, 40),
    (0.167, 32),
    (0.2, 22),
    (0.234, 15),
    (0.267, 9),
    (0.3, 7),
    (0.334, 2),
    (0.367, 0),
)
PRIME_BESIDE: Table = ((0.567, 1), (0.934, 0))
PRIME_ENDS: Table = ((0.867, 0), (0.934, 1))
PRIME_GROWS: Table = (
    (0.033, 0.93),
    (0.067, 0.95),
    (0.1, 0.965),
    (0.133, 0.975),
    (0.167, 0.99),
    (0.2, 1),
)
_PRIME_BANNER = Change(0.934, 0, 0.934, _shrink_banner)
# The old text fades under the stripes.
PRIME_OLD: Table = (
    (0.1, 1),
    (0.133, 0.8),
    (0.167, 0.55),
    (0.2, 0.4),
    (0.234, 0.35),
    (0.267, 0.16),
    (0.3, 0.07),
    (0.334, 0),
)
PRIME_NEW = _Way(
    right=(
        (0.267, -43),
        (0.3, -40),
        (0.334, -37),
        (0.367, -27),
        (0.4, -17),
        (0.434, -11),
        (0.467, -7),
        (0.5, -4.5),
        (0.534, -2.7),
        (0.567, -1.5),
        (0.6, 0),
    ),
    opacity=(
        (0.234, 0),
        (0.267, 0.2),
        (0.3, 0.38),
        (0.334, 0.55),
        (0.367, 0.8),
        (0.4, 1),
    ),
)
_PRIME = Change(0.6, 0.334, 0.434, partial(_cover_with_stripes, gone=0.334))
_PRIME_OVER = Change(0.6, 0.334, 0.434, partial(_cover_with_stripes, gone=0.334))


# How wide NBC's bar is, and its circle between the two halves: its middle, and how far
# it reaches across and down. What goes with each strip: how solid its text and its
# arrows are, how much lighter it is, up to 255, and how far the half above it is on its
# way to how it looks with a strip. The strip itself is pushed up under the line above
# it: by how many rows, and over how many it is blurred.
NBC_WIDE = 962
# The arrow beside the name of the home team; that of the visitors mirrors it.
NBC_NAME_MARK = (658, 46, 684, 92)
NBC_CIRCLE = (481, 69.5, 75, 67.5)
NBC_LINE = 106
NBC_CLOSES: tuple[Table, ...] = (
    (
        (0, 1),
        (0.033, 0.95),
        (0.067, 0),
        (0.133, 0),
        (0.167, 0.15),
        (0.2, 1),
        (0.234, 0.65),
        (0.267, 0.3),
        (0.3, 0),
    ),
    ((0, 1), (0.033, 0.95), (0.067, 0)),
    (
        (0.1, 0),
        (0.133, 9),
        (0.167, 0),
        (0.2, 20),
        (0.234, 36),
        (0.267, 29),
        (0.3, 32),
        (0.334, 27),
    ),
    ((0.334, 1), (0.367, 0.6), (0.4, 0)),
    ((0.234, 0), (0.267, 2), (0.3, 4), (0.334, 11), (0.367, 21), (0.4, 32)),
    ((0.234, 0), (0.267, 2), (0.3, 4), (0.334, 10), (0.367, 14), (0.4, 4)),
)
NBC_OPENS: tuple[Table, ...] = (
    ((0.2, 0), (0.234, 0.45), (0.267, 1)),
    ((0.2, 0), (0.234, 0.45), (0.267, 1)),
    (
        (0, 0),
        (0.033, 4),
        (0.067, 20),
        (0.1, 30),
        (0.134, 35),
        (0.167, 34),
        (0.2, 29),
        (0.234, 27),
        (0.267, 14),
        (0.3, 4),
        (0.334, 0),
    ),
    ((0, 0), (0.033, 0.1), (0.067, 0.4), (0.1, 0.8), (0.134, 1)),
    (
        (0, 32),
        (0.033, 24),
        (0.067, 15),
        (0.1, 10),
        (0.134, 6),
        (0.167, 3),
        (0.2, 2),
        (0.234, 1),
        (0.267, 0),
    ),
    ((0, 6), (0.033, 12), (0.067, 14), (0.1, 10), (0.134, 6), (0.167, 3), (0.2, 0)),
)


@cache
def _nbc_strips(closes: bool, opens: bool) -> Change:
    """Return NBC's change whose strip fades out, or another one in, or both."""
    since = 0.4 if closes else 0
    lasts = since + (0.334 if opens else 0)
    paint = partial(_swap_strips, opens_at=since)
    readable = since + 0.267 if opens else lasts
    # The clocks are in the circle, which is no part of the old strip.
    return Change(lasts, since, readable, paint, True, ("seconds_left", "play_clock"))


# FOX's box over each team, and how large it is. It closes from the side of the clock:
# where its color ends then, where the white behind that starts and ends, from the box's
# outer edge, and how far the box slides over that edge. Nothing shows further out than
# this much beyond it.
FOX_AWAY, FOX_HOME = 83, 508
FOX_WIDE, FOX_ROWS = 280, 42
# How far its soft edge reaches around it.
FOX_SOFT = 4
FOX_BEYOND = 60
FOX_CLOSED = 0.567
FOX_COLOR: Table = (
    (0, 284),
    (0.033, 278),
    (0.067, 274),
    (0.1, 269),
    (0.133, 262),
    (0.167, 252),
    (0.2, 242),
    (0.234, 230),
    (0.267, 216),
    (0.3, 197),
    (0.334, 174),
    (0.367, 147),
    (0.4, 84),
    (0.434, 22),
    (0.467, -60),
)
# It starts where the color ends, but for a moment in which it is nearly gone.
FOX_WHITE: Table = (
    *(pair for pair in FOX_COLOR if pair[0] < 0.4),
    (0.4, 110),
    (0.434, 44),
    (0.467, -20),
)
FOX_ENDS: Table = (
    (0, 280),
    (0.167, 279),
    (0.2, 275),
    (0.234, 270),
    (0.267, 249),
    (0.3, 226),
    (0.334, 208),
    (0.367, 180),
    (0.4, 110),
    (0.434, 53),
    (0.467, 17),
    (0.5, -3),
    (0.534, -15),
    (0.567, -20),
)
FOX_LETTERS: Table = ((0.434, 1), (0.467, 0))
FOX_SLIDES: Table = (
    (0.133, 0),
    (0.167, -2),
    (0.2, -6),
    (0.234, -10),
    (0.267, -16),
    (0.3, -22),
    (0.334, -30),
    (0.367, -38),
    (0.4, -44),
    (0.467, -56),
)
FOX_EDGE: Color = (247, 249, 246)
# The first row that a logo can reach, with its soft edge.
FOX_LOGO = 36
# The game clock is not in the box, but the play clock is.
FOX_UNSEEN = ("seconds_left",)


@cache
def _fox_box(closes: bool, opens: bool) -> Change:
    """Return FOX's change whose box closes, or opens, or first one, then the other."""
    lasts = FOX_CLOSED * (closes + opens)
    readable = lasts - 0.134 if opens else lasts
    paint = partial(_close_and_open, lasts=lasts)
    gone = 0.467 if closes else 0
    return Change(lasts, gone, readable, paint, True, FOX_UNSEEN)


@cache
def _fox(is_quick: bool, shows_old_box: bool) -> Change:
    """Return FOX's change: the text fades out to the left, and the new one comes back.

    Its box is empty in between. That is cut short on a third down, whose distance is to
    come soon after it. A box that gets another color has the play clock in it.
    """
    earlier = 0.55 if is_quick else 0
    new = _Way(
        right=tuple(
            (seconds - earlier, right)
            for seconds, right in (
                (0.8, 19),
                (0.834, 15),
                (0.867, 11),
                (0.9, 9),
                (0.934, 7),
                (0.967, 5),
                (1.0, 3),
                (1.034, 2),
                (1.068, 1),
                (1.1, 0),
            )
        ),
        opacity=tuple(
            (seconds - earlier, opacity)
            for seconds, opacity in (
                (0.767, 0),
                (0.8, 0.05),
                (0.834, 0.2),
                (0.867, 0.4),
                (0.9, 0.7),
                (0.934, 1),
            )
        ),
    )
    old = _Way(
        right=((0, 0), (0.033, -1), (0.067, -3), (0.1, -9)),
        opacity=((0.033, 1), (0.067, 0.95), (0.1, 0.35), (0.133, 0)),
    )
    change = _move(1.1 - earlier, 0.133, 0.934 - earlier, old=old, new=new)
    return replace(change, shows_old_clocks=shows_old_box, unseen=FOX_UNSEEN)


# The old text slides out to the right, the new one in from the left.
_WORLD_TEXTS = {
    "old": _Way(
        right=(
            (0, 0),
            (0.033, 4),
            (0.067, 14),
            (0.1, 30),
            (0.133, 58),
            (0.167, 96),
            (0.2, 154),
            (0.234, 317),
        )
    ),
    "new": _Way(
        right=(
            (0.2, -317),
            (0.234, -184),
            (0.267, -144),
            (0.3, -110),
            (0.334, -80),
            (0.367, -58),
            (0.4, -40),
            (0.434, -26),
            (0.467, -16),
            (0.5, -8),
            (0.534, -4),
            (0.567, -2),
            (0.6, 0),
        )
    ),
}
_WORLD = _move(0.6, 0.234, 0.5, **_WORLD_TEXTS)
_WORLD_OVER = _move(0.6, 0.234, 0.5, **_WORLD_TEXTS)

# The old text rolls down behind a line above the clock, and the new one fades in.
_NETFLIX_TEXTS = {
    "old": _Way(
        # One for each picture of a broadcast with 60 a second.
        down=tuple(
            (number / 60, rows)
            for number, rows in enumerate(
                (0, 1, 1, 2, 3, 3, 4, 5, 6, 7, 8, 10, 11, 13, 14, 16, 18, 21, 24)
            )
        )
    ),
    "new": _Way(down=((0.25, -5), (0.584, 0)), opacity=((0.25, 0), (0.584, 1))),
    "foot": 42,
}
_NETFLIX = _move(0.584, 0.317, 0.55, **_NETFLIX_TEXTS)
_NETFLIX_OVER = replace(
    _move(0.584, 0.317, 0.55, **_NETFLIX_TEXTS, glow=GLOWS_OVER), shows_old_clocks=True
)

# Netflix's logo: how much of the old text is gone, from its foot up. Then N fades in,
# and each of the others is written, stroke by stroke. For each place in a letter, from
# 0 to 1 across and down, a stroke tells when the pen gets there; not at all if it is
# not on it. Until the end, what is there is moved to the middle.
type Stroke = Callable[[np.ndarray, np.ndarray], np.ndarray]

NETFLIX_WIPED: Table = (
    (0.033, 0),
    (0.067, 0.35),
    (0.1, 0.6),
    (0.133, 0.85),
    (0.167, 1),
)
NETFLIX_FIRST: Table = ((0.3, 0), (0.4, 0.35), (0.467, 0.7), (0.534, 1))
# How large the plate is, the rows of the letters, and where one ends and the next
# starts.
NETFLIX_SIZE = (886, 112)
NETFLIX_ROWS = (12, 44)
NETFLIX_COLUMNS = (385, 404, 422, 440, 456, 472, 482, 500)
# How long a pixel takes to get all its color.
NETFLIX_STROKE = 0.034


def _across(starts: float, ends: float, top: float, foot: float) -> Stroke:
    """Return a stroke from left to right between these rows, or back."""

    def stroke(across: np.ndarray, down: np.ndarray) -> np.ndarray:
        on_it = (down >= top) & (down <= foot)
        return np.where(on_it, starts + (ends - starts) * across, np.inf)

    return stroke


def _down(table: Table, left: float = 0, right: float = 1) -> Stroke:
    """Return a stroke between these columns: when the pen is how far down."""

    def stroke(across: np.ndarray, down: np.ndarray) -> np.ndarray:
        times, rows = zip(*sorted(table, key=lambda pair: pair[1]), strict=True)
        on_it = (across >= left) & (across <= right)
        return np.where(on_it, np.interp(down, rows, times), np.inf)

    return stroke


def _slanted(table: Table, rises: bool) -> Stroke:
    """Return one of the two strokes of an X: when the pen is how far down."""

    def stroke(across: np.ndarray, down: np.ndarray) -> np.ndarray:
        times, rows = zip(*sorted(table, key=lambda pair: pair[1]), strict=True)
        # Each pixel belongs to the stroke that is closer to it.
        is_rising = np.abs(across - (1 - down)) < np.abs(across - down)
        return np.where(is_rising == rises, np.interp(down, rows, times), np.inf)

    return stroke


NETFLIX_STROKES: tuple[tuple[Stroke, ...], ...] = (
    # E: its foot from the right to the left, up its back, and then the other two.
    (
        _across(0.534, 0.467, 0.82, 1),
        _down(((0.52, 1), (0.567, 0.75), (0.6, 0.25), (0.634, 0)), 0, 0.45),
        _across(0.62, 0.667, 0, 1),
    ),
    # T
    (
        _across(0.655, 0.715, 0, 0.17),
        _down(((0.72, 0.17), (0.767, 0.5), (0.834, 0.85), (0.867, 1))),
    ),
    # F
    (
        _across(0.755, 0.81, 0, 0.17),
        _down(
            ((0.81, 0.17), (0.834, 0.4), (0.867, 0.65), (0.934, 0.85), (0.96, 1)),
            0,
            0.45,
        ),
        _across(0.9, 0.93, 0, 1),
    ),
    # L
    (
        _down(
            ((0.834, 0.05), (0.867, 0.25), (0.934, 0.45), (0.967, 0.8), (0.99, 1)),
            0,
            0.45,
        ),
        _across(0.985, 1.005, 0, 1),
    ),
    # I, from its foot up.
    (_down(((1.04, 1), (1.067, 0.7), (1.1, 0.25), (1.125, 0))),),
    # X: first the one that rises, then the other one down.
    (
        _slanted(
            (
                (1.115, 1),
                (1.134, 0.8),
                (1.167, 0.55),
                (1.234, 0.45),
                (1.267, 0.25),
                (1.3, 0.1),
                (1.334, 0),
            ),
            rises=True,
        ),
        _slanted(
            (
                (1.15, 0),
                (1.167, 0.05),
                (1.234, 0.3),
                (1.3, 0.45),
                (1.367, 0.55),
                (1.4, 0.75),
                (1.434, 0.9),
                (1.467, 1),
            ),
            rises=False,
        ),
    ),
)
NETFLIX_SLIDES: Table = (
    (0.467, 48.8),
    (0.6, 45),
    (0.634, 43.8),
    (0.667, 41.3),
    (0.7, 39.2),
    (0.767, 36.3),
    (0.8, 32.9),
    (0.834, 28.8),
    (0.867, 25.3),
    (0.934, 22),
    (0.967, 18.3),
    (1.0, 15.8),
    (1.067, 13),
    (1.1, 10),
    (1.134, 8.3),
    (1.167, 6.7),
    (1.234, 4.6),
    (1.267, 3.8),
    (1.3, 2.1),
    (1.334, 1.25),
    (1.4, 0.4),
    (1.434, 0),
)
_NETFLIX_LOGO = Change(
    1.467 + NETFLIX_STROKE,
    0.167,
    1.467,
    partial(_write_logo, gone=0.167),
    shows_old_clocks=True,
)

# The old text rolls out at the foot of the box, the new one in from its top.
_PRIME_ALONE = _move(
    0.5,
    0.267,
    0.367,
    old=_Way(
        down=(
            (0, 0),
            (0.033, 1),
            (0.067, 2),
            (0.1, 4),
            (0.133, 6),
            (0.167, 10),
            (0.2, 17),
            (0.234, 28),
            (0.267, 50),
        )
    ),
    new=_Way(
        down=(
            (0.2, -50),
            (0.234, -32),
            (0.267, -20),
            (0.3, -12),
            (0.334, -8),
            (0.367, -5),
            (0.4, -3),
            (0.434, -2),
            (0.467, -1),
            (0.5, 0),
        )
    ),
)


def pick(bar: Bar, before: Display, after: Display) -> Change | None:
    """Return how this network goes from one score to the next; None if at once.

    That is so if the down's place says the same, and for a penalty.
    """
    if after.flag or down_says(bar, before) == down_says(bar, after):
        return None
    had_ball, has_ball = shown_ball(bar, before), shown_ball(bar, after)
    goes_over = had_ball is not has_ball
    # For a third down alone, and from there to its distance.
    is_quick = after.down == 3 and (before.down_alone or after.down_alone)
    if shows_picture(bar, after) and bar.plate in _LOGOS:
        return _LOGOS[bar.plate]
    match bar.plate:
        case "fox" | "nbc" if _moves_box(bar, before, after):
            moves = _fox_box if bar.plate == "fox" else _nbc_strips
            return moves(has_box(bar, before), has_box(bar, after))
        case "fox":
            return _fox(is_quick, before.flag or goes_over)
        case "prime" if after.down_alone:
            return _PRIME_ALONE
    # A change to the other team is another one, even if it is painted the same way: one
    # that is under way does not go on to it.
    plain, over = _PLAIN[bar.plate]
    if shows_picture(bar, before):
        plain, over = _FROM_LOGOS.get(bar.plate, (plain, over))
    return over if goes_over else plain


_PLAIN = {
    "cbs": (_CBS, _CBS_OVER),
    "espn": (_ESPN, _ESPN_OVER),
    "nbc": (_NBC, _NBC_OVER),
    "netflix": (_NETFLIX, _NETFLIX_OVER),
    "prime": (_PRIME, _PRIME_OVER),
    "world": (_WORLD, _WORLD_OVER),
}
# The one whose logo does not go like a down.
_FROM_LOGOS = {"espn": (_ESPN_BACK, _ESPN_BACK_OVER)}
# The networks whose logo or banner does not come like a down.
_LOGOS = {"espn": _ESPN_LOGO, "netflix": _NETFLIX_LOGO, "prime": _PRIME_BANNER}
