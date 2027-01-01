"""NBC's flag.

It is in the circle with the clocks: after a flash the top of the circle is yellow, with
FLAG in place of NBC's mark, and a yellow ring runs around the circle. With a player the
circle gets smaller, and an arch with the penalty opens above the bar. Without one the
penalty stands right on the half of the guilty team, whose edges and logo glow yellow.
"""

from dataclasses import dataclass, field, replace
from functools import lru_cache
from math import ceil, floor

import cv2
import numpy as np

from athc.scorebug.bars import Layers, Side
from athc.scorebug.changes import NBC_WIDE, Table, along, at
from athc.scorebug.penalty.parts import (
    Board,
    Flag,
    Letters,
    Patch,
    Stage,
    fill,
    text_width,
    write,
)
from athc.scorebug.teams import Color

# Places are in pixels of the plate. Tables go by the seconds since something began, or
# by the places that their comment names.

# The middle of the bar, which all but the words is mirrored around.
MIDDLE = NBC_WIDE / 2
YELLOW: Color = (246, 232, 0)
WHITE: Color = (244, 244, 244)
INK: Color = (42, 34, 38)

# --- The circle ---
# The middle of the yellow ring, and how far it is from there across and down. The rim
# around it reaches a little further, and takes its soft edge along.
RING = (481, 70.4, 71.5, 63.7)
RIM = (481, 69.8, 77.5, 71)
# The row that the rim is taken from where it meets the edge of the bar, and its width.
RIM_BELOW, RIM_WIDE = 41, 4.2
# So far out the bar goes on beside the circle.
BESIDE = (79.5, 73)
# A strip with a down ends below the circle, this far from its middle in each row.
STRIP_TOP = 105
STRIP_END: Table = ((105, 60), (119, 40), (132.5, 24))
RING_COLOR: Color = (238, 238, 36)
# How solid the ring is, by how far from its middle line, outward.
RING_SOLID: Table = (
    (-12, 0),
    (-7, 0.05),
    (-3.8, 0.18),
    (-2.3, 0.45),
    (-1.4, 1),
    (0.3, 1),
    (1.3, 0.45),
    (2.4, 0),
)
# The foot of the yellow in the circle, at the line above the clock. Its color goes by
# the rows, and gets darker beside the ring, most of all in the lower corners.
CAP_FOOT = 49.3
CAP_COLORS = (
    (8, (234, 216, 10)),
    (13, (234, 211, 3)),
    (18, (221, 203, 4)),
    (24, (205, 191, 11)),
    (30, (196, 189, 16)),
    (36, (201, 187, 18)),
    (41, (207, 193, 16)),
    (45, (226, 212, 5)),
    (49, (228, 214, 4)),
)
CAP_SIDES: Table = ((-26, 1), (-20, 0.96), (-14, 0.86), (-10, 0.75), (-5, 0.63))
CAP_CORNERS: Table = ((16, 0.1), (22, 0.33), (30, 0.7), (38, 0.95), (45, 1))
FLAG_LETTERS = Letters(17.5, weight=850, width=112, size=60, open=540, gap=0.105)
FLAG_PLACE = (481.5, 42.5)
# Where NBC's mark is, and how light it is at least.
MARK = (452, 12, 510, 47)
MARK_LIGHT = (80, 130)
# The yellow makes it lighter.
MARK_LIT: Color = (228, 228, 180)

# How it comes. First there is a faint yellow light in the circle, then a white flash.
TINT: Color = (190, 210, 0)
TINT_COMES: Table = (
    (0, 0),
    (0.033, 0.025),
    (0.067, 0.05),
    (0.1, 0.085),
    (0.133, 0.125),
    (0.167, 0.12),
    (0.2, 0.06),
    (0.234, 0.06),
    (0.267, 0.14),
    (0.3, 0.25),
    (0.334, 0.145),
    (0.367, 0.17),
    (0.4, 0.145),
    (0.434, 0.12),
    (0.467, 0.1),
    (0.5, 0.09),
    (0.534, 0.07),
    (0.567, 0.055),
    (0.601, 0.04),
    (0.667, 0.025),
    (0.767, 0.01),
    (0.901, 0),
)
FLASH: Table = (
    (0.133, 0),
    (0.167, 0.05),
    (0.2, 0.12),
    (0.234, 0.32),
    (0.267, 0.68),
    (0.3, 0.42),
    (0.334, 0.03),
    (0.367, 0),
)
# The flash is stronger in the foot of the circle than in its top.
FLASH_ROWS: Table = ((44, 0.6), (52, 0.9), (80, 1), (125, 1.2))
CAP_COMES: Table = (
    (0.167, 0),
    (0.2, 0.33),
    (0.234, 0.68),
    (0.267, 0.97),
    (0.3, 0.7),
    (0.334, 0.06),
    (0.367, 0.25),
    (0.4, 0.42),
    (0.434, 0.61),
    (0.467, 0.8),
    (0.5, 1),
)
MARK_GOES: Table = (
    (0.2, 1),
    (0.234, 1),
    (0.267, 0.1),
    (0.3, 0.75),
    (0.334, 1),
    (0.367, 0.9),
    (0.4, 0.45),
    (0.434, 0),
)
FLAG_COMES: Table = ((0.4, 0), (0.434, 0.35), (0.467, 0.95), (0.5, 1))
# When all of this is over.
FLAG_IS_THERE = 27 * 1001 / 30000
# The ring has two parts. The first starts on the right and runs around to the top, and
# its end follows it: these are degrees from the top, clockwise. The second one starts
# at the top and stays.
FIRST_HEAD: Table = (
    (0.234, 75),
    (0.267, 96),
    (0.3, 126),
    (0.334, 173),
    (0.367, 212),
    (0.4, 262),
    (0.434, 310),
    (0.467, 370),
)
FIRST_END: Table = (
    (0.234, 85),
    (0.267, 86),
    (0.3, 112),
    (0.334, 155),
    (0.367, 185),
    (0.4, 215),
    (0.434, 233),
    (0.467, 250),
    (0.5, 268),
    (0.534, 288),
    (0.567, 300),
    (0.601, 313),
    (0.634, 322),
    (0.667, 330),
    (0.734, 360),
)
SECOND_HEAD: Table = (
    (0.434, -10),
    (0.467, 35),
    (0.5, 68),
    (0.534, 125),
    (0.567, 192),
    (0.601, 238),
    (0.634, 272),
    (0.667, 302),
    (0.701, 335),
    (0.734, 370),
)
# The edge of the yellow in the top lights up along with it, this far to either side.
CAP_EDGE = 75
CAP_EDGE_COMES: Table = ((0.267, 0.4), (0.334, 1))
# How soft the ends of the ring are, in degrees.
RING_ENDS = 5

# How it goes. The ring runs off clockwise, and what is left of it gets weaker. So does
# the light of a flag that goes while it still comes.
LIGHT_GOES: Table = ((0, 1), (0.267, 0))
CAP_GOES: Table = (
    (0.1, 1),
    (0.133, 0.8),
    (0.167, 0.6),
    (0.2, 0.4),
    (0.234, 0.2),
    (0.267, 0),
)
FLAG_GOES: Table = ((0.1, 1), (0.133, 0.95), (0.167, 0.8), (0.2, 0.5), (0.234, 0))
MARK_COMES: Table = ((0.167, 0), (0.2, 0.3), (0.234, 0.85), (0.267, 1))
RING_GOES: Table = (
    (0.1, -10),
    (0.133, 20),
    (0.167, 95),
    (0.2, 160),
    (0.234, 215),
    (0.267, 257),
    (0.3, 282),
    (0.334, 302),
    (0.367, 318),
    (0.4, 332),
    (0.434, 341),
    (0.467, 350),
    (0.5, 356),
    (0.534, 370),
)
RING_FADES: Table = (
    (0.167, 1),
    (0.234, 0.92),
    (0.3, 0.85),
    (0.367, 0.7),
    (0.434, 0.55),
    (0.5, 0.4),
    (0.534, 0),
)

# --- The light around it ---
# Streaks of yellow light run outward from the circle. In shares of the ring's size: how
# far out they are strongest, and how far they reach inward and outward from there.
LIGHT: Color = (225, 212, 30)
LIGHT_AT: Table = (
    (0.334, 1.0),
    (0.4, 1.04),
    (0.467, 1.06),
    (0.5, 1.09),
    (0.534, 1.13),
    (0.567, 1.19),
    (0.601, 1.23),
    (0.634, 1.27),
    (0.667, 1.31),
    (0.701, 1.34),
    (0.734, 1.36),
    (0.801, 1.41),
    (0.901, 1.44),
)
LIGHT_SOLID: Table = (
    (0.334, 0),
    (0.367, 0.09),
    (0.4, 0.14),
    (0.434, 0.21),
    (0.467, 0.36),
    (0.5, 0.43),
    (0.534, 0.42),
    (0.567, 0.41),
    (0.601, 0.4),
    (0.634, 0.37),
    (0.667, 0.34),
    (0.701, 0.3),
    (0.734, 0.25),
    (0.767, 0.17),
    (0.801, 0.13),
    (0.834, 0.1),
    (0.868, 0.06),
    (0.901, 0.04),
    (0.934, 0),
)
LIGHT_INWARD, LIGHT_OUTWARD = 0.15, 0.09
# How strong they are in each direction, in degrees from the top.
LIGHT_AROUND: Table = (
    (0, 0.9),
    (20, 0.8),
    (40, 1.3),
    (60, 1.1),
    (122, 1),
    (130, 2.5),
    (141, 2.2),
    (149, 0.7),
    (180, 0.6),
    (203, 0.8),
    (210, 1.9),
    (217, 1.9),
    (225, 1.2),
    (300, 1.1),
    (320, 1.2),
    (328, 1.9),
    (340, 1.8),
    (350, 1),
    (360, 0.9),
)
# There are no rows below the circle, so it fades toward the last one.
BODY = (36, 102)
LAST_ROW = 139
LAST_FADE = 14
RISE = 30
FIRST_FADE = 6

# With the arch three faint rings run out from the circle as well, each this much closer
# than the one before, and a thin line stays around it. How far down they reach.
RIPPLE: Color = (205, 190, 90)
RIPPLE_SOLID = 0.24
RIPPLE_APART = 6
RIPPLES_OUT: Table = (
    (0.133, 69),
    (0.167, 72),
    (0.2, 75),
    (0.234, 78),
    (0.267, 80.5),
    (0.3, 82.5),
    (0.334, 84),
    (0.367, 85.5),
    (0.4, 87),
    (0.467, 89.5),
    (0.534, 92),
    (0.634, 94),
)
RIPPLES_COME: Table = (
    (0.1, 0),
    (0.133, 0.3),
    (0.167, 0.5),
    (0.2, 0.8),
    (0.234, 1),
    (0.4, 1),
    (0.467, 0.8),
    (0.534, 0.5),
    (0.601, 0.25),
    (0.667, 0),
)
RIPPLES_IN: Table = (
    (0.133, 80),
    (0.167, 80),
    (0.2, 79),
    (0.234, 77),
    (0.267, 74),
    (0.3, 71.5),
    (0.334, 72),
)
RIPPLES_GO: Table = (
    (0.1, 0),
    (0.133, 0.7),
    (0.167, 1),
    (0.3, 1),
    (0.334, 0.5),
    (0.367, 0),
)
LINE: Color = (250, 240, 110)
# How far its faint light reaches inward, and how strong that is.
LINE_GLOW = (6, 0.38)
LINE_OUT: Table = ((0.267, 56.5), (0.3, 60), (0.334, 62), (0.367, 64), (0.4, 64.4))
LINE_COMES: Table = ((0.267, 0), (0.297, 0.9), (0.334, 0.9))
LINE_IN: Table = ((0.167, 64.4), (0.2, 63.5), (0.234, 60))
LINE_GOES: Table = ((0.167, 0.9), (0.2, 0.6), (0.234, 0))
# How much wider than high these are.
WIDER = 71.5 / 63.7

# --- The arch ---
# How large the circle is beside it, and on the way there and back.
SMALL = 0.85
GETS_SMALL: Table = (
    (0, 1),
    (0.033, 0.98),
    (0.067, 0.95),
    (0.1, 0.915),
    (0.133, 0.88),
    (0.167, 0.845),
    (0.2, 0.815),
    (0.234, 0.8),
    (0.267, 0.815),
    (0.3, 0.835),
    (0.334, 0.845),
    (0.367, 0.85),
)
GETS_LARGE: Table = (
    (0, 0.85),
    (0.033, 0.847),
    (0.067, 0.833),
    (0.1, 0.82),
    (0.133, 0.807),
    (0.167, 0.8),
    (0.2, 0.815),
    (0.234, 0.865),
    (0.267, 0.91),
    (0.3, 0.945),
    (0.334, 0.985),
    (0.367, 1),
)
# The circle has a faint yellow light in it while it gets smaller.
SMALL_TINT: Table = (
    (0, 0),
    (0.033, 0.03),
    (0.1, 0.06),
    (0.2, 0.1),
    (0.267, 0.1),
    (0.3, 0.03),
    (0.367, 0),
)
# How far an arch reaches to either side: a short one, and one for longer texts. Its
# first row and its foot, and how far its end is further in, by the row. The yellow in
# it ends before its edge, and above its foot.
HALVES = (281.5, 414)
ARCH = (-25.8, 26.5)
ARCH_END: Table = (
    (-25.6, 99),
    (-24.4, 88),
    (-23.2, 79),
    (-20.7, 69),
    (-17.5, 58.5),
    (-12, 45.5),
    (-8.5, 38.3),
    (-4, 31),
    (0, 25),
    (5.5, 17.8),
    (10, 12.6),
    (14.7, 8),
    (20, 4),
    (26.3, 0),
)
ARCH_GAP: Table = ((-9, 0), (-0.3, 1.8), (5.5, 4.2), (14.7, 6), (22.6, 8))
ARCH_FOOT = 22.9
ARCH_SOLID = 0.86
# Its color by how far it is from the end, and the light along its foot: by the row, and
# by the share of the way from the middle to the end.
ARCH_COLORS = (
    (35, (203, 175, 50)),
    (60, (208, 179, 47)),
    (80, (220, 192, 49)),
    (110, (227, 201, 45)),
    (150, (230, 208, 40)),
    (280, (232, 213, 33)),
)
ARCH_ROWS: Table = (
    (-25, 1),
    (-20, 1),
    (-15, 0.94),
    (-10, 0.95),
    (-4, 0.98),
    (3, 1.02),
    (10, 1.02),
    (17, 1),
    (18.5, 0.93),
    (22, 0.93),
)
ARCH_LIGHT: Color = (255, 248, 205)
LIGHT_ROWS: Table = (
    (-25, 0.55),
    (-22.5, 0.2),
    (-20, 0),
    (4, 0),
    (8, 0.08),
    (11, 0.17),
    (13.3, 0.3),
    (14.5, 0.6),
    (15.5, 0.85),
    (16.5, 0.72),
    (17.6, 0.45),
    (18.6, 0.24),
    (20, 0.18),
    (21.5, 0.2),
)
ARCH_TOP_LIGHT = -20
LIGHT_ACROSS: Table = (
    (0, 0.1),
    (0.18, 0.15),
    (0.25, 0.35),
    (0.36, 0.8),
    (0.45, 1),
    (0.7, 1),
    (0.85, 0.8),
    (0.92, 0.3),
    (1, 0),
)
ARCH_EDGE: Color = (240, 232, 236)
# How solid the space is between the yellow and the line around it: on the side, and at
# the foot by the share of the way from the middle to the end.
EDGE_SOLID = 0.85
SIDE_SOLID = 0.12
INNER_SOLID, INNER_FOOT_SOLID = 0.5, 0.75
FOOT_SOLID: Table = ((0.25, 0.9), (0.45, 0.7), (0.8, 0.55), (0.95, 0.42))
# The words in it: how high they are, and how much room there is in each of the two.
NAME_LETTERS = Letters(18.6, 766, 136, slant=-10, size=15, open=445, gap=0.06)
NUMBER_LETTERS = Letters(18.6, 1000, 136, slant=-10, size=15, open=445)
# A name alone is wider.
ALONE_LETTERS = Letters(19.5, 790, 151, slant=-10, size=15, open=445, gap=0.15)
NAME_FOOT = 5.6
ROOMS = (424, 680)
# The line before the player: its rows, half its width, and the space on either side.
BAR = (-14.3, 9.5)
BAR_WIDE = 2
BAR_SPACE = (11.5, 15)
WORD_SPACE = 12

# How the large one opens from the middle, and how the short one closes. How far the
# yellow is, and the white before it, to either side.
HALF_OPENS, HALF_CLOSES = HALVES[1], HALVES[0]
OPENS: Table = (
    (0.267, -10),
    (0.3, 26),
    (0.334, 110),
    (0.367, 202),
    (0.4, 270),
    (0.434, 329),
    (0.467, 368),
    (0.5, 392),
    (0.534, 425),
)
OPENS_WHITE: Table = (
    (0.25, -10),
    (0.267, 20),
    (0.3, 113),
    (0.334, 203),
    (0.367, 270),
    (0.4, 322),
    (0.434, 363),
    (0.467, 390),
    (0.5, 425),
)
WHITE_OPENS: Table = (
    (0.267, 0.96),
    (0.3, 0.97),
    (0.334, 0.6),
    (0.367, 0.42),
    (0.4, 0.33),
    (0.434, 0.28),
    (0.467, 0.2),
    (0.5, 0.1),
    (0.534, 0),
)
WORDS_COME: Table = ((0.3, 0), (0.334, 0.35), (0.367, 0.75), (0.4, 1))
FOOT_OPENS: Table = ((0.25, 0), (0.267, 52), (0.3, 180), (0.334, 325), (0.367, 425))
EDGE_COMES: Table = ((0.334, 0), (0.367, 0.5), (0.4, 1))
# The white goes before the yellow, and then there is nothing in the middle any more.
CLOSES_WHITE: Table = (
    (0.184, -10),
    (0.2, 17),
    (0.234, 97),
    (0.267, 170),
    (0.3, 227),
    (0.334, 290),
)
CLOSES: Table = (
    (0.21, -10),
    (0.234, 24),
    (0.267, 94),
    (0.3, 164),
    (0.334, 234),
    (0.367, 290),
)
WHITE_CLOSES: Table = (
    (0.2, 0.9),
    (0.234, 0.95),
    (0.267, 0.85),
    (0.3, 0.6),
    (0.334, 0.35),
    (0.367, 0),
)
WORDS_GO: Table = ((0.234, 1), (0.267, 0.6), (0.3, 0.3), (0.334, 0))
# The thin line is left: it gets shorter from its ends.
EDGE_CLOSES: Table = (
    (0.334, 290),
    (0.367, 262),
    (0.4, 178),
    (0.434, 100),
    (0.467, -15),
)
FOOT_GOES: Table = ((0.2, 1), (0.3, 0.8), (0.367, 0.4), (0.467, 0))
FOOT_CLOSES: Table = ((0.3, 290), (0.334, 265), (0.367, 245), (0.4, 220), (0.467, 180))
SOFT = 13

# --- The name on the half of the guilty team ---
# Its edge, by the row: how far from the middle of the bar. Further down it goes on
# around the end of the bar.
LOW_END: Table = (
    (7, 335),
    (7.8, 347),
    (9, 356),
    (11, 364.5),
    (14.5, 375),
    (18, 383.5),
    (21, 390),
    (25.5, 397.8),
    (30, 405),
    (35, 412.3),
    (40.5, 420),
    (48, 429.5),
    (52, 433),
)
LOW = (7, 50)
LOW_FOOT = 36
LOW_ROUND = 30
LOW_COLORS = (
    (7, (228, 220, 100)),
    (9, (226, 212, 50)),
    (11, (238, 207, 8)),
    (15, (239, 204, 0)),
    (30, (239, 206, 0)),
    (34, (233, 207, 20)),
)
LOW_LETTERS = Letters(15.8, 766, 136, slant=-10, size=15, open=445, gap=0.07)
LOW_WORDS_FOOT = 28.1
# Where the middle of the words is, from the middle of the bar, and their room.
LOW_PLACE, LOW_ROOM = 205, 250
# It comes and goes in stripes that are shaped like its end, this far from each other.
# They get thinner over this many pixels, and a part of each is only half there.
STRIPES = 58.5
STRIPES_FADE = 330
STRIPES_HALF = 0.45
LOW_WIDE = 335
LOW_COMES: Table = (
    (0, 0),
    (0.067, 110),
    (0.133, 250),
    (0.2, 390),
    (0.267, 520),
    (0.334, 620),
    (0.367, 670),
)
LOW_GOES: Table = (
    (0.067, 720),
    (0.133, 690),
    (0.167, 630),
    (0.2, 560),
    (0.234, 430),
    (0.267, 365),
    (0.3, 300),
    (0.334, 240),
    (0.367, 160),
    (0.4, 75),
    (0.434, 25),
    (0.467, -10),
)
# The white line along its edge is left for a moment, from here on.
LOW_LINE_COMES: Table = ((0.2, 0), (0.234, 1))
LOW_LINE: Table = (
    (0.2, 0),
    (0.234, 60),
    (0.267, 80),
    (0.3, 114),
    (0.334, 164),
    (0.367, 224),
    (0.4, 290),
    (0.434, 360),
    (0.467, 445),
)

# --- The guilty team ---
# How yellow its half is: by how far above its foot, where that is, how far below its
# upper edge, and how far from the edge of its end. Over the timeouts the foot is
# higher, and the light lower.
GLOW_FOOT: Table = (
    (-1, 0.1),
    (0, 0.75),
    (1, 0.82),
    (3, 0.8),
    (5, 0.64),
    (7, 0.51),
    (9, 0.43),
    (11, 0.36),
    (13, 0.31),
    (15, 0.26),
    (19, 0.19),
    (23, 0.14),
    (27, 0.11),
    (35, 0.07),
    (45, 0.05),
)
FOOT_AT: Table = ((172, 95), (186, 104))
FOOT_SQUEEZE: Table = ((172, 1.7), (186, 1))
GLOW_TOP: Table = (
    (31, 0.3),
    (33, 0.42),
    (35, 0.44),
    (37, 0.41),
    (39, 0.32),
    (41, 0.23),
    (43, 0.17),
    (45, 0.13),
    (49, 0.08),
    (53, 0),
)
GLOW_END: Table = ((0, 0.72), (3, 0.72), (6, 0.42), (9, 0.2), (14, 0))
BAR_END: Table = (
    (31, 380),
    (34, 395.5),
    (37, 407),
    (40, 415),
    (43, 422),
    (46, 427),
    (52, 435.5),
    (58, 442.5),
    (64, 448.5),
    (73, 455.5),
    (82, 461.5),
    (91, 466.5),
    (100, 470.5),
    (104, 472),
)
# Around the logo: how wide it is, and how soft.
LOGO_WIDE, LOGO_SOFT = 5.5, 2
# What is this different from the empty bar is the logo.
LOGO_LEAST = 50
LOGO_GAP = 7
# The rows of a half, and those of a logo in it from there on.
HALF_ROWS = (28, 110)
LOGO_ROWS = (9, 73)
# It runs from the circle to the end of the bar: this far from that end. It starts as
# the arch opens, and with a name on the half itself at once.
GLOW_COMES: Table = (
    (0, 440),
    (0.033, 352),
    (0.067, 274),
    (0.1, 208),
    (0.133, 166),
    (0.167, 120),
    (0.2, 86),
    (0.234, 60),
    (0.267, 38),
    (0.3, 24),
    (0.334, 8),
    (0.367, -25),
)
GLOW_AFTER = 0.267
GLOW_GOES: Table = (
    (0.15, 440),
    (0.167, 425),
    (0.2, 410),
    (0.234, 355),
    (0.267, 315),
    (0.3, 290),
    (0.334, 250),
    (0.367, 208),
    (0.4, 160),
    (0.434, 115),
    (0.467, 80),
    (0.5, 50),
    (0.534, 28),
    (0.567, -25),
)
GLOW_ENDS = 36

# How long the penalty takes to go over to another place once more is known, and what
# counts as the same moment.
GOES_OVER = 0.2
SAME = 0.01
# For a view that does not open any more.
LONG_AGO = 60.0


def paint(picture: np.ndarray, stage: Stage) -> np.ndarray:
    """Return the bar with the flag on it."""
    board = Board(picture, stage)
    views = _find_views(stage)
    _paint_circle(board, stage, views)
    _light_team(board, stage, views)
    size = _find_size(stage, views)
    if size < 1:
        _shrink_circle(board, size)
    if views:
        _lay_behind(board, _join([_draw_penalty(board, stage, view) for view in views]))
    for view in views:
        if not view.is_low:
            _lay_rings(board, stage, view)
    _lay_light(board, stage)
    return board.done()


# --- What is known of the penalty ---


@dataclass(frozen=True)
class View:
    """The penalty the way it is shown with what is known of it at some moment."""

    # Its name, and then the number and the name of the player, if he is known.
    words: tuple[str, ...]
    against_away: bool | None
    # For how many seconds it has been there.
    seconds: float
    # How solid it is while one goes over to another.
    share: float = 1

    @property
    def is_low(self) -> bool:
        """Whether it is on the half of the guilty team, and not in an arch."""
        return len(self.words) == 1 and self.against_away is not None


def _find_views(stage: Stage) -> list[View]:
    """Return the penalty as it is seen now: two while one goes over to another."""
    penalty, times = stage.penalty, stage.times
    if times.name is None or not penalty.name:
        return []
    name = (penalty.name.upper(),)
    last = (penalty.last_name or penalty.first_name).upper()
    number = "" if penalty.number is None else str(penalty.number)
    # What came after the name, and how long ago.
    player, team = (
        since if since is not None and since < times.name - SAME else None
        for since in (times.player, times.team)
    )
    news = min((since for since in (player, team) if since is not None), default=None)

    def view(has_player: bool, has_team: bool, seconds: float, share: float) -> View:
        words = (*name, number, last) if has_player else name
        return View(words, penalty.against_away if has_team else None, seconds, share)

    has_player = times.player is not None and bool(last)
    has_team = times.team is not None
    if news is None:
        return [view(has_player, has_team, times.name, 1)]
    # It is there as it will stay, and only fades in.
    share = min(news / GOES_OVER, 1)
    now = view(has_player, has_team, LONG_AGO, share)
    if share == 1:
        return [now]
    had_player, had_team = has_player and player != news, has_team and team != news
    before = view(had_player, had_team, times.name, 1 - share)
    if (before.words, before.is_low) == (now.words, now.is_low):
        return [replace(before, share=1)]
    return [before, now]


def _find_size(stage: Stage, views: list[View]) -> float:
    """Return how large the circle is."""
    size = 1.0
    for view in views:
        if not view.is_low:
            size -= (1 - at(GETS_SMALL, view.seconds)) * view.share
    if stage.times.leaves is not None:
        back = (at(GETS_LARGE, stage.times.leaves) - SMALL) / (1 - SMALL)
        size += (1 - size) * back
    return size


# --- Places ---


@dataclass(frozen=True)
class Spot:
    """A rectangle of pixels of a picture, and where they are on the plate."""

    scale: float
    # The first row of the bar itself.
    above: int
    top: int
    foot: int
    left: int
    right: int

    @property
    def place(self) -> tuple[slice, slice]:
        """Its rows and columns."""
        return slice(self.top, self.foot), slice(self.left, self.right)

    @property
    def is_empty(self) -> bool:
        """Whether it has no pixel at all, as on the smallest bars."""
        return self.top >= self.foot or self.left >= self.right

    @property
    def down(self) -> np.ndarray:
        """How far down on the plate each row is."""
        rows = np.arange(self.top, self.foot, dtype=np.float32) - self.above
        return ((rows + 0.5) / self.scale)[:, None]

    @property
    def across(self) -> np.ndarray:
        """How far right of the middle of the bar each column is."""
        columns = np.arange(self.left, self.right, dtype=np.float32)
        return ((columns + 0.5) / self.scale - MIDDLE)[None, :]

    def inside(self, inward: np.ndarray) -> np.ndarray:
        """Return how much of each pixel is inside of an edge this far away."""
        return np.clip(inward * self.scale + 0.5, 0, 1)

    def find_ellipse(self, ellipse: tuple[float, ...]) -> tuple[np.ndarray, np.ndarray]:
        """Return how far each pixel is out from an ellipse, and in shares of its size.

        It is given by its middle, and how far it reaches across and down.
        """
        x, y, wide, high = ellipse
        right, below = self.across + MIDDLE - x, self.down - y
        share = np.maximum(np.hypot(right / wide, below / high), 0.01)
        return np.hypot(right, below) * (1 - 1 / share), share

    def find_directions(self) -> np.ndarray:
        """Return where around the circle each pixel is, in degrees from its top."""
        right = self.across + MIDDLE - RING[0]
        return np.degrees(np.arctan2(right, RING[1] - self.down)) % 360


def _find_spot(
    board: Board, left: float, top: float, right: float, foot: float
) -> Spot:
    """Return the pixels of the board between these places on the plate."""
    rows, columns = board.part(left, top, right, foot)
    return Spot(
        board.scale, board.above, rows.start, rows.stop, columns.start, columns.stop
    )


def _blend(colors: tuple, places: np.ndarray) -> np.ndarray:
    """Return the color at each of these places, from a table of places and colors."""
    starts, values = zip(*colors, strict=True)
    parts = [np.interp(places, starts, part) for part in zip(*values, strict=True)]
    return np.stack(parts, -1).astype(np.float32)


def _slope(table: Table, down: np.ndarray) -> np.ndarray:
    """Return how much longer a way along a row is than straight across an edge."""
    return np.hypot(1, along(table, down + 0.5) - along(table, down - 0.5))


def _dye(here: np.ndarray, color: np.ndarray | Color, share: np.ndarray) -> None:
    """Bring a part of a picture this much closer to a color."""
    colors = here[..., :3]
    colors += (np.asarray(color, np.float32) - colors) * share[..., None]


# --- Layers ---


@dataclass(frozen=True)
class Layer:
    """A part of a picture, whose colors are as strong as they are solid, up to 1."""

    spot: Spot
    pixels: np.ndarray
    # How much of it is there.
    share: float = 1


def _color(color: np.ndarray | Color, solid: np.ndarray) -> np.ndarray:
    """Return pixels of this color for a layer, as solid as each of them is."""
    solid = solid.astype(np.float32)[..., None]
    return np.concatenate([np.asarray(color, np.float32) * solid, solid], 2)


def _put_on(below: np.ndarray, pixels: np.ndarray, share: np.ndarray | float) -> None:
    """Lay pixels on others, as far as this share of each column tells."""
    if isinstance(share, np.ndarray):
        there = np.flatnonzero(share)
        if not len(there):
            return
        columns = slice(there[0], there[-1] + 1)
        below, pixels = below[:, columns], pixels[:, columns]
        share = share[None, columns, None]
    laid = pixels * share
    below *= 1 - laid[..., 3:]
    below += laid


def _put_patch(pixels: np.ndarray, spot: Spot, patch: Patch) -> None:
    """Lay a patch on the pixels of a spot of the bar."""
    top, left = patch.top - spot.top, patch.left - spot.left
    above, before = max(-top, 0), max(-left, 0)
    below = pixels[max(top, 0) :, max(left, 0) :]
    solid = patch.pixels[above:, before:][: below.shape[0], : below.shape[1]].copy()
    solid[..., 3] /= 255
    solid[..., :3] *= solid[..., 3:]
    _put_on(below[: solid.shape[0], : solid.shape[1]], solid, 1)


def _join(layers: list[Layer]) -> Layer:
    """Return one layer for two of which one goes over to the other."""
    if len(layers) == 1:
        return layers[0]
    spots = [layer.spot for layer in layers]
    spot = replace(
        spots[0],
        top=min(spot.top for spot in spots),
        foot=max(spot.foot for spot in spots),
        left=min(spot.left for spot in spots),
        right=max(spot.right for spot in spots),
    )
    pixels = np.zeros((spot.foot - spot.top, spot.right - spot.left, 4), np.float32)
    for layer in layers:
        each = layer.spot
        rows = slice(each.top - spot.top, each.foot - spot.top)
        columns = slice(each.left - spot.left, each.right - spot.left)
        pixels[rows, columns] += layer.pixels * layer.share
    return Layer(spot, pixels)


def _lay_behind(board: Board, layer: Layer) -> None:
    """Lay a layer behind the bar, which shows where the bar is not solid."""
    if not layer.pixels.any():
        return
    spot = layer.spot
    # A patch counts its rows from the first one of the bar.
    top, left = spot.top + board.above - spot.above, spot.left
    above, before = max(-top, 0), max(-left, 0)
    here = board.picture[max(top, 0) :, max(left, 0) :]
    back = layer.pixels[above:, before:][: here.shape[0], : here.shape[1]]
    here = here[: back.shape[0], : back.shape[1]]
    colors, solid = here[..., :3], here[..., 3:] / 255
    # Much of this is as large as the bar, so it goes without copies.
    laid = back * ((1 - solid) * layer.share)
    colors *= solid
    colors += laid[..., :3]
    solid += laid[..., 3:]
    colors /= np.maximum(solid, 1e-3)
    here[..., 3:] = solid * 255


# --- The circle ---


@dataclass(frozen=True)
class Circle:
    """What of each pixel of the circle each of its parts has."""

    inside: np.ndarray
    flash: np.ndarray
    cap: np.ndarray
    cap_color: np.ndarray
    ring: np.ndarray
    directions: np.ndarray


@lru_cache(maxsize=8)
def _map_circle(spot: Spot) -> Circle:
    """Return where the parts of the circle are."""
    out, _ = spot.find_ellipse(RING)
    down = spot.down
    inside = spot.inside(-out)
    sides = 1 - (1 - along(CAP_SIDES, out)) * along(CAP_CORNERS, down)
    return Circle(
        inside,
        inside * along(FLASH_ROWS, down),
        inside * spot.inside(CAP_FOOT - down),
        _blend(CAP_COLORS, down) * sides[..., None],
        along(RING_SOLID, out),
        spot.find_directions(),
    )


def _paint_circle(board: Board, stage: Stage, views: list[View]) -> None:
    """Paint what is in the circle, as large as the circle is without an arch."""
    flag, leaves = stage.times.flag, stage.times.leaves
    gone = 0 if leaves is None else leaves
    x, y, wide, high = RIM
    spot = _find_spot(board, x - wide, y - high, x + wide, y + high)
    if spot.is_empty:
        return
    circle = _map_circle(spot)
    here = board.picture[spot.place]
    tint = at(TINT_COMES, flag)
    if views and not views[0].is_low:
        tint += at(SMALL_TINT, views[0].seconds)
    tint *= at(LIGHT_GOES, gone)
    if tint:
        # It is behind the clocks, which are light.
        dark = 1 - here[..., :3].min(2) / 255
        _dye(here, TINT, circle.inside * dark * tint)
    if gone == 0 and flag >= FLAG_IS_THERE:
        pixels = _draw_flag(spot)
        here[..., :3] *= 1 - pixels[..., 3:]
        here[..., :3] += pixels[..., :3]
        here[..., 3] = np.maximum(here[..., 3], circle.ring * 255)
        return
    cap = at(CAP_COMES, flag) * at(CAP_GOES, gone)
    mark_there = at(MARK_GOES, flag)
    mark_there += (1 - mark_there) * at(MARK_COMES, gone)
    if cap or mark_there < 1:
        mark = _take_mark(board)
        _dye(here, circle.cap_color, circle.cap * cap)
        if mark is not None:
            _dye(mark.pixels, MARK_LIT, np.full(mark.pixels.shape[:2], cap * 0.6))
            board.lay(mark, opacity=mark_there)
    word = write(board.scale, "FLAG", FLAG_LETTERS, FLAG_PLACE, INK)
    board.lay(word, opacity=at(FLAG_COMES, flag) * at(FLAG_GOES, gone))
    flash = at(FLASH, flag) * at(LIGHT_GOES, gone)
    if flash:
        _dye(here, WHITE, np.minimum(circle.flash * flash, 0.97))
    ring = circle.ring * _find_arcs(circle.directions, flag, gone, cap)
    _dye(here, RING_COLOR, ring)
    # The rim around it is see-through, but the ring is not.
    here[..., 3] = np.maximum(here[..., 3], ring * 255)


@lru_cache(maxsize=8)
def _draw_flag(spot: Spot) -> np.ndarray:
    """Return what the flag is in the circle at rest."""
    circle = _map_circle(spot)
    pixels = _color(circle.cap_color, circle.cap)
    top, foot = spot.top - spot.above, spot.foot - spot.above
    word = write(spot.scale, "FLAG", FLAG_LETTERS, FLAG_PLACE, INK)
    _put_patch(pixels, replace(spot, above=0, top=top, foot=foot), word)
    _put_on(pixels, _color(RING_COLOR, circle.ring), 1)
    return pixels


def _take_mark(board: Board) -> Patch | None:
    """Take NBC's mark off the circle, and return it."""
    spot = _find_spot(board, *MARK)
    if spot.is_empty:
        return None
    here = board.picture[spot.place]
    dark, light = MARK_LIGHT
    mark = here.copy()
    mark[..., 3] = 255 * np.clip((mark[..., :3].min(2) - dark) / (light - dark), 0, 1)
    share = np.linspace(0, 1, here.shape[1], dtype=np.float32)[None, :, None]
    # The circle goes on behind it from one side of it to the other.
    here[..., :3] = mark[:, :1, :3] * (1 - share) + mark[:, -1:, :3] * share
    return Patch(mark, spot.left, spot.top - spot.above)


def _find_arcs(
    directions: np.ndarray, flag: float, gone: float, cap: float
) -> np.ndarray | float:
    """Return how much of the ring is there in each direction."""

    def arc(start: float, end: float) -> np.ndarray:
        """Return the part between two directions, which has soft ends."""
        inward = np.minimum(directions - start, end - directions)
        return np.clip(inward / RING_ENDS + 0.5, 0, 1)

    there: np.ndarray | float = 1
    if flag < SECOND_HEAD[-1][0]:
        end = at(FIRST_END, flag)
        edge = arc(-360, CAP_EDGE) + arc(max(360 - CAP_EDGE, end), 720)
        edge *= cap * at(CAP_EDGE_COMES, flag)
        there = np.maximum(edge, arc(end, at(FIRST_HEAD, flag)))
        there = np.maximum(there, arc(-360, at(SECOND_HEAD, flag)))
    if gone > RING_GOES[0][0]:
        there = there * arc(at(RING_GOES, gone), 720) * at(RING_FADES, gone)
    return there


def _shrink_circle(board: Board, size: float) -> None:
    """Make the circle smaller, and let the bar go on beside it."""
    x, y, wide, high = RIM
    spot = _find_spot(board, x - wide - 2, y - high - 1, x + wide + 2, y + high + 1)
    if spot.is_empty:
        return
    cut = _map_edge(spot)
    pixels = board.picture[cut.own]
    pixels[..., 3] *= cut.edge
    board.picture[spot.place] = board.picture[cut.beside]
    board.picture[spot.place][..., 3] *= cut.there
    # A patch gets smaller around its own middle, which is not quite that of the circle.
    middle = (spot.left + spot.right) / 2, (spot.top + spot.foot) / 2 - spot.above
    right, down = (
        (place - own / spot.scale) * (1 - size)
        for place, own in zip(RING[:2], middle, strict=True)
    )
    circle = Patch(pixels, spot.left, spot.top - spot.above)
    board.lay(circle, right=right, down=down, size=size)


@dataclass(frozen=True)
class Cut:
    """How the circle is cut out of the bar."""

    # How much of each pixel is the circle.
    edge: np.ndarray
    # The row and column that each pixel of it has, and of the bar behind it.
    own: tuple[np.ndarray, np.ndarray]
    beside: tuple[np.ndarray, np.ndarray]
    # Where there is a bar behind it at all.
    there: np.ndarray


@lru_cache(maxsize=8)
def _map_edge(spot: Spot) -> Cut:
    """Return how the circle is cut out.

    Each row of the bar goes on up to its middle the way it is right beside the circle,
    but for a strip with a down.
    """
    out, _ = spot.find_ellipse(RIM)
    wide, high = BESIDE
    reach = wide * np.sqrt(1 - np.clip((spot.down - RIM[1]) / high, -1, 1) ** 2)
    rows = np.arange(spot.top, spot.foot)[:, None]
    columns = np.arange(spot.left, spot.right)[None, :]
    before = np.floor((RIM[0] - reach) * spot.scale).clip(spot.left)
    after = np.ceil((RIM[0] + reach) * spot.scale).clip(None, spot.right - 1)
    beside = np.where(columns < RIM[0] * spot.scale, before, after)
    is_circle = (columns > before) & (columns < after)
    far, down = np.abs(spot.across), spot.down
    is_free = is_circle & (down > STRIP_TOP) & (far < along(STRIP_END, down))
    rows = np.broadcast_to(rows, out.shape)
    # Where the upper edge of the bar meets the rim there is a light spot, which would
    # get smaller along with it. The rim is taken from a little further down there.
    below = (RIM_BELOW - RIM[1]) / (RIM[3] + out)
    across = (RIM[2] + out) * np.sqrt(np.maximum(1 - below**2, 0))
    across = RIM[0] + np.where(spot.across < 0, -across, across)
    is_spot = (down > 32) & (down < RIM_BELOW) & (out > -RIM_WIDE) & (out < 2)
    own = (
        np.where(is_spot, RIM_BELOW * spot.scale + spot.above, rows),
        np.where(is_spot, across * spot.scale, columns),
    )
    most = spot.foot - 1, spot.right - 1
    return Cut(
        spot.inside(-out),
        (own[0].astype(int).clip(0, most[0]), own[1].astype(int).clip(0, most[1])),
        (rows, np.where(is_circle, beside, columns).astype(int)),
        ~is_free,
    )


# --- The light around the circle ---


def _fade_ends(spot: Spot) -> np.ndarray:
    """Return how much of what runs out of the picture is left in each row."""
    down = spot.down
    foot = np.clip((LAST_ROW - down) / LAST_FADE, 0, 1)
    return foot * np.clip((down + RISE) / FIRST_FADE, 0, 1)


@lru_cache(maxsize=8)
def _map_light(spot: Spot) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return where each pixel is around the circle: how far out, and in what direction.

    Also returns how much light there can be.
    """
    _, share = spot.find_ellipse(RING)
    directions = spot.find_directions()
    light = along(LIGHT_AROUND, directions) * _fade_ends(spot) * (share > 0.97)
    return share, directions.astype(np.float32), light


@lru_cache(maxsize=1)
def _draw_streaks() -> np.ndarray:
    """Return thin streaks around the circle: a row for each hundredth of its size."""
    grain = np.random.default_rng(1).random((64, 360), np.float32)
    grain = np.hstack([grain, grain, grain])
    grain = cv2.GaussianBlur(grain, (0, 0), sigmaX=4, sigmaY=2)[:, 360:720]
    grain = (grain - grain.mean()) / grain.std()
    return np.clip(1 + 0.45 * grain, 0.1, 2.2)


def _lay_light(board: Board, stage: Stage) -> None:
    """Lay the light that runs outward from the circle as the flag comes."""
    solid = at(LIGHT_SOLID, stage.times.flag)
    solid *= at(LIGHT_GOES, stage.times.leaves or 0)
    x, y, wide, high = RING
    spot = _find_spot(board, x - wide * 1.7, -RISE, x + wide * 1.7, y + high * 1.7)
    if solid <= 0 or spot.is_empty:
        return
    share, directions, light = _map_light(spot)
    off = (share - at(LIGHT_AT, stage.times.flag)).astype(np.float32)
    reach = np.where(off < 0, LIGHT_INWARD, LIGHT_OUTWARD)
    grain = cv2.remap(
        _draw_streaks(),
        directions,
        32 + off * 100,
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )
    there = np.exp(-((off / reach) ** 2)) * light * grain
    _lay_behind(board, Layer(spot, _color(LIGHT, np.minimum(there * solid, 0.8))))


def _lay_rings(board: Board, stage: Stage, view: View) -> None:
    """Lay the line around a smaller circle, and the rings that run out from it."""
    leaves, seconds = stage.times.leaves, view.seconds
    if leaves is None:
        line, line_solid = at(LINE_OUT, seconds), at(LINE_COMES, seconds)
        far, solid = at(RIPPLES_OUT, seconds), at(RIPPLES_COME, seconds)
    else:
        line, line_solid = at(LINE_IN, leaves), at(LINE_GOES, leaves)
        far, solid = at(RIPPLES_IN, leaves), at(RIPPLES_GO, leaves)
    if line_solid <= 0 and solid <= 0:
        return
    x, wide = RING[0], 100 * WIDER
    # The bar hides what is between its upper edge and its foot.
    for top, foot in ((-RISE, BODY[0]), (BODY[1], LAST_ROW + 1)):
        spot = _find_spot(board, x - wide, top, x + wide, foot)
        if spot.is_empty:
            continue
        size = spot.foot - spot.top, spot.right - spot.left
        pixels = np.zeros((*size, 4), np.float32)
        if solid > 0:
            pixels += _draw_ripples(spot, far) * solid
        if line_solid > 0:
            _put_on(pixels, _draw_line(spot, line), line_solid)
        _lay_behind(board, Layer(spot, pixels, view.share))


@lru_cache(maxsize=8)
def _map_rings(spot: Spot) -> tuple[np.ndarray, np.ndarray]:
    """Return how far down a ring through each pixel reaches, and how much is seen."""
    _, share = spot.find_ellipse((*RING[:2], WIDER, 1))
    return share, _fade_ends(spot)


@lru_cache(maxsize=4)
def _draw_line(spot: Spot, far: float) -> np.ndarray:
    """Draw the line around the circle, which has a faint light inside."""
    share, _ = _map_rings(spot)
    off = share - far
    # Less than a pixel is fainter instead.
    thin = max(1 / spot.scale, 1)
    edge = np.clip(1.1 - np.abs(off) / thin, 0, 1) / thin
    glow = np.clip(1 + off / LINE_GLOW[0], 0, 1) * (off < 0) * LINE_GLOW[1]
    return _color(LINE, np.maximum(edge, glow))


def _draw_ripples(spot: Spot, far: float) -> np.ndarray:
    """Draw the three rings that run out from the circle, the first one this far."""
    share, seen = _map_rings(spot)
    rings = np.zeros_like(share)
    for ring in range(3):
        off = np.abs(share - far + ring * RIPPLE_APART)
        rings = np.maximum(rings, np.clip(1.5 - off / 1.6, 0, 1))
    return _color(RIPPLE, rings * seen * RIPPLE_SOLID)


# --- The name of the penalty ---


def _draw_penalty(board: Board, stage: Stage, view: View) -> Layer:
    """Draw the penalty, as far as it is there."""
    draw = _draw_low if view.is_low else _draw_arch
    return draw(board.scale, view, stage.times.leaves)


def _find_patch_spot(
    scale: float, left: float, right: float, rows: tuple[float, float]
) -> Spot:
    """Return the pixels between these places from the middle, in these rows."""
    top, foot = rows
    return Spot(
        scale,
        0,
        floor(top * scale),
        ceil(foot * scale),
        floor((MIDDLE + left) * scale),
        ceil((MIDDLE + right) * scale),
    )


@dataclass(frozen=True)
class Words:
    """Where the words in an arch go."""

    # How far that arch reaches to either side.
    half: float
    # Each with its letters, and where it starts.
    parts: tuple[tuple[str, Letters, float], ...]
    foot: float
    # The line between them, if there is one.
    bar: float | None


@lru_cache(maxsize=32)
def _set_words(words: tuple[str, ...]) -> Words:
    """Return where the words go: in the short arch if they fit there.

    They get smaller if they do not fit in the long one either.
    """
    name, *player = words
    kind = NAME_LETTERS if player else ALONE_LETTERS
    parts = [(name, kind, 0.0)]
    wide = text_width(name, kind)
    bar = None
    if player:
        number, last = player
        bar = wide + BAR_SPACE[0]
        wide = bar + BAR_SPACE[1]
        if number:
            parts.append((number, NUMBER_LETTERS, wide))
            wide += text_width(number, NUMBER_LETTERS) + WORD_SPACE
        parts.append((last, NAME_LETTERS, wide))
        wide += text_width(last, NAME_LETTERS)
    is_long = wide > ROOMS[0]
    size = min(ROOMS[is_long] / wide, 1)
    start = MIDDLE - wide * size / 2
    return Words(
        HALVES[is_long],
        tuple(
            (text, replace(letters, height=letters.height * size), start + left * size)
            for text, letters, left in parts
        ),
        NAME_FOOT - kind.height * (1 - size) / 2,
        None if bar is None else start + bar * size,
    )


@dataclass(frozen=True)
class Arch:
    """The parts of an arch, as the pixels of one spot."""

    spot: Spot
    body: np.ndarray
    white: np.ndarray
    edge: np.ndarray
    foot: np.ndarray


@lru_cache(maxsize=8)
def _make_arch(scale: float, half: float) -> Arch:
    """Draw the parts of the arch that reaches this far to either side."""
    top, foot = ARCH
    spot = _find_patch_spot(scale, -half, half, ARCH)
    down, far = spot.down, np.abs(spot.across)
    end, slope = half - along(ARCH_END, down), _slope(ARCH_END, down)
    upright = np.minimum(down - top, foot - down)
    inward = np.minimum((end - far) / slope, upright)
    inner = (end - along(ARCH_GAP, down) - far) / slope
    inner = np.minimum(inner, np.minimum(down - top, ARCH_FOOT - down))
    color = _blend(ARCH_COLORS, half - far) * along(ARCH_ROWS, down)[..., None]
    # Along the upper edge the light is everywhere.
    light = np.maximum(along(LIGHT_ACROSS, far / half), down < ARCH_TOP_LIGHT)
    light = (light * along(LIGHT_ROWS, down))[..., None]
    color += (np.array(ARCH_LIGHT, np.float32) - color) * light
    shape, filled = spot.inside(inward), spot.inside(inner)
    # Less than a pixel is fainter instead.
    thin = max(1 / scale, 1.3)
    faint = 1.3 / thin
    outer_line = np.clip(1.5 - inward / thin, 0, 1) * faint * EDGE_SOLID
    is_low = down > ARCH_FOOT - 1
    inner_line = np.clip(1.4 - np.abs(inner) / thin, 0, 1) * faint * (down > -6)
    inner_line *= np.where(is_low, INNER_FOOT_SOLID, INNER_SOLID)
    between = np.where(is_low, along(FOOT_SOLID, far / half), SIDE_SOLID)
    line = np.maximum(np.maximum(outer_line, inner_line), (1 - filled) * between)
    line *= shape
    is_foot = down > ARCH_FOOT - 5
    return Arch(
        spot,
        _color(color, filled * ARCH_SOLID),
        _color(WHITE, shape),
        _color(ARCH_EDGE, line * ~is_foot),
        _color(ARCH_EDGE, line * is_foot),
    )


@lru_cache(maxsize=16)
def _write_words(scale: float, words: tuple[str, ...]) -> np.ndarray:
    """Return the words in their arch, as the pixels of its spot."""
    places = _set_words(words)
    spot = _make_arch(scale, places.half).spot
    pixels = np.zeros((spot.foot - spot.top, spot.right - spot.left, 4), np.float32)
    for text, letters, start in places.parts:
        place = start, places.foot
        _put_patch(pixels, spot, write(scale, text, letters, place, INK, 0))
    if places.bar is not None:
        left, right = (places.bar + side * BAR_WIDE / 2 for side in (-1, 1))
        corners = (left, BAR[0]), (right, BAR[1])
        _put_patch(pixels, spot, fill(scale, corners, INK))
    return pixels


@lru_cache(maxsize=8)
def _make_whole_arch(scale: float, words: tuple[str, ...]) -> np.ndarray:
    """Return an arch at rest."""
    arch = _make_arch(scale, _set_words(words).half)
    pixels = arch.body.copy()
    for part in (arch.edge, arch.foot, _write_words(scale, words)):
        _put_on(pixels, part, 1)
    return pixels


def _draw_arch(scale: float, view: View, leaves: float | None) -> Layer:
    """Draw the arch with its words: it opens from the middle behind a white flash."""
    seconds = view.seconds
    half = _set_words(view.words).half
    arch = _make_arch(scale, half)
    if leaves is None and seconds >= OPENS[-1][0]:
        whole = _make_whole_arch(scale, view.words)
        return Layer(arch.spot, whole, view.share)
    far = np.abs(arch.spot.across[0])

    def within(table: Table, when: float, wide: float) -> np.ndarray:
        """Return the columns up to where a table has it, for an arch this wide."""
        reach = at(table, when) * half / wide
        return np.clip((reach - far) / SOFT + 0.5, 0, 1)

    yellow = within(OPENS, seconds, HALF_OPENS)
    ahead = within(OPENS_WHITE, seconds, HALF_OPENS)
    white = (ahead - yellow) * at(WHITE_OPENS, seconds)
    texts = ahead * at(WORDS_COME, seconds)
    edge = np.full_like(far, at(EDGE_COMES, seconds))
    foot = within(FOOT_OPENS, seconds, HALF_OPENS)
    if leaves is not None:
        ahead = within(CLOSES_WHITE, leaves, HALF_CLOSES)
        nothing = within(CLOSES, leaves, HALF_CLOSES)
        white = white * (1 - nothing) + (ahead - nothing) * at(WHITE_CLOSES, leaves)
        yellow = yellow * (1 - ahead)
        texts = texts * (1 - nothing) * at(WORDS_GO, leaves)
        edge = edge * within(EDGE_CLOSES, leaves, HALF_CLOSES)
        foot = foot * within(FOOT_CLOSES, leaves, HALF_CLOSES) * at(FOOT_GOES, leaves)
    pixels = np.zeros_like(arch.body)
    for part, there in (
        (arch.body, yellow),
        (arch.white, white),
        (arch.edge, edge),
        (arch.foot, foot),
        (_write_words(scale, view.words), texts),
    ):
        _put_on(pixels, part, there)
    return Layer(arch.spot, pixels, view.share)


@dataclass(frozen=True)
class Low:
    """The parts of the yellow on a half, as the pixels of one spot."""

    spot: Spot
    # With the words on it.
    body: np.ndarray
    line: np.ndarray
    # How far each pixel is from its end, along the row.
    inward: np.ndarray


@lru_cache(maxsize=8)
def _make_low(scale: float, name: str, against_away: bool) -> Low:
    """Draw the penalty on the half of a team."""
    most = LOW_END[-1][1]
    left, right = (-most, 0) if against_away else (0, most)
    spot = _find_patch_spot(scale, left, right, LOW)
    down = spot.down
    inward = along(LOW_END, down) - np.abs(spot.across)
    edge = np.minimum(inward / _slope(LOW_END, down), down - LOW[0])
    # Below the edge of the bar there is only what goes on around its end.
    solid = spot.inside(edge) * ((down < LOW_FOOT) | (inward < LOW_ROUND))
    body = _color(_blend(LOW_COLORS, down), solid)
    side = -1 if against_away else 1
    place = MIDDLE + side * LOW_PLACE, LOW_WORDS_FOOT
    word = write(scale, name, LOW_LETTERS, place, INK, room=LOW_ROOM)
    _put_patch(body, spot, word)
    thin = max(1 / scale, 1)
    line = solid * np.clip(1.6 - edge / thin, 0, 1) / thin
    return Low(spot, body, _color(ARCH_EDGE, line * 0.9), inward)


def _draw_low(scale: float, view: View, leaves: float | None) -> Layer:
    """Draw the penalty on the half of the guilty team: it comes and goes in stripes."""
    low = _make_low(scale, view.words[0], bool(view.against_away))
    if leaves is None and view.seconds >= LOW_COMES[-1][0]:
        return Layer(low.spot, low.body, view.share)
    solid = at(LOW_COMES, view.seconds) - (LOW_WIDE - low.inward)
    if leaves is not None:
        solid = np.minimum(solid, at(LOW_GOES, leaves) - low.inward)
    solid = np.clip(solid / STRIPES_FADE, 0, 1)
    pixels = low.body * _cut_stripes(solid, low.inward / STRIPES % 1, scale)
    if leaves is not None:
        far = np.abs(low.spot.across[0])
        there = np.clip((far - at(LOW_LINE, leaves)) / 3, 0, 1)
        _put_on(pixels, low.line, there * at(LOW_LINE_COMES, leaves))
    return Layer(low.spot, pixels, view.share)


def _cut_stripes(solid: np.ndarray, across: np.ndarray, scale: float) -> np.ndarray:
    """Return how much of each pixel the stripes have.

    They take as much of the space between them as they are solid. Each pixel is so far
    across from one of them to the next.
    """
    pixels = STRIPES * scale
    wide = np.clip((solid - across) * pixels + 0.5, 0, 1)
    full = np.clip((solid * (1 + solid) / 2 - across) * pixels + 0.5, 0, 1)
    parts = (wide * STRIPES_HALF + full * (1 - STRIPES_HALF)) * (solid > 0)
    return np.where(solid >= 1, 1, parts)[..., None]


# --- The guilty team ---


@dataclass(frozen=True)
class Half:
    """The half of a team."""

    spot: Spot
    against_away: bool
    art: str
    # Which logo is on it, and in what colors.
    team: tuple[str, str]
    # How many rows the bar has with those above it.
    rows: int
    # The same for the same team.
    layers: Layers = field(compare=False, repr=False)
    side: Side = field(compare=False, repr=False)


def _light_team(board: Board, stage: Stage, views: list[View]) -> None:
    """Let the half of the guilty team glow yellow, and its logo."""
    against_away, seconds = stage.penalty.against_away, stage.times.team
    if seconds is None or against_away is None:
        return
    # With an arch, which the name then began with, it comes along with that.
    waits = bool(views) and not views[0].is_low and views[0].seconds <= seconds + SAME
    reach = at(GLOW_COMES, seconds - GLOW_AFTER * waits)
    sides = (0, MIDDLE) if against_away else (MIDDLE, NBC_WIDE)
    spot = _find_spot(board, sides[0], HALF_ROWS[0], sides[1], HALF_ROWS[1])
    if spot.is_empty:
        return
    inward = MIDDLE - np.abs(spot.across)
    there = np.clip((inward - reach) / GLOW_ENDS + 0.5, 0, 1)
    if stage.times.leaves is not None:
        goes = at(GLOW_GOES, stage.times.leaves)
        there = there * np.clip((goes - inward) / GLOW_ENDS + 0.5, 0, 1)
    if not there.any():
        return
    display, bar = stage.display, stage.bar
    half = Half(
        spot,
        against_away,
        stage.art,
        (display.away_name, display.away_nickname)
        if against_away
        else (display.home_name, display.home_nickname),
        board.size[0],
        stage.layers,
        bar.away if against_away else bar.home,
    )
    glow = _map_glow(half, bar.logo_size[0])
    _dye(board.picture[spot.place], YELLOW, glow * there)


@lru_cache(maxsize=4)
def _map_glow(half: Half, logo_wide: float) -> np.ndarray:
    """Return how yellow each pixel of a half is."""
    spot = half.spot
    down, far = spot.down, np.abs(spot.across)
    above = (along(FOOT_AT, far) - down) * along(FOOT_SQUEEZE, far)
    inward = (along(BAR_END, down) - far) / _slope(BAR_END, down)
    glow = np.maximum(along(GLOW_TOP, down), along(GLOW_FOOT, above))
    glow = np.maximum(glow, along(GLOW_END, inward))
    glow = np.maximum(glow, _find_logo_glow(half, logo_wide))
    out, _ = spot.find_ellipse(RIM)
    return glow * spot.inside(out) * (above > -1.5)


def _find_logo_glow(half: Half, logo_wide: float) -> np.ndarray:
    """Return how strong the light around the logo on a half is."""
    spot, side = half.spot, half.side
    glow = np.zeros((spot.foot - spot.top, spot.right - spot.left), np.float32)
    # The part of the bar for it has an end of the team's name in it as well.
    left, right = (
        round((side.helmet[0] + end * logo_wide / 2) * spot.scale) - spot.left
        for end in (-1, 1)
    )
    columns = slice(max(left, 0), max(right, 0))
    # The layers can have rows above the bar as well, but not as many.
    drawn, plate = (
        each[spot.top - half.rows : spot.foot - half.rows or None]
        for each in (half.layers.empty, half.layers.ground)
    )
    drawn, plate = (
        each[:, spot.left : spot.right][:, columns].astype(np.int16)
        for each in (drawn, plate)
    )
    if not drawn.size:
        return glow
    logo = (np.abs(drawn - plate).max(2) > LOGO_LEAST).astype(np.uint8)
    # A thin part of it can be open where the end of the bar cuts it off.
    logo = cv2.morphologyEx(logo, cv2.MORPH_CLOSE, _round(LOGO_GAP / 2, spot))
    _fill_inside(logo[slice(*(round(row * spot.scale) for row in LOGO_ROWS))])
    around = cv2.dilate(logo, _round(LOGO_WIDE, spot)).astype(np.float32)
    around = cv2.GaussianBlur(around, (0, 0), max(LOGO_SOFT * spot.scale, 0.3))
    inside = cv2.GaussianBlur(logo.astype(np.float32), (0, 0), max(spot.scale, 0.3))
    glow[:, columns] = around * (1 - inside)
    return glow


def _round(radius: float, spot: Spot) -> np.ndarray:
    """Return a round shape of pixels for a radius on the plate."""
    wide = 2 * round(radius * spot.scale) + 1
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (wide, wide))


def _fill_inside(logo: np.ndarray) -> None:
    """Fill what is inside of a logo, as it can have the color of the bar.

    That is all that cannot be reached from either side: the edges of the bar cut a
    logo off at its top and its foot.
    """
    if not logo.size:
        return
    _, places = cv2.connectedComponents(1 - logo, connectivity=4)
    beside = np.unique(places[:, [0, -1]])
    logo[~np.isin(places, beside[beside > 0])] = 1


FLAG = Flag(paint, rise=RISE, flag=1, name=0.7, team=0.7, player=GOES_OVER, leaves=0.57)
