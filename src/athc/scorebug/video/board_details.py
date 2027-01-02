"""Read the yard line, the wind and the situation numbers off the scoreboard.

They are only kept. Nothing shows them yet.
"""

from dataclasses import dataclass, fields, replace
from functools import cache

import cv2
import numpy as np

from athc.scorebug.picture import Image, Picture
from athc.scorebug.video.scoreboard import NumberRead, normalize, read_number
from athc.scorebug.video.template_matching import Font, assemble

# Where the game draws the two numbers, in game-window pixels.
YARD_LINE_PLACE, WIND_SPEED_PLACE = (599, 256), (374, 250)
# Where the digits are faint they match at less. On 520 scoreboards of four games, which
# the games' logs have too, 91% of all pictures were read with these.
MIN_YARD_LINE_MATCH, MIN_YARD_LINE_LEAD = 0.60, 0.15
# On 3341 pictures of five games it matched at 0.79 and up, and the direction at 0.71.
MIN_WIND_MATCH, MIN_WIND_LEAD = 0.60, 0.15

# The rest is read in the game's own pixels, and in color.
# Both arrows beside the yard line are always there, and the red one tells whose yard
# line it is: the one that points up to the visitors' name, or the one that points down
# to the home team's. At midfield none is red. The middle of each: x, y, width and
# height.
ARROWS = {True: (623, 233, 5, 5), False: (623, 243, 5, 5)}
# How much more red than green an arrow must be.
MIN_RED = 60

DIRECTIONS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
DIRECTION_PLACE, DIRECTION_SIZE = (345, 225), (25, 15)
MIN_DIRECTION_MATCH, MIN_DIRECTION_LEAD = 0.60, 0.15

# The number of the situation in each coach's profile, as in "(1505)": under the
# visitors' name, and above the home team's.
MOST_SITUATIONS = 2520
SITUATION_PLACES = {True: (13, 226), False: (13, 241)}
SITUATION_SIZE = 46, 13
# In the same games none of 983 red ones was wrong in videos of 720 lines and up with
# these, 3 of 733 blue ones in the smallest, and 2 of 316 red ones.
MIN_SITUATION_MATCH, MIN_SITUATION_LEAD = 0.60, 0.25
# How many texts get a close look, after a rough one at all of them. Comparing every
# number closely told the same on 733 scoreboards, and took longer.
MOST_LIKELY = 60
# The game draws the texts between two pixels, so both places are tried, and two blurs,
# across and down.
ACROSS = 0, 1
BLURS = (1.0, 0.6), (1.5, 0.8)
# The team with the ball has its number in blue, and the other one in red. A video keeps
# only one color for every 2 x 2 pixels, and red on green is nothing but color. So below
# this scale of the picture a red 0 looks like an 8, unless it is compared with numbers
# that are drawn like that, whichever pixels go together.
MIN_SHARP_RED = 1.25
TOGETHER = (0, 0), (0, 1), (1, 0), (1, 1)
COLOR_BLUR = 0.5


@dataclass(frozen=True)
class Details:
    """What a scoreboard tells besides the rest; None where it is unclear."""

    # How far the ball is from the nearer goal line, 1 to 50, and whether that is the
    # visitors' side. At midfield it is nobody's.
    yard_line: int | None = None
    on_away_side: bool | None = None
    # In miles per hour, and where it comes from, as in "SW".
    wind_speed: int | None = None
    wind_direction: str | None = None
    away_situation: int | None = None
    home_situation: int | None = None

    def filled_from(self, before: "Details") -> "Details":
        """Return these, with what is unclear in them as it was before."""
        unclear = {
            each.name: getattr(before, each.name)
            for each in fields(self)
            if getattr(self, each.name) is None
        }
        return replace(self, **unclear)

    def after_a_play(self) -> "Details":
        """Return what still counts once the ball was moved: the wind."""
        return Details(wind_speed=self.wind_speed, wind_direction=self.wind_direction)


UNREAD = Details()


def read_details(frame: Image, aligned: Picture, strip: Image) -> Details:
    """Read them off a score screen, whose picture's place must be corrected by the
    scoreboard's labels, and off its strip."""
    pixels = aligned.in_game_pixels()
    yard_line = _value(
        read_number(strip, "yard line", *YARD_LINE_PLACE),
        MIN_YARD_LINE_MATCH,
        MIN_YARD_LINE_LEAD,
    )
    return Details(
        yard_line or None,
        _read_side(frame, pixels),
        _value(
            read_number(strip, "wind", *WIND_SPEED_PLACE), MIN_WIND_MATCH, MIN_WIND_LEAD
        ),
        _read_direction(frame, pixels),
        _read_situation(frame, pixels, aligned.scale, is_away=True),
        _read_situation(frame, pixels, aligned.scale, is_away=False),
    )


def _value(number: NumberRead, min_match: float, min_lead: float) -> int | None:
    is_clear = number.match >= min_match and number.lead >= min_lead
    return number.value if is_clear else None


def _read_side(frame: Image, pixels: Picture) -> bool | None:
    """Tell whether the red arrow points up, to the visitors."""
    up, down = (
        _find_red(pixels.cut_color(frame, *ARROWS[is_up])) >= MIN_RED
        for is_up in (True, False)
    )
    return None if up is down else up


def _find_red(area: Image) -> float:
    """Return how much more red than green an area is."""
    _, green, red = area.reshape(-1, 3).mean(axis=0)
    return float(red - green)


def _draw(
    text: str, font: Font, size: tuple[int, int], blur: tuple[float, float] | None
) -> Image:
    """Draw a text at the left of an empty area, one pixel off its edges."""
    width, height = size
    page = np.zeros((height, width), np.float32)
    word = assemble(font, text)[: height - 1, : width - 1]
    page[1 : 1 + word.shape[0], 1 : 1 + word.shape[1]] = word
    if blur is None:
        return page
    return cv2.GaussianBlur(page, (0, 0), sigmaX=blur[0], sigmaY=blur[1])


@dataclass(frozen=True)
class _Texts:
    """Pictures of texts to compare with: blur, text, pixels."""

    close: Image
    rough: Image


def _halve(pictures: Image) -> Image:
    """Make pictures half as large. An odd last row or column is left out."""
    *many, height, width = pictures.shape
    even = pictures[..., : height // 2 * 2, : width // 2 * 2]
    parts = even.reshape(*many, height // 2, 2, width // 2, 2)
    return parts.mean(axis=(-3, -1))


def _make_texts(drawn: list[list[Image]]) -> _Texts:
    pictures = np.array(drawn)
    return _Texts(normalize(pictures), normalize(_halve(pictures)))


@cache
def _draw_directions() -> _Texts:
    drawn = [
        [_draw(name, Font.SCOREBOARD, DIRECTION_SIZE, blur) for name in DIRECTIONS]
        for blur in BLURS
    ]
    return _make_texts(drawn)


def _keep_one_color(text: Image, down: int, across: int) -> Image:
    """Show a text as a video does that has one color for 2 x 2 pixels."""
    moved = np.roll(text, (down, across), (0, 1))
    height, width = moved.shape
    pixels = moved.reshape(height // 2, 2, width // 2, 2).mean(axis=(1, 3))
    shown = cv2.resize(pixels, (width, height), interpolation=cv2.INTER_LINEAR)
    blurred = cv2.GaussianBlur(shown, (0, 0), COLOR_BLUR)
    return np.roll(blurred, (-down, -across), (0, 1))


@cache
def _draw_situations(*, one_color: bool) -> _Texts:
    """Draw every number, in each blur, or with one color for 2 x 2 pixels."""
    numbers = [f"({number})" for number in range(1, MOST_SITUATIONS + 1)]
    width, height = SITUATION_SIZE
    if not one_color:
        drawn = [
            [_draw(number, Font.BOX, SITUATION_SIZE, blur) for number in numbers]
            for blur in BLURS
        ]
        return _make_texts(drawn)
    # Both sizes have to be even.
    size = width + 2, height + 1
    sharp = [_draw(number, Font.BOX, size, None) for number in numbers]
    drawn = [
        [_keep_one_color(text, *pixels)[:height, :width] for text in sharp]
        for pixels in TOGETHER
    ]
    return _make_texts(drawn)


def _cut_places(area: Image, width: int) -> Image:
    """Return a text at each of its places, white, blue or red, as if all were white."""
    # The green behind it has nothing of the two others.
    bright = area[:, :, [0, 2]].max(axis=2)
    return np.array([bright[:, at : at + width] for at in ACROSS])


def _find_best(texts: _Texts, seen: Image, min_match: float, lead: float) -> int | None:
    """Return which of the texts was seen; None if it is not clear.

    `seen` has the picture at every place.
    """
    blurs, count, _ = texts.rough.shape
    rough = texts.rough.reshape(blurs * count, -1) @ normalize(_halve(seen)).T
    order = np.argsort(rough.max(axis=1).reshape(blurs, count).max(axis=0))
    likely = order[::-1][:MOST_LIKELY]
    close = texts.close[:, likely]
    likeness = (close @ normalize(seen).T).max(axis=2)  # blur, text
    matches = likeness.max(axis=0)
    best = int(matches.argmax())
    if matches[best] < min_match:
        return None
    # How far ahead the best would be if the picture of it were perfect.
    sharpest = close[likeness[:, best].argmax()]
    perfect = 1 - sharpest @ sharpest[best]
    leads = (matches[best] - matches) / np.maximum(perfect, 1e-6)
    leads[best] = np.inf
    return int(likely[best]) if leads.min() >= lead else None


def _read_direction(frame: Image, pixels: Picture) -> str | None:
    width, height = DIRECTION_SIZE
    area = pixels.cut_color(frame, *DIRECTION_PLACE, width + max(ACROSS), height)
    seen = _cut_places(area, width)
    best = _find_best(_draw_directions(), seen, MIN_DIRECTION_MATCH, MIN_DIRECTION_LEAD)
    return None if best is None else DIRECTIONS[best]


def _read_situation(
    frame: Image, pixels: Picture, scale: float, *, is_away: bool
) -> int | None:
    width, height = SITUATION_SIZE
    place = SITUATION_PLACES[is_away]
    area = pixels.cut_color(frame, *place, width + max(ACROSS), height)
    blue, _, red = area.reshape(-1, 3).mean(axis=0)
    drawn = _draw_situations(one_color=bool(red > blue) and scale < MIN_SHARP_RED)
    best = _find_best(
        drawn, _cut_places(area, width), MIN_SITUATION_MATCH, MIN_SITUATION_LEAD
    )
    return None if best is None else best + 1
