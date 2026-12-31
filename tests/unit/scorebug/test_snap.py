"""Telling the snap: the clock leaves the field."""

import cv2
import numpy as np
import pytest

from athc.scorebug.display import Play
from athc.scorebug.picture import Picture
from athc.scorebug.video import reader, situation
from athc.scorebug.video.reader import GameReader
from athc.scorebug.video.scoreboard import NumberRead
from athc.scorebug.video.situation import (
    ALMOST_A_CLOCK,
    is_field_clock_gone,
    read_field_clock,
    read_play_clock,
)
from tests.unit.scorebug.conftest import (
    CLIP_FRAME,
    CLIP_PLACES,
    CLIP_STARTS,
    WHOLE,
    count_alone,
    without_the_clock,
)
from tests.unit.scorebug.test_field import SNAPS
from tests.unit.scorebug.test_reader import on_the_field


def is_hidden(game: GameReader) -> bool:
    """Tell whether a scorebug that hides at the snap is away."""
    return game.after_snap and not game.report_up


class Showing:
    """A game whose frames the test shows one by one, a thirtieth of a second apart."""

    def __init__(self, monkeypatch, frame) -> None:
        self.load, self.now, self.game = frame, 100.0, GameReader()
        monkeypatch.setattr(reader.time, "monotonic", lambda: self.now)
        self.playing = without_the_clock(frame("gameplay"))
        self.show("timeouts_3_1", "gameplay")
        assert self.game.on_field

    def show(self, *images: str | np.ndarray) -> None:
        for image in images:
            self.now += CLIP_FRAME
            self.game.read(self.load(image) if isinstance(image, str) else image, WHOLE)


@pytest.fixture
def showing(monkeypatch, frame) -> Showing:
    return Showing(monkeypatch, frame)


def read_from(game: GameReader, frames, numbers, name: str, monkeypatch) -> list[int]:
    """Read these frames of a clip; return those on which the snap is told."""
    told, now = [], [0.0]
    monkeypatch.setattr(reader.time, "monotonic", lambda: now[0])
    for number in numbers:
        now[0] = number * CLIP_FRAME
        before = is_hidden(game)
        game.read(frames[number], CLIP_PLACES.get(name, WHOLE))
        if is_hidden(game) and not before:
            told.append(number)
    return told


@pytest.mark.parametrize("name", CLIP_STARTS)
def test_tells_the_snaps_of_a_recording(clip, monkeypatch, name):
    frames = clip(name)
    told = read_from(GameReader(), frames, frames, name, monkeypatch)
    assert told == [snap for snap in SNAPS if snap in frames]


def test_the_snap_is_the_first_frame_without_the_clock(showing: Showing):
    showing.show(*["gameplay"] * 5)
    assert not showing.game.after_snap
    showing.show(showing.playing)
    assert showing.game.after_snap


# One for each way to leave the field: a score screen, the end of a play, the stadium
# screen and the coin toss.
@pytest.mark.parametrize("page", ["timeouts_3_1", "referee", "stadium", "toss_coin"])
def test_a_clock_that_goes_with_the_field_is_no_snap(showing: Showing, page):
    showing.show(page, showing.playing, "blank", showing.playing)
    assert not showing.game.after_snap


def test_a_page_that_the_window_knows_is_no_snap(showing: Showing):
    showing.game.leave_field()
    showing.show(showing.playing)
    assert not showing.game.after_snap


def test_after_a_black_frame_the_clock_has_to_show_again(showing: Showing):
    showing.show("blank", showing.playing)
    assert showing.game.on_field
    assert not showing.game.after_snap
    showing.show("gameplay", showing.playing)
    assert showing.game.after_snap


def test_before_a_kickoff_the_clock_goes_without_a_snap(showing: Showing):
    showing.game.clock.expect_kick()
    showing.game.look_away()  # the picture that was up is none of the kickoff
    showing.show(on_the_field(showing.load, "opening_kick_1"))
    showing.show(*["opening_kick_1"] * 3)
    assert not showing.game.after_snap
    assert showing.game.clock.kick_due
    showing.show("opening_kick_2")
    assert showing.game.after_snap
    assert not showing.game.clock.kick_due


def test_a_clock_that_goes_after_the_kick_is_no_snap(showing: Showing, monkeypatch):
    showing.game.clock.expect_kick()
    monkeypatch.setattr(reader, "is_kick", lambda *_: True)
    showing.show("gameplay", "gameplay")
    assert showing.game.clock.is_counting
    left = showing.game.seconds_left
    showing.show("gameplay", showing.playing)
    # At a snap two seconds would come off.
    assert showing.game.seconds_left == left


def test_a_try_has_a_snap(showing: Showing):
    showing.show("try_kicks_13_6", "gameplay")
    assert showing.game.play is Play.EXTRA_POINT
    assert not showing.game.after_snap
    showing.show(showing.playing)
    assert showing.game.after_snap
    assert showing.game.clock.kick_due


@pytest.mark.parametrize("is_back", [False, True])
def test_a_clock_that_goes_during_a_pause_is_no_snap_yet(showing: Showing, is_back):
    showing.game.hold(True)
    showing.show(*[showing.playing] * 5)
    assert not showing.game.after_snap
    showing.game.hold(False)
    showing.show("gameplay" if is_back else showing.playing)
    assert showing.game.after_snap is not is_back


def test_a_clock_that_went_while_nobody_saw_it_is_no_snap(showing: Showing):
    showing.game.look_away()
    showing.show(showing.playing)
    assert not showing.game.after_snap


@pytest.mark.parametrize(
    ("match", "is_gone"), [(ALMOST_A_CLOCK - 0.01, True), (ALMOST_A_CLOCK, False)]
)
def test_a_clock_that_is_not_clear_is_not_gone(
    showing: Showing, monkeypatch, match, is_gone
):
    assert ALMOST_A_CLOCK == 0.42
    # The seconds are clear, and the minutes match only this well.
    numbers = [NumberRead(0, match, 0.9, (0,)), NumberRead(52, 0.9, 0.9, (52,))]
    monkeypatch.setattr(situation, "_read_numbers", lambda *_: numbers)
    assert is_field_clock_gone(showing.playing, WHOLE) is is_gone
    showing.show("gameplay")
    assert showing.game.after_snap is is_gone


def test_knows_both_clocks_behind_youtubes_thin_bar(frame):
    """On a real picture: the red part of the bar runs across the game clock, and the gray
    one across the play clock."""
    picture = frame("thin_bar_over_the_clocks")
    place = Picture(-5, -29, 1.55)
    assert not is_field_clock_gone(picture, place)
    assert read_field_clock(picture, place) == 14 * 60 + 40
    assert read_play_clock(picture, place) == 25


@pytest.mark.parametrize("color", [(51, 0, 255), (140, 150, 140)], ids=["red", "gray"])
@pytest.mark.parametrize("height", [600, 720, 1080])
def test_a_clock_behind_youtubes_thin_bar_is_not_gone(clip, monkeypatch, color, height):
    """On some of its rows the numbers cannot be read, and on none is it a snap."""
    frames, game, scale = clip("two_plays"), GameReader(), height / 480
    now, unread = [0.0], 0
    monkeypatch.setattr(reader.time, "monotonic", lambda: now[0])
    # The scoreboard, the field, and then the bar on every row of the clock's box.
    rows = range(round(424 * scale), round(450 * scale))
    shown = [*range(1650, 1670), *[1720] * len(rows)]
    for step, number in enumerate(shown):
        now[0] += CLIP_FRAME
        size = round(616 * scale), height
        image = cv2.resize(frames[number], size, interpolation=cv2.INTER_LINEAR)
        if step >= 20:
            image[rows[step - 20] : rows[step - 20] + 4] = color
            unread += read_field_clock(image, Picture(0, 0, scale)) is None
        game.read(image, Picture(0, 0, scale))
        assert not game.after_snap, step
        assert game.on_field is (number >= 1660), step
    assert unread or height != 720
    # Then the play begins, and that is the snap.
    image = cv2.resize(frames[1840], (round(616 * scale), height))
    game.read(image, Picture(0, 0, scale))
    assert game.after_snap


def test_a_clock_that_comes_back_says_that_it_was_no_snap(clip, monkeypatch):
    """As when the player's controls lay over it. Our clocks go on as if nothing was."""
    frames, straight, game = clip("two_plays"), GameReader(), GameReader()
    covered = {n: without_the_clock(frames[n]) for n in range(1700, 1761)}
    numbers = range(1590, 1831)
    count_alone(monkeypatch)
    read_from(straight, frames, numbers, "two_plays", monkeypatch)
    told = read_from(game, {**frames, **covered}, numbers, "two_plays", monkeypatch)
    assert told == [1700]
    assert not game.after_snap
    assert (game.seconds_left, game.play_clock) == (14 * 60 + 10, 9)
    assert (straight.seconds_left, straight.play_clock) == (14 * 60 + 10, 9)
    # And the snap itself is still to come.
    assert read_from(game, frames, [1831], "two_plays", monkeypatch) == [1831]


def test_a_clock_that_comes_back_counts_after_a_look_away_too(showing: Showing):
    """As when the mouse goes to the button for full screen, over the clock, and the
    picture is out of sight for a frame while the window grows."""
    showing.show(showing.playing)
    assert showing.game.after_snap
    showing.game.look_away()
    showing.show(showing.playing)
    assert showing.game.after_snap
    showing.show("gameplay")
    assert not showing.game.after_snap
    showing.show(showing.playing)
    assert showing.game.after_snap


def test_a_clock_that_comes_back_changes_no_report(showing: Showing):
    """After a play whose scoreboard was missed, the score shows until the next snap."""
    showing.show(showing.playing, "play_report", "gameplay")
    assert (showing.game.after_snap, showing.game.report_up) == (True, True)
    showing.show(showing.playing)
    assert is_hidden(showing.game)
    showing.show("gameplay")
    assert (showing.game.after_snap, showing.game.report_up) == (True, True)


def test_on_the_next_field_a_clock_takes_no_snap_back(showing: Showing):
    showing.show(showing.playing, "referee", "gameplay")
    assert showing.game.after_snap
