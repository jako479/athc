"""score-styles.png: every style on a real game at 100%, and the three kinds of team pictures. No windows.

Usage: uv run python tools/scorebug/score_styles.py tools/scorebug OUT

The first argument is the folder that plaintext.py is in. The frame of a real game for each
style is in tools/scorebug/inputs/score-styles, as it was recorded: of 48W1 Broncos @ Vikings
or of 48W4 Giants @ Jaguars.
"""
import sys
from pathlib import Path
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
from athc.scorebug.video import situation as s
from athc.scorebug.bars import BARS, bar_height, draw_bar
from athc.scorebug.picture import Picture
from athc.scorebug.display import Display
from athc.scorebug.video.scoreboard import read_number
S, OUT = sys.argv[1:3]; sys.path.insert(0, S)
from plaintext import draw_plain
FRAMES = Path(__file__).resolve().parent / "inputs" / "score-styles"; V = {"A": ("48W1 Broncos @ Vikings", "Denver", "Minnesota"), "B": ("48W4 Giants @ Jaguars", "New York", "Jacksonville")}
P = Picture(0, 0, 1); Z = 1.5; f = lambda n: ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", n)
def clocks(im):
    x, y, w, h = s.FIELD_CLOCK_AREA; a = s._time_left(s._read_numbers(s._cut_from_field(im, P, x, y, w, h), ("field minutes", "field seconds"), s.FIELD_CLOCK, (x, y)), s.MIN_FIELD_MATCH, s.MIN_FIELD_LEAD)
    x, y, w, h = s.PLAY_CLOCK_AREA; return a, s._value(read_number(s._cut_from_field(im, P, x, y, w, h), "play clock", *s.PLAY_CLOCK_PLACE, (x, y)), s.MIN_FIELD_MATCH, s.MIN_PLAY_CLOCK_LEAD)
def read(name):
    im = cv2.imread(str(FRAMES / f"{name}.png"))
    if im is None: raise SystemExit(f"no frame of {name} in {FRAMES}")
    a, b = clocks(im); print("frame", name, "clock", a, "play clock", b); return im, a, b
LOOKS = [("CBS", "cbs", "B", (15, 6, 4, 3, 3, 3, 3, True)), ("FOX", "fox", "A", (28, 6, 3, 3, 2, 1, 10, False)), ("NBC", "nbc", "B", (7, 6, 3, 3, 2, 3, 1, True)), ("Prime", "prime", "A", (28, 14, 4, 2, 3, 4, 8, False)), ("ESPN", "espn", "B", (0, 3, 2, 3, 3, 1, 10, True)), ("Netflix", "netflix", "A", (21, 3, 2, 3, 3, 1, 10, False)), ("World", "world", "B", (18, 6, 4, 3, 1, 2, 9, False)), ("Basic", None, "A", (14, 3, 2, 3, 3, 1, 10, True))]
found = [read(title.lower()) for title, *_ in LOOKS]
def show(g, v, a, b): return Display(V[g][1], v[0], V[g][2], v[1], v[2], a, v[3], v[4], v[5], v[6], b, v[7], away_record="11-2", home_record="8-4-1")
def game(im): return Image.fromarray(cv2.cvtColor(im, cv2.COLOR_BGR2RGB)).crop((0, 0, 616, 480)).resize((round(616 * Z), round(480 * Z)), Image.LANCZOS)
def put(im, style, d, art="helmet"):
    p = game(im); bar = BARS[style]; w = round(bar.width * Z); pic = draw_bar(bar, d, w, art); p.paste(pic, (round(bar.center_x * Z - w / 2), round(bar.bottom * Z) - pic.height), pic); return p
W, H, G, HEAD = round(616 * Z), 360, 16, 42; out = Image.new("RGB", (2 * W + 3 * G, 4 * (H + HEAD) + 330), (24, 27, 34)); g = ImageDraw.Draw(out)
for i, ((title, style, v, val), (im, a, b)) in enumerate(zip(LOOKS, found)):
    x, y = G + i % 2 * (W + G), i // 2 * (H + HEAD); g.text((x + 2, y + 8), title, font=f(24), fill="white"); g.text((x + W, y + 14), V[v][0], font=f(17), fill=(160, 170, 185), anchor="ra"); d = show(v, val, a, b)
    if style: p = put(im, style, d)
    else:
        from athc.scorebug.overlay import CENTER_X, HEIGHT, TOP
        p = game(im); h = round(HEIGHT * Z); ground = np.asarray(p.crop((300, 560, 640, 700))).reshape(-1, 3); key = (1, 2, 3); t = draw_plain(d, h, key); m = (np.abs(np.asarray(t).astype(int) - key).max(axis=2) > 0).astype(np.uint8) * 255; p.paste(t, (round(CENTER_X * Z - t.width / 2), round(TOP * Z)), Image.fromarray(m))
    out.paste(p.crop((0, p.height - H, W, p.height)), (x, y + HEAD))
y = 4 * (H + HEAD); g.text((G + 2, y + 8), "The three kinds of team pictures", font=f(24), fill="white"); im, a, b = found[1]; d = show("A", (21, 6, 3, 3, 3, 1, 10, True), a, b); w3 = (2 * W + 3 * G - 4 * G) // 3
for i, (art, name) in enumerate((("helmet", "Helmets"), ("classic", "1998 logos"), ("modern", "Modern logos"))):
    p = draw_bar(BARS["cbs"], d, w3 - 24, art); back = Image.new("RGB", (w3, 210), (10, 86, 22)); back.paste(p, (12, (210 - p.height) // 2), p); x = G + i * (w3 + G); out.paste(back, (x, y + HEAD)); g.text((x + w3 // 2, y + HEAD + 218), name, font=f(20), fill=(210, 215, 225), anchor="ma")
out.save(OUT + "/score-styles.png"); print("styles", out.size)
