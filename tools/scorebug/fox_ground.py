"""Makes the grounds that FOX's bar can lie on beside the game's picture.

    uv run python tools/scorebug/fox_ground.py        a shot that is too wide loses its right side
    uv run python tools/scorebug/fox_ground.py left   it loses its left side

It reads the shot of an empty field, tools/scorebug/inputs/fox-ground-shot.png, trims it to
the shape of FOX's plate, and saves it, as large as the plate, among the program's own
pictures. A shot that is too high loses the same at its top and its bottom. For another
field, put its shot in that place and run this again.

It also saves each plain color of PLAIN at that size beside it, as fox_ground_<name>.png:
FOX's bar in src/athc/scorebug/bars.py names the one it lies on.
"""

import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SHOT = ROOT / "tools" / "scorebug" / "inputs" / "fox-ground-shot.png"
BARS = ROOT / "src" / "athc" / "scorebug" / "images" / "bars"
# Plain colors that are kept beside the field picture, to change the ground with one name.
PLAIN = {
    # The greens of the field in real FOX pictures, by the letters of the samples.
    "a": (83, 91, 50),  # Texans at Browns
    "d": (64, 78, 55),  # Giants at Colts
    "e": (96, 102, 64),  # Saints at Buccaneers
    "g": (51, 71, 43),  # Raiders at 49ers
    "i": (50, 62, 45),  # Titans at Lions
    # The green of the field picture itself, and of a second shot of a field.
    "k": (84, 108, 41),
    "strip": (101, 118, 74),
    # Two colors picked by hand, far darker than any field.
    "dark_gray": (39, 39, 39),
    "dark_green": (15, 35, 17),
}

shot = Image.open(SHOT).convert("RGB")
plate = Image.open(BARS / "fox.png")
shape = plate.width / plate.height
if shot.width / shot.height > shape:
    keep = round(shot.height * shape)
    left = shot.width - keep if sys.argv[1:] == ["left"] else 0
    field = shot.crop((left, 0, left + keep, shot.height))
else:
    keep = round(shot.width / shape)
    top = (shot.height - keep) // 2
    field = shot.crop((0, top, shot.width, top + keep))
field.resize(plate.size, Image.Resampling.LANCZOS).save(BARS / "fox_ground.png")
for name, green in PLAIN.items():
    Image.new("RGB", plate.size, green).save(BARS / f"fox_ground_{name}.png")
