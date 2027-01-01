"""Read the quarter, the time left and the timeouts left.

All of them are on the scoreboard of the play-calling screen. The time is also on the
clock at the bottom of the field, which shows between plays.
"""

from dataclasses import dataclass, field, replace

import cv2
import numpy as np

from athc.scorebug.display import GOAL, OVERTIME, Play
from athc.scorebug.messages import progress_rarely
from athc.scorebug.picture import Image, Picture, best_match, load_image
from athc.scorebug.video.scoreboard import (
    HIGHEST,
    STRIP_X,
    STRIP_Y,
    NumberRead,
    read_number,
)

# The row "QTR: 1 2 3 4" in game coordinates, with room to spare: x, y, width and
# height. The images, from the game log creator, have a box around the one played.
QUARTER_AREA = 150, 236, 130, 22
MIN_QUARTER_MATCH = 0.55
MIN_QUARTER_LEAD = 0.10
# The word TOTAL with the numbers above and below it, mostly green, and the box's top
# and bottom edge between its corners: x, y, width and height in game coordinates.
TOTAL_AREA = 272, 238, 48, 22
BOX_EDGES = ((287, 242, 11, 2), (287, 254, 11, 2))
# How much brighter than the green both edges must be. On 41 real overtime scoreboards
# they were 51 or more, at five player sizes and in the tests' bad stream; without the
# box it was 18 at most, on two whole games. A misplaced picture or a worse stream can
# cross this limit either way, so the box only counts when none of the four is clear.
MIN_BOX_CONTRAST = 35

# Where the game draws the minutes and the seconds, in game-window pixels.
SCOREBOARD_CLOCK = ((405, 252), (457, 252))
FIELD_CLOCK = ((55, 450), (99, 450))
# In a bad stream the right time matches at 0.6 and up, and a wrong one never leads by
# more than 0.03.
MIN_CLOCK_MATCH = 0.55
MIN_CLOCK_LEAD = 0.10
# The field clock's area in game coordinates: x, y, width and height.
FIELD_CLOCK_AREA = 48, 424, 82, 26
LONGEST_QUARTER = 15 * 60
# The game's own two-minute time: this many seconds or less on the clock, in the 2nd
# quarter, the 4th quarter or overtime.
TWO_MINUTES = 120
LATE_QUARTERS = (2, 4, OVERTIME)

TIMEOUTS_X = 408
TIMEOUTS_YS = (237, 276)
# These digits are tiny, but there are only four to tell apart.
MIN_TIMEOUTS_MATCH = 0.50
MIN_TIMEOUTS_LEAD = 0.30
# What each team has after a coin toss.
TIMEOUTS_AT_START = 3

# The down and the yards to go look the same as the timeouts.
DOWN_PLACE = 538, 237
TO_GO_PLACE = 599, 237
# An empty place looks at most 0.55 like a down, and below 0.7 a blurry down is often
# read wrong. A blurry 6 looks like an 8, so the yards need a clear lead.
MIN_DOWN_MATCH, MIN_DOWN_LEAD = 0.70, 0.20
MIN_TO_GO_MATCH, MIN_TO_GO_LEAD = 0.60, 0.40
# Near the end zone it says GOAL, which reaches further right: the L's area in game
# coordinates, and how much brighter than its surroundings the letter is.
GOAL_AREA = 594, 224, 12, 12
MIN_GOAL_CONTRAST = 25
# A kick has no down: its place is plain green. Every down, 1 to 4, has its right
# column of dots lit, so that column tells a down that is there from none, even where
# it cannot be read. The column, and the down's place with the letters beside it, which
# is mostly green: x, y, width and height in game coordinates.
DOWN_COLUMN = 518, 226, 2, 9
AROUND_DOWN = 496, 218, 40, 22
# How much brighter than the green the column is, on average. On every scoreboard frame
# of both recordings that is 1.6 at most without a down and 19 or more with one. In a
# bad stream it is 1.4 at most and 6.1 or more.
MIN_DOWN_CONTRAST = 4
# Before a try, the play-calling screen lists kicks, and each team has a button for
# two-point plays: the visitors' at the top, the home team's at the bottom. Once a team
# presses its own, it gets its other plays, and its button is for the kicks again. So
# the button of the team with the ball tells a two-point play from an extra point. The
# other team presses its own too, to choose a defense, whatever comes.
# The words on the buttons, "2-POINT PLAYS" or "SPECIAL TEAMS": where they are for the
# visitors and for the home team, and their width and height, in game coordinates. Both
# are cut from the league's recording of 48W4 Giants @ Jaguars.
TRY_BUTTONS = {True: (258, 85), False: (258, 404)}
TRY_WORDS = 88, 12
TRY_SLACK = 4
# The right words match at 0.82 and up at every player size, and at 0.69 in a bad
# stream. The wrong ones match at 0.56 at most, and at 0.46 while the button is
# pressed. The right ones lead by 0.15 or more.
MIN_TRY_MATCH = 0.62
MIN_TRY_LEAD = 0.08

# The score screen has a play clock too, in a box beside the words PLAY CLOCK: where the
# game draws it, in game-window pixels. The box is still empty on the first frame of a
# score screen, and stays empty before a kickoff.
BOARD_PLAY_CLOCK_PLACE = 599, 275
# A clear one matches at 0.62 and up, and an empty box at 0.51 at most. While both
# clocks race, a frame can be caught between two numbers: on the 167 frames of two
# racing score screens of 48W1 Broncos @ Vikings every wrong read leads by 0.17 at
# most, and all but six right ones by 0.23 and up. The digit that fails is the 6,
# which looks like a 5 or an 8 in these dots, so a 16 or a 36 is mostly left out.
MIN_BOARD_PLAY_CLOCK_MATCH = 0.60
MIN_BOARD_PLAY_CLOCK_LEAD = 0.20
# Each team has a button READY - BREAK! at the right of its plays: the visitors' at the
# top, the home team's at the bottom. Its words are white until the team has called
# its play, and dark after. Where the words are, and their width and height, in game
# coordinates. Both images are cut from frame 8760 of 48W1 Broncos @ Vikings: the lit
# words from the home team's button, the dark ones from the visitors'.
CALL_BUTTONS = {True: (500, 84), False: (500, 403)}
CALL_WORDS = 100, 13
# Measured on every score screen of the test frames, at four player sizes and in the
# tests' bad stream, some with the mouse pointer on the button: a dark button matches
# the dark words at 0.86 and up and the lit ones at 0.40 at most; a lit one matches
# the lit words at 0.62 and up and the dark ones at 0.72 at most.
MIN_DARK_MATCH = 0.80
MIN_LIT_MATCH = 0.55

# The play clock on the field, and its area in game coordinates.
PLAY_CLOCK_PLACE = 559, 450
PLAY_CLOCK_AREA = 526, 424, 42, 26

# The field shows through behind both clocks on it, so whatever is wider than a dot of
# their digits is taken out first. That leaves nothing on the field that looks like a
# clock: a real one matches at 0.56 or better, even in a bad stream, and anything else
# at 0.41 at most.
WIDER_THAN_A_DOT = np.ones((5, 5), np.uint8)
MIN_FIELD_MATCH = 0.50
MIN_FIELD_LEAD = 0.20
MIN_PLAY_CLOCK_LEAD = 0.10
# This much like a clock is worth a line in the log if it could not be read, and it is
# not gone. On the frames of five clips it matches at 0.97 and up until the snap, and at
# 0.30 at most from there on.
ALMOST_A_CLOCK = 0.42

# A football lies in the row of the team that has the ball. The area for each team, in
# game coordinates; the image comes from the game log creator.
AWAY_BALL_AREA = 115, 218, 50, 25
HOME_BALL_AREA = 115, 254, 50, 26
# It matches at 0.59 and up, and the other team's row at 0.30 at most.
MIN_BALL_MATCH = 0.40
MIN_BALL_LEAD = 0.20


@dataclass(frozen=True)
class Situation:
    """What a score screen tells besides the score; None where it is unclear."""

    quarter: int | None = None
    seconds_left: int | None = None
    away_timeouts: int | None = None
    home_timeouts: int | None = None
    down: int | None = None
    to_go: int | None = None
    away_has_ball: bool | None = None

    def filled_from(self, before: "Situation | None") -> "Situation":
        """Return this read, with what is unclear now but was clear a moment ago.

        Only for one and the same score screen: there a blurry frame may follow a
        clear one, but nothing goes blank.
        """
        if before is None:
            return self
        filled = self
        if filled.down is None:
            filled = replace(filled, down=before.down, to_go=before.to_go)
        if filled.away_has_ball is None:
            filled = replace(filled, away_has_ball=before.away_has_ball)
        return filled


@dataclass
class SituationTracker:
    """Keeps the last clear read of each part."""

    # With nothing read yet, a game is at the start of its 1st quarter.
    quarter: int | None = 1
    seconds_left: int | None = LONGEST_QUARTER
    away_timeouts: int | None = None
    home_timeouts: int | None = None
    down: int | None = None
    to_go: int | None = None
    away_has_ball: bool | None = None
    # The quarter that the 0:00 on the clock leads to, kept so that the same 0:00
    # never leads one further: a try after a touchdown on the last play of a quarter
    # has a score screen that says 0:00 and the old quarter again.
    _after_zero: int | None = field(default=None, compare=False, repr=False)

    @property
    def is_two_minute_time(self) -> bool:
        """Tell whether it is the game's two-minute time, as far as that is known."""
        left = self.seconds_left
        return (
            self.quarter in LATE_QUARTERS and left is not None and left <= TWO_MINUTES
        )

    def update(self, read: Situation) -> None:
        """Take in a score screen."""
        if read.quarter not in (None, self.quarter):
            self.quarter = read.quarter
            self.seconds_left = None  # that was the old quarter's
        if read.seconds_left is not None:
            self.seconds_left = read.seconds_left
        if read.away_timeouts is not None:
            self.away_timeouts = read.away_timeouts
        if read.home_timeouts is not None:
            self.home_timeouts = read.home_timeouts
        # These are blank for a kick, so nothing of the last play may stay.
        self.down, self.to_go = read.down, read.to_go
        self.away_has_ball = read.away_has_ball
        after = self._after_zero
        if read.quarter is not None and read.quarter not in (after, (after or 0) - 1):
            # Some other quarter: the video was wound somewhere else.
            self._after_zero = None
        self.see_time(read.seconds_left)

    def see_time(self, seconds_left: int | None) -> None:
        """Take note of the time on our clock.

        A time between 0:00 and 15:00 says that the quarter is being played, so its
        own 0:00 will be a new one.
        """
        if seconds_left is not None and 0 < seconds_left < LONGEST_QUARTER:
            self._after_zero = None

    def end_quarter(self) -> None:
        """Take in the end of a play with 0:00 on our clock: 15:00, the next quarter.

        The quarter goes up once for the same 0:00, and never past overtime.
        """
        if self._after_zero is None and self.quarter is not None:
            self._after_zero = min(self.quarter + 1, OVERTIME)
        if self._after_zero is not None:
            self.quarter = self._after_zero
        self.seconds_left = LONGEST_QUARTER

    def see_results(self, down: int, to_go: int, away_has_ball: bool | None) -> None:
        """Take in the new down that the results of a play tell.

        None for the ball leaves it where it is.
        """
        self.down, self.to_go = down, to_go
        if away_has_ball is not None:
            self.away_has_ball = away_has_ball

    def start_after_toss(self, away_kicks: bool | None) -> None:
        """Take in a coin toss: three timeouts each, no down, the kicker's ball.

        The quarter and the time are not its business: they turn at 0:00.
        """
        self.away_timeouts = self.home_timeouts = TIMEOUTS_AT_START
        self.down = self.to_go = None
        # The team that kicks counts as the one with the ball.
        self.away_has_ball = away_kicks

    def update_clock(self, seconds_left: int) -> None:
        """Take in the clock on the field, which never changes the quarter.

        Only 0:00 or a score screen does, also where a video was wound back.
        """
        after = self._after_zero
        if seconds_left == 0 and after is not None and after == self.quarter:
            return  # still the 0:00 that led to this quarter
        self.seconds_left = seconds_left


def _value(number: NumberRead, min_match: float, min_lead: float) -> int | None:
    is_clear = number.match >= min_match and number.lead >= min_lead
    return number.value if is_clear else None


def _read_numbers(
    area: Image,
    kinds: tuple[str, str],
    places: tuple[tuple[int, int], tuple[int, int]],
    corner: tuple[int, int],
) -> list[NumberRead]:
    """Read the minutes and the seconds."""
    return [
        read_number(area, kind, *place, corner)
        for kind, place in zip(kinds, places, strict=True)
    ]


def _time_left(
    numbers: list[NumberRead], min_match: float, min_lead: float
) -> int | None:
    minutes, seconds = (_value(number, min_match, min_lead) for number in numbers)
    if minutes is None or seconds is None:
        return None
    left = 60 * minutes + seconds
    return left if left <= LONGEST_QUARTER else None


def _cut(strip: Image, x: int, y: int, width: int, height: int) -> Image:
    left, top = x - STRIP_X, y - STRIP_Y
    return strip[top : top + height, left : left + width]


def _has_box_on_total(strip: Image) -> bool:
    """Tell whether the box is around the OT of the word TOTAL."""
    green = np.median(_cut(strip, *TOTAL_AREA))
    # An edge is one row thick, and may lie in either of its two rows.
    edges = (np.median(_cut(strip, *edge).max(axis=0)) for edge in BOX_EDGES)
    return bool(min(edges) - green >= MIN_BOX_CONTRAST)


def read_quarter(strip: Image) -> int | None:
    """Read which quarter has the box around it; OVERTIME if the word TOTAL has it."""
    x, y, width, height = QUARTER_AREA
    left, top = x - STRIP_X, y - STRIP_Y
    area = strip[top : top + height, left : left + width]
    matches = [best_match(area, load_image(f"quarter_{q}.png"))[0] for q in range(1, 5)]
    second, best = sorted(matches)[-2:]
    if best < MIN_QUARTER_MATCH or best - second < MIN_QUARTER_LEAD:
        return OVERTIME if _has_box_on_total(strip) else None
    return matches.index(best) + 1


def read_situation(strip: Image) -> Situation:
    """Read all of it from an aligned scoreboard strip."""
    away, home = (
        _value(
            read_number(strip, "timeouts", TIMEOUTS_X, y),
            MIN_TIMEOUTS_MATCH,
            MIN_TIMEOUTS_LEAD,
        )
        for y in TIMEOUTS_YS
    )
    clock = _time_left(
        _read_numbers(
            strip, ("minutes", "seconds"), SCOREBOARD_CLOCK, (STRIP_X, STRIP_Y)
        ),
        MIN_CLOCK_MATCH,
        MIN_CLOCK_LEAD,
    )
    down, to_go = _read_down(strip)
    return Situation(
        read_quarter(strip), clock, away, home, down, to_go, _read_ball(strip)
    )


def _says_goal(strip: Image) -> bool:
    x, y, width, height = GOAL_AREA
    left, top = x - STRIP_X, y - STRIP_Y
    letter = strip[top : top + height, left : left + width]
    return int(letter.max()) - int(np.median(letter)) >= MIN_GOAL_CONTRAST


def has_down(strip: Image) -> bool:
    """Tell whether there is a down in its place, readable or not."""
    green = np.median(_cut(strip, *AROUND_DOWN))
    return bool(np.mean(_cut(strip, *DOWN_COLUMN)) - green >= MIN_DOWN_CONTRAST)


def read_play(strip: Image, down: int | None) -> Play:
    """Tell what kind of play comes next.

    Kicks have no down, and an extra point is close enough to the end zone for GOAL.
    A down that is there but could not be read is no kick.
    """
    if down is not None or has_down(strip):
        return Play.NORMAL
    return Play.EXTRA_POINT if _says_goal(strip) else Play.KICKOFF


def read_try(frame: Image, picture: Picture, away_has_ball: bool | None) -> Play | None:
    """Tell an extra point from a two-point play, by a button of the score screen.

    It is the button of the team with the ball. None while that says neither clearly,
    as when it is being pressed, or when it is not known who has the ball.
    """
    if away_has_ball is None:
        return None
    x, y = TRY_BUTTONS[away_has_ball]
    width, height = TRY_WORDS
    area = picture.cut(
        frame,
        x - TRY_SLACK,
        y - TRY_SLACK,
        width + 2 * TRY_SLACK,
        height + 2 * TRY_SLACK,
    )
    kicks, two_point = (
        best_match(area, load_image(name))[0]
        for name in ("try_kicks.png", "try_two_point.png")
    )
    if max(kicks, two_point) < MIN_TRY_MATCH:
        return None
    if abs(kicks - two_point) < MIN_TRY_LEAD:
        return None
    return Play.EXTRA_POINT if kicks > two_point else Play.TWO_POINT


def read_board_play_clock(strip: Image) -> int | None:
    """Read the play clock off an aligned scoreboard strip; None if it is not clear.

    After a time-out it starts at 90. With that in mind a 72 does not pass for a 12.
    """
    number, higher = (
        _value(
            read_number(strip, kind, *BOARD_PLAY_CLOCK_PLACE),
            MIN_BOARD_PLAY_CLOCK_MATCH,
            MIN_BOARD_PLAY_CLOCK_LEAD,
        )
        for kind in ("board play clock", "high play clock")
    )
    if higher is None or higher == number:
        return number
    return higher if higher > HIGHEST["board play clock"] else None


def read_call(
    frame: Image, picture: Picture, away_has_ball: bool | None
) -> bool | None:
    """Tell whether the team with the ball has called its play, by its button.

    None while the button says neither clearly, or when it is not known who has the
    ball.
    """
    if away_has_ball is None:
        return None
    x, y = CALL_BUTTONS[away_has_ball]
    width, height = CALL_WORDS
    area = picture.cut(
        frame,
        x - TRY_SLACK,
        y - TRY_SLACK,
        width + 2 * TRY_SLACK,
        height + 2 * TRY_SLACK,
    )
    lit, dark = (
        best_match(area, load_image(name))[0]
        for name in ("ready_lit.png", "ready_dark.png")
    )
    if dark >= MIN_DARK_MATCH:
        return True
    return False if lit >= MIN_LIT_MATCH else None


def _read_down(strip: Image) -> tuple[int | None, int | None]:
    """Read the down and the yards to go; both or neither."""
    down = _value(
        read_number(strip, "down", *DOWN_PLACE), MIN_DOWN_MATCH, MIN_DOWN_LEAD
    )
    if not down:
        return None, None
    if _says_goal(strip):
        return down, GOAL
    to_go = _value(
        read_number(strip, "to go", *TO_GO_PLACE), MIN_TO_GO_MATCH, MIN_TO_GO_LEAD
    )
    return (down, to_go) if to_go else (None, None)


def match_ball(strip: Image) -> tuple[float, float]:
    """Return how much the visitors' and the home team's row look like a football."""
    ball = load_image("ball.png")
    away, home = (
        best_match(
            strip[
                y - STRIP_Y : y - STRIP_Y + height, x - STRIP_X : x - STRIP_X + width
            ],
            ball,
        )[0]
        for x, y, width, height in (AWAY_BALL_AREA, HOME_BALL_AREA)
    )
    return away, home


def _read_ball(strip: Image) -> bool | None:
    """Tell whether the visitors have the ball; None if unclear."""
    away, home = match_ball(strip)
    if max(away, home) < MIN_BALL_MATCH or abs(away - home) < MIN_BALL_LEAD:
        return None
    return away > home


def _cut_from_field(
    frame: Image, picture: Picture, x: int, y: int, width: int, height: int
) -> Image:
    """Cut a clock out, without the field behind it."""
    area = picture.cut(frame, x, y, width, height)
    return cv2.morphologyEx(area, cv2.MORPH_TOPHAT, WIDER_THAN_A_DOT)


def read_play_clock(frame: Image, picture: Picture) -> int | None:
    """Read the seconds left to start the play, off the clock on the field."""
    x, y, width, height = PLAY_CLOCK_AREA
    area = _cut_from_field(frame, picture, x, y, width, height)
    number = read_number(area, "play clock", *PLAY_CLOCK_PLACE, (x, y))
    return _value(number, MIN_FIELD_MATCH, MIN_PLAY_CLOCK_LEAD)


def _match_field_clock(frame: Image, picture: Picture) -> list[NumberRead]:
    x, y, width, height = FIELD_CLOCK_AREA
    area = _cut_from_field(frame, picture, x, y, width, height)
    return _read_numbers(area, ("field minutes", "field seconds"), FIELD_CLOCK, (x, y))


def is_field_clock_gone(frame: Image, picture: Picture) -> bool:
    """Tell whether no clock is on the field, not even one that is not clear."""
    numbers = _match_field_clock(frame, picture)
    return min(number.match for number in numbers) < ALMOST_A_CLOCK


def read_field_clock(frame: Image, picture: Picture) -> int | None:
    """Read the seconds left off the clock on the field, if it is there."""
    numbers = _match_field_clock(frame, picture)
    left = _time_left(numbers, MIN_FIELD_MATCH, MIN_FIELD_LEAD)
    if left is None and min(number.match for number in numbers) >= ALMOST_A_CLOCK:
        minutes, seconds = numbers
        progress_rarely(
            "field clock",
            f"The clock on the field is not clear: maybe {minutes.value}:"
            f"{seconds.value:02} (match {minutes.match:.2f} and {seconds.match:.2f}, "
            f"lead {minutes.lead:.2f} and {seconds.lead:.2f}).",
        )
    return left
