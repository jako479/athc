"""The teams: the names that can be read, and the NFL's cities, short names, colors
and pictures."""

import re
from dataclasses import dataclass
from functools import cache
from importlib.resources import files
from typing import NamedTuple

Color = tuple[int, int, int]


class Pair(NamedTuple):
    """A team's two colors in one of the lists below."""

    primary: Color
    alternate: Color


class White(NamedTuple):
    """How NBC has a team in white."""

    # The white at the top of the bar and at its foot, and the same for the box for the
    # down. Most are a cool white that gets bluer on its way down.
    top: Color
    foot: Color
    box_top: Color
    box_foot: Color
    # What is written on the white: the name, the record and the down.
    ink: Color
    # What the white turns into beside the score, where the points are white.
    end: Color


@dataclass(frozen=True)
class Team:
    """How a score bar shows a team.

    name is the file name of its pictures, empty for a team that has none.
    """

    short: str
    name: str
    # Its colors with each kind of logo: the helmets, the 1998 logos, the modern logos.
    pnfl: Pair
    classic: Pair
    # With the modern ones a team only has these where its network has none for it.
    modern: Pair
    # Whether today's logo still fits the team in this city.
    has_modern_logo: bool = True


# Every team color is typed in here, once, in the list of the place it comes from, and
# find_team works out a team's three pairs from them. With the modern logos each network
# has a list of its own, and colors.py picks from it. A change of a color follows
# docs/design/scorebug-team-colors.md. Each team is under the name it has in that place.
#
# The NFL league that came with the game, NFLPI97.LGE: a team's dark jersey, and the
# other color of its uniform.
FBPRO_COLORS: dict[str, Pair] = {
    "49ers": Pair((162, 0, 0), (162, 121, 0)),
    "bears": Pair((0, 0, 61), (202, 81, 0)),
    "bengals": Pair((40, 40, 40), (202, 81, 0)),
    "bills": Pair((40, 0, 117), (182, 0, 0)),
    "broncos": Pair((0, 0, 65), (223, 61, 0)),
    "buccaneers": Pair((202, 0, 0), (0, 0, 0)),
    "cardinals": Pair((142, 0, 0), (255, 255, 255)),
    "chargers": Pair((0, 0, 101), (255, 202, 0)),
    "chiefs": Pair((182, 0, 0), (255, 202, 0)),
    "colts": Pair((40, 0, 117), (255, 255, 255)),
    "cowboys": Pair((0, 0, 101), (154, 154, 162)),
    "dolphins": Pair((0, 101, 101), (255, 125, 0)),
    "eagles": Pair((0, 61, 0), (162, 162, 162)),
    "falcons": Pair((40, 40, 40), (162, 162, 162)),
    "giants": Pair((0, 0, 101), (182, 0, 0)),
    "jaguars": Pair((0, 89, 81), (162, 142, 0)),
    "jets": Pair((0, 101, 0), (255, 255, 255)),
    "lions": Pair((0, 40, 142), (162, 162, 162)),
    "oilers": Pair((81, 162, 255), (182, 0, 0)),
    "packers": Pair((0, 81, 0), (255, 202, 0)),
    "panthers": Pair((40, 40, 40), (0, 81, 202)),
    "patriots": Pair((40, 0, 142), (154, 154, 162)),
    "raiders": Pair((40, 40, 40), (162, 162, 162)),
    "rams": Pair((0, 0, 142), (255, 202, 0)),
    "ravens": Pair((125, 0, 194), (0, 0, 0)),
    "redskins": Pair((142, 0, 0), (255, 202, 0)),
    "saints": Pair((40, 40, 40), (162, 121, 0)),
    "seahawks": Pair((0, 0, 101), (0, 101, 40)),
    "steelers": Pair((40, 40, 40), (243, 182, 0)),
    "vikings": Pair((81, 0, 101), (215, 170, 0)),
}
# Our league's file, PNFL.lge, read the same way.
PNFL_COLORS: dict[str, Pair] = {
    "49ers": Pair((255, 0, 0), (202, 162, 0)),
    "bengals": Pair((255, 77, 0), (0, 0, 0)),
    "broncos": Pair((0, 0, 93), (223, 61, 0)),
    "cardinals": Pair((142, 0, 0), (255, 255, 223)),
    "chargers": Pair((0, 0, 61), (223, 223, 0)),
    "dolphins": Pair((0, 121, 121), (255, 121, 0)),
    "eagles": Pair((4, 109, 65), (142, 146, 150)),
    "falcons": Pair((178, 32, 0), (0, 0, 0)),
    "giants": Pair((0, 0, 174), (0, 0, 101)),
    "jaguars": Pair((0, 101, 121), (162, 142, 0)),
    "lions": Pair((0, 0, 0), (0, 121, 186)),
    "packers": Pair((0, 81, 0), (255, 202, 0)),
    "patriots": Pair((182, 0, 0), (0, 0, 182)),
    "raiders": Pair((0, 0, 0), (162, 162, 162)),
    "ravens": Pair((81, 0, 101), (0, 0, 0)),
    "redskins": Pair((134, 0, 0), (255, 202, 0)),
    "steelers": Pair((0, 0, 0), (243, 182, 0)),
    "vikings": Pair((81, 0, 101), (215, 170, 0)),
}
# The 1998 uniforms. The primary is that of a team's dark jersey then, as uniform
# drawings show it: the official ones were only numbers for print. The Browns did not
# play in 1998, and the Oilers had no dark jersey, so theirs are of 1999 and 1997. The
# secondary is from the official records.
NFL_CLASSIC_COLORS: dict[str, Pair] = {
    "49ers": Pair((182, 29, 35), (185, 151, 91)),
    "bears": Pair((3, 24, 47), (220, 68, 5)),
    "bengals": Pair((0, 0, 0), (250, 70, 22)),
    "bills": Pair((0, 51, 141), (200, 16, 46)),
    "broncos": Pair((12, 34, 68), (250, 70, 22)),
    "browns": Pair((50, 40, 32), (250, 70, 22)),
    "buccaneers": Pair((176, 0, 0), (105, 97, 88)),
    "cardinals": Pair((174, 0, 36), (255, 255, 255)),
    "chargers": Pair((12, 34, 68), (255, 184, 28)),
    "chiefs": Pair((193, 9, 22), (255, 184, 28)),
    "colts": Pair((0, 51, 141), (255, 255, 255)),
    "cowboys": Pair((0, 33, 71), (134, 147, 151)),
    "dolphins": Pair((54, 111, 136), (250, 70, 22)),
    "eagles": Pair((0, 77, 77), (16, 24, 32)),
    "falcons": Pair((0, 0, 0), (200, 16, 46)),
    "giants": Pair((8, 13, 141), (200, 16, 46)),
    "jaguars": Pair((0, 113, 152), (16, 24, 32)),
    "jets": Pair((0, 79, 51), (255, 255, 255)),
    "lions": Pair((0, 101, 174), (162, 170, 173)),
    "oilers": Pair((90, 158, 226), (200, 16, 46)),
    "packers": Pair((30, 62, 34), (255, 184, 28)),
    "panthers": Pair((0, 0, 0), (0, 133, 202)),
    "patriots": Pair((30, 65, 157), (200, 16, 46)),
    "raiders": Pair((0, 0, 0), (162, 170, 173)),
    "rams": Pair((3, 3, 114), (255, 184, 28)),
    "ravens": Pair((42, 3, 101), (16, 24, 32)),
    "redskins": Pair((122, 6, 15), (255, 184, 28)),
    "saints": Pair((0, 0, 0), (179, 163, 105)),
    "seahawks": Pair((15, 53, 140), (0, 132, 61)),
    "steelers": Pair((0, 0, 0), (255, 184, 28)),
    "vikings": Pair((67, 44, 103), (255, 184, 28)),
}
# The teams' official colors today.
NFL_MODERN_COLORS: dict[str, Pair] = {
    "49ers": Pair((170, 0, 0), (179, 153, 93)),
    "bears": Pair((11, 22, 42), (200, 56, 3)),
    "bengals": Pair((251, 79, 20), (0, 0, 0)),
    "bills": Pair((0, 51, 141), (198, 12, 48)),
    "broncos": Pair((252, 76, 2), (10, 35, 67)),
    "browns": Pair((49, 29, 0), (255, 60, 0)),
    "buccaneers": Pair((167, 25, 48), (52, 48, 43)),
    "cardinals": Pair((151, 35, 63), (0, 0, 0)),
    "chargers": Pair((0, 128, 198), (255, 194, 14)),
    "chiefs": Pair((227, 24, 55), (255, 184, 28)),
    "colts": Pair((1, 51, 105), (162, 170, 173)),
    "commanders": Pair((90, 20, 20), (255, 182, 18)),
    "cowboys": Pair((0, 34, 68), (134, 147, 151)),
    "dolphins": Pair((0, 142, 151), (252, 76, 2)),
    "eagles": Pair((0, 72, 81), (165, 172, 175)),
    "falcons": Pair((167, 25, 48), (0, 0, 0)),
    "giants": Pair((11, 34, 101), (167, 25, 48)),
    "jaguars": Pair((0, 103, 120), (215, 162, 42)),
    "jets": Pair((17, 87, 64), (255, 255, 255)),
    "lions": Pair((0, 118, 182), (176, 183, 188)),
    "packers": Pair((32, 55, 49), (255, 182, 18)),
    "panthers": Pair((0, 133, 202), (16, 24, 32)),
    "patriots": Pair((0, 34, 68), (198, 12, 48)),
    "raiders": Pair((0, 0, 0), (165, 172, 175)),
    "rams": Pair((0, 53, 148), (255, 163, 0)),
    "ravens": Pair((36, 19, 95), (158, 124, 12)),
    "saints": Pair((211, 188, 141), (16, 24, 32)),
    "seahawks": Pair((0, 34, 68), (105, 190, 40)),
    "steelers": Pair((0, 0, 0), (255, 182, 18)),
    "texans": Pair((2, 16, 24), (167, 25, 48)),
    "titans": Pair((68, 149, 210), (12, 35, 64)),
    "vikings": Pair((79, 38, 131), (255, 198, 47)),
}
# A team that has the colors of its former name wherever it has none of its own. The
# Titans are not one: the Oilers' colors stay the Oilers'.
FORMER_NAMES = {"commanders": "redskins"}
# Each network's own colors with the modern logos, by the plate of its bar: those of its
# real score bug in 2026. For the teams that were not seen on a network in a usual
# uniform it is a guess. Where they are from: docs/design/scorebug-team-colors.md.
NETWORK_COLORS: dict[str, dict[str, Color]] = {
    "cbs": {
        "49ers": (162, 1, 1),
        "bears": (228, 67, 4),
        "bengals": (224, 49, 2),
        "bills": (8, 56, 143),
        "broncos": (242, 58, 2),
        "browns": (241, 57, 3),
        "buccaneers": (167, 3, 27),
        "cardinals": (133, 3, 21),
        "chargers": (8, 128, 197),
        "chiefs": (185, 24, 19),
        "colts": (10, 59, 134),
        "commanders": (95, 6, 6),
        "cowboys": (8, 31, 75),
        "dolphins": (2, 145, 149),
        "eagles": (6, 74, 83),
        "falcons": (171, 12, 33),
        "giants": (6, 47, 148),
        "jaguars": (13, 180, 196),
        "jets": (16, 83, 62),
        "lions": (5, 110, 182),
        "packers": (11, 74, 52),
        "panthers": (10, 134, 199),
        "patriots": (15, 29, 60),
        "raiders": (26, 26, 26),
        "rams": (4, 51, 143),
        "ravens": (64, 32, 143),
        "saints": (191, 163, 115),
        "seahawks": (5, 28, 64),
        "steelers": (30, 31, 29),
        "texans": (5, 35, 55),
        "titans": (68, 145, 205),
        "vikings": (64, 5, 142),
    },
    "nbc": {
        "49ers": (172, 29, 15),
        "bears": (28, 54, 107),
        "bills": (27, 56, 150),
        "broncos": (34, 51, 88),
        "browns": (235, 66, 16),
        "buccaneers": (206, 44, 62),
        "cardinals": (159, 34, 54),  # a guess
        "chargers": (20, 126, 194),  # a guess
        "chiefs": (198, 46, 60),
        "colts": (22, 70, 141),
        "commanders": (120, 37, 32),
        "dolphins": (38, 124, 128),  # a guess
        "eagles": (13, 90, 101),
        "falcons": (197, 47, 70),
        "giants": (17, 54, 123),
        "jaguars": (58, 60, 60),
        "jets": (32, 90, 70),  # a guess
        "lions": (11, 123, 191),
        "packers": (48, 77, 71),
        "panthers": (42, 50, 63),
        "raiders": (73, 72, 71),
        "ravens": (66, 46, 144),
        "saints": (182, 159, 112),  # a guess
        "seahawks": (12, 44, 88),
        "steelers": (49, 48, 52),
        "texans": (40, 59, 93),
        "titans": (73, 148, 209),  # a guess
        "vikings": (93, 46, 152),
    },
    "prime": {
        "49ers": (156, 0, 0),  # a guess
        "bears": (9, 31, 60),
        "bengals": (227, 74, 12),  # a guess
        "bills": (15, 47, 181),
        "broncos": (2, 40, 92),
        "browns": (99, 58, 29),
        "buccaneers": (82, 71, 63),
        "cardinals": (140, 15, 37),  # a guess
        "chargers": (11, 139, 214),
        "chiefs": (187, 4, 3),
        "colts": (9, 93, 171),
        "commanders": (97, 21, 25),
        "cowboys": (1, 48, 123),
        "dolphins": (2, 138, 146),  # a guess
        "eagles": (0, 84, 93),  # a guess
        "falcons": (167, 7, 31),
        "giants": (8, 48, 129),  # a guess
        "jaguars": (9, 105, 123),
        "jets": (14, 91, 66),  # a guess
        "lions": (16, 139, 226),
        "packers": (6, 74, 49),
        "panthers": (8, 143, 195),
        "patriots": (1, 44, 96),
        "raiders": (44, 48, 49),  # a guess
        "rams": (1, 55, 158),  # a guess
        "ravens": (47, 35, 104),
        "saints": (182, 159, 112),  # a guess
        "seahawks": (3, 47, 98),  # a guess
        "steelers": (45, 45, 45),
        "texans": (8, 41, 58),
        "titans": (72, 158, 220),  # a guess
        "vikings": (61, 30, 121),
    },
    "netflix": {
        "49ers": (118, 1, 0),
        "bears": (18, 37, 73),
        "bengals": (216, 71, 25),  # a guess
        "bills": (209, 5, 25),
        "broncos": (0, 30, 67),
        "browns": (66, 44, 13),  # a guess
        "buccaneers": (156, 22, 43),  # a guess
        "cardinals": (132, 15, 38),  # a guess
        "chargers": (4, 123, 191),  # a guess
        "chiefs": (188, 23, 40),  # a guess
        "colts": (1, 58, 120),  # a guess
        "commanders": (96, 23, 23),  # a guess
        "cowboys": (2, 37, 88),  # a guess
        "dolphins": (1, 144, 149),  # a guess
        "eagles": (0, 81, 82),  # a guess
        "falcons": (157, 23, 43),  # a guess
        "giants": (7, 40, 112),  # a guess
        "jaguars": (20, 108, 117),  # a guess
        "jets": (4, 90, 59),  # a guess
        "lions": (3, 116, 180),  # a guess
        "packers": (0, 74, 34),
        "panthers": (7, 129, 192),  # a guess
        "patriots": (4, 37, 76),  # a guess
        "raiders": (37, 43, 37),  # a guess
        "rams": (0, 51, 145),
        "ravens": (47, 29, 114),  # a guess
        "saints": (182, 159, 112),  # a guess
        "seahawks": (2, 37, 79),  # a guess
        "steelers": (35, 40, 35),  # a guess
        "texans": (11, 35, 57),  # a guess
        "titans": (68, 148, 208),  # a guess
        "vikings": (75, 35, 131),  # a guess
    },
    "fox": {
        "49ers": (168, 2, 2),
        "bears": (10, 29, 53),
        "bengals": (243, 77, 19),
        "bills": (231, 42, 10),
        "broncos": (10, 34, 64),
        "browns": (238, 68, 35),
        "buccaneers": (159, 9, 44),
        "cardinals": (131, 2, 35),
        "chargers": (8, 117, 191),
        "chiefs": (223, 22, 53),
        "colts": (1, 50, 102),
        "commanders": (87, 19, 20),
        "cowboys": (2, 30, 73),
        "dolphins": (3, 142, 148),
        "eagles": (14, 71, 76),
        "falcons": (162, 12, 44),
        "giants": (2, 34, 79),
        "jaguars": (25, 100, 113),
        "jets": (16, 86, 65),
        "lions": (3, 118, 181),
        "packers": (35, 55, 43),
        "panthers": (17, 133, 200),
        "patriots": (8, 34, 61),
        "raiders": (29, 31, 27),
        "rams": (5, 51, 146),
        "ravens": (32, 16, 91),
        "saints": (171, 145, 93),
        "seahawks": (8, 33, 82),
        "steelers": (42, 43, 41),
        "texans": (4, 28, 44),
        "titans": (69, 149, 209),
        "vikings": (76, 38, 128),
    },
    "espn": {
        "49ers": (164, 2, 7),
        "bears": (169, 43, 9),
        "bengals": (178, 53, 20),
        "bills": (6, 45, 148),
        "broncos": (16, 58, 125),
        "browns": (219, 56, 17),  # a guess
        "buccaneers": (164, 19, 42),
        "cardinals": (136, 17, 39),  # a guess
        "chargers": (0, 100, 162),
        "chiefs": (175, 17, 39),
        "colts": (4, 55, 130),
        "commanders": (107, 21, 23),
        "cowboys": (5, 53, 124),
        "dolphins": (0, 135, 143),  # a guess
        "eagles": (3, 81, 93),
        "falcons": (147, 21, 38),
        "giants": (13, 39, 135),
        "jaguars": (1, 103, 120),
        "jets": (19, 88, 68),  # a guess
        "lions": (0, 101, 160),
        "packers": (31, 71, 60),  # a guess
        "panthers": (0, 100, 162),
        "patriots": (5, 56, 126),
        "raiders": (132, 133, 132),
        "rams": (2, 51, 168),
        "ravens": (52, 26, 162),
        "saints": (138, 117, 74),
        "seahawks": (4, 55, 127),
        "steelers": (171, 129, 37),
        "texans": (173, 9, 26),
        "titans": (62, 130, 186),  # a guess
        "vikings": (75, 33, 139),
    },
    "world": {
        "49ers": (174, 15, 16),
        "bears": (36, 45, 65),
        "bengals": (247, 94, 38),
        "bills": (8, 56, 138),
        "broncos": (252, 84, 16),
        "browns": (59, 46, 17),
        "buccaneers": (165, 32, 54),
        "cardinals": (166, 172, 175),
        "chargers": (14, 139, 202),
        "chiefs": (230, 33, 65),
        "colts": (11, 57, 107),
        "commanders": (92, 27, 29),
        "cowboys": (177, 182, 186),
        "dolphins": (11, 145, 151),
        "eagles": (16, 85, 90),
        "falcons": (170, 33, 55),
        "giants": (174, 39, 64),
        "jaguars": (12, 107, 118),
        "jets": (28, 91, 67),
        "lions": (12, 120, 176),
        "packers": (40, 61, 58),
        "panthers": (18, 142, 216),
        "patriots": (6, 39, 69),
        "raiders": (52, 51, 54),
        "rams": (8, 58, 145),
        "ravens": (40, 27, 91),
        "saints": (199, 183, 138),
        "seahawks": (16, 46, 80),
        "steelers": (49, 49, 51),
        "texans": (14, 33, 73),
        "titans": (71, 154, 212),  # a guess
        "vikings": (81, 45, 129),
    },
}
# The teams that NBC has in white.
COOL_WHITE = (240, 243, 249), (182, 206, 240), (222, 232, 248), (181, 210, 252)
WARM_WHITE = (243, 243, 243), (230, 225, 221), (242, 236, 232), (233, 217, 209)
NBC_WHITES: dict[str, White] = {
    "bengals": White(*WARM_WHITE, ink=(28, 28, 27), end=(31, 37, 26)),
    "cowboys": White(*COOL_WHITE, ink=(8, 32, 73), end=(37, 79, 167)),
    "patriots": White(*COOL_WHITE, ink=(7, 37, 72), end=(42, 92, 171)),
    "rams": White(*COOL_WHITE, ink=(9, 43, 115), end=(29, 79, 169)),
}
# The other teams get lighter on NBC toward the foot of the bar, most of them in their
# own color. These get another one there.
NBC_GLOWS: dict[str, Color] = {
    "jaguars": (48, 142, 150),
    "packers": (46, 117, 96),
    "panthers": (30, 112, 148),
    "steelers": (105, 92, 50),
}
# What Prime has behind the logo of these teams, where the others have their own color.
PRIME_SILVER: Color = (231, 232, 231)
PRIME_PANELS: dict[str, Color] = {
    "broncos": PRIME_SILVER,
    "buccaneers": (187, 46, 60),
    "chiefs": PRIME_SILVER,
    "cowboys": PRIME_SILVER,
    "falcons": PRIME_SILVER,
    "lions": PRIME_SILVER,
    "panthers": PRIME_SILVER,
    "patriots": PRIME_SILVER,
    # It was silver in one game and this in the other.
    "steelers": (234, 179, 54),
    "texans": PRIME_SILVER,
    "vikings": PRIME_SILVER,
}
# What Prime writes a team's down and record in. The other teams have their own color,
# darker if it is a light one.
PRIME_INKS: dict[str, Color] = {
    "bears": (21, 27, 38),
    "bills": (32, 41, 116),
    "broncos": (18, 28, 48),
    "browns": (62, 36, 18),
    "buccaneers": (52, 26, 30),
    "chargers": (25, 40, 62),
    "chiefs": (115, 32, 40),
    "colts": (17, 37, 63),
    "commanders": (59, 25, 32),
    "cowboys": (20, 31, 57),
    "falcons": (107, 26, 39),
    "jaguars": (27, 88, 97),
    "lions": (38, 100, 130),
    "packers": (24, 46, 34),
    "panthers": (31, 89, 123),
    "patriots": (20, 36, 58),
    "ravens": (37, 31, 70),
    "steelers": (26, 28, 31),
    "texans": (26, 37, 48),
    "vikings": (44, 34, 66),
}
# The box for the down on ESPN, where it is not in the team's color.
ESPN_BOXES: dict[str, Color] = {"steelers": (94, 94, 95)}
# CBS's white, a light gray, which is the same for every team.
CBS_WHITE: Color = (196, 196, 196)
# The second color that CBS has for a team, for when the two teams' are too alike. One
# that is not here had only one: it has the official alternate instead.
CBS_ALTERNATES: dict[str, Color] = {
    "49ers": (189, 156, 96),
    "bears": (4, 35, 72),
    "bengals": (14, 13, 14),
    "broncos": (2, 25, 59),
    "browns": (63, 36, 9),
    "buccaneers": CBS_WHITE,
    "cardinals": CBS_WHITE,
    "chargers": (5, 36, 71),
    "chiefs": CBS_WHITE,
    "colts": CBS_WHITE,
    "cowboys": CBS_WHITE,
    "jets": (67, 74, 64),
    "panthers": (14, 15, 19),
    "patriots": (194, 6, 4),
    "raiders": CBS_WHITE,
    "rams": CBS_WHITE,
    "ravens": CBS_WHITE,
    "saints": (31, 31, 31),
    "seahawks": (104, 180, 46),
    "steelers": CBS_WHITE,
    "texans": (194, 7, 23),
}
# The teams that CBS has in their second color, the darker one, at home: in all of their
# home games of 2026, and the other one in nearly all of the others.
CBS_DARK_AT_HOME = frozenset({"bengals", "browns"})
UNKNOWN_COLOR = (70, 74, 80)

# Every city an NFL team has had since the early 1990s, spelled as the game does, with
# its short name and teams. The first team is the one it stands for unless the video's
# title names another. Chicago is the Cardinals in this league.
CITIES: dict[str, tuple[str, ...]] = {
    "Arizona": ("ARI", "cardinals"),
    "Atlanta": ("ATL", "falcons"),
    "Baltimore": ("BAL", "ravens", "colts"),
    "Buffalo": ("BUF", "bills"),
    "Carolina": ("CAR", "panthers"),
    "Chicago": ("CHI", "cardinals", "bears"),
    "Cincinnati": ("CIN", "bengals"),
    "Cleveland": ("CLE", "browns"),
    "Dallas": ("DAL", "cowboys"),
    "Denver": ("DEN", "broncos"),
    "Detroit": ("DET", "lions"),
    "Green Bay": ("GB", "packers"),
    "Houston": ("HOU", "oilers", "texans"),
    "Indianapolis": ("IND", "colts"),
    "Jacksonville": ("JAX", "jaguars"),
    "Kansas City": ("KC", "chiefs"),
    "Las Vegas": ("LV", "raiders"),
    "Los Angeles": ("LA", "chargers", "rams", "raiders"),
    "Miami": ("MIA", "dolphins"),
    "Minnesota": ("MIN", "vikings"),
    "New England": ("NE", "patriots"),
    "New Orleans": ("NO", "saints"),
    "New York": ("NY", "giants", "jets"),
    "Oakland": ("OAK", "raiders"),
    "Philadelphia": ("PHI", "eagles"),
    "Phoenix": ("PHX", "cardinals"),
    "Pittsburgh": ("PIT", "steelers"),
    "San Diego": ("SD", "chargers"),
    "San Francisco": ("SF", "49ers"),
    "Seattle": ("SEA", "seahawks"),
    "St. Louis": ("STL", "rams", "cardinals"),
    "Tampa Bay": ("TB", "buccaneers"),
    "Tennessee": ("TEN", "titans", "oilers"),
    "Washington": ("WAS", "redskins", "commanders"),
}
# How the PNFL told its two New Yorks apart until 2046: the city and the nickname to
# show for each.
LETTERED_CITIES = {
    "New York A": ("New York", "jets"),
    "New York N": ("New York", "giants"),
}
# The Rams' logo has said LA since they left.
MOVED_AWAY = {("St. Louis", "rams")}
# A team that only shares its nickname with an NFL team, and is shown plain.
NAMESAKES = {("Boston College", "eagles")}
# Newer or shorter names that a video title may use.
OTHER_NAMES = {
    "bucs": "buccaneers",
    "niners": "49ers",
}


@cache
def load_teams() -> tuple[str, ...]:
    """Return every team that can be read, as teams.txt writes it."""
    text = files("athc.scorebug").joinpath("data", "teams.txt").read_text("utf-8")
    return tuple(line.strip() for line in text.splitlines() if line.strip())


@cache
def split_teams() -> frozenset[tuple[str, str]]:
    """Return the city and the nickname of every team.

    A nickname has one word or two, and the file does not tell which. So each team is
    split both ways, and the picture decides.
    """
    return frozenset(
        (" ".join(words[:-count]), " ".join(words[-count:]))
        for words in map(str.split, load_teams())
        for count in (1, 2)
        if len(words) > count
    )


def find_nicknames(video: str) -> tuple[str, str]:
    """Return the teams in a title such as "49W16 Dolphins@Chargers"; empty if none."""
    teams = re.search(r"(\w+)\s*@\s*(\w+)", video)
    return (teams[1].lower(), teams[2].lower()) if teams else ("", "")


def _pick_pair(name: str, *lists: dict[str, Pair]) -> Pair:
    """Return the pair of a team in the first of these lists that has the team.

    A list has a team under its own name or under its former one.
    """
    for each in lists:
        for known in (name, FORMER_NAMES.get(name)):
            if known in each:
                return each[known]
    return Pair(UNKNOWN_COLOR, UNKNOWN_COLOR)


def find_team(city: str, nickname: str = "") -> Team:
    """Return the team of this city; a plain one, without pictures, if there is none.

    The nickname only matters if the city can stand for more than one team, or for none.
    """
    nickname = OTHER_NAMES.get(nickname, nickname)
    short, *names = CITIES.get(city, (city[:3].upper(),))
    if (city, nickname) in NAMESAKES:
        name = ""
    elif nickname in names or (
        not names and nickname in NFL_CLASSIC_COLORS | NFL_MODERN_COLORS
    ):
        name = nickname
    else:
        name = names[0] if names else ""
    return Team(
        short,
        name,
        # The rule. A team that is missing in a list is outside the league, or newer or
        # older than that list, and takes the next one that has it.
        _pick_pair(
            name, PNFL_COLORS, FBPRO_COLORS, NFL_CLASSIC_COLORS, NFL_MODERN_COLORS
        ),
        _pick_pair(name, NFL_CLASSIC_COLORS, NFL_MODERN_COLORS),
        _pick_pair(name, NFL_MODERN_COLORS, NFL_CLASSIC_COLORS),
        (city, name) not in MOVED_AWAY,
    )
