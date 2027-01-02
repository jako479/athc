"""Knowing when a score on top would be in the way."""

from collections.abc import Callable
from itertools import cycle
from pathlib import Path

import cv2
import numpy as np
import pytest

from athc.scorebug.display import INJURY_LEFT
from athc.scorebug.picture import Picture
from athc.scorebug.video import screens
from athc.scorebug.video.screens import (
    BRIGHTEST_IN_BOX,
    COLOR_STEP,
    MIN_COLORED,
    MIN_END_MATCH,
    MIN_INJURY_MATCH,
    MIN_MAIN_MENU_MATCH,
    MIN_PENALTY_MATCH,
    cut_view,
    is_break,
    is_injury_up,
    is_kick,
    is_main_menu,
    is_penalty_up,
    is_quarter_over,
    is_referee_up,
    is_report_up,
    is_unrendered_scoreboard,
)
from athc.scorebug.video.watcher import Watcher

WHOLE = Picture(0, 0, 1)
PLACE = (1.5, 203, 143)
FRAMES = Path(__file__).parent / "data" / "frames"
SIZES = [0.7, 1, 1.5, 2.25]


@pytest.mark.parametrize("name", ["halftime", "results"])
@pytest.mark.parametrize("scale", [0.7, 2.25])
def test_knows_halftime_and_the_end(in_window, name, scale):
    assert is_break(in_window(name, scale, 100, 0), Picture(100, 0, scale))


@pytest.mark.parametrize("name", ["gameplay", "menu"])
def test_other_screens_are_no_break(frame, name):
    assert not is_break(frame(name), WHOLE)


@pytest.mark.parametrize(
    ("name", "is_it", "scale"),
    [("main_menu", True, scale) for scale in (0.7, 1, 2.25)],
)
def test_knows_the_main_menu(in_window, name, is_it, scale):
    screen, picture = in_window(name, scale, 100, 0), Picture(100, 0, scale)
    assert is_main_menu(screen, picture) is is_it


@pytest.mark.parametrize(("name", "is_it"), [("main_menu", True), ("menu", False)])
def test_knows_the_main_menu_in_a_bad_stream(in_bad_stream, name, is_it):
    assert is_main_menu(in_bad_stream(name), Picture(0.15, 0.15, 1.3)) is is_it


def test_no_other_frame_is_the_main_menu(frame):
    names = {file.stem for file in FRAMES.glob("*.png")} - {"main_menu"}
    whole = [name for name in names if frame(name).shape[:2] == (480, 616)]
    assert "gameplay" in whole
    assert [name for name in whole if is_main_menu(frame(name), WHOLE)] == []


@pytest.mark.parametrize(
    ("match", "is_it"),
    [(MIN_MAIN_MENU_MATCH, True), (MIN_MAIN_MENU_MATCH - 0.01, False)],
)
def test_the_main_menu_needs_a_good_match(monkeypatch, frame, match, is_it):
    monkeypatch.setattr(screens, "best_match", lambda *_: (match, 0, 0))
    assert is_main_menu(frame("gameplay"), WHOLE) is is_it


@pytest.mark.parametrize("scale", [1])
def test_knows_the_referee_on_black(in_window, scale):
    screen, picture = in_window("referee_on_black", scale, 100, 0), (100, 0, scale)
    assert is_referee_up(screen, Picture(*picture))


# Both are a penalty to accept or decline.
PENALTIES = ["penalty_choice", "referee"]


@pytest.mark.parametrize("name", ["penalty_choice"])
@pytest.mark.parametrize("scale", [0.7, 2.25])
def test_knows_a_penalty(in_window, name, scale):
    screen, picture = in_window(name, scale, 100, 0), Picture(100, 0, scale)
    assert is_penalty_up(screen, picture) is (name in PENALTIES)


# A penalty, and the referee without one.
@pytest.mark.parametrize("name", ["penalty_choice", "referee_arm_up"])
def test_knows_a_penalty_in_a_bad_stream(in_bad_stream, name):
    screen, picture = in_bad_stream(name), Picture(0.15, 0.15, 1.3)
    assert is_penalty_up(screen, picture) is (name in PENALTIES)


def test_no_other_frame_has_a_penalty(frame):
    names = [file.stem for file in FRAMES.glob("*.png")]
    whole = [name for name in names if frame(name).shape[:2] == (480, 616)]
    found = [
        name
        for name in whole
        if is_referee_up(frame(name), WHOLE) and is_penalty_up(frame(name), WHOLE)
    ]
    assert sorted(found) == PENALTIES


@pytest.mark.parametrize(
    ("match", "is_up"), [(MIN_PENALTY_MATCH, True), (MIN_PENALTY_MATCH - 0.01, False)]
)
def test_a_penalty_needs_a_good_match(monkeypatch, frame, match, is_up):
    monkeypatch.setattr(screens, "best_match", lambda *_: (match, 0, 0))
    assert is_penalty_up(frame("gameplay"), WHOLE) is is_up


# What the referee says at the end of a quarter.
ENDS = ["end_of_half", "end_of_quarter", "end_of_regulation"]


# After a touchdown in overtime the game is over with time left on the clock.
@pytest.mark.parametrize("name", [*ENDS, "end_of_game_on_black"])
@pytest.mark.parametrize("scale", [0.7, 2.25])
def test_knows_the_end_of_a_quarter(in_window, name, scale):
    screen, picture = in_window(name, scale, 100, 0), Picture(100, 0, scale)
    assert is_quarter_over(screen, picture) is (name in ENDS)


@pytest.mark.parametrize("name", [*ENDS, "end_of_game_on_black"])
def test_knows_the_end_of_a_quarter_in_a_bad_stream(in_bad_stream, name):
    screen, picture = in_bad_stream(name), Picture(0.15, 0.15, 1.3)
    assert is_quarter_over(screen, picture) is (name in ENDS)


def test_no_other_frame_has_the_end_of_a_quarter(frame):
    names = [file.stem for file in FRAMES.glob("*.png")]
    whole = [name for name in names if frame(name).shape[:2] == (480, 616)]
    found = [name for name in whole if is_quarter_over(frame(name), WHOLE)]
    assert sorted(found) == ENDS


@pytest.mark.parametrize(
    ("match", "is_over"), [(MIN_END_MATCH, True), (MIN_END_MATCH - 0.01, False)]
)
def test_the_end_of_a_quarter_needs_a_good_match(monkeypatch, frame, match, is_over):
    monkeypatch.setattr(screens, "best_match", lambda *_: (match, 0, 0))
    assert is_quarter_over(frame("gameplay"), WHOLE) is is_over


# Every score screen in the test frames, also those that are half drawn or garbled.
SCORE_SCREENS = [
    "extra_point_13_6",
    "extra_point_6_0",
    "faint_down_7_6",
    "final_18_21",
    "final_28_14",
    "garbled_scoreboard",
    "goal_to_go",
    "half_drawn_15_6",
    "half_drawn_7_3",
    "kickoff_7_6",
    "late_seconds_14_41",
    "no_score_2nd",
    "no_score_overtime",
    "one_frame_14_3",
    "one_frame_7_0",
    "overtime_1st_down",
    "overtime_4th_down",
    "overtime_kickoff",
    "score_18_14",
    "time_out_empty_box",
    "timeouts_3_1",
    "try_defense_18_20",
    "try_kicks_13_6",
    "try_pressed_13_6",
    "two_point_18_12",
    "unread_down_0_0",
    "unread_down_28_14",
]


# The one that has the least of its colors, and those that are garbled, half drawn or
# without any plays.
@pytest.mark.parametrize(
    "name",
    [
        "final_18_21",
        "garbled_scoreboard",
        "half_drawn_15_6",
        "time_out_empty_box",
    ],
)
def test_knows_a_scoreboard_by_its_colors(in_window, in_bad_stream, name):
    for scale in SIZES:
        screen, picture = in_window(name, scale, 100, 0), Picture(100, 0, scale)
        assert is_unrendered_scoreboard(screen, picture), scale
    assert is_unrendered_scoreboard(in_bad_stream(name), Picture(0.15, 0.15, 1.3))


def test_no_other_frame_has_the_colors_of_a_scoreboard(frame, in_bad_stream):
    names = {file.stem for file in FRAMES.glob("*.png")} - set(SCORE_SCREENS)
    whole = [name for name in names if frame(name).shape[:2] == (480, 616)]
    assert {"gameplay", "toss_menu", "snow_kick_1", "snow_kick_2"} <= set(whole)
    bad = Picture(0.15, 0.15, 1.3)
    for name in whole:
        assert not is_unrendered_scoreboard(frame(name), WHOLE), name
        assert not is_unrendered_scoreboard(in_bad_stream(name), bad), name


def test_a_scoreboard_out_of_the_window_has_no_colors(frame):
    screen = frame("timeouts_3_1")
    for picture in (Picture(-616, 0, 1), Picture(0, -480, 1), Picture(0, 480, 1)):
        assert not is_unrendered_scoreboard(screen, picture)


GREEN, GRAY = (0, 90, 0), (130, 130, 130)
# The strip and the plays above and below it: x, y, width and height.
STRIP, ABOVE, BELOW = (10, 222, 590, 54), (28, 108, 562, 94), (28, 290, 562, 94)


def painted(colors: dict, rows: dict | None = None) -> np.ndarray:
    """Return a black picture with a color in each place, or in its first rows only."""
    screen = np.zeros((480, 616, 3), np.uint8)
    for place in (STRIP, ABOVE, BELOW):
        x, y, width, height = place
        shown = (rows or {}).get(place, height)
        color = colors.get(place, GREEN if place is STRIP else GRAY)
        screen[y : y + shown, x : x + width] = color
    return screen


# In blue, green and red, as a frame has them.
@pytest.mark.parametrize(
    ("color", "counts"),
    [
        ((0, 45, 0), True),
        ((0, 44, 0), False),
        ((75, 100, 0), True),
        ((76, 100, 0), False),
        ((0, 100, 75), True),
        ((0, 100, 76), False),
    ],
)
def test_what_counts_as_the_green_of_the_strip(color, counts):
    assert is_unrendered_scoreboard(painted({STRIP: color}), WHOLE) is counts


@pytest.mark.parametrize(
    ("color", "counts"),
    [
        ((90, 90, 90), True),
        ((89, 90, 90), False),
        ((170, 170, 170), True),
        ((171, 170, 170), False),
        ((100, 120, 110), True),
        ((100, 121, 110), False),
    ],
)
def test_what_counts_as_the_gray_of_the_plays(color, counts):
    assert is_unrendered_scoreboard(painted({ABOVE: color}), WHOLE) is counts


@pytest.mark.parametrize(
    "place", [STRIP, ABOVE, BELOW], ids=["strip", "above", "below"]
)
@pytest.mark.parametrize(("less", "is_one"), [(0, True), (1, False)])
def test_half_of_each_place_must_have_its_color(place, less, is_one):
    assert MIN_COLORED == 0.5
    looked_at = len(range(0, place[3], COLOR_STEP))
    assert looked_at % 2 == 0
    rows = {place: (looked_at // 2 - less) * COLOR_STEP}
    assert is_unrendered_scoreboard(painted({}, rows), WHOLE) is is_one


ENDS_OF_PLAYS = [
    "referee_arm_up",
    "referee_turf",
    "referee_rain",
    "referee_snow",
    "play_report_over_the_crowd",
]


@pytest.mark.parametrize(
    ("name", "scale"),
    [
        *((name, 0.7) for name in ENDS_OF_PLAYS),
        # In full screen, one of each kind.
        ("referee", 2.25),
        ("play_report_over_the_crowd", 2.25),
    ],
)
def test_knows_the_end_of_a_play(in_window, name, scale):
    screen, picture = in_window(name, scale, 100, 0), Picture(100, 0, scale)
    assert is_report_up(screen, picture) is name.startswith("play_report")
    assert is_referee_up(screen, picture) is name.startswith("referee")


@pytest.mark.parametrize("name", ["gameplay"])
def test_no_play_ends_on_other_screens(frame, name):
    assert not is_report_up(frame(name), WHOLE)
    assert not is_referee_up(frame(name), WHOLE)


LONG_REPORTS = ["play_report_13_lines"]


@pytest.mark.parametrize("name", LONG_REPORTS)
@pytest.mark.parametrize("scale", [1])
def test_knows_a_long_play_report(in_window, name, scale):
    assert is_report_up(in_window(name, scale, 100, 0), Picture(100, 0, scale))


@pytest.mark.parametrize("name", LONG_REPORTS)
def test_knows_a_long_play_report_in_a_bad_stream(in_bad_stream, name):
    assert is_report_up(in_bad_stream(name), Picture(0.15, 0.15, 1.3))


def report_at(frame: Callable[[str], np.ndarray], top: int) -> np.ndarray:
    """Return the field with a report's buttons moved to start at this row."""
    screen = frame("gameplay")
    # In `play_report` the buttons start at row 157, and their dark box 7 rows higher.
    screen[top - 7 : top + 33, 184:436] = frame("play_report")[150:190, 184:436]
    return screen


@pytest.mark.parametrize(
    ("top", "is_up"),
    [(65, True), (293, True), (304, False)],
    ids=["one line", "21 lines", "22 lines"],
)
def test_knows_a_play_report_of_one_to_21_lines(frame, top, is_up):
    # No recording has a report this short or this long, so the buttons are moved: they
    # start at row 111 below five lines, and 11.4 rows lower for each line more.
    assert is_report_up(report_at(frame, top), WHOLE) is is_up


# A penalty's two buttons look much like the report's, and sit lower than any report's.
# The end line of an end zone looks most like them where a long report has them.
LOOK_ALIKES = ["penalty_choice", "end_line"]


@pytest.mark.parametrize("name", LOOK_ALIKES)
@pytest.mark.parametrize("scale", [0.7, 1, 2.25])
def test_what_looks_like_the_buttons_is_no_play_report(in_window, name, scale):
    assert not is_report_up(in_window(name, scale, 100, 0), Picture(100, 0, scale))


@pytest.mark.parametrize("name", LOOK_ALIKES)
def test_what_looks_like_the_buttons_is_none_in_a_bad_stream(in_bad_stream, name):
    assert not is_report_up(in_bad_stream(name), Picture(0.15, 0.15, 1.3))


@pytest.mark.parametrize(
    ("name", "scale"),
    [
        ("injury_blue", 0.7),
        ("injury_blue", 1),
        ("injury_over_a_number", 1),
        # In full screen.
        ("injury_two_lines", 2.25),
    ],
)
def test_knows_an_injury_message(in_window, name, scale):
    assert is_injury_up(in_window(name, scale, 100, 0), Picture(100, 0, scale))


def test_the_box_of_an_injury_message_always_starts_at_the_same_place(frame):
    # Rows that even the shortest message covers.
    gray = cv2.cvtColor(frame("injury_two_lines"), cv2.COLOR_BGR2GRAY)[425:468]
    assert np.median(gray[:, INJURY_LEFT]) <= BRIGHTEST_IN_BOX
    assert np.median(gray[:, INJURY_LEFT - 1]) > BRIGHTEST_IN_BOX


@pytest.mark.parametrize("name", ["injury_over_a_number"])
def test_knows_an_injury_message_in_a_bad_stream(in_bad_stream, name):
    assert is_injury_up(in_bad_stream(name), Picture(0.15, 0.15, 1.3))


@pytest.mark.parametrize("columns", [(360, 420), (560, 612)], ids=["left", "right"])
def test_an_injury_message_needs_both_corners_of_its_box(frame, columns):
    screen = frame("injury_blue")
    # Plain field where one corner of the box was.
    screen[436:476, slice(*columns)] = (20, 90, 20)
    assert not is_injury_up(screen, WHOLE)


@pytest.mark.parametrize(
    ("rows", "columns"),
    [
        ((440, 476), (345, 375)),
        ((440, 476), (604, 612)),
    ],
    ids=["number on the left", "on the right"],
)
def test_knows_an_injury_message_whatever_is_beside_it(frame, rows, columns):
    # No recording has a yard line or a yard number right beside the box, so it is drawn.
    screen = frame("injury_over_a_number")
    screen[slice(*rows), slice(*columns)] = 235
    assert is_injury_up(screen, WHOLE)


@pytest.mark.parametrize(
    ("name", "scale"),
    [
        # Of all frames this one looks most like an injury message.
        *(("end_zone", scale) for scale in (0.7, 1, 2.25)),
        # With a report up the edges of the box alone would count.
        ("play_report", 1),
    ],
)
def test_no_other_screen_has_an_injury_message(in_window, name, scale):
    assert not is_injury_up(in_window(name, scale, 100, 0), Picture(100, 0, scale))


@pytest.mark.parametrize(
    ("match", "is_up"), [(MIN_INJURY_MATCH, True), (MIN_INJURY_MATCH - 0.01, False)]
)
def test_an_injury_message_needs_a_good_match(monkeypatch, frame, match, is_up):
    monkeypatch.setattr(screens, "best_match", lambda *_: (match, 0, 0))
    assert is_injury_up(frame("gameplay"), WHOLE) is is_up


@pytest.mark.parametrize(
    ("name", "scale"),
    # The controls are still coming up. Where they are up, the message is read below.
    [("injury_under_controls_fading", 1)],
)
def test_knows_an_injury_message_under_the_players_controls(in_window, name, scale):
    assert is_injury_up(in_window(name, scale, 100, 0), Picture(100, 0, scale))


@pytest.mark.parametrize(
    ("name", "scale"),
    [("injury_under_controls_small", 0.75), ("injury_under_controls_large", 1.5)],
)
def test_knows_it_under_the_controls_of_a_small_and_a_large_player(frame, name, scale):
    assert is_injury_up(frame(name), Picture(0, 0, scale))


@pytest.mark.parametrize("name", ["controls_over_a_report"])
@pytest.mark.parametrize("scale", [1])
def test_the_players_controls_are_no_injury_message(in_window, name, scale):
    assert not is_injury_up(in_window(name, scale, 100, 0), Picture(100, 0, scale))


def test_under_the_controls_an_injury_message_needs_the_report(frame):
    screen = frame("injury_under_controls_two_lines")
    assert is_injury_up(screen, WHOLE)
    # Plain field where the two buttons of the report were.
    screen[160:205, 180:440] = (20, 90, 20)
    assert not is_report_up(screen, WHOLE)
    assert not is_injury_up(screen, WHOLE)


def edges_match(monkeypatch, left: float, right: float) -> list[np.ndarray]:
    """Have the edges of the two corners match this well, and nothing else match.

    Return the list that fills with the parts of the corners that were compared.
    """
    matches, parts = cycle([left, right]), []

    def match_part(_area, _image, part):
        parts.append(part)
        return np.array([[0.0, next(matches)]], np.float32)

    monkeypatch.setattr(screens, "best_match", lambda *_: (0.0, 0, 0))
    monkeypatch.setattr(screens, "match_part", match_part)
    monkeypatch.setattr(screens, "is_report_up", lambda *_: True)
    return parts


@pytest.mark.parametrize(
    ("match", "is_up"), [(MIN_INJURY_MATCH, True), (MIN_INJURY_MATCH - 0.01, False)]
)
@pytest.mark.parametrize("corner", [0, 1], ids=["left", "right"])
def test_the_edge_of_each_corner_needs_a_good_match(
    monkeypatch, frame, corner, match, is_up
):
    edges = [0.9, 0.9]
    edges[corner] = match
    edges_match(monkeypatch, *edges)
    assert is_injury_up(frame("gameplay"), WHOLE) is is_up


def test_the_edge_is_eight_rows_and_eight_columns_of_each_corner(monkeypatch, frame):
    parts = edges_match(monkeypatch, 0.9, 0.9)
    assert is_injury_up(frame("gameplay"), WHOLE)
    left, right = parts[:2]
    assert left.shape == right.shape == (26, 40)
    # The lowest rows, and the columns at the side of the box.
    assert left[18:].all() and left[:, :8].all() and not left[:18, 8:].any()
    assert right[18:].all() and right[:, 32:].all() and not right[:18, :32].any()


@pytest.mark.parametrize(
    ("name", "kicked", "scale"),
    [
        # The weakest kick of all, and the busiest pair of frames before a kick.
        *(("onside_kick", True, scale) for scale in (0.7, 1, 2.25)),
        *(("run_up", False, scale) for scale in (0.7, 1, 2.25)),
    ],
)
def test_knows_the_kick_of_a_kickoff(in_window, name, kicked, scale):
    picture = Picture(100, 0, scale)
    before, after = (
        cut_view(in_window(f"{name}_{number}", scale, 100, 0), picture)
        for number in (1, 2)
    )
    assert is_kick(before, after) is kicked


def views(changed: int, by: int) -> tuple[np.ndarray, np.ndarray]:
    """Return two views of 10,000 pixels, of which this many differ by this much."""
    before = np.full((100, 100), 100, np.uint8)
    after = before.copy()
    after.flat[:changed] += by
    return before, after


@pytest.mark.parametrize(("changed", "kicked"), [(499, False), (500, True)])
def test_a_kick_changes_five_percent_of_the_picture(changed, kicked):
    assert is_kick(*views(changed, 26)) is kicked


@pytest.mark.parametrize(("by", "kicked"), [(25, False), (26, True)])
def test_a_pixel_has_changed_if_it_differs_by_more_than_25(by, kicked):
    assert is_kick(*views(10_000, by)) is kicked


@pytest.mark.parametrize(
    ("rows", "kicked"),
    [((59, 76), False), ((60, 77), True), ((383, 400), True), ((384, 401), False)],
    ids=["one row above", "at the top", "at the bottom", "one row below"],
)
def test_a_kick_shows_between_rows_60_and_400(rows, kicked):
    # Of the 340 rows, 17 are five percent and 16 just under.
    before = np.full((480, 616, 3), 100, np.uint8)
    after = before.copy()
    after[slice(*rows)] = 200
    assert is_kick(cut_view(before, WHOLE), cut_view(after, WHOLE)) is kicked


# The game picture in the smallest player that was captured, where the big icon of a
# video that is paused or played on is largest beside the players.
SMALL_PLAYER = Picture(0.1, -17.3, 0.86)


@pytest.mark.parametrize(
    ("before", "after"),
    [("pause_icon_1", "pause_icon_2"), ("play_icon_1", "play_icon_2")],
    ids=["pause comes", "play comes"],
)
def test_the_big_icon_of_the_player_is_no_kick(frame, before, after):
    first, second = (cut_view(frame(name), SMALL_PLAYER) for name in (before, after))
    assert not is_kick(first, second)


@pytest.mark.parametrize(
    ("break_screen", "first"),
    # The scoreboard, or the field if the browser skipped it.
    [("halftime", "one_frame_7_0"), ("results", "gameplay")],
)
def test_a_break_lasts_until_the_field_or_a_scoreboard(in_window, break_screen, first):
    watcher = Watcher()
    board = in_window("final_28_14", *PLACE)
    watcher.take(board)
    watcher.locate(board)
    watcher.take(in_window(break_screen, *PLACE))
    # What follows it is not the field yet, and neither is a screen that nobody knows.
    for name in ("blank", "referee", "referee_on_black", "menu"):
        watcher.take(in_window(name, *PLACE))
        assert watcher.on_break
    watcher.take(in_window(first, *PLACE))
    assert not watcher.on_break


def at_halftime(in_window) -> Watcher:
    """Return a watcher that has seen a score screen and then the halftime screen."""
    watcher = Watcher()
    board = in_window("one_frame_14_3", *PLACE)
    watcher.take(board)
    watcher.locate(board)
    watcher.take(in_window("halftime", *PLACE))
    return watcher


def test_a_break_also_ends_with_a_read_coin_toss(in_window):
    watcher = at_halftime(in_window)
    for name in ("stadium_halftime", "toss_menu"):
        watcher.take(in_window(name, *PLACE))
        assert watcher.on_break
    # The box ends the break, and the score is back with the field.
    watcher.take(in_window("toss_box_halftime", *PLACE))
    assert not watcher.on_break
    assert watcher.in_the_way
    watcher.take(in_window("blank", *PLACE))
    assert watcher.in_the_way
    watcher.take(in_window("opening_kick_1", *PLACE))
    assert not watcher.in_the_way


def test_a_coin_toss_that_is_not_read_keeps_the_break_until_the_field(in_window):
    watcher = at_halftime(in_window)
    for name in ("stadium_halftime", "toss_menu", "blank"):
        watcher.take(in_window(name, *PLACE))
        assert watcher.on_break
        assert watcher.in_the_way
    # The field is known by its clock.
    watcher.take(in_window("opening_kick_1", *PLACE))
    assert watcher.on_break
    watcher.take(in_window("gameplay", *PLACE))
    assert not watcher.on_break
    assert not watcher.in_the_way


def test_another_video_is_not_on_a_break(in_window):
    watcher = Watcher()
    board = in_window("final_28_14", *PLACE)
    watcher.take(board)
    watcher.locate(board)
    watcher.take(in_window("halftime", *PLACE))
    watcher.new_game()
    assert not watcher.on_break
