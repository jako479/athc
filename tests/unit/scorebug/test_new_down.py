"""The new down shows with the results of the play, before the scoreboard has it."""

from collections.abc import Callable
from dataclasses import replace

import pytest

from athc.scorebug.display import GOAL, Play
from athc.scorebug.picture import Image
from athc.scorebug.video import reader, situation
from athc.scorebug.video.play_results import (
    Kick,
    NewDown,
    ResultsReader,
    Touchdown,
)
from tests.unit.scorebug.test_reader import shown_by
from tests.unit.scorebug.test_snap import Showing, is_hidden, showing

__all__ = ["showing"]  # fixtures
BRONCOS_AT_VIKINGS = "Denver", "Minnesota"
GIANTS_AT_JAGUARS = "New York N", "Jacksonville"
# The results on real frames: the teams of their game, and the down and the team with the
# ball that they tell. True is the visitors.
TOLD = {
    "results_goal": (GIANTS_AT_JAGUARS, 1, GOAL, True),
    "results_after_penalty": (GIANTS_AT_JAGUARS, 1, 10, False),
}


def set_up(showing: Showing, teams: tuple[str, str], away_has_ball: bool) -> None:
    """Start a play of a game: its teams, who has the ball, and a down to tell apart."""
    showing.game.away_name.settle(teams[0])
    showing.game.home_name.settle(teams[1])
    known = showing.game.situation
    known.down, known.to_go, known.away_has_ball = 3, 7, away_has_ball


def down_of(showing: Showing) -> tuple[int | None, int | None, bool | None]:
    """Return what shows of the down: also who has the ball."""
    display = shown_by(showing.game)
    return display.down, display.to_go, display.away_has_ball


type Told = NewDown | Kick | Touchdown | None


class Results:
    """In place of reading the results: a test says what each text tells. The last one
    stays. Every look finds a new text."""

    def __init__(self, monkeypatch, *says: Told) -> None:
        self.says: list[Told] = list(says)
        self.looks = 0
        monkeypatch.setattr(reader.ResultsReader, "look", self._look)
        monkeypatch.setattr(reader.ResultsReader, "read", self._read)

    def _look(self, frame: Image, _picture: object) -> Image:
        self.looks += 1
        return frame

    def _read(self, _text: Image) -> Told:
        return self.says.pop(0) if len(self.says) > 1 else self.says[0]


class Later:
    """In place of the background: what is read there is done when the test says so."""

    def __init__(self) -> None:
        self._jobs: list[Callable[[], None]] = []

    def start[T](self, read: Callable[[], T], take: Callable[[T], None]) -> None:
        self._jobs.append(lambda: take(read()))

    @property
    def count(self) -> int:
        return len(self._jobs)

    def finish(self) -> None:
        jobs, self._jobs = self._jobs, []
        for job in jobs:
            job()


@pytest.fixture
def later(showing: Showing) -> Later:
    later = showing.game.background = Later()
    return later


@pytest.mark.parametrize("name", TOLD)
def test_the_new_down_shows_with_the_first_frame_that_says_it(showing: Showing, name):
    teams, down, to_go, away_has_ball = TOLD[name]
    set_up(showing, teams, not away_has_ball)
    showing.show(name)
    assert down_of(showing) == (down, to_go, away_has_ball)


def test_from_flag_it_goes_straight_to_the_new_down(showing: Showing):
    set_up(showing, GIANTS_AT_JAGUARS, False)
    texts = []
    for name in ("penalty_choice", "blank", *["results_after_penalty"] * 3):
        showing.show(name)
        texts.append(shown_by(showing.game).down_text)
    assert texts == ["FLAG", "FLAG", "1st & 10", "1st & 10", "1st & 10"]


def test_after_a_kickoff_it_is_an_ordinary_down_again(showing: Showing, later: Later):
    set_up(showing, BRONCOS_AT_VIKINGS, False)
    showing.show("kickoff_7_6", "blank")
    showing.game.away_name.settle("Denver")
    showing.game.home_name.settle("Minnesota")
    showing.show("results_kickoff")
    before = shown_by(showing.game)
    assert (before.play, before.down) == (Play.KICKOFF, None)
    later.finish()
    after = shown_by(showing.game)
    assert (after.play, after.down_text) == (Play.NORMAL, "1st & 10")
    # Nothing else changed: neither clock, nor the score.
    assert after == replace(
        before, play=Play.NORMAL, down=1, to_go=10, away_has_ball=True
    )


def test_results_without_a_down_change_nothing(showing: Showing, monkeypatch):
    Results(monkeypatch, None)
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    showing.show("referee_arm_up", *["play_report"] * 8)
    assert down_of(showing) == (3, 7, True)
    showing.show("penalty_choice", *["play_report"] * 8)
    assert shown_by(showing.game).down_text == "FLAG"


@pytest.mark.parametrize(
    ("name", "is_early"),
    [
        ("results_touchdown", True),
        ("results_field_goal", True),
        ("results_punt", False),
        ("play_report", False),
    ],
)
def test_knows_until_the_next_snap_that_the_clock_stopped_early(
    showing: Showing, name, is_early
):
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    showing.show(name, "blank", "one_frame_7_0")
    assert showing.game.clock_stopped_early is is_early
    showing.show("field_clock_7_02", showing.playing)
    assert showing.game.clock_stopped_early is False


@pytest.mark.parametrize("teams", [("New York N", "New York A")], ids=["one city"])
def test_a_first_down_whose_team_cannot_be_told_changes_nothing(
    showing: Showing, teams
):
    set_up(showing, teams, False)
    showing.show("penalty_choice", *["results_goal"] * 8)
    display = shown_by(showing.game)
    assert display.flag
    assert (display.down, display.to_go, display.away_has_ball) == (3, 7, False)


def test_results_for_a_single_frame_are_enough(showing: Showing):
    """After a punt they can be gone that soon."""
    set_up(showing, BRONCOS_AT_VIKINGS, False)
    showing.show("results_punt", "blank", "gameplay")
    assert down_of(showing) == (1, 10, True)


def test_the_team_counts_and_not_how_its_city_was_read(showing: Showing, monkeypatch):
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    Results(monkeypatch, NewDown(1, 10, "Minneenta"))
    showing.show("play_report")
    assert down_of(showing) == (1, 10, False)


def test_a_down_that_gets_clear_late_is_told(showing: Showing, monkeypatch):
    """As when the mouse pointer lay on it."""
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    Results(monkeypatch, *[None] * 50, NewDown(2, 5))
    showing.show(*["play_report"] * 50)
    assert down_of(showing) == (3, 7, True)
    showing.show("play_report")
    assert down_of(showing) == (2, 5, True)


def test_after_a_scoreboard_a_report_is_a_new_one(showing: Showing, monkeypatch):
    """Also if the browser skipped the field in between."""
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    results = Results(monkeypatch, NewDown(2, 5))
    showing.show("play_report")
    results.says = [NewDown(3, 1)]
    showing.show("timeouts_3_1")
    assert down_of(showing)[:2] != (3, 1)
    showing.show("play_report")
    assert down_of(showing)[:2] == (3, 1)


def test_what_was_out_of_sight_comes_back_with_a_new_report(showing: Showing):
    """As after another tab, or with a game from before."""
    set_up(showing, BRONCOS_AT_VIKINGS, False)
    showing.show("results_called_back")
    assert down_of(showing) == (4, 20, False)
    showing.game.look_away()
    showing.show("results_punt")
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


@pytest.mark.parametrize("board", ["unread_down_28_14"])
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
    # As after a time-out: no play was run since.
    showing.show("gameplay", "referee_on_black", board)
    assert down_of(showing)[:2] == (1, 10)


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


def test_a_scoreboard_after_a_time_out_keeps_the_down_if_its_own_is_not_clear(
    showing: Showing,
):
    """The first scoreboard had it, and there were no results."""
    showing.show("timeouts_3_1")
    assert down_of(showing)[:2] == (1, 10)
    showing.show("referee_on_black", "blank", "unread_down_28_14")
    assert down_of(showing)[:2] == (1, 10)


@pytest.mark.parametrize("board", ["timeouts_3_1", "unread_down_28_14"])
def test_a_scoreboard_whose_ball_is_not_clear_keeps_the_team(
    showing: Showing, monkeypatch, board
):
    """Whether its down is clear or not."""
    showing.show("timeouts_3_1")
    assert down_of(showing) == (1, 10, False)
    monkeypatch.setattr(situation, "match_ball", lambda _: (0.0, 0.0))
    showing.show("referee_on_black", "blank", board)
    assert down_of(showing) == (1, 10, False)


@pytest.mark.parametrize("name", ["play_report", "penalty_choice"])
def test_a_down_from_before_a_play_or_a_penalty_is_not_kept(
    showing: Showing, monkeypatch, name
):
    Results(monkeypatch, None)
    showing.show("timeouts_3_1", name, "unread_down_28_14")
    assert down_of(showing)[:2] == (None, None)


def test_the_next_pictures_do_not_wait_for_the_results(showing: Showing, later: Later):
    set_up(showing, BRONCOS_AT_VIKINGS, False)
    showing.show("results_punt", "results_punt", "blank", "gameplay")
    assert down_of(showing) == (3, 7, False)
    # While a text is being read no other look comes.
    assert later.count == 1
    later.finish()
    assert down_of(showing) == (1, 10, True)


@pytest.mark.parametrize(
    ("board", "text"), [("timeouts_3_1", "1st & 10"), ("kickoff_7_6", "")]
)
def test_results_that_come_after_the_scoreboard_are_too_late(
    showing: Showing, later: Later, board, text
):
    set_up(showing, BRONCOS_AT_VIKINGS, False)
    showing.show("results_called_back", board)
    later.finish()
    assert shown_by(showing.game).down_text == text
    showing.show("gameplay")
    assert shown_by(showing.game).down_text == text


def test_results_still_count_after_a_scoreboard_whose_down_is_not_clear(
    showing: Showing, later: Later
):
    set_up(showing, BRONCOS_AT_VIKINGS, False)
    showing.show("results_called_back", "unread_down_28_14")
    assert down_of(showing)[:2] == (None, None)
    later.finish()
    assert down_of(showing)[:2] == (4, 20)
    # The same scoreboard is read again.
    image = showing.load("unread_down_28_14")
    image[250, 5] += 1
    showing.show(image)
    assert down_of(showing)[:2] == (4, 20)


@pytest.mark.parametrize("is_back", [False, True])
def test_results_that_come_after_the_snap_are_too_late(
    showing: Showing, later: Later, is_back
):
    """Unless it was none, and the clock is back on the field."""
    set_up(showing, BRONCOS_AT_VIKINGS, False)
    showing.show("results_punt", "gameplay", showing.playing)
    assert showing.game.after_snap
    if is_back:
        showing.show("gameplay")
    later.finish()
    assert down_of(showing) == ((1, 10, True) if is_back else (3, 7, False))


def test_only_the_last_results_count(showing: Showing, later: Later, monkeypatch):
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    Results(monkeypatch, NewDown(2, 5), None)
    showing.show("play_report", "gameplay", "play_report")
    assert later.count == 2
    later.finish()
    assert down_of(showing) == (3, 7, True)


def test_a_text_that_told_nothing_makes_room_for_the_next_look(
    showing: Showing, later: Later, monkeypatch
):
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    Results(monkeypatch, None, NewDown(2, 5))
    for expected in (7, 5):
        showing.show("play_report")
        later.finish()
        assert down_of(showing)[1] == expected


def test_what_came_while_a_text_was_read_is_looked_at_after_it(
    showing: Showing, later: Later, monkeypatch
):
    """A window that stands still sends no other picture."""
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    results = Results(monkeypatch, None, NewDown(2, 5))
    showing.show(*["play_report"] * 3)
    assert results.looks == 1
    later.finish()
    assert results.looks == 2
    later.finish()
    assert down_of(showing) == (2, 5, True)
    assert later.count == 0


def test_nothing_is_looked_at_again_once_the_results_are_gone(
    showing: Showing, later: Later, monkeypatch
):
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    results = Results(monkeypatch, None, NewDown(2, 5))
    showing.show("play_report", "play_report", "gameplay")
    later.finish()
    assert (results.looks, later.count) == (1, 0)


def points_of(showing: Showing) -> tuple[int, int]:
    """Return the points of the visitors and of the home team as they show."""
    display = shown_by(showing.game)
    return display.away_points, display.home_points


def test_a_good_field_goal_counts_with_the_results(showing: Showing):
    set_up(showing, BRONCOS_AT_VIKINGS, False)
    away, home = points_of(showing)
    left = showing.game.seconds_left
    showing.show("results_field_goal")
    assert points_of(showing) == (away, home + 3)
    display = shown_by(showing.game)
    # The kickoff is next, and the team that scored kicks.
    assert (display.play, display.down_text) == (Play.KICKOFF, "")
    assert display.away_has_ball is False
    assert showing.game.clock.watches_for_kick
    assert display.seconds_left == left
    # The same results are up for more than one picture.
    showing.show(*["results_field_goal"] * 3)
    assert points_of(showing) == (away, home + 3)


def test_a_touchdown_counts_with_the_results(showing: Showing):
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    away, home = points_of(showing)
    left = showing.game.seconds_left
    # The same results are up for more than one picture.
    showing.show("penalty_choice", *["results_touchdown"] * 3)
    assert points_of(showing) == (away + 6, home)
    display = shown_by(showing.game)
    # The extra point is next.
    assert (display.play, display.down_text) == (Play.EXTRA_POINT, "")
    assert display.away_has_ball is True
    assert display.seconds_left == left


@pytest.mark.parametrize(("city", "gains"), [("Denver", (6, 0)), ("Minnesota", (0, 6))])
def test_a_touchdown_goes_to_the_team_that_scored(
    showing: Showing, monkeypatch, city, gains
):
    """Also if the other one had the ball, as with an interception."""
    Results(monkeypatch, Touchdown(city))
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    away, home = points_of(showing)
    showing.show("play_report")
    assert points_of(showing) == (away + gains[0], home + gains[1])
    assert down_of(showing)[2] is (city == "Denver")


def test_a_touchdown_whose_team_cannot_be_told_gives_no_points(
    showing: Showing, monkeypatch
):
    Results(monkeypatch, Touchdown("New York"))
    set_up(showing, ("New York N", "New York A"), True)
    before = points_of(showing)
    showing.show(*["play_report"] * 3)
    assert points_of(showing) == before


def test_a_touchdown_and_its_extra_point_need_no_scoreboard(
    showing: Showing, monkeypatch
):
    Results(monkeypatch, Touchdown("Denver"), Kick(1, "Denver"))
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    away, home = points_of(showing)
    showing.show("play_report", "gameplay", "play_report")
    assert points_of(showing) == (away + 7, home)


def test_a_touchdown_counts_once(showing: Showing, later: Later, monkeypatch):
    """Not again when its results come up again, or after its scoreboard."""
    Results(monkeypatch, Touchdown("Denver"))
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    away, home = points_of(showing)
    for _ in range(2):
        showing.show("play_report", "gameplay")
        later.finish()
        assert points_of(showing) == (away + 6, home)
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    showing.show("play_report", "try_kicks_13_6")
    later.finish()
    assert points_of(showing) == (13, 6)


@pytest.mark.parametrize(("city", "gains"), [("Denver", (1, 0)), ("Minnesota", (0, 1))])
def test_an_extra_point_goes_to_the_team_that_kicked(
    showing: Showing, monkeypatch, city, gains
):
    Results(monkeypatch, Kick(1, city))
    showing.show("try_kicks_13_6", "gameplay", "try_kicks_13_6")
    assert showing.game.play is Play.EXTRA_POINT
    set_up(showing, BRONCOS_AT_VIKINGS, False)
    away, home = points_of(showing)
    showing.show("play_report")
    assert points_of(showing) == (away + gains[0], home + gains[1])


def test_a_kick_whose_team_cannot_be_told_gives_no_points(
    showing: Showing, monkeypatch
):
    Results(monkeypatch, Kick(3, "Chicago"))
    set_up(showing, BRONCOS_AT_VIKINGS, False)
    before = points_of(showing)
    showing.show(*["play_report"] * 3)
    assert points_of(showing) == before
    assert down_of(showing) == (3, 7, False)


def test_an_extra_point_needs_its_touchdown(showing: Showing, monkeypatch):
    """Where the scoreboard after the touchdown was missed its six points are, too."""
    Results(monkeypatch, Kick(1, "Denver"))
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    assert showing.game.play is Play.NORMAL
    before = points_of(showing)
    showing.show("play_report")
    assert points_of(showing) == before
    display = shown_by(showing.game)
    assert (display.play, display.down_text) == (Play.KICKOFF, "")


@pytest.mark.parametrize("between", ["gameplay", "kickoff_7_6"])
def test_a_kick_counts_once_though_the_video_is_wound_back_to_it(
    showing: Showing, monkeypatch, between
):
    """Also after the scoreboard of the kickoff."""
    Results(monkeypatch, Kick(3, "Denver"))
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    away, home = points_of(showing)
    showing.show("play_report")
    assert points_of(showing) == (away + 3, home)
    showing.show(between)
    before = points_of(showing)
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    showing.show("play_report")
    assert points_of(showing) == before


@pytest.mark.parametrize("board", ["timeouts_3_1", "unread_down_28_14"])
def test_a_kick_that_the_scoreboard_had_already_gives_nothing_more(
    showing: Showing, later: Later, monkeypatch, board
):
    """Also if its down is not clear: its score is."""
    Results(monkeypatch, Kick(3, "Denver"))
    set_up(showing, BRONCOS_AT_VIKINGS, True)
    showing.show("play_report", board)
    before = points_of(showing)
    later.finish()
    assert points_of(showing) == before
