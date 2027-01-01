"""nfl-score-styles.png: the real score bug of each network, one above the other.

Usage: uv run python tools/scorebug/nfl_score_styles.py [OUT]

It reads the real pictures in tools/scorebug/inputs/nfl-score-styles and writes the PNG
into the folder OUT, docs/images/scorebug without one. to_jpg.py saves it as the JPG there.
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
R = Path(__file__).resolve().parent / "inputs" / "nfl-score-styles"
OUT = Path(sys.argv[1]) if sys.argv[1:] else Path(__file__).resolve().parents[2] / "docs" / "images" / "scorebug"
SHOTS = [("CBS", "dd9kc1", 1, "Bears @ Bills, Week 15"), ("Fox", "w15cgu", 0, "Patriots vs. Lions, Week 10"),
         ("NBC", "wfkuzy", 0, "Lions @ Vikings, Week 15"), ("Prime", "43ids7", 0, "49ers @ Chargers, Week 15"),
         ("ESPN", "azwdlz", 0, "Patriots @ Chiefs, Week 15"), ("Netflix", "netflix-week-12", 0, "Packers @ Rams, Week 12"),
         ("World", "2vfl95", 0, "Lions @ Vikings, Week 15 (NFL Brasil)")]
W, H, HEAD, GAP = 980, 382, 46, 12
font = lambda n: ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", n)
big = Image.new("RGB", (2 * W + 3 * GAP, 4 * (H + HEAD) + 2 * GAP), (24, 27, 34)); d = ImageDraw.Draw(big)
for k, (name, blob, row, game) in enumerate(SHOTS):
    shot = Image.open(next(R.glob(f"*{blob}.jpg"))).convert("RGB")
    x = GAP + (k % 2) * (W + GAP) if k < 6 else (big.width - W) // 2
    y = GAP + (k // 2) * (H + HEAD)
    d.text((x + 4, y), name, font=font(30), fill="white"); d.text((x + W - 4, y + 9), game, font=font(21), fill=(160, 170, 185), anchor="ra")
    big.paste(shot.crop((0, row * 384, W, row * 384 + H)), (x, y + HEAD - 2)); print(name, shot.size)
big.save(OUT / "nfl-score-styles.png"); print(big.size)
