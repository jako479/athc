"""FLAG in place of the down: from a penalty until the game goes on."""

import pytest

from athc.scorebug.display import Penalty
from athc.scorebug.picture import Picture
from athc.scorebug.video import reader
from athc.scorebug.video.reader import GameReader
from tests.unit.scorebug.test_reader import on_the_field
from tests.unit.scorebug.test_snap import Showing, showing

__all__ = ["showing"]  # fixtures


def has_flag(showing: Showing) -> bool:
    """Tell whether FLAG shows."""
    display = showing.game.display
    assert display is not None
    assert display.flag is (display.down_text == "FLAG")
    return display.flag


def test_flag_shows_while_the_penalty_is_up(showing: Showing):
    assert not has_flag(showing)
    showing.show("penalty_choice")
    assert has_flag(showing)


def test_another_referee_is_no_penalty(showing: Showing):
    showing.show("referee_arm_up")
    assert not has_flag(showing)


def test_without_the_referee_the_words_are_no_penalty(showing: Showing):
    """As at the coin toss, which has the same words."""
    image = showing.load("penalty_choice")
    image[45:280, 190:430] = (20, 90, 20)
    showing.show(image)
    assert not has_flag(showing)


def test_the_words_are_only_looked_for_below_the_referee(showing: Showing, monkeypatch):
    asked = []
    monkeypatch.setattr(reader, "is_penalty_up", lambda *_: asked.append(1))
    showing.show("gameplay", "blank", "play_report", "toss_menu", "halftime")
    assert not asked
    showing.show("referee_arm_up")
    assert asked


def test_flag_stays_until_the_scoreboard(showing: Showing):
    showing.show("penalty_choice", "gameplay", "blank")
    assert has_flag(showing)
    showing.show("timeouts_3_1")
    assert not has_flag(showing)


@pytest.mark.parametrize("name", ["garbled_scoreboard", "half_drawn_7_3"])
def test_a_scoreboard_that_did_not_render_does_not_end_it(showing: Showing, name):
    showing.show("penalty_choice", name)
    assert showing.game.play_calling
    assert has_flag(showing)


def test_flag_goes_at_the_snap(showing: Showing):
    showing.show("penalty_choice", "gameplay")
    assert has_flag(showing)
    showing.show(showing.playing)
    assert showing.game.after_snap
    assert not has_flag(showing)


def test_flag_is_back_if_it_was_no_snap(showing: Showing):
    """As when the player's controls lay over the clock for a moment."""
    showing.show("penalty_choice", "gameplay", showing.playing, "gameplay")
    assert not showing.game.after_snap
    assert has_flag(showing)


def test_no_flag_comes_back_without_a_penalty(showing: Showing):
    showing.show(showing.playing, "gameplay")
    assert not showing.game.after_snap
    assert not has_flag(showing)


def test_flag_goes_at_a_kick(showing: Showing):
    """A foul at a kickoff, which is kicked again."""
    showing.game.clock.expect_kick()
    showing.show("penalty_choice", on_the_field(showing.load, "opening_kick_1"))
    showing.show("opening_kick_1")
    assert showing.game.clock.kick_due
    assert has_flag(showing)
    showing.show("opening_kick_2")
    assert not showing.game.clock.kick_due
    assert not has_flag(showing)


def test_flag_goes_at_halftime(showing: Showing):
    showing.show("penalty_choice", "blank")
    assert has_flag(showing)
    showing.show("halftime")
    assert not has_flag(showing)


def test_flag_goes_at_the_end_of_the_game(showing: Showing):
    showing.show("penalty_choice", "end_of_game_on_black")
    assert has_flag(showing)
    showing.show("results")
    assert not has_flag(showing)


def test_flag_goes_at_a_read_coin_toss(showing: Showing):
    showing.show("penalty_choice", "toss_menu")
    assert has_flag(showing)
    showing.show("toss_box_overtime")
    assert not has_flag(showing)


def test_the_penalty_is_known_in_a_bad_stream(in_bad_stream):
    game, place = GameReader(), Picture(0.15, 0.15, 1.3)
    game.read(in_bad_stream("timeouts_3_1"), place)
    assert not game.flag
    game.read(in_bad_stream("penalty_choice"), place)
    assert game.flag


def test_the_penalty_comes_with_the_flag_and_goes_with_it(showing: Showing):
    game = showing.game
    game.away_name.settle("New York")
    game.home_name.settle("Jacksonville")
    # What one look leaves out, such as a name, the next ones fill in.
    showing.show("penalty_choice", "penalty_choice", "penalty_choice")
    display = game.display
    assert display is not None
    assert display.penalty == Penalty("Holding", True, "Parnell", "Motley", "CB", 20)
    showing.show("gameplay", "timeouts_3_1")
    display = game.display
    assert display is not None
    assert (display.flag, display.penalty) == (False, None)


def test_the_next_penalty_is_read_anew(showing: Showing):
    """Also if FLAG was still up, as after a scoreboard that did not render."""
    showing.game.away_name.settle("New York")
    showing.game.home_name.settle("Jacksonville")
    showing.show("penalty_choice", "gameplay", "referee")
    display = showing.game.display
    assert display is not None and display.penalty is not None
    assert display.penalty.last_name == "Smith"


def test_the_penalty_is_read_as_wide_as_the_last_results(showing: Showing, monkeypatch):
    seen = []
    monkeypatch.setattr(
        reader.PenaltyReader,
        "read",
        lambda _, __, picture, *___: seen.append(picture.stretch),
    )
    showing.show("penalty_choice", "play_report", "gameplay", "penalty_choice")
    assert seen[0] == 1
    # 48W4 is half a percent wider than high.
    assert 1.003 < seen[-1] < 1.008
