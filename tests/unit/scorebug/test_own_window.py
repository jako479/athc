"""The game's own window, whose place the window itself tells."""

from types import SimpleNamespace

import pytest

from athc.scorebug import windows
from athc.scorebug.display import Cover
from athc.scorebug.picture import ABOVE, CLIENT_SCALE, UNDER
from athc.scorebug.sources import GAME
from athc.scorebug.video import own_window, watcher
from athc.scorebug.video.own_window import (
    SMALL_SCREEN,
    OwnWindowWatcher,
    find_place,
    is_game_itself,
)
from athc.scorebug.video.pause import GameScreen, Message, read_message, read_screen
from athc.scorebug.windows import Rect

HANDLE = 7
AS_IT_IS = "as it is"
WINDOW, CLIENT = Rect(2682, 216, 642, 507), Rect(2683, 242, 640, 480)
# A window at the corner of the screen, as the saved frames of the game's window are.
AT_CORNER, ITS_CLIENT = Rect(0, 0, 642, 507), Rect(1, 26, 640, 480)


@pytest.fixture
def pc(monkeypatch):
    """A PC with the game's window on it, whose state each test changes."""
    pc = SimpleNamespace(
        window=WINDOW,
        client=CLIENT,
        # The whole screen that the game is on, and where Windows was asked for it.
        screen=Rect(1920, 0, 1920, 1080),
        asked_at=[],
        # How often Windows was asked for the window's place and for its drawing area.
        asked_for_window=0,
        asked_for_client=0,
        # Where Windows' events have the window, if not where it is right now.
        events_say=AS_IT_IS,
    )

    def get_rect(_):
        pc.asked_for_window += 1
        return pc.window

    def get_client(_):
        pc.asked_for_client += 1
        return pc.client

    monkeypatch.setattr(windows, "get_rect", get_rect)
    monkeypatch.setattr(windows, "get_client", get_client)

    def get_screen(*point):
        pc.asked_at.append(point)
        return pc.screen

    monkeypatch.setattr(windows, "get_screen", get_screen)
    return pc


@pytest.fixture
def own(pc) -> OwnWindowWatcher:
    # The place of its window is known from Windows' events.
    def find_window(_):
        return pc.window if pc.events_say == AS_IT_IS else pc.events_say

    own = OwnWindowWatcher(HANDLE, find_window)
    own.video = GAME
    return own


@pytest.mark.parametrize(
    ("title", "program", "expected"),
    [
        (GAME, "HIKE.EXE", True),
        (GAME, "NotHike.exe", False),
        # A video is never the game itself, whatever its program says.
        ("Game - YouTube", "Hike.exe", False),
    ],
)
def test_knows_the_game_by_its_title_and_its_program(
    monkeypatch, title, program, expected
):
    monkeypatch.setattr(windows, "get_title", {HANDLE: title}.__getitem__)
    monkeypatch.setattr(windows, "get_program", {HANDLE: program}.__getitem__)
    assert is_game_itself(HANDLE) is expected


def test_the_place_in_the_window():
    place = find_place(WINDOW, CLIENT)
    assert place.left == pytest.approx(-1.968, abs=0.01)
    assert place.top == pytest.approx(4.306, abs=0.01)
    assert place.scale == pytest.approx(1.0487, abs=0.0001)
    place = find_place(Rect(100, 50, 1284, 1014), Rect(102, 102, 1280, 960))
    assert place.left == pytest.approx(2 - 2 * 2.968, abs=0.01)
    assert place.top == pytest.approx(52 - 2 * 21.694, abs=0.01)
    assert place.scale == pytest.approx(2.0973, abs=0.0001)


@pytest.mark.parametrize(
    ("height", "scale"),
    [
        (480, CLIENT_SCALE),
        (479, CLIENT_SCALE),
        (457, CLIENT_SCALE),
        (481, CLIENT_SCALE * 481 / 480),
        (960, CLIENT_SCALE * 2),
    ],
)
def test_the_picture_is_never_smaller_than_its_real_size(height, scale):
    # A drawing area that is lower is a cut one, not a small one.
    picture = find_place(Rect(0, 0, 646, 509), Rect(3, 26, 640, height))
    assert picture.scale == pytest.approx(scale)


@pytest.mark.parametrize("larger", [1, 2])
def test_the_games_own_pixels_are_those_of_the_drawing_area(larger):
    client = Rect(102, 80, 640 * larger, 480 * larger)
    pixels = find_place(Rect(100, 50, 700 * larger, 600 * larger), client)
    pixels = pixels.in_game_pixels()
    assert (pixels.left, pixels.top) == pytest.approx((2, 30))
    assert pixels.scale == pytest.approx(larger)
    assert pixels.end == pytest.approx(480)


WHOLE_SCREEN = Rect(0, 0, 1920, 1080)


@pytest.mark.parametrize(
    ("client", "screen", "expected"),
    [
        # Full screen: the drawing area fills its screen, to the pixel.
        (WHOLE_SCREEN, WHOLE_SCREEN, False),
        (Rect(0, 0, 1919, 1080), WHOLE_SCREEN, True),
        (Rect(0, 0, 1920, 1079), WHOLE_SCREEN, True),
        (Rect(1, 0, 1920, 1080), WHOLE_SCREEN, True),
        (Rect(0, 1, 1920, 1080), WHOLE_SCREEN, True),
        # The small screen, also with a game that its taskbar cuts off.
        (Rect(0, 0, 640, 480), Rect(0, 0, 640, 480), False),
        (Rect(0, 0, 640, 457), Rect(0, 0, 640, 480), False),
        (Rect(0, 0, 640, 480), Rect(0, 0, 641, 480), True),
        (Rect(0, 0, 640, 480), Rect(0, 0, 640, 481), True),
        (Rect(10, 10, 320, 240), Rect(0, 0, 639, 480), True),
        (Rect(10, 10, 320, 240), Rect(0, 0, 640, 479), True),
        # In a window on a large screen.
        (Rect(600, 300, 640, 480), WHOLE_SCREEN, True),
    ],
)
def test_goes_beside_the_picture_unless_in_full_screen_or_on_the_small_screen(
    pc, own, client, screen, expected
):
    assert SMALL_SCREEN == (640, 480)
    pc.client, pc.screen = client, screen
    own.look_at_window(0)
    assert own.beside_allowed is expected


def test_it_is_asked_again_for_the_screen_of_the_drawing_area(pc, own):
    pc.client = pc.screen = WHOLE_SCREEN
    own.look_at_window(0)
    assert not own.beside_allowed
    assert pc.asked_at == [(960, 540)]
    # Back from full screen, which no event tells of: within a second.
    pc.client = Rect(600, 300, 640, 480)
    own.look_at_window(1)
    assert own.beside_allowed
    assert pc.asked_at == [(960, 540), (920, 540)]


def test_asks_about_the_window_only_when_it_moved_and_once_a_second(pc, own):
    assert own_window.WINDOW_EVERY == 1.0
    for now in (0, 0.015, 0.5, 0.999):
        own.look_at_window(now)
    assert (pc.asked_for_window, pc.asked_for_client) == (1, 1)
    own.look_at_window(1)
    assert (pc.asked_for_window, pc.asked_for_client) == (2, 2)
    # At once when its window is somewhere else, or has another size.
    pc.window = Rect(2700, 216, 642, 507)
    own.look_at_window(1.015)
    assert (pc.asked_for_window, pc.asked_for_client) == (3, 3)
    assert own.picture == find_place(pc.window, CLIENT)
    own.look_at_window(1.03)
    assert (pc.asked_for_window, pc.asked_for_client) == (3, 3)
    # And a second after that, not after the last regular look.
    own.look_at_window(2)
    assert (pc.asked_for_window, pc.asked_for_client) == (3, 3)
    own.look_at_window(2.015)
    assert (pc.asked_for_window, pc.asked_for_client) == (4, 4)


def test_the_window_and_its_drawing_area_are_of_the_same_moment(pc, own):
    own.look_at_window(0)
    before = own.picture
    # The window is dragged, and Windows' events are a step behind where it is by now.
    pc.events_say = Rect(2700, 216, 642, 507)
    pc.window, pc.client = Rect(2740, 240, 642, 507), Rect(2741, 266, 640, 480)
    own.look_at_window(0.015)
    # The picture is still at the same place in its window, not off by that step.
    assert own.picture == before == find_place(pc.window, pc.client)
    # The next event is only the trigger again.
    pc.events_say = AS_IT_IS
    own.look_at_window(0.03)
    assert own.picture == before


@pytest.mark.parametrize("missing", ["client", "screen"])
def test_without_a_drawing_area_or_a_screen_it_may_go_beside_the_picture(
    pc, own, missing
):
    pc.client = pc.screen = WHOLE_SCREEN
    own.look_at_window(0)
    assert not own.beside_allowed
    setattr(pc, missing, None)
    own.look_at_window(1)
    assert own.beside_allowed


def test_a_score_beside_the_picture_touches_the_games_drawing_area():
    # Three times as large, as what it is off by grows with the size. The window's own
    # frame is one pixel, whatever the size.
    client = Rect(101, 226, 640 * 3, 480 * 3)
    window = Rect(100, 200, client.width + 2, client.height + 27)
    place = find_place(window, client)
    ends = window.top + place.find_edge(UNDER)
    assert ends == pytest.approx(client.top + client.height, abs=0.01)
    # Above it, no more than a pixel is covered.
    assert 0 <= round(window.top + place.find_edge(ABOVE)) - client.top <= 1


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("camera_screen_window", GameScreen.CAMERA),
        ("game_settings_window", GameScreen.SIDELINE_REPORT),
        ("detail_settings_window", GameScreen.SIDELINE_REPORT),
        ("statistics_window", GameScreen.STATISTICS),
        ("game_paused_window", Message.PAUSED),
        ("statistics_question_window", Message.STATISTICS),
    ],
)
def test_the_screens_are_at_that_place(frame, name, expected):
    place = find_place(AT_CORNER, ITS_CLIENT)
    read = read_screen if isinstance(expected, GameScreen) else read_message
    assert read(frame(name), place) is expected


def test_knows_where_the_game_is_in_its_window(pc, own):
    assert own.picture is None
    own.look_at_window(0)
    assert own.picture == find_place(WINDOW, CLIENT)
    # The place of the picture is worked out, so it is never out of sight.
    assert own.lost is False
    # Its window can be made bigger.
    pc.window, larger = Rect(2682, 216, 1282, 987), Rect(2683, 242, 1280, 960)
    pc.client = larger
    own.look_at_window(0.015)
    assert own.picture == find_place(pc.window, larger)
    # Minimized.
    pc.window = None
    own.look_at_window(0.03)
    assert own.picture is None
    pc.window, pc.client = WINDOW, None
    own.look_at_window(0.045)
    assert own.picture is None


def never_search(*_):
    raise AssertionError("searched a frame for the picture")


def test_reads_its_frames_at_the_place_that_the_window_tells(
    pc, own, frame, monkeypatch
):
    monkeypatch.setattr(watcher, "find_picture", never_search)
    pc.window, pc.client = AT_CORNER, ITS_CLIENT
    own.look_at_window(0)
    assert own.cover is Cover.NOTHING
    own.take(frame("camera_screen_window"))
    assert own.cover is Cover.SCREEN
    assert own.picture == find_place(AT_CORNER, ITS_CLIENT)


def test_a_frame_of_another_size_asks_about_the_window_at_once(pc, own, frame):
    pc.window, pc.client = AT_CORNER, ITS_CLIENT
    own.look_at_window(0)
    own.take(frame("camera_screen_window"))
    asked = pc.asked_for_window
    # The next frames have the same size, so the window is as it was.
    own.take(frame("camera_screen_window"))
    assert pc.asked_for_window == asked
    # The window is twice as large by now, and no look has told of it yet.
    pc.window, pc.client = Rect(0, 0, 1282, 987), Rect(1, 26, 1280, 960)
    larger = frame("camera_screen_window").repeat(2, axis=0).repeat(2, axis=1)
    own.take(larger)
    assert pc.asked_for_window == asked + 1
    assert own.picture == find_place(pc.window, pc.client)


def test_at_another_place_the_games_screens_are_read_anew(pc, own, frame):
    pc.window, pc.client = AT_CORNER, ITS_CLIENT
    own.look_at_window(0)
    own.take(frame("camera_screen_window"))
    assert own.cover is Cover.SCREEN
    # At the old place nothing can be read any more.
    pc.window, pc.client = Rect(0, 0, 1282, 987), Rect(1, 26, 1280, 960)
    own.look_at_window(0.015)
    assert own.cover is Cover.NOTHING


def test_never_looks_for_the_picture_in_a_frame(own, monkeypatch):
    monkeypatch.setattr(watcher, "find_picture", never_search)
    own.closed.set()
    own._search_once()
    # No frame was asked for either.
    assert not own._frame_wanted.is_set()
