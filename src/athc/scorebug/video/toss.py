"""Know the screens that come before a kickoff with no score screen.

The stadium screen shows a photo of the stadium with both teams' names. The coin toss
follows it: a black screen with a square in the middle and small boxes below it. One
to three all-black frames show wherever one screen follows another.

The images of the stadium screen's labels are cut from the league's recording of 48W2
Redskins @ Eagles.
"""

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from enum import Enum

import numpy as np

from athc.scorebug.picture import Image, Picture, best_match, load_image
from athc.scorebug.teams import CITY_LIKENESS

# How much of the field view is black, measured on every frame of 48W2 Redskins @
# Eagles, 48W7 Broncos @ Jaguars and 48W12 Cardinals @ 49ers: all of it on 528 of 529
# all-black frames, 72.2 % to 97.1 % on the coin toss, 73.4 % to 74.2 % where the
# referee shows on a black screen, as at a timeout, and 54.0 % at most on any other
# frame, which is the halftime screen.
# A pixel is black if its gray is below BLACK_BELOW: at 8 the other frames end at
# 15.5 % and at 48 at 69.1 %, and the coin toss hardly moves.
# The game's own window has light edges at both sides of the view. With them an
# all-black frame was only 99.0 % black, so the outer columns are left out.
BLACK_BELOW = 24
VIEW_EDGE = 8
DARK_SHARE = 0.63
BLANK_SHARE = 0.99


def _black_share(view: Image) -> float:
    """Return how much of the view is black, without the window's edges."""
    inside = view[:, VIEW_EDGE:-VIEW_EDGE]
    return float((inside < BLACK_BELOW).mean())


def is_dark(view: Image) -> bool:
    """Tell whether most of the field view is black, as on the coin toss."""
    return _black_share(view) >= DARK_SHARE


def is_blank(view: Image) -> bool:
    """Tell whether all of the field view is black, as between two screens."""
    return _black_share(view) >= BLANK_SHARE


# The stadium screen has four fixed labels: RECORD and VISITOR in a box at the top
# right, RECORD and HOME in one at the bottom left. Each label's image and its place in
# game coordinates.
STADIUM_LABELS = (
    ("stadium_record.png", 504, 68),
    ("stadium_record.png", 48, 375),
    ("stadium_visitor.png", 497, 122),
    ("stadium_home.png", 49, 430),
)
LABEL_SLACK = 4
# VISITOR and HOME lie on the photo, which shows through. On three screens of two
# stadiums the weakest label matches at 0.83 and up at every player size and at 0.73 in
# a bad stream, and on all 1235 frames of the screen in three recordings at 0.82 and
# up. On every other frame of those recordings (48W2, 48W7 and 48W12 Cardinals @ 49ers)
# the weakest of the four is 0.27 at most, though one label alone gets to 0.56.
MIN_STADIUM_MATCH = 0.5
# Each team's city, in small white capitals, and below it its nickname in big yellow
# ones: the visitors' at the top, the home team's at the bottom. The words are centered,
# so each area is as wide as the room between the helmet and the box: x, y, width and
# height in game coordinates.
TEAM_WORDS = (
    (200, 99, 260, 20),
    (200, 118, 260, 38),
    (160, 406, 260, 20),
    (160, 425, 260, 36),
)
# The words are brighter than the photo behind them, which is taken out for the text
# reader. All twelve words of three screens read right at every player size with
# anything from 130 to 165 here; at 120 a piece of the photo is read as well.
WORD_FLOOR = 140


def _match(frame: Image, picture: Picture, name: str, x: int, y: int) -> float:
    """Return how well an image matches at its place, give or take a little."""
    image = load_image(name)
    height, width = image.shape
    area = picture.cut(
        frame,
        x - LABEL_SLACK,
        y - LABEL_SLACK,
        width + 2 * LABEL_SLACK,
        height + 2 * LABEL_SLACK,
    )
    return best_match(area, image)[0]


def is_stadium(frame: Image, picture: Picture) -> bool:
    """Tell whether this frame is the stadium screen, by its four labels."""
    return all(
        _match(frame, picture, name, x, y) >= MIN_STADIUM_MATCH
        for name, x, y in STADIUM_LABELS
    )


def _cut_word(
    frame: Image, picture: Picture, x: int, y: int, width: int, height: int
) -> Image:
    """Cut a word of the stadium screen, black wherever it is not bright."""
    word = picture.cut(frame, x, y, width, height)
    return np.where(word >= WORD_FLOOR, word, 0).astype(np.uint8)


def cut_teams(frame: Image, picture: Picture) -> tuple[Image, Image, Image, Image]:
    """Cut the visitors' city and nickname, then the home team's, for the text reader.

    Each comes in gray at game size, without the photo behind it.
    """
    away_city, away_nickname, home_city, home_nickname = (
        _cut_word(frame, picture, *area) for area in TEAM_WORDS
    )
    return away_city, away_nickname, home_city, home_nickname


# The coin toss's own parts, in game coordinates: x, y, width and height. How much of
# each is lit, which is anything not black, was measured on every dark frame of seven
# recordings: 48W2, 48W7, 48W8 Eagles @ Seahawks, 48W12, 48W13 Chargers @ Broncos and
# both games of 48W15, Falcons @ Eagles and Broncos @ Steelers.
# The square of the referee and the coin shows at the start of a game and before
# overtime, and not at halftime. The menu of the second half sits higher than the other
# boxes, so only the part of the square that no box reaches is looked at: 99 % of it
# and up is lit with the square, and nothing without.
SQUARE_AREA = 225, 70, 168, 170
MIN_SQUARE_LIT = 0.5
# The box with the sentence starts at row 355, and is as high as its text is long. Some
# recordings draw it gray, others only its text and its two buttons, on black. It
# reaches lower than the heads-or-tails box, which ends at row 403: there 51 % and up
# is lit with the sentence box, and nothing with the heads-or-tails box, the coin alone
# or the referee on a black screen. The menu reaches there as well, but starts higher:
# above the box 52 % and up is lit with the menu, and nothing with the sentence box.
BOX_LOW = 246, 410, 126, 30
ABOVE_BOX = 224, 300, 170, 50
MIN_BOX_LIT = 0.3
MOST_LIT_ABOVE = 0.2
# The sentence itself, without the wind's line and the two buttons below it. Windows'
# text reader read every one of the 1965 frames with the box, in those seven
# recordings, as "<City> chooses to receive". It still reads the four boxes of the
# tests in a player 0.75 times as big as the recording, and no longer at 0.65, nor in
# the tests' bad stream.
BOX_TEXT = 245, 357, 128, 58
SENTENCE = re.compile(r"chooses\s+to\s+(receive|kick|defend)", re.IGNORECASE)


class Choice(Enum):
    """What a team chose at the coin toss."""

    RECEIVE = "receive"
    KICK = "kick"
    GOAL = "goal"


@dataclass(frozen=True)
class Toss:
    """What the sentence box says: the city that chose, and what it chose."""

    city: str
    choice: Choice


# The coin toss starts with a box that has two buttons, Heads and Tails. Each button's
# image and its place in game coordinates. Heads is cut from 48W2 Redskins @ Eagles and
# Tails from 48W7 Broncos @ Jaguars, each where the mouse pointer is on the other one.
HEADS_TAILS = (("toss_heads.png", 253, 374), ("toss_tails.png", 316, 374))
# The pointer may lie on one of the two buttons. That one matches at 0.87 and up and the
# other at 0.97 and up, at every player size; in a bad stream both match at 0.77 and up.
# The menu that follows has buttons of the same look, and its weaker one matches at
# 0.66 at most. Nothing else gets past 0.58.
MIN_HEADS_TAILS_MATCH = 0.72


def is_heads_or_tails(frame: Image, picture: Picture) -> bool:
    """Tell whether the coin toss asks for heads or tails, by its two buttons."""
    return all(
        _match(frame, picture, name, x, y) >= MIN_HEADS_TAILS_MATCH
        for name, x, y in HEADS_TAILS
    )


def _lit(frame: Image, picture: Picture, area: tuple[int, int, int, int]) -> float:
    """Return how much of an area is not black."""
    return float((picture.cut(frame, *area) >= BLACK_BELOW).mean())


def has_square(frame: Image, picture: Picture) -> bool:
    """Tell whether the square of the referee and the coin is on a dark frame."""
    return _lit(frame, picture, SQUARE_AREA) >= MIN_SQUARE_LIT


def has_box(frame: Image, picture: Picture) -> bool:
    """Tell whether the box with the sentence is on a dark frame."""
    return (
        _lit(frame, picture, BOX_LOW) >= MIN_BOX_LIT
        and _lit(frame, picture, ABOVE_BOX) <= MOST_LIT_ABOVE
    )


def cut_box(frame: Image, picture: Picture) -> Image:
    """Cut the sentence out of its box, for the text reader."""
    return picture.cut(frame, *BOX_TEXT)


def parse_toss(text: str) -> Toss | None:
    """Read who chose what from the sentence; None if the text is no such sentence.

    The game writes "<TEAM>: <City> chooses to receive.", "... to kick." or "... to
    defend North goal.". The team before the colon is the one that is asked next.
    """
    text = " ".join(text.split())
    found = SENTENCE.search(text)
    if found is None:
        return None
    words = text[: found.start()].rsplit(":", 1)[-1].split()
    # The colon may be read as something else. The team before it is in capitals, and
    # the city is not.
    while words and _is_in_capitals(words[0]):
        del words[0]
    choices = {"receive": Choice.RECEIVE, "kick": Choice.KICK, "defend": Choice.GOAL}
    return Toss(" ".join(words), choices[found[1].lower()])


def _is_in_capitals(word: str) -> bool:
    """Tell whether a word of two letters or more has no small letter."""
    letters = [letter for letter in word if letter.isalpha()]
    return len(letters) > 1 and all(letter.isupper() for letter in letters)


def _is_city(read: str, city: str) -> bool:
    """Tell whether a city that was read is this one, give or take a slip."""
    return SequenceMatcher(None, read.lower(), city.lower()).ratio() >= CITY_LIKENESS


def away_kicks(toss: Toss, away: str | None, home: str | None) -> bool | None:
    """Tell whether the visitors kick off; None if the box does not tell.

    It does not tell after a choice of goal, nor if the city is not clearly one of the
    two: an unknown city, or two teams of the same one.
    """
    if toss.choice is Choice.GOAL or away is None or home is None:
        return None
    is_away, is_home = _is_city(toss.city, away), _is_city(toss.city, home)
    if is_away == is_home:
        return None
    # The team that chose to receive does not kick.
    return is_away if toss.choice is Choice.KICK else is_home
