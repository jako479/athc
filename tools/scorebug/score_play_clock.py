"""score-play-clock.png: every style's play clock.

The play clock half of the 2026-12-24 teamsclock2.py, unchanged. Its other half drew a
sheet of teams that is not among the project's pictures, and is left out.

Usage: uv run python tools/scorebug/score_play_clock.py OUT
"""

import sys
from dataclasses import replace
from PIL import Image, ImageDraw, ImageFont
from athc.scorebug.bars import BARS, draw_bar
from athc.scorebug.display import Display

OUT = sys.argv[1]
f = lambda n: ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", n)
GREEN = (10, 86, 22)
DARK = (24, 27, 34)
GRAY = (160, 170, 185)
# --- play clock
d = Display(
    "New York", 7, "Jacksonville", 6, 3, 703, 3, 2, 3, 1, 8, True,
    away_record="11-2", home_record="8-4-1",
)
W = 760
parts = []
for n in [each for each in BARS if not each.endswith("_pnfl")]:
    a = [
        draw_bar(
            BARS[n], replace(d, play_clock=p), W if BARS[n].plate != "world" else 1536
        )
        for p in (8, 5)
    ]
    parts.append((n, a))
H = (
    46
    + sum(
        36 + (a[0].height + 14 if BARS[n].plate != "world" else 2 * (a[0].height + 14))
        for n, a in parts
    )
    + 8
)
im = Image.new("RGB", (1560, H), DARK)
g = ImageDraw.Draw(im)
g.text((12, 8), "8 seconds left", font=f(22), fill="white")
g.text((788, 8), "5 seconds left", font=f(22), fill="white")
y = 46
TITLE = {
    "cbs": "CBS",
    "fox": "FOX   (the real one never turns red)",
    "nbc": "NBC",
    "prime": "Prime",
    "prime_pnfl": "Prime, PNFL version",
    "espn": "ESPN",
    "netflix": "Netflix",
    "world": "World   (8 above, 5 below; the real one never turns red)",
    "world_pnfl": "World, PNFL version   (8 above, 5 below)",
}
for n, a in parts:
    g.text((12, y + 6), TITLE[n], font=f(20), fill=GRAY)
    y += 36
    places = (
        ((12, y), (788, y))
        if BARS[n].plate != "world"
        else ((12, y), (12, y + a[0].height + 14))
    )
    tall = a[0].height + 14 if BARS[n].plate != "world" else 2 * (a[0].height + 14)
    g.rectangle((0, y - 6, 1560, y + tall - 8), fill=GREEN)
    for p, place in zip(a, places):
        im.paste(p, place, p)
    y += tall
im.save(OUT + "/score-play-clock.png")
print(im.size)
