"""The network sheet, docs/images/scorebug/network-colors.png: every team's color on each
network's real score bug of 2026.

Usage: uv run python tools/scorebug/network_colors.py NETS OVERTIME NO_DOWN OUT

NETS, OVERTIME and NO_DOWN are the folders of real cut-outs, as for network_documents.py.
It measures the colors on them, prints them, and writes network-colors.png into OUT.
redraw.py runs it.

A measured color is the one to give a team for our bar to look like the real one: each
pixel of the real bar is divided by the shade that our bar has there, and the color that
most of them agree on counts. So logos, points and texts do not matter. On the world feed
it is the color as it is seen in the middle of the upper half, which is lighter than the
lower one. A team that a network did not show gets a guess: see guess.
"""

from functools import cache
from pathlib import Path

import network_documents as nd
import numpy as np
from athc.scorebug import bars
from athc.scorebug.teams import CBS_COLORS, NFL_MODERN_COLORS, Color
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
# The games in which a team wore a throwback, which are left out: network, week, team. The
# world feed is not here, as it kept the usual look. From
# https://www.colorwaysports.com/stories/nfl-teams-record-in-throwback-uniforms-2026
THROWBACKS = """
c 1 Vikings
c 3 Jaguars
c 4 Giants
c 5 Patriots
c 7 Jets
c 13 Buccaneers
c 13 Falcons
c 14 Dolphins
n 7 Seahawks
n 13 Steelers
n 14 Packers
p 6 Broncos
p 6 Seahawks
p 10 Giants
p 13 Rams
p 14 Patriots
p 15 49ers
p 16 Eagles
f 7 Falcons
f 9 Eagles
f 9 Giants
f 10 49ers
f 12 Cowboys
f 13 Bears
f 13 Giants
e 2 Rams
e 13 Seahawks
e 14 Jaguars
"""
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
    colored = real[ys[inside], xs[inside]] - shade * (1 - share)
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


# From sRGB to XYZ, in shares of its white.
XYZ = np.array(
    [[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]]
) / [[0.9505], [1.0], [1.089]]


def to_lab(color: Color) -> np.ndarray:
    """Return the color in CIELAB, where equal distances look equally different."""
    shares = np.array(color) / 255
    linear = np.where(
        shares <= 0.04045, shares / 12.92, ((shares + 0.055) / 1.055) ** 2.4
    )
    xyz = XYZ @ linear
    x, y, z = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.array([116 * y - 16, 500 * (x - y), 200 * (y - z)])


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
    throwbacks = set(THROWBACKS.strip().splitlines())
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
    """Return the color to show: of several, the one most like the team's official color.

    A network goes by the uniform of the day, so a team can have more than one.
    """
    official = to_lab(NFL_MODERN_COLORS[team].primary)
    colors = [color for color, _ in entries]
    return min(colors, key=lambda color: (is_white(color), far(to_lab(color), official)))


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


NAME, WIDE, HIGH, GAP, SPACE, TOP = 150, 118, 62, 8, 14, 230
BACK, TITLE, NOTE = (44, 48, 58), (215, 220, 230), (200, 205, 215)
KEY = (
    ("Modern", "the network's color for the team in 2026, measured on its real score bug; throwback games are left out"),
    ("White", "the network only had the team in white"),
    ("In the code", "our own list for CBS, CBS_COLORS, chosen by hand"),
    ("World", "the color in the middle of the upper half"),
    ("Guess", "no normal game seen there through week 16: worked out from the official color and the other networks"),
)  # fmt: skip


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    name = "segoeuib.ttf" if bold else "segoeui.ttf"
    return ImageFont.truetype(f"C:/Windows/Fonts/{name}", size)


def draw_cell(
    draw: ImageDraw.ImageDraw, x: int, y: int, color: Color, words: str = ""
) -> None:
    draw.rectangle((x, y, x + WIDE - 1, y + HIGH - 1), fill=color)
    light = color[0] * 0.3 + color[1] * 0.59 + color[2] * 0.11 > 130
    ink = (20, 20, 20) if light else (235, 235, 235)
    numbers = "{}, {}, {}".format(*color)
    draw.text((x + WIDE - 6, y + HIGH - 6), numbers, font=font(14), fill=ink, anchor="rs")
    draw.text((x + 6, y + 4), words, font=font(13), fill=ink)


def draw_sheet(found: dict[tuple[str, str], list[Found]]) -> Image.Image:
    """Draw a row for each team and a group of columns for each network."""
    # Each column: how far in it is, its words and its network.
    columns: list[tuple[int, str, str]] = []
    heads, x = [], 20 + NAME
    for net in NETWORKS:
        heads.append((x, nd.TITLES[nd.STYLES[net]]))
        for words in ["In the code"] * (net == "c") + ["Modern"]:
            columns.append((x, words, net))
            x += WIDE
        x += SPACE
    teams = sorted(NFL_MODERN_COLORS)
    size = x + 6, TOP + len(teams) * (HIGH + GAP) + 12
    sheet = Image.new("RGB", size, BACK)
    draw = ImageDraw.Draw(sheet)
    draw.text((20, 12), "Network colors", font=font(32, True), fill="white")
    for row, (word, note) in enumerate(KEY):
        draw.text((20, 60 + 22 * row), f"{word}:", font=font(15, True), fill=TITLE)
        draw.text((120, 60 + 22 * row), note, font=font(15), fill=NOTE)
    for x, title in heads:
        draw.text((x + 3, TOP - 56), title, font=font(20, True), fill=TITLE)
    for x, words, _ in columns:
        draw.text((x + 3, TOP - 27), words, font=font(16, True), fill=TITLE)
    known = {(net, team): pick(entries, team) for (net, team), entries in found.items()}
    for row, team in enumerate(teams):
        y = TOP + row * (HIGH + GAP)
        place = 20, y + HIGH / 2
        draw.text(place, team.capitalize(), font=font(21, True), fill="white", anchor="lm")
        for x, words, net in columns:
            if words == "In the code":
                draw_cell(draw, x, y, CBS_COLORS[team])
            elif color := known.get((net, team)):
                draw_cell(draw, x, y, color, "white" * is_white(color))
            else:
                draw_cell(draw, x, y, guess(known, net, team), "guess")
    return sheet


def main() -> None:
    found = find_colors()
    for (net, team), entries in sorted(found.items()):
        for color, week in sorted(entries, key=lambda entry: entry[1]):
            print(f"{nd.STYLES[net]:8}{team:12}week {week:<4}{color}")
    nd.OUT.mkdir(parents=True, exist_ok=True)
    draw_sheet(found).save(nd.OUT / "network-colors.png")


if __name__ == "__main__":
    main()
