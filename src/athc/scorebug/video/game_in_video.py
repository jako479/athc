"""Where the game is inside a video, whose own place Chrome tells.

It is found once, by words that are always at the same spot of the game's screens. From
then on its place is only arithmetic, whatever becomes of the video.
"""

import math
from dataclasses import dataclass

import cv2
import numpy as np

from athc.scorebug.picture import (
    GAME_HEIGHT,
    Image,
    Picture,
    best_match,
    load_image,
    to_gray,
)
from athc.scorebug.windows import Rect

# How much a video's shape may differ, as a share, and still be the same.
SAME_SHAPE = 0.01
# How high the game can be in a video, as a share of the video's height. A bit of the
# game's window can be cut off.
SMALLEST, LARGEST = 0.5, 1.1
# From one size that is searched for to the next.
STEP = 1.04
# How well a word must match: to look closer, and in the end.
WORTH_A_LOOK, IS_THERE = 0.65, 0.7
# How much the size by the distance between two words may differ, as a share, from the
# size of the words themselves.
SAME_SIZE = 0.02
# To measure a word it is compared at this much more and less than its size, as a share.
WIDER = 0.03
# How far a word may be from where it should be, in game pixels: when a place is set
# right, and right after the search, whose size is only roughly known.
REACH, SEARCH_REACH = 4, 20
# How far the two words may disagree about the place in the end, in game pixels.
MAY_DISAGREE = 1.0


@dataclass(frozen=True)
class _Word:
    """A word on one of the game's screens, by its image, and where it is there."""

    image: str
    x: float
    y: float

    @property
    def middle(self) -> tuple[float, float]:
        height, width = load_image(self.image).shape
        return self.x + width / 2, self.y + height / 2


# The first one of each screen is searched for, as it is the clearest one.
SCOREBOARD = _Word("word_total.png", 276, 243), _Word("word_quarter.png", 122, 243)
STADIUM = _Word("word_record.png", 506, 69), _Word("word_record.png", 50.5, 376.2)
SCREENS = SCOREBOARD, STADIUM


@dataclass(frozen=True)
class GameInVideo:
    """The game's place in a video, as shares of the video's width."""

    left: float
    top: float
    scale: float
    # The video's width divided by its height.
    shape: float

    @classmethod
    def of(cls, picture: Picture, video: Rect) -> "GameInVideo":
        """Return where this picture is in this video, both in the same window."""
        return cls(
            (picture.left - video.left) / video.width,
            (picture.top - video.top) / video.width,
            picture.scale / video.width,
            video.width / video.height,
        )

    def picture_in(self, video: Rect) -> Picture | None:
        """Return where the game is with the video there; None if that has another
        shape, as an advertisement can have."""
        usual = self.shape * video.height
        if not usual or abs(video.width - usual) > SAME_SHAPE * usual:
            return None
        return Picture(
            video.left + self.left * video.width,
            video.top + self.top * video.width,
            self.scale * video.width,
        )


def find_game(frame: Image, video: Rect) -> Picture | None:
    """Return where the game is, by a scoreboard or the stadium screen in the video;
    None if there is none."""
    left, top = max(video.left, 0), max(video.top, 0)
    right, bottom = video.left + video.width, video.top + video.height
    part = frame[top : max(bottom, 0), left : max(right, 0)]
    if not part.size:
        return None
    gray = to_gray(part)
    # As if the game were as high as the video: one of its pixels in the window's.
    full = video.height / GAME_HEIGHT
    first, last = math.log(SMALLEST, STEP), math.log(LARGEST, STEP)
    # One more on both sides, as a game may be right between two of them.
    sizes = [STEP**step for step in range(math.floor(first), math.ceil(last) + 1)]
    found: dict[tuple[_Word, _Word], tuple[float, float, int, int]] = dict.fromkeys(
        SCREENS, (0.0, 0.0, 0, 0)
    )
    for size in sizes:
        _look(gray, full, size, found)
    for screen, (score, size, x, y) in found.items():
        if score < WORTH_A_LOOK:
            continue
        scale = full * size
        for word in screen:
            if word.image != screen[0].image:
                continue  # it was not this one that was found
            rough = Picture(
                left + (x - word.x) * scale, top + (y - word.y) * scale, scale
            )
            picture = _settle(frame, rough, screen, SEARCH_REACH)
            if picture is None or not _is_as_big(frame, picture, screen):
                continue
            if SMALLEST <= picture.scale / full <= LARGEST:
                return picture
    return None


def _look(
    gray: Image,
    full: float,
    size: float,
    found: dict[tuple[_Word, _Word], tuple[float, float, int, int]],
) -> None:
    """Look for each screen's first word, as if the game had this size, and keep the
    best match: its score, the size, and its place in game pixels."""
    share = 1 / (full * size)
    if min(gray.shape) * share < 1:
        return  # nothing would be left of it
    method = cv2.INTER_AREA if share < 1 else cv2.INTER_LINEAR
    small = cv2.resize(gray, None, fx=share, fy=share, interpolation=method)
    for screen, best in found.items():
        score, x, y = best_match(small, load_image(screen[0].image))
        if score > best[0]:
            found[screen] = score, size, x, y


def set_right(frame: Image, picture: Picture) -> Picture | None:
    """Return the exact place of the game, which is about here; None if neither a
    scoreboard nor the stadium screen is up."""
    for screen in SCREENS:
        found = _settle(frame, picture, screen, REACH)
        if found is not None:
            return found
    return None


def _settle(
    frame: Image, picture: Picture, screen: tuple[_Word, _Word], reach: int
) -> Picture | None:
    """Return the place at which both words of a screen are where they should be."""
    # The first time it is only about right, and the words are cut at a wrong size.
    for reach_now in (reach, 2, 2):
        found = []
        for word in screen:
            offset = _find_offset(frame, picture, word, reach_now)
            if offset is None:
                return None
            x, y = word.middle
            found.append((x + offset[0], y + offset[1]))
        picture = _fit(picture, screen, found)
    middles = np.array([word.middle for word in screen])
    if np.abs(np.array(found) - middles).max() > MAY_DISAGREE:
        return None
    return picture


def _is_as_big(frame: Image, picture: Picture, screen: tuple[_Word, _Word]) -> bool:
    """Tell whether the words are as big as their distance says."""
    shares = (1 - WIDER, 1.0, 1 + WIDER)
    sizes = []
    for word in screen:
        image = load_image(word.image)
        height, width = image.shape
        x, y = word.middle
        scores = []
        for share in shares:
            # The word's middle stays where it is.
            scale = picture.scale * share
            resized = Picture(
                picture.left + x * (picture.scale - scale),
                picture.top + y * (picture.scale - scale),
                scale,
            )
            area = resized.cut(frame, round(word.x), round(word.y), width, height)
            scores.append(best_match(area, image)[0])
        sizes.append(WIDER * _find_peak(*scores))
    return abs(sum(sizes) / len(sizes)) <= SAME_SIZE


def _find_offset(
    frame: Image, picture: Picture, word: _Word, reach: int
) -> tuple[float, float] | None:
    """Return how far a word is from where it should be, in parts of a game pixel; None
    if it is not there."""
    image = load_image(word.image)
    height, width = image.shape
    # One more pixel all around, for the parts of a pixel.
    left, top = round(word.x) - reach - 1, round(word.y) - reach - 1
    spare = 2 * reach + 2
    area = picture.cut(frame, left, top, width + spare, height + spare)
    match = cv2.matchTemplate(area, image, cv2.TM_CCOEFF_NORMED)
    _, score, _, (x, y) = cv2.minMaxLoc(match)
    # On the spare pixel it is out of reach.
    is_near = 1 <= x <= 2 * reach + 1 and 1 <= y <= 2 * reach + 1
    if score < IS_THERE or not is_near:
        return None
    return (
        left + x + _find_peak(*match[y, x - 1 : x + 2]) - word.x,
        top + y + _find_peak(*match[y - 1 : y + 2, x]) - word.y,
    )


def _find_peak(before: float, at: float, after: float) -> float:
    """Return where the match is best, from the middle one of three neighbors, with 1 as
    the way to the next."""
    bend = before - 2 * at + after
    if bend >= 0:  # it only goes on beyond them, or is the same everywhere
        return float(np.sign(after - before))
    return float(np.clip((before - after) / (2 * bend), -1, 1))


def _fit(
    picture: Picture, screen: tuple[_Word, _Word], found: list[tuple[float, float]]
) -> Picture:
    """Return the place that puts both words where they were found."""
    (x1, y1), (x2, y2) = (word.middle for word in screen)
    (a1, b1), (a2, b2) = found
    across, down = x2 - x1, y2 - y1
    share = ((a2 - a1) * across + (b2 - b1) * down) / (across**2 + down**2)
    scale = picture.scale * share
    middle_x = picture.left + (a1 + a2) / 2 * picture.scale
    middle_y = picture.top + (b1 + b2) / 2 * picture.scale
    return Picture(
        middle_x - (x1 + x2) / 2 * scale, middle_y - (y1 + y2) / 2 * scale, scale
    )
