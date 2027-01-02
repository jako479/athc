"""Know the game's screens, the end of a play, an injury and a kick.

Halftime and the end of the game carry a label in the top right corner. The label images
are the ones that athc's auto-continue tool looks for, shrunk to game coordinates. The
game's main menu has such a label too, cut from a screenshot of the game's own window.

A play ends with the referee's picture, or a report with two buttons below it. The image
of the buttons comes from the game log creator.

With a penalty to accept or decline there are words below the referee. Their image is
cut from the test frame `penalty_choice`, of 48W4 Giants @ Jaguars. At the end of a
quarter he says so there. Those three images are cut from 48W18 Dolphins @ Bengals,
48W15 Broncos @ Steelers and 48W2 Redskins @ Eagles.

A scoreboard whose words and numbers did not render is known by its colors.

An injury message is a dark box in the bottom right corner. The images of its two lower
corners are cut from the league's recording of 48W4 Giants @ Jaguars.
"""

from functools import cache

import cv2
import numpy as np

from athc.scorebug.picture import (
    GAME_WIDTH,
    Image,
    Picture,
    best_match,
    load_image,
    match_part,
)

# Where each label's corner sits, in game coordinates.
LABELS = {"halftime.png": (500, 22), "results.png": (491, 22)}
SLACK = 4
# The labels match at 0.9 and up on their own screens, however blurry, and at 0.51 at
# most elsewhere.
MIN_MATCH = 0.62
# The main menu's label is in the same corner. The other menus have the same green tab
# there, with other words. It matches at 0.85 and up on the main menu, even in a bad
# stream, and on every other frame at 0.32 at most, or 0.35 in a bad stream.
MAIN_MENU_LABEL = 500, 22
MIN_MAIN_MENU_MATCH = 0.59

# The referee's picture is a clip from the game's FLC folder, in four versions. He
# moves, but both sides of the photo behind him do not, whatever the camera on the field
# does. In the snow the white lines hardly show, so there the picture's frame is
# included. These match at 0.90 and up when he is there, and at 0.56 at most otherwise.
REFEREE_SIDES = {
    "grass": ((196, 49), (377, 49)),
    "turf": ((196, 49), (377, 49)),
    "rain": ((196, 49), (377, 49)),
    "snow": ((192, 45), (376, 45)),
}
MIN_REFEREE_MATCH = 0.68
# With a penalty the words "please choose:" are below him, after the team that chooses:
# x, y, width and height of where they can be, as the team's name moves them sideways.
# They match at 0.78 and up with all six penalties in 48W1 and 48W4, still at 0.71 with
# two of them in a bad stream, and at 0.48 at most with any other picture of him.
PENALTY_WORDS_AREA = 190, 318, 270, 25
MIN_PENALTY_MATCH = 0.63
# What he says when a quarter is over, and where it starts. Each text is in the middle,
# so "End of game" starts five columns left of "End of half". That is why these have
# less slack: the game can end in overtime with time left on the clock.
# On every picture of him in five games they match at 0.90 and up, and at 0.78 and up in
# a bad stream. Anything else he says matches at 0.53 at most.
QUARTER_ENDS = {
    "end_of_quarter.png": (258, 311),
    "end_of_half.png": (271, 310),
    "end_of_regulation.png": (233, 311),
}
END_SLACK = 3
MIN_END_MATCH = 0.65
# The field shows through between the buttons. They match at 0.79 and up, and anything
# else at 0.69 at most, or 0.70 in a bad stream: the end line of an end zone.
# The longer the report, the lower the buttons: they start at row 111 below five lines
# of text, and 11.4 rows lower for each line more. The longest report in both recordings
# has 13 lines. Their area takes a report of 1 to 21 lines: x, y, width and height.
# It ends above the two buttons of a penalty to choose. Those start at row 335 and match
# at up to 0.76, so only their place tells that they are no report.
BUTTONS_AREA = 190, 61, 236, 263
MIN_BUTTONS_MATCH = 0.73
# The play-calling screen without anything on it to read: the green strip of the
# scoreboard, and the gray lists of plays above and below it, as x, y, width and height.
# The names of the plays and the numbers lie on them, so half of each place is enough.
# Measured on the first five minutes of 48W1 and 48W4: 0.85 and up on every scoreboard,
# 0.14 at most in the weakest place of any other screen; 0.78 against 0.13 in a bad
# stream. The bars with the names and the upper buttons are left out: at times they are
# black for a frame.
STRIP_AREA = 10, 222, 590, 54
PLAYS_AREAS = (28, 108, 562, 94), (28, 290, 562, 94)
MIN_COLORED = 0.5
# The green is at least this bright, and stands out this much from red and blue.
LEAST_GREEN, GREEN_LEAD = 45, 25
# The gray is this bright in all three colors, and they are this close together.
DARKEST_GRAY, LIGHTEST_GRAY, GRAY_TINT = 90, 170, 20
# This is asked on every frame of the field, so only every so many pixels are looked at.
COLOR_STEP = 4

# An injury message names the player in blue or red. Its box grows upward with the text,
# and the field shows through it. So only its two lower corners are compared, and only
# what is dark in them: its text, the field and the lines and numbers on the field are
# all brighter than the box, and count as equally bright. Both corners match at 0.62 and
# up on every message in both recordings, and still at 0.50 in a bad stream. Anything
# else matches at 0.42 at most, which is an end zone with dark letters.
INJURY_CORNERS = {"injury_left.png": (371, 446), "injury_right.png": (568, 446)}
BRIGHTEST_IN_BOX = 32
MIN_INJURY_MATCH = 0.46
# The player's own controls can lie over the message, with a button right on a corner:
# on YouTube that is so in a player about as big as the recordings. The box has a black
# edge, which the buttons leave mostly free. So a corner also counts by its edge alone:
# the lowest INJURY_EDGE rows of its image, and as many columns at the side of the box.
# A dark end zone has such edges as well, 0.73 at a kickoff, so they only count while
# the report of the play is up, as it was with every message. With a report up the
# edges match at 0.88 and up on every message in both recordings, at 0.73 and up on
# eleven screenshots with YouTube's controls over one, and at 0.31 at most on every
# other frame.
INJURY_EDGE = 8
# The side of the box is at the left of the left corner's image, at the right of the
# right one's.
INJURY_SIDES = {
    "injury_left.png": slice(None, INJURY_EDGE),
    "injury_right.png": slice(-INJURY_EDGE, None),
}
# At a kickoff the camera stands still until the kick, then moves for the first time: it
# cuts to the far end, or follows an onside kick. Measured on 47 kickoffs in five games,
# sun and wet, as the share of the picture that changed since the frame before: 0.6 % at
# most standing still, 2.2 % at most while the kicking team runs up, and 11.1 % to
# 40.8 % at the kick.
# Measured again on 69 kickoffs in seven games, with 9 squib kicks, 6 onside kicks and a
# game in snow: 2.4 % at most before the kick, 6.9 % to 54.8 % at it. Onside kicks are
# the weakest. On snow only what is painted on the field changes, and without the end
# zone one kick would have been near 5.6 %, so the limit is 5 %.
# The part of the picture that is compared, without the title bar and the clocks: x, y,
# width and height. A pixel has changed if its gray differs by more than CHANGED_BY.
VIEW_AREA = 0, 60, GAME_WIDTH, 340
CHANGED_BY = 25
KICK_SHARE = 0.05
# A YouTube video that is paused or played on has a big icon in its middle for a moment,
# which in a small player looks nearly like a kick. So what changes there does not
# count. The icon's circle is 52 pixels of the page in radius: 41 of the game's in a
# middle-sized player, 66 in the smallest one that was measured. It is in the middle of
# the video, which is up to 9 rows below the middle of the game, as a recording may
# leave out the title bar: x, y and radius.
MIDDLE = 308, 245, 75


def _match(
    frame: Image,
    picture: Picture,
    name: str,
    x: int,
    y: int,
    brightest: int = 255,
    slack: int = SLACK,
) -> float:
    """Return how well an image matches at its place, give or take a little.

    Anything brighter than `brightest` counts as that bright, in the image and in the
    frame.
    """
    image = np.minimum(load_image(name), brightest)
    area = _cut_around(frame, picture, image, x, y, brightest, slack)
    return best_match(area, image)[0]


def _cut_around(
    frame: Image,
    picture: Picture,
    image: Image,
    x: int,
    y: int,
    brightest: int,
    slack: int = SLACK,
) -> Image:
    """Cut the place of an image with a little around it, no brighter than asked."""
    height, width = image.shape
    area = picture.cut(
        frame, x - slack, y - slack, width + 2 * slack, height + 2 * slack
    )
    return np.minimum(area, brightest)


def is_break(frame: Image, picture: Picture) -> bool:
    """Tell whether this frame is the halftime or the end-of-game screen."""
    return any(
        _match(frame, picture, name, *place) >= MIN_MATCH
        for name, place in LABELS.items()
    )


def is_main_menu(frame: Image, picture: Picture) -> bool:
    """Tell whether this frame is the game's main menu."""
    match = _match(frame, picture, "main_menu.png", *MAIN_MENU_LABEL)
    return match >= MIN_MAIN_MENU_MATCH


def is_referee_up(frame: Image, picture: Picture) -> bool:
    """Tell whether the referee is on screen."""
    for ground, (left, right) in REFEREE_SIDES.items():
        if (
            _match(frame, picture, f"referee_{ground}_left.png", *left)
            >= MIN_REFEREE_MATCH
            and _match(frame, picture, f"referee_{ground}_right.png", *right)
            >= MIN_REFEREE_MATCH
        ):
            return True
    return False


def is_penalty_up(frame: Image, picture: Picture) -> bool:
    """Tell whether the words of a penalty are below the referee.

    Only the words, so this counts only while he is up: the coin toss has them too.
    """
    area = picture.cut(frame, *PENALTY_WORDS_AREA)
    return best_match(area, load_image("please_choose.png"))[0] >= MIN_PENALTY_MATCH


def is_quarter_over(frame: Image, picture: Picture) -> bool:
    """Tell whether the referee says that a quarter, a half or regulation is over.

    Only his words, so this counts only while he is up.
    """
    return any(
        _match(frame, picture, name, x, y, slack=END_SLACK) >= MIN_END_MATCH
        for name, (x, y) in QUARTER_ENDS.items()
    )


def is_report_up(frame: Image, picture: Picture) -> bool:
    """Tell whether the report of the play is on screen, by its two buttons."""
    area = picture.cut(frame, *BUTTONS_AREA)
    return best_match(area, load_image("result_buttons.png"))[0] >= MIN_BUTTONS_MATCH


def _sample(frame: Image, picture: Picture, area: tuple[int, int, int, int]) -> Image:
    """Return every few pixels of an area, in color; black outside the frame."""

    def places(start: int, length: int, offset: float) -> np.ndarray:
        middles = np.arange(start, start + length, COLOR_STEP) + 0.5
        return np.rint(offset + middles * picture.scale - 0.5).astype(int)

    x, y, width, height = area
    rows, columns = places(y, height, picture.top), places(x, width, picture.left)
    seen_rows = (rows >= 0) & (rows < frame.shape[0])
    seen_columns = (columns >= 0) & (columns < frame.shape[1])
    # Wide enough for the difference of two colors.
    sample = np.zeros((len(rows), len(columns), 3), np.int16)
    seen = frame[np.ix_(rows[seen_rows], columns[seen_columns])]
    sample[np.ix_(seen_rows, seen_columns)] = seen[..., :3]
    return sample


def green_share(sample: Image) -> float:
    """Return how much of an area is as green as the scoreboard's strip.

    The sample needs numbers wide enough for the difference of two colors.
    """
    blue, green, red = np.moveaxis(sample, -1, 0)
    counts = (green >= LEAST_GREEN) & (green - np.maximum(blue, red) >= GREEN_LEAD)
    return float(counts.mean())


def _is_strip(sample: Image) -> bool:
    """Tell whether an area is mostly as green as the scoreboard's strip."""
    return green_share(sample) >= MIN_COLORED


def _is_plays(sample: Image) -> bool:
    """Tell whether an area is mostly as gray as the lists of plays."""
    darkest, lightest = sample.min(axis=-1), sample.max(axis=-1)
    counts = (
        (darkest >= DARKEST_GRAY)
        & (lightest <= LIGHTEST_GRAY)
        & (lightest - darkest <= GRAY_TINT)
    )
    return float(counts.mean()) >= MIN_COLORED


def is_unrendered_scoreboard(frame: Image, picture: Picture) -> bool:
    """Tell whether this frame has the colors of the scoreboard's screen.

    For a scoreboard that cannot be read, as nothing or not all of it was drawn.
    """
    return _is_strip(_sample(frame, picture, STRIP_AREA)) and all(
        _is_plays(_sample(frame, picture, area)) for area in PLAYS_AREAS
    )


def cut_view(frame: Image, picture: Picture) -> Image:
    """Cut the part of the picture that shows the field, in gray at game size."""
    return picture.cut(frame, *VIEW_AREA)


@cache
def _outside_middle(height: int, width: int) -> Image:
    """Return a mask of a view of this size: 0 in the middle, 1 around it."""
    outside = np.ones((height, width), np.uint8)
    x, y, radius = MIDDLE
    rows, columns = np.ogrid[:height, :width]
    outside[(columns - x) ** 2 + (rows + VIEW_AREA[1] - y) ** 2 <= radius**2] = 0
    return outside


def without_middle(changed: Image) -> Image:
    """Return a mask of what changed in a view without what changed in the middle."""
    return changed * _outside_middle(*changed.shape)


def is_kick(before: Image, after: Image) -> bool:
    """Tell whether the camera moved from one view to the next, as it does at a kick."""
    changed = cv2.absdiff(before, after) > CHANGED_BY
    return float(without_middle(changed).mean()) >= KICK_SHARE


def is_injury_up(frame: Image, picture: Picture) -> bool:
    """Tell whether an injury message is on screen, by the lower corners of its box."""
    if all(
        _match(frame, picture, name, *place, BRIGHTEST_IN_BOX) >= MIN_INJURY_MATCH
        for name, place in INJURY_CORNERS.items()
    ):
        return True
    # The player's controls may lie on the corners.
    return _is_box_edge_there(frame, picture) and is_report_up(frame, picture)


def _is_box_edge_there(frame: Image, picture: Picture) -> bool:
    """Tell whether both lower corners show the edge of a box."""
    return all(
        _match_edge(frame, picture, name, *place) >= MIN_INJURY_MATCH
        for name, place in INJURY_CORNERS.items()
    )


def _match_edge(frame: Image, picture: Picture, name: str, x: int, y: int) -> float:
    """Return how well the edge in a corner's image matches at its place."""
    image = np.minimum(load_image(name), BRIGHTEST_IN_BOX)
    edge = np.zeros(image.shape, bool)
    edge[-INJURY_EDGE:] = True
    edge[:, INJURY_SIDES[name]] = True
    area = _cut_around(frame, picture, image, x, y, BRIGHTEST_IN_BOX)
    return float(match_part(area, image, edge).max())
