"""Find the game picture inside a captured browser window.

The scoreboard's label row is the landmark. The stadium screen, which comes before the
first scoreboard of a game, is a second one. While no scoreboard is on screen, the
strips beside the picture tell whether it moved.
"""

from dataclasses import dataclass, replace
from math import hypot

import cv2
import numpy as np

from athc.scorebug.picture import (
    GAME_HEIGHT,
    GAME_WIDTH,
    Image,
    Picture,
    best_match,
    load_image,
    to_gray,
)
from athc.scorebug.video.screens import green_share
from athc.scorebug.video.toss import is_stadium

# A recording may leave out the title bar, so in full screen the picture can be higher
# than the window. At least this much of its height shows, in game coordinates.
LEAST_HEIGHT = 450
SMALLEST_SCALE = 0.6
SCALE_STEP = 1.02
# A rough hit worth a closer look, one good enough to stop searching at, and what
# it must reach after fine-tuning. Even a bad stream reaches 0.72, and nothing else on a
# web page gets past 0.54.
MIN_ROUGH = 0.45
GOOD_ROUGH = 0.65
MIN_FOUND = 0.62
MIN_STILL_THERE = 0.55

# The strips beside the picture, in game coordinates: their distance from it, their
# width, and their top and bottom. They stop short of the player's own controls.
SIDE_GAP, SIDE_WIDTH = 4, 12
SIDE_TOP, SIDE_BOTTOM = 30, 380
# How much a pixel may change, and how many may change more, before it is not the
# same strip.
SIDE_NOISE = 12
MAX_SIDE_CHANGE = 0.05

# The play-calling screen is mostly mid-gray, which little else is: at least a tenth
# of the window in every real capture, against a fortieth for the rest of the game.
GRAY_DARKEST, GRAY_LIGHTEST = 110, 200
GRAY_TINT = 16
MIN_GRAY = 0.05
# Of the game picture itself, once its size is known, it is at least 0.28, and nearly
# everything else is below 0.2.
MIN_GRAY_PICTURE = 0.24
# But a snowy field is up to 0.91 gray. So the scoreboard's green must be there as well:
# it is at least 0.24 of every scoreboard in three whole games, one of them in snow, and
# 0.001 at most of a snowy field that is gray enough.
MIN_GREEN_PICTURE = 0.12
EMPTY = np.zeros(0, np.uint8)


@dataclass(frozen=True)
class Landmark:
    """A fixed piece of the game's screen: its image, place and telling parts."""

    image: str
    x: int
    y: int
    parts: tuple[slice, ...]
    # How far across and down the same image shows a second time, if it does.
    twin: tuple[int, int] | None = None

    @property
    def places(self) -> list[tuple[int, int]]:
        """Return every place of the image."""
        if self.twin is None:
            return [(self.x, self.y)]
        return [(self.x, self.y), (self.x + self.twin[0], self.y + self.twin[1])]


LABELS = Landmark("labels.png", 122, 242, (slice(0, 31), slice(154, 194)))
# The stadium screen says RECORD twice, in red on black: at the top right, and at the
# bottom left. The two are 550 pixels apart, which tells the size well.
RECORDS = Landmark("stadium_record.png", 504, 68, (slice(None),), (-456, 307))
# A word this small is still found when the size is 2 % off, so it is looked for at
# every other size only.
RECORD_STEP = SCALE_STEP**2
# How far from its place each RECORD is looked for, in game coordinates: first after a
# rough hit, when the size may be 2 % off, then once more from where both were found.
RECORD_SLACKS = (14, 4)


def _match(gray: Image, picture: Picture, landmark: Landmark) -> float:
    """Return how well the weakest part of the landmark matches at this place."""
    image = load_image(landmark.image)
    height, width = image.shape
    return min(
        best_match(seen[:, p], image[:, p])[0]
        for x, y in landmark.places
        for seen in [picture.cut(gray, x, y, width, height)]
        for p in landmark.parts
    )


def _fine_tune(
    gray: Image, picture: Picture, landmark: Landmark
) -> tuple[float, Picture]:
    """Nudge the place and scale for as long as the match improves."""
    best = _match(gray, picture, landmark)
    height, width = load_image(landmark.image).shape
    across, down = landmark.twin or (0, 0)
    middle_x = landmark.x + (width + across) / 2
    middle_y = landmark.y + (height + down) / 2
    for step in (1.0, 0.5, 0.25, 0.12):
        improved = True
        while improved:
            improved = False
            move, grow = step * picture.scale, 1 + step * 0.01
            # Growing keeps the landmark's middle in place.
            tries = [
                replace(picture, left=picture.left + move),
                replace(picture, left=picture.left - move),
                replace(picture, top=picture.top + move),
                replace(picture, top=picture.top - move),
            ]
            for scale in (picture.scale * grow, picture.scale / grow):
                change = picture.scale - scale
                tries.append(
                    Picture(
                        picture.left + middle_x * change,
                        picture.top + middle_y * change,
                        scale,
                    )
                )
            for candidate in tries:
                match = _match(gray, candidate, landmark)
                if match > best + 1e-4:
                    best, picture, improved = match, candidate, True
    return best, picture


def _search(gray: Image, landmark: Landmark) -> Picture | None:
    """Look for the landmark at every size, largest first as that is quickest."""
    height, width = gray.shape
    template = load_image(landmark.image)
    best_rough, best_picture = MIN_ROUGH, None
    scale = height / LEAST_HEIGHT * SCALE_STEP
    while scale >= SMALLEST_SCALE:
        size = (round(width / scale), round(height / scale))
        method = cv2.INTER_AREA if scale > 1 else cv2.INTER_LINEAR
        small = cv2.resize(gray, size, interpolation=method)
        rough, x, y = best_match(small, template)
        if rough > best_rough:
            left, top = (x - landmark.x) * scale, (y - landmark.y) * scale
            best_rough, best_picture = rough, Picture(left, top, scale)
        elif best_rough > GOOD_ROUGH:
            break  # past the peak
        scale /= SCALE_STEP
    if best_picture is None:
        return None
    match, picture = _fine_tune(gray, best_picture, landmark)
    return picture if match >= MIN_FOUND else None


def _from_records(gray: Image, picture: Picture, slack: int) -> Picture:
    """Return the picture's place and size from where both RECORDs are, near here."""
    image = load_image(RECORDS.image)
    height, width = image.shape
    found = []
    for x, y in RECORDS.places:
        area = picture.cut(
            gray, x - slack, y - slack, width + 2 * slack, height + 2 * slack
        )
        _, across, down = best_match(area, image)
        found.append(
            (
                picture.left + (x - slack + across) * picture.scale,
                picture.top + (y - slack + down) * picture.scale,
            )
        )
    (left, top), (twin_left, twin_top) = found
    scale = hypot(twin_left - left, twin_top - top) / hypot(*(RECORDS.twin or (1, 1)))
    return Picture(left - RECORDS.x * scale, top - RECORDS.y * scale, scale)


def _search_stadium(gray: Image) -> Picture | None:
    """Look for the stadium screen at every size, by one of its RECORDs."""
    height, width = gray.shape
    image = load_image(RECORDS.image)
    best_rough, best = MIN_ROUGH, None
    scale = height / LEAST_HEIGHT * SCALE_STEP
    while scale >= SMALLEST_SCALE:
        if scale > 1:
            size = (round(width / scale), round(height / scale))
            small = cv2.resize(gray, size, interpolation=cv2.INTER_AREA)
            rough, x, y = best_match(small, image)
            x, y = x * scale, y * scale
        else:
            # Shrinking the word is much quicker than enlarging the whole window.
            size = (round(image.shape[1] * scale), round(image.shape[0] * scale))
            word = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
            rough, x, y = best_match(gray, word)
        if rough > best_rough:
            best_rough, best = rough, (x, y, scale)
        elif best_rough > GOOD_ROUGH:
            break  # past the peak
        scale /= RECORD_STEP
    if best is None:
        return None
    x, y, scale = best
    # The RECORD that was found may be either of the two.
    found = []
    for across, down in RECORDS.places:
        picture = Picture(x - across * scale, y - down * scale, scale)
        for slack in RECORD_SLACKS:
            picture = _from_records(gray, picture, slack)
        found.append(_fine_tune(gray, picture, RECORDS))
    match, picture = max(found, key=lambda each: each[0])
    # VISITOR and HOME must be there as well.
    return picture if match >= MIN_FOUND and is_stadium(gray, picture) else None


def find_picture(frame: Image) -> Picture | None:
    """Search the whole frame for the game picture.

    By the scoreboard, or else by the stadium screen.
    """
    gray = to_gray(frame)
    found = _search(gray, LABELS)
    return found if found is not None else _search_stadium(gray)


def may_be_play_calling(frame: Image, picture: Picture | None = None) -> bool:
    """Tell, quickly enough for every frame, whether a full search is worth it.

    With the game's last known picture, only a scoreboard of about that size counts, and
    a snowy field does not.
    """
    least, least_green = MIN_GRAY, 0.0
    if picture is not None:
        shown = GAME_WIDTH * GAME_HEIGHT * picture.scale**2
        share = shown / (frame.shape[0] * frame.shape[1])
        least, least_green = MIN_GRAY_PICTURE * share, MIN_GREEN_PICTURE * share
    some = frame[::12, ::12, :3].astype(np.int16)
    lightest, darkest = some.max(axis=2), some.min(axis=2)
    gray = (
        (lightest - darkest < GRAY_TINT)
        & (darkest >= GRAY_DARKEST)
        & (lightest <= GRAY_LIGHTEST)
    )
    return float(gray.mean()) >= least and green_share(some) >= least_green


def still_there(frame: Image, picture: Picture) -> bool:
    """Tell whether the scoreboard is still where it was found."""
    return _match(frame, picture, LABELS) >= MIN_STILL_THERE


def cut_sides(frame: Image, picture: Picture) -> Image:
    """Cut the strips just left and right of the picture, as one row of pixels."""

    def column(x: float) -> int:
        return max(round(picture.left + x * picture.scale), 0)

    top = max(round(picture.top + SIDE_TOP * picture.scale), 0)
    bottom = max(round(picture.top + SIDE_BOTTOM * picture.scale), 0)
    right = GAME_WIDTH + SIDE_GAP
    strips = (
        frame[top:bottom, column(-SIDE_GAP - SIDE_WIDTH) : column(-SIDE_GAP)],
        frame[top:bottom, column(right) : column(right + SIDE_WIDTH)],
    )
    # An empty strip, at the window's edge, has nothing to convert.
    return np.concatenate([to_gray(s).ravel() for s in strips if s.size] or [EMPTY])


def same_sides(before: Image, now: Image) -> bool:
    """Tell whether the strips beside the picture are unchanged."""
    if before.shape != now.shape:
        return False
    if not now.size:
        return True  # the picture fills the window, so it cannot have moved
    changed = cv2.absdiff(before, now) > SIDE_NOISE
    return float(changed.mean()) <= MAX_SIDE_CHANGE
