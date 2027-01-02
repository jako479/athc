"""What the log hears of a game: nothing of a play that is read well, and each thing that
was missed, could not be read or was wrong."""

from types import SimpleNamespace

import pytest

from athc.scorebug.display import GOAL, OVERTIME, Penalty, Play
from athc.scorebug.video.mishaps import CLOCK_MAY_BE_OFF, BoardRead, Mishaps, Moment
from athc.scorebug.video.reader import GameReader
from athc.scorebug.video.scoreboard import Score
from athc.scorebug.video.situation import Situation, SituationTracker
from tests.unit.scorebug.conftest import without_totals
from tests.unit.scorebug.test_snap import Showing, showing

__all__ = ["showing"]  # a fixture


BEFORE = Score(7, 3)
OUT_OF_SYNC = "Clock out of sync on 1st & 10"


class Game:
    """A game as its reader knows it, whose screens a test puts up one by one."""

    def __init__(self) -> None:
        self.said: list[str] = []
        self.mishaps = Mishaps(lambda at, text: self.said.append(f"{at} {text}"))
        self.second = 100
        self.away_name = SimpleNamespace(name="Miami")
        self.home_name = SimpleNamespace(name="Cincinnati")
        self.score = SimpleNamespace(score=Score(7, 3))
        self.situation = SituationTracker(2, 600, 3, 3, 1, 10, True)
        self.play = Play.NORMAL
        self.known_penalty: Penalty | None = None
        self.reads_penalty = self.results_told = self.results_read = False
        self.plays = 0
        self.clock_stopped_early = False
        self.clear()

    @property
    def seconds_left(self) -> int | None:
        return self.situation.seconds_left

    def clear(self) -> None:
        self.on_scoreboard = self.is_tossed = False
        self.report_shows = self.penalty_shows = False
        self.board_read: BoardRead | None = None
        self.field_clocks: tuple[int | None, int] | None = None

    def look(self) -> None:
        self.second += 1
        self.mishaps.look(self, self.second)  # type: ignore

    def field(self, *clock: int) -> None:
        """Show the field, with this time on its clock; ours says the same then."""
        self.clear()
        if clock:
            self.field_clocks = self.situation.seconds_left, clock[0]
            self.situation.update_clock(clock[0])
        self.look()

    def snap(self) -> None:
        self.clear()
        self.plays += 1
        self.look()

    def take_back(self) -> None:
        """Show the field again: it was no snap."""
        self.clear()
        self.plays -= 1
        self.look()

    def report(self, *told: int, is_read: bool = True) -> None:
        """Show the results of the play, with the new down that they tell."""
        self.report_shows, self.results_read = True, is_read
        if told:
            self.situation.down, self.situation.to_go = told
            self.results_told = True
        self.look()

    def board(self, read: Situation | None = None, score=BEFORE, has_down=True):
        """Show a score screen; what is clear on it is known then, as in the reader."""
        if read is None:
            now = self.situation
            read = Situation(
                now.quarter, now.seconds_left, 3, 3, now.down, now.to_go, True
            )
        self.clear()
        self.on_scoreboard, self.board_read = True, BoardRead(score, read, has_down)
        if score is None:
            self.situation.update_clear(read)
        else:
            self.situation.update(read)
        self.score.score = score or self.score.score
        self.results_told = False
        self.look()

    def play_one(self, *told: int) -> None:
        self.field()
        self.snap()
        self.report(*told)


@pytest.fixture
def game():
    game = Game()
    game.field()
    game.board()
    game.field()
    return game


def test_a_game_that_is_read_well_tells_nothing(game):
    for told in ((2, 7), (3, 2), (1, 10)):
        game.play_one(*told)
        game.board()
    # A touchdown tells no down, and its points come with the scoreboard.
    game.play_one()
    game.play = Play.EXTRA_POINT
    game.board(Situation(2, 600, 3, 3, None, None, True), Score(13, 3), has_down=False)
    # A kick tells its point, and the kickoff has a scoreboard of its own.
    game.field()
    game.snap()
    game.score.score = Score(14, 3)
    game.report()
    game.play = Play.KICKOFF
    game.board(Situation(2, 600, 3, 3, None, None, True), Score(14, 3), has_down=False)
    game.field()
    assert game.said == []


def test_a_play_without_a_scoreboard(game):
    game.play_one(2, 7)
    game.field()
    game.snap()
    at = game.second
    assert game.said == []  # it may be none
    game.report(3, 2)
    assert game.said == [f"[1:{at - 60}] Q2 10:00 Failed to find scoreboard"]


def test_what_was_no_snap_needs_no_scoreboard(game):
    game.play_one(2, 7)
    game.board()
    game.snap()
    game.take_back()  # the clock is back: something only lay over it
    game.snap()
    game.report(3, 2)
    game.field()
    game.snap()
    game.take_back()
    game.board()
    assert game.said == []


def test_a_kickoff_after_a_coin_toss_needs_one_too(game):
    game.play_one(2, 7)
    game.board()
    game.clear()
    game.is_tossed, game.play = True, Play.KICKOFF
    game.look()
    game.snap()
    game.report()
    assert [line.split(" ", 3)[3] for line in game.said] == [
        "Failed to find scoreboard"
    ]


def test_a_scoreboard_that_was_never_clear(game):
    game.play_one(2, 7)
    at = game.second + 1
    game.board(Situation(), score=None)
    game.board(Situation(2, None, None, None, None, None, None), score=None)
    assert game.said == []  # it can still get clear
    game.field()
    assert game.said == [
        f"[1:{at - 60}] Q2 10:00 Failed to read scoreboard: score, clock, down, possession"
    ]


def test_what_gets_clear_in_time_was_read(game):
    game.board(Situation(), score=None)
    game.board()
    game.board(Situation(), score=None)
    # A kickoff has no down to read.
    game.field()
    game.board(Situation(2, 600, 3, 3, None, None, True), has_down=False)
    game.field()
    assert game.said == []


@pytest.mark.parametrize(("is_read", "count"), [(False, 1), (True, 0)])
def test_results_that_could_not_be_read(game, is_read, count):
    game.field()
    game.snap()
    at = game.second + 1
    game.report(is_read=is_read)
    game.board(Situation(2, 600, 3, 3, 2, 7, True))
    game.field()
    line = f"[1:{at - 60}] Q2 10:00 Failed to read play results: down"
    assert game.said == [line] * count


def test_results_without_a_down_are_no_mistake(game):
    game.field()
    game.snap()
    game.report(is_read=False)
    game.board(Situation(2, 600, 3, 3, None, None, True), Score(13, 3), has_down=False)
    game.field()
    assert game.said == []


def test_results_that_tell_no_down_are_no_mistake(game):
    # A field goal that is missed.
    game.play_one()
    game.clock_stopped_early, game.results_read = True, False
    game.board(Situation(2, 590, 3, 3, 1, 10, False))
    game.field()
    assert game.said == []
    # And before the first scoreboard nothing is read at all.
    fresh = Game()
    fresh.report(is_read=False)
    fresh.board()
    fresh.field()
    assert fresh.said == []


def test_a_penalty_that_could_not_be_read(game):
    for known, lines in ((Penalty("Holding"), 0), (None, 1)):
        game.clear()
        game.penalty_shows, game.reads_penalty, game.known_penalty = True, True, known
        game.look()
        at = game.second if known is None else 0
        game.field()
        assert game.said == []  # it is still being read
        game.reads_penalty = False
        game.field()
        assert len(game.said) == lines
    assert game.said == [f"[1:{at - 60}] Q2 10:00 Failed to read penalty"]


@pytest.mark.parametrize(
    ("ours", "quarter", "seconds_left", "line"),
    [
        ((2, 600), 2, 600 - CLOCK_MAY_BE_OFF, None),
        ((2, 600), 2, 600 + CLOCK_MAY_BE_OFF, None),
        ((2, 600), 2, 595, f"{OUT_OF_SYNC}: 10:00, should be 9:55"),
        ((2, 600), 2, 605, f"{OUT_OF_SYNC}: 10:00, should be 10:05"),
        ((1, 0), 2, 900, None),
        ((1, 3), 2, 900, "Wrong quarter: Q1, should be Q2"),
        ((1, 0), 2, 880, "Wrong quarter: Q1, should be Q2"),
        ((1, 0), 3, 900, "Wrong quarter: Q1, should be Q3"),
        ((4, 0), OVERTIME, 800, "Wrong quarter: Q4, should be OT"),
        ((0, 900), 1, 900, None),
    ],
)
def test_a_quarter_or_a_clock_that_was_wrong(game, ours, quarter, seconds_left, line):
    game.situation.quarter, game.situation.seconds_left = ours
    game.field()
    game.board(Situation(quarter, seconds_left, 3, 3, 1, 10, True))
    game.field()
    assert [each.split(" ", 3)[3] for each in game.said] == ([line] if line else [])


@pytest.mark.parametrize(
    ("clock", "line"),
    [
        (600 - CLOCK_MAY_BE_OFF, None),
        (600 + CLOCK_MAY_BE_OFF, None),
        (595, f"{OUT_OF_SYNC}: 10:00, should be 9:55"),
        (605, f"{OUT_OF_SYNC}: 10:00, should be 10:05"),
    ],
)
def test_a_clock_on_the_field_that_says_something_else(game, clock, line):
    at = game.second + 1
    game.field(clock)
    for _ in range(3):
        game.field(clock)
    start = f"[1:{at - 60}] Q2 {clock // 60}:{clock % 60:02} "
    assert game.said == ([start + line] if line else [])


@pytest.mark.parametrize("has_board", [True, False])
def test_after_a_score_or_a_touchback_the_clock_may_be_off(game, has_board):
    game.play_one()
    game.clock_stopped_early = True
    if has_board:
        game.board(Situation(2, 620, 3, 3, 1, 10, True))
        game.field()
    else:
        for _ in range(3):
            game.field(620)
    assert [line for line in game.said if "Clock" in line] == []
    # But not after the next play.
    game.clock_stopped_early = False
    game.play_one()
    game.board(Situation(2, 590, 3, 3, 1, 10, True))
    game.field()
    assert game.said[-1].endswith(f"{OUT_OF_SYNC}: 10:20, should be 9:50")


def test_a_kickoff_has_no_down_to_tell(game):
    game.board(Situation(2, 500, 3, 3, None, None, True), has_down=False)
    game.field()
    assert game.said[-1].endswith("Clock out of sync: 10:00, should be 8:20")


def test_a_clock_that_is_misread_once_is_no_mistake(game):
    game.field(600)
    game.field(60)
    game.field(600)
    game.field(600)
    assert [line.split(" ", 3)[3] for line in game.said] == [
        f"{OUT_OF_SYNC}: 1:00, should be 10:00"
    ]


@pytest.mark.parametrize(
    ("score", "is_wrong"),
    [
        (Score(7, 3), False),
        (Score(13, 3), False),
        (Score(7, 5), False),
        (Score(10, 3), True),  # the results of the field goal were missed
        (Score(8, 3), True),
        (Score(14, 3), True),
        (Score(13, 9), True),
        (Score(0, 0), True),
    ],
)
def test_a_score_that_was_wrong(game, score, is_wrong):
    game.board(score=score)
    game.field()
    line = f"Wrong score: 7-3, should be {score.away}-{score.home}"
    assert [each.split(" ", 3)[3] for each in game.said] == [line] * is_wrong


def test_a_down_and_a_ball_that_the_results_told_wrong(game):
    game.play_one(2, 7)
    game.board(Situation(2, 600, 3, 3, 3, GOAL, False))
    game.field()
    assert [each.split(" ", 3)[3] for each in game.said] == [
        "Wrong down: 2nd & 7, should be 3rd & goal",
        "Wrong possession: Miami, should be Cincinnati",
    ]


def test_a_new_down_that_nothing_told_is_no_mistake(game):
    game.field()
    game.snap()
    game.board(Situation(2, 600, 3, 3, 3, 2, False))
    game.field()
    assert game.said == []


def test_nothing_is_wrong_in_another_part_of_the_game(game):
    """The video was wound back in the middle of a play, and comes to a scoreboard."""
    game.play_one(2, 7)
    game.field()
    game.snap()
    game.mishaps.start_over()
    game.field()
    game.snap()
    game.report(3, 2)
    game.mishaps.start_over()
    # What shows until then is still of the other part.
    game.field(870)
    game.field(870)
    game.board(Situation(1, 30, 3, 3, 4, 1, False), Score(0, 0))
    game.field()
    assert game.said == []
    # From there on it counts again.
    game.board(Situation(3, 30, 3, 3, 4, 1, False), Score(0, 0))
    game.field()
    assert len(game.said) == 1


@pytest.mark.parametrize(
    ("moment", "text"),
    [
        (Moment(753.9, 2, 628), "[12:33] Q2 10:28"),
        (Moment(3753, OVERTIME, 0), "[1:02:33] OT 0:00"),
        (Moment(None, 3, 65), "Q3 1:05"),
        (Moment(5, 0, 900), "[0:05] 15:00"),
        (Moment(), ""),
    ],
)
def test_writes_when_it_was(moment, text):
    assert str(moment) == text


def test_every_line_fits_in_a_console(game):
    """120 columns, as Windows Terminal has them, with the longest start of a line."""
    start = "2027-01-01 20:27:22 WARNING [12] "
    game.second = 3753
    game.away_name.name, game.home_name.name = "San Francisco", "Philadelphia"
    game.play_one(2, 10)
    game.play = Play.TWO_POINT
    game.play_one()
    game.situation.down, game.situation.to_go, game.results_told = 2, 10, True
    game.field()
    game.board(Situation(2, 300, 3, 3, 3, GOAL, False), Score(37, 34))
    game.field()
    game.board(Situation(), score=None)
    game.field()
    assert len(game.said) == 6
    assert max(len(start + line) for line in game.said) <= 120


def test_the_reader_tells_all_that_it_needs(showing: Showing, frame):
    """With real pictures: a scoreboard without a score, and with another quarter."""
    said: list[str] = []
    mishaps = Mishaps(lambda at, text: said.append(f"{at} {text}"))
    reader = showing.game

    def show(*names) -> None:
        for name in names:
            showing.show(name)
            mishaps.look(reader, None)

    assert isinstance(reader, GameReader)
    show("timeouts_3_1", "gameplay")
    before = reader.display
    assert before is not None
    unread = without_totals(frame("no_score_2nd"))
    show(showing.playing, "results_kickoff", unread, "gameplay")
    assert said == [
        "Q2 15:00 Failed to read scoreboard: score",
        "Q2 15:00 Wrong quarter: Q4, should be Q2",
    ]
