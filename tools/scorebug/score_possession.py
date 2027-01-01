"""score-possession.png: every style with the left and with the right team having the ball.

Usage: uv run python tools/scorebug/score_possession.py OUT
"""
import sys
from dataclasses import replace
from PIL import Image, ImageDraw, ImageFont
from athc.scorebug.bars import BARS, draw_bar
from athc.scorebug.display import Display
OUT = sys.argv[1]; f = lambda n: ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", n); GREEN = (10, 86, 22); DARK = (24, 27, 34); GRAY = (160, 170, 185); W = 760
d = Display("New York", 7, "Jacksonville", 6, 3, 703, 3, 2, 3, 1, 15, True, away_record="11-2", home_record="8-4-1"); N = {"cbs": "CBS", "fox": "FOX", "nbc": "NBC", "prime": "Prime", "prime_pnfl": "Prime, PNFL version", "espn": "ESPN", "netflix": "Netflix", "world": "World   (New York above, Jacksonville below)", "world_pnfl": "World, PNFL version   (New York above, Jacksonville below)"}
parts = [(n, [draw_bar(BARS[n], replace(d, away_has_ball=a), W if BARS[n].plate != "world" else 1536) for a in (True, False)]) for n in BARS if not n.endswith("_pnfl")]; tall = lambda n, a: (a[0].height + 14) * (1 if BARS[n].plate != "world" else 2)
im = Image.new("RGB", (1560, 54 + sum(36 + tall(n, a) for n, a in parts)), DARK); g = ImageDraw.Draw(im); g.text((12, 8), "New York has the ball", font=f(22), fill="white"); g.text((788, 8), "Jacksonville has the ball", font=f(22), fill="white"); y = 46
for n, a in parts:
    g.text((12, y + 6), N[n], font=f(20), fill=GRAY); y += 36; g.rectangle((0, y - 6, 1560, y + tall(n, a) - 8), fill=GREEN)
    for p, place in zip(a, ((12, y), (788, y)) if BARS[n].plate != "world" else ((12, y), (12, y + a[0].height + 14))): im.paste(p, place, p)
    y += tall(n, a)
im.save(OUT + "/score-possession.png"); print("possession", im.size)
