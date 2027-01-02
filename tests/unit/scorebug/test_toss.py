"""Knowing the stadium screen and the coin toss."""

from collections.abc import Callable
from types import SimpleNamespace

import numpy as np
import pytest

from athc.scorebug.display import OVERTIME, Play, Record
from athc.scorebug.picture import Image, Picture
from athc.scorebug.video import pause, reader, toss
from athc.scorebug.video.names import read_team
from athc.scorebug.video.reader import GameReader
from athc.scorebug.video.records import read_records
from athc.scorebug.video.screens import cut_view
from athc.scorebug.video.template_matching import Font, assemble
from athc.scorebug.video.toss import (
    ABOVE_BOX,
    BLACK_BELOW,
    BLANK_SHARE,
    BOX_LOW,
    CHOOSES_SURE,
    DARK_SHARE,
    HEADS_TAILS,
    MIN_HEADS_TAILS_MATCH,
    MIN_LEAD,
    MIN_STADIUM_MATCH,
    RECORD_GRAY,
    SENTENCE_SURE,
    SQUARE_AREA,
    STADIUM_LABELS,
    VIEW_EDGE,
    Choice,
    Toss,
    away_kicks,
    cut_box,
    cut_records,
    cut_teams,
    has_box,
    has_square,
    is_blank,
    is_dark,
    is_heads_or_tails,
    is_stadium,
    read_toss,
)
from tests.unit.scorebug.test_new_down import Later

WHOLE = Picture(0, 0, 1)


@pytest.mark.parametrize(
    ("name", "dark", "blank"),
    [
        ("blank", True, True),
        ("toss_box_opening", True, False),
        ("toss_box_halftime", True, False),
        # The referee on a black screen, at a timeout.
        ("referee_on_black", True, False),
        # The darkest of all other frames.
        ("halftime", False, False),
    ],
)
def test_knows_a_dark_and_a_blank_frame(frame, name, dark, blank):
    view = cut_view(frame(name), WHOLE)
    assert is_dark(view) is dark
    assert is_blank(view) is blank


def blacked_out(frame: Callable[[str], Image], share: float, less: int) -> Image:
    """Return the view of a play with this share of it black, less a few pixels."""
    view = cut_view(frame("gameplay"), WHOLE)
    # Only what lies inside the window's edges counts.
    counted = view[:, VIEW_EDGE:-VIEW_EDGE]
    counted[counted < BLACK_BELOW] = BLACK_BELOW
    counted.flat[: round(share * counted.size) - less] = 0
    return view


@pytest.mark.parametrize(("less", "dark"), [(0, True), (1, False)])
def test_a_frame_is_dark_if_63_percent_of_it_is_black(frame, less, dark):
    assert DARK_SHARE == 0.63
    view = blacked_out(frame, DARK_SHARE, less)
    assert is_dark(view) is dark
    assert not is_blank(view)


@pytest.mark.parametrize(("less", "blank"), [(0, True), (1, False)])
def test_a_frame_is_blank_if_99_percent_of_it_is_black(frame, less, blank):
    assert BLANK_SHARE == 0.99
    view = blacked_out(frame, BLANK_SHARE, less)
    assert is_dark(view)
    assert is_blank(view) is blank


@pytest.mark.parametrize(("gray", "black"), [(23, True), (24, False)])
def test_a_pixel_is_black_if_its_gray_is_below_24(gray, black):
    view = np.full((340, 616), gray, np.uint8)
    assert is_dark(view) is black
    assert is_blank(view) is black


@pytest.mark.parametrize(
    ("columns", "blank"),
    [
        # Six columns are one percent of what counts, and seven are more.
        ((7, 14), True),
        ((8, 15), False),
        ((602, 609), True),
        ((601, 608), False),
    ],
    ids=[
        "six inside the left edge",
        "seven inside the left edge",
        "six inside the right edge",
        "seven inside the right edge",
    ],
)
def test_the_eight_columns_at_each_side_do_not_count(columns, blank):
    # The game's own window has a light edge there, also on an all-black frame.
    view = np.zeros((340, 616), np.uint8)
    view[:, slice(*columns)] = 255
    assert is_blank(view) is blank


@pytest.mark.parametrize(("gray", "cut"), [(99, 100), (101, 101)])
def test_the_photo_is_a_gray_of_100_at_least(gray, cut):
    screen = np.full((480, 616, 3), gray, np.uint8)
    for image in cut_teams(screen, WHOLE):
        assert (image == cut).all()


STADIUMS = ["stadium", "stadium_halftime", "stadium_3com"]


@pytest.mark.parametrize(
    ("name", "is_it"),
    [
        ("stadium", True),
        ("stadium_3com", True),
        ("halftime", False),
    ],
)
def test_knows_the_stadium_screen(frame, name, is_it):
    assert is_stadium(frame(name), WHOLE) is is_it


@pytest.mark.parametrize(
    ("name", "scale"),
    [
        ("stadium_3com", 0.7),
        # In full screen.
        ("stadium", 2.25),
    ],
)
def test_knows_the_stadium_screen_at_every_size(in_window, name, scale):
    assert is_stadium(in_window(name, scale, 100, 0), Picture(100, 0, scale))


@pytest.mark.parametrize("name", ["stadium", "stadium_3com"])
def test_knows_the_stadium_screen_in_a_bad_stream(in_bad_stream, name):
    assert is_stadium(in_bad_stream(name), Picture(0, 0, 1.3))


@pytest.mark.parametrize(
    ("match", "is_it"), [(MIN_STADIUM_MATCH, True), (MIN_STADIUM_MATCH - 0.01, False)]
)
def test_the_stadium_screen_needs_a_good_match(monkeypatch, frame, match, is_it):
    monkeypatch.setattr(toss, "best_match", lambda *_: (match, 0, 0))
    assert is_stadium(frame("gameplay"), WHOLE) is is_it


@pytest.mark.parametrize("label", [0, len(STADIUM_LABELS) - 1])
def test_the_stadium_screen_needs_each_of_its_labels(frame, label):
    screen = frame("stadium")
    name, x, y = STADIUM_LABELS[label]
    height, width = toss.load_image(name).shape
    # Plain gray where the label was.
    screen[y - 6 : y + height + 6, x - 6 : x + width + 6] = 60
    assert not is_stadium(screen, WHOLE)


TEAMS = {
    "stadium": [("Washington", "redskins"), ("Philadelphia", "eagles")],
    "stadium_3com": [("Chicago", "cardinals"), ("San Francisco", "49ers")],
}


def read_teams(frame: Image, picture: Picture) -> list[tuple[str, str]]:
    """Read both teams of a stadium screen."""
    away_city, away_nickname, home_city, home_nickname = cut_teams(frame, picture)
    return [read_team(away_city, away_nickname), read_team(home_city, home_nickname)]


@pytest.mark.parametrize(("name", "teams"), TEAMS.items())
def test_reads_the_teams_of_a_real_stadium_screen(frame, name, teams):
    assert read_teams(frame(name), WHOLE) == teams


@pytest.mark.parametrize(("name", "teams"), [("stadium_3com", TEAMS["stadium_3com"])])
@pytest.mark.parametrize("scale", [0.5, 2.25])
def test_reads_the_teams_at_every_size(in_window, name, teams, scale):
    window = in_window(name, scale, 100, 0)
    assert read_teams(window, Picture(100, 0, scale)) == teams


@pytest.mark.parametrize(("name", "teams"), TEAMS.items())
def test_reads_the_teams_in_a_bad_stream(in_bad_stream, name, teams):
    assert read_teams(in_bad_stream(name), Picture(0, 0, 1.3)) == teams


@pytest.mark.parametrize(("gray", "cut"), [(49, 50), (51, 51)])
def test_the_photo_behind_a_record_is_a_gray_of_50_at_least(gray, cut):
    assert RECORD_GRAY == 50
    screen = np.full((480, 616, 3), gray, np.uint8)
    for image in cut_records(screen, WHOLE):
        assert (image == cut).all()


@pytest.mark.parametrize(
    ("toss", "away", "home", "kicks"),
    [
        (Toss("Philadelphia", Choice.RECEIVE), "Washington", "Philadelphia", True),
        (Toss("Washington", Choice.RECEIVE), "Washington", "Philadelphia", False),
        (Toss("Washington", Choice.KICK), "Washington", "Philadelphia", True),
        (Toss("Philadelphia", Choice.KICK), "Washington", "Philadelphia", False),
        (Toss("Washington", Choice.GOAL), "Washington", "Philadelphia", None),
        (Toss("Denver", Choice.RECEIVE), "Washington", "Philadelphia", None),
        (Toss("New York", Choice.RECEIVE), "New York", "New York", None),
        (Toss("Washington", Choice.RECEIVE), "Washington", None, None),
    ],
)
def test_tells_who_kicks(toss, away, home, kicks):
    assert away_kicks(toss, away, home) is kicks


# The last one, from another recording, has no gray behind its text.
BOXES = {
    "toss_box_opening": "Philadelphia",
    "toss_box_halftime": "Washington",
    "toss_box_on_black": "San Francisco",
}
# The two teams of each box's game.
BOX_TEAMS = {
    "toss_box_opening": ("Washington", "Philadelphia"),
    "toss_box_halftime": ("Washington", "Philadelphia"),
    "toss_box_on_black": ("Chicago", "San Francisco"),
}
# The one of halftime is drawn like the opening one.
DIFFERENT_BOXES = ["toss_box_opening", "toss_box_on_black"]
SIZES = [0.7, 1.5]


@pytest.mark.parametrize(
    ("name", "there"),
    [
        *[(name, True) for name in BOXES],
        ("toss_heads_tails", False),
        ("toss_menu", False),
    ],
)
def test_knows_the_sentence_box(frame, name, there):
    assert has_box(frame(name), WHOLE) is there


@pytest.mark.parametrize(
    ("name", "scale"),
    [
        ("toss_box_on_black", 0.7),
        # In full screen.
        ("toss_box_opening", 2.25),
    ],
)
def test_knows_the_sentence_box_at_every_size(in_window, name, scale):
    assert has_box(in_window(name, scale, 100, 0), Picture(100, 0, scale))


@pytest.mark.parametrize("name", ["toss_heads_tails", "toss_menu"])
@pytest.mark.parametrize("scale", SIZES)
def test_no_other_box_is_the_sentence_box_at_any_size(in_window, name, scale):
    assert not has_box(in_window(name, scale, 100, 0), Picture(100, 0, scale))


@pytest.mark.parametrize("name", DIFFERENT_BOXES)
def test_knows_the_sentence_box_in_a_bad_stream(in_bad_stream, name):
    assert has_box(in_bad_stream(name), Picture(0, 0, 1.3))


@pytest.mark.parametrize(
    ("name", "there"),
    [
        ("toss_box_on_black", True),
        ("toss_coin", True),
        ("toss_box_halftime", False),
    ],
)
def test_knows_the_square_of_the_coin(frame, name, there):
    assert has_square(frame(name), WHOLE) is there


@pytest.mark.parametrize(
    ("name", "there"), [("toss_box_opening", True), ("toss_box_halftime", False)]
)
@pytest.mark.parametrize("scale", SIZES)
def test_knows_the_square_at_every_size(in_window, name, there, scale):
    window, picture = in_window(name, scale, 100, 0), Picture(100, 0, scale)
    assert has_square(window, picture) is there


@pytest.mark.parametrize(
    ("name", "there"), [("toss_box_opening", True), ("toss_box_halftime", False)]
)
def test_knows_the_square_in_a_bad_stream(in_bad_stream, name, there):
    assert has_square(in_bad_stream(name), Picture(0, 0, 1.3)) is there


def lit(area: tuple[int, int, int, int], rows: int, gray: int = 255) -> Image:
    """Return a black screen with this many rows of an area lit, from its top."""
    screen = np.zeros((480, 616, 3), np.uint8)
    x, y, width, _ = area
    screen[y : y + rows, x : x + width] = gray
    return screen


@pytest.mark.parametrize(("rows", "there"), [(85, True), (84, False)])
def test_half_of_the_squares_place_is_lit(rows, there):
    assert SQUARE_AREA[3] == 170
    assert has_square(lit(SQUARE_AREA, rows), WHOLE) is there


@pytest.mark.parametrize(("gray", "there"), [(24, True), (23, False)])
def test_what_is_lit_is_gray_24_or_brighter(gray, there):
    assert has_square(lit(SQUARE_AREA, 170, gray), WHOLE) is there
    assert has_box(lit(BOX_LOW, 30, gray), WHOLE) is there


@pytest.mark.parametrize(("rows", "there"), [(9, True), (8, False)])
def test_three_tenths_below_the_heads_or_tails_box_are_lit(rows, there):
    # The sentence box reaches lower than that one.
    assert BOX_LOW[3] == 30
    assert has_box(lit(BOX_LOW, rows), WHOLE) is there


@pytest.mark.parametrize(("rows", "there"), [(10, True), (11, False)])
def test_a_fifth_at_most_is_lit_above_the_box(rows, there):
    # The menu reaches higher than the sentence box.
    assert ABOVE_BOX[3] == 50
    screen = lit(BOX_LOW, 30) + lit(ABOVE_BOX, rows)
    assert has_box(screen, WHOLE) is there


def one_line(row: int | None = None, column: int | None = None) -> Image:
    """Return a black screen with one row or one column lit."""
    screen = np.zeros((480, 616, 3), np.uint8)
    if row is not None:
        screen[row] = 255
    if column is not None:
        screen[:, column] = 255
    return screen


@pytest.mark.parametrize(
    ("line", "looked_at"),
    [
        ({"row": 69}, False),
        ({"row": 70}, True),
        ({"row": 239}, True),
        ({"row": 240}, False),
        ({"column": 224}, False),
        ({"column": 225}, True),
        ({"column": 392}, True),
        ({"column": 393}, False),
    ],
)
def test_the_square_is_looked_for_where_no_box_reaches(monkeypatch, line, looked_at):
    # Anything lit counts, so one lit line tells what is looked at.
    monkeypatch.setattr(toss, "MIN_SQUARE_LIT", 0.001)
    assert has_square(one_line(**line), WHOLE) is looked_at


@pytest.mark.parametrize(
    ("line", "looked_at"),
    [
        ({"row": 409}, False),
        ({"row": 410}, True),
        ({"row": 439}, True),
        ({"row": 440}, False),
        ({"column": 245}, False),
        ({"column": 246}, True),
        ({"column": 371}, True),
        ({"column": 372}, False),
    ],
)
def test_the_box_is_looked_for_below_the_heads_or_tails_box(
    monkeypatch, line, looked_at
):
    monkeypatch.setattr(toss, "MIN_BOX_LIT", 0.001)
    monkeypatch.setattr(toss, "MOST_LIT_ABOVE", 1.0)
    assert has_box(one_line(**line), WHOLE) is looked_at


@pytest.mark.parametrize(
    ("line", "looked_at"),
    [
        ({"row": 299}, False),
        ({"row": 300}, True),
        ({"row": 349}, True),
        ({"row": 350}, False),
        ({"column": 223}, False),
        ({"column": 224}, True),
        ({"column": 393}, True),
        ({"column": 394}, False),
    ],
)
def test_the_menu_is_looked_for_above_the_box(monkeypatch, line, looked_at):
    # Anything lit above the box makes it no sentence box.
    monkeypatch.setattr(toss, "MOST_LIT_ABOVE", 0.0)
    screen = lit(BOX_LOW, 30) + one_line(**line)
    # The line itself must not light the box's own place any further than it is.
    assert has_box(screen, WHOLE) is not looked_at


@pytest.mark.parametrize(("name", "city"), BOXES.items())
def test_reads_a_real_box(frame, name, city):
    box = cut_box(frame(name), WHOLE)
    assert read_toss(box, *BOX_TEAMS[name]) == Toss(city, Choice.RECEIVE)


@pytest.mark.parametrize(
    ("name", "city", "scale"),
    [
        ("toss_box_opening", BOXES["toss_box_opening"], 0.5),
        ("toss_box_on_black", BOXES["toss_box_on_black"], 0.5),
        # In full screen.
        ("toss_box_opening", BOXES["toss_box_opening"], 2.25),
    ],
)
def test_reads_who_chose_at_every_size(in_window, name, city, scale):
    box = cut_box(in_window(name, scale, 100, 0), Picture(100, 0, scale))
    assert read_toss(box, *BOX_TEAMS[name]) == Toss(city, Choice.RECEIVE)


@pytest.mark.parametrize(
    ("name", "city"), [(name, BOXES[name]) for name in DIFFERENT_BOXES]
)
def test_reads_who_chose_in_a_bad_stream(in_bad_stream, name, city):
    box = cut_box(in_bad_stream(name), Picture(0, 0, 1.3))
    assert read_toss(box, *BOX_TEAMS[name]) == Toss(city, Choice.RECEIVE)


@pytest.mark.parametrize("name", ["toss_menu"])
def test_no_other_screen_says_that_a_team_has_chosen(frame, name):
    box = cut_box(frame(name), WHOLE)
    assert read_toss(box, "Washington", "Philadelphia") is None


def write_box(*lines: str) -> Image:
    """Return the place of the sentence with these lines in a gray box."""
    box = np.full((78, 150), 60, np.float32)
    for row, line in enumerate(lines):
        word = assemble(Font.BOX, line)
        part = box[12 + 12 * row :, 12:][: word.shape[0], : word.shape[1]]
        part[:] = part * (1 - word) + 220 * word
    return box.astype(np.uint8)


NORTH = "defend North goal.", "Choose to receive", "or kick?"
# The visitors, the home team, who chose what, and the lines as the box breaks them.
SENTENCES = [
    (
        ("Pittsburgh", "Denver"),
        Toss("Denver", Choice.RECEIVE),
        ("PITTSBURGH:", "Denver chooses to", "receive. Choose", "goal to defend."),
    ),
    (
        ("Pittsburgh", "Denver"),
        Toss("Denver", Choice.KICK),
        ("PITTSBURGH:", "Denver chooses to", "kick. Choose goal", "to defend."),
    ),
    (
        ("Pittsburgh", "Denver"),
        Toss("Denver", Choice.GOAL),
        ("PITTSBURGH:", "Denver chooses to", *NORTH),
    ),
    (
        ("Pittsburgh", "Denver"),
        Toss("Pittsburgh", Choice.RECEIVE),
        ("DENVER: Pittsburgh", "chooses to", "receive. Choose", "goal to defend."),
    ),
    (
        ("Pittsburgh", "Denver"),
        Toss("Pittsburgh", Choice.KICK),
        ("DENVER: Pittsburgh", "chooses to kick.", "Choose goal to", "defend."),
    ),
    (
        ("Pittsburgh", "Denver"),
        Toss("Pittsburgh", Choice.GOAL),
        ("DENVER: Pittsburgh", "chooses to defend", "South goal. Choose", "to receive"),
    ),
    (
        ("Atlanta", "Pittsburgh"),
        Toss("Atlanta", Choice.RECEIVE),
        ("PITTSBURGH:", "Atlanta chooses to", "receive. Choose", "goal to defend."),
    ),
]


@pytest.mark.parametrize(("teams", "said", "lines"), SENTENCES)
def test_reads_each_sentence_whoever_is_at_home(teams, said, lines):
    away, home = teams
    assert read_toss(write_box(*lines), away, home) == said
    assert read_toss(write_box(*lines), home, away) == said


@pytest.mark.parametrize(
    ("away", "home"),
    [
        (None, "Philadelphia"),
        ("Washington", None),
        # Both teams of one city: the sentence would be the same for either.
        ("New York", "New York"),
        # A city that has a letter with no template.
        ("Montréal", "Philadelphia"),
    ],
)
def test_without_two_different_teams_it_only_knows_that_one_has_chosen(
    frame, away, home
):
    box = cut_box(frame("toss_box_opening"), WHOLE)
    assert read_toss(box, away, home) == Toss(None, None)


def test_the_box_of_another_game_does_not_tell_who_chose(frame):
    box = cut_box(frame("toss_box_opening"), WHOLE)
    assert read_toss(box, "Denver", "Miami") == Toss(None, None)


@pytest.mark.parametrize(
    ("chooses", "best", "second", "said"),
    [
        (CHOOSES_SURE, 1.0, 0.0, Toss("Denver", Choice.RECEIVE)),
        (CHOOSES_SURE - 0.01, 1.0, 0.0, None),
        (1.0, SENTENCE_SURE, 0.0, Toss("Denver", Choice.RECEIVE)),
        (1.0, SENTENCE_SURE - 0.01, 0.0, Toss(None, None)),
        (1.0, 1.0, 1.0 - MIN_LEAD, Toss("Denver", Choice.RECEIVE)),
        (1.0, 1.0, 1.0 - MIN_LEAD + 0.01, Toss(None, None)),
    ],
)
def test_the_sentence_must_be_clear(monkeypatch, chooses, best, second, said):
    assert (CHOOSES_SURE, SENTENCE_SURE, MIN_LEAD) == (0.76, 0.8, 0.02)
    # The word that makes it a sentence, then each sentence that it could be.
    matches = iter([chooses, best, second, *[0.0] * 6])
    monkeypatch.setattr(toss, "likeness", lambda *_: next(matches))
    box = np.zeros((78, 150), np.uint8)
    assert read_toss(box, "Denver", "Pittsburgh") == said


# The mouse pointer lies on Tails in the first and on Heads in the second.
HEADS_OR_TAILS = ["toss_heads_tails", "toss_heads_tails_denver"]


@pytest.mark.parametrize(
    ("name", "is_it"),
    [
        ("toss_heads_tails", True),
        ("toss_heads_tails_denver", True),
        ("toss_menu", False),
    ],
)
def test_knows_the_page_with_heads_and_tails(frame, name, is_it):
    assert is_heads_or_tails(frame(name), WHOLE) is is_it


@pytest.mark.parametrize(
    ("name", "scale"),
    [
        ("toss_heads_tails_denver", 0.7),
        # In full screen.
        ("toss_heads_tails", 2.25),
    ],
)
def test_knows_heads_and_tails_at_every_size(in_window, name, scale):
    assert is_heads_or_tails(in_window(name, scale, 100, 0), Picture(100, 0, scale))


@pytest.mark.parametrize("scale", [0.7, 2.25])
def test_the_menu_is_not_heads_and_tails_at_any_size(in_window, scale):
    # Its buttons look the same, but say something else.
    window = in_window("toss_menu", scale, 100, 0)
    assert not is_heads_or_tails(window, Picture(100, 0, scale))


@pytest.mark.parametrize("name", HEADS_OR_TAILS)
def test_knows_heads_and_tails_in_a_bad_stream(in_bad_stream, name):
    assert is_heads_or_tails(in_bad_stream(name), Picture(0, 0, 1.3))


@pytest.mark.parametrize(
    ("match", "is_it"),
    [(MIN_HEADS_TAILS_MATCH, True), (MIN_HEADS_TAILS_MATCH - 0.01, False)],
)
def test_heads_and_tails_need_a_good_match(monkeypatch, frame, match, is_it):
    assert MIN_HEADS_TAILS_MATCH == 0.72
    monkeypatch.setattr(toss, "best_match", lambda *_: (match, 0, 0))
    assert is_heads_or_tails(frame("blank"), WHOLE) is is_it


@pytest.mark.parametrize("button", range(len(HEADS_TAILS)))
def test_one_button_alone_is_not_heads_and_tails(frame, button):
    screen = frame("toss_heads_tails")
    name, x, y = HEADS_TAILS[button]
    height, width = toss.load_image(name).shape
    # Black where the button was.
    screen[y - 6 : y + height + 6, x - 6 : x + width + 6] = 0
    assert not is_heads_or_tails(screen, WHOLE)


class Game:
    """Shows real frames to a reader, one after the other."""

    def __init__(self, monkeypatch, frame) -> None:
        self.reader = GameReader()
        self._frame = frame
        self._now = 100.0
        monkeypatch.setattr(pause.time, "monotonic", lambda: self._now)

    def show(self, *names: str) -> None:
        for name in names:
            self._now += 1 / 32
            self.reader.read(self._frame(name), WHOLE)

    def show_with_a_clock(self, name: str) -> None:
        """Show a frame of the field as it is at the beginning of a play."""
        self._now += 1 / 32
        field = self._frame(name)
        field[418:456, 40:138] = self._frame("gameplay")[418:456, 40:138]
        self.reader.read(field, WHOLE)


@pytest.fixture
def game(monkeypatch, frame):
    return Game(monkeypatch, frame)


def test_the_stadium_screen_is_read_beside_the_pictures(game, frame):
    later = game.reader.background = Later()
    plain = frame("stadium")
    # Its first picture is not drawn yet.
    plain[60:420, 20:600] = 60
    assert is_stadium(frame("stadium"), WHOLE)
    game.reader._see_teams(plain, WHOLE)
    game.show("stadium", "stadium")
    assert (later.count, game.reader.away_name.name) == (1, None)
    # Then the newest one is read, as a screen that stands still sends no other.
    later.finish()
    assert later.count == 1
    later.finish()
    seen = game.reader
    assert (seen.away_name.name, seen.home_name.name) == ("Washington", "Philadelphia")
    game.show("stadium")
    assert later.count == 0


def test_a_stadium_screen_that_could_not_be_read_is_tried_again(game, monkeypatch):
    """After an error nothing is handed over."""
    takes = []
    monkeypatch.setattr(
        game.reader, "background", SimpleNamespace(start=lambda _, t: takes.append(t))
    )
    game.show("stadium")
    takes.pop()(None)
    assert game.reader.away_name.name is None
    game.show("stadium")
    assert len(takes) == 1


TIES = "8-5-1", "5-8-1"


def records_of(game: Game) -> tuple[str, str]:
    """Return both records as the display has them."""
    display = game.reader.display
    assert display is not None
    return display.away_record, display.home_record


def without_records(screen: Image) -> Image:
    """Return a stadium screen with plain gray where its records were."""
    screen[92:118, 490:582] = screen[398:424, 36:124] = 60
    assert is_stadium(screen, WHOLE)
    return screen


def test_the_stadium_screen_tells_the_records(game):
    assert not game.reader.has_record
    game.show("stadium_ties")
    assert game.reader.has_record
    game.show("one_frame_7_0")
    assert records_of(game) == TIES


def test_one_record_is_enough_to_have_one():
    assert GameReader(away_record=Record(0, 0)).has_record
    assert GameReader(home_record=Record(0, 0)).has_record


def test_records_that_cannot_be_read_take_nothing_back(game, frame):
    game.show("stadium_ties", "one_frame_7_0")
    game.reader.read(without_records(frame("stadium_ties")), WHOLE)
    assert records_of(game) == TIES
    # Another one that is sure counts.
    game.show("stadium_3com")
    assert records_of(game) == ("9-2", "6-5")


@pytest.mark.parametrize(
    ("away", "home", "shown"),
    [
        (Record(9, 2), None, ("9-2", "")),
        # A record like any other, and not one that is not known.
        (Record(0, 0), Record(0, 0), ("0-0", "0-0")),
    ],
)
def test_the_display_has_each_record_as_text(game, away, home, shown):
    game.show("one_frame_7_0")
    game.reader.away_record, game.reader.home_record = away, home
    assert records_of(game) == shown


@pytest.fixture
def record_reads(monkeypatch) -> list[int | None]:
    """The week of each time that both records are read."""
    weeks: list[int | None] = []

    def count(away: Image, home: Image, week: int | None):
        weeks.append(week)
        return read_records(away, home, week)

    monkeypatch.setattr(reader, "read_records", count)
    return weeks


def test_the_week_of_the_title_counts_once_it_is_known(game, record_reads):
    game.reader.week = 17
    game.show("stadium_ties", "stadium_ties")
    # The playoffs, where the game has no records.
    assert not game.reader.has_record
    game.reader.week = 15
    game.show("stadium_ties", "stadium_ties", "one_frame_7_0")
    assert record_reads == [17, 15]
    assert records_of(game) == TIES


def test_the_coin_toss_sets_the_game_up(game):
    game.show("stadium", "toss_heads_tails", "toss_menu")
    assert game.reader.display is None
    game.show("toss_box_opening")
    display = game.reader.display
    assert display is not None
    assert str(display) == "Washington 0, Philadelphia 0"
    assert (display.quarter, display.seconds_left) == (1, 900)
    assert (display.away_timeouts, display.home_timeouts) == (3, 3)
    assert (display.down, display.to_go) == (None, None)
    # Philadelphia chose to receive, so the visitors kick.
    assert display.away_has_ball is True
    assert display.play is Play.KICKOFF
    assert (display.away_nickname, display.home_nickname) == ("redskins", "eagles")
    assert game.reader.clock.kick_due
    assert game.reader.is_playing


def test_a_video_opened_at_the_coin_toss_starts_the_game_without_a_kicker(game):
    game.show("toss_box_opening")
    display = game.reader.display
    assert display is not None
    assert str(display) == "Visitor 0, Home 0"
    assert display.away_has_ball is None
    assert display.play is Play.KICKOFF
    # Wound back: the same box says more once the teams are known.
    game.show("stadium", "toss_box_opening")
    assert game.reader.display.away_has_ball is True


def test_an_unclear_picture_of_the_box_takes_nothing_back(game, frame):
    game.show("stadium", "toss_box_opening")
    assert game.reader.display.away_has_ball is True
    # Something lies over both names.
    covered = frame("toss_box_opening")
    covered[355:382, 246:330] = 60
    assert read_toss(cut_box(covered, WHOLE), *BOX_TEAMS["toss_box_opening"]) == Toss(
        None, None
    )
    game.reader.read(covered, WHOLE)
    assert game.reader.display.away_has_ball is True
    # The next coin toss starts anew.
    game.show("one_frame_14_3")
    game.reader.read(covered, WHOLE)
    assert game.reader.display.away_has_ball is None


def test_the_score_is_back_with_the_field_and_the_kick_is_seen(game):
    for name in ("stadium", "toss_heads_tails", "toss_menu", "toss_box_opening"):
        game.show(name)
        assert game.reader.toss_up
    game.show("toss_coin", "blank")
    assert game.reader.toss_up
    game.show_with_a_clock("opening_kick_1")
    assert not game.reader.toss_up
    assert game.reader.clock.kick_due
    game.show("opening_kick_1", "opening_kick_2")
    assert not game.reader.clock.kick_due
    assert game.reader.display.seconds_left == 900


def test_the_second_half_starts_with_its_box_and_keeps_the_score(game):
    """Also where the rest of the 2nd quarter was skipped."""
    game.show("one_frame_14_3")  # the 2nd quarter, 10:28
    game.show("end_of_half", "halftime", "stadium_halftime")
    display = game.reader.display
    assert (display.quarter, display.seconds_left) == (2, 0)
    game.show("toss_box_halftime", "toss_box_halftime", "toss_coin", "blank")
    display = game.reader.display
    assert str(display) == "Washington 14, Philadelphia 3"
    assert (display.quarter, display.seconds_left) == (3, 900)
    assert (display.away_timeouts, display.home_timeouts) == (3, 3)
    # Washington chose to receive, so the home team kicks.
    assert display.away_has_ball is False
    assert game.reader.clock.kick_due
    # The field without a scoreboard, as at some kickoffs, changes none of it.
    game.show("opening_kick_1")
    display = game.reader.display
    assert (display.quarter, display.seconds_left) == (3, 900)


def test_overtime_starts_with_its_box(game):
    game.show("score_18_14")  # the 4th quarter, and other teams than the box's
    game.show("end_of_regulation", "toss_heads_tails")
    assert (game.reader.situation.quarter, game.reader.seconds_left) == (4, 0)
    game.show("toss_box_overtime", "toss_box_overtime")
    display = game.reader.display
    assert (display.away_points, display.home_points) == (18, 14)
    assert (display.quarter, display.seconds_left) == (OVERTIME, 900)
    assert (display.away_timeouts, display.home_timeouts) == (2, 2)
    assert display.away_has_ball is None
    assert game.reader.clock.kick_due


def test_the_scoreboard_after_a_coin_toss_says_all_of_it(game):
    """A game that is played again: the old score is gone with one picture."""
    game.show("score_18_14", "stadium", "toss_heads_tails", "toss_box_opening")
    game.show("one_frame_7_0")
    display = game.reader.display
    assert (display.away_points, display.home_points) == (7, 0)
    assert display.quarter == 1
    assert display.seconds_left not in (None, 0, 900)


def test_the_time_that_was_counted_does_not_come_off_the_next_quarter(game):
    game.show("one_frame_14_3", "gameplay")
    game.reader.clock.start_over(game.reader.game_time.now())
    game.reader.clock._taken_off = 3
    game.show("toss_box_halftime")
    assert game.reader.display.seconds_left == 900


def test_heads_and_tails_hide_the_score_until_the_field(game):
    # As before overtime, where no stadium screen comes first.
    game.show("one_frame_7_0", "gameplay")
    assert not game.reader.toss_up
    game.show("toss_heads_tails")
    assert game.reader.toss_up
    # The coin in the air, the other boxes and a black frame change nothing.
    for later in ("toss_coin", "toss_menu", "toss_box_overtime", "blank"):
        game.show(later)
        assert game.reader.toss_up
    game.show("overtime_field")
    assert not game.reader.toss_up


@pytest.mark.parametrize("name", ["blank", "referee_on_black"])
def test_no_other_black_frame_hides_the_score(game, name):
    game.show("one_frame_7_0", "gameplay", name)
    assert not game.reader.toss_up


def test_the_stadium_screen_is_never_compared_for_a_kick(game):
    game.reader.clock.expect_kick()
    game.show_with_a_clock("after_try_kick_1")
    game.show("stadium")
    game.show_with_a_clock("after_try_kick_1")
    assert game.reader.on_field
    assert game.reader.clock.kick_due


def test_a_coin_toss_ends_what_was_left_of_the_last_play(game):
    game.show("one_frame_7_0", "gameplay", "play_report")
    assert game.reader.report_up
    game.show("toss_box_overtime")
    assert not game.reader.report_up
    assert not game.reader.after_snap
