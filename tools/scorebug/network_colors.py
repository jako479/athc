"""The network sheet, docs/images/scorebug/colors/network-colors.png: every team's color on
each network's bar with the modern logos, as the code has them. And cbs-every-game.png, with
what CBS had in each of its games.

The colors on it are the lists in src/athc/scorebug/teams.py. They were measured with this
tool on each network's real score bug of 2026, so it also measures them again, and names
each one that the code has otherwise.

Usage: uv run python tools/scorebug/network_colors.py NETS OVERTIME NO_DOWN OUT

NETS, OVERTIME and NO_DOWN are the folders of real cut-outs, as for network_documents.py.
It prints the colors that it measures on them, and writes the two sheets into OUT.
redraw.py runs it.

A measured color is the one to give a team for our bar to look like the real one: each
pixel of the real bar is divided by the shade that our bar has there, and the color that
most of them agree on counts. So logos, points and texts do not matter. On the world feed
it is the color as it is seen in the middle of the upper half, which is lighter than the
lower one. A team that a network did not show gets a guess: see guess.

CBS changes a team's color from game to game, so it has an alternate as well. Which of the
two is which is counted over all its games: see find_cbs_colors.
"""

from functools import cache
from pathlib import Path
from typing import NamedTuple

import network_documents as nd
import numpy as np
from athc.scorebug import bars
from athc.scorebug.colors import (
    XYZ,
    Paint,
    _find_alternate,
    _find_backup,
    _paint,
    _paint_team,
    to_lab,
)
from athc.scorebug.teams import (
    CBS_ALTERNATES,
    CBS_WHITE,
    NBC_WHITES,
    NFL_MODERN_COLORS,
    Color,
    Team,
    find_team,
)
from PIL import Image, ImageDraw, ImageFont, ImageOps

PICTURES = Path(bars.__file__).parent / "images" / "bars"
# More real cut-outs than network_documents.py shows: the file, and who has the ball. Week 0
# is the preseason.
MORE = """
p16Texans@Eagles_60 A
x16Packers@Bears_60 H
x16Bills@Broncos_60 H
n6Cowboys@Packers_60 H
n12Chiefs@Bills_60 H
n16Jaguars@Cowboys_60 A
c3Patriots@Jaguars_140 H
c4Cardinals@Giants_140 A
c7Dolphins@Jets_60 A
c16Buccaneers@Falcons_60 A
f9Cowboys@Colts_60 A
e8Bears@Seahawks_140 H
c4Chargers@Seahawks_60 A
c10Rams@Cardinals_60 H
c8Titans@Bengals_60 A
c14Bears@Dolphins_60 H
f5Bears@Packers_185 A
e16Giants@Lions_60 H
c2Browns@Buccaneers_140 H
c13Panthers@Vikings_60 H
e0Raiders@Texans_140 A
"""
# Every game on CBS in weeks 1 to 16: the week, the visitors and the home team, each with
# its color on the bar. They are read from the small preview pictures that YouTube has of
# each video, in which the colors are duller: see sharpen.
CBS_GAMES = """
1 Jets 30,92,62 Titans 78,145,191
1 Ravens 160,161,159 Colts 16,59,116
1 Browns 208,47,16 Jaguars 17,177,175
1 Bills 16,51,126 Texans 171,12,29
1 Packers 28,79,50 Vikings 58,3,130
1 Cardinals 112,3,19 Chargers 16,129,177
2 Steelers 161,163,163 Patriots 18,30,50
2 Browns 60,43,14 Buccaneers 144,3,31
2 Saints 32,33,30 Ravens 61,28,128
2 Bengals 208,48,16 Texans 13,34,46
2 Jaguars 48,177,174 Broncos 208,49,17
2 Raiders 172,174,175 Chargers 17,128,176
3 Texans 161,3,18 Colts 17,59,126
3 Chiefs 160,3,27 Dolphins 16,160,142
3 Titans 79,145,191 Giants 13,44,128
3 Bengals 208,50,17 Steelers 30,30,29
3 Patriots 19,29,50 Jaguars 18,178,175
3 Ravens 61,27,128 Cowboys 160,162,162
3 Raiders 175,176,175 Saints 32,33,28
4 Patriots 160,162,161 Bills 16,51,126
4 Jaguars 32,190,176 Bengals 15,17,15
4 Cardinals 112,4,27 Giants 13,45,128
4 Titans 78,145,190 Ravens 61,29,127
4 Chiefs 160,3,28 Raiders 31,32,32
4 Broncos 12,28,49 49ers 142,3,13
4 Chargers 17,128,176 Seahawks 13,29,51
5 Texans 161,3,21 Titans 78,145,191
5 Raiders 173,175,174 Patriots 177,3,15
5 Browns 222,47,14 Jets 29,92,62
5 Colts 18,59,124 Steelers 31,32,31
5 Broncos 208,49,18 Chargers 46,127,175
6 Jets 30,92,63 Patriots 19,29,51
6 Panthers 47,129,174 Eagles 19,80,78
6 Steelers 32,32,31 Buccaneers 144,3,31
6 Chargers 30,127,176 Chiefs 158,12,29
6 Bills 15,51,126 Raiders 31,32,32
7 Browns 223,47,15 Titans 78,144,190
7 Colts 190,192,191 Vikings 59,4,129
7 Dolphins 17,158,140 Jets 29,84,61
7 Bengals 208,47,16 Ravens 62,29,127
7 Broncos 208,47,16 Cardinals 113,3,20
8 Ravens 160,161,159 Bills 17,50,113
8 Titans 79,145,190 Bengals 16,17,15
8 Browns 222,46,15 Steelers 31,32,31
8 Colts 29,64,126 Jaguars 31,191,188
8 Chiefs 207,209,206 Broncos 208,46,15
8 Patriots 17,31,50 Dolphins 28,160,140
9 Jets 30,92,63 Chiefs 160,4,29
9 Lions 29,111,159 Dolphins 30,146,130
9 Browns 221,47,15 Saints 175,160,114
9 Broncos 207,50,18 Panthers 15,18,17
9 Texans 174,4,30 Chargers 14,37,63
10 Chiefs 161,163,161 Falcons 156,3,35
10 Dolphins 31,145,130 Colts 18,58,115
10 Bills 15,51,127 Jets 30,83,62
10 Seahawks 112,190,61 Raiders 30,31,30
10 Rams 15,49,127 Cardinals 113,3,20
11 Dolphins 30,145,131 Bills 17,50,113
11 Cardinals 163,164,162 Chiefs 160,14,30
11 Steelers 192,193,192 Eagles 18,80,78
11 Raiders 132,141,141 Broncos 208,46,16
11 Jaguars 31,176,175 Giants 16,44,129
12 Bears 193,67,15 Lions 31,109,160
12 Saints 176,160,126 Bengals 17,17,16
12 Jets 30,83,61 Dolphins 28,158,141
12 Ravens 160,161,160 Texans 14,34,48
12 Patriots 175,3,16 Chargers 12,35,61
13 Lions 18,111,160 Falcons 32,33,30
13 Bengals 175,175,174 Browns 60,35,15
13 Commanders 78,3,12 Titans 79,144,189
13 Chargers 31,128,176 Buccaneers 192,61,15
13 Panthers 31,161,191 Vikings 60,3,129
13 Bills 16,52,126 Patriots 80,92,108
14 Falcons 148,3,34 Browns 61,43,15
14 Bears 14,35,64 Dolphins 29,157,142
14 Broncos 208,50,28 Jets 32,83,61
14 Texans 14,34,48 Commanders 81,4,13
14 Saints 177,159,125 Panthers 31,129,173
14 Chargers 16,144,209 Raiders 29,31,31
15 Bears 221,66,14 Bills 16,51,127
15 Colts 16,59,126 Titans 76,142,192
15 Browns 237,62,14 Giants 15,46,141
15 Ravens 60,35,128 Steelers 31,33,31
15 Jaguars 17,174,178 Texans 13,34,49
15 Broncos 222,62,16 Raiders 31,33,31
15 Cowboys 14,32,66 Rams 160,163,161
16 Buccaneers 162,163,160 Falcons 161,15,36
16 Patriots 18,30,50 Jets 69,76,63
16 Browns 236,66,17 Ravens 64,34,130
16 49ers 174,148,98 Chiefs 176,17,30
"""
# The green of a field on television.
FIELD = (70, 88, 58)
# Where the visitors' points are on a bar that has them on a part of their own, in shares of
# its width. The home team's are as far from the other end.
POINTS = {"p": (0.18, 0.33)}


@cache
def plate(net: str, ball: int | None) -> tuple[np.ndarray, np.ndarray, int, int]:
    """Our bar's shades and the two teams' parts of it, and where nd.Game.real has them.

    ball is the side that has it, 0 for the visitors: some bars look different there.
    """
    bar = bars.BARS[nd.STYLES[net]]
    left, top, right, bottom = nd.our_edges(net)
    width = round(nd.BAR / (right - left))
    size = width, bars.bar_rows(bar, width)

    def load(suffix: str, mode: str) -> Image.Image:
        return Image.open(PICTURES / f"{bar.plate}{suffix}.png").convert(mode)

    if net == "f":
        # FOX only has a team's color in the box for the down, drawn for the home team.
        shade = load("_tab", "RGBA")
        parts = [Image.new("L", shade.size), shade.getchannel("A")]
        if ball == 0:
            shade, parts = ImageOps.mirror(shade), [ImageOps.mirror(parts[1]), parts[0]]
    else:
        shade = load("", "RGBA")
        parts = list(load("_teams", "RGB").split()[:2])
    if bar.copied and ball is not None:
        tab, part = load("_tab", "RGBA"), load("_tab_teams", "L")
        if ball == 0:
            tab, part = ImageOps.mirror(tab), ImageOps.mirror(part)
        half = shade.width // 2
        box = (ball * half, 0, (ball + 1) * half, shade.height)
        shade.paste(tab.crop(box), box[:2])
        parts[ball].paste(part.crop(box), box[:2])
    shades = np.asarray(shade.resize(size, Image.Resampling.LANCZOS), float)[..., :3]
    teams = [np.asarray(p.resize(size, Image.Resampling.LANCZOS), float) for p in parts]
    at = round(left * size[0]) - nd.MARGIN, round(top * size[1]) - nd.MARGIN
    return shades.mean(axis=2), np.stack(teams) / 255, *at


def find_common(colors: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """Return the color that most of these agree on."""
    seen, which = np.unique(np.round(colors / 10), axis=0, return_inverse=True)
    middle = seen[np.bincount(which.ravel(), weights=weights).argmax()] * 10
    for _ in range(12):
        near = np.abs(colors - middle).max(axis=1) < 16
        middle = np.average(colors[near], axis=0, weights=weights[near])
    return middle


def measure(game: nd.Game, side: int) -> Color:
    """Return the color of one of the two teams on the real bar of this game."""
    real = np.asarray(game.real(), float)
    away = game.display.away_has_ball
    shades, teams, across, down = plate(
        game.net, None if away is None else int(not away)
    )
    part = teams[side]
    counts = part > min(0.97, 0.6 * part.max())
    if game.net in POINTS:
        # Only the part with the points: a big white logo would count as the color.
        ends = [round(share * part.shape[1]) for share in POINTS[game.net]]
        there = np.zeros(part.shape[1], bool)
        there[slice(*ends)] = True
        counts &= there[::-1] if side else there
    ys, xs = np.nonzero(counts)
    shade, share = shades[ys, xs], part[ys, xs]
    ys, xs = ys - down, xs - across
    inside = (shade > 25) & (ys >= 0) & (xs >= 0)
    inside &= (ys < real.shape[0]) & (xs < real.shape[1])
    shade, share = shade[inside, None], share[inside, None]
    # Where the bar is only partly in the team's color, the rest is taken off first.
    colored = real[ys[inside], xs[inside]]
    # So is the field where it shows through, as it does through ours as well.
    body = bars.BARS[nd.STYLES[game.net]].body
    colored = (colored - (1 - body) * np.array(FIELD)) / body - shade * (1 - share)
    colors = colored * bars.PLAIN_SHADE / (shade * share)
    return to_color(find_common(colors, (shade * share).ravel()))


def measure_top(game: nd.Game, side: int) -> Color:
    """Return a team's color on the world feed: as it is in the middle of the upper half.

    The upper half of that bar is light and the lower one dark.
    """
    real = np.asarray(game.real(), float)
    _, teams, across, down = plate(game.net, None)
    ys, xs = np.nonzero(teams[side] > 0.97)
    top, height = ys.min() - down, np.ptp(ys) + 1
    rows = slice(top + round(0.17 * height), top + round(0.29 * height))
    # Without the logo, which is at the left. The texts are white: the darker half is the bar.
    columns = slice((xs.min() + xs.max()) // 2 - across, xs.max() - across)
    colors = real[rows, columns].reshape(-1, 3)
    darker = np.argsort(colors.sum(axis=1))[: len(colors) // 2]
    return to_color(np.median(colors[darker], axis=0))


def to_color(found: np.ndarray) -> Color:
    red, green, blue = found.round().clip(0, 255)
    return int(red), int(green), int(blue)


# A color found, and the week it is from.
Found = tuple[Color, int]
NETWORKS = "cnpxfew"


def all_games() -> list[nd.Game]:
    """Return every game with a real cut-out, each once for each side that has the ball."""
    lines = (line.split() for line in MORE.strip().splitlines())
    more = [nd.Game(f"{file} 0 0 1 15:00 3 3 1 10 40 {ball}") for file, ball in lines]
    wanted = {}
    for game in [*nd.all_games(), *nd.all_states(), *more]:
        folders = nd.NO_DOWN_REAL, nd.MORE_REAL, nd.HERE / "real"
        # What is above the bar on a two-point play moves it down.
        if game.above or not any((f / f"{game.file}.png").exists() for f in folders):
            continue
        if game.net == "f" and game.display.down is None:
            continue
        key = game.net, game.week, game.home, game.display.away_has_ball
        wanted.setdefault(key, game)
    return list(wanted.values())


def from_lab(lab: np.ndarray) -> Color:
    y = (lab[0] + 16) / 116
    roots = np.array([y + lab[1] / 500, y, y - lab[2] / 200])
    xyz = np.where(roots**3 > 0.008856, roots**3, (roots - 16 / 116) / 7.787)
    linear = np.linalg.solve(XYZ, xyz).clip(0, 1)
    shares = np.where(
        linear <= 0.0031308, linear * 12.92, 1.055 * linear ** (1 / 2.4) - 0.055
    )
    return to_color(shares * 255)


def far(one: np.ndarray, other: np.ndarray) -> float:
    """Return how different two colors look: 0 is the same, above 40 is another color."""
    return float(np.linalg.norm(one - other))


def is_white(color: Color) -> bool:
    """Tell whether a network just had the team in white or light gray."""
    return min(color) > 150 and max(color) - min(color) < 60


def find_colors() -> dict[tuple[str, str], list[Found]]:
    """Return every color measured of a team on a network, by network and team."""
    found: dict[tuple[str, str], list[Found]] = {}
    throwbacks = nd.throwbacks()
    for game in all_games():
        for side, team in enumerate((game.away, game.home)):
            if game.net == "f" and game.display.away_has_ball == bool(side):
                continue
            if f"{game.net} {game.week} {team}" in throwbacks:
                continue
            color = (measure_top if game.net == "w" else measure)(game, side)
            entry = color, game.week
            found.setdefault((game.net, team.lower()), []).append(entry)
    return found


def pick(entries: list[Found], team: str) -> Color:
    """Return the color to show: of several, the one most like the team's official color."""
    official = to_lab(NFL_MODERN_COLORS[team].primary)
    colors = [color for color, _ in entries]
    return min(colors, key=lambda color: (is_white(color), far(to_lab(color), official)))


# Two colors that are less far apart than this are one color, seen in two games.
SAME = 22


def sharpen(color: Color, pairs: list[tuple[np.ndarray, np.ndarray]]) -> Color:
    """Return what a color of a small preview picture is on the real bar.

    pairs has the colors that are known in both, the one in the preview first. What they
    differ by is added, and those most like this color count most. Tried on each of the
    known ones without itself, half of them are off by 3 or less, and none by over 12.
    """
    start, moves, weight = to_lab(color), np.zeros(3), 0.05
    for preview, real in pairs:
        near = np.exp(-(far(start, preview) ** 2) / (2 * 12**2))
        moves, weight = moves + near * (real - preview), weight + near
    return from_lab(start + moves / weight)


# One color that CBS had for a team, and the weeks of the games it had it in.
Group = tuple[Color, list[int]]


def group_cbs_games(
    found: dict[tuple[str, str], list[Found]],
) -> tuple[dict[str, list[Group]], dict[str, list[Found]]]:
    """Return every color of each team on CBS with its games, and its throwback games.

    The one used most is first: the team's color there. The next one is its alternate. Of
    two that were used as often, the one more like the team's official color, or its
    official alternate, is first. Games with a throwback are not among them.
    """
    throwbacks = nd.throwbacks()
    previews: dict[str, list[Found]] = {}
    worn: dict[str, list[Found]] = {}
    for line in CBS_GAMES.strip().splitlines():
        week, *teams = line.split()
        for name, numbers in zip(teams[::2], teams[1::2], strict=True):
            red, green, blue = map(int, numbers.split(","))
            into = worn if f"c {week} {name}" in throwbacks else previews
            into.setdefault(name.lower(), []).append(((red, green, blue), int(week)))
    real = {
        (team, week): color
        for (net, team), entries in found.items()
        if net == "c"
        for color, week in entries
    }
    pairs = [
        (to_lab(color), to_lab(real[team, week]))
        for team, entries in previews.items()
        for color, week in entries
        if (team, week) in real
    ]
    result = {}
    for team, entries in previews.items():
        groups: list[list[Found]] = []
        for color, week in entries:
            for group in groups:
                if far(to_lab(color), to_lab(group[0][0])) < SAME:
                    group.append((color, week))
                    break
            else:
                groups.append([(color, week)])
        counted = []
        for group in groups:
            # One measured on a real cut-out is better than any preview.
            exact = [(real[team, week], week) for _, week in group if (team, week) in real]
            middle = sorted((color for color, _ in group), key=sum)[len(group) // 2]
            color = pick(exact, team) if exact else sharpen(middle, pairs)
            counted.append((color, [week for _, week in group]))
        official = NFL_MODERN_COLORS[team]
        for place, like in enumerate((official.primary, official.alternate)):
            counted[place:] = sorted(
                counted[place:],
                key=lambda entry: (-len(entry[1]), far(to_lab(entry[0]), to_lab(like))),
            )
        result[team] = counted
    sharp = {
        team: [(sharpen(color, pairs), week) for color, week in entries]
        for team, entries in worn.items()
    }
    return result, sharp


def find_cbs_colors(
    found: dict[tuple[str, str], list[Found]],
) -> dict[str, list[tuple[Color, int]]]:
    """Return every color of each team on CBS, and in how many games it had it."""
    return {
        team: [(color, len(weeks)) for color, weeks in groups]
        for team, groups in group_cbs_games(found)[0].items()
    }


# ESPN has its dark teams in their second color: the Bears, Raiders, Steelers and Texans.
SECOND = {("e", "browns")}


def guess(known: dict[tuple[str, str], Color], net: str, team: str) -> Color:
    """Return the color that a network would likely have for a team it did not show.

    It starts from the team's official color, and from its color on each other network. To
    each it adds how this network differs there for the teams of a similar color, and takes
    the average. For the teams that are known, half of the guesses are off by 7 or less.
    """
    official = {
        name: [to_lab(color) for color in pair] for name, pair in NFL_MODERN_COLORS.items()
    }
    # Each color by network and team, with its team's official one that it is nearest to:
    # only those of the same kind are compared. "official" counts as a network.
    colors = {}
    for (where, name), color in known.items():
        lab = to_lab(color)
        kind = int(far(lab, official[name][1]) < far(lab, official[name][0]))
        if not is_white(color):
            colors[where, name, kind] = lab
    for name, pair in official.items():
        colors |= {("official", name, kind): lab for kind, lab in enumerate(pair)}
    kind = int((net, team) in SECOND)
    guesses = []
    for where in ["official", *NETWORKS.replace(net, "")]:
        if (where, team, kind) not in colors:
            continue
        start, moves, weight = colors[where, team, kind], np.zeros(3), 1.0
        for other in NFL_MODERN_COLORS:
            for its in (0, 1):
                here, there = colors.get((net, other, its)), colors.get((where, other, its))
                if here is not None and there is not None:
                    near = np.exp(-(far(start, there) ** 2) / (2 * 15**2))
                    moves, weight = moves + near * (here - there), weight + near
        guesses.append(start + moves / weight)
    return from_lab(np.mean(guesses, axis=0))


NAME, WIDE, HIGH, GAP, SPACE, TOP = 150, 108, 62, 8, 14, 340
BACK, TITLE, NOTE = (44, 48, 58), (215, 220, 230), (200, 205, 215)
# The columns of the networks that have more than the team's color.
COLUMNS = {
    "c": ("Color", "Second", "Down on it"),
    "n": ("Top", "Foot", "Down", "Record"),
    "p": ("Color", "At the logo", "Down, record"),
    "e": ("Color", "Down's box"),
}
KEY = (
    ("Color", "the network's own of 2026 for the team, from its real score bug without throwback games. Texts are in the network's white where no column says otherwise"),
    ("Guess", "no normal game seen there through week 16: worked out from the official color and the other networks"),
    ("Same", "the color itself"),
    ("CBS", "the color it used most, and the second one, for when the two teams are too alike, and for the Bengals and the Browns at home; each with its number of games. White is one light gray for all"),
    ("Backup", "CBS showed the team in one color only, so its second color is the team's official one"),
    ("NBC", "a dark color gets much brighter toward the foot of the bar, a light one hardly changes. The texts are a white with some of the foot's color, least in the name, then in the points, the down and the record"),
    ("White", "the name, the record and the down are dark on NBC's white, which turns into the color at its edge here beside the score, where the points stay white"),
    ("Prime", "what is behind the logo, and what the down and the record are written in, on their light ground"),
    ("World", "the color in the middle of the upper half. Gray: the feed had the team in gray, with white texts"),
)  # fmt: skip


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    name = "segoeuib.ttf" if bold else "segoeui.ttf"
    return ImageFont.truetype(f"C:/Windows/Fonts/{name}", size)


def ink_on(color: Color) -> Color:
    light = color[0] * 0.3 + color[1] * 0.59 + color[2] * 0.11 > 130
    return (20, 20, 20) if light else (235, 235, 235)


class Cell(NamedTuple):
    """One field of the sheet: a color, or a text in its color on a team's color."""

    color: Color
    note: str = ""
    # The text, and the color it is written in, whose numbers then count.
    words: str = ""
    ink: Color = (0, 0, 0)
    # The dark color that NBC's white turns into.
    end: Color | None = None


def draw_cell(draw: ImageDraw.ImageDraw, x: int, y: int, cell: Cell) -> None:
    draw.rectangle((x, y, x + WIDE - 1, y + HIGH - 1), fill=cell.color)
    ink = cell.ink if cell.words else ink_on(cell.color)
    if cell.words:
        draw.text(
            (x + WIDE / 2, y + 22), cell.words, font=font(20, True), fill=ink, anchor="mm"
        )
    if cell.note != "same":
        numbers = "{}, {}, {}".format(*(ink if cell.words else cell.color))
        place = x + WIDE - 6, y + HIGH - 6
        draw.text(place, numbers, font=font(14), fill=ink, anchor="rs")
    draw.text((x + 6, y + 4), cell.note, font=font(13), fill=ink)
    if cell.end is not None:
        draw.rectangle((x + WIDE - 20, y, x + WIDE - 1, y + 36), fill=cell.end)


def measure_all(
    found: dict[tuple[str, str], list[Found]],
) -> dict[tuple[str, str], list[tuple[Color, str]]]:
    """Return the colors to type in, by network and team, each with a note.

    On CBS the second is the alternate, if it has one.
    """
    # A white side says nothing about the team's color on other networks.
    known = {
        (net, team): pick(entries, team)
        for (net, team), entries in found.items()
        if net != "n" or team not in NBC_WHITES
    }
    measured = {}
    for team, counted in find_cbs_colors(found).items():
        total = sum(count for _, count in counted)
        measured["c", team] = [
            (CBS_WHITE, f"white, {count} of {total}")
            if is_white(color)
            else (color, f"{count} of {total}")
            for color, count in counted[:2]
        ]
    for net in NETWORKS.replace("c", ""):
        for team in NFL_MODERN_COLORS:
            if net == "n" and team in NBC_WHITES:
                continue
            color = known.get((net, team))
            note = "gray" if color and is_white(color) else "" if color else "guess"
            measured[net, team] = [(color or guess(known, net, team), note)]
    return measured


def own_team(name: str) -> Team:
    """Return the team with this nickname, in the city where its modern logo fits."""
    city = next(each for each in nd.CITIES if each.lower() == name)
    return find_team(nd.CITIES[city], name)


def second_of(team: Team) -> Color:
    """Return what CBS, and ours, changes the team's color to."""
    return _find_alternate(team) or _find_backup(team)


def banner() -> Color:
    """Return the light ground that Prime has the down on."""
    there = np.asarray(Image.open(PICTURES / "prime.png").convert("RGB"))
    x, y = (round(each) for each in bars.BARS["prime"].down.middle)
    red, green, blue = np.median(there[y - 8 : y + 8, x - 60 : x + 60], axis=(0, 1))
    return int(red), int(green), int(blue)


def find_cells(
    measured: dict[tuple[str, str], list[tuple[Color, str]]],
) -> dict[tuple[str, str], list[Cell]]:
    """Return what the code has, by network and team: a cell for each column.

    A note is left out where the code has another color than the one that was measured.
    """

    def note(net: str, team: str, place: int, color: Color) -> str:
        there = measured[net, team]
        if place >= len(there):
            return ""
        was, words = there[place]
        if max(abs(a - b) for a, b in zip(color, was, strict=True)) <= 2:
            return words
        print(f"{nd.STYLES[net]:8}{team:12}{color} in the code, measured {was}")
        return ""

    def same_or(paint: Paint, other: Color | None) -> Cell:
        return Cell(paint.color, "same") if other is None else Cell(other)

    cells = {}
    ground = banner()
    for net in NETWORKS:
        plate = nd.STYLES[net]
        white = bars.BARS[plate].white
        for name in NFL_MODERN_COLORS:
            team = own_team(name)
            paint = _paint_team(plate, team, "modern")
            if paint.white is not None:
                top, ink = paint.white, paint.white.ink
                cells[net, name] = [
                    Cell(top.top, "white", end=top.end),
                    Cell(top.foot),
                    Cell(top.box_top, words="2ND & 7", ink=ink),
                    Cell(top.top, words="10-3", ink=ink),
                ]
                continue
            row = [Cell(paint.color, note(net, name, 0, paint.color))]
            match net:
                case "c":
                    second = second_of(team)
                    has_one = name in CBS_ALTERNATES
                    words = note(net, name, 1, second) if has_one else "backup"
                    ink = _paint("cbs", second).down_ink or white
                    row += [Cell(second, words), Cell(second, words="2ND & 7", ink=ink)]
                case "n":
                    row += [
                        Cell(paint.glow),
                        Cell(paint.color, words="2ND & 7", ink=paint.down_ink),
                        Cell(paint.color, words="10-3", ink=paint.record_ink),
                    ]
                case "p":
                    row += [
                        same_or(paint, paint.panel),
                        Cell(ground, words="2ND & 7", ink=paint.down_ink),
                    ]
                case "e":
                    row.append(same_or(paint, paint.box))
            cells[net, name] = row
    return cells


def draw_sheet(found: dict[tuple[str, str], list[Found]]) -> Image.Image:
    """Draw a row for each team and a group of columns for each network."""
    starts, x = {}, 20 + NAME
    for net in NETWORKS:
        starts[net] = x
        x += WIDE * len(COLUMNS.get(net, ("Color",))) + SPACE
    teams = sorted(NFL_MODERN_COLORS)
    size = x + 6, TOP + len(teams) * (HIGH + GAP) + 12
    sheet = Image.new("RGB", size, BACK)
    draw = ImageDraw.Draw(sheet)
    draw.text((20, 12), "Network colors: modern logos", font=font(32, True), fill="white")
    for row, (word, note) in enumerate(KEY):
        draw.text((20, 64 + 22 * row), f"{word}:", font=font(15, True), fill=TITLE)
        draw.text((100, 64 + 22 * row), note, font=font(15), fill=NOTE)
    for net, x in starts.items():
        title = nd.TITLES[nd.STYLES[net]]
        draw.text((x + 3, TOP - 56), title, font=font(20, True), fill=TITLE)
        for number, words in enumerate(COLUMNS.get(net, ("Color",))):
            place = x + 3 + number * WIDE, TOP - 27
            draw.text(place, words, font=font(16, True), fill=TITLE)
    cells = find_cells(measure_all(found))
    for row, team in enumerate(teams):
        y = TOP + row * (HIGH + GAP)
        place = 20, y + HIGH / 2
        draw.text(place, team.capitalize(), font=font(21, True), fill="white", anchor="lm")
        for net, x in starts.items():
            for number, cell in enumerate(cells[net, team]):
                draw_cell(draw, x + number * WIDE, y, cell)
    return sheet


def draw_cbs_games(found: dict[tuple[str, str], list[Found]]) -> Image.Image:
    """Draw every game of CBS by team, beside the two colors that ours has."""
    groups, throwbacks = group_cbs_games(found)
    teams = sorted(groups)
    wide, high, step, games_at, top = 75, 47, 60, 400, 176
    most = max(
        sum(len(weeks) for _, weeks in groups[team]) + len(throwbacks.get(team, ()))
        for team in teams
    )
    said_at = games_at + most * (wide + 3) + 20
    sheet = Image.new("RGB", (said_at + 130, top + len(teams) * step + 10), BACK)
    draw = ImageDraw.Draw(sheet)
    title = "CBS in 2026: every game's color, by team"
    draw.text((20, 12), title, font=font(30, True), fill="white")
    for row, words in enumerate(
        (
            "90 games, weeks 1 to 16. The color used most comes first. TB: throwback uniform, not counted.",
            "Measured on the real score bug where the tools have it, and else worked out from YouTube's small previews.",
            "Ours: the color it usually has, and the second one it changes to if the two teams are too alike. The Bengals and the Browns have that at home.",
        )
    ):
        draw.text((20, 58 + 22 * row), words, font=font(15), fill=NOTE)
    for x, words in (
        (190, "Ours"),
        (190 + wide + 3, "Second"),
        (games_at, "Each game, with its week"),
        (said_at, "Used most"),
    ):
        draw.text((x, top - 29), words, font=font(16, True), fill=TITLE)

    def draw_game(x: int, y: int, color: Color, words: str = "") -> None:
        draw.rectangle((x, y, x + wide - 1, y + high - 1), fill=color)
        draw.text((x + 5, y + 3), words, font=font(14, True), fill=ink_on(color))

    for row, name in enumerate(teams):
        y = top + row * step
        team = own_team(name)
        place = 20, y + high / 2
        draw.text(place, name.capitalize(), font=font(19, True), fill="white", anchor="lm")
        draw_game(190, y, _paint_team("cbs", team, "modern").color)
        words = "" if name in CBS_ALTERNATES else "backup"
        draw_game(190 + wide + 3, y, second_of(team), words)
        games = [(color, str(week)) for color, weeks in groups[name] for week in weeks]
        games += [(color, f"{week} TB") for color, week in throwbacks.get(name, ())]
        for number, (color, words) in enumerate(games):
            draw_game(games_at + number * (wide + 3), y, color, words)
        counts = [len(weeks) for _, weeks in groups[name]]
        said = f"{counts[0]} of {sum(counts)}"
        if counts[1:2] == counts[:1]:
            said = f"tie, {counts[0]} to {counts[1]}"
        place = said_at, y + high / 2
        draw.text(place, said, font=font(16, True), fill=NOTE, anchor="lm")
    return sheet


def main() -> None:
    found = find_colors()
    for (net, team), entries in sorted(found.items()):
        for color, week in sorted(entries, key=lambda entry: entry[1]):
            print(f"{nd.STYLES[net]:8}{team:12}week {week:<4}{color}")
    for team, counted in sorted(find_cbs_colors(found).items()):
        print(f"cbs     {team:12}all games {counted}")
    nd.OUT.mkdir(parents=True, exist_ok=True)
    draw_sheet(found).save(nd.OUT / "network-colors.png")
    draw_cbs_games(found).save(nd.OUT / "cbs-every-game.png")


if __name__ == "__main__":
    main()
