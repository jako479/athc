"""Every team on one broadcast, with helmets, 1998 logos and modern logos.

Usage: uv run python tools/scorebug/score_teams.py NETWORK OUT.png tools/scorebug/inputs/field.png

Adapted copy of the 2026-12-23 teamsall.py: a team now has a color for each kind of logo,
so each one is found by today's find_team, and the names come from the two lists that
together have every team. On CBS every team has its usual color, whoever the other one is,
and one more column has the color that a team changes to if the two are too alike.
"""

import sys
from PIL import Image, ImageDraw, ImageFont
from athc.scorebug import bars, colors, teams
from athc.scorebug.display import Display

NET, OUT = sys.argv[1:3]
TITLE = {
    "cbs": "CBS",
    "fox": "FOX",
    "nbc": "NBC",
    "espn": "ESPN",
    "prime": "Prime",
    "netflix": "Netflix",
    "world": "World",
}[NET]
cities = {}
real_find = bars.find_team
for city, (short, *here) in teams.CITIES.items():
    for t in here:
        if (city, t) == ("Baltimore", "colts"):
            continue  # they have been in Indianapolis for long
        if (
            t not in cities
            or (city, t) not in teams.MOVED_AWAY
            and not cities[t].has_modern_logo
        ):
            cities[t] = real_find(city, t)
bars.find_team = lambda c, n="": cities.get(c) or real_find(c, n)
B = bars.BARS[NET]
names = sorted(teams.NFL_CLASSIC_COLORS | teams.NFL_MODERN_COLORS)
f = lambda n: ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", n)
W = 860 if NET == "world" else 640
assert len(names) == 34 and all(n in cities and cities[n].name == n for n in names), (
    names
)


def draw(a, b, art, ball):
    display = Display(
        a, 24, b, 17, 3, 527, 3, 2, 2, 7, 12, ball, away_record="11-2", home_record="8-4-1"
    )
    return bars.draw_bar(B, display, W, art)


def paint_usual(plate, away, home, art):
    """Every team in its usual color, also where CBS would change one of the two."""
    return tuple(colors._paint_team(plate, team, art) for team in (away, home))


def paint_other(plate, away, home, art):
    """Every team in the color that CBS, and ours, changes it to."""
    others = (colors._find_alternate(t) or colors._find_backup(t) for t in (away, home))
    return tuple(colors._paint(plate, color) for color in others)


KINDS = [
    ("helmet", "Helmets", paint_usual),
    ("classic", "1998 logos", paint_usual),
    ("modern", "Modern logos", paint_usual),
]
if NET == "cbs":
    KINDS.append(("modern", "Modern logos, second color", paint_other))
h = draw("bears", "bills", "helmet", True).height
Z = W / B.width
M = 7
F = Image.open(sys.argv[3]).convert("RGB")
x0, x1, y1 = (
    B.center_x - B.width / 2 - M,
    B.center_x + B.width / 2 + M,
    min(B.bottom + M / 2, 480),
)
y0 = B.bottom - h / Z - M
field = F.crop((round(x0), round(y0), round(x1), round(y1))).resize(
    (round((x1 - x0) * Z), round((y1 - y0) * Z)), Image.LANCZOS
)
FW, FH = field.size
ROW = FH + 34
HEAD = 100
out = Image.new("RGB", (len(KINDS) * (FW + 18) + 18, HEAD + 17 * ROW + 6), (24, 27, 34))
g = ImageDraw.Draw(out)
g.text((18, 8), TITLE, font=f(38), fill="white")
if NET == "cbs":
    note = "The second color is for when the two teams are too alike: then one of them changes to it. The Bengals and the Browns have it at home"
    g.text((110, 22), note, font=f(20), fill=(160, 170, 185))
for c, (art, title, paint) in enumerate(KINDS):
    bars.paint_teams = paint
    x = 18 + c * (FW + 18)
    g.text((x + FW // 2, 52), title, font=f(28), fill="white", anchor="ma")
    for r in range(17):
        a, b = names[2 * r], names[2 * r + 1]
        p = draw(a, b, art, r % 2 == 0)
        y = HEAD + r * ROW
        out.paste(field, (x, y))
        out.paste(
            p,
            (
                x + round((B.center_x - B.width / 2 - round(x0)) * Z),
                y + round((B.bottom - round(y0)) * Z) - h,
            ),
            p,
        )
        g.text((x + 4, y + FH + 3), a.capitalize(), font=f(17), fill=(200, 208, 220))
        g.text(
            (x + FW - 4, y + FH + 3),
            b.capitalize(),
            font=f(17),
            fill=(200, 208, 220),
            anchor="ra",
        )
out.save(OUT)
print(NET, out.size)
