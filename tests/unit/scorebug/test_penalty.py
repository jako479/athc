"""When each part of a flag comes and goes, and how it lies on the bar."""

import dataclasses
from types import SimpleNamespace

import numpy as np
import pytest

from athc.scorebug import bar_overlay
from athc.scorebug.bar_overlay import BarOverlay
from athc.scorebug.bars import BARS, SideLook, bar_rows, draw_bar, draw_layers
from athc.scorebug.changes import pick
from athc.scorebug.display import Display, Penalty, Play
from athc.scorebug.penalty import parts
from athc.scorebug.penalty import show as penalty_show
from athc.scorebug.penalty.parts import (
    BLACK,
    Board,
    Flag,
    Letters,
    Stage,
    Times,
    fill,
    text_width,
    write,
)
from athc.scorebug.penalty.show import FLAGS, Show, rows_above
from athc.scorebug.picture import Picture
from athc.scorebug.windows import Rect
from tests.unit.scorebug.conftest import NETWORKS, Drawing, drawing_of

WINDOW = Rect(50, 40, 1300, 800)
PLACE = Picture(100, 100, 1.25)
DOWN = Display("Miami", 9, "San Diego", 42, 4, 106, 3, 2, 1, 10, 9, True, 16)
NEXT = dataclasses.replace(DOWN, down=2, to_go=7)
HOLDING = Penalty("Holding", True)
PLAYER = Penalty("Holding", True, "Dan", "Marino", "QB", 13)
YELLOW, GRAY = SideLook((240, 220, 0), BLACK, gray=True), SideLook((90, 90, 90))


def flagged(penalty: Penalty | None = None, display: Display = DOWN) -> Display:
    return dataclasses.replace(display, flag=True, penalty=penalty)


class Painter:
    """A network's flag that only keeps what it is to be painted with."""

    def __init__(self, **how) -> None:
        self.stages: list[Stage] = []
        lengths = {"flag": 1.0, "name": 0.5, "team": 0.4, "player": 0.3, "leaves": 0.6}
        self.flag = Flag(self.paint, **{"rise": 50, **lengths, **how})

    def paint(self, picture: np.ndarray, stage: Stage) -> np.ndarray:
        self.stages.append(stage)
        return picture

    @property
    def times(self) -> Times:
        return self.stages[-1].times


@pytest.fixture
def painter(monkeypatch) -> Painter:
    """A flag for CBS whose parts all take another time."""
    painter = Painter()
    monkeypatch.setitem(FLAGS, "cbs", painter.flag)
    return painter


def use(monkeypatch, **how) -> Painter:
    painter = Painter(**how)
    monkeypatch.setitem(FLAGS, "cbs", painter.flag)
    return painter


def seconds(times: Times) -> tuple[float | None, ...]:
    """Return the times rounded, in the order of their names."""
    return tuple(
        None if each is None else round(each, 3) for each in dataclasses.astuple(times)
    )


def start(display: Display, settled: bool = False) -> Show:
    """Return a flag that went up at 100 seconds."""
    return Show(BARS["cbs"], display, 100, settled)


def test_each_part_comes_once_it_is_known(painter):
    show = start(flagged())
    assert seconds(show.times(100)) == (0, None, None, None, None)
    show.take(flagged(HOLDING), 102)
    assert seconds(show.times(102.25)) == (2.25, 0.25, 0.25, None, None)
    show.take(flagged(PLAYER), 104)
    assert seconds(show.times(104.5)) == (4.5, 2.5, 2.5, 0.5, None)
    show.take(DOWN, 105)
    assert seconds(show.times(105.5)) == (5.5, 3.5, 3.5, 1.5, 0.5)


def test_the_name_waits_until_the_flag_is_there(painter):
    show = start(flagged(PLAYER))
    assert seconds(show.times(100.999)) == (0.999, None, None, None, None)
    assert seconds(show.times(101)) == (1, 0, 0, 0, None)


def test_the_team_and_the_player_come_a_while_after_the_name(monkeypatch):
    use(monkeypatch, team_after=0.3, player_after=2.4)
    show = start(flagged(PLAYER))
    assert seconds(show.times(101.2)) == (1.2, 0.2, None, None, None)
    assert seconds(show.times(103.5)) == (3.5, 2.5, 2.2, 0.1, None)
    # Known that late, he comes at once.
    show = start(flagged(HOLDING))
    show.take(flagged(PLAYER), 110)
    assert show.times(110).player == 0


def test_a_team_comes_without_a_name_and_a_player_does_not(painter):
    show = start(flagged(Penalty(against_away=False, last_name="Fouts")))
    assert seconds(show.times(101.5)) == (1.5, None, 0.5, None, None)


@pytest.mark.parametrize("needs_team", [False, True])
def test_a_name_beside_the_team_waits_for_it(monkeypatch, needs_team):
    use(monkeypatch, needs_team=needs_team)
    show = start(flagged(Penalty("Holding", last_name="Marino")))
    times = show.times(102)
    assert (times.name is None) == (times.player is None) == needs_team
    show.take(flagged(PLAYER), 103)
    assert show.times(103).name == (0 if needs_team else 2)


def test_what_is_not_known_any_more_is_gone_at_once(painter):
    show = start(flagged(PLAYER))
    show.take(flagged(HOLDING), 105)
    assert seconds(show.times(106)) == (6, 5, 5, None, None)
    show.take(flagged(), 107)
    assert seconds(show.times(107)) == (7, None, None, None, None)
    assert show.penalty == Penalty()


def test_it_keeps_what_was_known_while_it_goes_away(painter):
    show = start(flagged(PLAYER))
    show.take(NEXT, 105)
    show.take(flagged(HOLDING), 105.1)
    assert show.penalty == PLAYER
    assert not show.is_over(105.599)
    assert show.is_over(105.601)


def test_what_had_still_to_come_does_not_come_once_it_goes_away(monkeypatch):
    use(monkeypatch, player_after=2.4)
    show = start(flagged(PLAYER))
    show.take(NEXT, 103.3)
    assert seconds(show.times(103.5)) == (3.5, 2.5, 2.5, None, 0.2)
    # Nor does the name of a flag that is up too short for it.
    show = start(flagged(PLAYER))
    show.take(NEXT, 101 - 1e-6)
    assert seconds(show.times(101.3)) == (1.3, None, None, None, 0.3)


def test_what_is_coming_is_there_before_all_of_it_goes(painter):
    show = start(flagged())
    show.take(NEXT, 100.2)
    assert show.holds(100.9)
    assert show.times(100.9).leaves is None
    assert not show.holds(101)
    assert seconds(show.times(101.25)) == (1.25, None, None, None, 0.25)
    assert not show.is_over(101.59)
    assert show.is_over(101.61)


def test_a_flag_that_was_only_gone_for_a_moment_stays(painter):
    show = start(flagged())
    show.take(DOWN, 100.2)
    show.take(flagged(HOLDING), 100.4)
    assert not show.holds(100.5)
    assert seconds(show.times(103)) == (3, 2, 2, None, None)


@pytest.mark.parametrize(
    ("player", "is_shown"),
    [
        ({"last_name": "Marino"}, True),
        ({"first_name": "Dan"}, True),
        ({"number": 13, "position": "QB"}, False),
    ],
)
def test_a_player_is_only_shown_with_a_name(painter, player, is_shown):
    show = start(flagged(Penalty("Holding", True, **player)))
    assert (show.times(105).player is not None) == is_shown


def test_a_flag_that_was_up_before_the_bar_is_at_rest(painter):
    show = start(flagged(PLAYER), settled=True)
    assert not show.is_moving(100)
    times = show.times(100)
    flag = painter.flag
    assert times.flag > flag.flag
    for name in ("name", "team", "player"):
        assert getattr(times, name) > getattr(flag, name)
    assert times.leaves is None
    # What is known only later comes in as ever.
    show = start(flagged(), settled=True)
    show.take(flagged(HOLDING), 103)
    assert show.times(103).name == 0


def test_moves_until_each_part_is_there(painter):
    show = start(flagged())
    assert show.is_moving(100.99)
    assert not show.is_moving(101.01)
    show.take(flagged(HOLDING), 103)
    assert show.is_moving(103.49)
    assert not show.is_moving(103.51)
    show.take(DOWN, 104)
    assert show.is_moving(104)


def test_a_flag_that_repeats_moves_until_the_penalty_has_a_name(monkeypatch):
    use(monkeypatch, repeats=lambda times: times.flag % 2 < 1)
    show = start(flagged())
    assert show.is_moving(1000)
    show.take(flagged(HOLDING), 1000)
    assert not show.is_moving(1001)


def test_a_flag_at_rest_is_painted_only_once(monkeypatch):
    painter = use(monkeypatch, repeats=lambda times: times.flag % 2 < 1)
    show, layers = start(flagged()), draw_layers(BARS["cbs"], DOWN, 100)
    for now, painted in ((101.2, 1), (101.8, 1), (102.3, 2), (102.4, 3), (103.5, 4)):
        show.paint(layers.whole, layers, None, "helmet", now)
        assert len(painter.stages) == painted
    # Another bar below it is another picture.
    other = draw_layers(BARS["cbs"], NEXT, 100)
    show.paint(other.whole, other, None, "helmet", 103.6)
    assert painter.stages[-1].layers is other


@pytest.mark.parametrize(
    ("against_away", "looks"),
    [(True, (YELLOW, GRAY)), (False, (GRAY, YELLOW)), (None, (None, None))],
)
def test_the_guilty_team_gets_its_look(monkeypatch, against_away, looks):
    use(monkeypatch, guilty=YELLOW, other=GRAY)
    assert start(flagged(Penalty("Holding", against_away))).looks == looks


@pytest.mark.parametrize("side", ["away", "home"])
def test_a_look_changes_only_its_side(side):
    bar = BARS["cbs"]
    looks = (YELLOW, None) if side == "away" else (None, YELLOW)
    plain = draw_layers(bar, DOWN, 814, "modern").empty
    other = draw_layers(bar, DOWN, 814, "modern", looks).empty
    differs = (plain != other).any(axis=2)
    there, elsewhere = differs[:, :260], differs[:, 554:]
    if side == "home":
        there, elsewhere = elsewhere, there
    assert there.mean() > 0.5
    assert not elsewhere.any()
    # Its logo has no color left.
    left, top, right, foot = (50, 30, 90, 80) if side == "away" else (720, 30, 760, 80)
    logo = other[top:foot, left:right, :3].astype(int)
    gray = np.ptp(logo, axis=2) <= 2
    yellow = logo[..., 2] < 60
    assert (gray | yellow).mean() > 0.8


# On the bar.


class Frames:
    """A bar whose clock only a test moves, and what it shows."""

    def __init__(self, bar: BarOverlay) -> None:
        self.bar, self.now = bar, 1000.0

    def show(self, display: Display, at: float) -> np.ndarray:
        self.now = 1000.0 + at
        self.bar.show(display, WINDOW, PLACE)
        return drawing_of(self.bar).picture


@pytest.fixture
def frames(monkeypatch):
    bar = BarOverlay("cbs", "helmet", sheet=Drawing())
    frames = Frames(bar)
    monkeypatch.setattr(
        bar_overlay, "time", SimpleNamespace(monotonic=lambda: frames.now)
    )
    yield frames
    bar.close()


def drawn(style: str, display: Display) -> np.ndarray:
    bar = BARS[style]
    return np.asarray(draw_bar(bar, display, round(bar.width * PLACE.scale)))


@pytest.mark.parametrize("style", BARS)
def test_a_flag_comes_and_goes_and_leaves_the_next_down(frames, style):
    frames.bar.change(style, "helmet", 1)
    plain = frames.show(DOWN, 0)
    assert not frames.bar.is_changing
    frames.show(flagged(PLAYER), 1)
    assert frames.bar.is_changing
    up = frames.show(flagged(PLAYER), 9)
    rows = bar_rows(BARS[style], up.shape[1])
    assert (up[-rows:] != plain[-rows:]).any()
    frames.show(NEXT, 10)
    assert frames.bar.is_changing
    for at in (10.5, 13, 13.1):
        last = frames.show(NEXT, at)
    assert np.array_equal(last, drawn(style, NEXT))
    assert not frames.bar.is_changing


@pytest.mark.parametrize("style", NETWORKS)
def test_the_picture_has_room_above_the_bar_for_all_of_it(frames, style):
    frames.bar.change(style, "helmet", 1)
    frames.show(DOWN, 0)
    shown = frames.show(flagged(PLAYER), 1)
    bar, width = BARS[style], shown.shape[1]
    assert len(shown) == bar_rows(bar, width) + rows_above(bar, width)
    area = frames.bar.area(flagged(PLAYER), WINDOW, PLACE)
    assert (area.height, area.width) == shown.shape[:2]
    # The bar itself does not move for it.
    assert area.top + area.height == sum(
        getattr(frames.bar.area(DOWN, WINDOW, PLACE), name)
        for name in ("top", "height")
    )


def test_the_next_down_is_there_below_a_flag_that_goes(frames, painter):
    frames.show(DOWN, 0)
    frames.show(flagged(), 1)
    frames.show(NEXT, 5)
    # Without a change of its own: the flag uncovers it.
    assert painter.times.leaves == 0
    assert np.array_equal(painter.stages[-1].layers.whole, drawn("cbs", NEXT))
    assert frames.bar._run is None


@pytest.mark.parametrize("style", ["fox", "nbc"])
def test_a_box_that_moves_closes_and_opens_by_itself(frames, style, monkeypatch):
    painter = Painter(rise=0)
    monkeypatch.setitem(FLAGS, style, painter.flag)
    frames.bar.change(style, "helmet", 1)
    frames.show(DOWN, 0)
    closed = dataclasses.replace(DOWN, down=None, to_go=None)
    if style == "fox":
        closed = dataclasses.replace(closed, play_clock=None)
    change = pick(BARS[style], DOWN, closed)
    assert change is not None
    frames.show(flagged(), 1)
    halfway = frames.show(flagged(), 1 + change.lasts / 2)
    shut = frames.show(flagged(), 5)
    assert np.array_equal(shut, drawn(style, closed))
    assert (halfway != shut).any()
    assert (halfway != drawn(style, DOWN)).any()
    frames.show(NEXT, 6)
    # It starts to open from there, but for a few pixels of its edge.
    opens = np.abs(frames.show(NEXT, 6).astype(int) - shut).max(axis=2) > 2
    assert opens.mean() < 0.002
    assert np.array_equal(frames.show(NEXT, 9), drawn(style, NEXT))


def test_a_box_can_wait_until_the_flag_is_out_of_its_way(frames, monkeypatch):
    painter = Painter(rise=0, down_after=0.4)
    monkeypatch.setitem(FLAGS, "fox", painter.flag)
    frames.bar.change("fox", "helmet", 1)
    frames.show(DOWN, 0)
    frames.show(flagged(), 1)
    shut = frames.show(flagged(), 5)
    frames.show(NEXT, 6)
    assert np.array_equal(frames.show(NEXT, 6.39), shut)
    frames.show(NEXT, 6.41)
    assert (frames.show(NEXT, 6.9) != shut).any()
    assert np.array_equal(frames.show(NEXT, 9), drawn("fox", NEXT))
    assert not frames.bar.is_changing


def test_a_flag_in_the_middle_of_a_new_down_starts_at_once(frames, painter):
    frames.show(DOWN, 0)
    frames.show(NEXT, 1)
    frames.show(flagged(None, NEXT), 1.3)
    assert seconds(painter.times) == (0, None, None, None, None)
    # The new down goes on below it.
    assert frames.bar._run is not None
    shown = frames.show(flagged(None, NEXT), 5)
    wanted = drawn("cbs", NEXT)
    assert np.array_equal(shown[-len(wanted) :], wanted)


def test_a_bar_that_was_away_has_its_flag_at_rest(frames, painter):
    frames.show(DOWN, 0)
    frames.bar.hide()
    frames.show(flagged(PLAYER), 5)
    assert not frames.bar.is_changing
    assert (painter.times.player or 0) > painter.flag.player
    # And one that is over meanwhile does not go away any more.
    frames.bar.hide()
    assert np.array_equal(frames.show(NEXT, 6), drawn("cbs", NEXT))
    assert not frames.bar.is_changing


def test_a_flag_is_at_rest_in_another_size(frames, painter):
    frames.bar.worker = worker = Later()
    frames.show(DOWN, 0)
    frames.show(flagged(HOLDING), 1)
    # With a clock that is still being drawn in the old size.
    ticked = flagged(HOLDING, dataclasses.replace(DOWN, play_clock=8))
    frames.show(ticked, 1.1)
    assert worker.waiting
    worker.work()
    for _ in range(2):
        frames.bar.show(ticked, WINDOW, Picture(100, 100, 2))
        width = round(BARS["cbs"].width * 2)
        assert drawing_of(frames.bar).picture.shape[1] == width
        assert painter.stages[-1].layers.whole.shape[1] == width
        assert not frames.bar.is_changing


def test_a_bar_that_comes_back_to_its_flag_has_what_is_new(frames, monkeypatch):
    painter = use(monkeypatch, guilty=YELLOW)
    frames.show(DOWN, 0)
    frames.show(flagged(HOLDING), 1)
    frames.show(flagged(HOLDING), 2.1)
    frames.bar.hide()
    scored = dataclasses.replace(DOWN, away_points=16)
    frames.show(flagged(PLAYER, scored), 20)
    assert not frames.bar.is_changing
    now = painter.stages[-1]
    assert (now.times.player or 0) > painter.flag.player
    wanted = draw_layers(BARS["cbs"], scored, now.width, "helmet", (YELLOW, None))
    assert now.tinted is not None
    assert np.array_equal(now.tinted, wanted.empty)


def test_a_score_that_changes_while_it_moves_is_there_at_once(frames, monkeypatch):
    painter = use(monkeypatch, guilty=YELLOW)
    frames.bar.worker = Later()
    frames.show(DOWN, 0)
    frames.show(flagged(HOLDING), 1)
    frames.show(flagged(HOLDING), 2.1)
    scored = dataclasses.replace(DOWN, away_points=16)
    frames.show(flagged(HOLDING, scored), 2.2)
    now = painter.stages[-1]
    assert np.array_equal(now.layers.whole, drawn("cbs", scored))
    wanted = draw_layers(BARS["cbs"], scored, now.width, "helmet", (YELLOW, None))
    assert now.tinted is not None
    assert np.array_equal(now.tinted, wanted.empty)


@pytest.mark.parametrize("display", [flagged(), NEXT], ids=["comes", "goes"])
def test_the_last_picture_has_the_newest_clocks(frames, painter, display):
    frames.bar.worker = Later()
    frames.show(DOWN, 0)
    frames.show(flagged(), 1)
    start = 1
    if not display.flag:
        frames.show(display, 5)
        start = 5
    last = start + (painter.flag.flag if display.flag else painter.flag.leaves)
    frames.show(display, last - 0.05)
    ticked = dataclasses.replace(display, play_clock=8)
    frames.show(ticked, last - 0.01)
    # There is still one more to come, whatever that one showed.
    assert frames.bar.is_changing
    shown = frames.show(ticked, last + 0.01)
    below = dataclasses.replace(ticked, flag=False)
    wanted = drawn("cbs", below)
    assert np.array_equal(shown[-len(wanted) :], wanted)
    assert not frames.bar.is_changing


@pytest.mark.parametrize("is_tinted", [False, True])
def test_a_drawing_that_fails_does_not_stop_the_flag(frames, monkeypatch, is_tinted):
    painter = use(monkeypatch, guilty=YELLOW if is_tinted else None)
    frames.bar.worker = worker = Later()
    frames.show(DOWN, 0)
    frames.show(flagged(HOLDING), 1)
    frames.show(flagged(HOLDING), 2.1)
    ticked = flagged(HOLDING, dataclasses.replace(DOWN, play_clock=8))
    frames.show(ticked, 2.15)
    if is_tinted:
        worker.work()
        frames.show(ticked, 2.2)
    for done, *_ in worker.waiting:
        done.set_exception(OSError())
    worker.waiting.clear()
    with pytest.raises(OSError):
        frames.show(ticked, 2.25)
    # It tries again.
    frames.show(ticked, 2.3)
    worker.work()
    frames.show(ticked, 8)
    below = dataclasses.replace(DOWN, play_clock=8)
    assert np.array_equal(painter.stages[-1].layers.whole, drawn("cbs", below))


def test_a_flag_that_is_over_at_once_keeps_its_down_until_it_goes(frames, painter):
    frames.show(DOWN, 0)
    frames.show(flagged(), 1)
    frames.show(dataclasses.replace(NEXT, play_clock=8), 1.3)
    held = painter.stages[-1]
    assert held.times.leaves is None
    assert np.array_equal(held.layers.whole, drawn("cbs", DOWN))
    frames.show(NEXT, 2.1)
    assert painter.times.leaves is not None
    assert np.array_equal(painter.stages[-1].layers.whole, drawn("cbs", NEXT))


@pytest.mark.parametrize("style", ["fox", "nbc"])
def test_a_box_that_is_opening_closes_at_once_for_a_flag(frames, style):
    frames.bar.change(style, "helmet", 1)
    turned = dataclasses.replace(NEXT, away_has_ball=False)
    frames.show(DOWN, 0)
    frames.show(turned, 1)
    frames.show(flagged(None, turned), 1.3)
    run = frames.bar._run
    assert run is not None
    assert run.scene.after.flag


def test_a_second_flag_comes_in_anew(frames, painter):
    frames.show(DOWN, 0)
    frames.show(flagged(), 1)
    frames.show(NEXT, 5)
    frames.show(flagged(None, NEXT), 5.1)
    assert seconds(painter.times) == (0, None, None, None, None)


class Later:
    """A worker that only draws when a test tells it to."""

    def __init__(self) -> None:
        self.waiting = []

    def submit(self, do, *how):
        from concurrent.futures import Future

        done = Future()
        self.waiting.append((done, do, how))
        return done

    def work(self) -> None:
        for done, do, how in self.waiting:
            done.set_result(do(*how))
        self.waiting.clear()


def test_new_clocks_are_drawn_in_the_background_while_it_moves(
    frames, monkeypatch, painter
):
    painter = use(monkeypatch, guilty=YELLOW)
    frames.bar.worker = worker = Later()
    frames.show(DOWN, 0)
    frames.show(flagged(HOLDING), 1)
    frames.show(flagged(HOLDING), 2.1)
    before = painter.stages[-1]
    ticked = flagged(HOLDING, dataclasses.replace(DOWN, play_clock=8))
    frames.show(ticked, 2.2)
    assert painter.stages[-1].layers is before.layers
    assert painter.stages[-1].tinted is before.tinted
    worker.work()
    frames.show(ticked, 2.25)
    worker.work()
    frames.show(ticked, 2.3)
    now = painter.stages[-1]
    below = dataclasses.replace(DOWN, play_clock=8)
    assert np.array_equal(now.layers.whole, drawn("cbs", below))
    width = now.width
    wanted = draw_layers(BARS["cbs"], below, width, "helmet", (YELLOW, None)).empty
    assert now.tinted is not None
    assert np.array_equal(now.tinted, wanted)
    # At rest there is time to draw it right away.
    last = dataclasses.replace(DOWN, play_clock=7)
    frames.show(flagged(HOLDING, last), 8)
    frames.show(flagged(HOLDING, last), 8.1)
    assert np.array_equal(painter.stages[-1].layers.whole, drawn("cbs", last))


@pytest.mark.parametrize("style", NETWORKS)
def test_every_flag_runs_at_the_least_width(frames, style):
    frames.bar.change(style, "helmet", 1)
    place = Picture(100, 100, 10 / frames.bar.width)
    for step, display in enumerate((DOWN, flagged(), flagged(PLAYER), NEXT)):
        for part in range(12):
            frames.now = 1000.0 + 3 * step + part / 4
            frames.bar.show(display, WINDOW, place)
            assert drawing_of(frames.bar).picture.shape[1] == 10


def test_a_two_point_plays_tab_stays_beside_a_flag(frames):
    frames.bar.change("world", "helmet", 1)
    attempt = dataclasses.replace(DOWN, down=None, to_go=None, play=Play.TWO_POINT)
    before = frames.show(attempt, 0)
    shown = frames.show(flagged(None, attempt), 3)
    rows = len(before)
    assert len(shown) >= rows
    # Above the visitors, who have the ball.
    tab = slice(0, rows - bar_rows(BARS["world"], shown.shape[1]) - 2)
    assert before[tab].any()
    assert np.array_equal(shown[-rows:][tab], before[tab])


# The parts that the networks share.


def test_a_text_is_as_high_as_its_letters_and_ends_at_its_place():
    patch = write(1.0, "HOLDING", Letters(20), (100, 50), BLACK, 1)
    solid = patch.pixels[..., 3] > 127
    rows, columns = (np.flatnonzero(solid.any(axis=side)) for side in (1, 0))
    assert patch.top + rows[-1] + 1 == pytest.approx(50, abs=1)
    assert rows[-1] + 1 - rows[0] == pytest.approx(20, abs=1.5)
    assert patch.left + columns[-1] + 1 == pytest.approx(100, abs=2)


def test_only_a_text_that_is_too_long_is_smaller():
    letters = Letters(20)
    wide = text_width("HOLDING", letters)
    fits, same, smaller = (
        write(1.0, "HOLDING", letters, (200, 50), BLACK, 0.5, room)
        for room in (wide, None, wide * 0.8)
    )
    assert np.array_equal(fits.pixels, same.pixels)
    solid = (smaller.pixels[..., 3] > 127).any(axis=0)
    assert np.ptp(np.flatnonzero(solid)) + 1 == pytest.approx(wide * 0.8, abs=3)


def board(monkeypatch) -> Board:
    """Return an empty board of 40 columns: ten rows above a bar of ten."""
    monkeypatch.setattr(parts, "bar_rows", lambda bar, width: 10)
    stage = SimpleNamespace(scale=1.0, bar=None, width=40)
    return Board(np.zeros((20, 40, 4), np.uint8), stage)  # type: ignore[arg-type]


def test_a_patch_lies_at_its_place_above_the_bar_too(monkeypatch):
    there = board(monkeypatch)
    there.lay(fill(1.0, ((10, -5), (20, 5)), (255, 0, 0)))
    solid = there.done()[..., 3] == 255
    assert solid[5:15, 10:20].all()
    assert solid.sum() == 100


def test_a_part_of_the_bar_is_cut_off_at_its_own_edges(monkeypatch):
    there = board(monkeypatch)
    # Wider than it is high.
    assert there.part(25, -5, 35, 5) == (slice(5, 15), slice(25, 35))
    assert there.part(-5, -20, 99, 99) == (slice(0, 20), slice(0, 40))


def test_a_patch_moves_grows_and_is_cut_off(monkeypatch):
    square = fill(1.0, ((10, 0), (20, 10)), (255, 0, 0))
    moved, small, cut = (board(monkeypatch) for _ in range(3))
    moved.lay(square, right=5, down=-3)
    assert (moved.done()[7:17, 15:25, 3] == 255).all()
    small.lay(square, size=0.5)
    assert small.done()[..., 3].sum() / 255 == pytest.approx(25, abs=4)
    cut.lay(square, inside=(0, 0, 15, 10))
    assert (cut.done()[..., 3] > 0).sum() == 50


def test_half_a_patch_on_another_is_halfway_between_them(monkeypatch):
    there = board(monkeypatch)
    there.lay(fill(1.0, ((0, 0), (40, 10)), (0, 0, 200)))
    there.lay(fill(1.0, ((0, 0), (40, 10)), (200, 0, 0)), opacity=0.5)
    assert tuple(there.done()[15, 20]) == (100, 0, 100, 255)


def test_every_network_has_a_flag():
    assert set(FLAGS) == {bar.plate for bar in BARS.values()}
    assert penalty_show.FLAGS is FLAGS
