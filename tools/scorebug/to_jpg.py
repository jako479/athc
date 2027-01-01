"""Save the PNGs as JPGs the way the committed ones were saved, and compare with those.

Usage: uv run python tools/scorebug/to_jpg.py <folder with PNGs> <folder for JPGs> docs/images/scorebug <folder for difference maps>
A JPG block of 8 by 8 pixels depends only on its own pixels, so a block that is the same in
both files was drawn the same; the rest was drawn differently.
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
source, target, docs, maps = map(Path, sys.argv[1:5])
target.mkdir(parents=True, exist_ok=True)
maps.mkdir(parents=True, exist_ok=True)
NETWORKS = ("cbs", "espn", "fox", "nbc", "netflix", "prime", "world")
for path in sorted(source.glob("*.png")):
    image = Image.open(path).convert("RGB")
    is_png = path.stem == "score-styles"
    name = path.name if is_png else f"{path.stem}.jpg"
    there = target / name
    if is_png:
        image.save(there)
    else:
        # The logos are to be looked at closely.
        quality = 90 if path.stem.startswith("modern-logos") else 80
        image.save(there, quality=quality, subsampling=0, optimize=True, progressive=True)
    folder = "2026" if path.stem in NETWORKS else ""
    if path.stem.startswith("modern-logos"):
        folder = "modern-logos"
    old_file = docs / folder / name
    if not old_file.exists():
        print(f"{name}: {image.size}, new")
        continue
    old = Image.open(old_file).convert("RGB")
    new = Image.open(there).convert("RGB")
    same_bytes = there.read_bytes() == old_file.read_bytes()
    if old.size != new.size:
        print(f"{name}: SIZE DIFFERS old {old.size} new {new.size}")
        continue
    off = np.abs(np.asarray(new).astype(int) - np.asarray(old).astype(int)).max(axis=2)
    rows = np.flatnonzero(off.any(axis=1))
    span = f"rows {rows[0]}..{rows[-1]}" if len(rows) else "no rows"
    print(
        f"{name}: {new.size} same bytes: {same_bytes}; pixels off: {(off > 0).mean():.3%},"
        f" by more than 8: {(off > 8).mean():.3%}, by more than 40: {(off > 40).mean():.3%}; {span}"
    )
    if not same_bytes:
        # White where the two differ by more than 8, on the new picture made dark.
        shade = (np.asarray(new) * 0.35).astype(np.uint8)
        shade[off > 8] = (255, 255, 255)
        Image.fromarray(shade).save(maps / f"{path.stem}-diff.png")
