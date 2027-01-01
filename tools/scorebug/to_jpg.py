"""Save the PNGs as the pictures in docs/images/scorebug, and compare with those there.

Usage: uv run python tools/scorebug/to_jpg.py <folder with PNGs> <folder for the pictures> docs/images/scorebug <folder for difference maps>

Each goes where the one in docs/images/scorebug is, or is to be: see find_place. A JPG
block of 8 by 8 pixels depends only on its own pixels, so a block that is the same in both
files was drawn the same; the rest was drawn differently.
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
NETWORKS = ("cbs", "espn", "fox", "nbc", "netflix", "prime", "world")
SEASON = "2026"
# The sheets that every network has one of, by what a tool calls it before the network's
# name, and its name in that network's folder.
OF_A_NETWORK = {
    "real-vs-ours": "real-vs-ours",
    "modern-logos": "modern-logos",
    "every-team": "every-team",
}
# These show flat colors and small text, which a JPG would blur.
COLORS = ("network-colors", "team-colors", "cbs-every-game", "uniforms-1998")
AS_PNG = ("score-styles", *COLORS)


def find_place(stem: str) -> Path:
    """Return where in docs/images/scorebug the picture with this name goes.

    What is about one network is in its folder, and all about colors in another. What has
    all networks side by side is at the top.
    """
    ending = ".png" if stem in AS_PNG else ".jpg"
    for kind, name in OF_A_NETWORK.items():
        network = stem.removeprefix(f"{kind}-")
        if network in NETWORKS:
            return Path(SEASON, network, f"{name}{ending}")
    if stem in COLORS:
        return Path("colors", f"{stem}{ending}")
    return Path(f"{stem}{ending}")


def save(source: Path, there: Path) -> None:
    """Save a PNG the way the committed pictures are saved."""
    there.parent.mkdir(parents=True, exist_ok=True)
    image = Image.open(source).convert("RGB")
    if there.suffix == ".png":
        image.save(there, optimize=True)
        return
    # The logos are to be looked at closely.
    quality = 90 if there.stem == "modern-logos" else 80
    image.save(there, quality=quality, subsampling=0, optimize=True, progressive=True)


def compare(there: Path, old_file: Path, name: str, maps: Path) -> str:
    """Say how a picture differs from the committed one, and draw where."""
    if not old_file.exists():
        return f"{name}: new"
    if there.read_bytes() == old_file.read_bytes():
        return f"{name}: the same"
    new, old = (np.asarray(Image.open(p).convert("RGB"), int) for p in (there, old_file))
    if old.shape != new.shape:
        return f"{name}: another size, {old.shape[1::-1]} before, {new.shape[1::-1]} now"
    off = np.abs(new - old).max(axis=2)
    if not off.any():
        # Only packed otherwise, which is no reason for git to list it.
        there.write_bytes(old_file.read_bytes())
        return f"{name}: the same"
    rows = np.flatnonzero(off.any(axis=1))
    # White where the two differ by more than 8, on the new picture made dark.
    shade = (new * 0.35).astype(np.uint8)
    shade[off > 8] = (255, 255, 255)
    Image.fromarray(shade).save(maps / f"{name.replace('/', '-')}-diff.png")
    return (
        f"{name}: pixels off by more than 8: {(off > 8).mean():.3%}, by more than 40:"
        f" {(off > 40).mean():.3%}; rows {rows[0]} to {rows[-1]}"
    )


def main() -> None:
    source, target, docs, maps = map(Path, sys.argv[1:5])
    maps.mkdir(parents=True, exist_ok=True)
    for path in sorted(source.glob("*.png")):
        place = find_place(path.stem)
        save(path, target / place)
        print(compare(target / place, docs / place, place.as_posix(), maps))


if __name__ == "__main__":
    main()
