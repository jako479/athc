"""From captured frames to the display, with no window involved."""

import sys
from threading import Thread
from types import SimpleNamespace

import numpy as np
import pytest

from athc.log import log_path
from athc.scorebug.display import Cover, Record
from athc.scorebug.picture import Picture
from athc.scorebug.sources import DISCORD, GAME
from athc.scorebug.video import watcher as watching
from athc.scorebug.video.locate import find_picture
from athc.scorebug.video.reader import GameReader
from athc.scorebug.video.scoreboard import Score
from athc.scorebug.video.situation import read_field_clock, read_play_clock
from athc.scorebug.video.watcher import CHECK_EVERY, LOST_AFTER, SEARCH_EVERY, Watcher
from tests.unit.scorebug.conftest import CLIP_FRAME, count_alone

FRAME = np.zeros((4, 4, 4), np.uint8)
PLACE = (1.5, 203, 143)


def located(watcher: Watcher, window) -> None:
    watcher.take(window)
    watcher.locate(window)


def test_follows_a_game(in_window):
    watcher = Watcher()
    place = (1.5, 203, 143)
    located(watcher, in_window("final_28_14", *place))
    # Finding the game is not reading it yet.
    assert watcher.display is None

    # One frame is enough, and what follows does not take it away.
    assert watcher.take(in_window("one_frame_7_0", *place))
    assert str(watcher.display) == "Denver 7, Minnesota 0"
    for name in ("gameplay", "half_drawn_7_3", "results", "menu"):
        assert not watcher.take(in_window(name, *place))
    assert str(watcher.display) == "Denver 7, Minnesota 0"
    assert watcher.take(in_window("one_frame_14_3", *place))
    assert str(watcher.display) == "Denver 14, Minnesota 3"


def test_the_main_menu_forgets_the_game(in_window):
    watcher = Watcher()
    located(watcher, in_window("final_28_14", *PLACE))
    watcher.take(in_window("one_frame_7_0", *PLACE))
    watcher.take(in_window("gameplay", *PLACE))
    assert str(watcher.display) == "Denver 7, Minnesota 0"
    picture, menu = watcher.picture, in_window("main_menu", *PLACE)
    for _ in range(2):
        assert not watcher.take(menu)
        assert watcher.display is None
    # Its place is kept, so the next game needs no new search.
    watcher.locate(menu)
    assert watcher.picture == picture
    assert watcher._missing_since is None
    # A game that is resumed shows its score at once.
    assert watcher.take(in_window("one_frame_14_3", *PLACE))
    assert str(watcher.display) == "Denver 14, Minnesota 3"


def test_a_new_game_after_the_main_menu_starts_clean(in_window):
    watcher = Watcher()
    located(watcher, in_window("final_28_14", *PLACE))
    watcher.take(in_window("final_28_14", *PLACE))
    names = "main_menu", "stadium", "toss_heads_tails", "toss_menu", "toss_box_opening"
    for name in names:
        watcher.take(in_window(name, *PLACE))
    display = watcher.display
    assert display is not None
    assert str(display) == "Washington 0, Philadelphia 0"
    assert (display.quarter, display.seconds_left) == (1, 900)


def test_the_main_menu_ends_a_break(in_window):
    watcher = Watcher()
    located(watcher, in_window("final_28_14", *PLACE))
    watcher.take(in_window("results", *PLACE))
    assert watcher.on_break
    watcher.take(in_window("main_menu", *PLACE))
    assert not watcher.on_break


def test_new_video_starts_without_a_score(in_window):
    watcher = Watcher()
    window = in_window("final_28_14", 1.5, 203, 143)
    located(watcher, window)
    watcher.take(window)
    assert watcher.display is not None
    watcher.new_game()
    assert watcher.display is None


def test_resized_window_is_searched_again_and_keeps_the_score(in_window):
    watcher = Watcher()
    window = in_window("final_28_14", 1.5, 203, 143)
    located(watcher, window)
    watcher.take(window)
    smaller = in_window("final_28_14", 1.2, 100, 90)[:900, :1500]
    watcher.take(smaller)
    assert watcher.picture is None
    assert str(watcher.display) == "Denver 28, Minnesota 14"
    watcher.locate(smaller)
    assert watcher.picture is not None
    assert watcher.picture.scale == pytest.approx(1.2, rel=0.01)


def test_moved_picture_is_found_again_but_a_hidden_one_is_kept(in_window):
    watcher = Watcher()
    located(watcher, in_window("final_28_14", 1.5, 203, 143))
    moved = in_window("final_28_14", 1.5, 203, 60)
    watcher.locate(moved)
    assert watcher.picture is not None
    assert watcher.picture.top == pytest.approx(60, abs=2)
    kept = watcher.picture
    watcher.locate(moved * 0)
    assert watcher.picture == kept


def test_a_scoreboard_in_another_place_gets_a_new_search(in_window):
    watcher = Watcher()
    located(watcher, in_window("final_28_14", 1.5, 203, 143))
    watcher._candidate = None  # the first search is done
    watcher.take(in_window("gameplay", 1.5, 203, 143))
    # On a plain page, nothing but the scoreboard shows that the picture moved.
    watcher.take(in_window("gameplay", 1.5, 203, 60))
    assert watcher._candidate is None
    moved = in_window("final_28_14", 1.5, 203, 60)
    watcher.take(moved)
    assert watcher._candidate is not None
    watcher.find_and_read(watcher._candidate)
    assert watcher.picture is not None
    assert watcher.picture.top == pytest.approx(60, abs=2)
    watcher.take(moved)
    assert str(watcher.display) == "Denver 28, Minnesota 14"


def test_a_scoreboard_known_by_its_colors_only_is_still_searched_for(in_window):
    watcher = Watcher()
    located(watcher, in_window("final_28_14", 1.5, 203, 143))
    watcher._candidate = None  # the first search is done
    # Too far from where it was to be read, and near enough for the colors.
    moved = in_window("final_28_14", 1.5, 203, 155)
    watcher.take(moved)
    assert watcher.game.play_calling
    assert not watcher.game.scoreboard_rendered
    assert watcher.display is None
    assert watcher._candidate is not None
    watcher.find_and_read(watcher._candidate)
    assert watcher.picture is not None
    assert watcher.picture.top == pytest.approx(155, abs=2)
    watcher._candidate = None
    watcher.take(moved)
    assert watcher.game.scoreboard_rendered
    assert str(watcher.display) == "Denver 28, Minnesota 14"
    assert watcher._candidate is None


def test_paused_watcher_reads_nothing(in_window):
    watcher = Watcher()
    window = in_window("final_28_14", 1.5, 203, 143)
    located(watcher, window)
    watcher.paused = True
    assert not watcher.take(window)
    assert watcher.display is None


def test_still_score_screen_confirms_an_unlikely_score(in_window, monkeypatch):
    now = [100.0]
    monkeypatch.setattr("athc.scorebug.video.reader.time.monotonic", lambda: now[0])
    watcher = Watcher()
    place = (1.5, 203, 143)
    located(watcher, in_window("final_28_14", *place))
    watcher.take(in_window("final_28_14", *place))
    skipped_back = in_window("one_frame_7_0", *place)
    # The browser painting the same video frame again proves nothing...
    watcher.take(skipped_back)
    now[0] += 0.03
    watcher.take(skipped_back)
    assert str(watcher.display) == "Denver 28, Minnesota 14"
    # ...but a screen that stays does.
    now[0] += 0.3
    assert watcher.take(skipped_back)
    assert str(watcher.display) == "Denver 7, Minnesota 0"


def test_a_paused_score_screen_confirms_an_unlikely_score_too(in_window, monkeypatch):
    # As when a paused video is moved to an earlier part.
    now = [100.0]
    monkeypatch.setattr("athc.scorebug.video.reader.time.monotonic", lambda: now[0])
    watcher = Watcher()
    place = (1.5, 203, 143)
    located(watcher, in_window("final_28_14", *place))
    watcher.take(in_window("final_28_14", *place))
    watcher.set_in_front(False)
    skipped_back = in_window("one_frame_7_0", *place)
    watcher.take(skipped_back)
    now[0] += 0.3
    watcher.take(skipped_back)
    assert watcher.game.game_time.is_held
    assert str(watcher.display) == "Denver 7, Minnesota 0"


@pytest.mark.parametrize(
    ("seconds", "lost"), [(LOST_AFTER, False), (LOST_AFTER + 1, True)]
)
def test_picture_is_lost_only_after_a_while(in_window, monkeypatch, seconds, lost):
    now = [100.0]
    monkeypatch.setattr("athc.scorebug.video.watcher.time.monotonic", lambda: now[0])
    watcher = Watcher()
    window = in_window("final_28_14", 1.5, 203, 143)
    located(watcher, window)
    watcher.locate(window * 0)
    now[0] += seconds
    assert watcher.lost is lost
    watcher.locate(window)
    assert not watcher.lost


def test_a_long_play_does_not_lose_the_picture(in_window, monkeypatch):
    now = [100.0]
    monkeypatch.setattr("athc.scorebug.video.watcher.time.monotonic", lambda: now[0])
    watcher = Watcher()
    located(watcher, in_window("final_28_14", *PLACE))
    window = in_window("snow_kick_1", *PLACE)
    watcher.locate(window)
    now[0] += LOST_AFTER + 1
    assert not watcher.lost


@pytest.mark.parametrize("field", ["snow_kick_1", "snow_kick_2", "referee_snow"])
def test_a_field_is_not_searched_for_the_picture(in_window, field):
    watcher = Watcher()
    located(watcher, in_window("final_28_14", *PLACE))
    watcher._candidate = None  # that was the score screen
    watcher.take(in_window(field, *PLACE))
    assert watcher._candidate is None


def test_resize_during_the_search_does_not_bring_the_old_place_back(
    in_window, monkeypatch
):
    watcher = Watcher()
    window = in_window("final_28_14", 1.5, 203, 143)
    watcher.take(window)

    def slow_search(frame):
        found = find_picture(frame)
        watcher.take(window[:900, :1500])
        return found

    monkeypatch.setattr("athc.scorebug.video.watcher.find_picture", slow_search)
    watcher.find_and_read(window)
    assert watcher.picture is None
    assert watcher.display is None


def test_new_video_during_the_search_gets_nothing_of_the_old_one(
    in_window, monkeypatch
):
    watcher = Watcher()
    window = in_window("final_28_14", 1.5, 203, 143)
    watcher.take(window)

    def slow_search(frame):
        watcher.new_game()
        return find_picture(frame)

    monkeypatch.setattr("athc.scorebug.video.watcher.find_picture", slow_search)
    watcher.find_and_read(window)
    assert watcher.display is None


@pytest.fixture
def capture(monkeypatch):
    """A stand-in for the capture of a window, whose frames the test sends."""
    capture = SimpleNamespace(events={}, control=SimpleNamespace(), threads=[])

    class Capture:
        def __init__(self, **options):
            capture.options = options

        def event(self, handler):
            capture.events[handler.__name__] = handler

        def start_free_threaded(self):
            if capture.control is None:
                raise OSError
            return capture.control

    class Thread:
        def __init__(self, target, daemon):
            assert daemon  # or the program would not end
            capture.threads.append(target)

        def start(self):
            pass

    names = SimpleNamespace(
        Frame=None, InternalCaptureControl=None, WindowsCapture=Capture
    )
    monkeypatch.setitem(sys.modules, "windows_capture", names)
    capture.watcher = Watcher()
    # Only now, as the watcher itself needs the real one's locks.
    monkeypatch.setattr(watching, "threading", SimpleNamespace(Thread=Thread))
    return capture


def test_takes_the_frames_of_its_window_until_it_closes(capture):
    watcher, stopped = capture.watcher, []
    watcher.start(7)
    assert capture.options["window_hwnd"] == 7
    assert capture.threads == [watcher._keep_located]
    frame = SimpleNamespace(frame_buffer=FRAME)
    control = SimpleNamespace(stop=lambda: stopped.append(True))
    capture.events["on_frame_arrived"](frame, control)
    assert (watcher.frames, stopped) == (1, [])
    capture.events["on_closed"]()
    assert watcher.closed.is_set()
    capture.events["on_frame_arrived"](frame, control)
    assert (watcher.frames, stopped) == (1, [True])


def test_a_bad_frame_does_not_stop_the_watching(capture, monkeypatch, said):
    def fail(_):
        raise ValueError("bad frame")

    monkeypatch.setattr(capture.watcher, "take", fail)
    capture.watcher.start(7)
    for _ in range(3):
        frame = SimpleNamespace(frame_buffer=FRAME)
        capture.events["on_frame_arrived"](frame, None)
    assert not capture.watcher.closed.is_set()
    # Once is enough, and only the log has all of it.
    assert said.of("WARNING") == [
        f"Unexpected ValueError: bad frame. See {log_path()} for details. "
        "Continuing with the next picture."
    ]
    assert said.traced == said.of("WARNING")


def test_a_window_that_cannot_be_captured_counts_as_closed(capture):
    capture.control = None
    with pytest.raises(OSError):
        capture.watcher.start(7)
    assert capture.watcher.closed.is_set()
    assert capture.threads == []


@pytest.mark.parametrize("is_finished", [False, True])
def test_stops_a_capture_only_once(capture, is_finished):
    stopped = []
    capture.control.is_finished = lambda: is_finished
    capture.control.stop = lambda: stopped.append(True)
    capture.watcher.start(7)
    capture.watcher.stop()
    assert capture.watcher.closed.is_set()
    assert stopped == ([] if is_finished else [True])


def test_a_capture_that_broke_off_counts_as_closed(monkeypatch):
    watcher = Watcher()
    control = SimpleNamespace(is_finished=lambda: True)
    monkeypatch.setattr(watcher, "_control", control)
    watcher._keep_located()
    assert watcher.closed.is_set()


@pytest.mark.parametrize(
    ("picture", "pause"), [(None, SEARCH_EVERY), (Picture(0, 0, 1), CHECK_EVERY)]
)
def test_looks_at_a_scoreboard_first_and_then_now_and_again(
    monkeypatch, picture, pause
):
    watcher, looked_at, waits = Watcher(), [], []
    scoreboard, newest = FRAME + 1, FRAME + 2
    watcher.picture, watcher._candidate, watcher._frame = picture, scoreboard, newest
    # The first time, the window sends no frame.
    comes = iter([False, True])
    ready = SimpleNamespace(clear=lambda: None, wait=lambda timeout: next(comes))
    monkeypatch.setattr(watcher, "_frame_ready", ready)
    monkeypatch.setattr(watcher, "find_and_read", looked_at.append)

    def sleep(seconds):
        waits.append(seconds)
        watcher.closed.set()

    monkeypatch.setattr(watching, "time", SimpleNamespace(sleep=sleep))
    watcher._keep_located()
    assert [frame[0, 0, 0] for frame in looked_at] == [1, 2]
    assert waits == [pause]


def test_an_error_does_not_stop_the_search(monkeypatch, said):
    def fail(_):
        raise ValueError("bad search")

    watcher = Watcher()
    monkeypatch.setattr(watcher, "find_and_read", fail)
    watcher.paused = True
    watcher._locate_safely(FRAME)
    assert said.lines == []
    watcher.paused = False
    watcher._locate_safely(FRAME)
    assert "ValueError: bad search" in "".join(said.of("WARNING"))


def test_the_search_says_which_window_it_is_for(monkeypatch, said):
    watcher = Watcher()
    watcher.tag = "3, process 77"
    watcher._candidate = FRAME

    def fail(_):
        watcher.closed.set()
        raise ValueError("bad search")

    monkeypatch.setattr(watcher, "find_and_read", fail)
    watcher._keep_located()
    assert "[3, process 77] Unexpected" in "".join(said.lines)


def test_a_frame_says_which_window_it_is_for(monkeypatch, said):
    def fail(_):
        raise ValueError("bad frame")

    watcher = Watcher()
    watcher.tag = "3, process 77"
    monkeypatch.setattr(watcher, "take", fail)
    watcher._on_frame(FRAME)
    assert "[3, process 77] Unexpected" in "".join(said.lines)


def test_tells_whether_an_injury_message_is_up(monkeypatch):
    watcher = Watcher()
    monkeypatch.setattr(watcher, "game", SimpleNamespace(injury_up=True))
    assert watcher.injury_up is True


@pytest.mark.parametrize(
    ("video", "measures"),
    [("Front Page Sports Football Pro '98", False), ("48W1 Broncos @ Vikings", True)],
)
def test_the_speed_is_only_measured_on_a_video(in_window, video, measures):
    # Beside the game's own window a clock second always takes the same.
    watcher = Watcher()
    watcher.video = video
    window = in_window("final_28_14", 1.5, 203, 143)
    located(watcher, window)
    watcher.take(window)
    assert watcher.game.clock.measures is measures
    # The same where the search reads the frame that it found the picture in.
    watcher = Watcher()
    watcher.video = video
    watcher.take(window)
    watcher.find_and_read(window)
    assert str(watcher.display) == "Denver 28, Minnesota 14"
    assert watcher.game.clock.measures is measures


# Of 48W12 Cardinals @ 49ers.
RECORDS = Record(9, 2), Record(6, 5)


def records_of(watcher: Watcher) -> tuple[Record | None, Record | None]:
    """Return both records of the game in the window."""
    return watcher.game.away_record, watcher.game.home_record


@pytest.mark.parametrize(
    ("video", "records"),
    [
        ("48W12 Cardinals@49ers", RECORDS),
        # The playoffs, where the game has no records.
        ("48W17 Cardinals@49ers", (None, None)),
        ("Cardinals@49ers", RECORDS),
    ],
)
def test_the_week_of_the_title_tells_what_the_records_can_be(in_window, video, records):
    stadium = in_window("stadium_3com", *PLACE)
    # In a frame as it comes.
    watcher = Watcher()
    watcher.video = video
    located(watcher, stadium)
    assert records_of(watcher) == (None, None)
    watcher.take(stadium)
    assert records_of(watcher) == records
    assert watcher.has_record is (records != (None, None))
    # In the one that the picture was found in.
    watcher = Watcher()
    watcher.video = video
    watcher.take(stadium)
    watcher.find_and_read(stadium)
    assert records_of(watcher) == records


def test_the_main_menu_forgets_the_records(in_window):
    watcher = Watcher()
    located(watcher, in_window("stadium_3com", *PLACE))
    watcher.take(in_window("stadium_3com", *PLACE))
    assert watcher.has_record
    watcher.take(in_window("main_menu", *PLACE))
    assert not watcher.has_record


def test_a_game_from_before_still_has_its_records(in_window):
    watcher = Watcher()
    located(watcher, in_window("stadium_3com", *PLACE))
    watcher.take(in_window("stadium_3com", *PLACE))
    before = watcher.game
    watcher.new_game()
    assert not watcher.has_record
    watcher.new_game(before)
    assert watcher.has_record
    watcher.take(in_window("one_frame_7_0", *PLACE))
    display = watcher.display
    assert display is not None
    assert (display.away_record, display.home_record) == ("9-2", "6-5")


def test_a_window_that_was_out_of_sight_starts_comparing_over(in_window, monkeypatch):
    # While another tab is in front nothing is read. What comes back is another
    # picture, and no player moved to make it so.
    watcher = Watcher()
    window = in_window("gameplay", 1.5, 203, 143)
    located(watcher, in_window("final_28_14", 1.5, 203, 143))
    # Until the picture was found, nothing was read either.
    watcher.take(window)
    looked_away = []
    monkeypatch.setattr(watcher.game, "look_away", lambda: looked_away.append(True))
    watcher.take(window)
    assert looked_away == []
    watcher.paused = True
    watcher.take(window)
    watcher.take(window)
    assert looked_away == []
    watcher.paused = False
    watcher.take(window)
    watcher.take(window)
    assert looked_away == [True]


def test_a_game_from_before_starts_comparing_over(monkeypatch):
    watcher, game, looked_away = Watcher(), GameReader(), []
    monkeypatch.setattr(game, "look_away", lambda: looked_away.append(True))
    watcher.new_game(game)
    assert looked_away == [True]


def test_the_stadium_screen_places_the_game_before_the_first_scoreboard(in_window):
    watcher = Watcher()
    place = (1.5, 203, 143)
    stadium = in_window("stadium", *place)
    watcher.take(stadium)
    assert watcher.picture is None
    watcher.find_and_read(stadium)
    assert watcher.picture is not None
    assert watcher.picture.scale == pytest.approx(1.5, rel=0.01)
    # The first score screen may be up for a single frame.
    assert watcher.take(in_window("one_frame_7_0", *place))
    display = watcher.display
    assert display is not None
    assert (display.away_points, display.home_points) == (7, 0)


class Window:
    """A window that plays a real clip."""

    def __init__(
        self, monkeypatch, frame, clip, video: str, first=1590, field_clocks=False
    ) -> None:
        self.now = 0.0
        self.load = frame
        monkeypatch.setattr(
            "athc.scorebug.video.reader.time.monotonic", lambda: self.now
        )
        self.frames = clip("two_plays")
        # Each message in its box, by its rows and columns.
        self.messages = {
            "game_paused": (slice(30, 62), slice(None)),
            "quit_question": (slice(208, 240), slice(200, 416)),
            "save_question": (slice(208, 240), slice(200, 416)),
            "statistics_question": (slice(208, 240), slice(176, 440)),
        }
        self.boxes = {name: frame(name)[place] for name, place in self.messages.items()}
        self.watcher = Watcher()
        self.watcher.video = video
        if not field_clocks:
            count_alone(monkeypatch)
        self.show(first)
        self.watcher.picture = Picture(142, 0, 1)

    def show(self, number: int, *, message="", screen="", seconds=CLIP_FRAME):
        """Show a frame of the clip after this long, or a whole screen in its place."""
        self.now += seconds
        window = np.zeros((480, 900, 3), np.uint8)
        window[:, 142:758] = self.load(screen) if screen else self.frames[number]
        if message:
            window[:, 142:758][self.messages[message]] = self.boxes[message]
        self.watcher.take(window)

    @property
    def clocks(self) -> tuple[int | None, int | None]:
        """Return the game clock and the play clock on the display."""
        display = self.watcher.display
        assert display is not None
        return display.seconds_left, display.play_clock

    def on_field(self, number: int) -> tuple[int | None, int | None]:
        """Return the game clock and the play clock on the field of a frame."""
        frame, place = self.frames[number], Picture(0, 0, 1)
        return read_field_clock(frame, place), read_play_clock(frame, place)


@pytest.fixture
def play(monkeypatch, frame, clip):
    """Open a window and play the clip to frame 1750, the clock running at 14:14.

    Both clocks are the ones the field shows there, whether the field clocks are used
    or not.
    """

    def start(video: str, field_clocks=False) -> Window:
        window = Window(monkeypatch, frame, clip, video, field_clocks=field_clocks)
        for number in range(1591, 1751):
            window.show(number)
        assert window.clocks == window.on_field(1750) == (14 * 60 + 14, 13)
        return window

    return start


def goes_on(window: Window, **first) -> None:
    """Play the clip on, to where the field says 14:10 and 9, right before the snap."""
    window.show(1751, **first)
    for number in range(1752, 1831):
        window.show(number)
    assert window.clocks == window.on_field(1830) == (14 * 60 + 10, 9)
    assert not window.watcher.after_snap
    window.show(1831)
    assert window.watcher.after_snap


def test_the_games_own_messages_stop_the_clocks(play):
    # After the question whether to quit, the game goes on with a No.
    window = play(DISCORD)
    before = window.clocks
    window.show(1750, message="quit_question")
    window.now += 600
    assert window.clocks == before
    window.show(1750, message="quit_question")
    assert window.clocks == before
    goes_on(window)


@pytest.mark.parametrize("video", [GAME, "48W1 Broncos @ Vikings"])
def test_the_question_whether_to_save_ends_the_game(play, frame, video):
    # It only comes after a Yes to quitting, and there is no way back from it.
    window = play(video)
    window.show(1750, message="quit_question")
    # In between the field shows again, for a single frame.
    window.show(1750)
    assert window.watcher.display is not None
    window.watcher.game.away_record = Record(9, 2)
    for _ in range(2):
        window.show(1750, message="save_question")
        assert window.watcher.display is None
        assert not window.watcher.has_record
    # The field shows once more before the game leaves.
    window.show(1750)
    assert window.watcher.display is None
    # The place of the picture is kept, and the next game starts clean.
    assert window.watcher.picture == Picture(142, 0, 1)
    window.frames[0] = frame("one_frame_7_0")
    window.show(0)
    assert str(window.watcher.display) == "Denver 7, Minnesota 0"
    assert not window.watcher.game.game_time.is_held


def test_the_clocks_go_on_when_nothing_is_left_that_stops_them(play):
    window = play(GAME)
    before = window.clocks
    window.show(1750, message="game_paused")
    window.watcher.set_in_front(False)
    window.now += 60
    window.watcher.set_in_front(True)
    window.now += 60
    assert window.clocks == before
    window.show(1750, message="game_paused")
    window.watcher.set_in_front(False)
    window.show(1750)
    window.now += 60
    assert window.clocks == before
    window.watcher.set_in_front(True)
    goes_on(window)


def test_a_game_that_is_quit_leaves_no_pause_behind(play, frame):
    # A league game goes from the question whether to quit straight to the main menu.
    window = play(GAME)
    window.frames[0] = frame("main_menu")
    window.show(1750, message="quit_question")
    window.show(0)
    assert window.watcher.display is None
    assert not window.watcher.game.game_time.is_held
    # The next game stands still too while its window is not in front.
    window.watcher.set_in_front(False)
    window.show(0)
    assert window.watcher.game.game_time.is_held


def test_a_resized_window_forgets_the_pause(play):
    # Until the next scoreboard tells where the game is, no message can be read, so the
    # game may go on unnoticed.
    window = play(GAME)
    window.show(1750, message="quit_question")
    assert window.watcher.game.game_time.is_held
    window.watcher.take(np.zeros((480, 1000, 3), np.uint8))
    assert window.watcher.picture is None
    assert not window.watcher.game.game_time.is_held


@pytest.mark.parametrize(("moved", "is_held"), [(5, True), (6, False)])
def test_a_picture_in_another_place_forgets_the_pause(play, moved, is_held):
    # As in the theater view, which leaves the window as large as it was.
    window = play(GAME)
    window.show(1750, message="game_paused")
    for place in (Picture(142 + moved, 0, 1), Picture(142 + moved, moved, 1)):
        assert window.watcher._settle(np.zeros((480, 900, 3), np.uint8), place)
        assert window.watcher.picture == place
        assert window.watcher.game.game_time.is_held is is_held


def test_a_new_game_waits_for_its_window_to_be_in_front(play):
    window = play(GAME)
    window.watcher.set_in_front(False)
    window.watcher.new_game()
    assert window.watcher.game.game_time.is_held


YOUTUBE = "48W1 Broncos @ Vikings"
SCREENS = ["camera_screen", "game_settings", "detail_settings", "statistics"]
# From where the clip is played, the frame at which the game is paused, and the last one
# that is compared: 1831 and 1458 are the snaps, and at 1859 the clip ends. Before the
# snap the game clock runs or stands still.
RUNNING, STANDING = (1590, 1750, 1830), (1230, 1400, 1457)
DURING_A_PLAY = (1590, 1840, 1858)
# There are four ways to pause the game: a message, its window, the camera screen, and
# its other screens. It opens neither settings nor statistics during a play.
STATES = [
    ("message", "game_paused", RUNNING),
    ("message", "game_paused", STANDING),
    ("message", "game_paused", DURING_A_PLAY),
    ("window", "not in front", DURING_A_PLAY),
    ("screen", "camera_screen", DURING_A_PLAY),
    ("screen", "statistics", RUNNING),
]
# What a window that is never paused shows, by the video, where the clip starts and
# whether the field clocks are used.
unpaused: dict[tuple[str, int, bool], dict[int, tuple]] = {}


@pytest.fixture
def straight(monkeypatch, frame, clip):
    """Return the clocks and the snap on every frame of a window never paused."""

    def watch(video: str, first: int, field_clocks=False) -> dict[int, tuple]:
        key = video, first, field_clocks
        if key not in unpaused:
            window = Window(monkeypatch, frame, clip, video, first, field_clocks)
            seen = unpaused[key] = {}
            for number in range(first + 1, 1859):
                window.show(number)
                if window.watcher.display is not None:
                    seen[number] = (window.clocks, window.watcher.after_snap)
        return unpaused[key]

    return watch


@pytest.mark.parametrize(("kind", "name", "state"), STATES)
def test_every_pause_resumes_only_the_clocks_that_ran(
    monkeypatch, frame, clip, straight, kind, name, state
):
    first, paused_at, last = state
    wanted = straight(GAME, first)
    window = Window(monkeypatch, frame, clip, GAME, first)
    for number in range(first + 1, paused_at + 1):
        window.show(number)
    if kind == "window":
        window.watcher.set_in_front(False)
    else:
        window.show(paused_at, **{kind: name})
    # Ten minutes, in which a window that is not in front sends no frame.
    before = window.clocks
    assert before == wanted[paused_at][0]
    for _ in range(10):
        window.now += 60
        assert window.clocks == before
        if kind != "window":
            window.show(paused_at, **{kind: name}, seconds=0)
            assert window.clocks == before
    if kind == "window":
        window.watcher.set_in_front(True)
    for number in range(paused_at + 1, last + 1):
        window.show(number)
        assert (window.clocks, window.watcher.after_snap) == wanted[number], number


@pytest.mark.parametrize(
    ("kind", "name"),
    [
        ("message", "statistics_question"),
        ("window", "not in front"),
        ("screen", "camera_screen"),
        ("screen", "game_settings"),
    ],
)
def test_every_pause_resumes_where_the_field_clocks_stand(play, straight, kind, name):
    wanted = straight(GAME, 1590, field_clocks=True)
    window = play(GAME, field_clocks=True)
    before = window.clocks
    if kind == "window":
        window.watcher.set_in_front(False)
    else:
        window.show(1750, **{kind: name})
    for _ in range(10):
        window.now += 60
        assert window.clocks == before
        if kind != "window":
            window.show(1750, **{kind: name}, seconds=0)
            assert window.clocks == before
    if kind == "window":
        window.watcher.set_in_front(True)
    for number in range(1751, 1831):
        window.show(number)
        assert (window.clocks, window.watcher.after_snap) == wanted[number], number
        assert window.clocks == window.on_field(number), number


def test_field_clocks_that_go_on_during_a_pause_tell_no_pace(play):
    # As when it is noticed late that a video plays on. The game's time stands still,
    # and the field's goes on.
    window = play(DISCORD, field_clocks=True)
    window.watcher.set_in_front(False)
    for number in range(1751, 1831):
        window.show(number)
        assert window.clocks == window.on_field(number), number
    # Those on both clocks at 1716 and 1737, and the play clock's at 1695, 20 frames after
    # the one before. None is timed in the pause.
    assert list(window.watcher.game.clock._ticks) == pytest.approx(
        [20 / 30, *[0.7] * 4]
    )


def test_a_game_that_was_quit_leaves_no_time_behind(play):
    # The field shows once more before the game leaves, with the old game's clocks.
    window = play(GAME, field_clocks=True)
    window.show(1750, message="save_question")
    window.show(1750)
    assert window.watcher.game.on_field
    assert window.watcher.display is None
    assert window.watcher.game.situation.seconds_left == 15 * 60


def test_the_screens_hide_the_score_and_the_question_does_not(play):
    window = play(DISCORD)
    for screen in SCREENS:
        window.show(1750, screen=screen)
        assert window.watcher.in_the_way, screen
        window.show(1750)
        assert not window.watcher.in_the_way, screen
    window.show(1750, message="statistics_question")
    assert window.watcher.game.game_time.is_held
    assert not window.watcher.in_the_way


def test_tells_what_the_score_would_lie_on(play):
    window = play(GAME)
    assert window.watcher.cover is Cover.NOTHING
    # From its first frame on.
    window.show(1750, screen="final_28_14")
    assert window.watcher.cover is Cover.SCOREBOARD
    window.show(1750, screen="final_28_14", seconds=5)
    assert window.watcher.cover is Cover.SCOREBOARD
    window.show(1750)
    assert window.watcher.cover is Cover.NOTHING
    # Also one of which nothing can be read.
    window.show(1750, screen="garbled_scoreboard")
    assert window.watcher.cover is Cover.SCOREBOARD


@pytest.mark.parametrize("screen", ["halftime", "stadium", "statistics"])
def test_the_other_screens_go_before_a_scoreboard(play, screen):
    window = play(GAME)
    window.show(1750, screen="final_28_14")
    for _ in range(2):
        window.show(1750, screen=screen)
        assert window.watcher.cover is Cover.SCREEN
    window.show(1750)
    assert window.watcher.cover is Cover.NOTHING


@pytest.mark.parametrize("screen", ["halftime", "stadium"])
def test_the_score_may_be_old_until_the_game_goes_on(play, screen):
    window = play(GAME)
    window.show(1750, screen="final_28_14")
    assert not window.watcher.may_be_old
    # Also with the game's own statistics up, and with a black frame.
    for each in (screen, screen, "blank"):
        window.show(1750, screen=each)
        assert window.watcher.may_be_old, each
    window.show(1750)
    assert not window.watcher.may_be_old


def test_the_score_may_be_old_during_a_coin_toss_and_with_statistics_at_halftime(play):
    window = play(GAME)
    window.show(1750, screen="toss_heads_tails")
    assert window.watcher.may_be_old
    window.show(1750)
    assert not window.watcher.may_be_old
    for each in ("halftime", "statistics"):
        window.show(1750, screen=each)
        assert window.watcher.may_be_old


def test_the_games_own_screens_make_no_score_old(play):
    window = play(GAME)
    window.show(1750, screen="statistics")
    assert window.watcher.cover is Cover.SCREEN
    assert not window.watcher.may_be_old


def test_a_score_screen_ends_every_other_one(play):
    window = play(GAME)
    for screen in ("halftime", "toss_heads_tails", "statistics"):
        window.show(1750, screen=screen)
        assert window.watcher.cover is Cover.SCREEN, screen
        window.show(1750, screen="final_28_14")
        assert window.watcher.cover is Cover.SCOREBOARD, screen


def first_snap(window: Window, first: int) -> int | None:
    """Play the clip on from here; return the first frame after the snap."""
    for number in range(first, 1859):
        window.show(number)
        if window.watcher.after_snap:
            return number
    return None


def test_the_snap_is_found_after_the_settings(play):
    window = play(GAME)
    window.show(1750, screen="game_settings")
    assert first_snap(window, 1660) == 1831


def test_settings_from_the_camera_screen_lead_back_to_it(play):
    window = play(GAME)
    for screen in ("camera_screen", "game_settings", "blank", "camera_screen"):
        window.show(1750, screen=screen)
        assert window.watcher.in_the_way, screen
    assert first_snap(window, 1751) == 1831


def test_the_score_does_not_flash_before_the_scoreboard(play, monkeypatch):
    # The overlay asks from a thread of its own, here right after the statistics are
    # gone and before the score screen that follows them is read.
    window = play(GAME)
    window.show(1750, screen="statistics")
    read, answers = window.watcher.game.read, []
    overlay = Thread(target=lambda: answers.append(window.watcher.cover))

    def ask_and_read(*args):
        overlay.start()
        overlay.join(0.2)
        return read(*args)

    monkeypatch.setattr(window.watcher.game, "read", ask_and_read)
    window.show(1750, screen="final_28_14")
    overlay.join()
    assert len(answers) == 1
    assert answers[0] is not Cover.NOTHING


def test_statistics_at_halftime_keep_the_break(play):
    window = play(GAME)
    for screen in ("halftime", "statistics", "blank"):
        window.show(1750, screen=screen)
        assert window.watcher.on_break, screen
    # The coin toss is on black too, but not all black.
    window.show(1750, screen="toss_box_on_black")
    assert window.watcher.game.clock.kick_due


@pytest.mark.parametrize("ends", ["resized", "moved", "new game", "main menu"])
def test_nothing_leaves_a_screen_behind(play, ends):
    window = play(GAME)
    window.show(1750, screen="statistics")
    assert window.watcher.game.game_time.is_held
    assert window.watcher.in_the_way
    match ends:
        case "resized":
            window.watcher.take(np.zeros((480, 1000, 3), np.uint8))
        case "moved":
            page = np.zeros((480, 900, 3), np.uint8)
            assert window.watcher._settle(page, Picture(100, 0, 1))
        case "new game":
            window.watcher.new_game()
        case "main menu":
            window.show(1750, screen="main_menu")
    assert not window.watcher.game.game_time.is_held
    assert not window.watcher.in_the_way


# What is news for the app.


class Shown(Watcher):
    """A watcher of which a test says what the app would see, and hears the news."""

    def __init__(self, now: list[float]) -> None:
        super().__init__()
        self.now = now
        self.due: float | None = None
        self.news: list[bool] = []
        self.on_news = lambda: self.news.append(self._lock.locked())

    def next_change(self) -> float | None:
        # It is the same moment, however late it is asked for.
        return None if self.due is None else self.due - self.now[0]

    def take(self, frame) -> bool:
        return False

    def frame(self, seconds: float = CLIP_FRAME) -> int:
        """Show one more frame; return how often there was news so far."""
        self.now[0] += seconds
        self._on_frame(FRAME)
        return len(self.news)


@pytest.fixture
def shown(monkeypatch) -> Shown:
    now = [100.0]
    monkeypatch.setattr(watching.time, "monotonic", lambda: now[0])
    shown = Shown(now)
    assert shown.frame() == 1
    return shown


def test_frames_with_nothing_new_are_no_news(shown):
    shown.due = 130.0
    assert [shown.frame() for _ in range(3)] == [2, 2, 2]


@pytest.mark.parametrize(
    "change",
    [
        lambda game: setattr(game, "injury_up", True),
        lambda game: setattr(game, "after_snap", True),
        lambda game: setattr(game, "play_calling", True),
        lambda game: setattr(game, "toss_up", True),
        lambda game: setattr(game, "_report_shows", True),
        lambda game: game.score.update(Score(7, 0)),
    ],
    ids=["injury", "snap", "scoreboard", "coin toss", "report", "score"],
)
def test_what_a_frame_brings_is_news_once(shown, change):
    change(shown.game)
    assert [shown.frame() for _ in range(3)] == [2, 2, 2]
    # And no lock is held then.
    assert shown.news == [False, False]


def test_a_picture_that_is_found_or_gone_is_news(shown):
    shown.picture = Picture(0, 0, 1)
    assert [shown.frame(), shown.frame()] == [2, 2]
    shown.picture = None
    assert [shown.frame(), shown.frame()] == [3, 3]


@pytest.mark.parametrize(("sooner", "is_news"), [(0.010, True), (0.009, False)])
def test_a_clock_that_changes_sooner_is_news(shown, sooner, is_news):
    shown.due = 130.0
    assert shown.frame() == 2
    shown.due = 130.0 - sooner
    assert shown.frame() == 2 + is_news


def test_small_steps_add_up_to_news(shown):
    shown.due = 130.0
    assert shown.frame() == 2
    shown.due = 129.995
    assert shown.frame() == 2
    shown.due = 129.989
    assert shown.frame() == 3


def test_a_clock_that_changes_later_is_no_news(shown):
    """While the field shows its clocks, every frame sets ours anew. The timer that the
    app has then fires too soon, and is planned anew by itself."""
    shown.due = 130.0
    assert shown.frame() == 2
    for _ in range(10):
        shown.due += CLIP_FRAME
        assert shown.frame() == 2
    # Sooner than the last one is news again, though later than the first one.
    shown.due -= 0.010
    assert shown.frame() == 3


def test_a_clock_that_stops_or_goes_on_is_news(shown):
    shown.due = 130.0
    assert shown.frame() == 2
    shown.due = None
    assert [shown.frame(), shown.frame()] == [3, 3]
    shown.due = 130.0
    assert [shown.frame(), shown.frame()] == [4, 4]


def test_an_error_in_a_frame_does_not_end_the_news(shown, monkeypatch, said):
    def fail(_):
        raise ValueError("bad frame")

    with monkeypatch.context() as patch:
        patch.setattr(Shown, "take", lambda self, frame: fail(frame))
        shown.frame()
    shown.game.injury_up = True
    assert shown.frame() == 2


def test_what_the_search_finds_is_news_before_it_rests(monkeypatch):
    # A still window sends no frame that could tell it.
    watcher, order = Watcher(), []
    watcher._frame = FRAME
    ready = SimpleNamespace(clear=lambda: None, wait=lambda timeout: True)
    monkeypatch.setattr(watcher, "_frame_ready", ready)

    def find(_):
        watcher.picture = Picture(0, 0, 1)

    monkeypatch.setattr(watcher, "find_and_read", find)
    watcher.on_news = lambda: order.append("news")
    monkeypatch.setattr(watching.time, "sleep", lambda _: order.append("rest"))
    watcher._search_once()
    assert order == ["news", "rest"]
    # The same place again is none.
    watcher._search_once()
    assert order == ["news", "rest", "rest"]
    # And what a scoreboard tells, which is searched at once.
    watcher._candidate = FRAME
    monkeypatch.setattr(
        watcher, "find_and_read", lambda _: setattr(watcher, "picture", None)
    )
    watcher._search_once()
    assert order == ["news", "rest", "rest", "news"]


@pytest.mark.parametrize("candidate", [None, FRAME])
def test_news_that_fails_does_not_end_the_search(monkeypatch, said, candidate):
    def fail():
        raise ValueError("no news")

    watcher = Watcher()
    watcher._frame, watcher._candidate = FRAME, candidate
    ready = SimpleNamespace(clear=lambda: None, wait=lambda timeout: True)
    monkeypatch.setattr(watcher, "_frame_ready", ready)
    monkeypatch.setattr(watcher, "find_and_read", lambda _: None)
    monkeypatch.setattr(watcher, "_tell_news", fail)
    monkeypatch.setattr(watching.time, "sleep", lambda _: None)
    watcher._search_once()
    assert "ValueError: no news" in "".join(said.of("WARNING"))


def test_a_capture_that_ends_is_news(capture):
    watcher, news = capture.watcher, []
    watcher.on_news = lambda: news.append(watcher.closed.is_set())
    watcher.start(7)
    capture.events["on_closed"]()
    assert news == [True]


def test_a_capture_that_broke_off_is_news(monkeypatch):
    watcher, news = Watcher(), []
    watcher.on_news = lambda: news.append(watcher.closed.is_set())
    control = SimpleNamespace(is_finished=lambda: True)
    monkeypatch.setattr(watcher, "_control", control)
    watcher._keep_located()
    assert news == [True]


def test_tells_when_the_game_or_the_picture_changes_next(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(watching.time, "monotonic", lambda: now[0])
    watcher = Watcher()
    assert watcher.next_change() is None
    games: list[float | None] = [None]
    monkeypatch.setattr(GameReader, "next_change", lambda _: games[0])
    games[0] = 3.0
    assert watcher.next_change() == 3.0
    # The picture is out of sight, and counts as gone in ten seconds.
    watcher._missing_since = 100.0
    assert watcher.next_change() == 3.0
    games[0] = None
    due = watcher.next_change()
    assert due is not None
    now[0] += due - 0.001
    assert not watcher.lost
    now[0] += 0.001
    assert watcher.lost
    assert watcher.next_change() is None
