"""Know the screens that come before a kickoff with no score screen.

The stadium screen shows a photo of the stadium with both teams' names. The coin toss
follows it: a black screen with a square in the middle and small boxes below it. One
to three all-black frames show wherever one screen follows another.

The images of the stadium screen's labels are cut from the league's recording of 48W2
Redskins @ Eagles.
"""

from dataclasses import dataclass
from enum import Enum
from functools import cache

import numpy as np

from athc.scorebug.picture import Image, Picture, best_match, load_image
from athc.scorebug.video.template_matching import (
    Font,
    assemble,
    has_templates,
    lay_out,
    likeness,
    measure,
)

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
# ones: the visitors' at the top, the home team's at the bottom. The words are centered
# in the room between the helmet and the box: x, y, width and height in the game's own
# pixels.
TEAM_WORDS = (
    (190, 76, 300, 30),
    (190, 98, 300, 46),
    (150, 398, 300, 30),
    (150, 420, 300, 46),
)
# The words are brighter than most of the photo behind them. What is darker than this is
# raised to it, so that the dark parts of the photo do not count. The words of two
# stadiums are at 0.80 or more at every player size and in a bad stream with anything
# from 60 to 100 here, at 0.73 without it, and at 0.69 with 140.
PHOTO_GRAY = 100
# Each team's record, below its box's label RECORD: the visitors', then the home team's,
# as x, y, width and height in the game's own pixels.
RECORD_PLACES = ((516, 76, 88, 24), (37, 397, 88, 24))
# What is darker than this is raised to it, as for the words. Theirs would cut parts of
# these thinner digits away in a small video.
RECORD_GRAY = 50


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


def cut_teams(frame: Image, picture: Picture) -> tuple[Image, Image, Image, Image]:
    """Cut the visitors' city and nickname, then the home team's.

    Each comes in gray, in the game's own pixels, with little left of the photo.
    """
    pixels = picture.in_game_pixels()
    away_city, away_nickname, home_city, home_nickname = (
        np.maximum(pixels.cut(frame, *area), PHOTO_GRAY) for area in TEAM_WORDS
    )
    return away_city, away_nickname, home_city, home_nickname


def cut_records(frame: Image, picture: Picture) -> tuple[Image, Image]:
    """Cut the visitors' record, then the home team's, as `cut_teams` cuts the names."""
    pixels = picture.in_game_pixels()
    away, home = (
        np.maximum(pixels.cut(frame, *place), RECORD_GRAY) for place in RECORD_PLACES
    )
    return away, home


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
# The sentence itself, in the game's own pixels: x, y, width and height.
BOX_TEXT = 242, 342, 150, 78
# The game puts words on a line while it is no wider than this, and starts the next line
# so many rows lower.
BOX_LINE, LINE_HEIGHT = 130, 12
# The empty columns at the left and at the right of the widest line. They count too.
BOX_ROOM = 3, 5
# The word "chooses" tells the sentence from anything else: it is at 0.83 and up on 164
# boxes of 11 recordings, 123 of them squeezed like a bad stream, and at 0.69 at most on
# the 88 other screens of the tests.
CHOOSES_SURE = 0.76
# On those boxes the right sentence is at 0.86 and up, and 0.05 and more ahead of the
# best one with another city or choice. If a team's name was misread before, the right
# one is not among them: with other pairs of teams, 3 of 100 still pass both limits.
SENTENCE_SURE = 0.8
MIN_LEAD = 0.02


class Choice(Enum):
    """What a team chose at the coin toss."""

    RECEIVE = "receive"
    KICK = "kick"
    GOAL = "goal"


# How the sentence ends for each choice, after "<TEAM>: <City> chooses to ". The team
# before the colon is the other one, which is asked next.
ENDINGS = {
    Choice.RECEIVE: ("receive. Choose goal to defend.",),
    Choice.KICK: ("kick. Choose goal to defend.",),
    Choice.GOAL: (
        "defend North goal. Choose to receive or kick?",
        "defend South goal. Choose to receive or kick?",
    ),
}


@dataclass(frozen=True)
class Toss:
    """What the sentence box says: the city that chose, and what it chose. Both are None
    if it does not tell for sure."""

    city: str | None
    choice: Choice | None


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
    """Cut the sentence out of its box, in the game's own pixels."""
    return picture.in_game_pixels().cut(frame, *BOX_TEXT)


def _break_lines(text: str) -> list[str]:
    """Break a text into the lines that the box shows it in."""
    lines: list[str] = []
    for word in text.split():
        if lines and measure(Font.BOX, f"{lines[-1]} {word}") <= BOX_LINE:
            lines[-1] += f" {word}"
        else:
            lines.append(word)
    return lines


@cache
def _lay_out_chooses() -> tuple[Image, ...]:
    """Return the word that every sentence has."""
    word = assemble(Font.BOX, "chooses")
    return lay_out(word, sum(BOX_ROOM) + word.shape[1])


@cache
def _lay_out_sentence(asked: str, city: str, ending: str) -> tuple[Image, ...]:
    """Return the sentence as its box shows it, down to the line with the choice.

    `asked` is the team before the colon.
    """
    lines = _break_lines(f"{asked.upper()}: {city} chooses to {ending}")
    choice = ending.split()[0]
    last = next(row for row, line in enumerate(lines) if choice in line.split())
    words = [assemble(Font.BOX, line) for line in lines[: last + 1]]
    page = np.zeros((LINE_HEIGHT * len(words), BOX_LINE), np.float32)
    for row, word in enumerate(words):
        part = page[row * LINE_HEIGHT :][: word.shape[0], : word.shape[1]]
        part[:] = word[:, : part.shape[1]]
    left, right = BOX_ROOM
    return lay_out(page, left + BOX_LINE + right, left)


def read_toss(box: Image, away: str | None, home: str | None) -> Toss | None:
    """Read who chose what from the picture of the sentence; None if it is none.

    The sentence is always the same, so each one that these two teams can have is put
    together and matched as a whole. Without two different teams it cannot tell who
    chose what.
    """
    if likeness(box, _lay_out_chooses()) < CHOOSES_SURE:
        return None
    unclear = Toss(None, None)
    if away is None or home is None or away == home:
        return unclear
    if not has_templates(Font.BOX, away + home):
        return unclear
    alike = {
        Toss(city, choice): max(
            likeness(box, _lay_out_sentence(asked, city, ending)) for ending in endings
        )
        for city, asked in ((away, home), (home, away))
        for choice, endings in ENDINGS.items()
    }
    best, second, *_ = sorted(alike, key=alike.__getitem__, reverse=True)
    is_clear = alike[best] >= SENTENCE_SURE and alike[best] - alike[second] >= MIN_LEAD
    return best if is_clear else unclear


def away_kicks(toss: Toss, away: str | None, home: str | None) -> bool | None:
    """Tell whether the visitors kick off; None if the box does not tell.

    It does not tell after a choice of goal, nor if the city is not clearly one of the
    two: an unknown city, or two teams of the same one.
    """
    if toss.choice is Choice.GOAL or away is None or home is None:
        return None
    is_away, is_home = toss.city == away, toss.city == home
    if is_away == is_home:
        return None
    # The team that chose to receive does not kick.
    return is_away if toss.choice is Choice.KICK else is_home
