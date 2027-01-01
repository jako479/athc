"""The team sheet, docs/images/scorebug/colors/team-colors.png: every team's colors, as the code
has them.

The four groups at the left are the four lists in src/athc/scorebug/teams.py, as they are
typed in. The Score bug groups are what find_team works out from them for the helmets and
the 1998 logos. So the sheet and the scorebug cannot disagree, and the sheet is drawn without
the game's files. The colors for the modern logos are on the network sheet, which
network_colors.py draws.

Usage: uv run python tools/scorebug/team_colors.py OUT

It writes team-colors.png into the folder OUT. redraw.py runs it.
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from athc.scorebug.teams import (
    CITIES,
    FBPRO_COLORS,
    FORMER_NAMES,
    NFL_CLASSIC_COLORS,
    NFL_MODERN_COLORS,
    PNFL_COLORS,
    find_team,
)

OUT = Path(sys.argv[1]) / "team-colors.png"
# The word over each group's second column.
SECOND_WORD = "Alternate"
home = {n: c for c, (_, *names) in CITIES.items() for n in names}

F = lambda size, bold=False: ImageFont.truetype(
    "C:/Windows/Fonts/" + ("segoeuib.ttf" if bold else "segoeui.ttf"), size
)
# chart10: a key under the title says where each group is from; the table moves down
# by its two lines.
KEY = (
    (
        ("FBPro NFL '98", "the NFL league file that came with the game, NFLPI97.LGE: dark jersey and its other uniform color"),
        ("PNFL 2049", "our league's file, PNFL.lge, read the same way"),
    ),
    (
        ("NFL Classic", "1998 colors: Primary from the uniform drawings, Secondary from TruColor's official records"),
        ("NFL Modern", "official colors today, Wikipedia (Secondary not all checked)"),
    ),
    (
        ("Score bug", "helmets from PNFL 2049, or from FBPro NFL '98 for a team outside the league; 1998 logos from NFL Classic"),
    ),
    (
        ("Modern logos", "each network has its own colors: see the sheet of the network colors. The Oilers have those of 1998"),
    ),
)  # fmt: skip
DOWN = 118
NAME, C, GAP, H, TOP = 150, 118, 44, 62, 128 + DOWN
half = NAME + 12 * C + 56
W = half + 40
im = Image.new("RGB", (W, TOP + 33 * (H + 8) + 16), (44, 48, 58))
d = ImageDraw.Draw(im)
d.text((20, 12), "Team colors: helmets and 1998 logos", font=F(32, True), fill="white")
for row, entries in enumerate(KEY):
    at = 20
    for name, source in entries:
        d.text((at, 60 + 24 * row), name + ":", font=F(15, True), fill=(215, 220, 230))
        at += d.textlength(name + ": ", font=F(15, True))
        d.text((at, 60 + 24 * row), source, font=F(15), fill=(200, 205, 215))
        at += d.textlength(source, font=F(15)) + 34
    assert at < W, at


def cell(x, y, c):
    d.rectangle((x, y, x + C - 1, y + H - 1), fill=c)
    light = c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11 > 130
    d.text(
        (x + C - 6, y + H - 6),
        "%d, %d, %d" % tuple(c),
        font=F(14),
        fill=(20, 20, 20) if light else (235, 235, 235),
        anchor="rs",
    )


# chart8: the groups in the order Official, PNFL, Game NFL, Score bug.
n, g, nc, o, u = (NAME + 2 * at * C + 14 * at for at in range(5))
HEAD = (
    (nc, 68, "NFL Classic", 20), (nc, 98, "Primary", 16), (nc + C, 98, "Secondary", 16),
    (o, 68, "NFL Modern", 20), (o, 98, "Primary", 16), (o + C, 98, "Secondary", 16),
    (g, 68, "PNFL 2049", 20), (g, 98, "Primary", 16), (g + C, 98, SECOND_WORD, 16),
    (n, 68, "FBPro NFL '98", 20), (n, 98, "Primary", 16), (n + C, 98, SECOND_WORD, 16),
    (u, 68, "Score bug", 20),
    (u, 98, "Helmets", 16), (u + C, 98, SECOND_WORD, 16),
    (u + 2 * C, 98, "1998 logos", 16), (u + 3 * C, 98, SECOND_WORD, 16),
)  # fmt: skip
for i, t in enumerate(sorted([*NFL_MODERN_COLORS, "oilers"])):
    x, y = 20, TOP + i * (H + 8)
    if i == 0:
        for off, y0, label, size in HEAD:
            d.text(
                (x + off + 3, y0 + DOWN),
                label,
                font=F(size, True),
                fill=(215, 220, 230),
            )
    # chart21: the Oilers have a row of their own. It holds what is theirs: the colors
    # of 1998, the game's own league and the scorebug's two for that time. The Titans,
    # who took their place in 1999, keep only today's colors. Both follow from the lists.
    former = FORMER_NAMES.get(t)
    d.text(
        (x, y + H / 2 - (9 if former else 0)),
        t.capitalize(),
        font=F(21, True),
        fill="white",
        anchor="lm",
    )
    if former:
        d.text(
            (x, y + H / 2 + 16),
            former.capitalize() + " in the game",
            font=F(14),
            fill=(200, 205, 215),
            anchor="lm",
        )
    # The four lists, as they are typed in. A team shows its former name's pair where a
    # list has none of its own: the Commanders show the Redskins' in the three older ones.
    for off, colors in (
        (n, FBPRO_COLORS),
        (g, PNFL_COLORS),
        (nc, NFL_CLASSIC_COLORS),
        (o, NFL_MODERN_COLORS),
    ):
        pair = colors.get(t) or colors.get(former)
        if pair:
            cell(x + off, y, pair.primary)
            cell(x + off + C, y, pair.alternate)
    # chart22: the scorebug's two pairs, as find_team works them out by its rule.
    team = find_team(home[t], t)
    for k, pair in enumerate((team.pnfl, team.classic)):
        cell(x + u + 2 * k * C, y, pair.primary)
        cell(x + u + (2 * k + 1) * C, y, pair.alternate)
im.save(OUT)
print(im.size)
