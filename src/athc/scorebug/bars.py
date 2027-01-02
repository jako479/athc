"""Draw the score the way the television networks do.

Every bar starts from a plate: a network's own score bar with its logos and texts taken
out. Where a plate shows a team's color it holds only shading, and a second picture
tells which parts belong to which team. All places below are in plate pixels.
"""

from collections.abc import Callable
from copy import copy
from dataclasses import dataclass, replace
from enum import Enum
from functools import cache, cached_property, lru_cache
from importlib.resources import files
from io import BytesIO
from math import ceil, floor
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

from athc.scorebug.colors import Paint, paint_teams, pick_art
from athc.scorebug.display import OVERTIME, Display, Play, ordinal
from athc.scorebug.logos import ALTERNATES, LOGOS
from athc.scorebug.teams import UNKNOWN_COLOR, Color, Team, find_team

FONTS = Path("C:/Windows/Fonts")
# A free font, wide and heavy like some of the networks'. Windows has none like it.
WIDE = "EncodeSansExpanded-ExtraBold.ttf"
# Another free one, which has every weight and width in one file. The networks' letters
# are almost the same.
FLEX_WIDE = "RobotoFlex.ttf wide"
FLEX = "RobotoFlex.ttf"
FLEX_HEAVY = "RobotoFlex.ttf heavy"
FLEX_BLOCK = "RobotoFlex.ttf block"
FLEX_BLOCK_SLANTED = "RobotoFlex.ttf block slanted"
FLEX_LONG = "RobotoFlex.ttf long"
FLEX_SLANTED = "RobotoFlex.ttf slanted"
# The teams' records, each with the setting that comes closest to its network's.
CBS_RECORD = "RobotoFlex.ttf cbs record"
FOX_RECORD = "RobotoFlex.ttf fox record"
NBC_RECORD = "RobotoFlex.ttf nbc record"
WORLD_RECORD = "RobotoFlex.ttf world record"
PRIME_RECORD = "RobotoFlex.ttf prime record"
# NBC's other texts, each as wide for its height as NBC's own.
NBC_NAME = "RobotoFlex.ttf nbc name"
NBC_SCORE = "RobotoFlex.ttf nbc score"
NBC_CLOCK = "RobotoFlex.ttf nbc clock"
NBC_QUARTER = "RobotoFlex.ttf nbc quarter"
NBC_DOWN = "RobotoFlex.ttf nbc down"
# The networks like wide, round letters. Of the fonts that every Windows 10 and 11 has,
# this one comes closest.
BLACK = "ariblk.ttf"
# The fonts that come with the program.
OWN_FONTS = (
    WIDE,
    FLEX_WIDE,
    FLEX,
    FLEX_HEAVY,
    FLEX_BLOCK,
    FLEX_BLOCK_SLANTED,
    FLEX_LONG,
    FLEX_SLANTED,
    CBS_RECORD,
    FOX_RECORD,
    NBC_RECORD,
    WORLD_RECORD,
    PRIME_RECORD,
    NBC_NAME,
    NBC_SCORE,
    NBC_CLOCK,
    NBC_QUARTER,
    NBC_DOWN,
)
# For fonts with many weights and widths: what each of their settings is.
FONT_SETTINGS: dict[str, list[float]] = {
    "bahnschrift.ttf": [700, 100],
    # Size, weight, grade and width, and then what the font has itself.
    FLEX_WIDE: [36, 1000, 0, 140, 0, 96, 79, 468, 712, 514, 750, -203, 738],
    FLEX: [40, 750, 0, 120, 0, 96, 79, 468, 712, 514, 750, -203, 738],
    FLEX_HEAVY: [24, 950, 0, 125, 0, 96, 79, 468, 712, 514, 750, -203, 738],
    FLEX_BLOCK: [50, 900, 0, 102, 0, 96, 79, 468, 712, 514, 750, -203, 738],
    # The same letters leaning 10 degrees, as FOX's play clock does.
    FLEX_BLOCK_SLANTED: [50, 900, 0, 102, -10, 96, 79, 468, 712, 514, 750, -203, 738],
    # Its letters are also more open.
    FLEX_LONG: [144, 750, 0, 140, 0, 96, 79, 560, 712, 514, 750, -203, 738],
    # As heavy as it gets, slanted, and with narrower letters: like the name of the
    # show on Prime's banner, whose words are then as wide as Prime's own.
    FLEX_SLANTED: [14, 1000, 0, 85, -10, 96, 79, 400, 712, 514, 750, -203, 738],
    CBS_RECORD: [32, 670, 0, 105, 0, 96, 79, 468, 712, 514, 750, -203, 738],
    # Narrow and bold, as no font here has FOX's square digits.
    FOX_RECORD: [14, 750, 0, 50, 0, 96, 79, 385, 712, 514, 750, -203, 680],
    NBC_RECORD: [36, 800, 0, 140, 0, 96, 79, 520, 712, 514, 750, -203, 738],
    WORLD_RECORD: [40, 630, 0, 114, 0, 96, 79, 468, 712, 514, 750, -203, 738],
    # As the clock, but lighter.
    PRIME_RECORD: [40, 650, 0, 120, 0, 96, 79, 468, 712, 514, 750, -203, 738],
    NBC_NAME: [36, 940, 0, 139, 0, 96, 79, 468, 712, 514, 750, -203, 738],
    NBC_SCORE: [40, 740, 0, 134, 0, 96, 79, 468, 712, 514, 750, -203, 738],
    NBC_CLOCK: [36, 880, 0, 113, 0, 96, 79, 468, 712, 514, 750, -203, 738],
    NBC_QUARTER: [40, 750, 0, 95, 0, 96, 79, 468, 712, 514, 750, -203, 738],
    NBC_DOWN: [144, 750, 0, 126, 0, 96, 79, 560, 712, 514, 750, -203, 738],
}
WHITE: Color = (255, 255, 255)
DARK: Color = (24, 26, 32)
# The shading that leaves a team's color as it is.
PLAIN_SHADE = 128
TIMEOUTS = 3
# How dark the shadow under a helmet or logo is, and the thin edge around it. Without
# them it is hard to see on a team color like its own.
SHADOW_OPACITY = 0.6
EDGE_OPACITY = 0.55
# What is more solid than this is the helmet or logo itself, and not what is around it.
LOGO_OPACITY = 0.65
# How large it is, by the pixels of the game.
SHADOW_SIZE = 1.5
# Between two words of a row, of their height.
ROW_GAP = 0.4
# How much of the light edge around a helmet shows.
LIGHT_EDGE_OPACITY = 150 / 255
# The white in the logos, up to 255, measured on the networks' broadcasts.
LOGO_WHITE = 225
ARTS = ("helmet", "classic", "modern")
# Where the modern logos are, with those that only a white side has.
ALTERNATE_LOGOS = "logos/alternate/"
MODERN_LOGOS = ("logos/modern/", ALTERNATE_LOGOS)
# How dark the soft edge of the texts is, up to 255.
TEXT_EDGE_OPACITY = 130
# Of the height of the digits.
SMALL = 0.74
# Between a digit and the raised letters after it, of the height of the digit.
RAISED_GAP = 0.1
# How far above and below its place the soft edges of a timeout's mark reach, at most,
# and how much of the place's width the mark takes: the next one starts right after.
MARK_EDGE = 2
MARK_SHARE = 0.93
# How dark its feet are on the box for the down, which lies on top of them.
FEET_OPACITY = 0.3
# How a text that the bar shows through goes on from its middle to its foot.
FADE_CURVE = 1.4
# For a tint of a team's color: how strong the color is, and how light on average, up to
# 255.
TINT_STRENGTH = 190
TINT_LIGHT = 160
# How much of such a tint is in a record on a bar that has it there, as NBC does.
RECORD_TINT = 0.28
# How much is left of NBC's white by how far it is from the outer end of the bar, in the
# teams' part and in the box for the down: measured on seven sides of its broadcasts.
WHITE_ENDS = (
    (215, 240, 262, 285, 296, 302, 308, 316, 324, 340),
    (1, 0.97, 0.93, 0.63, 0.42, 0.29, 0.2, 0.13, 0.07, 0),
)
WHITE_BOX_ENDS = ((335, 382, 392, 402, 412, 440), (1, 0.6, 0.48, 0.36, 0.25, 0))
# The rows of the teams' part of NBC's bar, and those of its box for the down.
BAR_ROWS = (52, 105)
BOX_ROWS = (106, 133)
# How much of the glow at the foot of NBC's bar is in a team's color on each row.
GLOW_ROWS = (
    (62, 86, 97, 105, 106, 119, 124, 129),
    (0, 0.12, 0.25, 0.3, 0, 0.45, 0.75, 1),
)
# And how much more on the teams' part toward the outer end of the bar.
GLOW_ENDS = ((60, 200), (2.5, 1))
# The light edge of NBC's box for the down has some of that glow: along its foot, from
# this row on, and along its outer end, up to this column. So has the line above it.
EDGE_ROW = 128
LINE_ROWS = (102, 107)
EDGE_COLUMN = 130
# Between these columns it fades out before the circle, which keeps its own edge.
EDGE_FADES = (360, 440)
# The white of it, and how much of the glow is in it.
EDGE_WHITE = (226, 248, 240)
EDGE_TINT = 0.4
# And how much of the team's own color, on the world feed.
RECORD_SHADE = 0.2
# A faint record is this much lighter than the team's color. If its contrast to the bar
# is below the least, it gets lighter until it has a good one: that of Netflix's own.
FAINT_LIGHTER = 40
LEAST_CONTRAST = 2.0
GOOD_CONTRAST = 2.6
# The parts of Netflix's plate that are under its records: left, top, right and bottom.
UNDER_RECORDS = ((145, 38, 189, 54), (702, 38, 746, 54))
# The row of a plate from which on the line between its logo and its score is looked up,
# for a tag that ends there.
TAG_ROWS = 58
# How many times as large letters are drawn that are squeezed or get a line around them.
FINER = 4

Point = tuple[float, float]


@dataclass(frozen=True)
class Words:
    """Where one text goes: its middle, digit height and look."""

    middle: Point
    height: float
    # If not the bar's white.
    color: Color | None = None
    # The most room it may take; longer texts are drawn smaller.
    room: float = 1000
    # Or only narrower, and as high as the others.
    squeeze: bool = False
    # If not the bar's own.
    font: str | None = None
    # How much of the text is left of its place: all of it if it ends there.
    before: float = 0.5
    # How much lighter it is at its top, and darker at its bottom.
    fade: int = 0
    # How solid it is at its foot; from its middle down, more and more of the bar shows
    # through.
    foot: float = 1
    # The room between its digits, of their height, if not what the font has.
    gap: float | None = None
    # How much closer each letter is to the one before it than the font has it, of
    # their height.
    closer: float = 0
    # A hard dark line around its letters, instead of any soft edge: how wide it is, and
    # how dark, up to 1.
    line: tuple[float, float] | None = None
    # The font that its dashes come from, if not its own. They are as close then as the
    # letters are.
    dash: str | None = None


@dataclass(frozen=True)
class LastSeconds:
    """The box behind the play clock when it is about to run out."""

    corners: tuple[float, float, float, float]
    color: Color
    # It starts at this many seconds, measured on the network's broadcasts.
    start: int = 7
    radius: float = 2
    # Whether it colors the white that is there, instead of lying on top of the bar.
    # Then it has exactly the same shape.
    colors_white: bool = False


@dataclass(frozen=True)
class LateDigits:
    """The digits of the play clock when it is about to run out, on a bar without a box.

    They take this color, and what they were written in becomes an edge around them.
    """

    color: Color
    # How wide the edge is, of the digits' height.
    edge: float
    # They start at this many seconds.
    start: int = 5


@dataclass(frozen=True)
class Tab:
    """What stands above the bar on a two-point play, over the team with the ball."""

    # Where it starts over the visitors and over the home team, how wide it is, and how
    # far it rises above the bar.
    away_left: float
    home_left: float
    width: float
    rise: float
    # In the team's color, with these words; their place is from its top left corner.
    # Without words it is the network's own picture, words and all.
    words: str = ""
    letters: Words | None = None
    # How round its upper corners are.
    radius: float = 0
    # The place on the bar whose shade it has: there the bar is as dark as the tab.
    shade_at: Point = (0, 0)


@dataclass(frozen=True)
class RecordTag:
    """The slanted tag behind a record, which lies on the logo beside the score.

    It ends at the line between the logo and the score. It has two widths, whatever is
    written on it.
    """

    # Its outer edge, at its top and at its foot, for each team.
    away: tuple[float, float]
    home: tuple[float, float]
    top: float
    foot: float
    # How much further out that is for a long record, and where such a record then has
    # its middle.
    wider: float
    away_middle: float
    home_middle: float


@dataclass(frozen=True)
class RecordStrip:
    """The see-through dark strip behind a record, with a line of light on its top.

    All that is across is counted from the outer end of the bar, as both sides mirror
    each other. It is on top of the logo, and the same for every record.
    """

    # Where both start.
    outer: float
    # The strip: its top and foot, and where it has faded out.
    top: float
    foot: float
    end: float
    # How dark it is at its start, up to 1, and how much less it darkens what is light.
    dark: float
    spare: float
    # The line: its top and foot, and how strong it is, up to 1.
    line_top: float
    line_foot: float
    light: float
    # How far it has all its strength and where it is gone, on the bar and on a logo.
    line: tuple[float, float]
    on_logo: tuple[float, float]
    # The place on the left part of the bar whose color it has.
    color_at: tuple[int, int]


@dataclass(frozen=True)
class Side:
    """Where one team's things go."""

    # The middle and the most height of a helmet or 1998 logo.
    helmet: Point
    helmet_height: float
    score: Words
    # The top left corners of the places of the timeouts. The last one is used first.
    timeouts: tuple[Point, ...]
    # The arrow of the team that has the ball: its middle.
    ball: Point | None = None
    name: Words | None = None
    # The part of the bar a modern logo shows in: left, top, right and bottom. The rest
    # of it is cut off.
    logo_part: tuple[float, float, float, float] | None = None
    # The places of the timeouts in overtime, if the network then has fewer of them, in
    # other places. A used one is dark there too, and none is left of the usual ones.
    overtime_timeouts: tuple[Point, ...] = ()
    # The team's wins and losses. Without a color of its own it has the one that the bar
    # gives a record.
    record: Words | None = None


class Part(Enum):
    """What can be left out of a team's side of the bar."""

    POINTS = "points"
    EMBLEM = "emblem"
    RECORD = "record"
    NAME = "name"
    TIMEOUTS = "timeouts"


@dataclass(frozen=True)
class SideLook:
    """How a team's side of the bar looks during a penalty or a new score."""

    # The color of the team, if it gets another one, and that of what is written there.
    color: Color | None = None
    ink: Color | None = None
    # Whether its helmet or logo loses its colors, and how many times lighter it gets.
    gray: bool = False
    lighter: float = 1
    # What of the side is left out, as something else is drawn there.
    hides: frozenset[Part] = frozenset()


class RecordInk(Enum):
    """What a bar writes a team's record in."""

    # The white of the bar.
    PLAIN = "plain"
    # That white with a little of the team's color in it.
    TINTED = "tinted"
    # That white with some of the team's own color, so that it is dimmer.
    SHADED = "shaded"
    # A little lighter than the team's color, as far as that can be read.
    FAINT = "faint"
    # The team's own color, as the down has it on Prime.
    TEAM = "team"


@dataclass(frozen=True)
class Bar:
    """One network's score bar."""

    plate: str
    font: str
    away: Side
    home: Side
    clock: Words
    quarter: Words
    down: Words
    play_clock: Words
    # How large the place of a timeout is.
    timeout_size: tuple[float, float]
    # The most width of a helmet or 1998 logo; its height is on each side.
    emblem_width: float
    # The most width and height of a modern logo of the size 1. How large each one is,
    # and where, is in logos.py.
    logo_size: tuple[float, float]
    # The corners of the box with the down and distance. Where it moves to the side of
    # the team with the ball, those over the home side.
    down_box: tuple[Point, ...]
    # The bar's place in game coordinates: its full width, middle and bottom.
    width: float
    center_x: float = 308
    bottom: float = 477
    # The rows of the plate where its straight upper edge starts and its straight lower
    # edge ends, if not its first and its last. Right above the game's picture or right
    # under it, these lie on the picture's edge, and what is beyond hangs over it.
    straight: tuple[int, int] | None = None
    # The row that ends on the picture's edge when the bar is above it, if not that of
    # the lower edge: what hangs over the picture can cover the results of a play.
    lower_above: int | None = None
    # Whether another window may cover what is beyond those edges. If not, one on a
    # corner of the whole picture hides the score.
    is_free_beyond: bool = False
    # A ground is behind the bar where it is beside the game's picture, if the bar needs
    # one to be read there: a plain color or a picture of a field, by its name among the
    # program's own pictures.
    ground: str | None = None
    # How many pixels of the screen the bar stays away from the game's picture where it
    # is above or under it: a ground that is green must not run into the field.
    apart: int = 0
    # How thick the edge of the bar is, if it lies over the modern logos. What is below
    # their part of the bar then shines faintly through the box for the down.
    logo_edge: float | None = None
    # Whether a picture has the exact shape of the places for its logos and helmets.
    logo_places: bool = False
    # The white of the scores and texts, measured on the network's own broadcasts, and
    # that of the timeouts if it is another one.
    white: Color = WHITE
    timeout_white: Color | None = None
    record_ink: RecordInk = RecordInk.PLAIN
    record_tag: RecordTag | None = None
    record_strip: RecordStrip | None = None
    # Whether the half of the team with the ball is a picture of its own, with the box
    # for the down; its arrows and the red behind the play clock are pictures as well.
    copied: bool = False
    # How solid the bar is between its edges, where the game shows through a little.
    body: float = 1
    # Whether a picture tells how much darker each place gets once it has the color of a
    # team. That keeps the color strong, while a darker plate would make it dull.
    gets_darker: bool = False
    # Small letters after the number of a quarter or down: "1st", "1ST" or raised.
    lower_case: bool = False
    # Whether the "st" and the "&" of such a down are smaller than its numbers.
    small_words: bool = False
    # Whether they are as large as its numbers.
    large_words: bool = False
    raised: bool = False
    # Whether the quarter is "1st" as well, and not "1ST".
    lower_quarter: bool = False
    # Whether it is "2nd & GOAL" even where the other letters are small.
    large_goal: bool = False
    # How high small letters are, of the height of the digits.
    small: float = SMALL
    # How high the letters "OT" are, which stand for the quarter in overtime, of the
    # height of its digit: measured on the network's broadcasts.
    overtime: float = 1
    # Whether they are in the middle of the digit's height, and not on its line.
    overtime_centered: bool = False
    last_seconds: LastSeconds | None = None
    play_clock_mark: str = ""
    # Whether a play clock below ten is written as "3", and not as "03".
    short_play_clock: bool = False
    # Whether it stays during a play, where the others leave its place empty.
    shows_clock_in_play: bool = False
    week: Words | None = None
    # The middle of the league's logo, and its height.
    league: Point | None = None
    league_height: float = 0
    # Its picture: the NFL's shield, or the PNFL's own logo.
    league_logo: str = "nfl_logo.png"
    # Whether the league's own mark lies on the network's, as one more picture.
    league_mark: bool = False
    # The color of the down's box while nobody has the ball; then it is the team's.
    box_color: Color = UNKNOWN_COLOR
    # A box with the down that moves to the side of the team with the ball. These are
    # its texts on the away side.
    away_down: Words | None = None
    away_play_clock: Words | None = None
    # The down itself is written in the color of the team with the ball.
    down_in_team_color: bool = False
    # A triangle at the top edge, above the score of the team with the ball: its width,
    # height and top.
    ball_marker: tuple[float, float, float] | None = None
    # Whether the arrow of the team with the ball always points to the right, and not at
    # the team.
    points_right: bool = False
    # Its width and height, if not the usual ones.
    arrow_size: tuple[float, float] | None = None
    # Whether the texts have a thin, soft dark edge, to be read on any ground.
    text_edge: bool = False
    # A kickoff, an extra point and a two-point play have no down. The kinds of them on
    # which a picture of the network's own lies where the down was: its name, or the
    # place for the name of its show.
    no_down_picture: tuple[Play, ...] = ()
    # The corners of that picture, if it is larger than the box for the down.
    no_down_box: tuple[Point, ...] = ()
    # What is written on that picture, each text with its place.
    picture_words: tuple[tuple[str, Words], ...] = ()
    # What is written instead of the down on a two-point play, in the down's own place
    # and letters: texts with their looks, as for writing them.
    two_point_text: tuple[tuple[str, str], ...] = ()
    # The kinds on which nothing tells who has the ball: no arrow, and no box for the
    # down, nor the play clock that is in that box.
    hides_ball_on: tuple[Play, ...] = ()
    # What stands above the bar on a two-point play.
    two_point_tab: Tab | None = None
    # Whether the time is ":25" in the last minute, and not "0:25".
    bare_seconds: bool = False
    # How the digits of the play clock look in its last seconds, if they change.
    late_digits: LateDigits | None = None
    # Whether one of the network's own pictures lies on the bar while no play clock
    # shows: its mark in the play clock's place, or the bar without the play clock's own
    # box or line.
    no_clock_picture: bool = False
    # Where the quarter is while no play clock shows, if not in its usual place.
    quarter_alone: Point | None = None
    # The most room for the words of a two-point play, where the arrows of the down's
    # box move apart for them: each as far out as the words are wider than the down's
    # room, on its side.
    two_point_room: float | None = None
    # Whether a flag is in the down's box. If not, that box closes while a flag is up.
    flag_in_box: bool = True


def _row(left: float, step: float, top: float) -> tuple[Point, ...]:
    return tuple((left + step * number, top) for number in range(TIMEOUTS))


# The plays without a down that are kicks.
KICKS = (Play.KICKOFF, Play.EXTRA_POINT)


def _on_banner(middle: Point) -> Words:
    """Return a row of letters on Prime's banner, as Prime has them.

    Dark blue, heavy, slanted and close together; 18 pixels high.
    """
    return Words(middle, 18.7, (0, 10, 103), font=FLEX_SLANTED, closer=0.072)


def _beside_timeouts(x: float) -> Words:
    """Return the place of a record on FOX, in the row of the timeouts."""
    return Words(
        (x, 155.9), 14.2, (250, 251, 250), font=FOX_RECORD, gap=0.08, line=(1, 0.73)
    )


def _between_logo_and_score(x: float) -> Words:
    """Return the place of a record on Netflix, at the height of the score."""
    return Words((x, 45.7), 16.6, room=46, squeeze=True, font=FLEX, closer=-0.0625)


def _before_name(x: float) -> Words:
    """Return the place of a record on the world feed, on the line of the short name.

    It is a little smaller than the feed's own, and dimmer, as the name counts more.
    """
    return Words((x, 41.55), 16.5, room=47.5, squeeze=True, font=WORLD_RECORD, gap=0.09)


def _world_name(x: float) -> Words:
    """Return the place of a short name on the world feed."""
    return Words((x, 35.45), 30.5, room=72.5, squeeze=True, font="bahnschrift.ttf")


def _on_tag(x: float) -> Words:
    """Return the place of a record on Prime's narrow tag."""
    return Words((x, 75.35), 12.9, font=PRIME_RECORD, gap=0.085)


# Two bars come in two versions: the network's own, as the NFL has it, and the league's.
# What each is called, in the file with the look used last as well.
PRIME, PRIME_PNFL = "prime", "prime_pnfl"
WORLD, WORLD_PNFL = "world", "world_pnfl"


def _both(name: str, bar: Bar, league_name: str, **own: Any) -> dict[str, Bar]:
    """Return a network's bar and the league's version of it, which comes right after.

    The league's is the same bar but for what is named.
    """
    return {name: bar, league_name: replace(bar, **own)}


BARS = {
    "cbs": Bar(
        plate="cbs",
        down_box=((262, 0), (552, 0), (552, 59), (262, 59)),
        white=(250, 249, 248),
        width=354.5,
        font="segoeuib.ttf",
        away=Side(
            (73, 57),
            100,
            Words((196, 46), 64, room=104),
            _row(216, -38.5, 95),
            record=Words((13.43, 100.15), 14.6, font=CBS_RECORD, before=0, closer=0.02),
        ),
        home=Side(
            (740, 57),
            100,
            Words((617, 46), 64, room=104),
            _row(562, 38.5, 95),
            record=Words(
                (801.75, 100.15), 14.6, font=CBS_RECORD, before=1, closer=0.02
            ),
        ),
        clock=Words((432.5, 87), 26, room=110),
        quarter=Words((312.5, 87), 25),
        down=Words((407, 28), 28, room=250),
        play_clock=Words((527.5, 87), 20),
        shows_clock_in_play=True,
        timeout_size=(36, 12),
        emblem_width=128.5,
        logo_size=(128.5, 86.9),
        box_color=(17, 61, 132),
        last_seconds=LastSeconds(
            (504.5, 63, 550.5, 110.5), (232, 14, 28), start=5, radius=4
        ),
        # A gray box with "CBS Sports".
        no_down_picture=KICKS,
        two_point_text=(("2-PT ATTEMPT", "big"),),
        # Black over the red square of the play clock.
        no_clock_picture=True,
    ),
    "fox": Bar(
        plate="fox",
        down_box=((508, 0), (788, 0), (788, 42), (508, 42)),
        white=(234, 235, 234),
        timeout_white=(247, 249, 246),
        # Everything mirrors around the clock.
        width=373,
        # It is see-through, made to lie on a field. Its other grounds are kept beside
        # this one, as bars/fox_ground*.png.
        ground="bars/fox_ground_dark_green.png",
        # Down to the edge of the game: its last rows are only for the feet of the
        # highest logos.
        bottom=480,
        apart=2,
        font=FLEX_WIDE,
        away=Side(
            (110, 108),
            115,
            Words((276.5, 96.5), 70, room=122, font=FLEX_BLOCK, fade=20, gap=0.05),
            _row(247, 37.5, 147),
            # Two, closer to the middle of the score.
            overtime_timeouts=_row(259, 37.5, 147)[:2],
            record=_beside_timeouts(224.5),
        ),
        home=Side(
            (760, 108),
            115,
            Words((594.5, 96.5), 70, room=122, font=FLEX_BLOCK, fade=20, gap=0.05),
            _row(512.5, 37.5, 147),
            overtime_timeouts=_row(539.5, 37.5, 147)[:2],
            record=_beside_timeouts(646),
        ),
        clock=Words((435.5, 78.5), 29.5, (250, 251, 250), room=130),
        quarter=Words((435.5, 115.5), 22.5, (210, 212, 211), fade=10),
        # The longest words here, for a two-point play, are as high as the play clock.
        down=Words(
            (518, 21), 22.8, (250, 251, 250), room=205, font=FLEX_BLOCK, before=0
        ),
        play_clock=Words(
            (774, 21), 22.8, (250, 251, 250), font=FLEX_BLOCK_SLANTED, before=1
        ),
        timeout_size=(37.5, 17),
        emblem_width=159,
        logo_size=(184.5, 141),
        play_clock_mark=":",
        text_edge=True,
        box_color=(13, 28, 41),
        away_down=Words(
            (97, 21), 22.8, (250, 251, 250), room=205, font=FLEX_BLOCK, before=0
        ),
        away_play_clock=Words(
            (353, 21), 22.8, (250, 251, 250), font=FLEX_BLOCK_SLANTED, before=1
        ),
        hides_ball_on=KICKS,
        two_point_text=(("2", "big"), ("PT", "small"), (" ATTEMPT", "big")),
        bare_seconds=True,
        # Halfway from a plain red to the light red FOX's own digits have on a red
        # team's box. The white edge is as wide as the line around FOX's.
        late_digits=LateDigits((225, 54, 64), 0.061),
        flag_in_box=False,
    ),
    "nbc": Bar(
        plate="nbc",
        down_box=(
            (547, 105),
            (949, 105),
            (957, 132.5),
            (510, 132.5),
            (524, 126),
            (536, 117),
            (543, 110),
        ),
        copied=True,
        body=0.9,
        white=(238, 242, 244),
        record_ink=RecordInk.TINTED,
        width=388,
        # Without the circle and the box for the down, which leave most of the picture's
        # rectangle empty.
        straight=(33, 104),
        # Where the box for the down ends. Only the foot of the circle is below that.
        lower_above=136,
        is_free_beyond=True,
        font=FLEX_WIDE,
        away=Side(
            (101, 68),
            80,
            Words((355.7, 63.6), 44.2, room=92, font=NBC_SCORE),
            ((371.5, 94.2), (337.25, 94.2), (303, 94.2)),
            # High enough for the record below it, whether there is one or not.
            name=Words((272, 58.6), 29.8, room=97, font=NBC_NAME, before=1),
            logo_part=(0, 35, 210, 102),
            record=Words((273, 84.85), 13.8, font=NBC_RECORD, before=1, gap=0.16),
        ),
        home=Side(
            (860, 68),
            80,
            Words((609, 63.6), 44.2, room=92, font=NBC_SCORE),
            _row(555.5, 34.25, 94.2),
            name=Words((689, 58.6), 29.8, room=97, font=NBC_NAME, before=0),
            logo_part=(752, 35, 962, 102),
            record=Words((691, 84.85), 13.8, font=NBC_RECORD, before=0, gap=0.16),
        ),
        clock=Words((482, 66.9), 25.3, font=NBC_CLOCK),
        quarter=Words((454.5, 101.4), 18.2, room=42, font=NBC_QUARTER),
        # Between the arrows of its box, which is 32 high.
        down=Words((717.5, 117.6), 19.3, room=170, font=NBC_DOWN),
        play_clock=Words((505.3, 102.1), 18.8, font=NBC_SCORE),
        shows_clock_in_play=True,
        timeout_size=(34, 10),
        emblem_width=115,
        logo_size=(149, 98),
        logo_edge=3,
        large_words=True,
        raised=True,
        small=0.67,
        last_seconds=LastSeconds((483, 88, 526, 116), (138, 14, 35)),
        away_down=Words((245.5, 117.6), 19.3, room=170, font=NBC_DOWN),
        two_point_text=(("2-PT ATTEMPT", "big"),),
        # As large as the down: these words are 229 wide, and NBC's own arrows stand
        # further apart around them too.
        two_point_room=270,
        # In the middle of the circle, without the line that parts it from the play
        # clock.
        quarter_alone=(480.5, 101.4),
        no_clock_picture=True,
        flag_in_box=False,
    ),
    **_both(
        PRIME,
        Bar(
            plate="prime",
            down_box=((371.5, 7), (598, 7), (583, 54), (385, 54)),
            no_down_box=((293, 7), (600, 7), (585, 55), (309, 55)),
            white=(237, 237, 237),
            timeout_white=(243, 243, 243),
            record_ink=RecordInk.TEAM,
            record_tag=RecordTag(
                away=(130.0, 138.7),
                home=(762.7, 753.9),
                top=63,
                foot=86,
                wider=16,
                away_middle=147.6,
                home_middle=744.5,
            ),
            width=388,
            # Without its two notches at the top and the curve at its foot.
            straight=(7, 86),
            font=FLEX,
            away=Side(
                (90, 47),
                85,
                Words((233, 46), 54.5, room=100, font=FLEX_HEAVY, foot=0.56, gap=0.04),
                ((0, 58), (0, 32), (0, 7)),
                record=_on_tag(156.5),
            ),
            home=Side(
                (802, 47),
                85,
                Words((659, 46), 54.5, room=100, font=FLEX_HEAVY, foot=0.56, gap=0.04),
                ((446.5, 58), (446.5, 32), (446.5, 7)),
                record=_on_tag(737.5),
            ),
            clock=Words((448.5, 70.5), 23.5, (240, 241, 243), foot=0.64),
            quarter=Words((335, 71), 20, (222, 225, 231), before=0),
            down=Words((485, 30), 26.5, DARK, room=192, font=FLEX_HEAVY),
            small_words=True,
            play_clock=Words((537, 70), 21.5, (207, 211, 226)),
            shows_clock_in_play=True,
            timeout_size=(446.5, 28),
            emblem_width=124,
            logo_size=(150, 95),
            logo_places=True,
            lower_case=True,
            down_in_team_color=True,
            last_seconds=LastSeconds((511, 57.5, 563, 83), (160, 20, 28), radius=4),
            overtime=0.83,
            overtime_centered=True,
            # Prime's blue banner over its mark and the down's box, which has the name
            # of its show in two rows.
            no_down_picture=KICKS,
            picture_words=(
                ("THURSDAY NIGHT", _on_banner((446.5, 20.7))),
                ("FOOTBALL", _on_banner((447.2, 40.7))),
            ),
            two_point_text=(("2-PT TRY", "big"),),
            # Prime's own mark in the play clock's place.
            no_clock_picture=True,
        ),
        PRIME_PNFL,
        # The league's has another name there, in the same places and sizes, and
        # FNL for Prime's TNF.
        picture_words=(
            ("FRIDAY NIGHT", _on_banner((446.5, 20.7))),
            ("LIGHTS", _on_banner((445, 40.7))),
        ),
        league_mark=True,
    ),
    "espn": Bar(
        plate="espn",
        down_box=(
            (365, 8),
            (371, 12),
            (374, 19),
            (375, 30),
            (378, 37),
            (385, 40.5),
            (598, 40.5),
            (605, 37),
            (608, 30),
            (609, 19),
            (612, 12),
            (618, 8),
        ),
        white=(249, 249, 249),
        width=388,
        font="arialbd.ttf",
        away=Side(
            (105, 51),
            98,
            Words((301, 48), 51, room=108, font=FLEX_BLOCK),
            _row(259, 28.5, 83),
            logo_part=(7, 6, 255, 98),
            record=Words(
                (15.2, 88.25), 13.5, font=WIDE, before=0, closer=0.05, dash=FLEX
            ),
        ),
        home=Side(
            (878, 51),
            98,
            Words((677, 48), 51, room=108, font=FLEX_BLOCK),
            _row(635, 28.5, 83),
            logo_part=(729, 6, 977, 98),
            record=Words(
                (973, 88.25), 13.5, font=WIDE, before=1, closer=0.05, dash=FLEX
            ),
        ),
        clock=Words((492, 74), 25, DARK, room=98, font=BLACK),
        quarter=Words((406.5, 74), 18, DARK, room=52, font=FLEX),
        down=Words((491.5, 24), 21.5, room=186),
        play_clock=Words((576, 74), 20, DARK, font=BLACK),
        shows_clock_in_play=True,
        short_play_clock=True,
        # The used ones lie on the right, on both sides.
        timeout_size=(28.5, 13),
        emblem_width=143,
        logo_size=(168, 129),
        ball_marker=(42, 8.5, 5),
        record_strip=RecordStrip(
            outer=7.5,
            top=78.5,
            foot=99.3,
            end=104,
            dark=0.65,
            spare=0.78,
            line_top=75.4,
            line_foot=77.7,
            light=0.65,
            line=(40, 106),
            on_logo=(7.5, 40),
            color_at=(10, 72),
        ),
        box_color=(174, 3, 47),
        last_seconds=LastSeconds(
            (549, 54, 606, 94), (234, 4, 50), start=5, colors_white=True
        ),
        lower_case=True,
        raised=True,
        lower_quarter=True,
        large_goal=True,
        # A dark tab with "ESPN".
        no_down_picture=(*KICKS, Play.TWO_POINT),
        # ESPN's own, reading "2-POINT ATTEMPT". Seen over the visitors only: over the
        # home team it is as far from the other end of the bar.
        two_point_tab=Tab(19, 638, 327, 41),
    ),
    "netflix": Bar(
        plate="netflix",
        down_box=((322, 7), (565, 7), (565, 45), (322, 45)),
        white=(238, 237, 238),
        timeout_white=(238, 240, 236),
        record_ink=RecordInk.FAINT,
        width=386,
        # Without the faint line around it and the curve at its foot.
        straight=(6, 89),
        font=FLEX_WIDE,
        away=Side(
            (83, 51),
            80,
            Words((241, 46), 48, room=94),
            _row(262, -41, 72),
            ball=(305, 46),
            logo_part=(9, 8, 134, 106),
            record=_between_logo_and_score(166.2),
        ),
        home=Side(
            (803, 51),
            80,
            Words((645, 46), 48, room=94),
            _row(583, 41, 72),
            ball=(580, 46),
            logo_part=(752, 8, 877, 106),
            record=_between_logo_and_score(723.1),
        ),
        clock=Words((444, 65), 26, room=120),
        quarter=Words((355.5, 65), 18.5, (208, 207, 209), font=FLEX),
        down=Words((443, 26), 20, room=222),
        play_clock=Words((529.5, 65), 18, (190, 191, 197), font=FLEX),
        shows_clock_in_play=True,
        last_seconds=LastSeconds((507, 51, 552, 79), (138, 14, 35), radius=4),
        timeout_size=(41, 20),
        emblem_width=119,
        # As in the games with records; the ones of week 16 were smaller.
        logo_size=(137, 97),
        arrow_size=(16, 18),
        raised=True,
        # "Netflix" in red, and no arrow. No picture of its two-point play was found:
        # until one is, these words stand there.
        no_down_picture=KICKS,
        hides_ball_on=KICKS,
        two_point_text=(("2-POINT TRY", "big"),),
    ),
    **_both(
        WORLD,
        Bar(
            plate="world",
            down_box=((1158, 0), (1475, 0), (1475, 74), (1158, 74)),
            white=(250, 250, 250),
            # From edge to edge of the game.
            width=613,
            # Its last row is hardly to be seen.
            straight=(0, 73),
            # The scores stand out from the clocks by their size.
            font="seguisb.ttf",
            away=Side(
                (215, 37),
                68,
                Words((445, 38.5), 39, room=96, font="segoeuib.ttf"),
                _row(278, 31.7, 61),
                ball=(404, 37),
                name=_world_name(354),
                logo_part=(135, 0, 289, 74),
                record=_before_name(292.8),
            ),
            home=Side(
                (570, 37),
                68,
                Words((800, 38.5), 39, room=96, font="segoeuib.ttf"),
                _row(633, 31.7, 61),
                ball=(759, 37),
                name=_world_name(709),
                logo_part=(490, 0, 644, 74),
                record=_before_name(647.8),
            ),
            # The quarter, the time and the play clock in bold, to try it.
            clock=Words((994.5, 38.5), 31, DARK, font="segoeuib.ttf"),
            quarter=Words((891, 38.5), 31, DARK, font="segoeuib.ttf"),
            down=Words((1316, 38.5), 29, room=280, font="segoeuib.ttf"),
            play_clock=Words((1126, 38.5), 31, DARK, font="segoeuib.ttf"),
            timeout_size=(31.7, 11),
            emblem_width=105,
            logo_size=(156, 156),
            bottom=479,
            gets_darker=True,
            record_ink=RecordInk.SHADED,
            # Off-white and not bold, as the world feed's own week is against its down.
            week=Words((1316, 38.5), 29, (226, 233, 237), room=280),
            points_right=True,
            arrow_size=(14, 33),
            # The NFL's shield, as large as the feed has it and where it has it.
            league=(66.6, 37.3),
            league_height=66.7,
            # As small as the "ND" of its "2ND".
            overtime=SMALL,
            # As wide as the team's own part of the bar, and in its color.
            two_point_tab=Tab(
                135,
                490,
                354,
                42,
                words="2-PT CONVERSION",
                letters=Words((177, 22.5), 19.5, font="segoeuib.ttf"),
                radius=10,
                # The darker lower half of a team's part of the bar.
                shade_at=(312, 55),
            ),
        ),
        WORLD_PNFL,
        # The league's own logo, where the feed has the NFL's shield.
        league=(67.5, 37),
        league_height=66,
        league_logo="pnfl_logo.png",
    ),
}


@cache
def _open(name: str) -> Image.Image:
    data = files("athc.scorebug").joinpath("images", *name.split("/")).read_bytes()
    return Image.open(BytesIO(data)).convert("RGBA")


# Every size of the video needs other fonts.
@lru_cache(maxsize=128)
def _font(name: str, height: float) -> ImageFont.FreeTypeFont:
    """Return a font whose digits are this many pixels high."""
    settings = FONT_SETTINGS.get(name)
    if name in OWN_FONTS:
        file = files("athc.scorebug").joinpath("fonts", name.split(" ")[0])
        font = ImageFont.truetype(BytesIO(file.read_bytes()), 100)
    else:
        font = ImageFont.truetype(FONTS / name, 100)
    if settings is not None:
        font.set_variation_by_axes(settings)
    _, top, _, bottom = font.getbbox("0")
    sized = font.font_variant(size=max(height * 100 / (bottom - top), 4))
    if settings is not None:
        sized.set_variation_by_axes(settings)
    return sized


@lru_cache
def _soften(name: str) -> Image.Image:
    """Return a logo whose white is as soft as on the networks. Its colors stay."""
    pixels = np.asarray(_open(name)).astype(np.float32)
    white = np.clip((pixels[..., :3].min(axis=2, keepdims=True) - 120) / 100, 0, 1)
    pixels[..., :3] *= 1 - white * (1 - LOGO_WHITE / 255)
    return Image.fromarray(pixels.astype(np.uint8))


def _scale_all(part: float) -> list[int]:
    """Return what every shade becomes when only this part of it is left."""
    return [round(value * part) for value in range(256)]


# How much each solidity of a helmet or logo with what is around it is of itself.
_LOGO_ITSELF = [
    round(max(value - 255 * LOGO_OPACITY, 0) / (1 - LOGO_OPACITY))
    for value in range(256)
]


def _widen(shape: Image.Image) -> Image.Image:
    """Return a shape that is a pixel wider on all sides.

    As ImageFilter.MaxFilter(3) does, but that one takes half the time of a drawing.
    """
    around = np.ones((3, 3), np.uint8)
    return Image.fromarray(cv2.dilate(np.asarray(shape), around))


def _crop_around(
    shape: Image.Image, reach: int
) -> tuple[Image.Image, tuple[int, int]] | None:
    """Return the part of a picture with something in it, and its top left corner.

    With this much room on all sides, as far as there is any. None if all is empty.
    """
    box = shape.getbbox()
    if box is None:
        return None
    left, top = (max(start - reach, 0) for start in box[:2])
    right, foot = min(box[2] + reach, shape.width), min(box[3] + reach, shape.height)
    return shape.crop((left, top, right, foot)), (left, top)


def _light_edge(shape: Image.Image) -> Image.Image:
    """Return how light it is around this shape: a pixel wide, whatever the size."""
    wide = _widen(shape).point(_scale_all(LIGHT_EDGE_OPACITY))
    return wide.filter(ImageFilter.GaussianBlur(0.8))


def _ink(font: ImageFont.FreeTypeFont, text: str) -> tuple[int, int]:
    """Return where a text really starts and ends, without the room around it."""
    mask, (left, _) = font.getmask2(text, "L")
    start, _, end, _ = mask.getbbox()
    return left + start, left + end


def _spread(
    font: ImageFont.FreeTypeFont, text: str, gap: float
) -> tuple[list[float], float]:
    """Return the place of each letter with this gap between them, and their width."""
    places, x = [], 0.0
    for letter in text:
        start, end = _ink(font, letter)
        places.append(x - start)
        x += end - start + gap
    return places, x - gap


def _tighten(
    font: ImageFont.FreeTypeFont, text: str, closer: float
) -> tuple[list[float], float]:
    """Return the place of each letter, and their width, with the letters closer.

    Each is this much closer to the one before it than the font has it.
    """
    places = [
        font.getlength(text[:number]) - number * closer for number in range(len(text))
    ]
    return places, font.getlength(text) - (len(text) - 1) * closer


def _pull(
    font: ImageFont.FreeTypeFont,
    text: str,
    places: list[float],
    middle: float,
    spread: float,
) -> list[float]:
    """Return the place of each letter, closer to this middle or further from it."""
    if len(places) < len(text):
        places = [font.getlength(text[:number]) for number in range(len(text))]
    return [
        middle + (place + half - middle) * spread - half
        for place, letter in zip(places, text, strict=True)
        for half in (font.getlength(letter) / 2,)
    ]


def _letter_font(
    font: ImageFont.FreeTypeFont, words: Words, letter: str, height: float
) -> ImageFont.FreeTypeFont:
    """Return the font that a letter of a text is written in."""
    if letter == "-" and words.dash is not None:
        return _font(words.dash, round(height, 1))
    return font


def _letters(
    font: ImageFont.FreeTypeFont, words: Words, text: str, height: float
) -> tuple[list[float], float]:
    """Return the place of each letter of a text, and the width of the text.

    A text is in one place, unless its letters have a gap or closeness of their own.
    """
    if words.dash is not None:
        places, x = [], 0.0
        for letter in text:
            places.append(x)
            own = _letter_font(font, words, letter, height)
            x += own.getlength(letter) - words.closer * height
        return places, x + words.closer * height
    if words.gap is not None:
        return _spread(font, text, words.gap * height)
    if words.closer:
        return _tighten(font, text, words.closer * height)
    return [0.0], font.getlength(text)


def _paint(picture: np.ndarray, part: np.ndarray | float, color: Color) -> np.ndarray:
    """Color this part of a picture, whose shades of gray stay as they are."""
    painted = picture * (np.array(color, np.float32) / PLAIN_SHADE)
    return picture * (1 - part) + np.minimum(painted, 255) * part


def _paint_side(
    picture: np.ndarray, part: np.ndarray | float, paint: Paint, is_home: bool
) -> np.ndarray:
    """Color a team's part of a picture.

    On NBC the color gets lighter toward the foot, and a white dark toward the middle.
    """
    rows = np.arange(len(picture), dtype=np.float32)
    columns = np.arange(picture.shape[1], dtype=np.float32)
    if is_home:
        columns = columns[::-1]
    white = paint.white
    if white is None:
        if paint.glow is None:
            return _paint(picture, part, paint.color)
        color, glow = (np.array(each, np.float32) for each in (paint.color, paint.glow))
        share = np.interp(rows, *GLOW_ROWS)[:, None] * np.ones_like(columns)
        share[: BOX_ROWS[0]] *= np.interp(columns, *GLOW_ENDS)
        painted = picture / PLAIN_SHADE * (color + (glow - color) * share[..., None])
        return picture * (1 - part) + np.minimum(painted, 255) * part
    # It has no shading of its own but this.
    light = np.empty_like(picture)
    for channel in range(3):
        bar_tones = white.top[channel], white.foot[channel]
        box_tones = white.box_top[channel], white.box_foot[channel]
        light[..., channel] = np.where(
            rows < BOX_ROWS[0],
            np.interp(rows, BAR_ROWS, bar_tones),
            np.interp(rows, BOX_ROWS, box_tones),
        )[:, None]
    dark = picture / PLAIN_SHADE * np.array(white.end, np.float32)
    share = np.empty(picture.shape[:2], np.float32)
    share[: BOX_ROWS[0]] = np.interp(columns, *WHITE_ENDS)
    share[BOX_ROWS[0] :] = np.interp(columns, *WHITE_BOX_ENDS)
    painted = dark + (light - dark) * share[..., None]
    return picture * (1 - part) + np.minimum(painted, 255) * part


def _tint_edge(picture: np.ndarray, part: np.ndarray, paint: Paint) -> np.ndarray:
    """Tint the light edge of NBC's box for the down, drawn for the home team."""
    if paint.white is not None:
        edge = np.array(_lighten(paint.white.box_foot, 20), np.float32)
    elif paint.glow is not None:
        strong = np.array(paint.glow, np.float32) * (255 / max(*paint.glow, 1))
        edge = np.array(EDGE_WHITE, np.float32) * (1 - EDGE_TINT) + strong * EDGE_TINT
    else:
        return picture
    high, wide = picture.shape[:2]
    outer = wide - 1 - np.arange(wide)
    rows = np.arange(high)[:, None]
    there = (rows >= EDGE_ROW) | ((rows >= BAR_ROWS[0]) & (outer < EDGE_COLUMN))
    there |= (rows >= LINE_ROWS[0]) & (rows <= LINE_ROWS[1])
    fades = np.interp(outer, EDGE_FADES, (1, 0))
    share = (there * fades)[..., None].astype(np.float32) * (1 - part)
    light = np.minimum(picture.max(axis=2, keepdims=True) / 165, 1)
    return picture + (light * edge - picture) * share


def _is_box_there(bar: Bar, display: Display, has_text: bool) -> bool:
    """Tell whether something is in a box for the down that moves with the ball."""
    if display.down is not None or has_text:
        return True
    return bar.away_play_clock is not None and display.play_clock is not None


def _paint_plate(
    bar: Bar, away: Paint, home: Paint, display: Display, has_text: bool = False
) -> Image.Image:
    """Put the team colors on the plate, and the down's box on the right side.

    A text that stands in for the down has the box as well.
    """
    has_box = bar.away_down is not None and _is_box_there(bar, display, has_text)
    # A new one each time, as more is laid on it.
    return _paint_teams(bar, away, home, display.away_has_ball, has_box).copy()


# This is slow, and only changes with the teams, the ball and the box: no clock.
@lru_cache(maxsize=16)
def _paint_teams(
    bar: Bar, away: Paint, home: Paint, away_has_ball: bool | None, has_box: bool
) -> Image.Image:
    """Return the plate in the colors of the teams, with the box that moves if there."""
    plate = np.asarray(_open(f"bars/{bar.plate}.png"))
    colors = plate[..., :3].astype(np.float32)
    box = Paint(bar.box_color)
    if away_has_ball is not None:
        box = away if away_has_ball else home
    if bar.plate != "fox":
        teams = np.asarray(_open(f"bars/{bar.plate}_teams.png")).astype(np.float32)
        in_box = box if box.box is None else Paint(box.box)
        sides = (away, False), (home, True), (in_box, not away_has_ball)
        for channel, (paint, is_home) in enumerate(sides):
            part = teams[..., channel, None] / 255
            shades = colors
            colors = _paint_side(shades, part, paint, is_home)
            if paint.panel is not None:
                behind = np.asarray(_open(f"bars/{bar.plate}_logos.png").convert("L"))
                behind = part * (behind[..., None].astype(np.float32) / 255)
                # Of what the plate has there, not of the color on it now.
                panel = _paint(shades, part, paint.panel)
                colors += (panel - colors) * np.where(
                    part > 0, behind / np.maximum(part, 1e-3), 0
                )
    if bar.gets_darker:
        darker = _open(f"bars/{bar.plate}_darker.png").convert("L")
        colors = np.maximum(colors - np.asarray(darker)[..., None], 0)
    image = Image.fromarray(np.dstack([colors.astype(np.uint8), plate[..., 3]]))
    if not has_box:
        return image
    # The box is drawn for the home side.
    tab = np.asarray(_open(f"bars/{bar.plate}_tab.png"))
    part = 1
    if bar.copied:
        teams = _open(f"bars/{bar.plate}_tab_teams.png").convert("L")
        part = np.asarray(teams)[..., None].astype(np.float32) / 255
        # With the box comes the rest of its half, which always has a team's color.
        box = away if away_has_ball else home
    colors = _paint_side(tab[..., :3].astype(np.float32), part, box, True)
    if isinstance(part, np.ndarray):
        colors = _tint_edge(colors, part, box)
    colors = colors.astype(np.uint8)
    under = Image.fromarray(np.dstack([colors, tab[..., 3]]))
    if away_has_ball:
        under = ImageOps.mirror(under)
    if bar.copied:
        # It takes the place of the plain half.
        middle = image.width // 2
        left = 0 if away_has_ball else middle
        half = under.crop((left, 0, left + middle, image.height))
        image.paste(half, (left, 0))
        return image
    under.alpha_composite(image)
    return under


class _Canvas:
    """The bar while it is being drawn, enlarged to its size on screen."""

    def __init__(self, bar: Bar, plate: Image.Image, width: int) -> None:
        self.bar = bar
        self.scale = width / plate.width
        size = (width, max(round(plate.height * self.scale), 1))
        self.image = plate.resize(size, Image.Resampling.LANCZOS)
        self.draw = ImageDraw.Draw(self.image)
        # Where the bar is, but solid, for what goes on it.
        self.outline = self.image.getchannel("A").point(
            [min(round(alpha / bar.body), 255) for alpha in range(256)]
        )
        # How far from the middle of its text each letter is, of the usual.
        self.spread = 1.0
        # Where the helmets and logos themselves are, without what is around them, on a
        # bar that needs to know.
        self.logos = Image.new("L", size)
        # How light a helmet or logo is drawn without its colors, of what it was; None
        # if it keeps them.
        self.gray: float | None = None

    def bare(self, color: Color) -> "_Canvas":
        """Return one of the same size with nothing on it, for this color.

        So the soft edges of what is drawn there have the color as well.
        """
        canvas = copy(self)
        canvas.image = Image.new("RGBA", self.image.size, (*color, 0))
        canvas.draw = ImageDraw.Draw(canvas.image)
        return canvas

    def modern_logo(self, name: str, side: Side) -> None:
        """Draw a logo as large and where the network has it, partly cut off if it is a
        large one."""
        team = Path(name).stem
        spot = LOGOS[self.bar.plate][team]
        zoom = spot.zoom
        if name.startswith(ALTERNATE_LOGOS):
            zoom *= ALTERNATES[team]
        width, height = (most * zoom for most in self.bar.logo_size)
        column = spot.left if side is self.bar.away else spot.right
        middle = column, spot.y
        plain = self.image.copy()
        self.emblem(name, middle, height, width=width, part=side.logo_part)
        if self.bar.logo_edge is None:
            return
        # The edge of the bar goes over the logo.
        thick = 2 * round(self.bar.logo_edge * self.scale) + 1
        round_brush = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (thick, thick))
        solid = (np.asarray(self.outline) > 128).astype(np.uint8)
        edge = (solid - cv2.erode(solid, round_brush)) * 255
        self.image.paste(plain, (0, 0), Image.fromarray(edge))

    def emblem(
        self,
        name: str,
        middle: Point,
        height: float,
        *,
        width: float | None = None,
        part: tuple[float, float, float, float] | None = None,
    ) -> None:
        """Draw a helmet with a thin light edge, or a logo over a soft shadow.

        Either makes it stand out on its color.
        """
        emblem = _soften(name) if name.startswith(MODERN_LOGOS) else _open(name)
        width = width or self.bar.emblem_width
        fit = min(height / emblem.height, width / emblem.width)
        size = [
            max(round(side * fit * self.scale), 1)
            for side in (emblem.width, emblem.height)
        ]
        emblem = emblem.resize((size[0], size[1]), Image.Resampling.LANCZOS)
        if self.gray is not None:
            shape, light = emblem.getchannel("A"), self.gray
            shades = [min(round(shade * light), LOGO_WHITE) for shade in range(256)]
            emblem = emblem.convert("L").point(shades).convert("RGBA")
            emblem.putalpha(shape)
        layer = Image.new("RGBA", self.image.size)
        place = [
            round(at * self.scale - side / 2)
            for at, side in zip(middle, size, strict=True)
        ]
        layer.paste(emblem, (place[0], place[1]))
        shape = layer.getchannel("A")
        if name.startswith("helmets/"):
            light = Image.new("RGBA", self.image.size, WHITE)
            light.putalpha(_light_edge(shape))
        else:
            light = Image.new("RGBA", self.image.size)
            light.putalpha(self._shadow(shape))
        light.alpha_composite(layer)
        if self.bar.plate != "fox":
            # Nothing else may hang over the plate's edge.
            alpha = light.getchannel("A")
            light.putalpha(ImageChops.multiply(alpha, self.outline))
        if self.bar.logo_places:
            shown = _open(f"bars/{self.bar.plate}_logos.png").convert("L")
            shown = shown.resize(light.size, Image.Resampling.LANCZOS)
            light.putalpha(ImageChops.multiply(light.getchannel("A"), shown))
        elif part is not None:
            left, top, right, bottom = (round(value * self.scale) for value in part)
            if self.bar.logo_edge is not None:
                feet = light.getchannel("A")
                feet.paste(0, (0, 0, feet.width, bottom))
                feet = feet.filter(ImageFilter.GaussianBlur(2 * self.scale))
                feet = ImageChops.multiply(feet, self.outline)
                feet.paste(0, (0, 0, feet.width, bottom))
                shadow = Image.new("RGBA", light.size)
                shadow.putalpha(feet.point(_scale_all(FEET_OPACITY)))
                self.image.alpha_composite(shadow)
            shown = Image.new("RGBA", light.size)
            shown.paste(light.crop((left, top, right, bottom)), (left, top))
            light = shown
        if self.bar.record_strip is not None:
            itself = light.getchannel("A").point(_LOGO_ITSELF)
            self.logos = ImageChops.lighter(self.logos, itself)
        self.image.alpha_composite(light)
        self.draw = ImageDraw.Draw(self.image)

    def _shadow(self, shape: Image.Image) -> Image.Image:
        """Return how dark the shadow of this shape is everywhere, a little below it."""
        # By the full size of the bar in the game, so it looks the same on every bar.
        pixel = self.image.width / self.bar.width * SHADOW_SIZE
        lower = Image.new("L", shape.size)
        lower.paste(shape, (round(pixel * 0.5), round(pixel * 0.85)))
        lower = lower.filter(ImageFilter.GaussianBlur(pixel * 0.7))
        edge = _widen(shape)
        edge = edge.filter(ImageFilter.GaussianBlur(max(pixel * 0.2, 0.5)))
        return ImageChops.lighter(
            lower.point(_scale_all(SHADOW_OPACITY)),
            edge.point(_scale_all(EDGE_OPACITY)),
        )

    def _fit(
        self, words: Words, parts: tuple[tuple[str, str], ...]
    ) -> tuple[float, list[ImageFont.FreeTypeFont], list[float]]:
        """Return how high these texts are written to fit their room.

        With the font and the width of each.
        """
        height = words.height * self.scale
        sizes = {"big": 1, "late": 1, "overtime": self.bar.overtime}
        while True:
            fonts = [
                _font(
                    words.font or self.bar.font,
                    round(height * sizes.get(look, self.bar.small), 1),
                )
                for _, look in parts
            ]
            widths = [
                _letters(font, words, text, height)[1]
                for font, (text, _) in zip(fonts, parts, strict=True)
            ]
            if parts[-1][1] == "raised":
                # Right beside the digit, however much room the font leaves there.
                _, digit_ends = _ink(fonts[0], parts[0][0])
                letters_start, _ = _ink(fonts[1], parts[1][0])
                widths[0] = digit_ends - letters_start + RAISED_GAP * height
            if sum(widths) <= words.room * self.scale or height < 5:
                return height, fonts, widths
            height *= 0.94

    def width(self, words: Words, *parts: tuple[str, str]) -> float:
        """Return how wide these texts are written, in pixels of the plate."""
        return sum(self._fit(words, parts)[2]) / self.scale

    def write(self, words: Words, *parts: tuple[str, str]) -> None:
        """Write texts in a row, each with letters of one look.

        The looks are "big", "small", "raised" and "overtime", which has a size of its
        own on every bar, and "late" for the last seconds of a play clock whose digits
        change color.
        """
        if words.squeeze:
            self._squeezed_text(words, "".join(text for text, _ in parts))
            return
        height, fonts, widths = self._fit(words, parts)
        x = words.middle[0] * self.scale - sum(widths) * words.before
        middle = x + sum(widths) / 2
        base = words.middle[1] * self.scale + height / 2
        for font, width, (text, look) in zip(fonts, widths, parts, strict=True):
            y = base
            if look == "raised":
                y -= height * (1 - self.bar.small)
            elif look == "overtime" and self.bar.overtime_centered:
                y -= height * (1 - self.bar.overtime) / 2
            color = words.color or self.bar.white
            late = self.bar.late_digits if look == "late" else None
            # Their own color inside, which leaves an edge of the color they had.
            core = None if late is None else (late.color, late.edge * height)
            if words.line is not None:
                self._dark_line(words, text, words.line)
            places, _ = _letters(font, words, text, height)
            if self.spread != 1:
                places = _pull(font, text, places, middle - x, self.spread)
            soft = self.bar.text_edge or words.fade or words.foot < 1
            if soft or core or len(places) > 1:
                self._soft_text((x, y), text, font, color, words, places, height, core)
                x += width
                continue
            start = x + places[0]
            self.draw.text((start, y), text, font=font, fill=color, anchor="ls")
            x += width

    def _finer(
        self, words: Words, text: str, reach: float
    ) -> tuple[np.ndarray, tuple[int, int]]:
        """Return the shape of a text, FINER times as large, with this much around it.

        And the pixel of the bar where that starts. It is cut off where the bar ends. A
        text that is to be squeezed is as narrow as its room here.
        """
        scale = FINER * self.scale
        height = words.height * scale
        font = _font(words.font or self.bar.font, round(height, 1))
        places, wide = _letters(font, words, text, height)
        left = words.middle[0] * scale - wide * words.before
        foot = words.middle[1] * scale + height / 2
        # In whole pixels of the bar. Some letters reach a little above or below the
        # digits.
        room = height / 2 + reach * scale
        x0, y0 = (
            max(floor(edge / FINER), 0) for edge in (left - room, foot - height - room)
        )
        x1 = min(ceil((left + wide + room) / FINER), self.image.width)
        y1 = min(ceil((foot + room) / FINER), self.image.height)
        shape = Image.new("L", ((x1 - x0) * FINER, (y1 - y0) * FINER))
        draw = ImageDraw.Draw(shape)
        for x, letter in zip(places, text if len(places) > 1 else [text], strict=True):
            place = (left + x - x0 * FINER, foot - y0 * FINER)
            own = _letter_font(font, words, letter, height)
            draw.text(place, letter, font=own, fill=255, anchor="ls")
        finer = np.asarray(shape)
        narrower = words.room * scale / wide
        if words.squeeze and narrower < 1:
            # Toward its place, which stays. The places are those of the middles of the
            # pixels.
            stays = words.middle[0] * scale - x0 * FINER - 0.5
            matrix = np.array([[narrower, 0, stays * (1 - narrower)], [0, 1, 0]])
            finer = cv2.warpAffine(finer, matrix, shape.size, flags=cv2.INTER_LINEAR)
        return finer, (x0, y0)

    def _squeezed_text(self, words: Words, text: str) -> None:
        """Write a text that gets narrower where it is too long, and never lower.

        At its exact place: by whole pixels, it would jump when its width changes.
        """
        shape, corner = self._finer(words, text, 0)
        solid = Image.fromarray(_reduce(shape))
        layer = Image.new("RGBA", solid.size, words.color or self.bar.white)
        layer.putalpha(solid)
        self.image.alpha_composite(layer, corner)
        self.draw = ImageDraw.Draw(self.image)

    def _dark_line(self, words: Words, text: str, line: tuple[float, float]) -> None:
        """Lay a dark line around the letters of a text, before they are written."""
        wide, dark = line
        shape, corner = self._finer(words, text, wide)
        reach = 2 * round(FINER * wide * self.scale) + 1
        tip = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (reach, reach))
        around = Image.fromarray(_reduce(cv2.dilate(shape, tip)))
        layer = Image.new("RGBA", around.size, (0, 0, 0, 0))
        layer.putalpha(around.point(_scale_all(dark)))
        self.image.alpha_composite(layer, corner)
        self.draw = ImageDraw.Draw(self.image)

    def _soft_text(
        self,
        place: Point,
        text: str,
        font: ImageFont.FreeTypeFont,
        color: Color,
        words: Words,
        places: list[float],
        height: float,
        core: tuple[Color, float] | None = None,
    ) -> None:
        """Write a text that changes from its top to its foot, or has a dark edge.

        A core is another color inside the letters, this far in from their edge.
        """
        shape = Image.new("L", self.image.size)
        draw = ImageDraw.Draw(shape)
        # Letter by letter, or in one piece if there is only one place.
        for x, letter in zip(places, text if len(places) > 1 else [text], strict=False):
            own = _letter_font(font, words, letter, height)
            draw.text((place[0] + x, place[1]), letter, font=own, fill=255, anchor="ls")
        blur = max(self.scale, 0.7)
        found = _crop_around(shape, ceil(3 * blur) + 4)
        if found is None:
            return
        shape, corner = found
        # So that it can be read on any ground.
        if self.bar.text_edge and words.line is None:
            wide = _widen(shape)
            wide = wide.filter(ImageFilter.GaussianBlur(blur))
            edge = Image.new("RGBA", shape.size, (0, 0, 0, 0))
            edge.putalpha(
                wide.point([value * TEXT_EDGE_OPACITY // 255 for value in range(256)])
            )
            self.image.alpha_composite(edge, corner)
        # From the top of the letters to their foot.
        _, top, _, _ = font.getbbox("0", anchor="ls")
        down = (np.arange(shape.height) + corner[1] - place[1] - top) / -top
        light = words.fade * (1 - 2 * np.clip(down, 0, 1))
        colors = np.clip(np.array(color) + light[:, None], 0, 255)
        column = Image.fromarray(colors[:, None].astype(np.uint8))
        layer = column.resize(shape.size).convert("RGBA")
        # The networks' digits stay solid down to their middle, and then fade faster and
        # faster.
        gone = (1 - words.foot) * np.clip(2 * down - 1, 0, 1) ** FADE_CURVE
        solid = np.asarray(shape) * (1 - gone[:, None])
        layer.putalpha(Image.fromarray(solid.astype(np.uint8)))
        self.image.alpha_composite(layer, corner)
        if core is not None:
            inside = Image.new("RGBA", shape.size, (*core[0], 0))
            inside.putalpha(_inset(shape, core[1]))
            self.image.alpha_composite(inside, corner)
        self.draw = ImageDraw.Draw(self.image)

    def record(
        self, side: Side, text: str, color: Color, ink: Color | None = None
    ) -> None:
        """Write the record of a team of this color, if there is any.

        In another ink if one is given, and else as the bar has it.
        """
        words = side.record
        if words is None or not text:
            return
        self.record_ground(side, text, color)
        tag, is_home = self.bar.record_tag, side is self.bar.home
        if tag is not None and _is_wide(is_home, text):
            x = tag.home_middle if is_home else tag.away_middle
            words = replace(words, middle=(x, words.middle[1]))
        if ink is not None:
            words = replace(words, color=ink)
        if words.color is None:
            words = replace(words, color=record_color(self.bar, color))
        self.write(words, (text, "big"))

    def record_ground(self, side: Side, text: str, color: Color) -> None:
        """Draw what lies behind a record."""
        if self.bar.record_tag is not None:
            is_home = side is self.bar.home
            tag = _draw_tag(self.bar, self.image.size, is_home, _is_wide(is_home, text))
            self.image.alpha_composite(tag)
            self.draw = ImageDraw.Draw(self.image)
        if self.bar.record_strip is not None:
            self._dark_strip(self.bar.record_strip, side is self.bar.home, color)

    def _dark_strip(self, strip: RecordStrip, is_home: bool, color: Color) -> None:
        """Lay a strip that gets darker outward on a corner of the bar, and its line."""
        scale, width = self.scale, self.image.width
        # Only the part of the bar with it, from the outer end.
        wide = min(ceil(max(strip.end, strip.line[1]) * scale), width)
        top = floor(strip.line_top * scale)
        foot = min(ceil(strip.foot * scale), self.image.height)
        left = width - wide if is_home else 0
        box = (left, top, left + wide, foot)
        part = np.asarray(self.image.crop(box)).astype(np.float32)
        logo = np.asarray(self.logos.crop(box), np.float32) / 255
        if is_home:
            part, logo = part[:, ::-1], logo[:, ::-1]
        x = (np.arange(wide) + 0.5) / scale

        def cover(start: float, end: float, first: int, count: int) -> np.ndarray:
            """Return how much of each pixel from the first on is between these."""
            edges = np.arange(first, first + count)
            inside = np.minimum(edges + 1, end * scale)
            return np.clip(inside - np.maximum(edges, start * scale), 0, 1)

        def fade(full: float, gone: float) -> np.ndarray:
            """Return how much is left: all of it up to here, and nothing from there."""
            return np.clip((gone - x) / (gone - full), 0, 1)

        across = cover(strip.outer, strip.line[1], 0, wide) * strip.light
        down = cover(strip.line_top, strip.line_foot, top, foot - top)[:, None]
        free, over = (across * fade(*each) for each in (strip.line, strip.on_logo))
        light = (down * (free * (1 - logo) + over * logo))[..., None]
        shown = part[..., :3] / 255
        lined = np.array(_color_at(self.bar, strip.color_at, color)) / 255
        shown = shown + (1 - shown) * light * lined
        across = cover(strip.outer, strip.end, 0, wide) * strip.dark
        down = cover(strip.top, strip.foot, top, foot - top)[:, None]
        dark = (down * across * fade(strip.outer, strip.end))[..., None]
        shown = shown * (1 - dark) / (1 - strip.spare * dark * shown)
        part[..., :3] = np.rint(np.clip(shown, 0, 1) * 255)
        if is_home:
            part = part[:, ::-1]
        self.image.paste(Image.fromarray(part.astype(np.uint8)), box[:2])
        self.draw = ImageDraw.Draw(self.image)

    def count(self, number: int, rest: str, words: Words) -> None:
        """Write "1st" and what may follow, in this bar's letters."""
        text = ordinal(number)
        ending = text[1:] if self.bar.lower_case else text[1:].upper()
        look = "raised" if self.bar.raised else "small"
        if self.bar.small_words and rest:
            # Of "2nd & 7" only the digits are big, of "2nd Down" the word is too.
            between = " & " if rest.startswith(" & ") else " "
            last = rest.removeprefix(between)
            self.write(
                words, (text[0], "big"), (ending + between, "small"), (last, "big")
            )
        elif (self.bar.lower_case or self.bar.large_words) and rest:
            self.write(words, (text[0] + ending + rest, "big"))
        elif rest:
            self.write(words, (text[0], "big"), (ending, "small"), (rest, "big"))
        else:
            ending = text[1:] if self.bar.lower_quarter else text[1:].upper()
            self.write(words, (text[0], "big"), (ending, look))

    def _mark(
        self, place: Point, share: float = MARK_SHARE
    ) -> tuple[int, int, int, int]:
        """Return the part of the bar with the mark of this timeout, soft edges too.

        Every side is rounded outward, so that nothing of it is left out.
        """
        (x, y), (width, height) = place, self.bar.timeout_size
        return (
            floor(x * self.scale),
            floor((y - MARK_EDGE) * self.scale),
            ceil((x + width * share) * self.scale),
            ceil((y + height + MARK_EDGE) * self.scale),
        )

    def _moved_marks(self, side: Side) -> list[tuple[int, int]]:
        """Return the top left corner of each timeout's mark in overtime.

        As far from the first usual one as its place is, to the nearest pixel.
        """
        left, top, _, _ = self._mark(side.timeouts[0])
        start = side.timeouts[0][0]
        return [
            (left + round((x - start) * self.scale), top)
            for x, _ in side.overtime_timeouts
        ]

    def move_timeouts(self, side: Side) -> None:
        """Take the plate's timeouts away, and put copies of the first in other places.

        For overtime, on the bare plate: nothing else is near them yet.
        """
        dark = self.image.crop(self._mark(side.timeouts[0]))
        boxes = [self._mark(place, 1) for place in side.timeouts]
        # All of it, with a pixel to spare for what the resizing spread.
        self.image.paste(
            (0, 0, 0, 0),
            (
                min(box[0] for box in boxes) - 1,
                min(box[1] for box in boxes) - 1,
                max(box[2] for box in boxes) + 1,
                max(box[3] for box in boxes) + 1,
            ),
        )
        for corner in self._moved_marks(side):
            self.image.paste(dark, corner)
        self.draw = ImageDraw.Draw(self.image)

    def timeouts(
        self,
        side: Side,
        left: int | None,
        in_overtime: bool = False,
        ink: Color | None = None,
    ) -> None:
        """Light up the timeouts that are left. The plate shows the used ones."""
        if left is None:
            return
        white = ink or self.bar.timeout_white or self.bar.white
        lit = _open(f"bars/{self.bar.plate}_timeouts.png").convert("L")
        lit = lit.resize(self.image.size, Image.Resampling.LANCZOS)
        width, height = self.bar.timeout_size
        shown = Image.new("L", lit.size)
        if in_overtime and side.overtime_timeouts:
            shape = lit.crop(self._mark(side.timeouts[0]))
            for corner in self._moved_marks(side)[:left]:
                shown.paste(shape, corner)
            left = 0
        for x, y in side.timeouts[:left]:
            place = (x, y, x + width, y + height)
            x0, y0, x1, y1 = (round(value * self.scale) for value in place)
            shown.paste(lit.crop((x0, y0, x1, y1)), (x0, y0))
        layer = Image.new("RGBA", lit.size, white)
        layer.putalpha(shown)
        self.image.alpha_composite(layer)
        self.draw = ImageDraw.Draw(self.image)

    def fill(
        self,
        name: str,
        color: Color,
        *,
        turned: bool = False,
        apart: int = 0,
        around: Point = (0, 0),
        upper: bool | None = None,
    ) -> None:
        """Lay a color on the bar in the shape of one of the network's own pictures.

        What is left and right of a place can be moved apart, away from it. And only
        what is above the place, or only the rest, can be laid on it.
        """
        shape = _open(f"bars/{self.bar.plate}_{name}.png").convert("L")
        if upper is not None:
            line = round(around[1])
            rows = (line, shape.height) if upper else (0, line)
            shape.paste(0, (0, rows[0], shape.width, rows[1]))
        if apart:
            shape = _move_apart(shape, apart, around)
        if turned:
            shape = ImageOps.mirror(shape)
        shape = shape.resize(self.image.size, Image.Resampling.LANCZOS)
        layer = Image.new("RGBA", self.image.size, color)
        # Nothing shows outside the bar, such as an arrow in a box that is not there.
        layer.putalpha(ImageChops.multiply(shape, self.outline))
        self.image.alpha_composite(layer)
        self.draw = ImageDraw.Draw(self.image)

    def cover(self, name: str) -> None:
        """Lay one of the network's own pictures on the bar, in its own colors."""
        picture = _open(f"bars/{self.bar.plate}_{name}.png")
        picture = picture.resize(self.image.size, Image.Resampling.LANCZOS)
        # Nothing shows outside the bar.
        shown = ImageChops.multiply(picture.getchannel("A"), self.outline)
        picture.putalpha(shown)
        self.image.alpha_composite(picture)
        self.draw = ImageDraw.Draw(self.image)

    def marker(
        self, side: Side, place: tuple[float, float, float], color: Color
    ) -> None:
        """Draw a white triangle above a score, with a glow in the team's color."""
        x, (width, height, top) = side.score.middle[0], place
        red, green, blue = ((3 * value + 255) // 4 for value in color)
        glow = 0.8 * width
        # Only the part of the bar with the triangle, and room for its soft edges.
        left, upper = (
            max(floor(start * self.scale) - 4, 0) for start in (x - glow, top)
        )
        right = min(ceil((x + glow) * self.scale) + 4, self.image.width)
        foot = min(ceil((top + height) * self.scale) + 4, self.image.height)
        size = right - left, foot - upper
        # Larger at first, for sharp but smooth edges.
        large = 8 * self.scale
        layer = Image.new("RGBA", (size[0] * 8, size[1] * 8))
        draw = ImageDraw.Draw(layer)
        for half, fill in ((glow, (red, green, blue)), (width / 2, self.bar.white)):
            corners = ((x - half, top), (x + half, top), (x, top + height))
            draw.polygon(
                [(x * large - 8 * left, y * large - 8 * upper) for x, y in corners],
                fill=fill,
            )
        layer = layer.resize(size, Image.Resampling.LANCZOS)
        self.image.alpha_composite(layer, (left, upper))
        self.draw = ImageDraw.Draw(self.image)

    def arrow(self, middle: Point, points_right: bool) -> None:
        """Draw an arrow for the team that has the ball."""
        x, y = (value * self.scale for value in middle)
        usual = self.bar.clock.height * 5 / 7
        width, height = self.bar.arrow_size or (usual, usual)
        tip = width / 2 * self.scale * (1 if points_right else -1)
        high = height / 2 * self.scale
        self.draw.polygon(
            [(x - tip, y - high), (x + tip, y), (x - tip, y + high)],
            self.bar.white,
        )

    def box(self, box: LastSeconds, color: Color) -> None:
        """Draw the box behind the play clock."""
        left, top, right, bottom = (round(value * self.scale) for value in box.corners)
        if box.colors_white:
            self._color_white((left, top, right, bottom), color)
            return
        # Pillow cannot draw one that is nothing but round.
        roundest = max((bottom - top) / 2 - 1, 0)
        self.draw.rounded_rectangle(
            (left, top, right, bottom),
            min(box.radius * self.scale, roundest),
            fill=color,
        )

    def _color_white(self, place: tuple[int, int, int, int], color: Color) -> None:
        """Give what is white in this place a color, and leave its dark edges."""
        part = np.asarray(self.image.crop(place)).astype(np.float32)
        light = part[..., :3].min(axis=2, keepdims=True) / 255
        # The dark gray of the bar itself stays as it is.
        share = np.clip((light - 0.2) / 0.15, 0, 1)
        colored = light * np.array(color, np.float32)
        part[..., :3] = part[..., :3] * (1 - share) + colored * share
        self.image.paste(Image.fromarray(part.astype(np.uint8)), place[:2])
        self.draw = ImageDraw.Draw(self.image)


def _tint(color: Color) -> Color:
    """Return a light tint of the color, for an arrow that stands out on it."""
    strong = [value * TINT_STRENGTH / max(*color, 1) for value in color]
    average = sum(strong) / 3
    white = max((TINT_LIGHT - average) / (255 - average), 0)
    red, green, blue = (round(value + (255 - value) * white) for value in strong)
    return red, green, blue


@lru_cache
def _color_at(bar: Bar, place: tuple[int, int], color: Color) -> Color:
    """Return the color of a place on the bar, for two teams of this color."""
    paint = Paint(color)
    plate = _paint_plate(bar, paint, paint, Display("", 0, "", 0))
    red, green, blue = np.asarray(plate)[place[1], place[0], :3].tolist()
    return red, green, blue


def _luminance(color: Color | np.ndarray) -> float:
    """Return how light a color is, up to 1, by the rules for texts on the web."""
    parts = np.asarray(color, float) / 255
    linear = np.where(parts <= 0.04045, parts / 12.92, ((parts + 0.055) / 1.055) ** 2.4)
    return float(linear @ np.array([0.2126, 0.7152, 0.0722]))


@lru_cache
def _under_records(bar: Bar, color: Color) -> tuple[float, ...]:
    """Return how light the bar of a team of this color is under each side's record."""
    nobody, paint = Display("", 0, "", 0), Paint(color)
    plate = np.asarray(_paint_plate(bar, paint, paint, nobody))[..., :3]
    return tuple(
        _luminance(plate[top:foot, left:right].mean(axis=(0, 1)))
        for left, top, right, foot in UNDER_RECORDS
    )


def _record_contrast(bar: Bar, ink: Color, color: Color) -> float:
    """Return the contrast of a record to the bar of its team, by the rules of the web.

    On the side with less of it, so that a team looks the same on both. 1 is none.
    """
    written = _luminance(ink)
    return min(
        (max(written, under) + 0.05) / (min(written, under) + 0.05)
        for under in _under_records(bar, color)
    )


def _lighten(color: Color, by: int) -> Color:
    """Return a color this much lighter in red, green and blue."""
    red, green, blue = (min(value + by, 255) for value in color)
    return red, green, blue


@lru_cache
def _faint_ink(bar: Bar, color: Color) -> Color:
    """Return a color a little lighter than the team's, or light enough to be read."""
    ink = _lighten(color, FAINT_LIGHTER)
    if _record_contrast(bar, ink, color) >= LEAST_CONTRAST:
        return ink
    while ink != WHITE and _record_contrast(bar, ink, color) < GOOD_CONTRAST:
        ink = _lighten(ink, 1)
    return ink


def _blend(white: Color, color: Color, share: float) -> Color:
    """Return a white with this share of a color in it."""
    red, green, blue = (
        round(light + (part - light) * share)
        for light, part in zip(white, color, strict=True)
    )
    return red, green, blue


def record_color(bar: Bar, color: Color) -> Color:
    """Return what the record of a team of this color is written in."""
    match bar.record_ink:
        case RecordInk.PLAIN:
            return bar.white
        case RecordInk.TINTED:
            return _blend(bar.white, _tint(color), RECORD_TINT)
        case RecordInk.SHADED:
            return _blend(bar.white, color, RECORD_SHADE)
        case RecordInk.FAINT:
            return _faint_ink(bar, color)
        case RecordInk.TEAM:
            return color


def _is_wide(is_home: bool, text: str) -> bool:
    """Tell whether a record has the wide tag, as on Prime: 2-11 has it on the right."""
    return len(text) > (3 if is_home else 4)


@lru_cache(maxsize=4)
def _score_line(plate: str, is_home: bool) -> np.poly1d:
    """Return where the line between the logo and the score is on each row of a plate.

    It is slanted and a little round. This is for its lower part, where a tag ends.
    """
    places = np.asarray(_open(f"bars/{plate}_logos.png").convert("L")) > 127
    middle = places.shape[1] // 2
    rows, columns = [], []
    for row in range(TAG_ROWS, len(places)):
        half = np.nonzero(places[row, middle:] if is_home else places[row, :middle])[0]
        if len(half):
            rows.append(row + 0.5)
            columns.append(half[0] + middle if is_home else half[-1] + 1)
    return np.poly1d(np.polyfit(rows, columns, 2))


# A tag is the same for every team, and the bar is drawn again with every second.
@lru_cache(maxsize=8)
def _draw_tag(
    bar: Bar, size: tuple[int, int], is_home: bool, is_wide: bool
) -> Image.Image:
    """Return the tag behind a record alone, on a bar of this size.

    It is almost white. Near the score it gets darker, most of all at its top, and more
    see-through. All numbers are measured on Prime's broadcasts.
    """
    tag = bar.record_tag
    assert tag is not None
    width, rows = size
    places = _open(f"bars/{bar.plate}_logos.png").convert("L")
    scale, middle = width / places.width, places.width / 2
    top, foot = tag.home if is_home else tag.away
    wider = (tag.wider if is_home else -tag.wider) if is_wide else 0
    corners = (
        (top + wider, tag.top),
        (middle, tag.top),
        (middle, tag.foot),
        (foot + wider, tag.foot),
    )
    # Solid right up to the line, where the places of the logos are already fading.
    places = places.point([min(2 * value, 255) for value in range(256)])
    places = places.resize(size, Image.Resampling.LANCZOS)
    shape = _fill_corners(bar.plate, corners, width, rows, False)
    shape = shape * (np.asarray(places, np.float32) / 255)
    # How far each pixel is from that line, and how far down on the tag.
    x = (np.arange(width) + 0.5) / scale
    y = ((np.arange(rows) + 0.5) / scale)[:, None]
    line = _score_line(bar.plate, is_home)(y)
    away_from_it = np.maximum(x - line if is_home else line - x, 0)
    down = np.clip((y - tag.top) / (tag.foot - tag.top), 0, 1)
    near = np.exp(-((away_from_it / 14) ** 1.75))
    solid = 0.90 - 0.17 * near
    # How light it looks there, and how light it is without what shines through.
    seen = 233 - near * (92 - 52 * down)
    light = (seen - (1 - solid) * (105 - 45 * near)) / solid
    colors = np.clip(light[..., None] + np.array([-1, -0.3, 2.5]), 0, 255)
    picture = np.dstack([colors, shape * solid * 255])
    return Image.fromarray(np.rint(picture).astype(np.uint8))


def bar_height(bar: Bar, width: float) -> float:
    """Return how high the bar is at this width."""
    plate = _open(f"bars/{bar.plate}.png")
    return width * plate.height / plate.width


def find_scale(bar: Bar, width: float) -> float:
    """Return how many pixels one of the plate has when the bar is this wide."""
    return width / _open(f"bars/{bar.plate}.png").width


def bar_rows(bar: Bar, width: int) -> int:
    """Return how many rows of pixels the bar itself has when drawn this wide.

    A two-point play can have more rows, of a tab above it.
    """
    plate = _open(f"bars/{bar.plate}.png")
    return max(round(plate.height * (width / plate.width)), 1)


def straight_rows(bar: Bar, width: int) -> tuple[int, int]:
    """Return the row of pixels where the straight upper edge starts and the one where
    the lower edge ends, of the bar itself when drawn this wide.

    Both are rounded inward, so that nothing shows through along them.
    """
    rows = bar_rows(bar, width)
    if bar.straight is None:
        return 0, rows
    high = _open(f"bars/{bar.plate}.png").height
    upper, lower = bar.straight
    return ceil(upper / high * rows), floor(lower / high * rows)


def last_row_above(bar: Bar, width: int) -> int:
    """Return the row of pixels that ends on the picture's edge when the bar is above
    the picture, drawn this wide."""
    if bar.lower_above is None:
        return straight_rows(bar, width)[1]
    high = _open(f"bars/{bar.plate}.png").height
    return floor(bar.lower_above / high * bar_rows(bar, width))


@lru_cache(maxsize=4)
def _fit_ground(bar: Bar, width: int) -> Image.Image:
    """Return the field alone, as wide as the bar is drawn and as high as its rows."""
    assert bar.ground is not None
    size = width, bar_rows(bar, width)
    return _open(bar.ground).resize(size, Image.Resampling.LANCZOS)


def lay_on_ground(bar: Bar, picture: np.ndarray) -> np.ndarray:
    """Return the bar with its field behind it, or as it is if it has none.

    The field has the size of the bar itself, without what is above it.
    """
    if bar.ground is None:
        return picture
    width = picture.shape[1]
    rows = bar_rows(bar, width)
    laid = picture.copy()
    # The field gets that size only once, as a change lays a new picture in each step.
    field = _fit_ground(bar, width).copy()
    field.alpha_composite(Image.fromarray(laid[-rows:]))
    laid[-rows:] = np.asarray(field)
    return laid


def _reduce(shape: np.ndarray) -> np.ndarray:
    """Return a shape that is FINER times as large at its own size."""
    high, wide = shape.shape
    size = wide // FINER, high // FINER
    return cv2.resize(shape, size, interpolation=cv2.INTER_AREA)


def _inset(shape: Image.Image, by: float) -> Image.Image:
    """Return a shape made smaller all around, by this many pixels or a part of one."""
    # Where it is, or any one pixel if it is empty.
    box = shape.getbbox() or (0, 0, 1, 1)
    # Enlarged meanwhile, so that less than a pixel can be taken off.
    finer = 4
    part = np.asarray(shape.crop(box))
    high, wide = part.shape
    large = cv2.resize(
        part, (wide * finer, high * finer), interpolation=cv2.INTER_CUBIC
    )
    reach = 2 * max(round(by * finer), 1) + 1
    round_tip = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (reach, reach))
    smaller = cv2.resize(
        cv2.erode(large, round_tip), (wide, high), interpolation=cv2.INTER_AREA
    )
    inset = Image.new("L", shape.size)
    inset.paste(Image.fromarray(smaller), box[:2])
    return inset


def _move_apart(shape: Image.Image, by: int, around: Point) -> Image.Image:
    """Return a picture with what is left and right of a place moved away from it.

    From the height of the place down: what is above it stays.
    """
    x, top = round(around[0]), round(around[1])
    moved = shape.copy()
    moved.paste(0, (0, top, shape.width, shape.height))
    left = shape.crop((by, top, x, shape.height))
    right = shape.crop((x, top, shape.width - by, shape.height))
    moved.paste(left, (0, top))
    moved.paste(right, (x + by, top))
    return moved


@cache
def find_emblem(name: str, art: str, facing: str) -> str | None:
    """Return the team's picture of this kind, or of the next best one it has.

    A team that changed its name is missing one: the Titans have no 1998 pictures, for
    instance, and the Oilers no modern ones.
    """
    folders = {
        "helmet": "helmets",
        "classic": "logos/classic",
        "modern": "logos/modern",
    }
    for kind in (art, "classic", "modern"):
        # Logos look the same on both sides. Only among helmets, the Browns' turns with
        # them: it stands in for the one that the game does not have.
        turned = [f"{name}_{facing}.png"] if art == "helmet" else []
        for file_name in (*turned, f"{name}.png"):
            picture = f"{folders[kind]}/{file_name}"
            if files("athc.scorebug").joinpath("images", *picture.split("/")).is_file():
                return picture
    return None


def _week_text(display: Display) -> str:
    """Return what stands where a bar has its week."""
    # The league's name where no title tells the week, and in turns with the week.
    league = display.week is None or display.shows_league
    return "PNFL" if league else f"WEEK {display.week}"


def paint_sides(bar: Bar, display: Display, art: str) -> tuple[Paint, Paint]:
    """Return how the visitors and the home team are painted, with this kind of logo."""
    away = find_team(display.away_name, display.away_nickname)
    home = find_team(display.home_name, display.home_nickname)
    return paint_teams(bar.plate, away, home, art)


def under_flag(bar: Bar, display: Display) -> Display:
    """Return the score as the bar itself has it while a flag is up.

    The flag lies on the down's box, so that stays as it is below. A box that moves with
    the ball is closed instead.
    """
    if not display.flag:
        return display
    display = replace(display, flag=False, penalty=None)
    if bar.flag_in_box:
        return display
    in_box = bar.away_play_clock is not None
    return replace(
        display,
        down=None,
        to_go=None,
        play=Play.NORMAL,
        play_clock=None if in_box else display.play_clock,
        play_clock_in_play=None if in_box else display.play_clock_in_play,
    )


def down_says(bar: Bar, display: Display) -> object:
    """Return what is in the box for the down, None if nothing: to tell when it changes.

    The ball counts too, as the box has the color of the team that has it. A flag is
    not written by the bar itself, so it is left out here.
    """
    display = under_flag(bar, display)
    if display.down_text:
        return display.down_text, display.away_has_ball
    if display.play is Play.TWO_POINT and bar.two_point_text:
        return display.play, display.away_has_ball
    if display.play in bar.no_down_picture:
        return bar.no_down_picture
    return None if bar.week is None else _week_text(display)


def down_color(bar: Bar, display: Display, art: str) -> Color:
    """Return the color of what is written in the box for the down."""
    says = down_says(bar, display)
    if says == bar.no_down_picture and bar.picture_words:
        words = bar.picture_words[0][1]
    elif isinstance(says, str) and bar.week is not None:
        words = bar.week
    elif display.away_has_ball is not None:
        paint = paint_sides(bar, display, art)[0 if display.away_has_ball else 1]
        usual = paint.color if bar.down_in_team_color else bar.down.color
        return paint.down_ink or usual or bar.white
    else:
        words = bar.down
    return words.color or bar.white


def down_shape(bar: Bar, display: Display, width: int) -> np.ndarray:
    """Return how much of each pixel is the box for the down, up to 1.

    For the bar itself, drawn this wide, without what a two-point play has above it.
    """
    says = down_says(bar, display)
    moves = bar.away_down is not None
    corners = bar.down_box
    if says is None and moves:
        corners = ()  # the box is not there
    elif says == bar.no_down_picture:
        corners = bar.no_down_box or corners
    turned = moves and bool(display.away_has_ball)
    return _fill_corners(bar.plate, corners, width, bar_rows(bar, width), turned)


@lru_cache(maxsize=16)
def _fill_corners(
    plate: str, corners: tuple[Point, ...], width: int, rows: int, turned: bool
) -> np.ndarray:
    """Return how much of each pixel is inside these corners on a plate, up to 1."""
    # Larger at first, for smooth edges.
    scale = 4 * width / _open(f"bars/{plate}.png").width
    shape = Image.new("L", (4 * width, 4 * rows))
    if corners:
        places = [(x * scale, y * scale) for x, y in corners]
        ImageDraw.Draw(shape).polygon(places, fill=255)
    shape = shape.reduce(4)
    if turned:
        shape = ImageOps.mirror(shape)
    return np.asarray(shape, np.float32) / 255


@dataclass(frozen=True)
class Layers:
    """A bar as it is drawn, and apart: what stands in the down's place, and the rest.

    All are as large as the bar, and what is laid on it is on nothing.
    """

    whole: np.ndarray
    # Without what stands in the down's place, and without the marks.
    empty: np.ndarray
    # Only the plate in the colors of now, before any logo, text or clock lies on it.
    ground: np.ndarray
    _write: Callable[[float], np.ndarray]
    _mark: Callable[[], np.ndarray]
    _count: Callable[[], np.ndarray]

    @cached_property
    def text(self) -> np.ndarray:
        """Only what stands in the down's place: a text, or a picture and its ground."""
        return self._write(1)

    def spread_text(self, spread: float) -> np.ndarray:
        """Return that with the letters closer to each other, or further apart.

        They keep their size. The middle of each is at this much of its usual distance
        from the middle of the text.
        """
        return self.text if spread == 1 else self._write(spread)

    @cached_property
    def marks(self) -> np.ndarray:
        """Only the two arrows beside the down, which NBC has."""
        return self._mark()

    @cached_property
    def play_clock(self) -> np.ndarray:
        """Only the play clock, on a bar that has it in the box for the down."""
        return self._count()


@dataclass(frozen=True)
class _Down:
    """What stands in the down's place, and where."""

    bar: Bar
    # As this network shows it, and the kind of play without a down that comes.
    display: Display
    coming: Play | None
    words: Words
    # How far the arrows of the down's box move out, for the words of a two-point play.
    apart: int

    def write(self, canvas: "_Canvas") -> None:
        """Write it on a bar, or on nothing."""
        bar, display = self.bar, self.display
        if display.down is not None and display.to_go is not None:
            rest = display.down_text.removeprefix(ordinal(display.down))
            rest = rest if bar.lower_case else rest.upper()
            rest = rest.upper() if bar.large_goal and not display.to_go else rest
            canvas.count(display.down, rest, self.words)
        elif self.coming is Play.TWO_POINT and bar.two_point_text:
            canvas.write(self.words, *bar.two_point_text)
        elif self.coming in bar.no_down_picture:
            canvas.cover("no_down")
            for name, words in bar.picture_words:
                canvas.write(words, (name, "big"))
        elif bar.week is not None:
            canvas.write(bar.week, (_week_text(display), "big"))

    def mark(self, canvas: "_Canvas", color: Color) -> None:
        """Lay the two arrows of the down's box beside it, if it has any."""
        if not self.has_marks:
            return
        canvas.fill(
            "arrows",
            color,
            turned=bool(self.display.away_has_ball),
            apart=self.apart,
            around=self._around,
            upper=False,
        )

    @property
    def has_marks(self) -> bool:
        """Tell whether there are arrows for the team with the ball."""
        return self.bar.copied and self.display.away_has_ball is not None

    @property
    def _around(self) -> Point:
        # In the picture they are the home team's, at the height of its words.
        words = self.bar.down
        return words.middle[0], words.middle[1] - words.height

    def mark_name(self, canvas: "_Canvas", color: Color) -> None:
        """Lay the arrow beside the name of the team with the ball, if it has one."""
        if self.has_marks:
            canvas.fill(
                "arrows",
                color,
                turned=bool(self.display.away_has_ball),
                around=self._around,
                upper=True,
            )


def _prepare(bar: Bar, display: Display) -> tuple[Display, Play | None]:
    """Return the score as this network shows it, and what comes without a down."""
    display = under_flag(bar, display)
    if display.play_clock is None and bar.shows_clock_in_play:
        display = replace(display, play_clock=display.play_clock_in_play)
    has_down = display.down is not None and display.to_go is not None
    # A down that is there goes before the kind of play.
    coming = None if has_down or display.play is Play.NORMAL else display.play
    if coming in bar.hides_ball_on:
        in_box = bar.away_play_clock is not None
        display = replace(
            display,
            away_has_ball=None,
            play_clock=None if in_box else display.play_clock,
        )
    return display, coming


def _find_down(
    bar: Bar, display: Display, coming: Play | None, canvas: "_Canvas", art: str
) -> _Down:
    """Return what stands in the down's place, with the place and color it has now."""
    words = bar.down
    if display.away_has_ball:
        words = bar.away_down or words
    if display.away_has_ball is not None:
        words = replace(words, color=down_color(bar, display, art))
    apart = 0
    in_place = bar.two_point_text if coming is Play.TWO_POINT else ()
    if in_place and bar.two_point_room is not None:
        usual, words = words.room, replace(words, room=bar.two_point_room)
        # At a size too small to read, words are wider than any room.
        wide = min(canvas.width(words, *in_place), bar.two_point_room)
        apart = ceil(max(wide - usual, 0) / 2)
    return _Down(bar, display, coming, words, apart)


def draw_bar(
    bar: Bar, display: Display, width: int, art: str = "helmet"
) -> Image.Image:
    """Return the bar for this score, this many pixels wide."""
    return Image.fromarray(draw_layers(bar, display, width, art).whole)


def draw_layers(
    bar: Bar,
    display: Display,
    width: int,
    art: str = "helmet",
    looks: tuple[SideLook | None, SideLook | None] = (None, None),
) -> Layers:
    """Return the bar for this score, this many pixels wide, in layers.

    The visitors and the home team can each have another look than their own.
    """
    display, coming = _prepare(bar, display)
    away = find_team(display.away_name, display.away_nickname)
    home = find_team(display.home_name, display.home_nickname)
    away_look, home_look = (look or SideLook() for look in looks)
    away_paint, home_paint = (
        paint if look.color is None else Paint(look.color)
        for look, paint in zip(
            (away_look, home_look), paint_sides(bar, display, art), strict=True
        )
    )
    # Of the team with the ball.
    ball_paint = away_paint if display.away_has_ball else home_paint
    ball_color = ball_paint.color
    mark_color = _tint(ball_paint.glow or ball_color)
    if ball_paint.white is not None:
        mark_color = ball_paint.white.ink
    has_text = coming is Play.TWO_POINT and bool(bar.two_point_text)
    plate = _paint_plate(bar, away_paint, home_paint, display, has_text)
    if bar.league_mark:
        # On the plate at its own size: so the two are one picture at every size.
        plate.alpha_composite(_open(f"bars/{bar.plate}_league_mark.png"))
    canvas = _Canvas(bar, plate, width)
    plain = copy(canvas)
    if display.play_clock is None and bar.no_clock_picture:
        plain.image = canvas.image.copy()
        canvas.cover("no_clock")
    ground = np.asarray(plain.image)
    in_overtime = display.quarter == OVERTIME
    for side in (bar.away, bar.home):
        if in_overtime and side.overtime_timeouts:
            canvas.move_timeouts(side)
    if bar.league is not None:
        canvas.emblem(bar.league_logo, bar.league, bar.league_height)
    # Helmets face each other.
    for side, team, facing, look, paint in (
        (bar.away, away, "right", away_look, away_paint),
        (bar.home, home, "left", home_look, home_paint),
    ):
        if Part.EMBLEM in look.hides:
            continue
        canvas.gray = look.lighter if look.gray else None
        _draw_emblem(canvas, side, team, facing, art, paint)
    for side, team, record, points, timeouts, look, paint in (
        (
            bar.away,
            away,
            display.away_record,
            display.away_points,
            display.away_timeouts,
            away_look,
            away_paint,
        ),
        (
            bar.home,
            home,
            display.home_record,
            display.home_points,
            display.home_timeouts,
            home_look,
            home_paint,
        ),
    ):
        ink = look.ink
        if Part.RECORD not in look.hides:
            canvas.record(side, record, paint.color, ink or paint.record_ink)
        if Part.POINTS not in look.hides:
            score = replace(
                side.score, color=ink or paint.score_ink or side.score.color
            )
            canvas.write(score, (str(points), "big"))
        if Part.TIMEOUTS not in look.hides:
            canvas.timeouts(side, timeouts, in_overtime, ink)
        if side.name is not None and Part.NAME not in look.hides:
            name = side.name
            if paint.name_ink is not None:
                name = replace(name, color=paint.name_ink)
            canvas.write(name, (team.short, "big"))
    down = _find_down(bar, display, coming, canvas, art)
    play_clock = bar.play_clock
    if display.away_has_ball:
        play_clock = bar.away_play_clock or play_clock
    if display.away_has_ball is not None:
        side = bar.away if display.away_has_ball else bar.home
        down.mark_name(canvas, mark_color)
        if bar.ball_marker is not None:
            canvas.marker(side, bar.ball_marker, ball_color)
        if side.ball is not None:
            canvas.arrow(side.ball, not display.away_has_ball or bar.points_right)
    quarter = bar.quarter
    if display.play_clock is None and bar.quarter_alone is not None:
        quarter = replace(quarter, middle=bar.quarter_alone)
    if in_overtime:
        # Every network writes it so, where the quarter is.
        canvas.write(quarter, ("OT", "overtime"))
    elif display.quarter is not None:
        canvas.count(display.quarter, "", quarter)
    if display.seconds_left is not None:
        minutes, seconds = divmod(display.seconds_left, 60)
        time_left = f"{minutes}:{seconds:02}"
        if bar.bare_seconds and not minutes:
            time_left = f":{seconds:02}"
        canvas.write(bar.clock, (time_left, "big"))

    def write_play_clock(canvas: _Canvas) -> None:
        if display.play_clock is None:
            return
        words, box = play_clock, bar.last_seconds
        if box is not None and display.play_clock <= box.start:
            if bar.copied:
                canvas.fill("last_seconds", box.color)
            else:
                canvas.box(box, box.color)
            words = replace(words, color=None)
        digits = 1 if bar.short_play_clock else 2
        number = f"{display.play_clock:0{digits}}"
        late = bar.late_digits
        if late is None:
            canvas.write(words, (f"{bar.play_clock_mark}{number}", "big"))
        else:
            # The mark before the digits stays as it is.
            look = "late" if display.play_clock <= late.start else "big"
            canvas.write(words, (bar.play_clock_mark, "big"), (number, look))

    write_play_clock(canvas)
    # The rest is in the down's place, and is drawn on nothing as well when asked for.
    empty = np.asarray(canvas.image)
    bare = canvas.bare
    down.mark(canvas, mark_color)
    down.write(canvas)
    whole = np.asarray(canvas.image)
    above = 0
    tab = bar.two_point_tab
    if tab is not None and _has_tab(bar, display, coming):
        raised = _with_tab(bar, tab, canvas, ball_color, bool(display.away_has_ball))
        whole = np.asarray(raised)
        above = len(whole) - len(empty)
        empty, ground = (
            np.concatenate([whole[:above], each]) for each in (empty, ground)
        )

    def write(spread: float) -> np.ndarray:
        layer = bare(down_color(bar, display, art))
        layer.spread = spread
        down.write(layer)
        return _raise(layer.image, above)

    def mark() -> np.ndarray:
        layer = bare(mark_color)
        down.mark(layer, mark_color)
        return _raise(layer.image, above)

    def count() -> np.ndarray:
        layer = bare(play_clock.color or bar.white)
        if bar.away_play_clock is not None:
            write_play_clock(layer)
        return _raise(layer.image, above)

    return Layers(whole, empty, ground, write, mark, count)


def _draw_emblem(
    canvas: _Canvas, side: Side, team: Team, facing: str, art: str, paint: Paint
) -> None:
    """Draw a team's helmet or logo, if there is one."""
    emblem = find_emblem(team.name, pick_art(team, art), facing)
    if paint.is_white and team.name in ALTERNATES:
        emblem = f"{ALTERNATE_LOGOS}{team.name}.png"
    if emblem is None:
        return
    if art == "modern" and emblem.startswith(MODERN_LOGOS):
        canvas.modern_logo(emblem, side)
    else:
        canvas.emblem(emblem, side.helmet, side.helmet_height)


def draw_emblem(
    bar: Bar, display: Display, width: int, art: str, *, is_away: bool
) -> np.ndarray:
    """Return a team's helmet or logo alone, as large as the bar.

    It is empty if the team has none.
    """
    name, nickname = display.home_name, display.home_nickname
    if is_away:
        name, nickname = display.away_name, display.away_nickname
    canvas = _Canvas(bar, _open(f"bars/{bar.plate}.png"), width).bare((0, 0, 0))
    _draw_emblem(
        canvas,
        bar.away if is_away else bar.home,
        find_team(name, nickname),
        "right" if is_away else "left",
        art,
        paint_sides(bar, display, art)[0 if is_away else 1],
    )
    return np.asarray(canvas.image)


def draw_on_side(
    bar: Bar,
    display: Display,
    width: int,
    art: str,
    *,
    is_away: bool,
    text: str,
    words: Words | None = None,
) -> np.ndarray:
    """Return a text alone, as large as the bar, the way that it writes the points.

    Without a place and look of its own it has those of the team's points.
    """
    side = bar.away if is_away else bar.home
    paint = paint_sides(bar, display, art)[0 if is_away else 1]
    words = words or side.score
    words = replace(words, color=words.color or paint.score_ink)
    canvas = _Canvas(bar, _open(f"bars/{bar.plate}.png"), width)
    layer = canvas.bare(words.color or bar.white)
    layer.write(words, (text, "big"))
    return np.asarray(layer.image)


def _raise(layer: Image.Image, above: int) -> np.ndarray:
    """Return a layer of a bar that has this many rows above it."""
    return np.pad(np.asarray(layer), ((above, 0), (0, 0), (0, 0)))


def _has_tab(bar: Bar, display: Display, coming: Play | None) -> bool:
    """Tell whether something stands above the bar."""
    return (
        bar.two_point_tab is not None
        and coming is Play.TWO_POINT
        and display.away_has_ball is not None
    )


def picture_rows(bar: Bar, display: Display, width: int) -> int:
    """Return how many rows of pixels the bar has when drawn this wide, with what is
    above it."""
    rows = bar_rows(bar, width)
    if bar.two_point_tab is None or not _has_tab(bar, *_prepare(bar, display)):
        return rows
    return rows + ceil(bar.two_point_tab.rise * find_scale(bar, width))


def has_box(bar: Bar, display: Display) -> bool:
    """Tell whether the box for the down is there. One that moves is gone at a kick."""
    if bar.away_down is None:
        return True
    display, coming = _prepare(bar, display)
    has_text = coming is Play.TWO_POINT and bool(bar.two_point_text)
    return _is_box_there(bar, display, has_text)


def shows_picture(bar: Bar, display: Display) -> bool:
    """Tell whether a picture of the network's own is in the down's place."""
    return bool(bar.no_down_picture) and (
        down_says(bar, display) == bar.no_down_picture
    )


@lru_cache(maxsize=4)
def draw_banner(bar: Bar, width: int) -> np.ndarray:
    """Return the network's own picture for a kick alone, without the words on it."""
    canvas = _Canvas(bar, _open(f"bars/{bar.plate}.png"), width).bare(WHITE)
    canvas.cover("no_down")
    return np.asarray(canvas.image)


@dataclass(frozen=True)
class Row:
    """A row of words, larger than on the network's picture, on nothing.

    Its middle is the middle of these pictures.
    """

    # Where its middle is on the picture.
    middle: Point
    color: Color
    # How solid each pixel is, from 0 to 1.
    words: np.ndarray
    # Those of the other row, on both sides of them.
    beside: np.ndarray


@lru_cache(maxsize=4)
def draw_rows(bar: Bar, width: int, size: float) -> tuple[Row, ...]:
    """Return the words on the network's picture, this many times their size."""
    high = 3 * max(words.height for _, words in bar.picture_words) * size
    blank = Image.new("RGBA", (_open(f"bars/{bar.plate}.png").width, round(high)))
    rows = []
    for number, (text, words) in enumerate(bar.picture_words):
        x, y = blank.width / 2, blank.height / 2
        large = replace(words, middle=(x, y), height=words.height * size)
        canvas = _Canvas(bar, blank, width).bare(words.color or bar.white)
        beside = canvas.bare(words.color or bar.white)
        canvas.write(large, (text, "big"))
        # The name goes on and on in each row: from the second row's word to the first
        # one of the first row.
        first, last = bar.picture_words[0][0].split()[0], bar.picture_words[-1][0]
        other = last if number == 0 else first
        away = canvas.width(large, (text, "big")) / 2 + ROW_GAP * large.height
        for sign, before in ((-1, 1), (1, 0)):
            place = replace(large, middle=(x + sign * away, y), before=before)
            beside.write(place, (other, "big"))
        solid = (
            np.asarray(each.image.getchannel("A"), np.float32) / 255
            for each in (canvas, beside)
        )
        rows.append(Row(words.middle, words.color or bar.white, *solid))
    return tuple(rows)


def shown_ball(bar: Bar, display: Display) -> bool | None:
    """Tell whether the bar shows that the visitors have the ball; None if nobody."""
    return _prepare(bar, display)[0].away_has_ball


def _with_tab(
    bar: Bar, tab: Tab, canvas: _Canvas, color: Color, over_away: bool
) -> Image.Image:
    """Return the bar with its tab above it.

    The bar itself stays as it is, pixel for pixel: the picture only gets higher.
    """
    above = ceil(tab.rise * canvas.scale)
    size = max(round(tab.width * canvas.scale), 1), above
    if tab.letters is None:
        picture = _own_tab(bar, color, over_away).resize(size, Image.Resampling.LANCZOS)
    else:
        picture = _colored_tab(bar, tab, color, size, canvas.scale)
    left = round((tab.away_left if over_away else tab.home_left) * canvas.scale)
    tall = Image.new("RGBA", (canvas.image.width, canvas.image.height + above))
    tall.paste(canvas.image, (0, above))
    tall.alpha_composite(picture, (min(left, tall.width - size[0]), 0))
    return tall


def _own_tab(bar: Bar, color: Color, over_away: bool) -> Image.Image:
    """Return the network's own tab, with the team's color where the network has it.

    It is the visitors' in the pictures. Over the home team it is turned around, but
    for its words.
    """
    name = f"bars/{bar.plate}_two_point"
    tab = np.asarray(_open(f"{name}.png"))
    team = np.asarray(_open(f"{name}_team.png").convert("L"))[..., None]
    colors = _paint(tab[..., :3].astype(np.float32), team / np.float32(255), color)
    picture = Image.fromarray(np.dstack([colors.astype(np.uint8), tab[..., 3]]))
    if not over_away:
        picture = ImageOps.mirror(picture)
    picture.alpha_composite(_open(f"{name}_words.png"))
    return picture


def _colored_tab(
    bar: Bar, tab: Tab, color: Color, size: tuple[int, int], scale: float
) -> Image.Image:
    """Return a tab in a team's color, round at its upper corners, with its words."""
    assert tab.letters is not None
    width, height = size
    # Larger at first, for smooth corners; its lower ones are far below the picture.
    large = Image.new("L", (width * 4, height * 4))
    ImageDraw.Draw(large).rounded_rectangle(
        (0, 0, width * 4 - 1, height * 8), tab.radius * scale * 4, fill=255
    )
    shape = np.asarray(large.resize(size, Image.Resampling.LANCZOS))
    # The team's color, as dark as the bar has it at one place.
    across, down = (round(value) for value in tab.shade_at)
    shaded = _color_at(bar, (across, down), color)
    colors = np.array(shaded) * np.ones((height, width, 1))
    picture = Image.fromarray(np.dstack([colors, shape]).round().astype(np.uint8))
    letters = tab.letters
    high = letters.height * scale
    font = _font(letters.font or bar.font, round(high, 1))
    x = letters.middle[0] * scale - font.getlength(tab.words) / 2
    y = letters.middle[1] * scale + high / 2
    draw = ImageDraw.Draw(picture)
    draw.text(
        (x, y), tab.words, font=font, fill=letters.color or bar.white, anchor="ls"
    )
    return picture
