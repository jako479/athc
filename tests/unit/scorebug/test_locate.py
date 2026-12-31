"""Finding the game picture in a browser window."""

import cv2
import numpy as np
import pytest

from athc.scorebug import picture
from athc.scorebug.picture import (
    MIN_CONTRAST,
    Picture,
    best_match,
    load_image,
    match_part,
)
from athc.scorebug.video.locate import find_picture, still_there


@pytest.mark.parametrize(
    ("name", "scale", "left", "top"),
    [
        ("one_frame_7_0", 2.25, 267, 0),  # full screen
        ("final_18_21", 1.5, 203, 143),
        ("score_18_14", 0.9, 50, 130),
    ],
)
def test_finds_the_picture(in_window, name, scale, left, top):
    window = in_window(name, scale, left, top)
    picture = find_picture(window)
    assert picture is not None
    assert picture.scale == pytest.approx(scale, rel=0.01)
    assert picture.left == pytest.approx(left, abs=2)
    assert picture.top == pytest.approx(top, abs=2)
    assert still_there(window, picture)


def test_does_not_need_the_top_of_the_game_window(in_window):
    window = in_window("final_28_14", 1.5, 203, 143)
    window[143 : 143 + 34] = 0
    picture = find_picture(window)
    assert picture is not None
    assert picture.scale == pytest.approx(1.5, rel=0.01)


def test_notices_the_picture_is_gone(in_window):
    picture = find_picture(in_window("final_28_14", 1.5, 203, 143))
    assert picture is not None
    assert not still_there(in_window("final_28_14", 1.5, 203, 400), picture)


@pytest.mark.parametrize(
    ("name", "scale", "left", "top"),
    [
        ("stadium", 2.25, 267, 0),  # full screen
        ("stadium_3com", 1.5, 203, 143),
        ("stadium_halftime", 0.9, 50, 130),
    ],
)
def test_finds_the_picture_on_the_stadium_screen(in_window, name, scale, left, top):
    window = in_window(name, scale, left, top)
    picture = find_picture(window)
    assert picture is not None
    assert picture.scale == pytest.approx(scale, rel=0.01)
    assert picture.left == pytest.approx(left, abs=2)
    assert picture.top == pytest.approx(top, abs=2)


def test_finds_the_stadium_screen_in_a_bad_stream(in_bad_stream):
    picture = find_picture(in_bad_stream("stadium"))
    assert picture is not None
    assert picture.scale == pytest.approx(1.3, rel=0.01)
    assert picture.left == pytest.approx(0, abs=2)
    assert picture.top == pytest.approx(0, abs=2)


@pytest.mark.parametrize("name", ["toss_coin", "blank", "toss_box_opening"])
def test_finds_nothing_on_the_coin_toss(in_window, name):
    assert find_picture(in_window(name, 1.5, 203, 143)) is None


def test_finds_nothing_without_a_scoreboard(in_window):
    assert find_picture(in_window("gameplay", 1.5, 203, 143)) is None


# The search takes the same steps at every height, so one picture is enough for each.
@pytest.mark.parametrize(
    ("name", "height"),
    [
        ("one_frame_7_0", 720),
        ("final_28_14", 1080),
        ("one_frame_7_0", 1440),
        ("final_28_14", 2160),
    ],
)
def test_finds_a_recording_without_a_title_bar_in_full_screen(frame, name, height):
    # Only the inside of the game's window: 640 x 480 of its 646 x 504 pixels.
    left, top = 3, 20
    inside = frame(name)[top : top + 458, left:-left]
    screen = np.zeros((height, height * 16 // 9, 3), np.uint8)
    width = height * 4 // 3
    start = (screen.shape[1] - width) // 2
    screen[:, start : start + width] = cv2.resize(inside, (width, height))
    found = find_picture(screen)
    assert found is not None
    expected = height / 458
    assert found.scale == pytest.approx(expected, rel=0.01)
    # Within one of the game's own pixels.
    assert found.left == pytest.approx(start - left * expected, abs=expected)
    assert found.top == pytest.approx(-top * expected, abs=expected)


def test_nothing_is_found_in_a_place_that_is_too_small():
    image = np.zeros((10, 10), np.uint8)
    assert best_match(image[:9], image) == (0, 0, 0)
    assert best_match(image[:, :9], image) == (0, 0, 0)


def test_only_a_part_of_an_image_can_be_compared():
    numbers = np.random.default_rng(0)
    image = numbers.integers(0, 256, (20, 30), np.uint8)
    part = np.zeros(image.shape, bool)
    part[:, :10] = True
    # The part is in the area, 5 across and 3 down; the rest of the image is not.
    seen = numbers.integers(0, 256, image.shape, np.uint8)
    seen[part] = image[part]
    area = np.full((28, 38), 100, np.uint8)
    area[3:23, 5:35] = seen
    matches = match_part(area, image, part)
    assert matches.shape == (9, 9)
    assert matches[3, 5] == pytest.approx(1)
    assert np.delete(matches.ravel(), 3 * 9 + 5).max() < 0.5
    assert best_match(area, image)[0] < 0.5


@pytest.mark.parametrize(
    ("contrast", "found"), [(MIN_CONTRAST, True), (MIN_CONTRAST - 1, False)]
)
def test_a_part_needs_some_contrast(contrast, found):
    # A black screen that is a little lighter at the bottom is no dark box on a field.
    image = np.zeros((20, 30), np.uint8)
    image[10:] = 200
    part = np.ones(image.shape, bool)
    area = np.zeros((28, 38), np.uint8)
    area[14:] = contrast
    assert match_part(area, image, part).max() == pytest.approx(1 if found else 0)


def test_a_part_is_not_found_in_a_place_that_is_too_small():
    image = np.zeros((10, 10), np.uint8)
    part = np.ones(image.shape, bool)
    assert match_part(image[:9], image, part).max() == 0
    assert match_part(image[:, :9], image, part).max() == 0


def test_what_lies_outside_the_window_is_black():
    window = np.full((100, 100, 3), 255, np.uint8)
    part = Picture(200, 200, 1).cut(window, 5, 5, 20, 10)
    assert part.shape == (10, 20)
    assert not part.any()


def test_a_broken_picture_is_an_error(monkeypatch):
    monkeypatch.setattr(picture.cv2, "imdecode", lambda *_: None)
    with pytest.raises(ValueError, match=r"unreadable image: halftime\.png"):
        # Not the one it may have kept.
        load_image.__wrapped__("halftime.png")
