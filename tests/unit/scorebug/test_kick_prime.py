"""Prime's field goal tab: beside the bar, or above it if there is no room."""

from typing import Any

import numpy as np
import pytest

from athc.scorebug.bars import BARS, PRIME, PRIME_PNFL, bar_rows, draw_layers
from athc.scorebug.display import Display, FieldGoal, Wind
from athc.scorebug.kick.parts import Canvas, Stage, Times
from athc.scorebug.kick.prime import KICK, MOST_LIGHT, REACH, _luminance, _plain

# As wide as the plate, so that its places are those of the pictures.
FULL = 893
# What is free beside a bar of the usual size.
USUAL = 262
DOWN = Display(
    *("New Orleans", 14, "Baltimore", 7, 2, 597, 3, 3, 4, 10, 25, True),
    away_record="10-3",
    home_record="8-4-1",
)


def stage_of(
    *,
    by_away: bool = True,
    yards: int = 46,
    since: float = 9,
    leaves: float | None = None,
    room: float = REACH,
    width: int = FULL,
    display: Display = DOWN,
    style: str = PRIME,
    art: str = "modern",
) -> Stage:
    """Return what a tab is painted with, which is at rest unless told otherwise."""
    bar = BARS[style]
    now = draw_layers(bar, display, width, art).whole
    tab, field_goal = Times(since, leaves), FieldGoal(by_away, yards)
    return Stage(bar, width, art, display, field_goal, Wind(0), tab, Times(), now, room)


def painted(stage: Stage) -> np.ndarray:
    """Return the bar with its tab."""
    canvas = Canvas(stage, KICK)
    KICK.paint(canvas, stage)
    return canvas.done()


def plain(stage: Stage) -> np.ndarray:
    """Return the same canvas with nothing but the bar."""
    canvas = Canvas(stage, KICK)
    canvas.lay_bar()
    return canvas.done()


def parts_of(picture: np.ndarray, room: float) -> tuple[np.ndarray, ...]:
    """Return what is left of the bar, above it, and right of it."""
    rows, beside = bar_rows(BARS[PRIME], FULL), round(room)
    above = picture[:-rows, beside : beside + FULL]
    return picture[-rows:, :beside], above, picture[-rows:, beside + FULL :]


def letters(part: np.ndarray) -> np.ndarray:
    """Return which pixels are almost white."""
    return (part[..., :3].min(axis=2) > 200) & (part[..., 3] > 240)


@pytest.mark.parametrize("room", [REACH, USUAL, 0])
@pytest.mark.parametrize("by_away", [True, False])
def test_the_bar_is_as_it_was_before_and_after(by_away, room):
    moments: list[dict[str, Any]] = [{"since": 0}, {"leaves": KICK.tab_goes}]
    for times in moments:
        stage = stage_of(by_away=by_away, room=room, **times)
        assert np.array_equal(painted(stage), plain(stage))


@pytest.mark.parametrize("room", [REACH, USUAL, 0])
def test_at_rest_it_does_not_change_any_more(room):
    rest = painted(stage_of(room=room))
    assert np.array_equal(painted(stage_of(since=KICK.tab, room=room)), rest)
    assert (painted(stage_of(since=KICK.tab - 0.2, room=room)) != rest).any()
    assert np.array_equal(painted(stage_of(leaves=0, room=room)), rest)


@pytest.mark.parametrize("room", [REACH, USUAL])
@pytest.mark.parametrize("by_away", [True, False])
def test_it_is_beside_the_team_that_kicks(by_away, room):
    left, above, right = parts_of(painted(stage_of(by_away=by_away, room=room)), room)
    there, other = (left, right) if by_away else (right, left)
    assert not other[..., 3].any()
    # Only the ledge of the bar is above it.
    assert letters(above).sum() < 20
    assert (there[20:75, 40:-40, 3] > 200).all()
    # It gets to the end of the room, where nothing of it is cut off.
    assert there[10:20, :, 3].any(axis=0).sum() > room - 6
    color = there[12, room // 2, :3].astype(int)
    strongest = color.argmax()
    assert strongest == (0 if by_away else 2)
    # Both of its lines are written.
    rows = np.asarray(letters(there).any(axis=1))
    assert rows[22:46].all()
    assert rows[54:76].all()


@pytest.mark.parametrize("by_away", [True, False])
def test_without_room_it_is_above_the_team(by_away):
    _, above, _ = parts_of(painted(stage_of(by_away=by_away, room=0)), 0)
    half = above[10:36, : FULL // 2], above[10:36, FULL // 2 :]
    there, other = half if by_away else half[::-1]
    assert letters(there).sum() > 1000
    assert not other[..., 3].any()


def test_its_words_get_smaller_before_it_goes_above():
    def size(room: float) -> int:
        beside = parts_of(painted(stage_of(room=room)), room)[0]
        return int(letters(beside).any(axis=1).sum())

    assert size(REACH) == size(USUAL) > size(170) > 0
    assert size(100) == 0


@pytest.mark.parametrize("color", [(255, 255, 255), (182, 159, 112), (0, 0, 0)])
def test_white_words_can_be_read_on_every_color(color):
    assert _luminance(_plain(color)) <= MOST_LIGHT + 1e-3


@pytest.mark.parametrize("room", [REACH, 0])
def test_it_comes_out_of_the_bar_and_goes_back(room):
    def much(**times: Any) -> int:
        left, above, _ = parts_of(painted(stage_of(room=room, **times)), room)
        return int((left if room else above)[..., 3].astype(int).sum())

    coming = [much(since=pictures / 30) for pictures in (19, 20, 22, 31)]
    going = [much(leaves=pictures / 30) for pictures in (0, 6, 10, 12, 14)]
    assert coming == sorted(set(coming))
    assert going == sorted(set(going), reverse=True)


def test_the_bar_itself_changes_only_on_the_side_that_kicks():
    moments: list[dict[str, Any]] = [{"since": 0.4}, {}, {"leaves": 0.6}]
    for times in moments:
        stage = stage_of(by_away=False, **times)
        rows, half = bar_rows(BARS[PRIME], FULL), REACH + FULL // 2
        shown, before = painted(stage)[-rows:], plain(stage)[-rows:]
        assert np.array_equal(shown[:, :half], before[:, :half])
        assert (shown[:, half : REACH + FULL] != before[:, half : REACH + FULL]).any()


@pytest.mark.parametrize("width", [10, 1920])
@pytest.mark.parametrize("room", [REACH, 3, 0])
def test_it_runs_at_any_width(width, room):
    for pictures in range(0, 66, 11):
        for by_away, yards in ((True, 18), (False, 70)):
            how: dict[str, Any] = {
                "by_away": by_away,
                "yards": yards,
                "width": width,
                "room": room,
            }
            moments: list[dict[str, Any]] = [
                {"since": pictures / 30},
                {"leaves": pictures / 60},
            ]
            for times in moments:
                stage = stage_of(**how, **times)
                assert painted(stage).shape == plain(stage).shape


@pytest.mark.parametrize("art", ["helmet", "classic", "modern"])
def test_it_runs_with_every_logo_and_without_one(art):
    nobody = Display("Nowhere", 0, "Elsewhere", 0)
    for display in (DOWN, nobody):
        moments: list[dict[str, Any]] = [{"since": 0.45}, {"leaves": 0.7}]
        for times in moments:
            stage = stage_of(display=display, style=PRIME_PNFL, art=art, **times)
            assert (painted(stage) != plain(stage)).any()
