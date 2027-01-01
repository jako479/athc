"""flags.png: every network's flag and penalty at rest, as ours shows them.

Usage: uv run python tools/scorebug/flags.py OUT

Drawn with the scorebug's own code. Pictures of the real ones are not kept in this project:
docs/design/scorebug.md says how each network does it, and how it comes and goes.
"""

import sys
from dataclasses import replace
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from athc.scorebug.bars import BARS, draw_layers, under_flag
from athc.scorebug.display import Display, Penalty
from athc.scorebug.penalty.show import Show

OUT = Path(sys.argv[1])
TITLES = {"cbs": "CBS", "fox": "FOX", "nbc": "NBC", "prime": "Prime", "espn": "ESPN", "netflix": "Netflix", "world": "World"}  # fmt: skip
NOTES = {
    "fox": "The strip behind the timeouts is only there for the team with the ball.",
    "world": "The world feed never names the player.",
}
SCORE = Display(
    "Detroit", 14, "Kansas City", 10, 2, 603, 3, 2, 3, 5, 12, True,
    away_record="10-3", home_record="8-4-1",
)  # fmt: skip
ROWS = (
    ("Flag", None),
    ("Penalty on the left team", Penalty("Holding", True)),
    ("Penalty and player, right team", Penalty("Offside", False, "Chris", "Jones", "DT", 95)),
)  # fmt: skip
BACK, GREEN, GRAY = (24, 27, 34), (52, 84, 44), (160, 170, 185)
WIDE, EDGE, GAP = 800, 10, 30


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", size)


def draw_flag(style: str, penalty: Penalty | None) -> Image.Image:
    """Return the bar with a flag that has come in, on a green ground."""
    bar = BARS[style]
    display = replace(SCORE, flag=True, penalty=penalty)
    show = Show(bar, display, 0, settled=True)
    below = under_flag(bar, display)
    if not bar.flag_in_box:
        below = replace(display, penalty=None)
    layers = draw_layers(bar, below, WIDE, "modern")
    tinted = None
    if show.looks != (None, None):
        tinted = draw_layers(bar, below, WIDE, "modern", show.looks).empty
    picture = Image.fromarray(show.paint(layers.whole, layers, tinted, "modern", 0))
    cell = Image.new("RGB", (WIDE + 2 * EDGE, picture.height + 2 * EDGE), GREEN)
    cell.paste(picture, (EDGE, EDGE), picture)
    return cell


def draw_network(style: str) -> Image.Image:
    cells = [(words, draw_flag(style, penalty)) for words, penalty in ROWS]
    note = NOTES.get(style, "")
    high = 44 + sum(30 + cell.height + 10 for _, cell in cells) + (28 if note else 0)
    block = Image.new("RGB", (WIDE + 2 * EDGE, high), BACK)
    draw = ImageDraw.Draw(block)
    draw.text((0, 0), TITLES[style], font=font(28), fill="white")
    y = 44
    for words, cell in cells:
        draw.text((0, y), words, font=font(18), fill=GRAY)
        block.paste(cell, (0, y + 30))
        y += 30 + cell.height + 10
    draw.text((0, y), note, font=font(18), fill=GRAY)
    return block


def main() -> None:
    styles = list(TITLES)
    columns = [[draw_network(style) for style in part] for part in (styles[:4], styles[4:])]
    wide = columns[0][0].width
    high = max(sum(block.height + GAP for block in column) for column in columns)
    page = Image.new("RGB", (2 * wide + 3 * GAP, 70 + high), BACK)
    draw = ImageDraw.Draw(page)
    title = "A flag and the penalty: ours, once all of it has come in"
    draw.text((GAP, 14), title, font=font(32), fill="white")
    for number, column in enumerate(columns):
        y = 76
        for block in column:
            page.paste(block, (GAP + number * (wide + GAP), y))
            y += block.height + GAP
    page.save(OUT / "flags.png")
    print("flags", page.size)


if __name__ == "__main__":
    main()
