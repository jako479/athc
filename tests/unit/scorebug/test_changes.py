"""How each network brings in a new down."""

import dataclasses

import cv2
import numpy as np
import pytest

from athc.scorebug import bars, changes
from athc.scorebug.bars import (
    BARS,
    PRIME,
    PRIME_PNFL,
    WORLD,
    WORLD_PNFL,
    Layers,
    bar_rows,
    down_color,
    down_shape,
    draw_layers,
    find_scale,
)
from athc.scorebug.changes import (
    GLOW,
    NBC_WIDE,
    Change,
    Scene,
    at,
    lay,
    mix,
    moved,
    pick,
)
from athc.scorebug.display import Display, Play

FULL = Display("Miami", 9, "San Diego", 42, 4, 106, 3, 2, 1, 10, 9, True, 16)


def after(display: Display = FULL, **changes) -> Display:
    return dataclasses.replace(display, **changes)


NEW_DOWN = after(down=2, to_go=7)
THIRD_ALONE = after(down=3, to_go=5, down_alone=True)
KICKOFF = after(down=None, to_go=None, play=Play.KICKOFF)
TWO_POINT = after(down=None, to_go=None, play=Play.TWO_POINT)
# What is there before, and what comes.
PAIRS = {
    "a new down": (FULL, NEW_DOWN),
    "the other team": (FULL, after(NEW_DOWN, away_has_ball=False)),
    "back to the visitors": (after(away_has_ball=False), NEW_DOWN),
    "nobody before": (after(away_has_ball=None), NEW_DOWN),
    "nobody after": (FULL, after(NEW_DOWN, away_has_ball=None)),
    "nobody at all": (after(away_has_ball=None), after(NEW_DOWN, away_has_ball=None)),
    "the home team after nobody": (
        after(away_has_ball=None),
        after(NEW_DOWN, away_has_ball=False),
    ),
    "after a penalty": (after(flag=True), NEW_DOWN),
    "a down alone": (NEW_DOWN, THIRD_ALONE),
    "its distance": (THIRD_ALONE, after(THIRD_ALONE, down_alone=False)),
    "a two-point play": (FULL, TWO_POINT),
    "after a two-point play": (TWO_POINT, NEW_DOWN),
    "a kickoff": (FULL, KICKOFF),
    "after a kickoff": (KICKOFF, NEW_DOWN),
    "the other team after a kickoff": (KICKOFF, after(NEW_DOWN, away_has_ball=False)),
}


# When the box around ESPN's logo is black rather than in a team's color.
ESPN_LOGO_TURNS = changes.ESPN_BLACK[-1][0] / 2

# What changes on which bar: the world feed, for one, has nothing for a kickoff.
CASES = [
    (style, pair)
    for style in BARS
    for pair in PAIRS
    if pick(BARS[style], *PAIRS[pair]) is not None
]

# One case for each way that a style paints its changes. The league's versions paint as
# the networks' do.
USUAL = "a new down", "the other team", "after a penalty"
AROUND_A_KICK = "a kickoff", "after a kickoff"
AROUND_A_TRY = "a two-point play", "after a two-point play"
# More ways for the ball to go, on the two whose box for the down goes with it.
MOVED = (
    "back to the visitors",
    "the home team after nobody",
    "the other team after a kickoff",
)
WAYS = {
    "cbs": (*USUAL, *AROUND_A_KICK),
    "fox": (*USUAL, *AROUND_A_KICK, *MOVED, "a down alone"),
    "nbc": (*USUAL, *AROUND_A_KICK, *MOVED, "a two-point play"),
    PRIME: (*USUAL, *AROUND_A_KICK, "a down alone"),
    "espn": (
        *USUAL,
        *AROUND_A_KICK,
        *AROUND_A_TRY,
        "the other team after a kickoff",
    ),
    "netflix": (*USUAL, *AROUND_A_KICK),
    WORLD: (*USUAL, *AROUND_A_TRY),
}
EVERY_WAY = [(style, pair) for style, pairs in WAYS.items() for pair in pairs]
# More ways for the ball to go, for the bar before the change and after it. At nearly
# every kickoff it goes to the other team.
BALL_WAYS = [
    ("netflix", "back to the visitors"),
    (WORLD, "back to the visitors"),
    ("cbs", "the other team after a kickoff"),
    (PRIME, "the other team after a kickoff"),
    ("netflix", "the other team after a kickoff"),
    (WORLD, "the other team after a kickoff"),
]


def plate_width(style: str) -> int:
    return round(1 / find_scale(BARS[style], 1))


def play(
    style: str, before: Display, then: Display, width: int | None = None
) -> tuple[Change, Scene]:
    """Return the change between two scores, and all that it needs."""
    bar = BARS[style]
    width = width or plate_width(style)
    old, new = (draw_layers(bar, each, width) for each in (before, then))
    change = pick(bar, before, then)
    assert change is not None
    return change, Scene(bar, width, "helmet", before, then, old, new, new.whole)


def foot(scene: Scene, picture: np.ndarray) -> np.ndarray:
    """Return the bar itself, without what is above it."""
    return picture[-bar_rows(scene.bar, scene.width) :].astype(int)


def without_text(layers: Layers) -> Layers:
    """Return a bar with nothing written in the down's place."""
    nothing, marks = np.zeros_like(layers.text), layers.marks
    empty = layers.empty
    return Layers(
        empty, empty, layers.ground, lambda _: nothing, lambda: marks, lambda: nothing
    )


def seen(picture: np.ndarray) -> np.ndarray:
    """Return a picture without the colors that its empty pixels have."""
    colors, solid = picture[..., :3], picture[..., 3:]
    return np.concatenate([colors * (solid / 255), solid], axis=2)


def find_part(scene: Scene) -> np.ndarray:
    """Tell of each pixel of the bar itself whether the change may paint it."""
    bar, part = scene.bar, scene.written.copy()
    if scene.goes_over:
        for side in (bar.away, bar.home):
            if side.ball is not None:
                part[scene.find_arrow(side)] = True
            if bar.ball_marker is not None:
                part[scene.find_marker(side)] = True
        if bar.plate == "netflix":
            part[scene.find(*GLOW)] = True
        if bar.plate == "nbc":
            left, top, right, foot = changes.NBC_NAME_MARK
            for ends in ((left, right), (NBC_WIDE - right, NBC_WIDE - left)):
                part[scene.find(ends[0], top, ends[1], foot)] = True
    if changes._moves_box(bar, scene.before, scene.after):
        if bar.plate == "nbc":
            return scene.outside_circle
        for over_away in (True, False):
            part[scene.find_fox_box(over_away)] = True
    return part


def edges(scene: Scene, seconds: float, change: Change) -> tuple[int, int, int, int]:
    """Return where what is written in the box starts and ends: columns, then rows."""
    painted = foot(scene, change.paint(scene, seconds))
    differs = np.abs(painted - foot(scene, scene.new.empty)).max(axis=2) > 60
    differs &= find_part(scene)
    rows, columns = (np.flatnonzero(differs.any(axis=axis)) for axis in (1, 0))
    return columns[0], columns[-1], rows[0], rows[-1]


def test_a_table_goes_in_a_straight_line():
    table = ((0.1, 2), (0.3, 6))
    for seconds, value in ((0, 2), (0.1, 2), (0.2, 4), (0.3, 6), (1, 6)):
        assert at(table, seconds) == pytest.approx(value)


def test_moves_by_parts_of_a_pixel():
    layer = np.zeros((5, 7, 4), np.uint8)
    layer[2, 3] = 255
    halves = moved(layer, 0.5, 0)
    assert halves[2, 3:5, 3] == pytest.approx([127.5, 127.5])
    assert halves[2, 3:5, :3] == pytest.approx(255)
    assert np.count_nonzero(halves[..., 3]) == 2
    down = moved(layer, 0, -1.5)
    assert down[0:2, 3, 3] == pytest.approx([127.5, 127.5])
    whole = moved(layer, -2, 1)
    assert whole[3, 1].tolist() == [255] * 4
    assert np.count_nonzero(whole[..., 3]) == 1
    # What leaves the layer is gone.
    assert not moved(layer, 7, 0).any()
    assert not moved(layer, 0, -5).any()


def test_lays_a_layer_as_far_as_it_is_asked_for():
    picture = np.full((2, 2, 4), (100, 0, 0, 200), np.uint8)
    layer = np.full((2, 2, 4), (200, 100, 0, 255), np.uint8)
    assert lay(picture, layer, 0)[0, 0].tolist() == [100, 0, 0, 200]
    assert lay(picture, layer)[0, 0].tolist() == [200, 100, 0, 255]
    half = lay(picture, layer, np.array([[0.5, 0], [0, 1]]))
    assert half[0, 0].tolist() == [150, 50, 0, 227.5]
    assert half[0, 1].tolist() == [100, 0, 0, 200]


def test_mixes_colors_by_how_solid_they_are():
    solid = np.full((1, 1, 4), (200, 100, 0, 255), np.uint8)
    nothing = np.zeros((1, 1, 4), np.uint8)
    half = mix(nothing, solid, 0.5)
    assert half[0, 0] == pytest.approx([200, 100, 0, 127.5])
    assert mix(solid, nothing, 1)[0, 0, 3] == 0


@pytest.mark.parametrize(("style", "pair"), [*EVERY_WAY, *BALL_WAYS])
def test_starts_as_the_old_and_ends_as_the_new(style, pair):
    change, scene = play(style, *PAIRS[pair], width=500)
    # All of it, also what has the color of the team with the ball beside the box.
    start = seen(foot(scene, change.paint(scene, 0)))
    differs = np.abs(start - seen(foot(scene, scene.old.whole))).max(axis=2)
    # Under the soft edges of a digit, a few pixels of the plate are the new ones at once.
    assert differs.max() <= 16
    assert (differs > 2).mean() < 0.003
    for seconds in (change.lasts, change.lasts + 1):
        end = change.paint(scene, seconds)
        assert end.shape == scene.now.shape
        assert np.abs(seen(end) - seen(scene.now)).max() <= 2


@pytest.mark.parametrize(("style", "pair"), EVERY_WAY)
def test_nothing_else_moves(style, pair):
    change, scene = play(style, *PAIRS[pair], width=500)
    # As if a clock had gone on meanwhile, everywhere.
    now = scene.now.copy()
    now[..., 1] = 255 - now[..., 1]
    scene = dataclasses.replace(scene, now=now)
    part = find_part(scene)
    assert 0 < part.mean() < 0.9
    above = len(now) - len(part)
    for seconds in np.linspace(0, change.lasts, 10):
        painted = change.paint(scene, float(seconds))
        assert painted.dtype == np.uint8
        assert np.array_equal(painted[above:][~part], now[above:][~part])
        assert np.array_equal(painted[:above], now[:above])


def test_the_world_feeds_text_is_where_it_was_measured():
    change, scene = play(WORLD, FULL, NEW_DOWN)
    left, _, top, _ = edges(scene, 0, change)
    for seconds, right in ((0.067, 14), (0.1, 30), (0.133, 58)):
        now = edges(scene, seconds, change)
        assert now[0] - left == pytest.approx(right, abs=1)
        assert now[2] == top
    _, end, _, _ = edges(scene, 1, change)
    for seconds, right in ((0.3, -110), (0.4, -40), (0.5, -8)):
        assert edges(scene, seconds, change)[1] - end == pytest.approx(right, abs=1)


def test_netflixs_text_is_where_it_was_measured():
    change, scene = play("netflix", FULL, NEW_DOWN)
    left, right, top, _ = edges(scene, 0, change)
    for seconds, down in ((0.067, 3), (0.133, 6), (0.183, 10)):
        now = edges(scene, seconds, change)
        assert now[:2] == (left, right)
        assert now[2] - top == pytest.approx(down, abs=1)
        # Behind the line above the clock.
        assert now[3] <= 42
    _, _, top, _ = edges(scene, 1, change)
    for seconds, down in ((0.45, -2), (0.5, -1.25), (0.55, -0.5)):
        assert edges(scene, seconds, change)[2] - top == pytest.approx(down, abs=1)


def test_primes_lone_down_is_where_it_was_measured():
    change, scene = play(PRIME, NEW_DOWN, THIRD_ALONE)
    _, _, top, _ = edges(scene, 0, change)
    for seconds, down in ((0.1, 4), (0.167, 10), (0.2, 17)):
        assert edges(scene, seconds, change)[2] - top == pytest.approx(down, abs=1)
    _, _, _, foot_ = edges(scene, 1, change)
    for seconds, down in ((0.267, -20), (0.3, -12), (0.4, -3)):
        assert edges(scene, seconds, change)[3] - foot_ == pytest.approx(down, abs=1)


@pytest.mark.parametrize(
    ("style", "pair"),
    [
        *((style, pair) for style in WAYS for pair in ("a new down", "the other team")),
        # Only these two have another change for it.
        ("fox", "a down alone"),
        (PRIME, "a down alone"),
    ],
)
def test_the_old_text_is_gone_and_the_new_one_is_there(style, pair):
    change, scene = play(style, *PAIRS[pair])
    assert 0 < change.gone <= change.readable <= change.lasts

    def paint(seconds: float, *without: str) -> np.ndarray:
        """Return the bar at this time without one of the texts, or without both."""
        blank = {
            name: without_text(getattr(scene, name))
            if name in without
            else getattr(scene, name)
            for name in ("old", "new")
        }
        now = blank["new"].whole
        return foot(
            scene, change.paint(dataclasses.replace(scene, **blank, now=now), seconds)
        )

    bare = paint(change.gone, "old", "new")
    assert np.abs(paint(change.gone, "new") - bare).max() <= 1
    # Nearly as solid as in the end. Close to its place, but not always there yet.
    bare = paint(change.readable, "old", "new")
    text = foot(scene, scene.new.text)
    written = np.abs(lay(bare, text)[..., :3] - bare[..., :3])
    # As far as 8 pixels away on all sides.
    near = cv2.dilate((text[..., 3] > 0).astype(np.uint8), np.ones((17, 17))) > 0
    there = np.abs(paint(change.readable, "old") - bare)[near]
    assert there[:, :3].sum() >= 0.89 * written.sum()


def test_espn_keeps_its_shading():
    change, scene = play("espn", FULL, NEW_DOWN)
    # A box that is bright at its ends and dark in its middle half, as ESPN's is.
    bright, dark = (222, 79, 39), (110, 52, 40)
    empty = scene.new.empty.copy()
    empty[9:40, 380:603, :3] = bright
    empty[9:40, 435:548, :3] = dark
    layers = without_text(dataclasses.replace(scene.new, empty=empty))
    scene = dataclasses.replace(scene, old=layers, new=layers, now=empty)
    light = foot(scene, change.paint(scene, 0.217))
    for column, wanted in ((388, (242, 210, 206)), (490, (178, 151, 146))):
        assert np.abs(light[24, column, :3] - wanted).max() <= 13
    # Back to where it was, also in between.
    half = foot(scene, change.paint(scene, 0.5))
    assert (half[24, 388, :3] < light[24, 388, :3]).all()
    assert (half[24, 388, :3] >= bright).all()
    assert half[24, 388, :3].sum() > sum(bright)


def test_espns_own_box_gets_the_shading_of_the_real_one():
    """Its middle is brighter at rest than that of the real one."""
    change, scene = play("espn", FULL, NEW_DOWN)
    ends, middle = (
        foot(scene, change.paint(scene, 0.217))[24, column, :3] for column in (388, 490)
    )
    own_ends, own_middle = (
        foot(scene, scene.new.empty)[24, column, :3] for column in (388, 490)
    )
    assert own_middle.max() > 0.7 * own_ends.max()
    # Of the brightest color: 0.545 of it, and then 0.48 of the way to white.
    wanted = 0.545 * own_ends.max() * 0.52 + 255 * 0.48
    assert middle.max() == pytest.approx(wanted, abs=8)
    assert ends.max() > middle.max() + 40


@pytest.mark.parametrize("away_has_ball", [True, False])
def test_foxs_box_is_empty_for_a_moment(away_has_ball):
    change, scene = play(
        "fox",
        after(away_has_ball=away_has_ball),
        after(NEW_DOWN, away_has_ball=away_has_ball),
    )
    start = 83 if away_has_ball else 508
    texts, clock = slice(start, start + 200), slice(start + 215, start + 280)
    empty = foot(scene, scene.new.empty)
    for seconds in np.arange(0, 1.2, 0.033):
        painted = foot(scene, change.paint(scene, float(seconds)))
        assert np.array_equal(painted[:42, clock], empty[:42, clock])
        is_empty = np.abs(painted - empty)[:42, texts].max() <= 1
        assert is_empty == (0.133 <= seconds <= 0.767)


def test_fox_is_quick_on_a_third_down():
    bar, third = BARS["fox"], after(THIRD_ALONE, down_alone=False)
    for before, then, readable in (
        (NEW_DOWN, THIRD_ALONE, 0.384),
        (THIRD_ALONE, third, 0.384),
        (FULL, NEW_DOWN, 0.934),
        (third, after(down=4, to_go=5), 0.934),
        (THIRD_ALONE, after(down=4, to_go=5), 0.934),
        (NEW_DOWN, TWO_POINT, 0.934),
        (NEW_DOWN, third, 0.934),
    ):
        change = pick(bar, before, then)
        assert change is not None
        assert change.readable == pytest.approx(readable)
        assert change.gone == 0.133


@pytest.mark.parametrize("away_has_ball", [True, False])
def test_nbcs_arrows_leave_and_come_back_from_the_middle(away_has_ball):
    before, then = (
        after(each, away_has_ball=away_has_ball) for each in (FULL, NEW_DOWN)
    )
    change, scene = play("nbc", before, then)
    middle = 244 if away_has_ball else 717
    written = foot(scene, scene.new.text)[..., 3].any(axis=0)

    def places(seconds: float) -> list[float]:
        """Return where the arrows left and right of the middle are."""
        painted = foot(scene, change.paint(scene, seconds))
        light = (painted - foot(scene, scene.new.empty))[106:133, :, :3].sum(
            axis=(0, 2)
        )
        if seconds > 0.4:
            light[written] = 0
        columns = np.arange(len(light))
        return [
            (light * columns)[side].sum() / light[side].sum()
            for side in (slice(middle - 125, middle), slice(middle, middle + 125))
        ]

    left, right = places(change.lasts)
    # The old text is out of the way.
    scene = dataclasses.replace(scene, old=without_text(scene.old))
    for seconds, inward in ((0.2, 10), (0.4, 62), (0.7, 12.5)):
        now = places(seconds)
        assert now[0] - left == pytest.approx(inward, abs=1)
        assert right - now[1] == pytest.approx(inward, abs=1)


# Of CBS's box: the column of its middle.
CBS_MIDDLE = 407


def test_cbss_seam_opens_from_the_middle():
    change, scene = play("cbs", after(flag=True), NEW_DOWN)
    # A row above the text.
    painted, old, new = (
        foot(scene, picture)[5, :, :3]
        for picture in (change.paint(scene, 0.2), scene.old.empty, scene.new.empty)
    )
    seam = new * 0.76
    for sign in (-1, 1):
        for distances, wanted in (
            (range(0, 25), new),
            (range(28, 47), seam),
            (range(50, 144), old),
        ):
            columns = [CBS_MIDDLE + sign * distance for distance in distances]
            assert np.abs(painted[columns] - wanted[columns]).max() <= 2


def test_cbss_ring_is_twice_as_bright_as_the_box():
    change, scene = play("cbs", FULL, NEW_DOWN)
    painted, box = (
        foot(scene, picture)[2, :, :3]
        for picture in (change.paint(scene, 0.4), scene.new.empty)
    )
    for sign in (-1, 1):
        ring, beyond = (CBS_MIDDLE + sign * distance for distance in (120, 140))
        assert np.abs(painted[ring] - np.minimum(2 * box[ring], 255)).max() <= 4
        assert np.abs(painted[beyond] - box[beyond]).max() <= 2


def test_cbss_ring_fades_from_its_inner_band_to_its_outer_one():
    change, scene = play("cbs", FULL, NEW_DOWN)
    box = foot(scene, scene.new.empty)[2, :, :3]

    def strength(seconds: float, distance: int) -> float:
        """Return how much there is of the ring, this far from the middle."""
        column = CBS_MIDDLE + distance
        painted = foot(scene, change.paint(scene, seconds))[2, column, :3]
        full = np.minimum(2 * box[column], 255)
        return (painted - box[column]).sum() / (full - box[column]).sum()

    # As measured at 104, 124 and 140, which are in the three bands.
    for seconds, wanted in (
        (0.334, (1, 0, 0)),
        (0.434, (1, 1, 0)),
        (0.534, (1, 1, 1)),
        (0.634, (0.6, 1, 1)),
        (0.734, (0.21, 0.77, 1)),
        (0.834, (0, 0.24, 0.74)),
        (0.934, (0, 0.03, 0.26)),
        (1.034, (0, 0, 0)),
    ):
        now = [strength(seconds, distance) for distance in (104, 124, 140)]
        assert now == pytest.approx(wanted, abs=0.05)


def test_cbss_letters_move_apart():
    change, scene = play("cbs", FULL, after(down=3, to_go=10))
    bare = dataclasses.replace(scene, new=without_text(scene.new))

    def width(seconds: float) -> int:
        with_text = foot(scene, change.paint(scene, seconds))
        without = foot(scene, change.paint(bare, seconds))
        columns = np.flatnonzero(np.abs(with_text - without).max(axis=(0, 2)) > 40)
        return int(np.ptp(columns)) + 1

    assert width(0.3) / width(change.lasts) == pytest.approx(0.9, abs=0.02)


def test_primes_stripes_are_where_they_were_measured():
    change, scene = play(PRIME, FULL, NEW_DOWN)
    scene = dataclasses.replace(
        scene, old=without_text(scene.old), new=without_text(scene.new)
    )
    # The left and right edge of the second stripe, and the left one of the first.
    for seconds, line, edges_then in ((0.1, 389, (457, 501)), (0.2, 405, (520, 526))):
        painted = foot(scene, change.paint(scene, seconds))[..., :3].mean(axis=2)
        for row in (14, 42):
            lean = 0.34 * (row - 14)
            # The first edge has a light line on it.
            around = round(line - lean) - 6
            if around > 382:  # inside the box
                part = painted[row, around : around + 13]
                middle = around + np.flatnonzero(part > part.max() - 12).mean()
                assert middle == pytest.approx(line - lean, abs=1.5)
            # Where it goes from dark to light or back, whatever the team's color is.
            for edge in edges_then:
                start = round(edge - lean) - 14
                part = painted[row, start : start + 29]
                assert np.ptp(part) > 80
                is_light = part > (part.min() + part.max()) / 2
                turns = np.flatnonzero(np.diff(is_light.astype(int))) + 1 + start
                assert np.abs(turns - (edge - lean)).min() <= 1.5


def test_prime_rolls_only_a_down_alone():
    prime = BARS[PRIME]
    roll = pick(prime, NEW_DOWN, THIRD_ALONE)
    third = after(THIRD_ALONE, down_alone=False)
    stripes = pick(prime, THIRD_ALONE, third)
    assert roll is not None and stripes is not None
    assert roll != stripes
    assert pick(prime, FULL, after(down=1, to_go=0)) == stripes
    assert pick(prime, FULL, TWO_POINT) == stripes


def test_every_bar_has_a_change_for_everything():
    assert CASES == [(style, pair) for style in BARS for pair in PAIRS]


def color_at(scene: Scene, picture: np.ndarray, x: float, y: float) -> np.ndarray:
    return foot(scene, picture)[int(y), int(x), :3]


@pytest.mark.parametrize("turn", ["the other team", "back to the visitors"])
@pytest.mark.parametrize("style", ["cbs", "espn", PRIME])
def test_the_new_team_has_its_color_with_the_new_text(style, turn):
    change, scene = play(style, *PAIRS[turn])
    bar = scene.bar
    both = np.array(
        [down_color(bar, each, "helmet") for each in (scene.before, scene.after)]
    )
    if style == PRIME:
        # The first stripe, in its lower half.
        now = color_at(scene, change.paint(scene, 0.1), 550, 45)
        assert np.abs(now - both[1]).max() <= 2 < np.abs(both[0] - both[1]).max()
        return
    x, y = {"cbs": (300, 5), "espn": (395, 30)}[style]
    old, new = (
        color_at(scene, each, x, y) for each in (scene.old.empty, scene.new.empty)
    )
    assert np.abs(old - new).max() > 30
    if style == "cbs":
        # The seam, and beyond it what was there before.
        for beyond, wanted in ((37, new * 0.76), (60, old)):
            now = color_at(scene, change.paint(scene, 0.2), CBS_MIDDLE + beyond, y)
            assert np.abs(now - wanted).max() <= 3
        start = change.gone
    else:
        start = 0.218
        light = color_at(scene, change.paint(scene, 0.216), x, y)
        turned = color_at(scene, change.paint(scene, start), x, y)
        assert np.abs(light - turned).max() > 10
    # From then on the old team might never have been there.
    same = dataclasses.replace(
        scene, old=scene.new, before=after(scene.after, down=1, to_go=10)
    )
    shape = down_shape(bar, scene.after, scene.width) > 0
    for seconds in np.linspace(start, change.lasts, 6):
        one, other = (
            foot(each, change.paint(each, float(seconds)))[shape]
            for each in (scene, same)
        )
        assert np.abs(one - other).max() <= 2


# FOX's box: its left edge over the visitors and over the home team, and its width.
FOX_LEFT, FOX_WIDE = {True: 83, False: 508}, 280


def fox_ends(scene: Scene, picture: np.ndarray, away: bool) -> tuple[float, float]:
    """Return where the color and the white of a box end, from its outer edge."""
    place = slice(FOX_LEFT[away] - 20, FOX_LEFT[away] + FOX_WIDE)
    # A row above the text.
    row = foot(scene, picture)[5]
    row = row[place] if away else row[place.start + 20 : place.stop + 20][::-1]
    solid = row[:, 3] > 128
    white = solid & (row[:, :3].min(axis=1) > 180)
    colored = np.flatnonzero(solid & ~white)
    ends = np.flatnonzero(white)
    color_ends, white_ends = (
        part[-1] + 1 - 20 if len(part) else -20 for part in (colored, ends)
    )
    return color_ends, white_ends


@pytest.mark.parametrize("turn", ["the other team", "back to the visitors"])
def test_foxs_box_closes_on_one_side_and_opens_on_the_other(turn):
    change, scene = play("fox", *PAIRS[turn])
    was, now = (bool(each.away_has_ball) for each in (scene.before, scene.after))
    # In between, at 0.4 seconds, only the letters are there and no white behind them.
    for seconds, color, white in ((0.2, 242, 275), (0.367, 147, 180), (0.434, 22, 53)):
        shown = fox_ends(scene, change.paint(scene, seconds), was)
        assert shown == pytest.approx((color, white), abs=1.5)
        assert fox_ends(scene, change.paint(scene, seconds), now) == (-20, -20)
    middle = foot(scene, change.paint(scene, 0.567))
    for away in (True, False):
        part = middle[:30, FOX_LEFT[away] - 20 : FOX_LEFT[away] + FOX_WIDE + 20]
        assert part[..., 3].max() <= 2
    # The other one opens the same way backward.
    opens = change.paint(scene, 0.934)
    assert fox_ends(scene, opens, now) == pytest.approx((242, 275), abs=1.5)
    assert fox_ends(scene, opens, was) == (-20, -20)


def fox_scene(names: dict[str, str], turn: str) -> tuple[Change, Scene]:
    """Return FOX's change between two teams with modern logos."""
    before, then = (after(each, **names) for each in PAIRS[turn])
    bar = BARS["fox"]
    old, new = (draw_layers(bar, each, 871, "modern") for each in (before, then))
    change = pick(bar, before, then)
    assert change is not None
    return change, Scene(bar, 871, "modern", before, then, old, new, new.whole)


@pytest.mark.parametrize("turn", ["the other team", "back to the visitors"])
@pytest.mark.parametrize(
    ("away", "home"),
    [
        ("Indianapolis", "Pittsburgh"),
        # The two highest logos, which reach far into the box.
        ("New Orleans", "Minnesota"),
        ("Minnesota", "New Orleans"),
    ],
)
def test_foxs_logos_stay_while_its_box_goes(away, home, turn, monkeypatch):
    names = {"away_name": away, "home_name": home}
    change, scene = fox_scene(names, turn)
    with monkeypatch.context() as patch:
        patch.setattr(bars, "find_emblem", lambda *_: None)
        _, without = fox_scene(names, turn)
    # Where neither logo is, the box goes as if there were none: it takes no piece along.
    free = np.logical_and(
        (scene.old.whole == without.old.whole).all(axis=2),
        (scene.new.whole == without.new.whole).all(axis=2),
    )
    # And where one is solid with no box behind it, it stays as it is.
    solid = np.logical_and(
        scene.old.whole[..., 3] == 255, (scene.old.whole == scene.now).all(axis=2)
    )
    assert solid[36:60, 60:160].any() and solid[36:60, 720:810].any()
    for seconds in np.linspace(0.05, 1.1, 12):
        painted = change.paint(scene, float(seconds)).astype(int)
        plain = change.paint(without, float(seconds)).astype(int)
        assert np.abs(painted - plain)[free].max() <= 1
        assert np.abs(painted - scene.now)[solid].max() <= 1


@pytest.mark.parametrize("turn", ["the other team", "back to the visitors"])
def test_nbcs_strip_goes_out_and_the_other_comes_with_a_flash(turn):
    change, scene = play("nbc", *PAIRS[turn])
    was, now = (bool(each.away_has_ball) for each in (scene.before, scene.after))
    # A column of each strip without a text.
    columns = {True: 100, False: 861}

    def strip(picture: np.ndarray, away: bool, row: int) -> np.ndarray:
        return foot(scene, picture)[row, columns[away]]

    def lighter(seconds: float, away: bool, whole: np.ndarray, light: int) -> bool:
        painted, usual = (
            strip(each, away, 118) for each in (change.paint(scene, seconds), whole)
        )
        wanted = np.minimum(usual[:3] + light, 255)
        return painted[3] == usual[3] and np.abs(painted[:3] - wanted).max() <= 2

    # Lighter for a moment.
    assert lighter(0.2, was, scene.old.whole, 20)
    # Pushed up under the line above it: its lower rows are gone first.
    going = change.paint(scene, 0.367)
    assert strip(going, was, 107)[3] > 150
    assert strip(going, was, 126)[3] <= 40
    for side in (True, False):
        for row in (108, 118, 128):
            assert strip(change.paint(scene, 0.4), side, row)[3] <= 1
    # The other one is pushed out the same way.
    coming = change.paint(scene, 0.4 + 0.067)
    assert strip(coming, now, 107)[3] > 200
    assert strip(coming, now, 131)[3] <= 20
    # It is all there while it is still light.
    assert lighter(0.6 + 0.067, now, scene.now, 14)


@pytest.mark.parametrize("style", ["netflix", WORLD])
def test_the_arrow_fades_over(style):
    change, scene = play(style, *PAIRS["the other team"])
    bar = scene.bar
    assert bar.away.ball is not None and bar.home.ball is not None
    was, comes = bar.away.ball, bar.home.ball

    def share(seconds: float, at_: tuple[float, float]) -> float:
        """Return how much there is of the arrow at this place."""
        painted, with_it, without = (
            color_at(scene, each, *at_).sum()
            for each in (
                change.paint(scene, seconds),
                scene.old.whole if at_ == was else scene.now,
                scene.now if at_ == was else scene.old.whole,
            )
        )
        return (painted - without) / (with_it - without)

    assert share(0, was) == pytest.approx(1)
    assert share(0.067, was) == pytest.approx(0.44, abs=0.02)
    assert share(0.2, was) == pytest.approx(0, abs=0.01)
    assert share(change.gone, comes) == pytest.approx(0, abs=0.01)
    assert share(change.gone + 0.1, comes) == pytest.approx(0.31, abs=0.02)
    assert share(change.gone + 0.2, comes) == pytest.approx(1)


@pytest.mark.parametrize(
    ("pair", "turns"),
    [
        ("the other team", 0.217),
        ("nobody before", 0.217),
        ("the other team after a kickoff", 0.267),
        ("a kickoff", ESPN_LOGO_TURNS),
    ],
)
def test_all_of_espn_changes_its_color_with_the_box(pair, turns):
    """The triangle, the edge around the box and the lines beside it."""
    before, then = PAIRS[pair]
    change, scene = play("espn", before, after(then, away_has_ball=False))
    beside = ~scene.written
    old, new = (foot(scene, each)[beside] for each in (scene.old.whole, scene.now))
    assert np.abs(old - new).max() > 15
    for seconds, wanted in ((0, old), (turns - 0.001, old), (turns + 0.001, new)):
        painted = foot(scene, change.paint(scene, seconds))[beside]
        assert np.abs(painted - wanted).max() <= 2


@pytest.mark.parametrize("away_had_ball", [True, False])
def test_nbcs_circle_changes_with_the_strips(away_had_ball):
    """Its edge is another one where a strip ends at it."""
    change, scene = play(
        "nbc",
        after(away_has_ball=away_had_ball),
        after(NEW_DOWN, away_has_ball=not away_had_ball),
    )
    old, new = (seen(foot(scene, each)) for each in (scene.old.whole, scene.now))
    edge = ~scene.outside_circle & (np.abs(old - new).max(axis=2) > 60)
    edge[:100] = False  # only the foot of the circle, below its digits
    halves = [edge.copy(), edge.copy()]
    halves[0][:, scene.width // 2 :] = halves[1][:, : scene.width // 2] = False
    first, then = halves if away_had_ball else halves[::-1]
    assert min(first.sum(), then.sum()) > 40

    def is_like(seconds: float, half: np.ndarray, wanted: np.ndarray) -> bool:
        painted = seen(foot(scene, change.paint(scene, seconds)))
        return bool(np.abs(painted - wanted)[half].max() <= 2)

    assert is_like(0.3, first, old) and is_like(0.3, then, old)
    # The first strip is gone, and the other one not there yet.
    assert is_like(0.4, first, new) and is_like(0.4, then, old)
    assert is_like(0.6, first, new) and is_like(0.6, then, new)


def test_nbcs_arrow_beside_the_name_comes_when_only_that_changes():
    change, scene = play("nbc", *PAIRS["the home team after nobody"])
    place = scene.find(*changes.NBC_NAME_MARK)

    def share(seconds: float) -> float:
        painted, old, now = (
            scene.cut(each, place)[..., :3].astype(int).sum()
            for each in (change.paint(scene, seconds), scene.old.whole, scene.now)
        )
        return (painted - old) / (now - old)

    assert share(change.gone) == pytest.approx(0, abs=0.01)
    assert share(change.gone + 0.1) == pytest.approx(0.31, abs=0.03)
    assert share(change.gone + 0.2) == pytest.approx(1, abs=0.01)


# The others have no box that ever has the color of a team.
@pytest.mark.parametrize("style", ["cbs", "fox", "espn"])
@pytest.mark.parametrize("pair", ["nobody before", "nobody after", "nobody at all"])
def test_the_box_has_its_own_color_while_nobody_has_the_ball(style, pair):
    change, scene = play(style, *PAIRS[pair])

    def color(seconds: float, display: Display) -> np.ndarray:
        """Return the color of the box for this score, beside all that is written."""
        shape = down_shape(scene.bar, display, scene.width) == 1
        for layers in (scene.old, scene.new):
            shape &= foot(scene, layers.text)[..., 3] == 0
        return np.median(foot(scene, change.paint(scene, seconds))[shape], axis=0)[:3]

    own, before, then = np.array(scene.bar.box_color), scene.before, scene.after
    # In the first picture after the start, and in the last one before the end.
    first, last = color(0.01, before), color(change.lasts - 0.01, then)
    for found, display in ((first, before), (last, then)):
        is_own = np.abs(found - own).max() < 40
        assert is_own == (display.away_has_ball is None)


def test_espns_logo_fades_in_over_the_text():
    change, scene = play("espn", FULL, KICKOFF)
    painted = foot(scene, change.paint(scene, 0.1))[..., :3]
    before, then = (foot(scene, each.whole)[..., :3] for each in (scene.old, scene.new))
    # The box, beside the texts: three tenths of the team's color are left.
    box = slice(12, 36), slice(385, 420)
    wanted = 0.3 * before[box] + 0.7 * then[box]
    assert np.abs(painted[box] - wanted).max() <= 2
    text = foot(scene, scene.old.text)[..., 3]
    logo = then.min(axis=2) > 200
    logo[:, :440] = logo[:, 545:] = logo[38:] = False
    # The logo where the old text is not: not all there yet.
    share = painted[logo & (text == 0)].mean() / then[logo & (text == 0)].mean()
    assert share == pytest.approx(0.75, abs=0.06)
    # All of the old text is still on top.
    assert painted[text == 255].min() >= 240
    # That fades faster than it came.
    late = foot(scene, change.paint(scene, 0.167))[..., :3]
    beside = (text == 255) & (then.max(axis=2) < 40)
    assert late[beside].mean() == pytest.approx(0.35 * 249 + 0.65 * 15, abs=12)


def test_netflix_is_written_letter_by_letter():
    change, scene = play("netflix", FULL, KICKOFF)
    logo = foot(scene, scene.new.text)[..., 3] > 128
    ends = np.flatnonzero(np.diff(np.pad(logo.any(axis=0), 1).astype(int)))
    letters = [slice(*pair) for pair in ends.reshape(-1, 2)]
    assert len(letters) == 7
    middle = (letters[0].start + letters[-1].stop) / 2
    for seconds, count in ((0.65, 2), (1.04, 5), (1.13, 6), (1.5, 7)):
        painted = foot(scene, change.paint(scene, seconds))
        red = (painted[..., 0] - painted[..., 2] > 90) & (painted[..., 0] > 120)
        red[:, : letters[0].start - 60] = red[:, letters[-1].stop + 60 :] = False
        # As many letters as that are all there: more than so much ink, less than one
        # more has.
        ink = [logo[:, letter].sum() for letter in letters]
        assert sum(ink[:count]) * 0.85 < red.sum() < sum(ink[: count + 1]) * 1.06
        # They are about in the middle of the place, as far as the pen got.
        columns = np.flatnonzero(red.sum(axis=0) > 2)
        there = letters[count - 1].stop - letters[0].start
        assert -3 <= columns[0] + there / 2 - middle <= 5


def test_netflixs_old_text_is_wiped_away_upward():
    change, scene = play("netflix", FULL, KICKOFF)
    box = slice(7, 45), slice(325, 560)

    def rows(seconds: float) -> np.ndarray:
        """Return the rows with something of the text."""
        painted = foot(scene, change.paint(scene, seconds))[box][..., :3]
        return np.flatnonzero((painted > 150).any(axis=(1, 2)))

    start = rows(0)
    for seconds, gone in ((0.067, 0.35), (0.1, 0.6)):
        now = rows(seconds)
        assert now[0] == start[0]
        assert len(now) == pytest.approx((1 - gone) * len(start), abs=1)
    assert not len(rows(change.gone))


@pytest.mark.parametrize("style", [PRIME, PRIME_PNFL])
def test_primes_banner_shrinks_into_its_place(style):
    change, scene = play(style, FULL, KICKOFF)
    x, y = 446.5, 30.7  # the middle of the banner

    def words(seconds: float) -> np.ndarray:
        """Return where the words are, which are darker than all else on the banner."""
        return foot(scene, change.paint(scene, seconds))[7:55, :, 1] < 60

    end = foot(scene, scene.now)[:, :, 1].astype(np.float32)
    for seconds, size in ((0.45, 1.8), (0.734, 1.2)):
        # The picture at the end, this much larger around its middle.
        way = np.array([[size, 0, x * (1 - size)], [0, size, y * (1 - size)]])
        large = cv2.warpAffine(end, way, end.shape[::-1])[7:55] < 60
        # Only the words themselves, without those that are repeated beside them.
        part = slice(None), slice(int(x - 40 * size), int(x + 40 * size))
        # Small letters are drawn up to a pixel higher or lower, which is larger here.
        alike = max(
            (np.roll(words(seconds), down, axis=0)[part] == large[part])[3:-3].mean()
            for down in (-2, -1, 0, 1, 2)
        )
        assert alike > 0.88
        # At any other size they are not alike.
        assert (words(change.lasts)[part] == large[part]).mean() < 0.8
    # The words that are repeated are gone in the end.
    beside = slice(None), slice(320, 350)
    assert words(0.5)[beside].mean() > 0.2
    assert words(change.lasts)[beside].mean() < 0.1


def test_both_primes_have_their_own_words():
    banners = [play(style, FULL, KICKOFF) for style in (PRIME, PRIME_PNFL)]
    one, other = (
        foot(scene, change.paint(scene, 0.45))[7:55, 320:570]
        for change, scene in banners
    )
    assert (np.abs(one - other).max(axis=2) > 60).mean() > 0.1


@pytest.mark.parametrize("away_has_ball", [True, False])
@pytest.mark.parametrize("style", ["fox", "nbc"])
def test_fox_and_nbc_close_the_box_before_a_kick(style, away_has_ball):
    down, kickoff = (
        after(each, away_has_ball=away_has_ball) for each in (FULL, KICKOFF)
    )
    over, scene_over = play(style, down, after(down, away_has_ball=not away_has_ball))
    closes, scene = play(style, down, kickoff)
    opens, scene_after = play(style, kickoff, down)
    assert closes.lasts + opens.lasts == pytest.approx(over.lasts)
    wide = scene.width // 2
    side = slice(0, wide - 90) if away_has_ball else slice(wide + 90, None)
    # On NBC only the strip: there is an arrow beside the name of the team that kicks.
    side = slice(104 if style == "nbc" else 0, None), side
    for seconds in (0.1, 0.25, 0.38):
        # As when it goes over to the other team.
        one, other = (
            seen(foot(each, change.paint(each, seconds)))[side]
            for change, each in ((closes, scene), (over, scene_over))
        )
        assert np.abs(one - other).max() <= 2
    for seconds in (0.1, 0.25, 0.3):
        shown = seen(foot(scene_after, opens.paint(scene_after, seconds)))[side]
        mirrored = play(style, after(down, away_has_ball=not away_has_ball), down)
        other = mirrored[0].paint(mirrored[1], closes.lasts + seconds)
        assert np.abs(shown - seen(foot(mirrored[1], other))[side]).max() <= 2


# ESPN has another one.
@pytest.mark.parametrize("style", [style for style in WAYS if style != "espn"])
def test_from_a_logo_to_a_down_is_the_usual_change(style):
    bar = BARS[style]
    usual = {pick(bar, *PAIRS[pair]) for pair in ("a new down", "the other team")}
    for before, then in (
        (KICKOFF, NEW_DOWN),
        (TWO_POINT, NEW_DOWN),
        (KICKOFF, TWO_POINT),
        (NEW_DOWN, TWO_POINT),
    ):
        change = pick(bar, before, then)
        if style in ("fox", "nbc") and before is KICKOFF:
            continue  # its box opens
        if (before, then) == (KICKOFF, TWO_POINT) and style == WORLD:
            continue  # it says the same
        assert change in usual


EXTRA_POINT = after(KICKOFF, play=Play.EXTRA_POINT)


def test_espn_has_another_change_only_from_its_logo():
    espn = BARS["espn"]
    usual, over = (
        pick(espn, *PAIRS[pair]) for pair in ("a new down", "the other team")
    )
    back = pick(espn, KICKOFF, NEW_DOWN)
    assert back is not None
    assert back not in (usual, over)
    for logo in (KICKOFF, EXTRA_POINT, TWO_POINT):
        assert pick(espn, logo, NEW_DOWN) == back
        # Another one while the ball goes over, as for a new down.
        for away_has_ball in (False, None):
            turned = after(NEW_DOWN, away_has_ball=away_has_ball)
            assert pick(espn, logo, turned) not in (usual, over, back, None)
        # From one logo to the other nothing changes, and a penalty is there at once.
        assert pick(espn, logo, KICKOFF) is None
        assert pick(espn, logo, after(logo, flag=True)) is None
        # FLAG was there instead of the logo.
        assert pick(espn, after(logo, flag=True), NEW_DOWN) == usual


def test_espns_box_gets_its_color_back_after_the_logo():
    change, scene = play("espn", *PAIRS["after a kickoff"])
    # At one end of the box, where nothing is ever written.
    end = 24, 388
    black, team = (foot(scene, each.whole)[end][:3] for each in (scene.old, scene.new))
    assert black.max() < 40 < team.max() - 60
    for seconds, share, light in (
        (0, 0, 0),
        (0.133, 0, 0.47),
        (0.234, 0.2, 0.77),
        (0.3, 0.77, 0.75),
        (0.4, 0.915, 0.59),
        (0.6, 1, 0),
    ):
        box = black + (team - black) * share
        wanted = box + (255 - box) * light * 0.75
        painted = foot(scene, change.paint(scene, seconds))[end][:3]
        assert np.abs(painted - wanted).max() <= 14


def test_espns_logo_fades_while_the_box_gets_lighter():
    change, scene = play("espn", KICKOFF, NEW_DOWN)
    light = foot(scene, scene.old.whole)[12:37, 436:548, :3].min(axis=2)
    text = foot(scene, scene.new.text)[12:37, 436:548, 3]
    logo, box = (light > 230) & (text == 0), (light < 30) & (text == 0)

    def share(seconds: float, there: np.ndarray) -> float:
        """Return how much there is of what is written here, against the box."""
        painted = foot(scene, change.paint(scene, seconds))[12:37, 436:548, :3]
        beside = painted[box].mean()
        return (painted[there].mean() - beside) / (250 - beside)

    for seconds, wanted in ((0.067, 0.97), (0.133, 0.76), (0.2, 0.42), (0.3, 0)):
        assert share(seconds, logo) == pytest.approx(wanted, abs=0.06)
    new = (text == 255) & (light < 30)
    for seconds, wanted in ((0.167, 0), (0.234, 0.5), (0.267, 0.7), (0.3, 1)):
        assert share(seconds, new) == pytest.approx(wanted, abs=0.06)
    assert change.readable == 0.3


def test_the_week_and_the_league_slide():
    bar, week = BARS[WORLD], after(KICKOFF, week=16)
    league = after(week, shows_league=True)
    slides = pick(bar, FULL, NEW_DOWN)
    assert pick(bar, week, league) == pick(bar, league, week) == slides
    assert pick(bar, FULL, week) == slides


def test_the_logo_of_cbs_comes_on_its_own_gray():
    change, scene = play("cbs", FULL, KICKOFF)
    gray = foot(scene, scene.now)[5, 270, :3]
    # The seam and what is inside it, in a row above the logo.
    painted = foot(scene, change.paint(scene, 0.2))[5, :, :3]
    assert np.abs(painted[CBS_MIDDLE + 10] - gray).max() <= 6
    assert np.abs(painted[CBS_MIDDLE + 37] - gray * 0.76).max() <= 6
    # And back to a down.
    change, scene = play("cbs", KICKOFF, NEW_DOWN)
    painted = foot(scene, change.paint(scene, 0.2))[5, :, :3]
    blue = foot(scene, scene.new.empty)[5, CBS_MIDDLE + 10, :3]
    assert np.abs(painted[CBS_MIDDLE + 10] - blue).max() <= 6
    assert np.abs(painted[CBS_MIDDLE + 60] - gray).max() <= 6


@pytest.mark.parametrize(("ours", "theirs"), [(PRIME, PRIME_PNFL), (WORLD, WORLD_PNFL)])
def test_the_leagues_versions_do_the_same(ours, theirs):
    for before, then in PAIRS.values():
        assert pick(BARS[ours], before, then) == pick(BARS[theirs], before, then)


def test_nothing_changes_with_a_penalty_or_a_clock():
    bar = BARS["cbs"]
    for flagged in (after(flag=True), after(flag=True, away_has_ball=False)):
        assert pick(bar, FULL, flagged) is None
        assert pick(bar, after(flag=True), flagged) is None
    assert (
        pick(bar, FULL, after(seconds_left=105, play_clock=8, away_points=16)) is None
    )
