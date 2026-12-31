"""Finding the game in a video whose place Chrome tells."""

from collections.abc import Callable

import numpy as np
import pytest

from athc.scorebug.picture import GAME_HEIGHT, GAME_WIDTH, Image, Picture
from athc.scorebug.video.game_in_video import GameInVideo, find_game, set_right
from athc.scorebug.windows import Rect

# Where the video is in the window, and the game's scale, left and top in it.
NORMAL = Rect(25, 143, 1280, 720), (1.5, 203, 143)
FULL_SCREEN = Rect(0, 0, 1920, 1080), (2.25, 267, 0)
AS_RECORDED = Rect(0, 100, 854, 480), (1.0, 119, 100)
SMALL = Rect(0, 100, 640, 360), (0.75, 89, 100)
AS_WIDE_AS_THE_GAME = Rect(267, 0, 1386, 1080), (2.25, 267, 0)
# The league's videos as they are, each a whole picture of the video. In the wide ones the
# title bar of the game's window is cut off, so the game starts above them.
WIDE = Rect(0, 0, 1280, 720), (1.573, 155.5, -32.5)
FULL_HD = Rect(0, 0, 1920, 1080), (2.359, 233.3, -48.7)
AT_THE_EDGE = Rect(0, 0, 852, 480), (1.047, -3.1, -21.3)
WHOLE_WINDOW = Rect(0, 0, 616, 480), (1.0, 0, 0)
WINDOW_XP = Rect(0, 0, 604, 480), (0.978, 0.8, 8.2)
KINDS = [WIDE, AT_THE_EDGE, WHOLE_WINDOW, WINDOW_XP]
# Scoreboards that the game did not draw, or not all of it.
HALF_DRAWN = ["half_drawn_15_6", "half_drawn_7_3", "garbled_scoreboard"]
# The pieces of a scoreboard with one word each: left, top, width and height.
QUARTER, TOTAL = (112, 238, 42, 20), (272, 238, 48, 20)

InWindow = Callable[..., Image]
Frame = Callable[[str], Image]


def is_at(
    found: Picture | None, scale: float, left: float, top: float, within: float = 1
) -> bool:
    """Tell whether all four corners of the game are within one pixel, or this many."""
    if found is None:
        return False
    corners = [(x, y) for x in (0, GAME_WIDTH) for y in (0, GAME_HEIGHT)]
    return all(
        abs(found.left + x * found.scale - left - x * scale) <= within
        and abs(found.top + y * found.scale - top - y * scale) <= within
        for x, y in corners
    )


@pytest.fixture
def with_pieces(frame: Frame) -> Callable[..., Image]:
    """Show pieces of a scoreboard, each moved to the right, on a black window."""

    def show(*pieces: tuple[tuple[int, int, int, int], int]) -> Image:
        window = np.zeros((1080, 1920, 4), np.uint8)
        board = frame("final_28_14")
        _, (_, left, top) = AS_RECORDED
        for (x, y, width, height), moved in pieces:
            x0, y0 = int(left) + x + moved, int(top) + y
            piece = board[y : y + height, x : x + width]
            window[y0 : y0 + height, x0 : x0 + width, :3] = piece
        return window

    return show


@pytest.mark.parametrize(
    ("width", "height", "is_same"),
    [(2020, 1000, True), (2021, 1000, False), (1980, 1000, True), (1979, 1000, False)],
)
def test_how_much_the_shape_may_differ(width, height, is_same):
    game = GameInVideo(left=0.1, top=0.0, scale=0.001, shape=2.0)
    assert (game.picture_in(Rect(0, 0, width, height)) is not None) is is_same


def test_a_video_without_a_size_has_no_game():
    game = GameInVideo(left=0.1, top=0.0, scale=0.001, shape=2.0)
    assert game.picture_in(Rect(0, 0, 0, 0)) is None


def test_the_game_goes_along_with_its_video():
    game = GameInVideo.of(Picture(203, 143, 1.5), Rect(25, 143, 1280, 720))
    full = game.picture_in(Rect(0, 0, 1920, 1080))
    assert full is not None
    assert (full.left, full.top, full.scale) == pytest.approx((267, 0, 2.25))
    scrolled = game.picture_in(Rect(25, -7, 1280, 720))
    assert scrolled is not None
    assert (scrolled.left, scrolled.top) == pytest.approx((203, -7))


@pytest.mark.parametrize(
    ("video", "place"), [NORMAL, SMALL, AS_WIDE_AS_THE_GAME, FULL_HD, *KINDS]
)
def test_finds_the_game_by_its_scoreboard(in_window: InWindow, video, place):
    assert is_at(find_game(in_window("final_28_14", *place), video), *place)


@pytest.mark.parametrize(("video", "place"), [NORMAL, FULL_SCREEN, *KINDS])
def test_finds_the_game_by_the_stadium(in_window: InWindow, video, place):
    assert is_at(find_game(in_window("stadium", *place), video), *place)


@pytest.mark.parametrize(
    ("name", "field"),
    [
        ("video_wide", Rect(160, 0, 960, 720)),
        ("video_off_center", Rect(82, 0, 640, 480)),
        ("video_window_xp", Rect(3, 28, 600, 448)),
        ("video_window_7", Rect(5, 27, 602, 452)),
    ],
)
def test_finds_the_game_in_real_videos(frame: Frame, name, field):
    """The game's own picture, without its title bar, starts at this place."""
    image = frame(name)
    height, width = image.shape[:2]
    found = find_game(image, Rect(0, 0, width, height))
    assert found is not None
    left, top = found.left + 3 * found.scale, found.top + 21 * found.scale
    assert abs(left - field.left) <= 2
    assert abs(top - field.top) <= 2
    # An XP window is a bit unevenly shrunk, which its size takes from the two words.
    assert abs(found.scale * 610 - field.width) <= 4


@pytest.mark.parametrize(("video", "place"), [NORMAL, WIDE, WINDOW_XP])
@pytest.mark.parametrize("name", HALF_DRAWN)
def test_a_half_drawn_scoreboard_is_never_a_wrong_place(
    in_window: InWindow, video, place, name
):
    found = find_game(in_window(name, *place), video)
    # This recording's own words are up to half a game pixel off.
    assert found is None or is_at(found, *place, within=1.2 * place[0])


@pytest.mark.parametrize("name", HALF_DRAWN)
def test_a_half_drawn_scoreboard_moves_nothing(in_window: InWindow, name):
    place = NORMAL[1]
    found = set_right(in_window(name, *place), Picture(place[1], place[2], place[0]))
    assert found is None or is_at(found, *place, within=1.2 * place[0])


def test_a_black_picture_is_no_game(in_window: InWindow):
    """So is a scoreboard that the game did not draw at all."""
    video, place = NORMAL
    for window in in_window("blank", *place), np.zeros((1080, 1920, 4), np.uint8):
        assert find_game(window, video) is None
        assert set_right(window, Picture(place[1], place[2], place[0])) is None


def test_only_the_video_is_searched(in_window: InWindow):
    window = in_window("final_28_14", 1.5, 203, 143)
    assert find_game(window, Rect(1200, 143, 600, 338)) is None


def test_a_part_of_the_video_is_out_of_the_window(in_window: InWindow):
    window = in_window("final_28_14", 1.5, 203, -60)
    assert is_at(find_game(window, Rect(25, -60, 1280, 720)), 1.5, 203, -60)


@pytest.mark.parametrize(
    "video", [Rect(25, 1080, 1280, 720), Rect(1920, 0, 1280, 720), Rect(25, 143, 0, 0)]
)
def test_a_video_out_of_the_window_has_no_game(in_window: InWindow, video):
    assert find_game(in_window("final_28_14", 1.5, 203, 143), video) is None


@pytest.mark.parametrize(
    "video",
    [
        Rect(25, 1079, 1600, 900),
        Rect(25, -899, 1600, 900),
        Rect(1919, 0, 1600, 900),
        Rect(-1599, 0, 1600, 900),
        Rect(25, 1060, 1600, 900),
    ],
)
def test_a_sliver_of_a_video_has_no_game(in_window: InWindow, video):
    """The rest of it is scrolled out of the window."""
    assert find_game(in_window("final_28_14", 1.5, 203, 143), video) is None


@pytest.mark.parametrize("name", ["gameplay", "menu", "snow_kick_1", "referee_snow"])
def test_no_scoreboard_is_no_game(in_window: InWindow, name):
    video, place = NORMAL
    assert find_game(in_window(name, *place), video) is None


@pytest.mark.parametrize("piece", [QUARTER, TOTAL])
def test_one_word_alone_is_no_game(with_pieces: Callable[..., Image], piece):
    video, _ = AS_RECORDED
    assert find_game(with_pieces((piece, 0)), video) is None


# The words are 160 pixels apart, so 3 more are less than 2%, and 4 are more.
@pytest.mark.parametrize(
    ("moved", "is_game"), [(0, True), (3, True), (4, False), (-3, True), (-4, False)]
)
def test_the_words_agree_on_the_size(with_pieces: Callable[..., Image], moved, is_game):
    video, _ = AS_RECORDED
    found = find_game(with_pieces((QUARTER, 0), (TOTAL, moved)), video)
    assert (found is not None) is is_game


@pytest.mark.parametrize(
    ("share", "is_game"), [(0.495, False), (0.505, True), (1.095, True), (1.105, False)]
)
def test_how_high_the_game_may_be_in_the_video(in_window: InWindow, share, is_game):
    height = round(GAME_HEIGHT / share)
    video = Rect(0, 60, round(height * 16 / 9), height)
    place = 1.0, 100, 60
    found = find_game(in_window("final_28_14", *place), video)
    assert is_at(found, *place) if is_game else found is None


def test_a_scoreboard_sets_the_place_right(in_window: InWindow):
    window = in_window("final_28_14", 1.5, 203, 143)
    assert is_at(set_right(window, Picture(205, 141, 1.503)), 1.5, 203, 143)


@pytest.mark.parametrize(("off", "is_found"), [(4, True), (5, False)])
def test_how_far_a_place_is_set_right(in_window: InWindow, off, is_found):
    window = in_window("final_28_14", 1.0, 119, 100)
    for left, top in (119 + off, 100), (119 - off, 100), (119, 100 + off):
        found = set_right(window, Picture(left, top, 1.0))
        assert is_at(found, 1.0, 119, 100) if is_found else found is None


def test_nothing_to_set_right_during_a_play(in_window: InWindow):
    window = in_window("gameplay", 1.5, 203, 143)
    assert set_right(window, Picture(203, 143, 1.5)) is None
