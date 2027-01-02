"""FOX's field goal tab, and its tab for the wind.

The distance is in a box of its own in the kicking team's color, which slides out from
behind the box for the down and ends above the clock. For the wind the down's box sinks
out of sight, a wide dark tab grows out of its foot, and a strip behind the timeouts
tells who has the ball.

Measured on games of the 2026 season, whose pictures have a pixel for each of the plate.
"""

from dataclasses import replace
from functools import lru_cache

import numpy as np

from athc.scorebug.bars import has_box, paint_sides, shown_ball
from athc.scorebug.changes import Table, at
from athc.scorebug.colors import LIGHT, to_lab
from athc.scorebug.display import Display, FieldGoal, Play, Wind
from athc.scorebug.kick.parts import Canvas, Kick, Stage, Times, by_picture
from athc.scorebug.penalty.parts import (
    Letters,
    Patch,
    Point,
    fill,
    text_width,
    write,
)
from athc.scorebug.teams import Color

WHITE: Color = (250, 251, 250)
# What is written on a color too light for white, which no team has on FOX itself.
INK: Color = (13, 28, 41)
# What a lower corner is rounded with.
CORNER = 4.5

# Everything mirrors around the clock. The rest is for a team on the left: the columns
# of its down's box, and the tab beside it.
MIRROR = 871
BOX_LEFT, DOWN_EDGE = 84, 363
TAB_LEFT, TAB_RIGHT, TAB_FOOT = 367, 504.5, 42
# How far the outer edge of the tab is from its place while it comes, and its text,
# which is ahead of it.
TAB_COMES = by_picture(
    *(141.5, 136, 115.4, 95.5, 79.5, 65.6, 53.8, 43.9, 35.7, 29.2, 23.7, 18.9, 14.6),
    *(10.6, 7.3, 4.7, 2.8, 1.6, 0.9, 0.3, 0),
)
TEXT_FOLLOWS = by_picture(
    *(46, 37, 29.7, 23.5, 18.5, 14.5, 10.8, 7.8, 5.5, 3.5, 2, 1, 0.3, 0), first=4
)
TEXT_COMES = by_picture(0, 0.03, 0.43, 0.9, 1, first=3)
# The text is still a little smaller at first, and gets smaller again when it goes.
TEXT_GROWS = by_picture(0.8, 0.885, 0.945, 0.985, 1, first=4)
TEXT_SHRINKS = by_picture(1, 0.97, 0.9, first=2)
# How wide the gap between the two boxes is meanwhile. Below 0 they are one: the tab
# then covers the soft edge of the other box.
GAP, JOINED = 4, -1.5
GAP_OPENS = by_picture(JOINED, 1.8, 3.3, 4, 4.4, 5, 5, 5, 5, 5, GAP, first=7)
# The same while it goes. There the gap gets wider, until the tab is behind the box.
TAB_GOES = by_picture(0, 0, 1.4, 1.8, 3.5, 9, 33.5, 62.1, 93.8, 125.9, 141.5)
GAP_GOES: Table = ((0.067, GAP), (0.1, 5), (0.133, 6.5), (0.167, 3), (0.18, JOINED))
TEXT_MOVES = by_picture(0, 1.75, 4.75, 11.25, 20)
TEXT_GOES = by_picture(1, 0.93, 0.46, 0.02, 0, first=1)

# The two lines of the tab, with their feet and what is free between two words.
NUMBER = Letters(14.5, 1000, 114, size=85, open=455)
UNIT = Letters(11.7, 1000, 141, size=100, open=411, gap=-0.02)
LINE = Letters(14.2, 1000, 130, size=90, open=412)
FEET = (19.9, 37.9)
UNIT_SPACE = 6

# The wide tab: its columns and rows, which are not quite those of the down's box.
WIDE_LEFT, WIDE_RIGHT, WIDE_TOP, WIDE_FOOT = 83.8, 788.5, -1.2, 42.3
WIDE_MIDDLE = (WIDE_LEFT + WIDE_RIGHT) / 2
WIDE: Color = (21, 40, 50)
WIDE_INK: Color = (227, 232, 237)
WIND = Letters(19.8, 1000, 143, size=40, open=418, gap=0.025)
WIND_NUMBER = Letters(19.8, 960, 131, size=63, open=403, gap=0.018)
WIND_FOOT, WIND_SPACE = 30.7, 8.5
# How large it is while it grows out of the middle of its foot, and how wide the box is
# then, which starts narrower. The text comes in with it.
WIDE_GROWS = by_picture(
    *(0, 0.03, 0.085, 0.21, 0.385, 0.54, 0.67, 0.77, 0.84, 0.9, 0.94, 0.97, 0.99, 1),
    first=3,
)
WIDE_WIDENS = by_picture(
    *(0, 0.031, 0.064, 0.171, 0.325, 0.474, 0.607, 0.707, 0.79, 0.862, 0.919, 0.962),
    *(0.989, 0.998, 1),
    first=3,
)
WIND_COMES = by_picture(
    *(0, 0.07, 0.14, 0.22, 0.35, 0.45, 0.58, 0.67, 0.82, 0.87, 0.94, 0.98, 1), first=5
)
WIDE_SHRINKS = by_picture(1, 0.98, 0.91, 0.733, 0.54, 0.38, 0.24, 0.14, 0.07, 0.03, 0)
WIDE_NARROWS = by_picture(
    *(1, 0.979, 0.893, 0.696, 0.488, 0.331, 0.221, 0.136, 0.073, 0.044, 0)
)
WIND_GOES = by_picture(1, 0.98, 0.76, 0.4, 0.1, 0)

# How far the down's box has sunk, and the line below it at which it ends. On its way
# back it goes too far and swings.
SUNK = 50
SINK_LINE = 49.5
# How far the soft edge of that box reaches around it.
BOX_SOFT = 4
BOX_SINKS = by_picture(0, 2, 4, 10, 20, 31, 39, 44.5, 47, 49, SUNK)
BOX_RISES = by_picture(
    *(SUNK, 48.5, 46, 42, 30, 20, 12, 6, 3.5, -1.5, -2.3, 0, 1.5, 1, -0.3, 0), first=4
)
# The strip behind the timeouts of the team with the ball, for one on the left. It comes
# down from behind a line just above it: how far it is still up.
STRIP = (85.5, 144.7, 362, 167.3)
STRIP_LINE = 141
STRIP_UP = 27
STRIP_COMES = by_picture(STRIP_UP, 21, 15, 9, 5, 3, 1, 0.3, 0, first=5)
STRIP_GOES = by_picture(0, 0.5, 3, 8.5, STRIP_UP, first=3)


def paint(canvas: Canvas, stage: Stage) -> None:
    """Lay the bar with the tab or the wind on the canvas."""
    blows = stage.blows
    is_over = blows.leaves is not None and blows.leaves >= KICK.wind_goes
    if not blows.since or stage.bare is None or is_over:
        canvas.lay_bar()
    else:
        _blow(canvas, stage, stage.bare)
    if stage.tab.since is not None:
        _lay_tab(canvas, stage)


def _lay_tab(canvas: Canvas, stage: Stage) -> None:
    """Lay the distance beside the down's box, as far as it has come out of it."""
    since, leaves = stage.tab.since or 0, stage.tab.leaves
    hidden, gap = at(TAB_COMES, since), at(GAP_OPENS, since)
    text, opacity = at(TEXT_FOLLOWS, since), at(TEXT_COMES, since)
    size = at(TEXT_GROWS, since)
    if leaves is not None:
        hidden, gap = at(TAB_GOES, leaves), at(GAP_GOES, leaves)
        text, opacity = at(TEXT_MOVES, leaves), at(TEXT_GOES, leaves)
        size = at(TEXT_SHRINKS, leaves)
    by_away, color = stage.field_goal.by_away, stage.paint.color
    way = 1 if by_away else -1
    box = _draw_tab(canvas.scale, by_away, color)
    # Each half of it keeps to its own edge, as the two do not move alike.
    outer, inner = TAB_RIGHT - hidden, DOWN_EDGE + gap
    if outer <= DOWN_EDGE:
        return
    near = min(DOWN_EDGE, inner)
    half = max((outer + inner) / 2, near)
    for right, columns in (
        (gap - GAP, (near, half)),
        (-hidden, (half, TAB_RIGHT + 1)),
    ):
        left, end = _on_side(*columns, by_away)
        canvas.lay(box, right=right * way, inside=(left, 0, end, TAB_FOOT + 1))
    # The text can be wider than what has come out of the box, and is not cut off there.
    left, end = _on_side(DOWN_EDGE, TAB_RIGHT + 1, by_away)
    inside = left, 0, end, TAB_FOOT + 1
    middle = sum(_on_side(TAB_LEFT, TAB_RIGHT, by_away)) / 2, TAB_FOOT / 2
    for patch in _write_tab(canvas.scale, by_away, _say(stage.field_goal), color):
        _lay_sized(canvas, patch, middle, size, opacity, inside, right=-text * way)


def _on_side(left: float, right: float, by_away: bool) -> tuple[float, float]:
    """Return these columns of a team on the left for the one that it is."""
    return (left, right) if by_away else (MIRROR - right, MIRROR - left)


@lru_cache(maxsize=4)
def _draw_tab(scale: float, by_away: bool, color: Color) -> Patch:
    """Return the box for the distance, with its upper corners cut off above the bar."""
    left, right = _on_side(TAB_LEFT, TAB_RIGHT, by_away)
    corners = (left, -2 * CORNER), (right, TAB_FOOT)
    return fill(scale, corners, color, radius=CORNER)


def _say(field_goal: FieldGoal) -> str:
    """Return the first line of the tab."""
    return "FIELD GOAL" if field_goal.yards is None else f"{field_goal.yards} YD"


@lru_cache(maxsize=4)
def _write_tab(
    scale: float, by_away: bool, first: str, color: Color
) -> tuple[Patch, ...]:
    """Return the two lines of the tab."""
    middle = sum(_on_side(TAB_LEFT, TAB_RIGHT, by_away)) / 2
    ink = INK if to_lab(color)[0] >= LIGHT else WHITE
    number, _, unit = first.partition(" ")
    words = ((first, LINE),)
    if number.isdigit():
        words = (number, NUMBER), (unit, UNIT)
    return (
        *_write_line(scale, words, UNIT_SPACE, (middle, FEET[0]), ink),
        write(scale, "ATTEMPT", LINE, (middle, FEET[1]), ink),
    )


def _write_line(
    scale: float,
    words: tuple[tuple[str, Letters], ...],
    space: float,
    place: Point,
    ink: Color,
) -> tuple[Patch, ...]:
    """Return words with letters of their own in one line, in the middle of a place."""
    x, foot = place
    wides = [text_width(word, letters) for word, letters in words]
    x -= (sum(wides) + space * (len(words) - 1)) / 2
    patches = []
    for (word, letters), wide in zip(words, wides, strict=True):
        patches.append(write(scale, word, letters, (x, foot), ink, before=0))
        x += wide + space
    return tuple(patches)


def _blow(canvas: Canvas, stage: Stage, bare: np.ndarray) -> None:
    """Lay the wind on the canvas, with the bar that makes room for it."""
    times = stage.blows
    there = has_box(stage.bar, stage.display)
    ball = shown_ball(stage.bar, stage.display)
    up = _now(times, STRIP_COMES, STRIP_GOES)
    if there and ball is not None and up < STRIP_UP:
        strip = _draw_strip(canvas.scale, ball, _find_color(stage, ball))
        canvas.lay(strip, down=-up, inside=(0, STRIP_LINE, MIRROR, STRIP[3] + 1))
    # What the bar has in its upper rows, such as a high logo, comes last. The clocks on
    # the bare one can be old, so no more than that is taken from it.
    rows = round(SUNK * stage.scale)
    bar = stage.now.copy()
    bar[:rows] = 0
    canvas.lay_bar(bar)
    sunk = _now(times, BOX_SINKS, BOX_RISES)
    if there and sunk < SUNK:
        inside = 0, -KICK.rise, MIRROR, SINK_LINE
        canvas.lay(_cut_box(stage, bare[:rows], ball), down=sunk, inside=inside)
    size = _now(times, WIDE_GROWS, WIDE_SHRINKS)
    wide = _now(times, WIDE_WIDENS, WIDE_NARROWS) * (WIDE_RIGHT - WIDE_LEFT) / 2
    opacity = _now(times, WIND_COMES, WIND_GOES)
    # No edge is cut at rest.
    wide += size >= 1
    inside = WIDE_MIDDLE - wide, -KICK.rise, WIDE_MIDDLE + wide, WIDE_FOOT + 1
    foot = WIDE_MIDDLE, WIDE_FOOT
    _lay_sized(canvas, _draw_wide(canvas.scale), foot, size, 1, inside)
    for patch in _write_wind(canvas.scale, stage.wind):
        _lay_sized(canvas, patch, foot, size, opacity, inside)
    used = np.flatnonzero(bare[:rows, :, 3].any(axis=1))
    if len(used):
        canvas.lay(Patch(bare[used[0] : rows], 0, int(used[0])))


def _now(times: Times, comes: Table, goes: Table) -> float:
    """Return the value of the table for coming, or of the one for going away."""
    if times.leaves is not None:
        return at(goes, times.leaves)
    return at(comes, times.since or 0)


def _lay_sized(
    canvas: Canvas,
    patch: Patch,
    around: Point,
    size: float,
    opacity: float,
    inside: tuple[float, float, float, float],
    right: float = 0,
) -> None:
    """Lay a patch in another size around a place on the plate, and moved with it."""
    high, wide = patch.pixels.shape[:2]
    across = (patch.left + wide / 2) / canvas.scale
    down = (patch.top + high / 2) / canvas.scale
    canvas.lay(
        patch,
        right=(around[0] - across) * (1 - size) + right,
        down=(around[1] - down) * (1 - size),
        size=size,
        opacity=opacity,
        inside=inside,
    )


def _find_color(stage: Stage, ball: bool | None) -> Color:
    """Return the color of the down's box, which is that of the team with the ball."""
    if ball is None:
        return stage.bar.box_color
    return paint_sides(stage.bar, stage.display, stage.art)[0 if ball else 1].color


def _cut_box(stage: Stage, bare: np.ndarray, ball: bool | None) -> Patch:
    """Return the down's box alone, as it is behind what the bare bar has there too.

    Where that hides it, such as a high logo, it is filled. The box is on the right if
    nobody has the ball.
    """
    left, right = _on_side(BOX_LEFT, DOWN_EDGE, bool(ball))
    # With its soft edge.
    first = max(round((left - BOX_SOFT) * stage.scale), 0)
    columns = slice(first, round((right + BOX_SOFT) * stage.scale))
    whole, front = (
        each[: len(bare), columns].astype(np.float32) for each in (stage.now, bare)
    )
    hides = front[..., 3:] / 255
    solid = (whole[..., 3:] - front[..., 3:]).clip(0) / (1 - hides).clip(0.5)
    colors = whole[..., :3] * whole[..., 3:] - front[..., :3] * front[..., 3:]
    colors /= (solid * (1 - hides)).clip(1)
    box = np.concatenate([colors.clip(0, 255), solid.clip(0, 255)], axis=2)
    filled = np.zeros_like(box)
    inside = (round(each * stage.scale) - first for each in (left, right))
    place = slice(round(TAB_FOOT * stage.scale)), slice(*inside)
    filled[place] = *_find_color(stage, ball), 255
    return Patch(np.where(hides > 0.5, filled, box), first, 0)


@lru_cache(maxsize=4)
def _draw_strip(scale: float, over_away: bool, color: Color) -> Patch:
    """Return the strip behind the timeouts of the team with the ball."""
    left, right = _on_side(STRIP[0], STRIP[2], over_away)
    # Its upper corners are square, so a round shape starts higher up.
    shape = fill(scale, ((left, STRIP[1]), (right, STRIP[3])), color, radius=CORNER)
    pixels = shape.pixels.copy()
    half = len(pixels) // 2
    pixels[:half] = pixels[half]
    return Patch(pixels, shape.left, shape.top)


@lru_cache(maxsize=2)
def _draw_wide(scale: float) -> Patch:
    """Return the wide tab for the wind."""
    return fill(scale, ((WIDE_LEFT, WIDE_TOP), (WIDE_RIGHT, WIDE_FOOT)), WIDE, radius=1)


@lru_cache(maxsize=2)
def _write_wind(scale: float, wind: Wind) -> tuple[Patch, ...]:
    """Return what the wide tab says."""
    words = [("WINDS:", WIND), (wind.direction.upper(), WIND)]
    words += [(str(wind.speed), WIND_NUMBER), ("MPH", WIND_NUMBER)]
    there = tuple((word, letters) for word, letters in words if word)
    return _write_line(scale, there, WIND_SPACE, (WIDE_MIDDLE, WIND_FOOT), WIDE_INK)


def _without_box(display: Display) -> Display:
    """Return the score whose bar has no box for the down."""
    return replace(
        display,
        down=None,
        to_go=None,
        play=Play.NORMAL,
        play_clock=None,
        play_clock_in_play=None,
    )


KICK = Kick(
    paint,
    rise=3,
    reach=0,
    tab=TAB_COMES[-1][0],
    tab_goes=TAB_GOES[-1][0],
    wind=WIDE_WIDENS[-1][0],
    wind_goes=BOX_RISES[-1][0],
    wind_first=4.0,
    needs_no_yards=True,
    makes_way=True,
    without=_without_box,
)
