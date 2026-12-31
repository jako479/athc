"""Knowing when the game is paused, and time that stands still meanwhile."""

from itertools import cycle

import cv2
import numpy as np
import pytest

from athc.scorebug.picture import Picture, best_match, load_image
from athc.scorebug.video import pause
from athc.scorebug.video.pause import (
    MIN_MESSAGE_MATCH,
    SCREEN_SLACK,
    GameScreen,
    GameTime,
    Message,
    read_message,
    read_screen,
)
from tests.unit.scorebug.conftest import FRAMES

WHOLE = Picture(0, 0, 1)


@pytest.fixture
def now(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(pause.time, "monotonic", lambda: now[0])
    return now


def test_game_time_stands_still_while_held(now):
    game = GameTime()
    start = game.now()
    now[0] += 3
    game.hold(True)
    assert game.is_held
    now[0] += 60
    assert game.now() == start + 3
    # Being told again changes nothing.
    game.hold(True)
    now[0] += 60
    assert game.now() == start + 3


def test_game_time_goes_on_from_where_it_stood(now):
    game = GameTime()
    start = game.now()
    for _ in range(2):
        game.hold(True)
        now[0] += 60
        game.hold(False)
        game.hold(False)
        now[0] += 2
    assert not game.is_held
    assert game.now() == start + 4


MESSAGES = [
    ("game_paused", Message.PAUSED),
    ("quit_question", Message.QUIT),
    ("save_question", Message.SAVE),
    ("statistics_question", Message.STATISTICS),
]


@pytest.mark.parametrize(
    ("name", "message", "scale"),
    [
        *((*each, scale) for each in MESSAGES for scale in (0.7, 1, 1.5)),
        # In full screen.
        ("game_paused", Message.PAUSED, 2.25),
    ],
)
def test_knows_the_messages_of_a_game_that_stands_still(
    in_window, name, message, scale
):
    picture = Picture(100, 0, scale)
    assert read_message(in_window(name, scale, 100, 0), picture) is message
    # The picture's size may be found a little off.
    for off in (0.99, 1.01):
        picture = Picture(100, 0, scale * off)
        assert read_message(in_window(name, scale, 100, 0), picture) is message


def test_knows_the_message_in_the_games_own_window(frame):
    # As captured, where the picture is a little larger than in the recordings.
    window = frame("game_paused_window")
    assert window.shape[:2] == (506, 642)
    assert read_message(window, Picture(0, 0, 642 / 616)) is Message.PAUSED
    assert read_message(window, Picture(0, 0, 506 / 480)) is Message.PAUSED


@pytest.mark.parametrize(("name", "message"), MESSAGES)
def test_knows_the_messages_in_a_bad_stream(in_bad_stream, name, message):
    assert read_message(in_bad_stream(name), Picture(0, 0, 1.3)) is message


def test_no_other_screen_has_a_message(frame):
    known = [name for name, _ in MESSAGES]
    for file in sorted(FRAMES.glob("*.png")):
        image = frame(file.stem)
        if image.shape[:2] == (480, 616) and file.stem not in known:
            assert read_message(image, WHOLE) is None, file.stem


@pytest.mark.parametrize(
    ("left", "right", "is_read"),
    [(0.68, 0.68, True), (0.67, 0.9, False), (0.9, 0.67, False)],
)
def test_both_halves_of_a_message_match(monkeypatch, frame, left, right, is_read):
    assert MIN_MESSAGE_MATCH == 0.68
    halves = cycle((left, right))
    monkeypatch.setattr(pause, "best_match", lambda *_: (next(halves), 0, 0))
    assert (read_message(frame("gameplay"), WHOLE) is not None) is is_read


SCREENS = [
    ("camera_screen", GameScreen.CAMERA),
    ("game_settings", GameScreen.SIDELINE_REPORT),
    ("detail_settings", GameScreen.SIDELINE_REPORT),
    ("statistics", GameScreen.STATISTICS),
]
# Both settings screens have the very same words.
DIFFERENT_SCREENS = [each for each in SCREENS if each[0] != "detail_settings"]


@pytest.mark.parametrize(
    ("name", "screen", "scale"),
    [
        *((*each, scale) for each in DIFFERENT_SCREENS for scale in (0.7, 1, 1.5)),
        ("detail_settings", GameScreen.SIDELINE_REPORT, 1),
        # In full screen.
        ("statistics", GameScreen.STATISTICS, 2.25),
    ],
)
def test_knows_the_games_own_screens(in_window, name, screen, scale):
    window = in_window(name, scale, 100, 0)
    # The picture's size may be found a little off.
    for off in (0.99, 1, 1.01):
        assert read_screen(window, Picture(100, 0, scale * off)) is screen, off


@pytest.mark.parametrize(("name", "screen"), DIFFERENT_SCREENS)
def test_knows_the_screens_in_a_bad_stream(in_bad_stream, name, screen):
    assert read_screen(in_bad_stream(name), Picture(0, 0, 1.3)) is screen


# The owner's screenshots, as captured. Their picture is a little larger than in the
# recordings, and not quite as much wider as it is higher.
WINDOWS = [Picture(0, 0, 642 / 616), Picture(0, 0, 507 / 480)]


@pytest.mark.parametrize(("name", "screen"), SCREENS)
@pytest.mark.parametrize("picture", WINDOWS)
def test_knows_the_screens_in_the_games_own_window(frame, name, screen, picture):
    window = frame(f"{name}_window")
    assert window.shape[:2] == (507, 642)
    assert read_screen(window, picture) is screen


@pytest.mark.parametrize("picture", WINDOWS)
def test_knows_the_statistics_question_in_the_games_own_window(frame, picture):
    window = frame("statistics_question_window")
    assert window.shape[:2] == (507, 642)
    assert read_message(window, picture) is Message.STATISTICS


# The two buttons at the top of the camera screen, by their rows and columns.
MODE, WHAT = (slice(39, 54), slice(173, 218)), (slice(59, 75), slice(173, 218))


@pytest.mark.parametrize("ground", ["gameplay", "snow_kick_1"])
def test_knows_the_camera_screen_on_any_ground(frame, ground):
    # The camera can be turned to anything, which then lies around the buttons.
    field, camera = frame(ground), frame("camera_screen")
    assert read_screen(field, WHOLE) is None
    for button in (MODE, WHAT):
        field[button] = camera[button]
    assert read_screen(field, WHOLE) is GameScreen.CAMERA


@pytest.mark.parametrize("missing", [MODE, WHAT], ids=["Mode", "What"])
def test_the_camera_screen_needs_both_buttons(frame, missing):
    window = frame("camera_screen")
    assert read_screen(window, WHOLE) is GameScreen.CAMERA
    window[missing] = 0
    assert read_screen(window, WHOLE) is None


def test_yard_lines_that_look_like_one_button_are_no_camera_screen(monkeypatch, frame):
    # An ordinary play, whose lines match Mode better than its limit.
    lines, seen = frame("lines_like_mode"), {}

    def match(area: np.ndarray, image: np.ndarray) -> tuple[float, int, int]:
        found = best_match(area, image)
        for name in ("camera_mode.png", "camera_what.png"):
            if image is load_image(name):
                seen[name] = found[0]
        return found

    monkeypatch.setattr(pause, "best_match", match)
    assert read_screen(lines, WHOLE) is None
    assert seen["camera_mode.png"] >= 0.56 > seen["camera_what.png"]


def test_the_bottom_of_the_picture_does_not_tell_the_camera_screen(frame):
    # The player's own controls come up there, and a recording may leave it out.
    window = frame("camera_screen")
    assert read_screen(window[:420], WHOLE) is GameScreen.CAMERA
    window[420:] = 0
    assert read_screen(window, WHOLE) is GameScreen.CAMERA


# Where the words of each screen are, by their first and last column and row.
WORDS = {
    "camera_screen": (173, 218, 39, 75),
    "game_settings": (455, 600, 28, 44),
    "statistics": (523, 580, 28, 44),
}


@pytest.mark.parametrize(("name", "screen"), DIFFERENT_SCREENS)
def test_the_mouse_pointer_never_ends_a_screen(frame, name, screen):
    # The game draws its pointer itself. Both settings screens are the same around the
    # one on Detail Settings, so what differs there is the pointer.
    spot = slice(40, 56), slice(263, 275)
    pointer, without = frame("detail_settings")[spot], frame("game_settings")[spot]
    is_pointer = cv2.absdiff(pointer, without).max(axis=2) > 25
    height, width = is_pointer.shape
    assert is_pointer.sum() > 80
    window = frame(name)
    left, right, top, bottom = WORDS[name]
    for x in range(left - width, min(right + 3, 616 - width), 3):
        for y in range(top - height, bottom + 3, 3):
            seen = window.copy()
            seen[y : y + height, x : x + width][is_pointer] = pointer[is_pointer]
            for off in (0.99, 1, 1.01):
                assert read_screen(seen, Picture(0, 0, off)) is screen, (x, y, off)


@pytest.mark.parametrize(("by", "in_reach"), [(8, True), (9, False)])
@pytest.mark.parametrize("way", [1, -1])
def test_a_screens_words_are_up_to_8_pixels_from_their_place(
    monkeypatch, frame, way, by, in_reach
):
    # A pixel further they may still match well enough, but no longer fully.
    assert SCREEN_SLACK == 8
    matches = []

    def match(area: np.ndarray, image: np.ndarray) -> tuple[float, int, int]:
        matches.append(best_match(area, image)[0])
        return 0.0, 0, 0

    monkeypatch.setattr(pause, "best_match", match)
    read_screen(frame("camera_screen"), Picture(way * by, 0, 1))
    assert (max(matches) > 0.99) is in_reach


def test_no_other_frame_is_one_of_the_screens(frame, clip):
    known = [name for name, _ in SCREENS]
    for file in sorted(FRAMES.glob("*.png")):
        image = frame(file.stem)
        if image.shape[:2] == (480, 616) and file.stem not in known:
            assert read_screen(image, WHOLE) is None, file.stem
    for name in ("two_plays", "try", "two_minute_warning"):
        for number, image in list(clip(name).items())[::30]:
            assert read_screen(image, WHOLE) is None, number


@pytest.mark.parametrize(
    ("name", "least", "screen"),
    [
        ("camera_mode.png", 0.56, GameScreen.CAMERA),
        ("camera_what.png", 0.56, GameScreen.CAMERA),
        ("sideline_report.png", 0.52, GameScreen.SIDELINE_REPORT),
        ("statistics.png", 0.69, GameScreen.STATISTICS),
    ],
)
def test_how_well_each_screen_must_match(monkeypatch, frame, name, least, screen):
    # The other button of the camera screen matches fully meanwhile.
    others = {each for each, *_ in pause.SCREENS[screen]} - {name}

    def read(match: float) -> GameScreen | None:
        def best(_, image: np.ndarray) -> tuple[float, int, int]:
            if image is load_image(name):
                return match, 0, 0
            is_other = any(image is load_image(other) for other in others)
            return float(is_other), 0, 0

        monkeypatch.setattr(pause, "best_match", best)
        return read_screen(frame("gameplay"), WHOLE)

    assert read(least) is screen
    assert read(least - 0.01) is None
