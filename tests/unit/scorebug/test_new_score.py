"""When a new score comes on a bar, and how it lies there."""

import dataclasses
from types import SimpleNamespace

import numpy as np
import pytest

from athc.scorebug import bar_overlay
from athc.scorebug.bar_overlay import LEAST_WIDTH, BarOverlay
from athc.scorebug.bars import BARS, Part, SideLook, bar_rows, draw_bar, draw_layers
from athc.scorebug.display import Display, Play
from athc.scorebug.new_score.parts import POINTS, ScoreChange, Stage
from athc.scorebug.new_score.show import CHANGES, find_scorer
from athc.scorebug.picture import Picture
from athc.scorebug.windows import Rect
from tests.unit.scorebug.conftest import Drawing, drawing_of
from tests.unit.scorebug.test_penalty import Frames, Later

WINDOW = Rect(50, 40, 1300, 800)
PLACE = Picture(100, 100, 1.25)
BEFORE = Display("Miami", 9, "San Diego", 42, 4, 106, 3, 2, 1, 10, 9, True, 16)
SCORED = dataclasses.replace(BEFORE, away_points=12)
LASTS = 1.0


class Painter:
    """A network's new score that only keeps what it is to be painted with."""

    def __init__(self, **how) -> None:
        self.stages: list[Stage] = []
        self.change = ScoreChange(self.paint, lambda points: LASTS, **how)

    def paint(self, picture: np.ndarray, stage: Stage) -> np.ndarray:
        self.stages.append(stage)
        painted = picture.copy()
        painted[:] = 77
        return painted


@pytest.fixture
def painter(monkeypatch) -> Painter:
    painter = Painter()
    monkeypatch.setitem(CHANGES, "cbs", painter.change)
    return painter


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


@pytest.mark.parametrize(
    ("away", "home", "scorer"),
    [
        (0, 0, None),
        (1, 0, True),
        (0, 1, False),
        (8, 0, True),
        (0, 8, False),
        (9, 0, None),
        (0, 9, None),
        (-1, 0, None),
        (3, 3, None),
        (3, -1, None),
    ],
)
def test_one_team_scores_one_to_eight_points(away, home, scorer):
    after = dataclasses.replace(BEFORE, away_points=9 + away, home_points=42 + home)
    assert find_scorer(BEFORE, after) is scorer


def test_another_game_is_no_new_score():
    assert find_scorer(BEFORE, dataclasses.replace(SCORED, away_name="Dallas")) is None


def test_a_new_score_runs_once_and_ends_with_the_new_bar(frames, painter):
    frames.show(BEFORE, 0)
    assert not frames.bar.is_changing
    frames.show(SCORED, 1)
    assert frames.bar.is_changing
    stage = painter.stages[-1]
    assert (stage.seconds, stage.is_away) == (0, True)
    assert (stage.old, stage.new, stage.gained) == (9, 12, 3)
    assert (frames.show(SCORED, 1.99) == 77).all()
    assert painter.stages[-1].seconds == pytest.approx(0.99)
    shown = frames.show(SCORED, 2)
    assert np.array_equal(shown, drawn("cbs", SCORED))
    assert not frames.bar.is_changing
    frames.show(SCORED, 2.5)
    assert len(painter.stages) == 2


def test_the_next_score_starts_over(frames, painter):
    frames.show(BEFORE, 0)
    frames.show(dataclasses.replace(BEFORE, home_points=48), 1)
    frames.show(dataclasses.replace(BEFORE, home_points=49), 1.5)
    stage = painter.stages[-1]
    assert (stage.seconds, stage.is_away) == (0, False)
    assert (stage.old, stage.new) == (48, 49)


def test_a_score_that_is_taken_back_is_gone_at_once(frames, painter):
    frames.show(BEFORE, 0)
    frames.show(SCORED, 1)
    assert np.array_equal(frames.show(BEFORE, 1.5), drawn("cbs", BEFORE))
    assert not frames.bar.is_changing


def test_a_bar_that_was_away_has_the_new_score_at_once(frames, painter):
    frames.show(BEFORE, 0)
    frames.bar.hide()
    assert np.array_equal(frames.show(SCORED, 1), drawn("cbs", SCORED))
    assert not painter.stages


def test_a_bar_in_another_size_has_the_new_score_at_once(frames, painter):
    frames.show(BEFORE, 0)
    frames.bar.show(SCORED, WINDOW, Picture(100, 100, 2))
    assert not painter.stages


def test_under_a_flag_the_new_score_is_just_there(frames, painter):
    flagged = dataclasses.replace(BEFORE, flag=True)
    frames.show(flagged, 0)
    frames.show(dataclasses.replace(SCORED, flag=True), 5)
    frames.show(SCORED, 6)
    frames.show(SCORED, 9)
    assert not painter.stages


def test_a_new_down_goes_on_below_it(frames, painter):
    kick = dataclasses.replace(SCORED, down=None, to_go=None, play=Play.KICKOFF)
    frames.show(BEFORE, 0)
    frames.show(kick, 1)
    assert frames.bar._run is not None
    assert painter.stages
    frames.show(kick, 9)
    assert np.array_equal(frames.show(kick, 9.1), drawn("cbs", kick))
    assert not frames.bar.is_changing


def test_it_goes_on_with_what_else_is_new_once_that_is_drawn(frames, painter):
    frames.bar.worker = worker = Later()
    frames.show(BEFORE, 0)
    frames.show(SCORED, 1)
    first = painter.stages[-1].bare[POINTS]
    # A clock is not on the side of a team.
    frames.show(dataclasses.replace(SCORED, play_clock=8), 1.1)
    assert not worker.waiting
    turned = dataclasses.replace(SCORED, away_timeouts=0)
    frames.show(turned, 1.2)
    assert painter.stages[-1].bare[POINTS] is first
    worker.work()
    frames.show(turned, 1.3)
    now = painter.stages[-1]
    look = SideLook(hides=POINTS)
    wanted = draw_layers(BARS["cbs"], turned, now.width, "helmet", (look, None)).whole
    assert np.array_equal(now.bare[POINTS], wanted)
    assert now.seconds == pytest.approx(0.3)


def test_a_team_whose_name_is_read_meanwhile_gets_its_own_logo(frames, painter):
    frames.bar.worker = worker = Later()
    unknown = dataclasses.replace(BEFORE, away_name="Visitor")
    frames.show(unknown, 0)
    frames.show(dataclasses.replace(unknown, away_points=12), 1)
    before = painter.stages[-1]
    assert not before.emblem.any()
    frames.show(SCORED, 1.1)
    worker.work()
    frames.show(SCORED, 1.2)
    now = painter.stages[-1]
    assert now.emblem.any()
    assert not now.texts


def test_the_tab_of_a_two_point_play_stays_above_it(frames, monkeypatch):
    painter = Painter()
    monkeypatch.setitem(CHANGES, "world", painter.change)
    frames.bar.change("world", "helmet", 1)
    attempt = dataclasses.replace(BEFORE, down=None, to_go=None, play=Play.TWO_POINT)
    before = frames.show(attempt, 0)
    shown = frames.show(dataclasses.replace(attempt, away_points=11), 1)
    rows = bar_rows(BARS["world"], shown.shape[1])
    assert shown.shape == before.shape
    assert np.array_equal(shown[:-rows], before[:-rows])
    assert (shown[-rows:] == 77).all()


@pytest.mark.parametrize("is_away", [True, False])
def test_what_flies_out_is_beside_the_team_and_moves_nothing(
    frames, monkeypatch, is_away
):
    def fly(stage: Stage) -> np.ndarray:
        rows = bar_rows(stage.bar, stage.width)
        return np.full((rows, 30, 4), 99, np.uint8)

    painter = Painter(paint_beyond=fly)
    monkeypatch.setitem(CHANGES, "cbs", painter.change)
    frames.show(BEFORE, 0)
    place = drawing_of(frames.bar).place
    points = {"away_points" if is_away else "home_points": 45}
    low = dataclasses.replace(BEFORE, away_points=42)
    frames.show(low, 0.5)
    shown = frames.show(dataclasses.replace(low, **points), 1)
    now = drawing_of(frames.bar).place
    assert (now.top, now.width, now.height) == (
        place.top,
        place.width + 30,
        place.height,
    )
    assert now.left == place.left - (30 if is_away else 0)
    beside = shown[:, :30] if is_away else shown[:, -30:]
    assert (beside == 99).all()
    # Cut off at the same place as the bar itself.
    frames.now += 0.1
    frames.bar.show(dataclasses.replace(low, **points), WINDOW, PLACE, 300)
    cut = drawing_of(frames.bar).place
    end = round(WINDOW.left + PLACE.left + 300 * PLACE.scale)
    assert cut.left + cut.width == end


@pytest.mark.parametrize("part", Part)
@pytest.mark.parametrize("style", ["nbc", "espn"])
def test_a_part_of_a_side_can_be_left_out(style, part):
    bar, width = BARS[style], round(BARS[style].width * 2)
    display = dataclasses.replace(BEFORE, away_record="9-2", home_record="2-9")
    whole = draw_layers(bar, display, width, "modern").whole
    look = SideLook(hides=frozenset({part}))
    without = draw_layers(bar, display, width, "modern", (None, look)).whole
    differs = np.flatnonzero((whole != without).any(axis=(0, 2)))
    if part is Part.NAME and bar.home.name is None:
        assert not differs.size
        return
    assert differs.min() > width / 2


@pytest.mark.parametrize("style", BARS)
@pytest.mark.parametrize("points", [1, 2, 3, 6, 7, 8])
def test_every_network_goes_from_the_old_score_to_the_new_one(frames, style, points):
    frames.bar.change(style, "modern", 1)
    frames.show(BEFORE, 0)
    after = dataclasses.replace(BEFORE, home_points=42 + points)
    old, first = drawing_of(frames.bar).picture, frames.show(after, 1)
    width = old.shape[1]
    first = first[:, :width]
    # It starts as it was, but for a hair.
    assert np.abs(first.astype(int) - old).max(axis=2).mean() < 1
    halfway = frames.show(after, 1 + CHANGES[BARS[style].plate].lasts(points) / 2)
    assert (halfway[:, :width] != old).any()
    frames.show(after, 9)
    assert np.array_equal(
        frames.show(after, 9.1),
        np.asarray(draw_bar(BARS[style], after, width, "modern")),
    )
    assert not frames.bar.is_changing


@pytest.mark.parametrize("style", BARS)
def test_the_smallest_bar_changes_its_score_too(frames, style):
    frames.bar.change(style, "modern", 0.01)
    tiny = Picture(0, 0, 0.1)
    frames.bar.show(BEFORE, WINDOW, tiny)
    for at in (1, 1.2, 1.6, 2.5):
        frames.now = 1000 + at
        frames.bar.show(SCORED, WINDOW, tiny)
    assert drawing_of(frames.bar).picture.shape[1] >= LEAST_WIDTH
