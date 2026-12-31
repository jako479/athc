"""The NFL's teams: their cities, short names, colors and pictures."""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from difflib import get_close_matches
from typing import NamedTuple

Color = tuple[int, int, int]


class Pair(NamedTuple):
    """A team's two colors in one of the lists below."""

    primary: Color
    alternate: Color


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
    modern: Pair
    # Its color on CBS's bar, which has its own with every logo.
    cbs_color: Color
    # Whether today's logo still fits the team in this city.
    has_modern_logo: bool = True


# Every team color is typed in here, once, in the list of the place it comes from, and
# find_team works out a team's three pairs from them. A change of a color follows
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
# CBS's bar has its own colors: close to the teams' own, but chosen to look natural on
# a score bar.
CBS_COLORS: dict[str, Color] = {
    "49ers": (165, 15, 30),
    "bears": (20, 32, 78),
    "bengals": (225, 75, 20),
    "bills": (10, 60, 150),
    "broncos": (15, 45, 110),
    "browns": (82, 46, 20),
    "buccaneers": (160, 22, 24),
    "cardinals": (140, 20, 45),
    "chargers": (15, 50, 105),
    "chiefs": (185, 18, 38),
    "colts": (0, 60, 140),
    "commanders": (90, 20, 20),
    "cowboys": (12, 52, 112),
    "dolphins": (0, 142, 151),
    "eagles": (0, 85, 90),
    "falcons": (150, 20, 40),
    "giants": (20, 50, 140),
    "jaguars": (0, 105, 120),
    "jets": (18, 88, 58),
    "lions": (0, 100, 175),
    "oilers": (70, 145, 210),
    "packers": (25, 80, 55),
    "panthers": (0, 105, 165),
    "patriots": (15, 50, 125),
    "raiders": (55, 58, 62),
    "rams": (22, 48, 135),
    "ravens": (52, 32, 120),
    "redskins": (120, 25, 35),
    "saints": (48, 45, 40),
    "seahawks": (30, 75, 150),
    "steelers": (50, 50, 52),
    "texans": (12, 32, 62),
    "titans": (15, 40, 85),
    "vikings": (72, 30, 120),
}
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
# How alike a word that was read and a name must be, to count as that name.
CITY_LIKENESS = 0.8
# The Rams' logo has said LA since they left.
MOVED_AWAY = {("St. Louis", "rams")}
# Newer or shorter names that a video title may use.
OTHER_NAMES = {
    "bucs": "buccaneers",
    "niners": "49ers",
}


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
    if nickname in names or (not names and nickname in CBS_COLORS):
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
        CBS_COLORS.get(name, UNKNOWN_COLOR),
        (city, name) not in MOVED_AWAY,
    )


def _closest(text: str, names: Iterable[str]) -> str:
    """Return the name that the text looks most like; empty if none comes close."""
    close = get_close_matches(text.lower(), names, n=1, cutoff=CITY_LIKENESS)
    return close[0] if close else ""


def name_team(city_text: str, nickname_text: str) -> tuple[str, str]:
    """Name a team from the two words that the stadium screen shows for it.

    Return the city as CITIES spells it and the nickname in small letters, each empty
    where it is not clear. The nickname must be one of the city's own teams, or of any
    team where the city is not clear; one that a single city has gives that city.
    """
    cities = {city.lower(): city for city in CITIES}
    city = cities.get(_closest(city_text, cities), "")
    nickname = _closest(nickname_text, CITIES[city][1:] if city else CBS_COLORS)
    if nickname and not city:
        homes = [home for home, (_, *teams) in CITIES.items() if nickname in teams]
        if len(homes) == 1:
            city = homes[0]
    return city, nickname
