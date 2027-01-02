"""Every team's modern logo on the left and on the right, each network's own beside ours.

Usage: uv run python tools/scorebug/modern_logos.py tools/scorebug/inputs/nets tools/scorebug/inputs/overtime/real tools/scorebug/inputs/nodown/real OUT

Writes OUT/modern-logos-<network>.png, which redraw.py saves as
docs/images/scorebug/2026/<network>/modern-logos.jpg. Ours are drawn with the scorebug's own code, so they
are where src/athc/scorebug/logos.py has them. After a change there, run redraw.py.
"""

import re
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from network_documents import CITIES, STYLES, TITLES, records

from athc.scorebug.bars import BARS, _open, bar_rows, draw_bar, paint_sides
from athc.scorebug.display import Display
from athc.scorebug.logos import LOGOS
from athc.scorebug.teams import CBS_ALTERNATES, CBS_DARK_AT_HOME, NETWORK_COLORS, Color

NETS, OVERTIME, NO_DOWN, OUT = map(Path, sys.argv[1:5])
# The picture that shows each team's logo best, on the left and on the right, or "-" where
# none was found. With a "*" the network shows another logo than ours there.
SEEN = """
49ers - c4Broncos@49ers_60 | bears c14Bears@Dolphins_60 - |
bengals c13Bengals@Browns_140 c8Titans@Bengals_60 | bills c13Bills@Patriots_60 c15Bears@Bills_140 |
broncos c15Broncos@Raiders_140 - | browns c15Browns@Giants_390 c13Bengals@Browns_140 |
buccaneers c16Buccaneers@Falcons_60 c2Browns@Buccaneers_140 |
cardinals c4Cardinals@Giants_140 c10Rams@Cardinals_60 | chargers c13Chargers@Buccaneers_60 - |
chiefs - c11Cardinals@Chiefs_60 | colts c15Colts@Titans_140 - |
commanders - c14Texans@Commanders_100 | cowboys c15Cowboys@Rams_100 c3Ravens@Cowboys_478 |
dolphins c7Dolphins@Jets_60 c14Bears@Dolphins_60 | eagles - c11Steelers@Eagles_60 |
falcons - c16Buccaneers@Falcons_60 | giants - c4Cardinals@Giants_140 |
jaguars c15Jaguars@Texans_230 c3Patriots@Jaguars_140 | jets c12Jets@Dolphins_100 c7Dolphins@Jets_60
| lions c13Lions@Falcons_60 - | packers c1Packers@Vikings_100 - |
panthers c13Panthers@Vikings_60 c14Saints@Panthers_275 |
patriots c3Patriots@Jaguars_140 c13Bills@Patriots_60 | raiders - c15Broncos@Raiders_140 |
rams c10Rams@Cardinals_60 c15Cowboys@Rams_100 | ravens c15Ravens@Steelers_100 - |
saints c14Saints@Panthers_275 - | seahawks c10Seahawks@Raiders_60 c4Chargers@Seahawks_60 |
steelers c11Steelers@Eagles_60 c15Ravens@Steelers_100 |
texans c14Texans@Commanders_100 c15Jaguars@Texans_230 |
titans c8Titans@Bengals_60 c15Colts@Titans_140 | vikings - c13Panthers@Vikings_60
49ers f1049ers@Cowboys_798 f9Raiders@49ers_390 | bears f5Bears@Packers_185 f13Jaguars@Bears_330 |
bengals f15Bengals@Panthers_100 f14Chiefs@Bengals_185 | bills - f3Chargers@Bills_140 |
broncos - f13Dolphins@Broncos_100 | browns - f10Texans@Browns_100 |
buccaneers f14Buccaneers@Ravens_275 f15Saints@Buccaneers_60 | cardinals - f15Jets@Cardinals_100 |
chargers f3Chargers@Bills_140 - | chiefs f14Chiefs@Bengals_185 - | colts - f9Cowboys@Colts_60 |
commanders - f15Falcons@Commanders_36 | cowboys f9Cowboys@Colts_60 f12Eagles@Cowboys_275 |
dolphins f15Dolphins@Packers_140 - | eagles f12Eagles@Cowboys_275 f15Seahawks@Eagles_230 |
falcons f1Falcons@Steelers_60 - | giants f12Giants@Colts_100 - | jaguars f13Jaguars@Bears_330 - |
jets *f15Jets@Cardinals_100 *f2Packers@Jets_9101 | lions - f10Patriots@Lions_275 |
packers f2Packers@Jets_9101 f15Dolphins@Packers_140 | panthers - f15Bengals@Panthers_100 |
patriots f10Patriots@Lions_275 - | raiders f9Raiders@49ers_60 - | rams f14Rams@49ers_275 - |
ravens - f14Buccaneers@Ravens_275 | saints f15Saints@Buccaneers_60 - |
seahawks f15Seahawks@Eagles_230 - | steelers - f1Falcons@Steelers_60 | texans f10Texans@Browns_230 -
| titans f14Titans@Lions_330 - | vikings - f12Falcons@Vikings_390
49ers - n11Vikings@49ers_275 | bears - n9Buccaneers@Bears_60 | bengals - n10Steelers@Bengals_60 |
bills n14Bills@Packers_275 n12Chiefs@Bills_60 | broncos - n3Rams@Broncos_100 |
browns - n12Raiders@Browns_60 | buccaneers n9Buccaneers@Bears_60 - |
chiefs n7Chiefs@Seahawks_60 n2Colts@Chiefs_140 | colts n2Colts@Chiefs_140 - |
commanders - n8Eagles@Commanders_100 | cowboys n1Cowboys@Giants_275 n16Jaguars@Cowboys_60 |
eagles n8Eagles@Commanders_100 - | falcons - n5Ravens@Falcons_275 | giants - n1Cowboys@Giants_585 |
jaguars n16Jaguars@Cowboys_60 - | lions n15Lions@Vikings_60 - | packers - n6Cowboys@Packers_60 |
panthers - n4Lions@Panthers_60 | patriots n1Patriots@Seahawks_100 - | raiders n12Raiders@Browns_60 -
| rams n3Rams@Broncos_100 - | ravens n5Ravens@Falcons_275 - | seahawks - n7Chiefs@Seahawks_60 |
steelers n10Steelers@Bengals_60 n13Texans@Steelers_60 | texans n13Texans@Steelers_60 - |
vikings n11Vikings@49ers_275 n15Lions@Vikings_60
49ers - e6Commanders@49ers_100 | bears e8Bears@Seahawks_140 e3Eagles@Bears_330 |
bengals e11Bengals@Commanders_60 - | bills e9Bills@Vikings_60 - | broncos e1Broncos@Chiefs_230 - |
buccaneers - e12Panthers@Buccaneers_100 | chargers e10Chargers@Ravens_275 - |
chiefs - e15Patriots@Chiefs_100 | colts e4Colts@Commanders_100 - |
commanders e6Commanders@49ers_100 e4Colts@Commanders_100 | cowboys e13Cowboys@Seahawks_100 - |
eagles e3Eagles@Bears_330 - | falcons e4Falcons@Saints_100 - | giants e2Giants@Rams_230 - |
jaguars - e6Texans@Jaguars_940 | lions - e16Giants@Lions_60 | panthers e12Panthers@Buccaneers_100 -
| patriots e15Patriots@Chiefs_100 - | raiders e0Raiders@Texans_140 - | rams - e2Giants@Rams_230 |
ravens - e10Chargers@Ravens_275 | saints - e4Falcons@Saints_100 | seahawks - e8Bears@Seahawks_140 |
steelers e14Steelers@Jaguars_60 - | texans e6Texans@Jaguars_275 e0Raiders@Texans_140 |
vikings - e9Bills@Vikings_60
49ers p1549ers@Chargers_185 - | bears - p7Patriots@Bears_100 | bills - p2Lions@Bills_60 |
broncos p12Broncos@Steelers_100 *p6Seahawks@Broncos_140 | browns - p4Steelers@Browns_60 |
buccaneers p5Buccaneers@Cowboys_60 - | chargers - p1549ers@Chargers_816 |
chiefs p13Chiefs@Rams_140 - | colts p11Colts@Texans_230 - | commanders p10Commanders@Giants_100 - |
cowboys - p5Buccaneers@Cowboys_60 | eagles - *p16Texans@Eagles_60 | falcons p3Falcons@Packers_100 -
| giants - *p10Commanders@Giants_100 | jaguars p9Jaguars@Ravens_140 - | lions p2Lions@Bills_60 - |
packers - p8Panthers@Packers_60 | panthers p8Panthers@Packers_60 - |
patriots p7Patriots@Bears_100 *p14Vikings@Patriots_60 | rams - p13Chiefs@Rams_140 |
ravens - p9Jaguars@Ravens_140 | seahawks *p6Seahawks@Broncos_140 - |
steelers p4Steelers@Browns_60 p12Broncos@Steelers_100 |
texans p16Texans@Eagles_60 *p11Colts@Texans_230 | vikings p14Vikings@Patriots_60 -
packers x12Packers@Rams_336 - | rams - x12Packers@Rams_100
49ers w1549ers@Chargers_185 - | bears - w9Buccaneers@Bears_230 |
bengals w15Bengals@Panthers_185 w12Saints@Bengals_185 | bills w13Bills@Patriots_185 - |
broncos w15Broncos@Raiders_100 w6Seahawks@Broncos_9103 | browns - w13Bengals@Browns_185 |
buccaneers w9Buccaneers@Bears_230 - | cardinals - w12Commanders@Cardinals_100 |
chargers - w1549ers@Chargers_185 | chiefs w10Chiefs@Falcons_230 w9Jets@Chiefs_85 |
colts w11Colts@Texans_230 - | commanders w12Commanders@Cardinals_100 w14Texans@Commanders_9000 |
cowboys w15Cowboys@Rams_100 - | dolphins - w8Patriots@Dolphins_140 | eagles - w15Seahawks@Eagles_100
| falcons - w10Chiefs@Falcons_130 | giants w14Giants@Seahawks_140 - | jaguars w15Jaguars@Texans_60 -
| jets w9Jets@Chiefs_85 - | lions w15Lions@Vikings_275 - | packers - w14Bills@Packers_140 |
panthers - w15Bengals@Panthers_185 | patriots w8Patriots@Dolphins_140 w13Bills@Patriots_185 |
raiders - w15Broncos@Raiders_100 | rams - w15Cowboys@Rams_100 |
ravens w5Ravens@Falcons_9104 w9Jaguars@Ravens_185 | saints w12Saints@Bengals_185 - |
seahawks w15Seahawks@Eagles_100 w14Giants@Seahawks_140 | steelers - w13Texans@Steelers_275 |
texans w13Texans@Steelers_275 w11Colts@Texans_230 | vikings - w15Lions@Vikings_275
"""
ANOTHER = {
    ("fox", "jets"): "the word in a green oval",
    ("prime", "broncos"): "the old D with the horse",
    ("prime", "eagles"): "the old flying eagle",
    ("prime", "giants"): "the word GIANTS",
    ("prime", "patriots"): "the old kneeling player",
    ("prime", "seahawks"): "the old one",
    ("prime", "texans"): "white and light blue, and smaller",
}
# The records in the games that are not in network_documents.py.
MORE_RECORDS = """
c10Rams@Cardinals 5-4 3-6 | c13Panthers@Vikings 6-5 8-3 | c14Bears@Dolphins 10-2 1-11
c16Buccaneers@Falcons 5-9 4-10 | c2Browns@Buccaneers 0-1 0-1 | c3Patriots@Jaguars 1-1 1-1
c4Cardinals@Giants 1-2 2-1 | c4Chargers@Seahawks 0-3 2-1 | c7Dolphins@Jets 0-5 2-4
c8Titans@Bengals 1-6 4-2 | f5Bears@Packers 3-1 2-2 | f9Cowboys@Colts 3-5 2-6
n12Chiefs@Bills 8-2 9-1 | n16Jaguars@Cowboys 10-4 5-9 | n6Cowboys@Packers 2-3 3-2
e16Giants@Lions 8-5-1 11-3 | e8Bears@Seahawks 5-2 4-3 | p16Texans@Eagles 5-9 4-10
"""
# The part of a bar with the logo on the left, in pixels of its plate.
ENDS = {
    "cbs": (-6, -4, 200, 120),
    "fox": (-4, 18, 250, 202),
    "nbc": (-4, 26, 300, 112),
    "espn": (-4, -4, 250, 110),
    "prime": (-4, -4, 200, 94),
    "netflix": (-6, -5, 215, 113),
    "world": (131, -4, 405, 78),
}
# Where the plate lies in the pictures of a network: how large, and how far from the left and
# from the top. Some of them were cut out a little aside.
MAPS = {
    "cbs": (1, 8.2, 5),
    "fox": (1, 4, 9.2),
    "nbc": (1, 4, 2.9),
    "espn": (1, 7.8, 7),
    "prime": (1, 17, 10),
    "netflix": (1, 6.9, 5),
    "world": (0.671, 5.45, 6.6),
}
ASIDE = {
    "c10Rams@Cardinals_60": (1, 8.2, 6),
    "c4Chargers@Seahawks_60": (1, 8.2, 6),
    "c15Broncos@Raiders_140": (1, 8.2, 6),
    "c13Lions@Falcons_60": (1, 8.2, 6),
    "f9Cowboys@Colts_60": (1, 4, 10.2),
    "f12Giants@Colts_100": (1, 4, 10.2),
    "p6Seahawks@Broncos_140": (1, 17, 9),
    "w15Jaguars@Texans_60": (0.671, 5.4, 3.9),
    "w1549ers@Chargers_185": (0.671, 5.4, 3.9),
    "w15Seahawks@Eagles_100": (0.671, 5.5, 3.9),
    "w14Giants@Seahawks_140": (0.671, 5.4, 3.9),
    "w13Bills@Patriots_185": (0.671, 5.5, 3.9),
    "w13Bengals@Browns_185": (0.671, 5.4, 3.9),
    "w15Bengals@Panthers_185": (0.671, 5.6, 4.8),
    "w15Broncos@Raiders_100": (0.671, 5.7, 0.9),
    "w5Ravens@Falcons_9104": (0.68, 0.1, 5.3),
    "w6Seahawks@Broncos_9103": (0.68, -0.9, 5.2),
    "w14Texans@Commanders_9000": (0.684, -5.3, 5.6),
}
# In the pictures without a down there are this many rows more above the bar.
ABOVE = 40
ZOOM = 2
BACK, LINE, GRASS = (24, 27, 34), (52, 57, 68), (70, 92, 58)
WHITE, GRAY, BLUE, GREEN = (240, 242, 246), (160, 170, 185), (120, 190, 255), (126, 224, 140)
GAP, BETWEEN, HEAD, ROW_HEAD, CAPTION = 16, 60, 110, 92, 44
SIDES = ("left", "right")


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", size)


def seen() -> dict[tuple[str, str, str], str]:
    """The real picture for each network, team and side."""
    found = {}
    for each in filter(None, re.split(r"[ |]*[|\n] *", SEEN)):
        team, *pictures = each.split()
        net = next(STYLES[p.lstrip("*")[0]] for p in pictures if p != "-")
        for side, picture in zip(SIDES, pictures):
            if picture != "-":
                found[net, team, side] = picture
    return found


def record_of(picture: str, side: str) -> str:
    """The team's record in this game, as the real bar shows it."""
    game = picture.rsplit("_", 1)[0]
    more = [each.split() for each in MORE_RECORDS.strip().replace("\n", " | ").split(" | ")]
    both = {name: {"away_record": a, "home_record": h} for name, a, h in more}
    values = both.get(game) or records(game)
    return values["away_record" if side == "left" else "home_record"]


def part_of(net: str, side: str) -> tuple[float, float, float, float]:
    """The part of the plate that is shown."""
    left, top, right, bottom = ENDS[net]
    if side == "left":
        return left, top, right, bottom
    if net == "world":
        # Its two teams stand in the same order, this much apart.
        return left + 355, top, right + 355, bottom
    width = _open(f"bars/{net}.png").width
    return width - right, top, width - left, bottom


def real(net: str, side: str, picture: str) -> Image.Image:
    places = [folder / f"{picture}.png" for folder in (NO_DOWN, NETS / "real", OVERTIME, NETS.parent / "extras")]
    place = next(each for each in places if each.exists())
    pixels = np.asarray(Image.open(place).convert("RGB"))
    scale, across, down = ASIDE.get(picture, MAPS[net])
    down += ABOVE if place.parent == NO_DOWN else 0
    left, top, right, bottom = part_of(net, side)
    step = scale / ZOOM
    matrix = np.array(
        [
            [step, 0, scale * left + across + step / 2 - 0.5],
            [0, step, scale * top + down + step / 2 - 0.5],
        ]
    )
    size = round((right - left) * ZOOM), round((bottom - top) * ZOOM)
    shown = cv2.warpAffine(
        pixels, matrix, size, flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderValue=LINE
    )
    return Image.fromarray(shown)


def ours(net: str, side: str, team: str, record: str, theirs: Image.Image | None) -> Image.Image:
    """Ours with this team on this side, and on CBS in the color most like theirs.

    Ours changes one of two teams on CBS that are too alike, so there a team has one of two
    colors, by the other team. Without one of theirs it is the usual one, or that at home.
    """
    if net != "cbs":
        return ours_against("Bears" if team != "bears" else "Lions", net, side, team, record)[0]
    drawn = {}
    for other in CITIES:
        if other.lower() != team:
            cell, color = ours_against(other, net, side, team, record, drawn)
            if cell is not None:
                drawn[color] = cell
    if theirs is None:
        dark = side == "right" and team in CBS_DARK_AT_HOME
        return drawn[CBS_ALTERNATES[team] if dark else NETWORK_COLORS["cbs"][team]]

    def differs(cell: Image.Image) -> float:
        # At the top beside the logo, where there is only the team's color.
        part = (40, 16, 380, 36)
        here, there = (np.asarray(each.crop(part), float) for each in (cell, theirs))
        return float(np.abs(np.median(here, axis=(0, 1)) - np.median(there, axis=(0, 1))).sum())

    return min(drawn.values(), key=differs)


def ours_against(other: str, net: str, side: str, team: str, record: str, drawn=()) -> tuple[Image.Image | None, Color]:
    """Ours against this other team, and the team's color there; no picture of one that is drawn."""
    name = next(each for each in CITIES if each.lower() == team)
    away, home = (name, other) if side == "left" else (other, name)
    display = Display(
        CITIES[away], 10, CITIES[home], 10, 1, 500, 3, 3, 1, 10, 20, side == "right",
        away_nickname=away.lower(), home_nickname=home.lower(),
        **{"away_record" if side == "left" else "home_record": record},
    )
    color = paint_sides(BARS[net], display, "modern")[SIDES.index(side)].color
    if color in drawn:
        return None, color
    bar = draw_bar(BARS[net], display, _open(f"bars/{net}.png").width * ZOOM, "modern")
    left, top, right, bottom = part_of(net, side)
    above = bar.height - bar_rows(BARS[net], bar.width)
    cell = Image.new("RGB", (round((right - left) * ZOOM), round((bottom - top) * ZOOM)), GRASS)
    cell.paste(bar, (round(-left * ZOOM), round(-top * ZOOM) - above), bar)
    return cell, color


def sheet(net: str) -> Image.Image:
    left, top, right, bottom = ENDS[net]
    wide, high = round((right - left) * ZOOM), round((bottom - top) * ZOOM)
    teams, pictures = sorted(LOGOS[net]), seen()
    half = len(teams) // 2
    block, step = 4 * wide + 3 * GAP + GAP, ROW_HEAD + high + CAPTION
    size = 3 * BETWEEN + 2 * block, HEAD + half * step + GAP
    image = Image.new("RGB", size, BACK)
    draw = ImageDraw.Draw(image)
    draw.text((BETWEEN, 18), f"{TITLES[net]}: every modern logo, left and right", font=font(54), fill=WHITE)
    for number, team in enumerate(teams):
        x = BETWEEN + number // half * (block + BETWEEN)
        y = HEAD + number % half * step
        draw.line((x, y, x + block, y), fill=LINE, width=3)
        draw.text((x, y + 6), team.capitalize(), font=font(36), fill=WHITE)
        for side in SIDES:
            picture = pictures.get((net, team, side), "")
            file = picture.lstrip("*")
            record = record_of(file, side) if file else "5-4"
            caption = ""
            if file:
                week, away, home = re.match(r"\w(\d+?)(49ers|[A-Z]\w*)@(\w+)_", file).groups()
                caption = f"{away} @ {home}, week {week}"
            if picture.startswith("*"):
                caption = f"another logo: {ANOTHER[net, team]}"
            for label, color in (("THEIRS", BLUE), ("OURS", GREEN)):
                draw.text((x, y + 54), f"{label}, {side}", font=font(28), fill=color)
                place = x, y + ROW_HEAD
                if label == "OURS":
                    image.paste(ours(net, side, team, record, real(net, side, file) if file else None), place)
                elif file:
                    image.paste(real(net, side, file), place)
                else:
                    draw.rectangle((*place, x + wide - 1, y + ROW_HEAD + high - 1), fill=LINE)
                    middle = x + wide // 2, y + ROW_HEAD + high // 2
                    draw.text(middle, "not seen", font=font(28), fill=GRAY, anchor="mm")
                if label == "THEIRS" and file:
                    draw.text((x, y + ROW_HEAD + high + 4), caption, font=font(24), fill=GRAY)
                x += wide + GAP
            x += GAP
    return image


if __name__ == "__main__":
    for net in LOGOS:
        image = sheet(net)
        image.save(OUT / f"modern-logos-{net}.png")
        print(net, image.size)
