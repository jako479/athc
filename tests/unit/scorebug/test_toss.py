"""Knowing the stadium screen and the coin toss."""

from collections.abc import Callable

import numpy as np
import pytest

from athc.scorebug.display import Play
from athc.scorebug.picture import Image, Picture
from athc.scorebug.teams import name_team
from athc.scorebug.video import reader, toss
from athc.scorebug.video.names import read_text
from athc.scorebug.video.reader import GameReader
from athc.scorebug.video.screens import cut_view
from athc.scorebug.video.toss import (
    ABOVE_BOX,
    BLACK_BELOW,
    BLANK_SHARE,
    BOX_LOW,
    DARK_SHARE,
    HEADS_TAILS,
    MIN_HEADS_TAILS_MATCH,
    MIN_STADIUM_MATCH,
    SQUARE_AREA,
    STADIUM_LABELS,
    VIEW_EDGE,
    Choice,
    Toss,
    away_kicks,
    cut_box,
    cut_teams,
    has_box,
    has_square,
    is_blank,
    is_dark,
    is_heads_or_tails,
    is_stadium,
    parse_toss,
)

WHOLE = Picture(0, 0, 1)


@pytest.mark.parametrize(
    ("name", "dark", "blank"),
    [
        ("blank", True, True),
        ("toss_coin", True, False),
        ("toss_heads_tails", True, False),
        ("toss_menu", True, False),
        ("toss_box_opening", True, False),
        ("toss_box_halftime", True, False),
        # The referee on a black screen, at a timeout and at the end of the game.
        ("referee_on_black", True, False),
        ("end_of_game_on_black", True, False),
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
        ((0, 8), True),
        ((608, 616), True),
        # Six columns are one percent of what counts, and seven are more.
        ((7, 14), True),
        ((8, 15), False),
        ((602, 609), True),
        ((601, 608), False),
    ],
    ids=[
        "left edge",
        "right edge",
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


STADIUMS = ["stadium", "stadium_halftime", "stadium_3com"]
# The one after halftime shows the same picture as the one before the game.
DIFFERENT_STADIUMS = ["stadium", "stadium_3com"]


@pytest.mark.parametrize(
    ("name", "is_it"),
    [
        ("stadium", True),
        ("stadium_halftime", True),
        ("stadium_3com", True),
        ("halftime", False),
    ],
)
def test_knows_the_stadium_screen(frame, name, is_it):
    assert is_stadium(frame(name), WHOLE) is is_it


@pytest.mark.parametrize(
    ("name", "scale"),
    [
        *((name, scale) for name in DIFFERENT_STADIUMS for scale in (0.7, 1.5)),
        # In full screen.
        ("stadium", 2.25),
    ],
)
def test_knows_the_stadium_screen_at_every_size(in_window, name, scale):
    assert is_stadium(in_window(name, scale, 100, 0), Picture(100, 0, scale))


@pytest.mark.parametrize("name", STADIUMS)
def test_knows_the_stadium_screen_in_a_bad_stream(in_bad_stream, name):
    assert is_stadium(in_bad_stream(name), Picture(0, 0, 1.3))


@pytest.mark.parametrize(
    ("match", "is_it"), [(MIN_STADIUM_MATCH, True), (MIN_STADIUM_MATCH - 0.01, False)]
)
def test_the_stadium_screen_needs_a_good_match(monkeypatch, frame, match, is_it):
    monkeypatch.setattr(toss, "best_match", lambda *_: (match, 0, 0))
    assert is_stadium(frame("gameplay"), WHOLE) is is_it


@pytest.mark.parametrize("label", range(len(STADIUM_LABELS)))
def test_the_stadium_screen_needs_each_of_its_labels(frame, label):
    screen = frame("stadium")
    name, x, y = STADIUM_LABELS[label]
    height, width = toss.load_image(name).shape
    # Plain gray where the label was.
    screen[y - 6 : y + height + 6, x - 6 : x + width + 6] = 60
    assert not is_stadium(screen, WHOLE)


TEAMS = {
    "stadium": [("Washington", "redskins"), ("Philadelphia", "eagles")],
    "stadium_halftime": [("Washington", "redskins"), ("Philadelphia", "eagles")],
    "stadium_3com": [("Chicago", "cardinals"), ("San Francisco", "49ers")],
}


@pytest.mark.parametrize(("name", "teams"), TEAMS.items())
def test_windows_reads_the_teams_of_a_real_stadium_screen(frame, name, teams):
    away_city, away_nick, home_city, home_nick = (
        read_text(image) for image in cut_teams(frame(name), WHOLE)
    )
    assert [name_team(away_city, away_nick), name_team(home_city, home_nick)] == teams


@pytest.mark.parametrize(
    ("name", "teams"), [(name, TEAMS[name]) for name in DIFFERENT_STADIUMS]
)
@pytest.mark.parametrize("scale", [0.7, 1.5, 2.25])
def test_windows_reads_the_teams_at_every_size(in_window, name, teams, scale):
    window, picture = in_window(name, scale, 100, 0), Picture(100, 0, scale)
    away_city, away_nick, home_city, home_nick = (
        read_text(image) for image in cut_teams(window, picture)
    )
    assert [name_team(away_city, away_nick), name_team(home_city, home_nick)] == teams


def test_the_words_are_cut_without_the_photo_behind_them(frame):
    # Only what is as bright as the words is left, for the text reader.
    for image in cut_teams(frame("stadium"), WHOLE):
        assert image.dtype == np.uint8
        lit = image[image > 0]
        assert lit.size and lit.min() >= toss.WORD_FLOOR
        assert (image == 0).mean() > 0.7


@pytest.mark.parametrize(
    ("text", "toss"),
    [
        (
            "U'RSHINGTON: Philadelphia chooses to receive. Choose goal to defend.",
            Toss("Philadelphia", Choice.RECEIVE),
        ),
        (
            "Philadelphia chooses to receive. Choose goal to defend.",
            Toss("Philadelphia", Choice.RECEIVE),
        ),
        (
            "DENVER: San Francisco chooses to kick. Choose goal to defend.",
            Toss("San Francisco", Choice.KICK),
        ),
        (
            "DENVER: Jacksonville chooses to defend North goal. Choose to receive or kick?",
            Toss("Jacksonville", Choice.GOAL),
        ),
        # With the wind's line below it, and with the lines as the box breaks them.
        (
            "CHICRGO: San Francisco chooses to receive. Choose goal to defend. Wind: MPH",
            Toss("San Francisco", Choice.RECEIVE),
        ),
        (
            "CHICAGO: San\nFrancisco chooses\nto  Receive. Choose",
            Toss("San Francisco", Choice.RECEIVE),
        ),
        # The colon was read as something else: the team before it is in capitals.
        (
            "WRSHINGTOV. Philadelphia chooses to receive. Choose goal to defend.",
            Toss("Philadelphia", Choice.RECEIVE),
        ),
        ("NEW YORK New York chooses to kick.", Toss("New York", Choice.KICK)),
        ("ST. LOUIS: St. Louis chooses to kick.", Toss("St. Louis", Choice.KICK)),
        ("Receive Kick Defend North goal Defend South goal", None),
        ("Washington chooses to", None),
    ],
)
def test_reads_the_sentence(text, toss):
    assert parse_toss(text) == toss


@pytest.mark.parametrize(
    ("toss", "away", "home", "kicks"),
    [
        (Toss("Philadelphia", Choice.RECEIVE), "Washington", "Philadelphia", True),
        (Toss("Washington", Choice.RECEIVE), "Washington", "Philadelphia", False),
        (Toss("Washington", Choice.KICK), "Washington", "Philadelphia", True),
        (Toss("Philadelphia", Choice.KICK), "Washington", "Philadelphia", False),
        (Toss("Phi1adelphia", Choice.KICK), "Washington", "Philadelphia", False),
        (Toss("Washington", Choice.GOAL), "Washington", "Philadelphia", None),
        (Toss("Denver", Choice.RECEIVE), "Washington", "Philadelphia", None),
        (Toss("New York", Choice.RECEIVE), "New York", "New York", None),
        (Toss("Washington", Choice.RECEIVE), None, "Philadelphia", None),
        (Toss("Washington", Choice.RECEIVE), "Washington", None, None),
    ],
)
def test_tells_who_kicks(toss, away, home, kicks):
    assert away_kicks(toss, away, home) is kicks


# The last one, from another recording, has no gray behind its text.
BOXES = {
    "toss_box_opening": "Philadelphia",
    "toss_box_halftime": "Washington",
    "toss_box_overtime": "Philadelphia",
    "toss_box_on_black": "San Francisco",
}
# The other two are drawn like the opening one.
DIFFERENT_BOXES = ["toss_box_opening", "toss_box_on_black"]
SIZES = [0.7, 1.5]


@pytest.mark.parametrize(
    ("name", "there"),
    [
        *[(name, True) for name in BOXES],
        ("toss_coin", False),
        ("toss_heads_tails", False),
        ("toss_menu", False),
        ("blank", False),
        ("referee_on_black", False),
        ("end_of_game_on_black", False),
    ],
)
def test_knows_the_sentence_box(frame, name, there):
    assert has_box(frame(name), WHOLE) is there


@pytest.mark.parametrize(
    ("name", "scale"),
    [
        *((name, scale) for name in DIFFERENT_BOXES for scale in SIZES),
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
    # Its text is too small to be read there, though.
    assert has_box(in_bad_stream(name), Picture(0, 0, 1.3))


@pytest.mark.parametrize(
    ("name", "there"),
    [
        ("toss_box_opening", True),
        ("toss_box_overtime", True),
        ("toss_box_on_black", True),
        ("toss_heads_tails", True),
        ("toss_menu", True),
        ("toss_coin", True),
        ("toss_box_halftime", False),
        ("blank", False),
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
def test_windows_reads_a_real_box(frame, name, city):
    text = read_text(cut_box(frame(name), WHOLE))
    assert parse_toss(text) == Toss(city, Choice.RECEIVE)


@pytest.mark.parametrize(
    ("name", "city"),
    # The one before overtime has the same sentence as the opening one.
    [each for each in BOXES.items() if each[0] != "toss_box_overtime"],
)
@pytest.mark.parametrize("scale", [0.8, 1.5, 2.25])
def test_windows_reads_who_chose_at_these_sizes(in_window, name, city, scale):
    # In a smaller player the box's small letters are no longer read.
    window, picture = in_window(name, scale, 100, 0), Picture(100, 0, scale)
    toss = parse_toss(read_text(cut_box(window, picture)))
    assert toss is not None
    assert toss.choice is Choice.RECEIVE
    # The city may come with a slip, which matching it to the two teams forgives.
    assert away_kicks(toss, city, "Elsewhere") is False


# The mouse pointer lies on Tails in the first and on Heads in the second.
HEADS_OR_TAILS = ["toss_heads_tails", "toss_heads_tails_denver"]


@pytest.mark.parametrize(
    ("name", "is_it"),
    [
        ("toss_heads_tails", True),
        ("toss_heads_tails_denver", True),
        ("toss_menu", False),
        ("toss_coin", False),
    ],
)
def test_knows_the_page_with_heads_and_tails(frame, name, is_it):
    assert is_heads_or_tails(frame(name), WHOLE) is is_it


@pytest.mark.parametrize(
    ("name", "scale"),
    [
        *((name, scale) for name in HEADS_OR_TAILS for scale in SIZES),
        # In full screen.
        ("toss_heads_tails", 2.25),
    ],
)
def test_knows_heads_and_tails_at_every_size(in_window, name, scale):
    assert is_heads_or_tails(in_window(name, scale, 100, 0), Picture(100, 0, scale))


@pytest.mark.parametrize("scale", [0.7, 1.5, 2.25])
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
        monkeypatch.setattr(reader.time, "monotonic", lambda: self._now)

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


def test_the_stadium_screen_names_the_teams_and_nothing_else(game):
    game.show("stadium")
    seen = game.reader
    assert (seen.away_name.name, seen.home_name.name) == ("Washington", "Philadelphia")
    assert (seen.away_nickname, seen.home_nickname) == ("redskins", "eagles")
    assert seen.display is None
    assert seen.toss_up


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


def test_the_second_half_keeps_the_score_the_quarter_and_the_time(game):
    game.show("one_frame_14_3")  # the 2nd quarter, 10:28
    game.show("halftime", "stadium_halftime")
    assert str(game.reader.display) == "Washington 14, Philadelphia 3"
    assert game.reader.situation.quarter == 2
    game.show("toss_box_halftime")
    display = game.reader.display
    assert str(display) == "Washington 14, Philadelphia 3"
    # The quarter turns at 0:00, not here.
    assert (display.quarter, display.seconds_left) == (2, 628)
    assert (display.away_timeouts, display.home_timeouts) == (3, 3)
    # Washington chose to receive, so the home team kicks.
    assert display.away_has_ball is False


def test_the_coin_toss_before_overtime_expects_a_kick(game):
    game.show("score_18_14")  # the 4th quarter, and other teams than the box's
    game.show("toss_box_overtime")
    display = game.reader.display
    assert (display.away_points, display.home_points) == (18, 14)
    assert (display.quarter, display.seconds_left) == (4, 94)
    assert display.away_has_ball is None
    assert game.reader.clock.kick_due


def test_a_coin_toss_never_adds_a_quarter(game):
    game.show("one_frame_7_0")  # the 1st quarter
    game.show("toss_box_overtime", "toss_box_overtime", "toss_coin")
    game.show("overtime_field", "toss_box_overtime", "toss_coin", "toss_box_overtime")
    assert game.reader.situation.quarter == 1
    game.show("one_frame_14_3", "toss_box_halftime")
    assert game.reader.situation.quarter == 2


def test_a_quarter_that_ended_at_zero_is_the_next_one_at_the_coin_toss(game):
    # The last play of the half ended with 0:00 on our clock.
    game.show("one_frame_14_3")
    game.reader.situation.seconds_left = 0
    game.show("referee", "halftime", "stadium_halftime", "toss_box_halftime")
    display = game.reader.display
    assert (display.quarter, display.seconds_left) == (3, 900)
    assert game.reader.clock.kick_due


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


@pytest.mark.parametrize("name", ["blank", "referee_on_black", "end_of_game_on_black"])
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
