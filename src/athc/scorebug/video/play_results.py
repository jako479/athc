"""Read the new down, a touchdown or the points of a kick from the results of a play.

The results are a text over the field, with the buttons Instant Replay and Continue
below it. It is read by template matching: for each line, the row of letters that
explains the pixels best. The letters were trained in athc-experiments on the texts of
whole games, which the games' logs have too. There are three sets of them, for
recordings of 480, 720 and 1080 lines. Their text only reads well at its exact place, so
the picture is lined up first, by the two buttons. Everything here is in the game's own
pixels.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from difflib import SequenceMatcher
from functools import cache
from importlib.resources import files

import cv2
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from athc.scorebug.display import GOAL
from athc.scorebug.picture import Image, Picture, best_match, load_image, to_gray

# 1, I and l are the same picture in the game's font, and so are 0 and O. The text comes
# back with the digits.
SAME = str.maketrans("IlO", "110")
# A recording of 480 lines leaves out a row of pixels here and there. Without its upper
# edge an o looks like a u or a v, and a g like a y. So these count as the same too
# where words are compared.
ALIKE = SAME | str.maketrans("ovy", "uug")
# How close words of the text must be to those of a wording, where 1 is the same.
SURE = 0.8
DOWNS = ("First", "Second", "Third", "Fourth")
# The rest of a long wording is close enough without the word for the down, so that word
# must be close to its own name, and closer than to the three others. In videos of all
# sizes the right ones are at 0.73 and up and 0.25 closer. In bad streams the wrong ones
# are at 0.67 at most.
MIN_DOWN_CLOSENESS, MIN_DOWN_LEAD = 0.7, 0.2
# The ways in which the game writes the yards to go after the down. The number stands in
# the place of the #.
TO_GO_WORDINGS = ("and # to go.", "and less than # to go.", "and just over # to go.")
# The word goal has to be close by itself too.
GOAL_WORD = "goal."
GOAL_WORDING = f"and {GOAL_WORD}"
MOST_YARDS = 99
# The yards to go of a new first down, where it is not goal to go. A penalty makes them
# more or fewer by a multiple of 5.
NEW_YARDS, PENALTY_YARDS = 10, 5
# What comes before the city of a team that has a new first down, and the marks that can
# come after the city. The dot is a comma that was read wrong, and the 1 an exclamation
# mark.
NEW_FIRST_DOWN = "First down,"
MARKS = "!,."
AFTER_CITY = f"{MARKS}1"
# A city has three words at most, and this one's first word ends with a dot.
CITY_WORDS = 3
SAINT = "St."
# How the game writes a kick that is good. One that is not is wide or blocked.
GOOD = "good."
GOOD_KICK = f"The kick is {GOOD}"
# What comes before that, and the points.
EXTRA_POINT = 1
FIELD_GOAL = "attempts a # yard field goal."
KICKS = {FIELD_GOAL: 3, "for the extra point.": EXTRA_POINT}
# What comes before the city of a team that scored a touchdown. In 7221 of them in the
# league's game logs that was always the team that got the six points, and it is never
# said of one that is called back.
TOUCHDOWN = "Touchdown,"
TOUCHDOWN_POINTS = 6
# What it says of the plays at which the game stops its clock before the play is over: a
# touchdown, a field goal, good or not, and a touchback.
EARLY_STOPS = (TOUCHDOWN, FIELD_GOAL, "for a touchback.")
# What it says of a play that does not count, after a penalty.
CALLED_BACK = "is called back"
# What follows the kicker's city, as in "Denver's K1 #3 Jason Elam attempts".
OF_CITY = "'s"
# It is one of two cities, so much less closeness tells which. Of 285 new first downs in
# videos of all sizes 281 are at 0.61 and up with the right one, and with the other one
# at 0.47 at most.
MIN_CITY_CLOSENESS, MIN_CITY_LEAD = 0.6, 0.1

# Below this scale of the picture nothing is read. Made smaller to 0.6, 4 of 130 downs
# of 48W1 and 48W4 were wrong, and from 0.7 on none.
MIN_SCALE = 0.75
# Where the two buttons can be, x, y, width and height, and the column where they start.
# They match at 0.83 and up with them, and without them at 0.75 at most, which is the
# end line of an end zone. The text has LINE rows a line, so they always start at a row
# that is one more than a multiple of it.
LINE_UP_AREA = 195, 60, 250, 240
BUTTONS_LEFT = 203
MIN_LINE_UP_MATCH = 0.72
LINE = 12
# The picture is moved and made wider or narrower by half a pixel at first, and in the
# end by this much. The width is that at the buttons' ends, which are this far from
# their middle column.
FIRST_STEP, LAST_STEP = 0.5, 0.04
BUTTONS_MIDDLE, BUTTONS_REACH = 320, 120
# How much further right and down the text is than the buttons say. Measured on 720
# plays in videos of all sizes: none was wrong with 0.64 to 0.94 and 0.02 to 0.12.
BUTTONS_TO_TEXT = 0.84, 0.12
# The text's area: x, y and width. It ends this many rows above the buttons.
TEXT_LEFT, TEXT_TOP, TEXT_WIDTH = 200, 14, 244
ABOVE_BUTTONS = 30

# In the text's area: the first row of the first line's letters, the first column of a
# line's letters, the rows of a line that are compared, and the column after which the
# right border starts.
FIRST_ROW, FIRST_COLUMN, ROWS, BORDER = 3, 4, 11, 235
# A line needs this many rows below its first one to count.
LEAST_ROWS = 7
# A column has something of a letter if at least two of its rows are this much text. The
# line ends a few columns after the last of them.
LETTER_ROWS, INKED, AFTER_LINE = slice(1, 9), 0.27, 5
# For a line in the middle of the picture: how much text a pixel has to be, as the field
# beside it is brighter, the columns of a gap that no space between two words has, and
# how many columns the first letter can be off.
INKED_BESIDE, WIDE_GAP, SLACK = 0.4, 13, 4
# The layers that the letters are compared by, and the one that tells what is free.
COMPARED, FREE = slice(0, 4), slice(4, 5)
# The least spread of a pixel, so that no single one decides alone, and how much less a
# pixel counts than the order of the letters.
FLOOR, SOFT = 0.03, 8.0
# How often a letter must have been seen in a color for its template to be trusted, and
# to tell how the letters of the game's own font come out.
ENOUGH, MANY = 3, 50
# The letters' colors: white, blue and red. The space has its own.
COLORS, SPACE_COLOR = "wbr", "s"
# How far off the colors may be, on average, for the mouse pointer. A letter of which it
# covers at least this share is unknown, and a digit if it is only this many columns
# away: the number has to be right, while a wrong letter does no harm.
POINTER_ALIKE = 55.0
MOST_COVERED, AROUND_DIGIT = 0.4, 2
UNKNOWN = "?"
# In a very blurry picture a 10 can look like an 18, so such a text is not read. It is
# blurry if more than this share of its pixels is only half bright: a pixel counts from
# FAINT_FROM on, and as bright from FAINT_TO on. In the league's videos that is 0.59 at
# most, and 0.60 and up in those squeezed like bad streams. But the smallest one, of 360
# lines, is at 0.64 to 0.78 and reads well. So its letters must fit poorly as well: by
# the square of the difference from the closest template, in its usual spread, on
# average over all letters. That one is at 0.76 at most. Nearly all that was read wrong
# is above both limits.
MOST_FAINT, FAINT_FROM, FAINT_TO = 0.61, 0.25, 0.75
MOST_MISFIT = 0.78
# The text is the same as long as no spot as large as a letter changes by more than
# this, on average, of 255. While the results stand still it is mostly 8 at most, and
# another digit in the place of one changes it by 26 and up. Only 3 and 5 are closer, at
# 9.
SPOT = 8, 9
SAME_SPOT = 15
# How many times a text is read at most for the results of one play. Each takes 60 ms
# and more, and the mouse pointer can change the text again and again.
MOST_READS = 6
# The sets of letters, by the lines of the recordings that they were trained on, in the
# order in which they are tried. On 48W1 and 48W4, of 480 lines, those of 720 lines read
# no down wrong, and those of 480 lines took a 3 for a 5.
SETS = 720, 480, 1080


@dataclass(frozen=True)
class NewDown:
    """What the results of a play say of the next one."""

    down: int
    # Yards to go; GOAL for goal to go.
    to_go: int
    # The team in "First down, Denver!" as it was read, empty without one.
    city: str = ""

    @property
    def is_whole(self) -> bool:
        """Tell whether its parts go together. If not, something was read wrong, or the
        text leaves the team out, as it may after a kickoff.

        Only a new first down names its team, and it always has 10 yards or goal to go.
        After a penalty a team can have another first down with other yards, and then it
        still has the ball.
        """
        is_new = self.down == 1 and self.to_go in (NEW_YARDS, GOAL)
        if self.city or is_new:
            return is_new and bool(self.city)
        return self.down > 1 or self.to_go % PENALTY_YARDS == 0


@dataclass(frozen=True)
class Kick:
    """What the results of a play say of a field goal or an extra point that is good."""

    points: int
    # The team that kicked, as it was read.
    city: str


@dataclass(frozen=True)
class Touchdown:
    """What the results of a play say of a touchdown."""

    # The team that scored, as it was read.
    city: str


def closeness(one: str, other: str) -> float:
    """Return how close the letters of two texts are, from 0 to 1 for the same."""
    return SequenceMatcher(
        None, one.translate(ALIKE), other.translate(ALIKE), autojunk=False
    ).ratio()


def is_away(city: str, away: str, home: str) -> bool | None:
    """Tell whether a city as it was read is that of the visitors, and not the home
    team's; None if it is not clear, as with two teams of one city."""
    if not city:
        return None
    visitors, hosts = closeness(city, away), closeness(city, home)
    if max(visitors, hosts) < MIN_CITY_CLOSENESS:
        return None
    if round(abs(visitors - hosts), 9) < MIN_CITY_LEAD:
        return None
    return visitors > hosts


def _find_wording(words: list[str], wording: str) -> tuple[float, int]:
    """Return how close the words at the best place are to a wording, and the place.

    The closeness is 0 if no place is SURE. Whatever stands in the place of the number
    counts as right.
    """
    wanted = wording.translate(ALIKE).split()
    count, number = len(wanted), wanted.index("#") if "#" in wanted else None
    compare = SequenceMatcher(None, autojunk=False)
    best, at = 0.0, 0
    for place in range(len(words) - count + 1):
        seen = [word.translate(ALIKE) for word in words[place : place + count]]
        if number is not None:
            wanted[number] = seen[number]
        elif any(word.rstrip(MARKS).isdigit() for word in seen):
            continue  # a number never stands for a word, though 10 is much like goal
        compare.set_seqs(" ".join(seen), " ".join(wanted))
        # The quick one is never below the real one, and takes far less time.
        if compare.quick_ratio() < SURE:
            continue
        close = compare.ratio()
        if close >= SURE and close > best:
            best, at = close, place
    return best, at


def _names(word: str, down: int) -> bool:
    """Tell whether a word is clearly the one for this down."""
    close = {name: closeness(word, name) for name in DOWNS}
    own = close.pop(DOWNS[down - 1])
    lead = round(own - max(close.values()), 9)
    return own >= MIN_DOWN_CLOSENESS and lead >= MIN_DOWN_LEAD


def find_down(text: str) -> NewDown | None:
    """Find the down in the results of a play; None if they have none that is sure."""
    # In some recordings a space looks like a dash.
    words = text.replace("-", " ").split()
    wordings = [
        (down, f"{name} {to_go}")
        for down, name in enumerate(DOWNS, 1)
        for to_go in (*TO_GO_WORDINGS, GOAL_WORDING)
    ]
    found = [
        (*_find_wording(words, wording), down, wording) for down, wording in wordings
    ]
    close, place, down, wording = max(found, key=lambda each: each[0])
    if not close or not _names(words[place], down):
        return None
    to_go = GOAL
    if "#" in wording:
        number = words[place + wording.split().index("#")].translate(SAME)
        # A number is never guessed.
        if not (number.isascii() and number.isdigit()):
            return None
        to_go = int(number)
        if not 1 <= to_go <= MOST_YARDS:
            return None
    elif closeness(words[place + 2], GOAL_WORD) < SURE:
        return None
    # The city comes before the down.
    return NewDown(down, to_go, _find_city(words[:place], NEW_FIRST_DOWN))


def _find_city(words: list[str], wording: str) -> str:
    """Return the city that comes after a wording, empty without one."""
    close, place = _find_wording(words, wording)
    if not close:
        return ""
    city: list[str] = []
    start = place + len(wording.split())
    for word in words[start : start + CITY_WORDS]:
        city.append(word)
        if word[-1] in AFTER_CITY and word != SAINT:
            break
    return " ".join(city).rstrip(AFTER_CITY)


def find_kick(text: str) -> Kick | None:
    """Find a good kick in the results of a play; None without one, if it does not
    count, or if it is not clear whose it was."""
    words = text.replace("-", " ").split()
    close, place = _find_wording(words, GOOD_KICK)
    # The rest of it is the same for one that is wide.
    if not close or closeness(words[place + 3], GOOD) < SURE:
        return None
    if _find_wording(words, CALLED_BACK)[0]:
        return None
    ends = [
        count for count, word in enumerate(words[:CITY_WORDS], 1) if OF_CITY in word
    ]
    if not ends:
        return None
    city = " ".join(words[: ends[0]]).removesuffix(OF_CITY)
    points = next(
        (KICKS[each] for each in KICKS if _find_wording(words, each)[0]), None
    )
    return None if points is None else Kick(points, city)


def find_touchdown(text: str) -> Touchdown | None:
    """Find a touchdown in the results of a play; None without one, or if it does not
    count."""
    words = text.replace("-", " ").split()
    city = _find_city(words, TOUCHDOWN)
    if not city or _find_wording(words, CALLED_BACK)[0]:
        return None
    return Touchdown(city)


def stops_clock_early(text: str) -> bool:
    """Tell whether the results are those of a play whose clock stopped before it was
    over."""
    words = text.replace("-", " ").split()
    return any(_find_wording(words, each)[0] for each in EARLY_STOPS)


def _fit(frame: Image, picture: Picture, row: int) -> float:
    """Return how well the two buttons match right at their place."""
    buttons = load_image("results_line_up.png")
    height, width = buttons.shape
    area = picture.cut_color(frame, BUTTONS_LEFT, row, width, height)
    return best_match(to_gray(area), buttons)[0]


def move(picture: Picture, right: float, down: float, wider: float = 0) -> Picture:
    """Return the picture this many of its pixels further right and down, and with the
    ends of the buttons this much further from their middle."""
    stretch = picture.stretch * (1 + wider / BUTTONS_REACH)
    right -= BUTTONS_MIDDLE * (stretch / picture.stretch - 1)
    return replace(
        picture,
        left=picture.left + right * picture.scale * picture.stretch,
        top=picture.top + down * picture.scale,
        stretch=stretch,
    )


def line_up(frame: Image, picture: Picture) -> tuple[Picture, int] | None:
    """Find the exact place and width of the text by the two buttons below it.

    Return the picture in the game's own pixels, as it is right for the text, and the
    row where the buttons start. None without the buttons, or if the picture is too
    small.
    """
    if picture.scale < MIN_SCALE:
        return None
    place = picture.in_game_pixels()
    area = to_gray(place.cut_color(frame, *LINE_UP_AREA))
    match, _, y = best_match(area, load_image("results_line_up.png"))
    if match < MIN_LINE_UP_MATCH:
        return None
    row = round((y + LINE_UP_AREA[1] - 1) / LINE) * LINE + 1
    best, step = _fit(frame, place, row), FIRST_STEP
    while step > LAST_STEP:
        has_moved = False
        for way in (
            (1, 0, 0),
            (-1, 0, 0),
            (0, 1, 0),
            (0, -1, 0),
            (0, 0, 1),
            (0, 0, -1),
        ):
            moved = move(place, *(step * each for each in way))
            fit = _fit(frame, moved, row)
            if fit > best + 1e-6:
                place, best, has_moved = moved, fit, True
        if not has_moved:
            step /= 2
    return move(place, *BUTTONS_TO_TEXT), row


@cache
def _load_pointer() -> Image:
    """Load the game's mouse pointer, a red hand, with how solid each pixel is."""
    data = files("athc.scorebug").joinpath("images", "pointer.png").read_bytes()
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_UNCHANGED)
    if image is None:
        raise ValueError("unreadable image: pointer.png")
    return image


def _find_free(area: Image) -> Image:
    """Tell which pixels the mouse pointer does not cover."""
    pointer = _load_pointer()
    colors, solid = pointer[..., :3], pointer[..., 3]
    height, width = solid.shape
    # A bit more than the area, as the pointer can stick out of it.
    page = cv2.copyMakeBorder(area, height, height, width, width, cv2.BORDER_REPLICATE)
    off = cv2.matchTemplate(
        page, colors, cv2.TM_SQDIFF, mask=np.dstack([solid // 255] * 3)
    )
    least, _, (x, y), _ = cv2.minMaxLoc(off)
    if (least / (3 * np.count_nonzero(solid))) ** 0.5 >= POINTER_ALIKE:
        return np.ones(area.shape[:2], bool)
    covered = np.zeros(page.shape[:2], np.uint8)
    covered[y : y + height, x : x + width] = solid
    covered = cv2.dilate(covered, np.ones((3, 3), np.uint8))
    return covered[height:-height, width:-width] == 0


def _find_ink(area: Image) -> Image:
    """Turn the text's area into the layers that the letters are compared by.

    They are how much a pixel is text, how red, how blue and its fine detail, and then
    whether the mouse pointer leaves it free. The first one makes the dark box behind
    the text opaque: what shows through it is always darker than the text. A pure blue
    does not count there, as only an end zone has it.
    """
    colors = area.astype(np.float32)
    blue, green, red = np.moveaxis(colors, -1, 0)
    text = np.maximum(red, np.minimum(255, green * 1.4))
    gray = colors @ np.array([0.114, 0.587, 0.299], np.float32)
    return np.stack(
        [
            np.clip((text - 80) / 130, 0, 1),
            np.clip((red - np.maximum(green, blue)) / 160, 0, 1),
            np.clip((blue - red) / 130, 0, 1),
            np.clip((gray - cv2.GaussianBlur(gray, (0, 0), 4)) / 60, -1, 1),
            _find_free(area),
        ],
        -1,
    )


def _find_faint(ink: Image) -> float:
    """Return which share of a text is only half bright, as the edges of its letters are
    in a blurry picture."""
    text = ink[..., 0][ink[..., 0] > FAINT_FROM]
    return float((text < FAINT_TO).mean()) if text.size else 0.0


def _pad(row: Image, below: int = 0, right: int = 0) -> Image:
    """Add empty pixels to a line, which nothing covers."""
    height, width = row.shape[:2]
    row = np.pad(row, ((0, below), (0, right), (0, 0)))
    row[height:, :, FREE] = 1
    row[:, width:, FREE] = 1
    return row


def _cut_lines(ink: Image) -> list[Image]:
    """Cut the text's area into its lines."""
    lines = []
    for y in range(FIRST_ROW, ink.shape[0] - LEAST_ROWS, LINE):
        line = ink[y : y + ROWS, :BORDER]
        lines.append(_pad(line, below=ROWS - line.shape[0]))
    return lines


def _cut_centered(line: Image) -> Image | None:
    """Cut a line of text out of the field beside it, from the middle to the first wide
    gap on both sides. None if there is no text."""
    text, middle = line[..., 0], line.shape[1] // 2
    # No letter reaches the first and the last row, but the field does.
    field = np.flatnonzero((text[0] > INKED) & (text[-1] > INKED))
    left = max(field[field < middle], default=-1) + 1
    right = min(field[field > middle], default=line.shape[1])
    inked = np.flatnonzero((text[LETTER_ROWS] > INKED_BESIDE).sum(0) >= 2)
    inked = inked[(inked >= left) & (inked < right)]
    first = last = middle
    for x in inked[inked <= middle][::-1]:
        if first - x > WIDE_GAP:
            break
        first = int(x)
    for x in inked[inked > middle]:
        if x - last > WIDE_GAP:
            break
        last = int(x)
    if last - first < WIDE_GAP:
        return None
    line = line[:, max(first - 2, 0) : last + 3]
    line = np.pad(line, ((0, 0), (FIRST_COLUMN, 0), (0, 0)))
    line[:, :FIRST_COLUMN, FREE] = 1
    return line


@dataclass(frozen=True)
class _Template:
    """How a letter looked in one color of the text, in the compared layers."""

    letter: str
    # How often it was seen.
    seen: int
    mean: Image
    spread: Image


@cache
def _load_data() -> dict[str, np.ndarray]:
    """Load the trained letters, by the names in the file."""
    path = files("athc.scorebug").joinpath("data", "results-letters.npz")
    with path.open("rb") as file, np.load(file, allow_pickle=False) as data:
        return dict(data)


def _split(pictures: Image, widths: np.ndarray) -> list[Image]:
    """Take apart letters that stand side by side in one picture."""
    return np.split(pictures, np.cumsum(widths)[:-1], axis=1)


def _load_font() -> dict[str, Image]:
    """Return every letter as the game itself draws it: 1 where it is, 0 elsewhere."""
    data = _load_data()
    pictures = _split(data["font"], data["widths"])
    return dict(zip(data["letters"].tolist(), pictures, strict=True))


def _load_templates(lines: int) -> dict[str, list[_Template]]:
    """Return the templates of one set, by their color."""
    data = _load_data()
    widths = dict(zip(data["letters"].tolist(), data["widths"].tolist(), strict=True))
    letters = data[f"{lines} letters"].tolist()
    own = np.array([widths[letter] for letter in letters])
    templates: dict[str, list[_Template]] = {}
    for color, letter, seen, mean, spread in zip(
        data[f"{lines} colors"].tolist(),
        letters,
        data[f"{lines} seen"].tolist(),
        _split(data[f"{lines} means"], own),
        _split(data[f"{lines} spreads"], own),
        strict=True,
    ):
        templates.setdefault(color, []).append(_Template(letter, seen, mean, spread))
    return templates


def _soften(shape: Image, blur: float) -> Image:
    """Blur a letter of the game's font, with empty room around it."""
    page = np.pad(shape.astype(np.float32), 4)
    if blur:
        page = cv2.GaussianBlur(page, (0, 0), blur)
    return page[4:-4, 4:-4]


def _draw_unseen(templates: list[_Template], font: dict[str, Image]) -> list[_Template]:
    """Draw the letters that were hardly seen in a color from the game's own font.

    They are blurred and as strong as those that were seen often come out.
    """
    known = [each for each in templates if each.seen > MANY]
    if not known:
        return []
    ink = np.concatenate([each.mean[..., 0].ravel() for each in known])
    best = np.inf, 0.0, 0.0
    for blur in np.arange(0, 1.6, 0.1).tolist():
        drawn = np.concatenate(
            [_soften(font[each.letter], blur).ravel() for each in known]
        )
        strength = float(drawn @ ink / (drawn @ drawn))
        off = float(((ink - strength * drawn) ** 2).mean())
        best = min(best, (off, blur, strength))
    off, blur, strength = best
    # How much of the other layers comes with the first one.
    shares = [1.0] + [
        float(ink @ np.concatenate([each.mean[..., layer].ravel() for each in known]))
        / float(ink @ ink)
        for layer in (1, 2, 3)
    ]
    spread = off + float(np.mean([each.spread.mean() for each in known])) + FLOOR
    trusted = {each.letter for each in templates if each.seen >= ENOUGH}
    drawn_ones = []
    for letter, shape in font.items():
        if letter != " " and letter not in trusted:
            picture = strength * _soften(shape, blur)
            mean = np.stack([share * picture for share in shares], -1).astype(
                np.float32
            )
            spreads = np.full(mean.shape, spread, np.float32)
            drawn_ones.append(_Template(letter, 0, mean, spreads))
    return drawn_ones


@dataclass(frozen=True)
class _Group:
    """The templates of the letters of one width, and what their cost is worked out
    from: one row for each template, those of a letter next to each other."""

    # The letters, by their number, and the row where each one's templates start.
    letters: np.ndarray
    starts: np.ndarray
    means: np.ndarray
    weights: np.ndarray
    fixed: np.ndarray


class _Letters:
    """Reads the text with one set of letters."""

    def __init__(self, lines: int) -> None:
        data = _load_data()
        self._names: list[str] = data["letters"].tolist()
        self._widths = data["widths"]
        # What it costs that a letter follows another one. The last row and column are
        # the start and the end of a line.
        self._order = data["order"]
        templates = _load_templates(lines)
        font = _load_font()
        space = templates[SPACE_COLOR][0]
        self._empty = tuple(
            part.mean(1, keepdims=True) for part in (space.mean, space.spread + FLOOR)
        )
        every = [replace(space, spread=space.spread + FLOOR)]
        for color in COLORS:
            for each in templates.get(color, []):
                if each.seen >= ENOUGH:
                    # A letter that was seen a few times has too little spread.
                    spread = (each.spread * each.seen + 0.1) / (each.seen + 5) + FLOOR
                    every.append(replace(each, spread=spread))
            every += _draw_unseen(templates.get(color, []), font)
        self._groups = self._group(every)
        # Every template of each letter but the space, for how well it fits.
        self._looks: dict[str, list[_Template]] = {}
        for each in every[1:]:
            self._looks.setdefault(each.letter, []).append(each)

    def _group(self, templates: list[_Template]) -> dict[int, _Group]:
        """Put the templates together by their width."""
        by_width: dict[int, list[tuple[int, Image, Image]]] = {}
        for each in templates:
            number = self._names.index(each.letter)
            by_width.setdefault(each.mean.shape[1], []).append(
                (number, each.mean.reshape(-1), each.spread.reshape(-1))
            )
        groups = {}
        for width, rows in by_width.items():
            rows.sort(key=lambda row: row[0])
            letters, starts = np.unique([row[0] for row in rows], return_index=True)
            groups[width] = _Group(
                letters,
                starts,
                np.array([mean / spread for _, mean, spread in rows], np.float32),
                np.array([1 / spread for _, _, spread in rows], np.float32),
                np.array(
                    [mean**2 / spread + np.log(spread) for _, mean, spread in rows],
                    np.float32,
                ),
            )
        return groups

    def read(self, area: Image) -> str | None:
        """Read the text's area, in color and in the game's own pixels.

        1, I and l come back as 1, 0 and O as 0, and what the mouse pointer covers as
        UNKNOWN. None if it is too blurry.
        """
        ink = _find_ink(area)
        lines = [self._read_line(line) for line in _cut_lines(ink)]
        misfits = [misfit for _, line in lines for misfit in line]
        if misfits and np.mean(misfits) > MOST_MISFIT and _find_faint(ink) > MOST_FAINT:
            return None
        return "\n".join(text for text, _ in lines if text)

    def read_centered(self, area: Image, rows: Sequence[int]) -> list[str] | None:
        """Read lines that stand in the middle of an area, each from its first row on.

        The field shows beside them. None if they are too blurry.
        """
        ink = _find_ink(area)
        texts, misfits, seen = [], [], []
        for row in rows:
            line = _cut_centered(ink[row : row + ROWS])
            if line is None:
                texts.append("")
                continue
            text, own = self._read_line(line, SLACK)
            texts.append(text)
            misfits += own
            seen.append(line)
        is_poor = bool(misfits) and np.mean(misfits) > MOST_MISFIT
        if is_poor and _find_faint(np.concatenate(seen, axis=1)) > MOST_FAINT:
            return None
        return texts

    def _read_line(self, line: Image, slack: int = 0) -> tuple[str, list[float]]:
        """Return the text of a line, and how far each letter is off its template.

        The first letter starts up to `slack` columns after the first one.
        """
        inked = np.flatnonzero((line[LETTER_ROWS, :, 0] > INKED).sum(0) >= 2)
        if len(inked) == 0:
            return "", []
        line = _pad(line[:, : inked[-1] + AFTER_LINE], right=3)
        letters, x = self._find_cheapest(self._find_costs(line), slack)
        text, misfits = "", []
        for letter in letters:
            right = x + int(self._widths[letter])
            name = self._names[letter]
            covered = 1 - float(line[LETTER_ROWS, x:right, FREE].mean())
            around = line[:, max(x - AROUND_DIGIT, 0) : right + AROUND_DIGIT, FREE]
            if name.isdigit():
                is_known = bool(around.all())
            else:
                is_known = name == " " or covered < MOST_COVERED
            if not is_known:
                name = UNKNOWN
            elif name in self._looks and around.all():
                misfits.append(self._find_misfit(name, line[:, x:right, COMPARED]))
            text, x = text + name, right
        return text.rstrip(), misfits

    def _find_misfit(self, letter: str, seen: Image) -> float:
        """Return how far a letter is off the closest of its templates."""
        return min(
            float(((seen - each.mean) ** 2 / each.spread).mean())
            for each in self._looks[letter]
        )

    def _find_costs(self, line: Image) -> np.ndarray:
        """Return what each letter costs at each column, compared with nothing there."""
        seen = line[..., COMPARED]
        free = np.repeat(line[..., FREE], seen.shape[2], 2)
        width = line.shape[1]
        mean, spread = self._empty
        empty = (free * ((seen - mean) ** 2 / spread + np.log(spread))).sum(
            (0, 2)
        ) / SOFT
        until = np.concatenate([[0.0], np.cumsum(empty)])
        is_covered = not free.all()
        costs = np.full((width + 1, len(self._names)), np.inf)
        for wide, group in self._groups.items():
            if wide > width:
                continue
            parts, frees = (
                sliding_window_view(layers, wide, axis=1)
                .transpose(1, 0, 3, 2)
                .reshape(width - wide + 1, -1)
                for layers in (seen, free)
            )
            if is_covered:
                # What is under the mouse pointer is left out.
                parts = parts * frees
                fixed = frees @ group.fixed.T
            else:
                fixed = group.fixed.sum(1)
            fit = parts**2 @ group.weights.T - 2 * parts @ group.means.T + fixed
            fit = fit / SOFT - (until[wide:] - until[:-wide])[:, None]
            costs[: width - wide + 1, group.letters] = np.minimum.reduceat(
                fit, group.starts, axis=1
            )
        return costs

    def _find_cheapest(self, costs: np.ndarray, slack: int) -> tuple[list[int], int]:
        """Return the row of letters that costs least, and the column it starts at."""
        width, count = costs.shape[0] - 1, len(self._names)
        # For each column and letter that ends there: the cheapest row of letters up to
        # it, and the letter before it. The number after the last letter is the start.
        room = width + int(self._widths.max()) + 1
        total = np.full((room, count + 1), np.inf)
        total[FIRST_COLUMN : FIRST_COLUMN + slack + 1, count] = 0
        before = np.full((room, count + 1), -1)
        after = self._order.T[:count].copy()
        each = np.arange(count)
        for x in range(FIRST_COLUMN, width):
            there = np.flatnonzero(total[x] < np.inf)
            if there.size:
                ways = after[:, there] + total[x, there]
                best = ways.argmin(1)
                total[x + self._widths, each] = ways[each, best] + costs[x]
                before[x + self._widths, each] = there[best]
        ends = total[: width + 1] + self._order[:, count]
        x, letter = (int(at) for at in np.unravel_index(ends.argmin(), ends.shape))
        letters = []
        while letter < count:
            letters.append(letter)
            x, letter = x - int(self._widths[letter]), int(before[x, letter])
        return letters[::-1], x


@cache
def load_letters(lines: int) -> _Letters:
    """Get one set of letters ready, for videos of so many lines."""
    return _Letters(lines)


def _is_same(one: Image, other: Image) -> bool:
    """Tell whether two pictures of a text show the same, give or take some smearing."""
    if one.shape != other.shape:
        return False
    return float(cv2.blur(cv2.absdiff(one, other), SPOT).max()) <= SAME_SPOT


# What the results of a play can tell.
type Told = NewDown | Kick | Touchdown


class ResultsReader:
    """Reads the new down, or who scored, off the results of one play.

    Looking takes a moment. Reading takes longer than several pictures are up, so it is
    for a thread of its own, and no look may come meanwhile.
    """

    def __init__(self) -> None:
        # The text that was looked at last, and how often one was read.
        self._text: Image | None = None
        self._reads = 0
        # How much wider than high the buttons are, None before they were seen.
        self.stretch: float | None = None
        # Whether a text said that the game's clock stopped before the play was over.
        self.clock_stopped_early = False

    def look(self, frame: Image, picture: Picture) -> Image | None:
        """Cut the text out to be read; None if there is none, or still the same."""
        found = line_up(frame, picture)
        if found is None:
            return None
        place, row = found
        self.stretch = place.stretch
        height = row - ABOVE_BUTTONS
        text = place.cut_color(frame, TEXT_LEFT, TEXT_TOP, TEXT_WIDTH, height)
        if self._text is not None and _is_same(self._text, text):
            return None
        self._text = text
        return text if self._reads < MOST_READS else None

    def read(self, text: Image) -> Told | None:
        """Return what a text tells for sure, by the first letters that can read it."""
        for lines in SETS:
            if self._reads == MOST_READS:
                break
            self._reads += 1
            words = load_letters(lines).read(text)
            if words is None:
                break
            if stops_clock_early(words):
                self.clock_stopped_early = True
            new_down = find_down(words)
            if new_down is not None and new_down.is_whole:
                return new_down
            points = find_kick(words) or find_touchdown(words)
            if points is not None:
                return points
            if UNKNOWN in words:
                # It is under the mouse pointer: other letters would only guess.
                break
        return None
