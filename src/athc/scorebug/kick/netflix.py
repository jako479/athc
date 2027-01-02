"""Netflix's field goal tab.

A box grows out of the bar's end on the side of the team that kicks. At first it is dark
and see-through; it gets the team's color while it comes away from the bar, and then the
distance fades in. On its upper edge is a pill in the team's second color, with the
kicker. In the end the text fades, and the box goes back into the bar.

All was measured on field goals of the Bills and the Broncos, picture by picture. In the
picture our bar is larger than Netflix's and leaves less room beside it, so there the
tab is shorter. Beside the largest ones is no room at all: then the same tab rises out
of the bar's upper edge.
"""

from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import lru_cache
from math import ceil, floor

import numpy as np

from athc.scorebug.changes import Table, along, at
from athc.scorebug.colors import are_alike, pick_art, to_lab
from athc.scorebug.kick.parts import Canvas, Kick, Stage
from athc.scorebug.penalty.parts import Letters, Patch, text_width, write
from athc.scorebug.teams import Color, Pair, find_team

# Left, top, right and bottom.
type Box = tuple[float, float, float, float]
# Returns the colors at these columns and rows of the plate.
type Shades = Callable[[np.ndarray, np.ndarray], np.ndarray]

# The pictures of a broadcast, 30 a second. All times here are counted in them.
RATE = 30
WIDTH = 886
WHITE: Color = (240, 236, 230)
BLACK: Color = (22, 18, 14)

# --- Places ---
# Those across are how far something is from the bar's end, whichever that is. They are
# Netflix's own, and `_Fit` tells where they are beside our bar.
GAP, FAR = 27.9, 374.2
TOP, FOOT, ROUND = 11.9, 73.9, 6
PILL_TOP, PILL_FOOT = -5.2, 22.0
# The box ends here, just behind the bar's faint line, while it is at the bar.
BAR_STARTS = 1.5
# The text, and how wide it is at most; alone, it is in the middle of the box.
TEXT = Letters(19.5, 950, 122, 0, 40, 580, 0.08)
TEXT_FOOT, TEXT_ALONE, TEXT_WIDE = 56.0, 52.7, 289
NAME = Letters(15.5, 900, 125, 0, 100, 530, 0.1)
NAME_FOOT, NAME_WIDE = 16.6, 147
# A text that is too wide first gets narrower letters, down to these, as Netflix's long
# names have them, and only then smaller ones.
TEXT_NARROWEST, NAME_NARROWEST = 100, 60

# --- Our own places, where there is less room ---
# The least gap and the least that is free at each end of the text, what is free at the
# end of the picture, and how small the text can get.
LEAST_GAP, LEAST_MARGIN, END = 11, 13, 3
LEAST_TEXT = 0.6
# The pill never has more of the box's width than this, and the text stays so far inside
# the box. Netflix's always do; those in a shorter box would not while it moves.
MOST_PILL, INSIDE = 0.7, 6
# Above the bar: where the box starts, and how far it is from the bar.
ABOVE_STARTS, ABOVE_GAP = 6, 5

# --- The colors ---
# How light the box is along it, in shares of its color, close to its upper edge and to
# its lower one: a dark patch that leans is nearer to the bar. By places across.
SHADES_TOP, SHADES_FOOT = 30, 66
SHADES: tuple[Table, Table] = (
    (
        (35, 0.79),
        (55, 0.70),
        (75, 0.61),
        (95, 0.55),
        (115, 0.57),
        (135, 0.61),
        (155, 0.65),
        (175, 0.74),
        (195, 0.82),
        (215, 0.91),
        (235, 0.96),
        (255, 0.98),
        (275, 0.98),
        (295, 0.93),
        (315, 0.91),
        (335, 0.87),
        (355, 0.83),
    ),
    (
        (35, 0.73),
        (55, 0.68),
        (75, 0.61),
        (95, 0.59),
        (115, 0.63),
        (135, 0.69),
        (155, 0.78),
        (175, 0.84),
        (195, 0.91),
        (215, 0.95),
        (235, 0.99),
        (275, 0.99),
        (295, 0.96),
        (315, 0.93),
        (335, 0.89),
        (355, 0.86),
    ),
)
# The colors that are not those of the bar: the 49ers' red is lighter on the tab.
OTHERS: dict[Color, Color] = {(118, 1, 0): (169, 0, 0)}
# White is written on the box, so it is never lighter than this; the pill is not darker
# and not lighter than that with a white and a black text.
BOX_LIGHTEST, INK_CHANGES = 50, 57
PILL_GAIN, PILL_BRIGHT = 1.25, 220
# The pill is a little darker at its top than at its foot.
PILL_SHADES = (0.95, 1.02)
# The shadow around the box and the pill: how dark, how far down, and how soft.
BOX_SHADOW = 0.3, 2.0, 4.5
PILL_SHADOW = 0.36, 1.5, 2.5

# --- How it comes ---
# How solid the tab is, and how much of their colors the box and the pill have: the
# rest of them is black.
COVER_COMES: Table = (
    (0, 0),
    (1, 0.12),
    (2, 0.17),
    (3, 0.25),
    (4, 0.32),
    (5, 0.41),
    (6, 0.465),
    (7, 0.535),
    (8, 0.62),
    (9, 0.69),
    (10, 0.76),
    (11, 0.85),
    (12, 0.93),
    (13, 1),
)
BOX_COLOR_COMES: Table = (
    (1, 0.1),
    (2, 0.16),
    (3, 0.2),
    (4, 0.28),
    (5, 0.39),
    (6, 0.47),
    (7, 0.58),
    (8, 0.67),
    (9, 0.73),
    (10, 0.8),
    (11, 0.9),
    (12, 0.96),
    (13, 1),
)
PILL_COLOR_COMES: Table = (
    (2, 0.27),
    (3, 0.32),
    (4, 0.42),
    (5, 0.5),
    (6, 0.58),
    (7, 0.69),
    (8, 0.78),
    (9, 0.87),
    (10, 0.96),
    (11, 1),
)
# Where the box ends away from the bar, and where it ends at the bar.
FAR_COMES: Table = (
    (0, 15),
    (1, 50),
    (2, 86),
    (3, 128),
    (4, 190),
    (5, 249),
    (6, 293.5),
    (7, 321.7),
    (8, 340.6),
    (9, 353.4),
    (10, 361),
    (11, 366),
    (12, 369.3),
    (13, 371.9),
    (14, 373.3),
    (15, 373.9),
    (17, FAR),
)
NEAR_COMES: Table = (
    (3, -2),
    (4, 0.5),
    (5, 5.5),
    (6, 9.5),
    (7, 17.5),
    (8, 24),
    (9, 26.7),
    (10, 27.3),
    (13, GAP),
)
# The same of the pill, which starts in the middle of the box as it is then.
PILL_FAR_COMES: Table = (
    (1, 32),
    (2, 52.5),
    (3, 101),
    (4, 163.5),
    (5, 214),
    (6, 243),
    (7, 262),
    (8, 273),
    (9, 278.5),
    (10, 281),
    (11, 282.7),
    (13, 284),
    (15, 285),
    (17, 285.4),
)
PILL_NEAR_COMES: Table = (
    (1, 31),
    (2, 32),
    (3, 35.5),
    (4, 37.5),
    (5, 54.5),
    (6, 70),
    (7, 85.5),
    (8, 98),
    (9, 107),
    (10, 112.5),
    (11, 116.5),
    (12, 118.5),
    (14, 119.6),
    (17, 119.8),
)
# The middles of the two texts, which creep on for a while.
TEXT_COMES: Table = (
    (10, 194),
    (11, 196.3),
    (12, 197.2),
    (13, 198),
    (14, 198.8),
    (15, 199.5),
    (16, 200),
    (18, 201),
    (20, 201.3),
    (22, 201.6),
    (24, 201.9),
)
NAME_COMES: Table = (
    (4, 130),
    (5, 152.7),
    (6, 170),
    (7, 180.3),
    (8, 188.7),
    (9, 194),
    (10, 195.8),
    (11, 198),
    (13, 200),
    (15, 201.3),
    (18, 202.5),
    (20, 202.9),
)
TEXT_SHOWS: Table = ((9, 0), (10, 0.1), (11, 0.57), (12, 0.88), (13, 1))
NAME_SHOWS: Table = (
    (4, 0),
    (5, 0.12),
    (6, 0.25),
    (7, 0.35),
    (8, 0.5),
    (9, 0.64),
    (10, 0.75),
    (11, 0.91),
    (12, 1),
)
COMES = 24

# --- How it goes ---
# The pill keeps its color.
COVER_GOES: Table = ((8, 1), (9, 0.82), (10, 0.66), (11, 0.46), (12, 0.29), (13, 0))
BOX_COLOR_GOES: Table = ((8, 1), (9, 0.89), (10, 0.75), (11, 0.68), (12, 0.5))
FAR_GOES: Table = (
    (0, FAR),
    (1, 373.1),
    (2, 369),
    (3, 361.7),
    (4, 351.7),
    (5, 337.4),
    (6, 317.2),
    (7, 287.6),
    (8, 237.7),
    (9, 152.5),
    (10, 89.5),
    (11, 51.5),
    (12, 23),
    (13, 5),
)
NEAR_GOES: Table = (
    (0, GAP),
    (1, 26.6),
    (2, 24.4),
    (3, 20.4),
    (4, 15.6),
    (5, 9.7),
    (6, 3.3),
    (7, -2),
)
PILL_FAR_GOES: Table = (
    (0, 285.4),
    (1, 284),
    (2, 280.5),
    (3, 276),
    (4, 269.2),
    (5, 262),
    (6, 250.7),
    (7, 233),
    (8, 199),
    (9, 128),
    (10, 57),
    (11, 36),
    (12, 20),
)
PILL_NEAR_GOES: Table = (
    (0, 119.8),
    (1, 118.3),
    (2, 116),
    (3, 109.4),
    (4, 101),
    (5, 90.4),
    (6, 75),
    (7, 57.4),
    (8, 38.3),
    (9, 22.3),
    (10, 29.5),
    (11, 8.5),
    (12, -7),
)
TEXT_GOES: Table = (
    (0, 201.9),
    (1, 200.1),
    (2, 195.7),
    (3, 190.2),
    (4, 183.5),
    (5, 169.8),
    (6, 155),
)
NAME_GOES: Table = (
    (0, 202.9),
    (1, 200.5),
    (2, 196.8),
    (3, 191),
    (4, 183.5),
    (5, 171.4),
    (6, 156.8),
    (7, 142.4),
    (8, 116.4),
    (9, 72),
)
TEXT_FADES: Table = ((4, 1), (5, 0.5), (6, 0))
NAME_FADES: Table = ((7, 1), (8, 0.85), (9, 0.45), (10, 0))
# How much closer to the bar the dark patch gets; while the box comes, it goes with the
# end at the bar.
PATCH_GOES: Table = (
    (0, 0),
    (1, 2),
    (2, 4),
    (3, 9),
    (4, 15.5),
    (5, 22.5),
    (6, 27.5),
    (7, 34.5),
    (8, 40),
    (9, 65),
)
GOES = 13


@dataclass(frozen=True)
class _Now:
    """Where everything is at this moment beside Netflix's own bar."""

    cover: float
    box_color: float
    pill_color: float
    near: float
    far: float
    pill_near: float
    pill_far: float
    text: float
    name: float
    text_shows: float
    name_shows: float
    patch: float


@dataclass(frozen=True)
class _Fit:
    """Where Netflix's places are beside our bar, or above it."""

    # Whether the tab is above the bar, as there is no room beside it.
    is_above: bool
    # Where the box starts and ends, from the bar.
    gap: float
    far: float
    # How wide the text can be.
    text_wide: float

    def place(self, place: float) -> float:
        """Return how far from the bar something is here."""
        if place < 0:
            return place
        return float(np.interp(place, (0, GAP, FAR), (0, self.gap, self.far)))

    def place_back(self, places: np.ndarray) -> np.ndarray:
        """Return where on Netflix's box these places of this one are."""
        return np.interp(places, (self.gap, self.far), (GAP, FAR))


@dataclass(frozen=True)
class _Places:
    """Where everything is on the plate."""

    box: Box
    pill: Box
    # The middles of the two texts, how large they are, of their size at rest, and how
    # far down they are from where they belong.
    text: float
    text_size: float
    name: float
    name_size: float
    down: float
    # All of it only shows in here: it comes from behind the bar.
    inside: Box


@dataclass(frozen=True)
class _Colors:
    """What a team's tab is painted with."""

    box: Color
    pill: Color
    name: Color


def _come(now: float) -> _Now:
    """Return where everything is so many pictures after the start."""
    near = at(NEAR_COMES, now)
    return _Now(
        at(COVER_COMES, now),
        at(BOX_COLOR_COMES, now),
        at(PILL_COLOR_COMES, now),
        near,
        at(FAR_COMES, now),
        at(PILL_NEAR_COMES, now),
        at(PILL_FAR_COMES, now),
        at(TEXT_COMES, now),
        at(NAME_COMES, now),
        at(TEXT_SHOWS, now),
        at(NAME_SHOWS, now),
        GAP - near,
    )


def _go(now: float) -> _Now:
    """Return where everything is so many pictures after it began to go."""
    return _Now(
        at(COVER_GOES, now),
        at(BOX_COLOR_GOES, now),
        1,
        at(NEAR_GOES, now),
        at(FAR_GOES, now),
        at(PILL_NEAR_GOES, now),
        at(PILL_FAR_GOES, now),
        at(TEXT_GOES, now),
        at(NAME_GOES, now),
        at(TEXT_FADES, now),
        at(NAME_FADES, now),
        at(PATCH_GOES, now),
    )


REST = _come(COMES)


def paint(canvas: Canvas, stage: Stage) -> None:
    """Lay the tab on the canvas, and the bar on its end."""
    since, leaves = stage.tab.since, stage.tab.leaves
    if since is not None and stage.field_goal.yards is not None:
        now = _come(since * RATE) if leaves is None else _go(leaves * RATE)
        # Also at the very start, when nothing shows yet: then the texts are written.
        _lay_tab(canvas, stage, now)
    canvas.lay_bar()


@lru_cache(maxsize=8)
def find_fit(room: float) -> _Fit:
    """Return where the tab is with so much room beside the bar.

    With less of it first the gap gets smaller, then what is free around the text, and
    then the text. Before that is too small to be read, the tab goes above the bar,
    where it is as large as Netflix's.
    """
    wide = FAR - GAP
    far = min(FAR, room - END)
    gap = min(max(far - wide, LEAST_GAP), GAP)
    margin = min(max((far - gap - TEXT_WIDE) / 2, LEAST_MARGIN), (wide - TEXT_WIDE) / 2)
    text_wide = far - gap - 2 * margin
    if text_wide < LEAST_TEXT * TEXT_WIDE:
        return _Fit(True, ABOVE_GAP, ABOVE_GAP + FOOT - TOP, TEXT_WIDE)
    return _Fit(False, gap, far, text_wide)


def _lay_tab(canvas: Canvas, stage: Stage, now: _Now) -> None:
    """Lay the box and what is written on it, and the pill if the kicker is known."""
    scale, field_goal = stage.scale, stage.field_goal
    name = find_name(field_goal.first_name, field_goal.last_name)
    fit, colors = find_fit(stage.room), find_colors(stage)
    find = _find_above if fit.is_above else _find_beside
    places, rest = (find(fit, each, field_goal.by_away) for each in (now, REST))
    inside = places.inside

    shades = _shade_box(fit, now, rest, field_goal.by_away, colors.box)
    _lay_shape(canvas, places.box, ROUND, shades, now.cover, BOX_SHADOW, inside)

    def lay_text(
        text: str, letters: Letters, middle: float, foot: float, color: Color
    ) -> Patch:
        """Return a text where it is at rest."""
        return write(scale, text, letters, (middle, foot + rest.down), color)

    text = f"{field_goal.yards} YD ATTEMPT"
    letters = narrow(text, TEXT, fit.text_wide, TEXT_NARROWEST)
    # A smaller text stays in the middle of the one that it is in place of.
    foot = TEXT_FOOT if name else TEXT_ALONE
    foot -= (TEXT.height - letters.height) / 2
    canvas.lay(
        lay_text(text, letters, rest.text, foot, WHITE),
        right=places.text - rest.text,
        down=places.down - rest.down,
        size=places.text_size,
        opacity=now.text_shows,
        inside=inside,
    )
    if not name or now.pill_far - now.pill_near <= 1:
        return
    shades = _shade_pill(places.pill, now, colors.pill)
    _lay_shape(canvas, places.pill, WIDTH, shades, now.cover, PILL_SHADOW, inside)
    letters = narrow(name, NAME, NAME_WIDE, NAME_NARROWEST)
    foot = NAME_FOOT - (NAME.height - letters.height) / 2
    canvas.lay(
        lay_text(name, letters, rest.name, foot, colors.name),
        right=places.name - rest.name,
        down=places.down - rest.down,
        size=places.name_size,
        opacity=now.name_shows,
        inside=places.pill,
    )


def _find_beside(fit: _Fit, now: _Now, by_away: bool) -> _Places:
    """Return where everything is beside the bar."""

    def across(place: float) -> float:
        """Return the column of something so far from the bar's end."""
        return -place if by_away else WIDTH + place

    def between(one: float, other: float, top: float, foot: float) -> Box:
        return min(one, other), top, max(one, other), foot

    near, far = fit.place(now.near), fit.place(now.far)
    middle = across(fit.place((now.pill_near + now.pill_far) / 2))
    wide = now.pill_far - now.pill_near
    half = min(wide, (far - max(near, 0)) * MOST_PILL) / 2
    size = min((far - near - 2 * INSIDE) / fit.text_wide, 1)
    beside = INSIDE + fit.text_wide * max(size, 0) / 2
    text = min(max(fit.place(now.text), near + beside), far - beside)
    return _Places(
        between(across(near), across(far), TOP, FOOT),
        (middle - half, PILL_TOP, middle + half, PILL_FOOT),
        across(text),
        size,
        across(fit.place(now.name)),
        2 * half / wide,
        0,
        between(across(-BAR_STARTS), across(WIDTH), -WIDTH, WIDTH),
    )


def _find_above(fit: _Fit, now: _Now, by_away: bool) -> _Places:
    """Return where everything is above the bar.

    What goes away from the bar's end on Netflix goes upward here.
    """
    wide = FAR - GAP
    left = ABOVE_STARTS if by_away else WIDTH - ABOVE_STARTS - wide
    middle, half = left + wide / 2, (now.pill_far - now.pill_near) / 2
    top = -fit.place(now.far)
    down = top - TOP
    return _Places(
        (left, top, left + wide, -fit.place(now.near)),
        (middle - half, PILL_TOP + down, middle + half, PILL_FOOT + down),
        middle,
        1,
        middle,
        1,
        down,
        (-WIDTH, -WIDTH, 2 * WIDTH, 2 * BAR_STARTS),
    )


def _shade_box(
    fit: _Fit, now: _Now, rest: _Places, by_away: bool, color: Color
) -> Shades:
    """Return what gives the box its colors, with the dark patch nearer to the bar."""
    left, top, right, _ = rest.box

    def shade(columns: np.ndarray, rows: np.ndarray) -> np.ndarray:
        if fit.is_above:
            # As if it lay beside the bar.
            places = GAP + (right - columns if by_away else columns - left)
            down = rows - top + TOP
        else:
            places = fit.place_back(-columns if by_away else columns - WIDTH)
            places, down = places + now.patch, rows
        upper, lower = (along(table, places).astype(np.float32) for table in SHADES)
        share = (down - SHADES_TOP) / (SHADES_FOOT - SHADES_TOP)
        share = share.clip(-0.5, 1.2).astype(np.float32)[:, None]
        light = upper + (lower - upper) * share
        return light[..., None] * (np.array(color, np.float32) * now.box_color)

    return shade


def _shade_pill(pill: Box, now: _Now, color: Color) -> Shades:
    """Return what gives the pill its colors."""

    def shade(_: np.ndarray, rows: np.ndarray) -> np.ndarray:
        light = np.interp(rows, (pill[1], pill[3]), PILL_SHADES).astype(np.float32)
        return light[:, None, None] * (np.array(color, np.float32) * now.pill_color)

    return shade


def _lay_shape(
    canvas: Canvas,
    box: Box,
    radius: float,
    shades: Shades,
    cover: float,
    shadow: tuple[float, float, float],
    inside: Box,
) -> None:
    """Lay a rectangle with round corners, as solid as this, with a shadow around it."""
    if cover <= 0:
        return
    scale = canvas.scale
    dark, sinks, soft = shadow
    left, top = floor((box[0] - soft) * scale), floor((box[1] - soft) * scale)
    right = ceil((box[2] + soft) * scale)
    foot = ceil((box[3] + soft + sinks) * scale)
    columns = (np.arange(left, max(right, left + 1), dtype=np.float32) + 0.5) / scale
    rows = (np.arange(top, max(foot, top + 1), dtype=np.float32) + 0.5) / scale
    solid = (0.5 - _find_way(columns, rows, box, radius) * scale).clip(0, 1)
    # None of the shadow is under the shape, which is see-through at first.
    way = _find_way(columns, rows - sinks, box, radius)
    shade = np.minimum(((soft - way) / (2 * soft)).clip(0) ** 2 * 2, 1)
    share = solid + shade * (1 - solid) * dark
    pixels = np.empty((len(rows), len(columns), 4), np.float32)
    pixels[..., :3] = shades(columns, rows)
    # The shadow is black.
    pixels[..., :3] *= (solid / np.maximum(share, 1e-3))[..., None]
    pixels[..., 3] = share * 255
    canvas.lay(Patch(pixels, left, top), opacity=cover, inside=inside)


def _find_way(
    columns: np.ndarray, rows: np.ndarray, box: Box, radius: float
) -> np.ndarray:
    """Return how far each place is from the edge of a box; inside it is negative."""
    half = (box[2] - box[0]) / 2, (box[3] - box[1]) / 2
    radius = max(min(radius, *half), 0)
    beyond = np.abs(columns - (box[0] + box[2]) / 2) - half[0] + radius
    below = np.abs(rows - (box[1] + box[3]) / 2)[:, None] - half[1] + radius
    corner = np.hypot(beyond.clip(0)[None], below.clip(0))
    return corner + np.maximum(beyond[None], below).clip(None, 0) - radius


@lru_cache(maxsize=32)
def narrow(text: str, letters: Letters, room: float, narrowest: float) -> Letters:
    """Return letters in which a text fits in its room.

    They get narrower, as Netflix has them in a long name, and then also smaller.
    """
    if text_width(text, letters) <= room:
        return letters
    fits, wide = narrowest, letters.width
    # Each width is another font, which takes a while to get.
    while wide - fits > 2:
        middle = (fits + wide) / 2
        if text_width(text, replace(letters, width=middle)) > room:
            wide = middle
        else:
            fits = middle
    letters = replace(letters, width=fits)
    smaller = min(room / text_width(text, letters), 1)
    return replace(letters, height=letters.height * smaller)


def find_name(first: str, last: str) -> str:
    """Return a kicker as he is written, such as "T. BASS"; empty if he is unknown."""
    last = " ".join(last.upper().split())
    first = first.strip().upper()
    return f"{first[0]}. {last}" if first and last else last


def find_colors(stage: Stage) -> _Colors:
    """Return what the tab of the team that kicks is painted with."""
    display = stage.display
    if stage.field_goal.by_away:
        team = find_team(display.away_name, display.away_nickname)
    else:
        team = find_team(display.home_name, display.home_nickname)
    pairs = {"helmet": team.pnfl, "classic": team.classic}
    return _pick_colors(
        stage.paint.color, pairs.get(pick_art(team, stage.art), team.modern)
    )


@lru_cache(maxsize=64)
def _pick_colors(own: Color, pair: Pair) -> _Colors:
    """Return the colors of a tab for a team with this color on the bar.

    The pill has the other one of its two: that is the first one for a team that has the
    second one on the bar. It is white if both are like the box.
    """
    box = OTHERS.get(own, own)
    while to_lab(box)[0] > BOX_LIGHTEST:
        box = _times(box, 0.97)
    pill = WHITE
    for color in (pair.alternate, pair.primary):
        bright = _times(color, min(PILL_GAIN, PILL_BRIGHT / max(*color, 1)))
        if not are_alike(box, bright) and not are_alike(own, color):
            pill = bright
            break
    return _Colors(box, pill, BLACK if to_lab(pill)[0] >= INK_CHANGES else WHITE)


def _times(color: Color, share: float) -> Color:
    """Return a color so many times as bright."""
    red, green, blue = (min(round(each * share), 255) for each in color)
    return red, green, blue


KICK = Kick(
    paint,
    rise=ABOVE_GAP + FOOT - PILL_TOP + 1,
    reach=FAR + 5.5,
    tab=COMES / RATE,
    tab_goes=GOES / RATE,
)
