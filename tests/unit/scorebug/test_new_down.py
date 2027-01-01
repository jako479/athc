"""The new down shows with the results of the play, before the scoreboard has it."""

from dataclasses import replace

import pytest

from athc.scorebug.display import GOAL, Play
from athc.scorebug.picture import Image
from athc.scorebug.video import reader
from athc.scorebug.video.play_results import NewDown, ResultsReader
from tests.unit.scorebug.test_reader import shown_by
from tests.unit.scorebug.test_snap import Showing, is_hidden, showing

__all__ = ["showing"]  # fixtures

BRONCOS_AT_VIKINGS = "Denver", "Minnesota"
GIANTS_AT_JAGUARS = "New York N", "Jacksonville"
# The results on real frames: the teams of their game, and the down and the team with the
# ball that they tell. True is the visitors.
TOLD = {
    "results_interception": (BRONCOS_AT_VIKINGS, 1, 10, True),
    "results_punt": (BRONCOS_AT_VIKINGS, 1, 10, True),
    "results_kickoff": (BRONCOS_AT_VIKINGS, 1, 10, True),
    "results_goal": (GIANTS_AT_JAGUARS, 1, GOAL, True),
    "results_after_penalty": (GIANTS_AT_JAGUARS, 1, 10, False),
}


def set_up(showing: Showing, teams: tuple[str, str], away_has_ball: bool) -> None:
    """Start a play of a game: its teams, who has the ball, and a down to tell apart."""
    showing.game.away_name.settle(teams[0])
    showing.game.home_name.settle(teams[1])
    situation = showing.game.situation
    situation.down, situation.to_go = 3, 7
    situation.away_has_ball = away_has_ball


def down_of(showing: Showing) -> tuple[int | None, int | None, bool | None]:
    """Return what shows of the down: also who has the ball."""
    display = shown_by(showing.game)
    return display.down, display.to_go, display.away_has_ball


class Results:
    """In place of reading the results: a test says what each look at them tells. The
    last one stays."""

    def __init__(self, monkeypatch, *says: NewDown | None) -> None:
        self.says: list[NewDown | None] = list(says)
        self.looks = 0
        monkeypatch.setattr(reader.ResultsReader, "read", self._read)

    def _read(self, _frame: Image, _picture: object) -> NewDown | None:
        self.looks += 1
        return self.says.pop(0) if len(self.says) > 1 else self.says[0]


@pytest.mark.parametrize("name", TOLD)
def test_the_new_down_shows_with_the_second_frame_that_says_it(showing: Showing, name):
    teams, down, to_go, away_has_ball = TOLD[name]
    set_up(showing, teams, not away_has_ball)
    showing.show(name)
    assert down_of(showing) == (3, 7, not away_has_ball)
    showing.show(name)
    assert down_of(showing) == (down, to_go, away_has_ball)


@pytest.mark.parametrize("away_has_ball", [True, False])
def test_a_down_without_a_team_leaves_the_ball(showing: Showing, away_has_ball):
    set_up(showing, BRONCOS_AT_VIKINGS, away_has_ball)
    showing.show(*["results_called_back"] * 2)
    assert down_of(showing) == (4, 20, away_has_ball)


def test_from_flag_it_goes_straight_to_the_new_down(showing: Showing):
    set_up(showing, GIANTS_AT_JAGUARS, False)
    texts = []
    for name in ("penalty_choice", "blank", *["results_after_penalty"] * 3):
        showing.show(name)
        texts.append(shown_by(showing.game).down_text)
    assert texts == ["FLAG", "FLAG", "FLAG", "1st & 10", "1st & 10"]


def test_after_a_kickoff_it_is_an_ordinary_down_again(showing: Showing):
    set_up(showing, BRONCOS_AT_VIKINGS, False)
    showing.show("kickoff_7_6", "blank")
    showing.game.away_name.settle("Denver")
    showing.game.home_name.settle("Minnesota")
    assert showing.game.play is Play.KICKOFF
    showing.show("results_kickoff")
    before = shown_by(showing.game)
    assert (before.play, before.down) == (Play.KICKOFF, None)
    showing.show("results_kickoff")
    after = shown_by(showing.game)
    assert (after.play, after.down_text) == (Play.NORMAL, "1st & 10")
    # Nothing else changed: neither clock, nor the score.
    assert after == replace(
        before, play=Play.NORMAL, down=1, to_go=10, away_has_ball=True
    )


def test_after_a_two_point_play_it_is_an_ordinary_down_again(
    showing: Showing, monkeypatch
):
    Results(monkeypatch, NewDown(2, 5))
    showing.show("two_point_18_12", "blank")
    assert showing.game.play is Play.TWO_POINT
    showing.show(*["play_report"] * 2)
    assert showing.game.play is Play.NORMAL
    assert shown_by(showing.game).down_text == "2nd & 5"


@pytest.mark.parametrize("name", ["results_touchdown", "results_field_goal"])
def test_results_without_a_down_change_nothing(showing: Showing, name):
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    showing.show("referee_arm_up", *[name] * 8)
    assert down_of(showing) == (3, 7, True)
    showing.show("penalty_choice", *[name] * 8)
    assert shown_by(showing.game).down_text == "FLAG"


@pytest.mark.parametrize(
    "teams",
    [("New York N", "New York A"), ("Chicago", "Dallas")],
    ids=["one city", "others"],
)
def test_a_first_down_whose_team_cannot_be_told_changes_nothing(
    showing: Showing, teams
):
    set_up(showing, teams, False)
    showing.show("penalty_choice", *["results_goal"] * 8)
    display = shown_by(showing.game)
    assert display.flag
    assert (display.down, display.to_go, display.away_has_ball) == (3, 7, False)


@pytest.mark.parametrize("name", ["results_punt", "results_called_back"])
def test_results_for_a_single_frame_change_nothing(showing: Showing, name):
    set_up(showing, BRONCOS_AT_VIKINGS, False)
    for _ in range(3):
        showing.show(name, "blank")
    assert down_of(showing) == (3, 7, False)


def test_two_looks_in_a_row_must_agree(showing: Showing, monkeypatch):
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    says = NewDown(2, 5), NewDown(2, 3), None, NewDown(2, 3), NewDown(2, 3)
    Results(monkeypatch, *says)
    for expected in (7, 7, 7, 7, 3):
        showing.show("play_report")
        assert down_of(showing)[1] == expected


def test_the_team_counts_and_not_how_its_city_was_read(showing: Showing, monkeypatch):
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    Results(monkeypatch, NewDown(1, 10, "Minnesota"), NewDown(1, 10, "Minneenta"))
    showing.show(*["play_report"] * 2)
    assert down_of(showing) == (1, 10, False)


def test_a_down_that_gets_clear_late_is_told(showing: Showing, monkeypatch):
    """As when the mouse pointer lay on it. Looking at a still text costs nothing."""
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    Results(monkeypatch, *[None] * 50, NewDown(2, 5))
    showing.show(*["play_report"] * 51)
    assert down_of(showing) == (3, 7, True)
    showing.show("play_report")
    assert down_of(showing) == (2, 5, True)


def test_a_report_that_was_told_is_not_looked_at_again(showing: Showing, monkeypatch):
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    results = Results(monkeypatch, NewDown(2, 5))
    showing.show(*["play_report"] * 5)
    assert results.looks == 2


def test_after_a_scoreboard_a_report_is_a_new_one(showing: Showing, monkeypatch):
    """Also if the browser skipped the field in between."""
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    results = Results(monkeypatch, NewDown(2, 5))
    showing.show(*["play_report"] * 2)
    results.says = [NewDown(3, 1)]
    showing.show("timeouts_3_1", "play_report")
    assert down_of(showing)[:2] != (3, 1)
    showing.show("play_report")
    assert down_of(showing)[:2] == (3, 1)


def test_what_was_out_of_sight_comes_back_with_a_new_report(showing: Showing):
    """As after another tab, or with a game from before."""
    set_up(showing, BRONCOS_AT_VIKINGS, False)
    showing.show(*["results_called_back"] * 2)
    assert down_of(showing) == (4, 20, False)
    showing.game.look_away()
    showing.show(*["results_punt"] * 2)
    assert down_of(showing) == (1, 10, True)


def test_each_report_has_six_reads(showing: Showing, monkeypatch):
    made = []

    class Counted(ResultsReader):
        def __init__(self) -> None:
            super().__init__()
            made.append(self)

    monkeypatch.setattr(reader, "ResultsReader", Counted)
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    showing.show(*["play_report"] * 3, "gameplay", *["play_report"] * 3)
    assert len(made) == 2


def test_before_a_score_is_known_no_results_are_read(frame, monkeypatch):
    """They may be of a game that was just quit."""
    results = Results(monkeypatch, NewDown(2, 5))
    game = reader.GameReader()
    for _ in range(3):
        game.read(frame("play_report"), reader.Picture(0, 0, 1))
    assert results.looks == 0
    assert game.situation.down is None


@pytest.mark.parametrize(
    ("board", "text", "away_has_ball"),
    # The last one is a kickoff, which has no down.
    [
        ("timeouts_3_1", "1st & 10", False),
        ("goal_to_go", "1st & Goal", True),
        ("kickoff_7_6", "", False),
    ],
)
def test_the_next_scoreboard_has_the_last_word(
    showing: Showing, board, text, away_has_ball
):
    set_up(showing, BRONCOS_AT_VIKINGS, not away_has_ball)
    showing.show(*["results_called_back"] * 2)
    assert down_of(showing) == (4, 20, not away_has_ball)
    showing.show(board)
    display = shown_by(showing.game)
    assert (display.down_text, display.away_has_ball) == (text, away_has_ball)


@pytest.mark.parametrize("board", ["unread_down_28_14", "unread_down_0_0"])
def test_a_scoreboard_whose_down_is_not_clear_keeps_that_of_the_results(
    showing: Showing, board
):
    """The first frame of a scoreboard is often like that."""
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    showing.show(*["results_punt"] * 2, "blank")
    for _ in range(3):
        image = showing.load(board)
        showing.show(image)
        assert showing.game.scoreboard_rendered
        assert down_of(showing)[:2] == (1, 10)
        # It changes a little, so it is read again.
        image[250, 5] += 1
        showing.show(image)
        assert down_of(showing)[:2] == (1, 10)
    # The next scoreboard has no results before it.
    showing.show("gameplay", board)
    assert down_of(showing)[:2] == (None, None)


def test_a_snap_forgets_what_the_results_said(showing: Showing):
    """The scoreboard in between was missed, and the next results told no down."""
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    showing.show(*["results_punt"] * 2, "gameplay", showing.playing)
    assert showing.game.after_snap
    showing.show("unread_down_28_14")
    assert down_of(showing)[:2] == (None, None)


def test_no_snap_brings_back_what_the_results_said(showing: Showing):
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    showing.show(*["results_punt"] * 2, "gameplay", showing.playing, "gameplay")
    assert not showing.game.after_snap
    showing.show("unread_down_28_14")
    assert down_of(showing)[:2] == (1, 10)


def test_hidden_at_the_snap_it_is_back_with_the_new_down(showing: Showing):
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    showing.show("gameplay", showing.playing)
    assert is_hidden(showing.game)
    showing.show(*["results_called_back"] * 2)
    assert not is_hidden(showing.game)
    assert shown_by(showing.game).down_text == "4th & 20"
