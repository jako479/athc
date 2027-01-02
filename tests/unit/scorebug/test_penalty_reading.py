"""FLAG in place of the down: from a penalty until the game goes on."""

from athc.scorebug.display import Penalty
from athc.scorebug.picture import Picture
from athc.scorebug.video import reader
from athc.scorebug.video.clock import MISSED_AFTER
from athc.scorebug.video.reader import GameReader
from tests.unit.scorebug.conftest import CLIP_FRAME, without_totals
from tests.unit.scorebug.test_new_down import Later, later
from tests.unit.scorebug.test_reader import on_the_field
from tests.unit.scorebug.test_snap import Showing, showing

__all__ = ["later", "showing"]  # fixtures


def has_flag(showing: Showing) -> bool:
    """Tell whether FLAG shows."""
    display = showing.game.display
    assert display is not None
    assert display.flag is (display.down_text == "FLAG")
    return display.flag


def test_another_referee_is_no_penalty(showing: Showing):
    showing.show("referee_arm_up")
    assert not has_flag(showing)


def test_without_the_referee_the_words_are_no_penalty(showing: Showing):
    """As at the coin toss, which has the same words."""
    image = showing.load("penalty_choice")
    image[45:280, 190:430] = (20, 90, 20)
    showing.show(image)
    assert not has_flag(showing)


def test_flag_stays_until_the_scoreboard(showing: Showing):
    showing.show("penalty_choice", "gameplay", "blank")
    assert has_flag(showing)
    showing.show("timeouts_3_1")
    assert not has_flag(showing)


def test_a_scoreboard_with_nothing_to_read_does_not_end_it(showing: Showing, frame):
    showing.show("penalty_choice", without_totals(frame("garbled_scoreboard")))
    assert showing.game.play_calling
    assert has_flag(showing)


def test_a_scoreboard_with_a_down_and_no_score_ends_it(showing: Showing, frame):
    showing.show("penalty_choice", without_totals(frame("no_score_2nd")))
    assert not has_flag(showing)
    showing.show("gameplay")
    display = showing.game.display
    assert display is not None
    assert (display.down, display.to_go) == (4, 5)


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


def test_flag_ends_when_the_teams_line_up_though_no_scoreboard_came(showing: Showing):
    """The down after the penalty is not known then."""
    showing.game.situation.down, showing.game.situation.to_go = 3, 7
    showing.show("penalty_choice", "gameplay")
    came_up = showing.now
    for after, expected in ((MISSED_AFTER, "FLAG"), (MISSED_AFTER + 0.01, "")):
        showing.now = came_up + after - CLIP_FRAME
        showing.show("gameplay")
        display = showing.game.display
        assert display is not None and display.down_text == expected


def motley(showing: Showing, later: Later, *pages: str) -> Penalty | None:
    """Show a penalty and then these pages, and only then read it; return what shows."""
    showing.game.away_name.settle("New York")
    showing.game.home_name.settle("Jacksonville")
    showing.show("penalty_choice", *pages)
    later.finish()
    display = showing.game.display
    assert display is not None
    return display.penalty


def test_the_next_pictures_do_not_wait_for_a_penalty(showing: Showing, later: Later):
    """It shows once it is read, also if the referee is gone by then."""
    penalty = motley(showing, later, "penalty_choice", "blank", "gameplay")
    assert penalty is not None and penalty.name == "Holding"


def test_a_penalty_that_comes_after_its_flag_is_too_late(
    showing: Showing, later: Later
):
    assert motley(showing, later, "timeouts_3_1") is None


def test_a_penalty_that_comes_after_the_next_one_does_not_count(
    showing: Showing, later: Later
):
    showing.game.away_name.settle("New York")
    showing.game.home_name.settle("Jacksonville")
    showing.show("penalty_choice", "gameplay", "referee")
    later.finish()
    display = showing.game.display
    assert display is not None and display.penalty is not None
    assert display.penalty.last_name in ("", "Smith")


def test_a_penalty_is_looked_at_again_until_all_is_known(
    showing: Showing, later: Later
):
    """Also in a window that stands still, which sends no other picture."""
    penalty = motley(showing, later, "penalty_choice")
    while later.count:
        later.finish()
    display = showing.game.display
    assert penalty is not None and display is not None
    assert display.penalty == Penalty("Holding", True, "Parnell", "Motley", "CB", 20)


def test_flag_goes_at_halftime(showing: Showing):
    showing.show("penalty_choice", "blank")
    assert has_flag(showing)
    showing.show("halftime")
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
        "look",
        lambda _, __, picture: seen.append(picture.stretch),
    )
    showing.show("penalty_choice", "play_report", "gameplay", "penalty_choice")
    assert seen[0] == 1
    # 48W4 is half a percent wider than high.
    assert 1.003 < seen[-1] < 1.008
