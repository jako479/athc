"""How the field is known: by the clock on it.

It becomes the field when that clock can be read, and stays it until another page is known.
"""

from itertools import groupby

import numpy as np
import pytest

from athc.scorebug.display import Play
from athc.scorebug.picture import Picture
from athc.scorebug.sources import GAME
from athc.scorebug.video import reader
from athc.scorebug.video.reader import GameReader
from tests.unit.scorebug.conftest import CLIP_FRAME, CLIP_PLACES, WHOLE
from tests.unit.scorebug.test_reader import FRAME, Field, field, shown
from tests.unit.scorebug.test_watcher import SCREENS, YOUTUBE, play, straight

__all__ = ["field", "play", "straight"]  # fixtures

# On which frames of each clip it is the field, by
# `tests/unit/scorebug/data/clips/README.md`. The black frames after it still count, so
# none is left out here: each ends with another page.
FIELDS = {
    # The first play began before the clip. One frame between the referee and the report
    # shows the field too, but no clock.
    "two_plays": [(1239, 1559), (1660, 1858)],
    "try": [(8782, 8983)],
    # The one in the middle is between the referee and the score screen.
    "two_minute_warning": [(57078, 57135), (57148, 57150), (57154, 57368)],
    "time_out": [(32582, 32864), (33029, 33225)],
    # No score screen comes before the second one.
    "no_scoreboard": [(36129, 36394), (36417, 36615)],
}
# The snaps on them. From there on no clock is on the field.
SNAPS = [1458, 1831, 8962, 57343, 32691, 33203, 36306, 36597]
# Every page that ends the field, by its frame.
PAGES = [
    "timeouts_3_1",
    # Scoreboards that the game did not draw.
    "garbled_scoreboard",
    "half_drawn_15_6",
    "referee",
    "referee_snow",
    "referee_on_black",
    "two_minute_warning_on_black",
    "play_report",
    "try_report",
    "injury_red",
    "halftime",
    "results",
    "end_of_game_on_black",
    "stadium",
    "stadium_halftime",
    "toss_heads_tails",
    "toss_menu",
    "toss_box_opening",
    "toss_coin",
]
# The field without its clock, as during a play.
PLAYING = ["kick_1", "end_line", "end_zone", "snow_kick_1", "controls_over_the_field"]


def show(game: GameReader, image: np.ndarray) -> bool:
    """Show a frame twice; return whether it is the field then."""
    for _ in range(2):
        game.read(image, WHOLE)
    return game.on_field


@pytest.mark.parametrize("name", FIELDS)
def test_the_field_begins_with_its_clock_and_lasts_through_the_play(clip, name):
    game, seen = GameReader(), []
    for number, frame in clip(name).items():
        game.read(frame, CLIP_PLACES.get(name, WHOLE))
        seen.append((number, game.on_field))
    stretches = [
        (numbers[0][0], numbers[-1][0])
        for is_field, group in groupby(seen, key=lambda each: each[1])
        if is_field and (numbers := list(group))
    ]
    assert stretches == FIELDS[name]
    snaps = [snap for snap in SNAPS if snap in clip(name)]
    # Each of them ends long after the snap.
    ends = [max(last for first, last in stretches if first < snap) for snap in snaps]
    assert all(end - snap >= 18 for end, snap in zip(ends, snaps, strict=True))


@pytest.mark.parametrize("page", PAGES)
def test_another_page_ends_the_field(frame, page):
    game = GameReader()
    assert show(game, frame("gameplay"))
    assert show(game, frame("end_zone"))
    assert not show(game, frame(page))
    # And without a clock it is not back.
    assert not show(game, frame("blank"))
    assert not show(game, frame("end_zone"))
    assert show(game, frame("gameplay"))


@pytest.mark.parametrize("playing", PLAYING)
def test_a_black_frame_changes_nothing(frame, playing):
    game = GameReader()
    for name, is_field in (
        ("timeouts_3_1", False),
        ("blank", False),
        ("gameplay", True),
        ("blank", True),
        (playing, True),
        ("blank", True),
        ("referee", False),
        ("blank", False),
        (playing, False),
    ):
        assert show(game, frame(name)) is is_field, name


def test_the_snap_is_found_though_a_black_frame_came_before(clip, frame, monkeypatch):
    frames, game, now = clip("two_plays"), GameReader(), [0.0]
    monkeypatch.setattr(reader.time, "monotonic", lambda: now[0])
    for number in range(1590, 1832):
        now[0] = number * CLIP_FRAME
        assert not game.after_snap
        is_black = 1770 <= number < 1773
        game.read(frame("blank") if is_black else frames[number], WHOLE)
    assert game.after_snap


@pytest.mark.parametrize(("top", "is_field"), [(-68, False), (-69, True)])
@pytest.mark.parametrize("scale", [1.5])
def test_a_field_that_is_scrolled_away_is_no_coin_toss(in_window, top, is_field, scale):
    """What is out of the window reads as black. The part that counts starts at row 60."""
    game, place = GameReader(), (scale, 100, top * scale)
    game.read(in_window("gameplay", scale, 100, 0), Picture(100, 0, scale))
    assert game.on_field
    # A real page of the coin toss, first with 8 rows of that out and then with 9.
    game.read(in_window("toss_coin", *place), Picture(*place[1:], scale))
    assert game.on_field is is_field


@pytest.mark.parametrize(("out", "is_field"), [(8, False), (9, True)])
@pytest.mark.parametrize("side", ["left", "top", "right", "bottom"])
def test_how_much_of_the_coin_toss_may_be_out_of_the_window(frame, side, out, is_field):
    game = GameReader()
    show(game, frame("gameplay"))
    # The part that counts has the rows from 60 to 400.
    toss, place = frame("toss_coin"), WHOLE
    match side:
        case "left":
            toss, place = toss[:, out:], Picture(-out, 0, 1)
        case "top":
            toss, place = toss[60 + out :], Picture(0, -60 - out, 1)
        case "right":
            toss = toss[:, : 616 - out]
        case "bottom":
            toss = toss[: 400 - out]
    game.read(toss, place)
    assert game.on_field is is_field


def test_the_field_lasts_while_the_page_is_scrolled(in_window):
    game = GameReader()
    game.read(in_window("gameplay", 1.5, 100, 0), Picture(100, 0, 1.5))
    for top in range(0, -740, -20):
        game.read(in_window("end_zone", 1.5, 100, top), Picture(100, top, 1.5))
        assert game.on_field, top


def test_black_with_something_on_it_is_no_page(frame):
    """As with the player's controls over a black frame."""
    black = frame("blank")
    black[440:] = 90
    game = GameReader()
    assert not show(game, black)
    assert show(game, frame("gameplay"))
    assert show(game, black)


@pytest.mark.parametrize("name", ["menu", "main_menu", "end_zone"])
def test_a_page_that_nobody_knows_is_not_the_field(frame, name):
    game = GameReader()
    show(game, frame("timeouts_3_1"))
    assert game.on_scoreboard
    assert not show(game, frame(name))
    # Nor is it the scoreboard any more.
    assert not game.on_scoreboard
    assert not game.is_playing


@pytest.mark.parametrize("between", ["kick_1", "blank"])
@pytest.mark.parametrize("seconds", [FRAME, 5.0])
def test_our_clocks_count_from_when_the_scoreboard_went_away(
    monkeypatch, frame, between, seconds
):
    """Also if the clock on the field comes later than the field."""
    seen = []
    for name in ("gameplay", between):
        game = Field(monkeypatch, frame)
        playing = game.field
        game.scoreboard = frame("final_28_14")  # 0:05 and a play clock of 39
        game.call_play()
        assert shown(game).play_clock == 39
        game.field = frame(name)
        game.watch(seconds, is_moving=False)
        assert game.game.on_field is (name == "gameplay")
        game.field = playing
        game.watch(2)
        assert game.game.on_field
        seen.append((shown(game).seconds_left, shown(game).play_clock))
    assert seen[0] == seen[1]


def test_a_new_scoreboard_with_no_field_in_between(monkeypatch, frame):
    game = Field(monkeypatch, frame)
    game.call_play()
    game.field = frame("menu")
    game.watch(1)
    game.scoreboard = frame("final_28_14")
    game.call_play()
    assert (shown(game).seconds_left, shown(game).play_clock) == (5, 39)
    game.field = frame("gameplay")
    game.watch(FRAME)
    assert shown(game).play_clock == 33


def test_a_video_without_the_clocks_on_the_field(monkeypatch, frame):
    """As of a game that had them switched off: our clocks wait for the next scoreboard."""
    game = Field(monkeypatch, frame)
    game.scoreboard = frame("final_28_14")
    game.call_play()
    game.field = frame("end_zone")
    game.watch(10)
    game.snap()
    game.watch(10)
    assert not game.game.after_snap
    assert (shown(game).seconds_left, shown(game).play_clock) == (5, 39)


def test_a_kickoff_has_the_clock_for_a_few_seconds_too(field, frame):
    """The one after a try, which no scoreboard comes before."""
    field.scoreboard = frame("try_kicks_13_6")
    field.call_play()
    assert field.game.play is Play.EXTRA_POINT
    for name, is_field in (
        ("gameplay", True),
        ("try_report", False),
        ("blank", False),
        ("after_try_field", True),
        ("after_try_kick_1", True),
    ):
        field.field = frame(name)
        field.watch(0.5, is_moving=False)
        assert field.game.on_field is is_field, name
        if name == "gameplay":
            field.snap()
    assert field.game.clock.kick_due
    field.field = frame("after_try_kick_2")
    field.watch(FRAME, is_moving=False)
    assert field.game.on_field
    assert not field.game.clock.kick_due


def test_what_was_out_of_sight_is_still_the_field(frame):
    game = GameReader()
    show(game, frame("gameplay"))
    game.look_away()
    assert show(game, frame("end_zone"))
    game.move_camera()
    assert show(game, frame("end_zone"))


@pytest.mark.parametrize("screen", ["camera_screen", "statistics"])
def test_a_page_that_pauses_the_game_ends_the_field(play, screen):
    window = play(GAME)
    game = window.watcher.game
    assert game.on_field
    window.show(1750, screen=screen)
    assert not game.on_field
    window.show(1750, screen="blank")
    window.show(1840)  # a play, with no clock
    assert not game.on_field
    window.show(1750)
    assert game.on_field


def test_after_the_camera_page_the_snap_is_found(play):
    """Also if the first picture of the field shows no clear clock."""
    window = play(GAME)
    window.show(1750, screen="camera_screen")
    window.show(1750, screen="end_zone")
    assert not window.watcher.game.on_field
    for number in range(1751, 1832):
        assert not window.watcher.after_snap, number
        window.show(number)
    assert window.watcher.after_snap


@pytest.mark.parametrize(
    "message", ["game_paused", "quit_question", "statistics_question"]
)
def test_a_message_over_the_field_does_not_end_it(play, message):
    window = play(GAME)
    for number in (1750, 1840):
        window.show(number, message=message)
        assert window.watcher.game.on_field
        window.show(1840)
        assert window.watcher.game.on_field


def test_the_main_menu_ends_the_field(play):
    window = play(GAME)
    window.show(1750, screen="main_menu")
    assert not window.watcher.game.on_field
    window.show(1840)
    assert not window.watcher.game.on_field


@pytest.mark.parametrize("screen", SCREENS)
def test_on_youtube_the_games_own_pages_are_not_looked_for(play, straight, screen):
    """So the clock that goes with one passes for the snap, until it is back."""
    wanted, window = straight(YOUTUBE, 1590), play(YOUTUBE)
    for number in range(1751, 1781):
        window.show(number, screen=screen)
        assert not window.watcher.game.game_time.is_held
        assert not window.watcher.in_the_way
        assert window.watcher.game.on_field
        assert window.watcher.after_snap
    for number in range(1781, 1832):
        window.show(number)
        assert (window.clocks, window.watcher.after_snap) == wanted[number], number


def test_on_youtube_the_games_own_messages_stop_nothing(play, straight):
    wanted, window = straight(YOUTUBE, 1590), play(YOUTUBE)
    for number in range(1751, 1781):
        window.show(number, message="statistics_question")
        assert not window.watcher.game.game_time.is_held
        assert window.clocks == wanted[number][0], number


@pytest.mark.parametrize("video", [GAME, YOUTUBE])
def test_a_page_that_is_no_field_hides_nothing(play, video):
    window = play(video)
    window.show(1750, screen="referee")
    window.show(1750, screen="menu")
    assert not window.watcher.game.on_field
    assert not window.watcher.in_the_way
