"""Drawing the networks' score bars."""

import dataclasses
import tomllib
from importlib.resources import files
from io import BytesIO
from math import ceil, floor
from pathlib import Path

import cv2
import numpy as np
import pytest
from PIL import Image

from athc.scorebug import bars, teams
from athc.scorebug.bar_overlay import LEAST_WIDTH
from athc.scorebug.bars import (
    ARTS,
    BARS,
    CBS_RECORD,
    DARK,
    FLEX,
    FLEX_WIDE,
    OWN_FONTS,
    PRIME,
    PRIME_PNFL,
    TEXT_EDGE_OPACITY,
    TINT_LIGHT,
    WIDE,
    WORLD,
    WORLD_PNFL,
    Words,
    _font,
    _open,
    _tint,
    bar_height,
    bar_rows,
    draw_bar,
    draw_layers,
    lay_on_ground,
    picture_rows,
    record_color,
    straight_rows,
    team_color,
)
from athc.scorebug.display import OVERTIME, Display, Play, ordinal
from athc.scorebug.logos import LOGOS
from athc.scorebug.look import MOST, SMALLEST_SHARE, Look
from athc.scorebug.picture import GAME_WIDTH
from athc.scorebug.teams import (
    NFL_CLASSIC_COLORS,
    NFL_MODERN_COLORS,
    PNFL_COLORS,
    Color,
    Pair,
    find_team,
)
from tests.unit.scorebug.conftest import NETWORKS

# Teams with logos of very different shapes, and where they play.
CITY = {
    "patriots": "New England",
    "chargers": "Los Angeles",
    "vikings": "Minnesota",
    "saints": "New Orleans",
    "steelers": "Pittsburgh",
    "giants": "New York",
    "cowboys": "Dallas",
    "bengals": "Cincinnati",
    "panthers": "Carolina",
    "jets": "New York",
}
FULL = Display("Miami", 9, "San Diego", 42, 4, 106, 3, 2, 1, 10, 9, True, 16)
KICKOFF = dataclasses.replace(FULL, down=None, to_go=None, play=Play.KICKOFF)
WIDTH = 500


def pixels(style: str, display: Display, width: int = WIDTH, art: str = "helmet"):
    return np.asarray(draw_bar(BARS[style], display, width, art)).astype(int)


def changed(
    style: str, before: Display = FULL, width: int = WIDTH, /, **changes
) -> np.ndarray:
    """Return which pixels change with these values."""
    after = dataclasses.replace(before, **changes)
    difference = np.abs(pixels(style, before, width) - pixels(style, after, width))
    return difference.max(axis=2) > 0


def color_of(style: str, city: str) -> Color:
    """Return the color that a city's team has in this style, with its helmet."""
    team = find_team(city)
    return team_color(BARS[style], team, "helmet")


def _picture(name: str) -> BytesIO:
    file = files("athc.scorebug").joinpath("images", "bars", f"{name}.png")
    return BytesIO(file.read_bytes())


def _plate_width(style: str) -> int:
    return Image.open(_picture(BARS[style].plate)).width


@pytest.mark.parametrize("style", NETWORKS)
@pytest.mark.parametrize("width", [500])
def test_draws_at_any_size(style, width):
    image = pixels(style, FULL, width)
    assert image.shape[1] == width
    assert image.shape[0] == pytest.approx(bar_height(BARS[style], width), abs=1)
    assert image[..., 3].max() == 255


@pytest.mark.parametrize("style", BARS)
def test_draws_the_last_seconds_at_any_size(style):
    late = dataclasses.replace(FULL, play_clock=5)
    for width in (*range(LEAST_WIDTH, 160, 3), *range(160, 1900, 29)):
        assert pixels(style, late, width).shape[1] == width


@pytest.mark.parametrize("style", NETWORKS)
def test_fits_in_the_game_picture(style):
    bar = BARS[style]
    # At its usual size, and at the largest, where it is as wide as the game at most.
    largest = min(bar.width * Look(style, MOST).share, GAME_WIDTH)
    for width in (bar.width, largest):
        assert bar.center_x - width / 2 >= 0
        assert bar.center_x + width / 2 <= 616
    assert bar.bottom <= 480


@pytest.mark.parametrize("style", NETWORKS)
@pytest.mark.parametrize(
    "change",
    [
        {"home_points": 41},
        {"away_name": "Denver"},
        {"home_name": "Chicago"},
        {"quarter": 3},
        {"down": 2},
        {"to_go": 9},
        {"play_clock": 8},
    ],
    ids=lambda change: next(iter(change)),
)
def test_shows_everything_it_is_told(style, change):
    assert changed(style, **change).any()


@pytest.mark.parametrize("style", NETWORKS)
def test_writes_ot_in_overtime(style, monkeypatch):
    written = []
    write = bars._Canvas.write

    def note(self, words, *parts):
        if words is BARS[style].quarter:
            written.append(parts)
        write(self, words, *parts)

    monkeypatch.setattr(bars._Canvas, "write", note)
    draw_bar(BARS[style], dataclasses.replace(FULL, quarter=OVERTIME), 400)
    assert written == [(("OT", "overtime"),)]


def test_fox_leaves_nothing_of_its_usual_timeouts_in_overtime():
    # Not even a soft edge that can be seen, at any size. On the bare plate, where
    # nothing else is near them.
    bar, plate = BARS["fox"], bars._open("bars/fox.png")
    _, high = bar.timeout_size
    for width in (*range(LEAST_WIDTH, 160, 3), *range(160, 1900, 29), 150, 198, 288):
        canvas = bars._Canvas(bar, plate, width)
        scale = canvas.scale
        for side in (bar.away, bar.home):
            canvas.move_timeouts(side)
            solid = np.asarray(canvas.image)[..., 3] > 16
            usual = [x for x, _ in side.timeouts]
            new = [x for x, _ in side.overtime_timeouts]
            y = side.timeouts[0][1]
            rows = slice(floor((y - 8) * scale), ceil((y + high + 8) * scale) + 1)
            # A mark starts 3 into its place and ends 33 into it. Where the usual ones
            # were, left of the new ones and right of them:
            before = slice(
                floor((min(usual) + 3) * scale), floor((min(new) + 3) * scale) - 2
            )
            after = slice(
                ceil((max(new) + 33) * scale) + 2, ceil((max(usual) + 33) * scale)
            )
            assert not solid[rows, before].any(), width
            assert not solid[rows, after].any(), width


def marks(style: str, team: str, display: Display) -> list[tuple[int, int, bool]]:
    """Return where a team's timeout marks start and end, and whether each is lit."""
    bar, width = BARS[style], _plate_width(style)
    side = bar.away if team == "away" else bar.home
    wide, high = bar.timeout_size
    places = [x for x, _ in (*side.timeouts, *side.overtime_timeouts)]
    left, right = round(min(places)) - 6, round(max(places) + wide) + 6
    row = round(side.timeouts[0][1] + high / 2)
    line = pixels(style, display, width)[row, left:right]
    found, start = [], None
    for x, solid in enumerate([*(line[:, 3] > 128), False]):
        if solid and start is None:
            start = x
        elif not solid and start is not None:
            is_lit = bool(line[start:x, :3].min(axis=1).max() > 200)
            found.append((left + start, left + x, is_lit))
            start = None
    return found


@pytest.mark.parametrize("team", ["away", "home"])
def test_fox_has_three_timeout_marks_in_the_four_quarters(team):
    found = marks("fox", team, dataclasses.replace(FULL, quarter=4))
    assert len(found) == 3


@pytest.mark.parametrize(
    ("team", "left", "lit"),
    [
        ("away", None, 0),
        ("away", 0, 0),
        ("away", 1, 1),
        ("away", 2, 2),
        ("away", 3, 2),
        ("home", 1, 1),
    ],
)
def test_fox_has_two_timeout_marks_in_overtime(team, left, lit):
    # The third is gone, not dark, and the two are closer to the middle of the score.
    bar = BARS["fox"]
    side = bar.away if team == "away" else bar.home
    display = dataclasses.replace(FULL, quarter=OVERTIME, **{f"{team}_timeouts": left})
    found = marks("fox", team, display)
    assert len(found) == len(side.overtime_timeouts) == 2
    # Each is as far from its place as the usual ones are from theirs.
    usual = marks("fox", team, dataclasses.replace(FULL, quarter=4))
    offset = usual[0][0] - side.timeouts[0][0]
    for (start, _, _), (x, _) in zip(found, side.overtime_timeouts, strict=True):
        assert start - x == pytest.approx(offset, abs=1.5)
    # The right one is used first, as in the four quarters.
    assert [is_lit for _, _, is_lit in found] == [number < lit for number in range(2)]


@pytest.mark.parametrize(
    ("team", "places"), [("away", (259, 296.5)), ("home", (539.5, 577))]
)
def test_fox_has_its_overtime_timeouts_where_the_network_has_them(team, places):
    side = BARS["fox"].away if team == "away" else BARS["fox"].home
    assert tuple(x for x, _ in side.overtime_timeouts) == places
    assert {y for _, y in side.overtime_timeouts} == {side.timeouts[0][1]}


@pytest.mark.parametrize("style", sorted(set(NETWORKS) - {"fox"}))
def test_only_fox_has_other_timeout_marks_in_overtime(style):
    width = _plate_width(style)
    lit = []
    for quarter in (4, OVERTIME):
        none_left = dataclasses.replace(
            FULL, quarter=quarter, away_timeouts=0, home_timeouts=0
        )
        lit.append(changed(style, none_left, width, away_timeouts=2, home_timeouts=2))
        assert not BARS[style].away.overtime_timeouts
        assert not BARS[style].home.overtime_timeouts
    assert (lit[0] == lit[1]).all()


@pytest.mark.parametrize("style", NETWORKS)
def test_each_team_stays_on_its_own_side(style):
    world = style == WORLD
    middle = round(WIDTH * (0.55 if world else 0.5))
    # The down's box takes the color of the team with the ball, so nobody has it here.
    loose = dataclasses.replace(FULL, away_has_ball=None)
    away = changed(style, loose, away_name="Denver", away_points=28)
    assert not away[:, middle:].any()
    left_out = middle - round(WIDTH * 0.25) if world else middle
    home = changed(style, loose, home_name="Denver", home_points=28)
    assert not home[:, :left_out].any()


@pytest.mark.parametrize("style", NETWORKS)
def test_nothing_is_whiter_than_on_the_network(style):
    bar = BARS[style]
    whites = [bar.white, bar.timeout_white or bar.white]
    assert max(max(white) for white in whites) < 255
    # A one, as its middle is all stroke.
    display = dataclasses.replace(FULL, away_points=1, away_name="Denver")
    image = pixels(style, display, 4 * _plate_width(style))[..., :3]
    x, y = (round(4 * each) for each in bar.away.score.middle)
    near = image[y - 8 : y + 8, x - 24 : x + 24].reshape(-1, 3)
    brightest = near[near.min(axis=1).argmax()]
    # One that fades has its white in the middle, and is a little lighter above it.
    slack = 2 if bar.away.score.fade else 0
    assert np.abs(brightest - bar.white).max() <= slack


def test_fox_scores_get_darker_downwards():
    display = dataclasses.replace(FULL, away_points=1, away_name="Denver")
    bar = BARS["fox"]
    image = pixels("fox", display, 4 * _plate_width("fox"))[..., :3]
    x, y = (round(4 * each) for each in bar.away.score.middle)
    lights = [
        image[y + off, x - 24 : x + 24].min(axis=1).max() for off in (-120, 0, 120)
    ]
    assert lights[0] > lights[1] + 10 > lights[2] + 20


def test_fox_texts_have_only_a_faint_edge():
    bar = BARS["fox"]
    width = _plate_width("fox")
    plain = dataclasses.replace(bar, text_edge=False)
    with_edge, without = (
        np.asarray(draw_bar(each, FULL, width)).astype(int)[..., 3]
        for each in (bar, plain)
    )
    x, y = (round(each) for each in bar.away.score.middle)
    around = with_edge[y - 50 : y + 50, x - 40 : x + 40]
    edge = around - without[y - 50 : y + 50, x - 40 : x + 40]
    assert 40 < edge.max() <= TEXT_EDGE_OPACITY
    # Thin: beside the digits there is nothing.
    assert (edge > 10).mean() < 0.25


@pytest.mark.parametrize("style", NETWORKS)
def test_shows_which_team_has_the_ball(style):
    assert changed(style, away_has_ball=False).any()
    assert changed(style, away_has_ball=None).any()


@pytest.mark.parametrize("style", ["cbs", "espn"])
def test_the_downs_box_has_the_color_of_the_team_with_the_ball(style):
    bar = BARS[style]
    width = _plate_width(style)
    # Left of the words.
    x, y = (bar.down.middle[0] - 98) / width, bar.down.middle[1] / width
    for away_has_ball, city in ((True, "Miami"), (False, "San Diego")):
        display = dataclasses.replace(FULL, away_has_ball=away_has_ball)
        shown = pixels(style, display, width)[round(y * width), round(x * width), :3]
        color = np.array(color_of(style, city))
        # The same mix of colors, whatever the shading.
        assert np.corrcoef(shown, color)[0, 1] > 0.98


@pytest.mark.parametrize("style", ["fox", "nbc"])
def test_the_downs_box_moves_to_the_team_with_the_ball(style):
    bar = BARS[style]
    assert bar.away_down is not None
    home = dataclasses.replace(FULL, away_has_ball=False)
    row = bar.down.middle[1]
    for display, here, there in (
        (FULL, bar.away_down, bar.down),
        (home, bar.down, bar.away_down),
    ):
        opaque = np.asarray(draw_bar(bar, display, _plate_width(style)))[..., 3]
        # Inside the box, wherever its text starts.
        inside, outside = (
            round(words.middle[0] + words.room * (0.4 - words.before))
            for words in (here, there)
        )
        assert opaque[round(row), inside] > 200
        assert opaque[round(row), outside] == 0


@pytest.mark.parametrize("name", OWN_FONTS)
def test_own_fonts_come_with_the_program(name):
    font = _font(name, 40)
    _, top, _, bottom = font.getbbox("0")
    # That of CBS's records takes up a part of one more row at its top and at its foot.
    assert bottom - top == pytest.approx(40, abs=2 if name == CBS_RECORD else 1.5)
    # Its license has to come along.
    family = "RobotoFlex" if name != WIDE else "EncodeSansExpanded"
    license = files("athc.scorebug").joinpath("fonts", f"{family}-OFL.txt")
    assert "SIL Open Font License" in license.read_text(encoding="utf-8")


def test_every_picture_and_font_comes_with_the_program():
    root = Path(__file__).parents[3]
    settings = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    taken_along = settings["tool"]["setuptools"]["package-data"]["athc.scorebug"]
    package = root / "src" / "athc" / "scorebug"
    # The SVGs are the drawings the logos are made from; the program never reads them.
    others = [
        file.relative_to(package)
        for file in package.rglob("*")
        if file.is_file() and file.suffix not in (".py", ".pyc", ".svg")
    ]
    assert others
    left_out = [
        file
        for file in others
        if not any(file.full_match(pattern) for pattern in taken_along)
    ]
    assert left_out == []


def test_netflix_has_a_wide_and_a_narrower_font():
    # They come from the same file, so only their settings make them differ.
    assert _font(FLEX_WIDE, 40).getlength("40") > _font(FLEX, 40).getlength("40") * 1.1


def test_nbc_has_no_box_without_a_down():
    kick = dataclasses.replace(FULL, down=None, to_go=None)
    bar = BARS["nbc"]
    opaque = np.asarray(draw_bar(bar, kick, _plate_width("nbc")))[..., 3]
    assert opaque[round(bar.down.middle[1]), [144, 648]].max() == 0


# The game gives no down for a kickoff, an extra point or a two-point play. A down that
# is there but cannot be read has none either, but is an ordinary play.
NO_DOWN = dataclasses.replace(FULL, down=None, to_go=None)
KICKS = (Play.KICKOFF, Play.EXTRA_POINT)
# Where a picture of the network's own lies where the down was: its name, or its show's.
# It lies there on an extra point too, and on ESPN on a two-point play, and looks the
# same: that has tests of its own.
PICTURES = [(style, Play.KICKOFF) for style in ("cbs", "espn", "netflix", "prime")]
# What is written where the down was, in the letters of the down.
TEXTS = [
    ("cbs", Play.TWO_POINT, (("2-PT ATTEMPT", "big"),)),
    ("fox", Play.TWO_POINT, (("2", "big"), ("PT", "small"), (" ATTEMPT", "big"))),
    ("nbc", Play.TWO_POINT, (("2-PT ATTEMPT", "big"),)),
    ("prime", Play.TWO_POINT, (("2-PT TRY", "big"),)),
    ("netflix", Play.TWO_POINT, (("2-POINT TRY", "big"),)),
]
SHOWN = [*PICTURES, *((style, play) for style, play, _ in TEXTS)]


def no_down(play: Play = Play.KICKOFF, **changes) -> Display:
    return dataclasses.replace(NO_DOWN, play=play, **changes)


def written(style: str, display: Display) -> list[tuple[Words, tuple]]:
    """Return every text that a bar writes for this display, with its place."""
    texts = []
    write = bars._Canvas.write

    def note(self, words, *parts):
        texts.append((words, parts))
        write(self, words, *parts)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(bars._Canvas, "write", note)
        draw_bar(BARS[style], display, _plate_width(style))
    return texts


@pytest.mark.parametrize(("style", "play"), PICTURES)
def test_the_networks_name_lies_where_the_down_was(style, play):
    bar, width = BARS[style], _plate_width(style)
    nobody = dataclasses.replace(NO_DOWN, away_has_ball=None)
    name = changed(style, nobody, width, play=play)
    assert name.any()
    rows, columns = np.nonzero(name)
    # Between the scores and above the clock.
    assert columns.min() > bar.away.score.middle[0]
    assert columns.max() < bar.home.score.middle[0]
    assert rows.max() < bar.clock.middle[1] - bar.clock.height / 2


@pytest.mark.parametrize(
    ("style", "play", "text", "away_has_ball"),
    [
        *((*each, True) for each in TEXTS),
        # Only their box is on the side of the team with the ball.
        *((*each, False) for each in TEXTS if each[0] in ("fox", "nbc")),
    ],
)
def test_writes_what_the_network_writes_without_a_down(
    style, play, text, away_has_ball
):
    bar = BARS[style]
    place = (bar.away_down if away_has_ball else None) or bar.down
    display = no_down(play, away_has_ball=away_has_ball)
    here = [
        parts
        for words, parts in written(style, display)
        if (words.middle, words.height) == (place.middle, place.height)
    ]
    assert here == [text]
    assert changed(style, NO_DOWN, play=play).any()


@pytest.mark.parametrize("style", NETWORKS)
def test_a_kickoff_and_an_extra_point_look_the_same(style):
    kickoff, extra_point = (pixels(style, no_down(play)) for play in KICKS)
    assert (kickoff == extra_point).all()


@pytest.mark.parametrize("style", ["espn", "world"])
def test_a_two_point_play_only_adds_a_tab_where_the_network_has_no_more(style):
    # ESPN has its name on all three, and the world feed its week.
    kick, two_point = (
        pixels(style, no_down(play)) for play in (Play.EXTRA_POINT, Play.TWO_POINT)
    )
    assert two_point.shape[0] > kick.shape[0]
    assert (two_point[-kick.shape[0] :] == kick).all()


@pytest.mark.parametrize(
    ("style", "play"),
    [
        ("fox", Play.KICKOFF),
        ("nbc", Play.TWO_POINT),
        ("espn", Play.TWO_POINT),
    ],
)
def test_a_down_goes_before_the_kind_of_play(style, play):
    assert not changed(style, FULL, play=play).any()


@pytest.mark.parametrize("style", ["nbc", "world"])
def test_looks_as_before_where_the_network_has_nothing_else(style):
    # NBC has no box on a kick, and the world feed its week.
    assert not changed(style, NO_DOWN, play=Play.KICKOFF).any()


@pytest.mark.parametrize("away_has_ball", [True, False, None])
def test_cbs_has_its_name_on_gray_whoever_has_the_ball(away_has_ball):
    bar, width = BARS["cbs"], _plate_width("cbs")
    display = no_down(away_has_ball=away_has_ball)
    image = pixels("cbs", display, width)[..., :3]
    x, y = (round(value) for value in bar.down.middle)
    # Left of the name: dark gray, and no team's color.
    for row in (y - 20, y, y + 20):
        edge = image[row, x - 130]
        assert edge.max() - edge.min() < 8
        assert 25 < edge.mean() < 90
    # The name itself is light.
    letters = image[y - 12 : y + 12, x - 110 : x + 110]
    assert letters.min(axis=2).max() > 170


@pytest.mark.parametrize(
    ("away_has_ball", "city"), [(True, "Miami"), (False, "San Diego")]
)
def test_cbs_writes_a_two_point_play_on_the_color_of_the_team(away_has_ball, city):
    bar, width = BARS["cbs"], _plate_width("cbs")
    display = no_down(Play.TWO_POINT, away_has_ball=away_has_ball)
    x, y = (round(value) for value in bar.down.middle)
    # At the left end of the box.
    shown = pixels("cbs", display, width)[y, x - 140, :3]
    assert np.corrcoef(shown, np.array(color_of("cbs", city)))[0, 1] > 0.98


@pytest.mark.parametrize("away_has_ball", [True, False, None])
def test_espn_has_its_name_on_a_dark_tab_whoever_has_the_ball(away_has_ball):
    bar, width = BARS["espn"], _plate_width("espn")
    display = no_down(away_has_ball=away_has_ball)
    image = pixels("espn", display, width)[..., :3]
    x, y = (round(value) for value in bar.down.middle)
    # At both ends of the tab, where it has a team's color while there is a down.
    for place in (x - 80, x + 80):
        edge = image[y, place]
        assert edge.max() < 50
        assert edge.max() - edge.min() < 8
    letters = image[y - 12 : y + 12, x - 60 : x + 60]
    assert letters.min(axis=2).max() > 200


def test_netflix_has_its_name_in_red_on_a_kick():
    width = _plate_width("netflix")
    nobody = dataclasses.replace(NO_DOWN, away_has_ball=None)
    before = pixels("netflix", nobody, width)[..., :3]
    after = pixels("netflix", no_down(away_has_ball=None), width)[..., :3]
    name = (before != after).any(axis=2)
    red, green, blue = after[name].T
    # Its letters are thin, with soft edges: this many pixels of them are full red.
    strong = (red > 200) & (green < 60) & (blue < 60)
    assert strong.sum() > 500
    # The dark bar gets redder wherever the name is, and nowhere greener or bluer.
    assert (after[name] - before[name])[:, 0].min() >= 0
    assert (after[name] - before[name])[:, 1:].max() <= 0


def test_netflix_has_no_arrow_on_a_kick():
    assert not changed("netflix", no_down(), away_has_ball=None).any()
    # While the down cannot be read, it stays.
    assert changed("netflix", NO_DOWN, away_has_ball=None).any()


def test_netflix_has_words_of_its_own_on_a_two_point_play():
    # No real picture of one exists yet. So no name in red, and the arrow as on a down.
    bar, width = BARS["netflix"], _plate_width("netflix")
    two_point = no_down(Play.TWO_POINT)
    left, right = (round(side.score.middle[0]) for side in (bar.away, bar.home))
    above_the_clock = round(bar.clock.middle[1] - bar.clock.height / 2)
    part = pixels("netflix", two_point, width)[:above_the_clock, left:right, :3]
    red, green, blue = part.reshape(-1, 3).T
    assert not ((red > 200) & (green < 60) & (blue < 60)).any()
    assert changed("netflix", two_point, away_has_ball=None).any()


@pytest.mark.parametrize("away_has_ball", [True, False, None])
def test_prime_has_a_blue_banner_over_its_mark_and_the_downs_box(away_has_ball):
    bar, width = BARS["prime"], _plate_width("prime")
    display = no_down(away_has_ball=away_has_ball)
    image = pixels("prime", display, width)[..., :3]
    x, y = (round(value) for value in bar.down.middle)
    # Where TNF was, and at the right end of the white box for the down: Prime's own
    # blue, whoever has the ball.
    for place in (x - 180, x - 145, x + 80, x + 100):
        red, _, blue = image[y, place]
        assert blue > 180 and blue > red + 80


def test_prime_writes_thursday_night_above_football():
    rows = [
        (parts, words)
        for words, parts in written("prime", no_down())
        if words.font == bars.FLEX_SLANTED
    ]
    (first, top), (second, bottom) = rows
    assert first == (("THURSDAY NIGHT", "big"),)
    assert second == (("FOOTBALL", "big"),)
    # Football is on the bottom row, in the same letters.
    assert bottom.middle[1] >= top.middle[1] + top.height
    assert top.height == bottom.height
    assert top.color == bottom.color
    assert top.closer == bottom.closer > 0


def test_prime_writes_a_two_point_play_in_its_white_box_beside_its_mark():
    bar, width = BARS["prime"], _plate_width("prime")
    image = pixels("prime", no_down(Play.TWO_POINT), width)[..., :3]
    x, y = (round(value) for value in bar.down.middle)
    # The white box at its right end, and no blue banner where TNF is.
    assert image[y, x + 90].min() > 180
    red, _, blue = image[y, x - 145]
    assert not (blue > 180 and blue > red + 80)


def test_fox_has_no_box_and_no_play_clock_on_a_kick():
    bar, width = BARS["fox"], _plate_width("fox")
    assert bar.away_down is not None
    row = round(bar.down.middle[1])
    inside = [
        round(words.middle[0] + words.room * (0.4 - words.before))
        for words in (bar.away_down, bar.down)
    ]
    for away_has_ball in (True, False, None):
        display = no_down(away_has_ball=away_has_ball)
        assert pixels("fox", display, width)[row, inside, 3].max() == 0
    # Its play clock is in the box, and goes with it.
    assert not changed("fox", no_down(), width, play_clock=None).any()


def test_fox_keeps_its_box_while_the_down_cannot_be_read():
    bar, width = BARS["fox"], _plate_width("fox")
    assert bar.away_down is not None
    row = round(bar.down.middle[1])
    inside = round(bar.away_down.middle[0] + bar.away_down.room * 0.4)
    assert pixels("fox", NO_DOWN, width)[row, inside, 3] > 200
    assert changed("fox", NO_DOWN, width, play_clock=None).any()


@pytest.mark.parametrize("style", ["fox", "nbc"])
def test_a_two_point_play_is_in_the_box_of_the_team_with_the_ball(style):
    bar, width = BARS[style], _plate_width(style)
    assert bar.away_down is not None
    row = round(bar.down.middle[1])
    for away_has_ball, here, there in (
        (True, bar.away_down, bar.down),
        (False, bar.down, bar.away_down),
    ):
        display = no_down(Play.TWO_POINT, away_has_ball=away_has_ball)
        opaque = pixels(style, display, width)[..., 3]
        # Inside the box, wherever its text starts.
        inside, outside = (
            round(words.middle[0] + words.room * (0.4 - words.before))
            for words in (here, there)
        )
        assert opaque[row, inside] > 200
        assert opaque[row, outside] == 0


def test_fox_keeps_its_play_clock_on_a_two_point_play():
    two_point = no_down(Play.TWO_POINT)
    assert changed("fox", two_point, _plate_width("fox"), play_clock=None).any()


def fox_box(seconds: int, size: int = 4) -> tuple[np.ndarray, int]:
    """Return FOX's box above the home team, enlarged, and where its play clock starts.

    From before the down to after the play clock, with this many seconds on it.
    """
    bar = BARS["fox"]
    clock = bar.play_clock
    assert clock is not None
    display = dataclasses.replace(FULL, away_has_ball=False, play_clock=seconds)
    image = pixels("fox", display, size * _plate_width("fox"))[..., :3]
    top, bottom = (round(size * (clock.middle[1] + off)) for off in (-18, 18))
    left = round(size * (bar.down.middle[0] - 6))
    font = _font(clock.font or bar.font, clock.height)
    starts = round(size * (clock.middle[0] - font.getlength(":00") - 3)) - left
    return image[top:bottom, left : round(size * (clock.middle[0] + 10))], starts


def reds(part: np.ndarray) -> np.ndarray:
    """Return where a picture is red: far more red than green and blue."""
    return (part[..., 0] > 150) & (part[..., 0] - part[..., 1:].max(axis=2) > 60)


@pytest.mark.parametrize(
    ("seconds", "is_red"), [(6, False), (5, True), (4, True), (0, True)]
)
def test_fox_writes_the_last_seconds_of_its_play_clock_in_red(seconds, is_red):
    late = BARS["fox"].late_digits
    assert late is not None and late.start == 5
    box, starts = fox_box(seconds)
    red = reds(box)
    # Nothing before the play clock is ever red.
    assert not red[:, :starts].any()
    assert (red.sum() > 400) == is_red
    assert red.any() == is_red


@pytest.mark.parametrize("style", ["espn", "world"])
def test_still_shows_who_has_the_ball_where_the_network_does(style):
    with_the_ball, without = (
        pixels(style, no_down(away_has_ball=has_ball)) for has_ball in (True, None)
    )
    assert (with_the_ball != without).any()


@pytest.mark.parametrize("style", ["cbs", "espn", "netflix", "prime"])
def test_the_play_clock_stays_where_it_is_not_in_the_box(style):
    assert changed(style, no_down(), play_clock=None).any()


@pytest.mark.parametrize(("style", "play"), SHOWN)
@pytest.mark.parametrize("share", [SMALLEST_SHARE, 1])
def test_nothing_without_a_down_reaches_beyond_the_bar(style, play, share):
    # The game is this many times its own size in a window of 1920 pixels.
    width = round(3 * BARS[style].width * share)
    with_a_down, without = (
        pixels(style, display, width)[..., 3] for display in (FULL, no_down(play))
    )
    # The bar itself: ESPN has a tab above it on a two-point play.
    without = without[-with_a_down.shape[0] :]
    assert (without[with_a_down == 0] == 0).all()


@pytest.mark.parametrize(
    ("style", "play"),
    # The last one has a tab above the bar.
    [*SHOWN, ("espn", Play.TWO_POINT)],
)
def test_draws_without_a_down_at_any_size(style, play):
    for width in (*range(LEAST_WIDTH, 160, 3), *range(160, 1900, 29)):
        assert pixels(style, no_down(play), width).shape[1] == width


@pytest.mark.parametrize("style", ["espn", "world"])
@pytest.mark.parametrize("away_has_ball", [True, False])
def test_a_two_point_play_has_a_tab_above_the_team_with_the_ball(style, away_has_ball):
    bar, width = BARS[style], _plate_width(style)
    display = no_down(Play.TWO_POINT, away_has_ball=away_has_ball)
    image = pixels(style, display, width)
    above = image.shape[0] - bar_rows(bar, width)
    assert above > 0
    solid = np.flatnonzero((image[:above, :, 3] > 128).any(axis=0))
    # Over that team's score, and not over the other team's.
    own, other = bar.away.score.middle[0], bar.home.score.middle[0]
    if not away_has_ball:
        own, other = other, own
    assert solid.min() < own < solid.max()
    assert not solid.min() < other < solid.max()


@pytest.mark.parametrize("style", ["espn", "world"])
def test_no_tab_stands_above_the_bar_on_any_other_play(style):
    width = _plate_width(style)
    nobody = no_down(Play.TWO_POINT, away_has_ball=None)
    for display in (FULL, *(no_down(play) for play in KICKS), nobody):
        assert pixels(style, display, width).shape[0] == bar_rows(BARS[style], width)


@pytest.mark.parametrize("style", ["espn", "world"])
def test_the_bar_below_a_tab_is_as_without_it(style):
    bar = BARS[style]
    plain = dataclasses.replace(bar, two_point_tab=None)
    display = no_down(Play.TWO_POINT, away_record="12-1", home_record="5-6-1")
    for width in (LEAST_WIDTH, 61, 200, WIDTH, _plate_width(style), 1400):
        with_tab, without = (
            np.asarray(draw_bar(each, display, width)) for each in (bar, plain)
        )
        assert without.shape[0] == bar_rows(bar, width)
        assert with_tab.shape[0] > without.shape[0]
        assert (with_tab[-without.shape[0] :] == without).all()


def tab_of(style: str, display: Display) -> np.ndarray:
    """Return the tab above the bar on a two-point play, as wide as on the plate."""
    bar, width = BARS[style], _plate_width(style)
    tab = bar.two_point_tab
    assert tab is not None
    image = pixels(style, display, width)
    above = image.shape[0] - bar_rows(bar, width)
    left = round(tab.away_left if display.away_has_ball else tab.home_left)
    return image[:above, left : left + round(tab.width)]


@pytest.mark.parametrize("style", ["espn", "world"])
@pytest.mark.parametrize("away_has_ball", [True, False])
def test_a_tab_has_the_color_of_the_team_it_stands_over(style, away_has_ball):
    # A red team and a green one.
    cities = ("Kansas City", "Green Bay")
    display = dataclasses.replace(
        no_down(Play.TWO_POINT, away_has_ball=away_has_ball),
        away_name=cities[0],
        home_name=cities[1],
    )
    part = tab_of(style, display)[..., :3].reshape(-1, 3)
    # Its most colorful pixels.
    spread = part.max(axis=1) - part.min(axis=1)
    colorful = part[spread > 0.6 * spread.max()].mean(axis=0)
    own, other = (
        np.array(color_of("fox", city))
        for city in (cities if away_has_ball else cities[::-1])
    )
    assert np.corrcoef(colorful, own)[0, 1] > 0.95
    assert np.corrcoef(colorful, other)[0, 1] < 0.5


def quarter_place(display: Display) -> list[tuple[float, float]]:
    """Return where NBC writes the quarter, which is the fourth in every test."""
    texts = written("nbc", display)
    return [words.middle for words, parts in texts if parts[0] == ("4", "big")]


def test_nbc_centers_its_quarter_while_no_play_clock_shows():
    bar = BARS["nbc"]
    assert quarter_place(FULL) == [bar.quarter.middle]
    alone = dataclasses.replace(FULL, play_clock=None)
    assert quarter_place(alone) == [(bar.clock.middle[0], bar.quarter.middle[1])]


@pytest.mark.parametrize(
    ("seconds_left", "text"),
    [(61, "1:01"), (60, "1:00"), (59, ":59"), (25, ":25"), (0, ":00")],
)
def test_fox_writes_no_minutes_in_the_last_minute(seconds_left, text):
    display = dataclasses.replace(FULL, seconds_left=seconds_left)
    clock = BARS["fox"].clock
    assert [parts for words, parts in written("fox", display) if words == clock] == [
        ((text, "big"),)
    ]


@pytest.mark.parametrize("style", sorted(set(NETWORKS) - {"fox"}))
def test_the_others_write_the_minutes_in_the_last_minute(style):
    display = dataclasses.replace(FULL, seconds_left=25)
    clock = BARS[style].clock
    texts = [parts for words, parts in written(style, display) if words == clock]
    assert texts == [(("0:25", "big"),)]


@pytest.mark.parametrize("style", NETWORKS)
def test_during_a_play_a_bar_shows_the_play_clock_as_its_network_does(style):
    # FOX and the world feed leave its place empty.
    is_empty = style in ("fox", WORLD)
    during = dataclasses.replace(FULL, play_clock=None, play_clock_in_play=40)
    same = dataclasses.replace(FULL, play_clock=None if is_empty else 40)
    assert (pixels(style, during) == pixels(style, same)).all()


def test_before_the_snap_the_play_clock_goes_first():
    assert not changed("cbs", play_clock_in_play=40).any()


def test_cbs_has_its_red_square_only_with_a_play_clock():
    bar, width = BARS["cbs"], _plate_width("cbs")
    assert bar.last_seconds is not None
    left, top, right, bottom = (round(value) for value in bar.last_seconds.corners)

    def red(display: Display) -> int:
        part = pixels("cbs", display, width)[top - 6 : bottom + 6, left - 6 : right + 6]
        return int(((part[..., 0] > 90) & (part[..., 1] < 60)).sum())

    assert red(FULL) > 200
    assert red(dataclasses.replace(FULL, play_clock=None)) == 0


@pytest.mark.parametrize(("play_clock", "shows"), [(None, True), (9, False)])
def test_prime_has_its_mark_only_without_a_play_clock(play_clock, shows):
    bar, width = BARS["prime"], _plate_width("prime")
    plain = dataclasses.replace(bar, no_clock_picture=False)
    display = dataclasses.replace(FULL, play_clock=play_clock)
    with_mark, bare = (
        np.asarray(draw_bar(each, display, width)) for each in (bar, plain)
    )
    assert (with_mark != bare).any() == shows


@pytest.mark.parametrize("team", ["away", "home"])
@pytest.mark.parametrize("left", [0, 1])
def test_nbc_uses_the_timeouts_from_the_outside(team, left):
    display = dataclasses.replace(FULL, **{f"{team}_timeouts": left})
    image = pixels("nbc", display, _plate_width("nbc"))[..., :3]
    lit = []
    # The middle of each dash, from the clock outwards.
    for x in (573, 607, 641):
        x = x if team == "home" else image.shape[1] - 1 - x
        lit.append(bool(image[99, x].min() > 200))
    assert lit == [number < left for number in range(3)]


@pytest.mark.parametrize("away_has_ball", [True, False, None])
def test_nbc_has_arrows_for_the_team_with_the_ball(away_has_ball):
    display = dataclasses.replace(FULL, away_has_ball=away_has_ball)
    image = pixels("nbc", display, _plate_width("nbc"))[..., :3]
    marked = []
    for turned in (True, False):
        half = image[:, ::-1] if turned else image
        # At the score, and on both sides of the down, each next to the plain bar.
        places = ((68, 670, 684), (119, 611, 632), (119, 823, 844))
        marked.append(
            [bool(half[y, x].sum() > half[y, by].sum() + 100) for y, x, by in places]
        )
    assert marked == [[away_has_ball is True] * 3, [away_has_ball is False] * 3]


def test_nbc_keeps_the_arrow_off_every_name():
    bar = BARS["nbc"]
    arrow = np.asarray(Image.open(_picture("nbc_arrows"))).astype(int)[33:103]
    columns = np.nonzero(arrow.max(axis=0) > 20)[0]
    assert bar.home.name is not None and bar.away.name is not None
    # The names end where the arrow is, so a longer one only grows away from it.
    assert (bar.home.name.before, bar.away.name.before) == (0, 1)
    assert columns.max() + 5 < bar.home.name.middle[0]
    assert columns.max() + 5 < arrow.shape[1] - bar.away.name.middle[0]


def test_nbc_lets_the_game_show_through_the_bar_only():
    image = pixels("nbc", FULL, _plate_width("nbc"), "modern")
    alpha = image[..., 3]
    # Beside the names, and in the down's box.
    for y, x in ((68, 684), (45, 684), (119, 60)):
        assert alpha[y, x] == pytest.approx(255 * BARS["nbc"].body, abs=3)
    # The circle, a digit of the score, a timeout and a logo.
    assert alpha[60, 481] == 255
    assert alpha[45:85, 330:380].max() == 255
    assert alpha[99, 573] >= 253
    assert alpha[60:75, 80:120].max() >= 253


@pytest.mark.parametrize("to_go", [0, 10])
@pytest.mark.parametrize("share", [SMALLEST_SHARE, 1])
def test_nbc_keeps_the_down_between_its_arrows(share, to_go):
    bar = BARS["nbc"]
    # The game is this many times its own size in a window of 1920 pixels.
    width = round(3 * bar.width * share)
    display = dataclasses.replace(FULL, down=4, to_go=to_go, away_has_ball=False)
    dark = dataclasses.replace(bar, down=dataclasses.replace(bar.down, color=DARK))
    shown, other = (
        np.asarray(draw_bar(each, display, width)).astype(int) for each in (bar, dark)
    )
    columns = np.nonzero(np.abs(shown - other).max(axis=(0, 2)))[0]
    scale = width / _plate_width("nbc")
    assert columns.min() >= 625 * scale - 1
    assert columns.max() <= 809 * scale + 1


@pytest.mark.parametrize(
    ("away_has_ball", "art"),
    [(True, "helmet"), (True, "classic"), (False, "modern")],
)
def test_prime_writes_the_down_in_the_team_color_of_its_logo(away_has_ball, art):
    display = dataclasses.replace(FULL, away_has_ball=away_has_ball)
    colors = {
        "helmet": PNFL_COLORS,
        "classic": NFL_CLASSIC_COLORS,
        "modern": NFL_MODERN_COLORS,
    }[art]
    color = colors["dolphins" if away_has_ball else "chargers"].primary
    assert bars.down_color(BARS[PRIME], display, art) == color
    # So large that the letters have places that are all stroke.
    width = 4 * _plate_width(PRIME)
    box = bars.down_shape(BARS[PRIME], display, width) == 1
    image = pixels(PRIME, display, width, art)[-len(box) :]
    assert (image[box][:, :3] == color).all(axis=1).mean() > 0.05


@pytest.mark.parametrize("style", sorted(set(NETWORKS) - {"fox", WORLD}))
@pytest.mark.parametrize(("early", "is_red"), [(1, False), (0, True)])
def test_play_clock_turns_red_at_the_end(style, early, is_red):
    box = BARS[style].last_seconds
    assert box is not None
    # As on the networks.
    assert box.start == (5 if style in ("cbs", "espn") else 7)
    seconds = box.start + early
    left, top, right, _ = box.corners
    image = pixels(style, dataclasses.replace(FULL, play_clock=seconds), 1400)
    scale = 1400 / _plate_width(style)
    # Between the top of the box, which can have a rim, and the number.
    words = BARS[style].play_clock
    y = (top + words.middle[1] - words.height / 2) / 2
    red, green, _, _ = image[round(y * scale), round((left + right) / 2 * scale)]
    assert (red > green + 60) == is_red


@pytest.mark.parametrize("field", ["seconds_left", "quarter", "play_clock"])
def test_leaves_out_what_is_unknown(field):
    # White on dark in this bar, so without the text its place is dark.
    unknown = dataclasses.replace(FULL, **{field: None})
    lit = pixels("netflix", FULL)[..., :3].min(axis=2) > 150
    left = pixels("netflix", unknown)[..., :3].min(axis=2) > 150
    gone = changed("netflix", **{field: None})
    assert lit[gone].any()
    assert not left[gone].any()


@pytest.mark.parametrize("style", NETWORKS)
def test_draws_with_nothing_but_a_score(style):
    unknown = Display("Visitor", 0, "Home", 0)
    known = Display("Visitor", 7, "Home", 0)
    assert (pixels(style, unknown) != pixels(style, known)).any()


@pytest.mark.parametrize("away_has_ball", [True, False, None])
def test_espn_has_a_white_triangle_above_the_team_with_the_ball(away_has_ball):
    bar = BARS["espn"]
    assert bar.ball_marker is not None
    row = round(bar.ball_marker[2] + 2)
    display = dataclasses.replace(FULL, away_has_ball=away_has_ball)
    image = pixels("espn", display, _plate_width("espn"))[..., :3]
    marked = [
        bool(image[row, round(side.score.middle[0])].min() > 230)
        for side in (bar.away, bar.home)
    ]
    assert marked == [away_has_ball is True, away_has_ball is False]


@pytest.mark.parametrize(("team", "place"), [("away", 200), ("home", 693)])
def test_prime_puts_the_score_on_the_color_of_its_team(team, place):
    shown = pixels("prime", FULL, _plate_width("prime"))[12, place, :3]
    city = FULL.away_name if team == "away" else FULL.home_name
    assert np.corrcoef(shown, np.array(color_of("fox", city)))[0, 1] > 0.98


@pytest.mark.parametrize("color", [(0, 0, 0), (0, 34, 68), (255, 79, 0)])
def test_prime_shows_its_dark_dots_behind_the_logo_of_every_team(color):
    plate = bars._paint_plate(BARS[PRIME], color, color, Display("", 0, "", 0))
    # The corner beside the logo of the home team.
    corner = np.asarray(plate.convert("L")).astype(int)[16:32, 846:866]
    assert np.ptp(corner) >= 15


def test_prime_lets_the_bar_show_through_the_foot_of_its_digits():
    bar, scale = BARS["prime"], 4
    # Ones, as they are all stroke, on the red of the 49ers.
    ones = {"away_name": "San Francisco", "away_points": 1, "seconds_left": 671}
    display = dataclasses.replace(FULL, **ones)
    image = pixels("prime", display, scale * _plate_width("prime"))[..., :3]
    for words in (bar.away.score, bar.clock):
        x, y = words.middle
        tones = []
        for share in (-0.45, 0, 0.45):
            row = image[round((y + share * words.height) * scale)]
            around = row[round((x - 40) * scale) : round((x + 40) * scale)]
            tones.append(around[around.min(axis=1).argmax()])
        head, middle, foot = tones
        assert np.abs(head - middle).max() <= 3
        assert foot.min() < middle.min() - 50
        red, green, blue = foot
        if words is bar.away.score:
            assert red > green + 40 and red > blue + 40
        else:
            # The black behind the time has no color, whoever plays.
            assert max(foot) - min(foot) < 12


@pytest.mark.parametrize("team", ["away", "home"])
@pytest.mark.parametrize("left", [0, 1])
def test_prime_uses_the_timeouts_from_the_top(team, left):
    display = dataclasses.replace(FULL, **{f"{team}_timeouts": left})
    image = pixels("prime", display, _plate_width("prime"))[..., :3]
    lit = []
    # The middle of each bar, from the bottom up.
    for y, x in ((71, 311), (45, 299), (19, 291)):
        x = x if team == "away" else image.shape[1] - 1 - x
        lit.append(bool(image[y, x].min() > 180))
    assert lit == [number < left for number in range(3)]


def test_espn_fills_its_part_of_the_pill_with_red():
    bar, width = BARS["espn"], _plate_width("espn")
    assert bar.last_seconds is not None
    left, top, right, bottom = (round(each) for each in bar.last_seconds.corners)
    empty, late = (
        pixels("espn", dataclasses.replace(FULL, play_clock=seconds), width)
        for seconds in (None, 3)
    )
    before, after = (each[top:bottom, left:right, :3] for each in (empty, late))
    white = before.min(axis=2) > 200
    assert white.any()
    # All of it is red now, but for the number.
    red = (after[..., 0] > 150) & (after[..., 1] < 60)
    number = after.min(axis=2) > 60
    assert (red | number)[white].all()
    # Also right below its upper edge, where there is no number.
    assert red[white][: right - left].all()


@pytest.mark.parametrize(("seconds", "widest"), [(9, 20), (10, 40)])
def test_espn_centers_the_play_clock_and_writes_no_zero_before_it(seconds, widest):
    bar, width = BARS["espn"], _plate_width("espn")
    empty = dataclasses.replace(FULL, play_clock=None)
    columns = np.nonzero(changed("espn", empty, width, play_clock=seconds).any(axis=0))
    left, right = columns[0].min(), columns[0].max() + 1
    assert right - left <= widest
    assert (left + right) / 2 == pytest.approx(bar.play_clock.middle[0], abs=2)


@pytest.mark.parametrize("style", NETWORKS)
@pytest.mark.parametrize("team", ["away", "home"])
def test_lights_up_the_timeouts_that_are_left(style, team):
    bar, width = BARS[style], _plate_width(style)
    side = bar.away if team == "away" else bar.home
    empty = dataclasses.replace(FULL, **{f"{team}_timeouts": 0})
    wide, high = bar.timeout_size
    for left in (1, 2, 3):
        lit = changed(style, empty, width, **{f"{team}_timeouts": left})
        shown = []
        for x, y in side.timeouts:
            # Only the middle of its place, as slanted ones lie a little over another.
            rows = slice(round(y + 0.35 * high), round(y + 0.65 * high) + 1)
            shown.append(bool(lit[rows, round(x) : round(x + wide)].any()))
        assert shown == [number < left for number in range(3)]


@pytest.mark.parametrize("style", sorted(set(NETWORKS) - {PRIME}))
def test_uses_the_timeouts_in_the_order_of_the_network(style):
    first, last = (BARS[style].away.timeouts[number][0] for number in (2, 0))
    # On these the outer one goes first, on the others the right one.
    assert (first < last) == (style in ("cbs", "nbc", "netflix"))
    first, last = (BARS[style].home.timeouts[number][0] for number in (2, 0))
    assert first > last


@pytest.mark.parametrize("style", NETWORKS)
def test_uses_only_fonts_that_everybody_has(style):
    # From Microsoft's lists for Windows 10 and 11, without the optional ones, and those
    # that come with the program.
    everywhere = {
        *OWN_FONTS,
        "arialbd.ttf",
        "ariblk.ttf",
        "bahnschrift.ttf",
        "segoeuib.ttf",
        "seguibl.ttf",
        "seguisb.ttf",
        "verdanab.ttf",
    }
    bar = BARS[style]
    parts = [getattr(bar, each.name) for each in dataclasses.fields(bar)]
    parts += [bar.away.score, bar.home.score, bar.away.name, bar.home.name]
    parts += [bar.away.record, bar.home.record]
    fonts = {part.font for part in parts if isinstance(part, Words)}
    assert (fonts | {bar.font}) - {None} <= everywhere


def test_world_feed_never_changes_the_color_of_its_boxes():
    bar, width = BARS["world"], _plate_width("world")
    row, left_of_down = round(bar.down.middle[1]), round(bar.down.middle[0]) - 120
    above_clock = 14, round(bar.play_clock.middle[0])
    for away_has_ball in (True, False, None):
        late = dataclasses.replace(FULL, away_has_ball=away_has_ball, play_clock=0)
        image = pixels("world", late, width)[..., :3]
        # Dark blue behind the down, and white behind the play clock.
        red, green, blue = image[row, left_of_down]
        assert red < 40 and green < 60 and blue > red + 20
        assert image[above_clock].min() > 230


@pytest.mark.parametrize(
    "color",
    # On a bright one it takes 40 from each part, and a part that has less ends at 0.
    [(255, 79, 0), (40, 41, 39), (0, 0, 0)],
)
def test_world_feed_keeps_a_color_strong_in_its_darker_half(color):
    assert bars._color_at(BARS["world"], (312, 55), color) == tuple(
        max(part - 40, 0) for part in color
    )


def test_world_feed_shows_the_week_when_there_is_no_down():
    kick = dataclasses.replace(FULL, down=None, to_go=None)
    no_week = dataclasses.replace(kick, week=None)
    assert (pixels("world", kick) != pixels("world", no_week)).any()
    assert (pixels("cbs", kick) == pixels("cbs", no_week)).all()


def test_world_feed_shows_no_week_beside_a_down():
    assert FULL.week is not None
    no_week = dataclasses.replace(FULL, week=None)
    assert (pixels("world", FULL) == pixels("world", no_week)).all()


def test_world_feed_writes_the_league_on_its_turn():
    kick = dataclasses.replace(FULL, down=None, to_go=None)
    turn = dataclasses.replace(kick, shows_league=True)
    unknown = dataclasses.replace(kick, week=None)
    assert (pixels("world", turn) == pixels("world", unknown)).all()
    assert (pixels("world", turn) != pixels("world", kick)).any()
    # Beside a down neither shows.
    assert not changed("world", FULL, shows_league=True).any()


def test_world_feed_writes_the_league_when_the_week_is_not_known():
    width, bar = _plate_width("world"), BARS["world"]
    unknown = dataclasses.replace(FULL, down=None, to_go=None, week=None)
    x, y = (round(value) for value in bar.down.middle)
    box = pixels("world", unknown, width)[y - 12 : y + 12, x - 90 : x + 90, :3]
    # Light letters in it, other than a week's, and the rest of the bar as usual.
    assert box.min(axis=2).max() > 200
    known = dataclasses.replace(unknown, week=6)
    assert (pixels("world", unknown, width) != pixels("world", known, width)).any()
    rest = changed("world", FULL, width, down=None, to_go=None, week=None)
    assert not rest[:, : x - 150].any()


def test_world_feed_has_its_timeouts_where_the_feed_has_them():
    # Under the record and the name together.
    lit = np.asarray(Image.open(_picture("world_timeouts")).convert("L")) > 128
    columns = np.nonzero(lit.any(axis=0))[0]
    assert (columns.min(), columns.max()) == pytest.approx((283, 727), abs=1)
    # And each team's are inside their places, or they would be cut off.
    for side in (BARS["world"].away, BARS["world"].home):
        first = side.timeouts[0][0]
        last = side.timeouts[-1][0] + BARS["world"].timeout_size[0]
        own = columns[(columns >= first - 20) & (columns < last + 20)]
        assert first <= own.min() < own.max() <= last


def test_a_1998_logo_among_modern_ones_keeps_its_size():
    # The Redskins have no modern logo.
    display = dataclasses.replace(FULL, away_name="Washington", away_nickname="")
    left = WIDTH * 3 // 10
    modern, classic = (
        pixels("fox", display, art=art)[:, :left] for art in ("modern", "classic")
    )
    assert (modern == classic).all()


def test_world_feed_carries_the_league_logo():
    without = dataclasses.replace(BARS["world"], league=None)
    plain = np.asarray(draw_bar(without, FULL, WIDTH)).astype(int)
    difference = np.abs(pixels("world", FULL) - plain).max(axis=2) > 0
    # Only at the left end, before the first team.
    assert difference.any()
    assert not difference[:, round(WIDTH * 135 / 1475) :].any()


@pytest.mark.parametrize("style", NETWORKS)
@pytest.mark.parametrize("width", [100, 243, 388, 485, 776, 1232, 1848])
def test_no_gap_is_left_along_its_straight_edges(style, width):
    bar = BARS[style]
    display = dataclasses.replace(FULL, down=None, to_go=None)
    for each in (FULL, dataclasses.replace(FULL, away_has_ball=False), display):
        drawn = np.asarray(draw_bar(bar, each, width))
        picture = lay_on_ground(bar, drawn)
        upper, lower = straight_rows(bar, width)
        assert 0 <= upper < lower <= len(picture)
        # Without the ends, which may be round.
        inner = np.arange(ceil(width * 0.1), floor(width * 0.9))
        assert picture[[upper, lower - 1]][:, inner, 3].min() >= 128


def test_a_straight_edge_is_the_first_or_the_last_row_unless_it_is_told():
    assert [style for style, bar in BARS.items() if bar.straight is None] == [
        "cbs",
        "fox",
        "espn",
    ]
    for style in ("cbs", "fox", "espn"):
        for width in (LEAST_WIDTH, 243, 485, 1232):
            rows = bar_rows(BARS[style], width)
            assert straight_rows(BARS[style], width) == (0, rows)


def test_the_field_only_lies_behind_the_bar_itself():
    rows = bar_rows(BARS["fox"], WIDTH)
    # Higher than the bar, as with the tab of a two-point play.
    tall = np.zeros((rows + 20, WIDTH, 4), np.uint8)
    laid = lay_on_ground(BARS["fox"], tall)
    assert (laid[:20] == 0).all()
    assert (laid[20:, :, 3] == 255).all()


# Sorted, so that every test process collects them in the same order.
@pytest.mark.parametrize("style", sorted(set(BARS) - {"fox"}))
def test_only_fox_has_a_ground(style):
    assert BARS[style].ground is None
    plain = np.asarray(draw_bar(BARS[style], FULL, WIDTH))
    assert lay_on_ground(BARS[style], plain) is plain


def test_world_feed_reaches_both_edges_of_the_game():
    assert 0 <= GAME_WIDTH - BARS["world"].width <= 6


def test_goal_is_not_written_as_a_number():
    assert changed("cbs", to_go=0).any()
    assert changed("cbs", down_alone=True).any()
    zero, ten = (dataclasses.replace(FULL, to_go=n) for n in (0, 10))
    assert (pixels("prime", zero) != pixels("prime", ten)).any()


@pytest.mark.parametrize("style", NETWORKS)
def test_points_never_reach_the_middle(style):
    difference = changed(style, away_points=99, home_points=99)
    name = f"{BARS[style].plate}.png"
    plate = files("athc.scorebug").joinpath("images", "bars", name)
    with plate.open("rb") as file:
        plate_width = Image.open(file).width
    column = round(BARS[style].clock.middle[0] * WIDTH / plate_width)
    assert not difference[:, column - 5 : column + 5].any()


def test_st_louis_shows_its_own_rams_among_modern_logos():
    rams = dataclasses.replace(FULL, away_name="St. Louis")
    assert (pixels("cbs", rams, art="modern") == pixels("cbs", rams, art="classic"))[
        :, : WIDTH // 3
    ].all()


def _logo_area(style: str, team: str, monkeypatch) -> tuple[int, int, int, int]:
    """Return where the away team's modern logo shows, in plate pixels."""
    display = dataclasses.replace(FULL, away_name=CITY[team], away_nickname=team)
    width = _plate_width(style)
    with_logo = pixels(style, display, width, "modern")
    with monkeypatch.context() as patch:
        patch.setattr(bars, "find_emblem", lambda *_: None)
        without = pixels(style, display, width, "modern")
    # Only the left end, as the home team's logo is gone too.
    shows = (np.abs(with_logo - without).max(axis=2) > 40)[:, : width * 3 // 10]
    rows, columns = np.nonzero(shows)
    left, top, right, bottom = (
        int(edge)
        for edge in (columns.min(), rows.min(), columns.max() + 1, rows.max() + 1)
    )
    return left, top, right, bottom


@pytest.mark.parametrize("art", ["helmet", "modern"])
def test_prime_cuts_logos_off_along_its_curved_lines(art, monkeypatch):
    # The Panthers' logo is a wide one that reaches the lines on both sides.
    names = {"away_name": CITY["panthers"], "away_nickname": "panthers"}
    names |= {"home_name": CITY["panthers"], "home_nickname": "panthers"}
    display = dataclasses.replace(FULL, **names)
    width = _plate_width("prime")
    with_logo = pixels("prime", display, width, art)
    monkeypatch.setattr(bars, "find_emblem", lambda *_: None)
    without = pixels("prime", display, width, art)
    shows = np.abs(with_logo - without).max(axis=2) > 0
    places = np.asarray(Image.open(_picture("prime_logos")).convert("L"))
    assert shows[:, : width // 2].any() and shows[:, width // 2 :].any()
    assert not shows[places == 0].any()
    # The line between the logo and the score comes nearer to the middle downwards.
    left = places[:, : width // 2] > 128
    ends = [np.nonzero(left[row])[0].max() for row in (10, 50, 80)]
    assert ends[0] + 5 < ends[1] < ends[2] - 5


@pytest.mark.parametrize("style", NETWORKS)
def test_only_modern_logos_have_the_size_of_the_network(style):
    bar = dataclasses.replace(BARS[style], logo_size=(30, 30))
    # The Oilers have no modern logo, so theirs is from 1998.
    oilers = dataclasses.replace(FULL, away_name="Houston", home_name="Houston")
    for display, art, same in (
        (FULL, "helmet", True),
        (FULL, "classic", True),
        (oilers, "modern", True),
        (FULL, "modern", False),
    ):
        drawn = np.asarray(draw_bar(bar, display, WIDTH, art)).astype(int)
        assert (drawn == pixels(style, display, art=art)).all() == same


@pytest.mark.parametrize("style", sorted(set(NETWORKS) - {WORLD}))
def test_both_sides_mirror_each_other(style):
    bar, width = BARS[style], _plate_width(style)
    # Some plates are a little off, but nobody can see that.
    slack = width / 100
    for away, home in (
        (bar.away.score.middle, bar.home.score.middle),
        (bar.away.helmet, bar.home.helmet),
    ):
        assert away[0] + home[0] == pytest.approx(width, abs=2 * slack)
        assert away[1] == home[1]
    # On CBS it stands right of the quarter, and the two are in the middle together.
    if style != "cbs":
        assert bar.clock.middle[0] == pytest.approx(width / 2, abs=slack)


@pytest.mark.parametrize(
    "color",
    # Black, one strong color, and one that is light enough by itself.
    [(0, 0, 0), (0, 0, 93), (211, 188, 141)],
)
def test_an_arrow_is_always_light(color):
    tint = _tint(color)
    assert sum(tint) / 3 >= TINT_LIGHT - 1
    assert max(tint) <= 255


def test_each_kind_of_art_looks_different():
    looks = [pixels("cbs", FULL, art=art) for art in ARTS]
    assert (looks[0] != looks[1]).any()
    assert (looks[1] != looks[2]).any()


def test_unlisted_team_gets_a_plain_look():
    team = find_team("Toledo")
    assert (team.short, team.name) == ("TOL", "")
    # Without the top and bottom rows, which are half see-through.
    bar = pixels("cbs", dataclasses.replace(FULL, away_name="Toledo"))
    left = bar[2:-2, 5:60, :3]
    # Gray, and no picture on it.
    assert (left.max(axis=2) - left.min(axis=2)).max() < 25


def test_the_title_picks_between_two_teams_of_a_city():
    assert changed("cbs", away_name="New York").any()
    jets = dataclasses.replace(FULL, away_name="New York", away_nickname="jets")
    giants = dataclasses.replace(jets, away_nickname="giants")
    assert (pixels("cbs", jets) != pixels("cbs", giants)).any()


@pytest.mark.parametrize(
    ("number", "text"), [(1, "1st"), (2, "2nd"), (3, "3rd"), (4, "4th")]
)
def test_ordinals(number, text):
    assert ordinal(number) == text


@pytest.mark.parametrize(
    ("city", "art", "is_light"),
    [
        ("Minnesota", "helmet", True),
        # It has no helmet in the game, so its logo is there.
        ("Tennessee", "helmet", False),
        ("Minnesota", "classic", False),
        ("Minnesota", "modern", False),
    ],
)
def test_only_helmets_have_a_light_edge(city, art, is_light, monkeypatch):
    display = dataclasses.replace(FULL, away_name=city)
    edges = []
    edge = bars._light_edge
    monkeypatch.setattr(
        bars, "_light_edge", lambda shape: edges.append(shape) or edge(shape)
    )
    pixels("cbs", display, 700, art)
    # The other team is San Diego, which has a helmet as well.
    assert len(edges) == (art == "helmet") + is_light


@pytest.mark.parametrize("width", [200, 700, 1400])
def test_the_light_edge_is_thin_at_any_size(width, monkeypatch):
    display = dataclasses.replace(FULL, away_name="Minnesota", away_has_ball=None)
    shown = pixels("cbs", display, width)
    monkeypatch.setattr(bars, "find_emblem", lambda *_: None)
    change = (shown - pixels("cbs", display, width))[..., :3].min(axis=2)
    # Left of the helmet's shell, in the middle of the bar.
    row = change[round(change.shape[0] * 0.4), : width // 10]
    light = np.nonzero(row > 20)[0]
    assert 1 <= len(light)
    first = light[light <= light[0] + 3]
    assert len(first) <= 3


@pytest.mark.parametrize("art", ["classic", "modern"])
def test_logos_have_a_shadow_and_no_light_edge(art, monkeypatch):
    display = dataclasses.replace(FULL, away_name=CITY["cowboys"], away_nickname="")
    with_emblem = pixels("cbs", display, 1400, art)
    monkeypatch.setattr(bars, "find_emblem", lambda *_: None)
    change = (with_emblem - pixels("cbs", display, 1400, art))[..., :3].sum(axis=2)
    # The outermost of what the helmet or logo changes, on each row of the left side.
    left = change[:, : 1400 // 5]
    rows = np.nonzero((np.abs(left) > 12).any(axis=1))[0]
    assert len(rows) > 50
    ends = [left[row][np.nonzero(np.abs(left[row]) > 12)[0][-1]] for row in rows]
    assert np.median(ends) < 0


def test_nbc_shows_the_heads_and_cuts_off_the_feet(monkeypatch):
    part = BARS["nbc"].away.logo_part
    assert part is not None
    _, top, _, bottom = _logo_area("nbc", "steelers", monkeypatch)
    assert top <= part[1] + 4
    assert bottom >= part[3] - 3


@pytest.mark.parametrize("away_has_ball", [True, False])
def test_nbc_has_the_edge_of_the_bar_over_the_logos(away_has_ball, monkeypatch):
    # The Giants' logo reaches the edge at the top.
    names = {"away_name": CITY["giants"], "away_nickname": "giants"}
    display = dataclasses.replace(FULL, away_has_ball=away_has_ball, **names)
    width = _plate_width("nbc")
    with_logo = pixels("nbc", display, width, "modern")
    monkeypatch.setattr(bars, "find_emblem", lambda *_: None)
    without = pixels("nbc", display, width, "modern")
    differs = (with_logo != without).any(axis=2)[:, : width // 4]
    solid = without[:, : width // 4, 3] > 128
    for column in np.nonzero(solid.any(axis=0))[0]:
        top = int(np.argmax(solid[:, column]))
        assert not differs[top : top + 2, column].any()


def test_espn_writes_its_own_way(monkeypatch):
    written = []
    write = bars._Canvas.write

    def note(self, words, *parts):
        written.append("".join(text for text, _ in parts))
        write(self, words, *parts)

    monkeypatch.setattr(bars._Canvas, "write", note)
    draw_bar(BARS["espn"], dataclasses.replace(FULL, quarter=1, down=2, to_go=0), 400)
    assert "1st" in written
    assert "2nd & GOAL" in written


def test_modern_logos_have_a_soft_white_and_keep_their_colors():
    before = np.asarray(bars._open("logos/modern/chiefs.png")).astype(int)
    after = np.asarray(bars._soften("logos/modern/chiefs.png")).astype(int)
    white = (before[..., :3].min(axis=2) == 255) & (before[..., 3] == 255)
    assert white.any()
    assert np.abs(after[white][:, :3] - bars.LOGO_WHITE).max() <= 1
    strong = before[..., :3].min(axis=2) <= 120
    assert (after[strong] == before[strong]).all()


@pytest.mark.parametrize(
    ("style", "text"),
    [
        ("cbs", "3RD DOWN"),
        ("fox", "3RD DOWN"),
        ("nbc", "3RD DOWN"),
        ("prime", "3rd Down"),
        ("espn", "3rd Down"),
        ("netflix", "3RD DOWN"),
        ("world", "3RD DOWN"),
    ],
)
def test_the_down_alone_in_the_letters_of_each_network(monkeypatch, style, text):
    written, write = [], bars._Canvas.write

    def note(canvas, words, *parts):
        written.append("".join(part for part, _ in parts))
        write(canvas, words, *parts)

    monkeypatch.setattr(bars._Canvas, "write", note)
    draw_bar(
        BARS[style], dataclasses.replace(FULL, down=3, to_go=7, down_alone=True), 397
    )
    assert text in written


TWO_POINT = dataclasses.replace(KICKOFF, play=Play.TWO_POINT)


@pytest.mark.parametrize(
    ("style", "home_has_ball"),
    [*((style, False) for style in NETWORKS), ("fox", True), ("nbc", True)],
)
def test_the_box_covers_all_that_changes_with_the_down(style, home_has_ball):
    """What is written there is gone once the box has its color."""
    bar = BARS[style]
    display = dataclasses.replace(
        FULL, away_has_ball=not home_has_ball, play_clock=None
    )
    shape = bars.down_shape(bar, display, WIDTH)
    picture = np.asarray(draw_bar(bar, display, WIDTH))
    color = bars.down_color(bar, display, "helmet")
    covered = bars.cover(bar, picture, shape, color)
    rows = shape.shape[0]
    assert (covered[-rows:][shape == 1][:, :3] == color).all()
    # Nothing else changes, nor what shows through.
    assert np.array_equal(covered[-rows:][shape == 0], picture[-rows:][shape == 0])
    # The game shows through it all alike, also where the text was.
    solid = round(255 * bar.body)
    assert covered[-rows:][shape == 1][:, 3].max(initial=0) <= solid
    box_only = picture[..., 3] <= solid
    assert np.array_equal(covered[box_only][:, 3], picture[box_only][:, 3])
    other = dataclasses.replace(display, down=2, to_go=17)
    text = np.asarray(draw_bar(bar, other, WIDTH)) != picture
    assert not text.any(axis=2)[-rows:][shape == 0].any()


@pytest.mark.parametrize("style", NETWORKS)
def test_tells_when_the_box_says_something_else(style):
    bar = BARS[style]
    says = bars.down_says(bar, FULL)
    for changes in ({"down": 2}, {"to_go": 9}, {"away_has_ball": False}):
        assert bars.down_says(bar, dataclasses.replace(FULL, **changes)) != says
    third = dataclasses.replace(FULL, down=3)
    alone = dataclasses.replace(third, down_alone=True)
    assert bars.down_says(bar, third) != bars.down_says(bar, alone)
    assert bars.down_says(bar, KICKOFF) != says
    same = {"home_points": 49, "seconds_left": 9, "play_clock": 3, "shows_league": True}
    assert bars.down_says(bar, dataclasses.replace(FULL, **same)) == says


def test_the_league_and_the_week_are_something_else_only_on_the_world_feed():
    league = dataclasses.replace(KICKOFF, shows_league=True)
    for style, bar in BARS.items():
        differs = bars.down_says(bar, KICKOFF) != bars.down_says(bar, league)
        assert differs is style.startswith("world")


def test_the_text_of_the_box_has_its_own_color():
    def color(style, display):
        return bars.down_color(BARS[style], display, "helmet")

    assert color("cbs", FULL) == BARS["cbs"].white
    assert color("fox", FULL) == BARS["fox"].down.color
    # Prime writes it in the color of the team with the ball.
    home = dataclasses.replace(FULL, away_has_ball=False)
    assert color("prime", FULL) != color("prime", home)
    assert color("prime", KICKOFF) == BARS["prime"].picture_words[0][1].color
    week = BARS["world"].week
    assert week is not None
    assert color("world", KICKOFF) == week.color


@pytest.mark.parametrize(
    ("style", "art"),
    [
        *((style, "helmet") for style in NETWORKS),
        # One with colors of its own, and one of the others.
        *((style, art) for style in ("cbs", "fox") for art in ("classic", "modern")),
    ],
)
def test_each_kind_of_logo_has_its_own_color(monkeypatch, style, art):
    """Which list changes a bar once a team has another color there."""
    before = pixels(style, FULL, art=art)
    changing = set()
    yellow = (255, 255, 0)
    for name in ("FBPRO", "PNFL", "NFL_CLASSIC", "NFL_MODERN", "CBS"):
        with monkeypatch.context() as patch:
            other = yellow if name == "CBS" else Pair(yellow, yellow)
            patch.setitem(getattr(teams, f"{name}_COLORS"), "dolphins", other)
            if (pixels(style, FULL, art=art) != before).any():
                changing.add(name)
    # The colors of CBS were chosen to match it, whatever the logos. The Dolphins are
    # in the league, so the game's own league never colors them.
    own = {"helmet": "PNFL", "classic": "NFL_CLASSIC", "modern": "NFL_MODERN"}[art]
    assert changing == {"CBS" if style == "cbs" else own}


def test_a_team_with_its_former_logo_has_its_former_color():
    # The Rams have moved, so their logo of today does not fit them there.
    rams = find_team("St. Louis")
    assert team_color(BARS["fox"], rams, "modern") == rams.classic.primary
    rams = find_team("Los Angeles", "rams")
    assert team_color(BARS["fox"], rams, "modern") == rams.modern.primary


FLAGGED = dataclasses.replace(FULL, flag=True)


@pytest.mark.parametrize(
    ("style", "home_has_ball", "play"),
    [
        *((style, False, Play.NORMAL) for style in NETWORKS),
        # Their box is on the side of the team with the ball, and goes away for a kick.
        *((style, True, Play.NORMAL) for style in ("fox", "nbc")),
        *((style, False, Play.KICKOFF) for style in ("fox", "nbc")),
    ],
)
def test_a_penalty_is_black_on_yellow(style, home_has_ball, play):
    bar = BARS[style]
    flagged = dataclasses.replace(FLAGGED, away_has_ball=not home_has_ball, play=play)
    if play is not Play.NORMAL:
        flagged = dataclasses.replace(flagged, down=None, to_go=None, play_clock=None)
    # Without helmets, which can reach into a box above them.
    flagged = dataclasses.replace(flagged, away_name="Toledo", home_name="Boise")
    width = _plate_width(style)
    image = pixels(style, flagged, width)
    shape = bars.down_shape(bar, flagged, width)
    box = image[-shape.shape[0] :][shape == 1][:, :3]
    # Yellow, black and what is between them, which is only the edges of the letters.
    assert (box[:, 2] <= 2).all()
    yellow = (np.abs(box - bars.FLAG_YELLOW).max(axis=1) <= 2).mean()
    black = (box.max(axis=1) <= 2).mean()
    assert yellow > 0.6
    assert black > 0.02
    assert bars.down_says(bar, flagged) == ("FLAG", not home_has_ball)
    assert bars.down_color(bar, flagged, "helmet") == bars.FLAG_INK


@pytest.mark.parametrize("style", NETWORKS)
def test_a_penalty_changes_nothing_but_the_box(style):
    plain = dataclasses.replace(FULL, away_name="Toledo", home_name="Boise")
    flagged = dataclasses.replace(plain, flag=True)
    width = _plate_width(style)
    shape = bars.down_shape(BARS[style], plain, width)
    differs = np.abs(pixels(style, plain, width) - pixels(style, flagged, width))
    assert not differs[shape == 0].any()


# A down, a down alone, a penalty, a kickoff and a two-point play.
KINDS_OF_TEXT = {
    "a down": FULL,
    "a down alone": dataclasses.replace(FULL, down=3, to_go=7, down_alone=True),
    "a penalty": FLAGGED,
    "a kickoff": KICKOFF,
    "a two-point play": TWO_POINT,
}
# A down alone is written the same way as a down.
WAYS_TO_WRITE = [kind for kind in KINDS_OF_TEXT if kind != "a down alone"]


def laid(picture: np.ndarray, layer: np.ndarray) -> np.ndarray:
    """Return a picture with a layer on it, as a text is drawn."""
    share = layer[..., 3:] / 255
    goal = np.dstack([layer[..., :3], np.full(layer.shape[:2], 255)])
    return picture + (goal - picture) * share


def laid_over(picture: np.ndarray, layer: np.ndarray) -> np.ndarray:
    """Return a picture with a layer on it, as an arrow is drawn: one over the other."""
    front, back = Image.fromarray(layer), Image.fromarray(picture)
    return np.asarray(Image.alpha_composite(back, front))


@pytest.mark.parametrize(
    ("style", "away_has_ball", "kind"),
    [
        *((style, True, kind) for style in NETWORKS for kind in WAYS_TO_WRITE),
        # Where the text is elsewhere then, or has no arrows beside it.
        ("fox", False, "a down"),
        ("nbc", False, "a down"),
        ("nbc", False, "a two-point play"),
        ("nbc", None, "a down"),
    ],
)
def test_a_bar_is_its_empty_box_and_its_text(style, away_has_ball, kind):
    display = dataclasses.replace(KINDS_OF_TEXT[kind], away_has_ball=away_has_ball)
    layers = draw_layers(BARS[style], display, WIDTH)
    assert np.array_equal(layers.whole, np.asarray(draw_bar(BARS[style], display, 500)))
    together = laid(laid_over(layers.empty, layers.marks), layers.text)
    assert np.abs(together - layers.whole).max() <= 2
    # Only NBC has marks, and only beside something that is written.
    has_marks = style == "nbc" and kind not in ("a penalty", "a kickoff")
    assert layers.marks[..., 3].any() == (has_marks and away_has_ball is not None)
    # FOX has nothing there at all on a kickoff, and neither has NBC.
    assert layers.text[..., 3].any() == (
        style not in ("fox", "nbc") or kind != "a kickoff"
    )


@pytest.mark.parametrize(
    ("style", "kind"),
    [
        *((style, kind) for style in NETWORKS for kind in WAYS_TO_WRITE),
        # It has words of its own there.
        (PRIME_PNFL, "a kickoff"),
    ],
)
def test_nothing_but_the_downs_place_is_missing_in_the_empty_bar(style, kind):
    bar, display = BARS[style], KINDS_OF_TEXT[kind]
    layers = draw_layers(bar, display, WIDTH)
    shape = bars.down_shape(bar, display, WIDTH)
    rows = shape.shape[0]
    outside = shape == 0
    if display.play in bar.no_down_picture and not display.down_text:
        # The network's picture reaches a little beyond the box, with soft or thin lines.
        picture = Image.open(_picture(f"{bar.plate}_no_down")).convert("RGBA")
        picture = picture.resize((WIDTH, rows), Image.Resampling.LANCZOS)
        outside &= np.asarray(picture)[..., 3] == 0
    assert np.array_equal(layers.empty[-rows:][outside], layers.whole[-rows:][outside])
    assert np.array_equal(layers.empty[:-rows], layers.whole[:-rows])


def inked(layer: np.ndarray) -> tuple[int, int]:
    """Return how wide and how high a text is."""
    rows, columns = np.nonzero(layer[..., 3] > 64)
    return int(np.ptp(columns)) + 1, int(np.ptp(rows)) + 1


def test_letters_move_closer_but_keep_their_size():
    bar, width = BARS["cbs"], _plate_width("cbs")
    display = dataclasses.replace(FULL, down=3, to_go=10)
    layers = draw_layers(bar, display, width)
    assert layers.spread_text(1) is layers.text
    wide, high = inked(layers.text)
    closer = layers.spread_text(0.85)
    closer_wide, closer_high = inked(closer)
    assert closer_high == high
    # The outer halves of the first and the last letter do not get closer; no letter is
    # wider than it is high.
    assert 0.85 * wide - 2 <= closer_wide <= 0.85 * wide + 0.15 * high + 2


@pytest.mark.parametrize(
    ("style", "width"),
    [
        # Only these two ever have something above the bar.
        *(
            (style, width)
            for style in ("espn", WORLD)
            for width in (LEAST_WIDTH, LEAST_WIDTH + 1, 354, 1350)
        ),
        *((style, 354) for style in NETWORKS if style not in ("espn", WORLD)),
    ],
)
def test_tells_the_height_without_drawing(style, width):
    bar = BARS[style]
    for display in (*KINDS_OF_TEXT.values(), NO_DOWN):
        for away_has_ball in (True, False, None):
            having = dataclasses.replace(display, away_has_ball=away_has_ball)
            drawn = np.asarray(draw_bar(bar, having, width))
            assert picture_rows(bar, having, width) == len(drawn)


# The networks whose record has its place.
RECORDED = [style for style in NETWORKS if BARS[style].away.record]
MODERN_TEAMS = sorted(
    file.stem
    for file in Path(bars.__file__).with_name("images").glob("logos/modern/*.png")
)
# Where each network has its record: the edge that stays, and the rows. "left" is where it
# starts, "right" where it ends, "middle" that it grows to both sides.
RECORD_PLACES = [
    ("cbs", "away", "8-5", "left", 13.4, 92.85, 107.45),
    ("cbs", "home", "8-5", "right", 801.75, 92.85, 107.45),
    ("fox", "away", "9-4", "middle", 224.5, 149, 163),
    ("fox", "home", "7-6", "middle", 646, 149, 163),
    ("nbc", "away", "8-5", "right", 273, 78, 91.75),
    ("nbc", "home", "8-5", "left", 691, 78, 91.75),
    ("netflix", "away", "6-4", "middle", 166.2, 37.4, 54),
    ("netflix", "home", "6-4", "middle", 723.1, 37.4, 54),
    ("world", "away", "8-5", "middle", 292.8, 33.3, 49.8),
    ("world", "home", "8-5", "middle", 647.8, 33.3, 49.8),
    ("prime", "away", "3-2", "middle", 156.5, 68.9, 81.8),
    ("prime", "home", "3-2", "middle", 737.5, 68.9, 81.8),
    # The ones on the wide tag.
    ("prime", "away", "5-2-1", "middle", 147.6, 68.9, 81.8),
    ("prime", "home", "5-2-1", "middle", 744.5, 68.9, 81.8),
    ("espn", "away", "8-5", "left", 15.2, 81.5, 95),
    ("espn", "home", "8-5", "right", 973, 81.5, 95),
]
# Where a record that is too wide gets narrower.
SQUEEZED = ["netflix", "world"]


def city_of(name: str) -> str:
    """Return where a team plays today."""
    cities = [city for city, (_, *names) in teams.CITIES.items() if name in names]
    return "Indianapolis" if name == "colts" else cities[0]


def on_black(image: np.ndarray) -> np.ndarray:
    """Return a bar's colors as they are with nothing but black behind it."""
    return image[..., :3] * (image[..., 3:] / 255)


def edges_of(shape: np.ndarray, scale: float) -> tuple[float, float, float, float]:
    """Return the left, top, right and foot of a shape, in plate pixels."""
    rows, columns = np.nonzero(shape)
    left, top, right, foot = (
        float(edge) / scale
        for edge in (columns.min(), rows.min(), columns.max() + 1, rows.max() + 1)
    )
    return left, top, right, foot


def record_area(style: str, team: str, text: str) -> tuple[float, float, float, float]:
    """Return where the letters of a record are, without what lies behind them.

    All in white, as Prime's have the color of the bar itself. A dark line around the
    letters does not count.
    """
    # Teams without a helmet, which would lie under it.
    plain = dataclasses.replace(FULL, away_name="Toledo", home_name="Boise")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(bars._Canvas, "record_ground", lambda *_: None)
        patch.setattr(bars, "record_color", lambda *_: bars.WHITE)
        without, with_it = (
            on_black(
                pixels(
                    style,
                    dataclasses.replace(plain, **{f"{team}_record": each}),
                    4 * _plate_width(style),
                )
            )
            for each in ("", text)
        )
    differs = np.abs(with_it - without).max(axis=2)
    return edges_of(differs > differs.max() / 2, 4)


def empty_canvas(style: str, width: int) -> bars._Canvas:
    """Return a bar of this width with nothing on it, not even its plate."""
    plate = _open(f"bars/{BARS[style].plate}.png")
    return bars._Canvas(BARS[style], plate, width).bare((0, 0, 0))


def logo_shape(style: str, name: str, team: str, width: int) -> np.ndarray:
    """Return where a modern logo itself lies, without its shadow."""
    canvas = empty_canvas(style, width)
    side = getattr(BARS[style], team)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            bars._Canvas, "_shadow", lambda _, shape: Image.new("L", shape.size)
        )
        canvas.modern_logo(f"logos/modern/{name}.png", side)
    return np.asarray(canvas.image)[..., 3] > 128


def letters_shape(style: str, team: str, text: str, width: int) -> np.ndarray:
    """Return where the letters of a record lie, without a line around them."""
    canvas = empty_canvas(style, width)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(bars._Canvas, "record_ground", lambda *_: None)
        canvas.record(getattr(BARS[style], team), text, (0, 0, 0))
    return on_black(np.asarray(canvas.image)).max(axis=2) > 128


def meets_logo(style: str, name: str, team: str, text: str) -> bool:
    """Tell whether a letter of a record lies on a modern logo itself."""
    width = _plate_width(style)
    logo = logo_shape(style, name, team, width)
    return bool((logo & letters_shape(style, team, text, width)).any())


@pytest.mark.parametrize(
    ("style", "team", "text", "edge", "x", "top", "foot"), RECORD_PLACES
)
def test_a_record_is_where_the_network_has_it(style, team, text, edge, x, top, foot):
    left, first, right, last = record_area(style, team, text)
    at = {"left": left, "right": right, "middle": (left + right) / 2}[edge]
    assert at == pytest.approx(x, abs=1)
    assert (first, last) == pytest.approx((top, foot), abs=1)


@pytest.mark.parametrize("style", RECORDED)
@pytest.mark.parametrize("team", ["away", "home"])
def test_one_record_alone_changes_only_its_own_side(style, team):
    # asarray changes nothing: it tells the type checker that this is an array.
    record = {f"{team}_record": "10-3-1"}
    shows = np.asarray(changed(style, **record).any(axis=0))
    half = len(shows) // 2 if style != WORLD else round(len(shows) * 490 / 1475)
    assert shows[:half].any() == (team == "away")
    assert shows[half:].any() == (team == "home")


@pytest.mark.parametrize("style", RECORDED)
@pytest.mark.parametrize("team", ["away", "home"])
def test_the_longest_record_stays_off_the_score_and_the_timeouts(style, team):
    score = getattr(BARS[style], team).score
    left, top, right, foot = record_area(style, team, "10-3-1")
    room = score.room / 2
    is_beside = right <= score.middle[0] - room or left >= score.middle[0] + room
    assert is_beside or top >= score.middle[1] + score.height / 2
    picture = Image.open(_picture(f"{BARS[style].plate}_timeouts")).convert("L")
    lit = np.asarray(picture) > 128
    assert not lit[round(top) : round(foot), round(left) : round(right)].any()


@pytest.mark.parametrize("style", RECORDED)
def test_a_record_draws_at_the_smallest_size(style):
    both = dataclasses.replace(FULL, away_record="10-3-1", home_record="0-17")
    assert pixels(style, both, LEAST_WIDTH).shape[1] == LEAST_WIDTH


@pytest.mark.parametrize("style", NETWORKS)
def test_every_modern_logo_has_its_own_place_on_every_network(style):
    assert sorted(LOGOS[BARS[style].plate]) == MODERN_TEAMS


def whole_logo(
    style: str, name: str, zoom: float, x: float, y: float
) -> tuple[float, float, float, float]:
    """Return the edges of a modern logo of this size in this place, if nothing of it is
    cut off."""
    picture = _open(f"logos/modern/{name}.png")
    wide, high = BARS[style].logo_size
    fit = min(wide / picture.width, high / picture.height) * zoom
    # Without the empty room of the picture around the logo.
    box = picture.getchannel("A").point([255 * (a > 128) for a in range(256)]).getbbox()
    assert box is not None
    left, top = x - picture.width * fit / 2, y - picture.height * fit / 2
    return (
        left + box[0] * fit,
        top + box[1] * fit,
        left + box[2] * fit,
        top + box[3] * fit,
    )


@pytest.mark.parametrize(
    ("style", "name", "team", "zoom", "x", "y"),
    [
        ("cbs", "giants", "away", 0.82, 75.2, 48.5),
        ("cbs", "dolphins", "home", 1.07, 737.4, 48.6),
        ("fox", "rams", "away", 0.81, 106.8, 111.9),
        # The highest, which reaches the last rows of the bar.
        ("fox", "saints", "home", 1.2, 765.0, 113.5),
    ],
)
def test_a_modern_logo_is_as_large_and_where_its_network_has_it(
    style, name, team, zoom, x, y
):
    shape = logo_shape(style, name, team, 4 * _plate_width(style))
    expected = whole_logo(style, name, zoom, x, y)
    assert edges_of(shape, 4) == pytest.approx(expected, abs=0.6)


@pytest.mark.parametrize("style", NETWORKS)
@pytest.mark.parametrize("team", ["away", "home"])
def test_the_jets_logo_shows_whole(style, team):
    # It is a word, so its first and last letter may not be cut off.
    spot = LOGOS[BARS[style].plate]["jets"]
    x = spot.left if team == "away" else spot.right
    shape = logo_shape(style, "jets", team, 4 * _plate_width(style))
    expected = whole_logo(style, "jets", spot.zoom, x, spot.y)
    assert edges_of(shape, 4) == pytest.approx(expected, abs=0.6)


@pytest.mark.parametrize("style", NETWORKS)
@pytest.mark.parametrize("team", ["away", "home"])
def test_no_modern_logo_reaches_the_score_or_the_name(style, team):
    side, width = getattr(BARS[style], team), _plate_width(style)
    for name in MODERN_TEAMS:
        canvas = empty_canvas(style, width)
        # As wide as a score can be.
        canvas.write(side.score, ("88", "big"))
        if side.name is not None:
            short = find_team(city_of(name), name).short
            canvas.write(side.name, (short, "big"))
        texts = np.asarray(canvas.image)[..., 3] > 128
        assert not (logo_shape(style, name, team, width) & texts).any(), name


@pytest.mark.parametrize("team", ["away", "home"])
def test_no_modern_logo_on_cbs_lies_under_a_record(team):
    width = _plate_width("cbs")
    letters = letters_shape("cbs", team, "10-3-1", width)
    for name in MODERN_TEAMS:
        met = (logo_shape("cbs", name, team, width) & letters).sum()
        # The dark edge of the Cowboys' star just touches it, as on CBS.
        assert met <= letters.sum() * 0.03, name


@pytest.mark.parametrize("team", ["away", "home"])
def test_a_record_on_fox_touches_no_modern_logo(team):
    # The Chargers on the right come closest to the longest one.
    met = [name for name in MODERN_TEAMS if meets_logo("fox", name, team, "10-3-1")]
    assert met == []


def test_fox_keeps_its_two_timeouts_in_overtime():
    bar = BARS["fox"]
    assert len(bar.away.overtime_timeouts) == len(bar.home.overtime_timeouts) == 2
    # And the record stays where it is then.
    usual, overtime = (
        changed(
            "fox", dataclasses.replace(FULL, quarter=quarter), 871, away_record="9-4"
        )
        for quarter in (4, OVERTIME)
    )
    assert usual.any()
    assert (usual == overtime).all()


def test_a_record_on_fox_has_a_thin_dark_line_and_no_soft_edge():
    bar, scale = BARS["fox"], 4
    canvas = empty_canvas("fox", scale * _plate_width("fox"))
    canvas.record(bar.away, "9-4", (0, 0, 0))
    solid = np.asarray(canvas.image)[..., 3] / 255
    letters = letters_shape("fox", "away", "9-4", scale * _plate_width("fox"))
    # A pixel and a half around them, and right at them.
    far, near = (
        cv2.dilate(
            letters.astype(np.uint8),
            cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (reach, reach)),
        )
        > 0
        for reach in (2 * 6 + 1, 2 * 2 + 1)
    )
    assert not solid[~far].any()
    assert solid[near & ~letters].min() == pytest.approx(0.73, abs=0.01)


def test_nbc_raises_its_names_with_or_without_a_record():
    for side in (BARS["nbc"].away, BARS["nbc"].home):
        assert side.name is not None
        assert side.name.middle[1] == 60
        assert side.name.height == 28


@pytest.mark.parametrize("color", [(0, 53, 148), (211, 188, 141), (0, 0, 0)])
def test_nbc_writes_a_record_in_white_with_a_little_of_the_teams_color(color):
    # 28 percent of the tint that its arrows have.
    bar = BARS["nbc"]
    mixed = tuple(
        round(0.72 * white + 0.28 * tint)
        for white, tint in zip(bar.white, _tint(color), strict=True)
    )
    assert record_color(bar, color) == mixed


@pytest.mark.parametrize("team", ["away", "home"])
def test_a_record_on_nbc_stays_off_the_logo_the_arrow_and_the_down(team):
    # The Jets on the right come closest to the longest one.
    met = [name for name in MODERN_TEAMS if meets_logo("nbc", name, team, "10-3-1")]
    assert met == []
    bar, width = BARS["nbc"], _plate_width("nbc")
    display = dataclasses.replace(FULL, away_has_ball=team == "away")
    shows = changed("nbc", display, width, **{f"{team}_record": "10-3-1"})
    assert shows.any()
    assert not shows[bars.down_shape(bar, display, width) > 0].any()
    # The arrow beside the name is the part of this picture above those of the down.
    arrow = np.asarray(Image.open(_picture("nbc_arrows")).convert("L")) > 20
    arrow[floor(bar.down.middle[1] - bar.down.height) :] = False
    assert arrow.any()
    assert not shows[arrow[:, ::-1] if team == "away" else arrow].any()


@pytest.mark.parametrize("style", SQUEEZED)
@pytest.mark.parametrize("team", ["away", "home"])
def test_a_long_record_gets_narrower_and_never_lower(style, team):
    _, top, _, foot = record_area(style, team, "6-4")
    left, first, right, last = record_area(style, team, "10-3-1")
    assert right - left <= getattr(BARS[style], team).record.room + 1
    assert (first, last) == pytest.approx((top, foot), abs=0.5)


def written_wide(words: Words, text: str) -> float:
    """Return how wide a text is written on Netflix's bar, in plate pixels."""
    canvas = empty_canvas("netflix", 4 * _plate_width("netflix"))
    canvas.write(words, (text, "big"))
    left, _, right, _ = edges_of(np.asarray(canvas.image)[..., 3] > 128, 4)
    return right - left


@pytest.mark.parametrize(
    ("less", "is_narrower"), [(-5, False), (0, False), (1, True), (20, True)]
)
def test_a_text_is_squeezed_only_if_it_is_wider_than_its_room(less, is_narrower):
    font = _font(FLEX, 4 * 20)
    wide = font.getlength("12-2") / 4
    words = Words((443, 56), 20, font=FLEX, squeeze=True)
    usual = written_wide(words, "12-2")
    squeezed = written_wide(dataclasses.replace(words, room=wide - less), "12-2")
    share = (wide - less) / wide if is_narrower else 1
    assert squeezed == pytest.approx(usual * share, abs=0.3)


def _luminance(color) -> float:
    """Return how light a color is, as the rules for texts on the web have it."""
    parts = np.asarray(color, float) / 255
    linear = np.where(parts <= 0.04045, parts / 12.92, ((parts + 0.055) / 1.055) ** 2.4)
    return float(linear @ [0.2126, 0.7152, 0.0722])


def netflix_contrast(ink: Color, color: Color) -> float:
    """Return how well this ink can be read on the bar of a team of this color.

    On the side where that is harder.
    """
    nobody = Display("", 0, "", 0)
    plate = np.asarray(bars._paint_plate(BARS["netflix"], color, color, nobody))
    contrasts = []
    for columns in (slice(145, 189), slice(702, 746)):
        under = plate[38:54, columns, :3].reshape(-1, 3).mean(axis=0)
        darker, lighter = sorted((_luminance(ink), _luminance(under)))
        contrasts.append((lighter + 0.05) / (darker + 0.05))
    return min(contrasts)


@pytest.mark.parametrize(
    ("color", "written"),
    [
        # Usually 40 lighter than the team.
        ((0, 53, 148), (40, 93, 188)),
        ((32, 55, 49), (72, 95, 89)),
        ((252, 76, 2), (255, 116, 42)),
        # Black cannot be read so: it gets lighter until it can.
        ((0, 0, 0), (83, 83, 83)),
    ],
)
def test_netflix_writes_a_record_faintly_but_to_be_read(color, written):
    assert record_color(BARS["netflix"], color) == written


def test_every_record_on_netflix_can_be_read():
    for pair in (
        *PNFL_COLORS.values(),
        *NFL_CLASSIC_COLORS.values(),
        *NFL_MODERN_COLORS.values(),
    ):
        color = pair.primary
        written = record_color(BARS["netflix"], color)
        red, green, blue = (min(part + 40, 255) for part in color)
        usual = red, green, blue
        # At the limit it stays as it is; below it, it gets lighter than Netflix's own.
        assert (written == usual) == (netflix_contrast(usual, color) >= 2.0)
        least = 2.0 if written == usual else 2.6
        assert netflix_contrast(written, color) >= least


def gray(level: int) -> Color:
    return level, level, level


def test_a_record_on_netflix_gets_lighter_right_below_the_limit():
    # The darkest gray that it can be read on, and the one before.
    bar = BARS["netflix"]
    light = next(
        level
        for level in range(256)
        if netflix_contrast(gray(level + 40), gray(level)) >= 2.0
    )
    dark = light - 1
    assert record_color(bar, gray(light)) == gray(light + 40)
    lighter = record_color(bar, gray(dark))
    assert lighter[0] > dark + 40
    # And only as much as it has to.
    assert netflix_contrast(lighter, gray(dark)) >= 2.6
    assert netflix_contrast(gray(lighter[0] - 1), gray(dark)) < 2.6


@pytest.mark.parametrize(
    ("color", "written"),
    [
        ((0, 0, 0), (200, 200, 200)),
        ((0, 103, 120), (200, 221, 224)),
        ((255, 79, 0), (251, 216, 200)),
    ],
)
def test_world_feed_writes_a_record_dimmer_than_the_name(color, written):
    # A fifth of it is the team's own color, so that it does not outshine the name.
    for style in (WORLD, WORLD_PNFL):
        assert record_color(BARS[style], color) == written


@pytest.mark.parametrize(("team", "right"), [("away", 0), ("home", 355)])
def test_world_feed_makes_room_for_the_record(team, right):
    side = getattr(BARS["world"], team)
    assert side.name.middle[0] == 354 + right
    assert (side.name.height, side.name.room) == (30.5, 72.5)
    assert side.timeouts[0][0] == 278 + right
    # And so does the league's own version.
    assert getattr(BARS[WORLD_PNFL], team) == side


def name_area(team: str, name: str) -> tuple[float, float, float, float]:
    """Return where a short name is on the world feed, in plate pixels."""
    canvas = empty_canvas("world", 4 * _plate_width("world"))
    canvas.write(getattr(BARS["world"], team).name, (name, "big"))
    return edges_of(np.asarray(canvas.image)[..., 3] > 128, 4)


def test_world_feed_makes_a_long_name_narrower_and_never_lower():
    left, top, right, foot = name_area("away", "WAS")
    assert right - left <= 72.5
    _, usual_top, _, usual_foot = name_area("away", "SEA")
    assert (top, foot) == (usual_top, usual_foot)


@pytest.mark.parametrize("name", ["NY", "KC", "SEA", "WAS"])
@pytest.mark.parametrize(("team", "middle"), [("away", 354), ("home", 709)])
def test_world_feed_centers_every_name_on_one_place(name, team, middle):
    words = getattr(BARS["world"], team).name
    font = _font(words.font, 4 * words.height)
    # With the room that the font leaves beside the letters, which is not the same on
    # both sides of NY.
    wide, (start, end) = font.getlength(name), bars._ink(font, name)
    aside = (start + end - wide) / 2 * min(words.room / wide, 1 / 4)
    left, _, right, _ = name_area(team, name)
    assert (left + right) / 2 == pytest.approx(middle + aside, abs=0.5)


@pytest.mark.parametrize(("team", "right"), [("away", 0), ("home", 355)])
def test_world_feed_starts_a_word_logo_at_the_edge_of_its_team(team, right):
    shape = logo_shape("world", "jets", team, 4 * _plate_width("world"))
    left, top, end, foot = edges_of(shape, 4)
    assert left == pytest.approx(135 + right, abs=1)
    assert end - left == pytest.approx(137.4, abs=1)
    assert (top + foot) / 2 == pytest.approx(35, abs=1)


def tag_edges(team: str, text: str) -> tuple[float, float]:
    """Return the outer edge of Prime's tag near its top and near its foot.

    In plate pixels: its left edge for the visitors, its right one for the home team.
    """
    canvas = empty_canvas(PRIME, 4 * _plate_width(PRIME))
    canvas.record_ground(getattr(BARS[PRIME], team), text, (0, 0, 0))
    solid = np.asarray(canvas.image)[..., 3] > 128
    top, foot = (np.nonzero(solid[4 * row + 2])[0] for row in (64, 85))
    if team == "away":
        return top.min() / 4, foot.min() / 4
    return (top.max() + 1) / 4, (foot.max() + 1) / 4


@pytest.mark.parametrize(
    ("team", "text", "edges"),
    [
        ("away", "3-2", (130.0, 138.7)),
        ("away", "12-1", (130.0, 138.7)),
        ("away", "5-2-1", (114.0, 122.7)),
        ("home", "3-2", (762.7, 753.9)),
        ("home", "2-11", (778.7, 769.9)),
        ("home", "5-2-1", (778.7, 769.9)),
    ],
)
def test_prime_has_a_slanted_tag_of_two_widths(team, text, edges):
    assert tag_edges(team, text) == pytest.approx(edges, abs=1.5)


@pytest.mark.parametrize("team", ["away", "home"])
def test_primes_tag_reaches_to_the_score_and_gets_darker_there(team):
    width = _plate_width(PRIME)
    canvas = empty_canvas(PRIME, width)
    canvas.record_ground(getattr(BARS[PRIME], team), "3-2", (0, 0, 0))
    tag = np.asarray(canvas.image).astype(int)
    places = np.asarray(Image.open(_picture("prime_logos")).convert("L"))
    if team == "home":
        tag, places = tag[:, ::-1], places[:, ::-1]
    # Only from its top to its foot, and only where there are logos.
    assert not tag[:62, :, 3].any() and not tag[87:, :, 3].any()
    assert not tag[places == 0][:, 3].any()
    row = tag[75]
    line = np.nonzero(places[75, : width // 2] > 128)[0].max()
    assert row[line - 2, 3] > 128
    # Almost white and almost solid far from the score, less so at it.
    far, near = row[line - 34], row[line - 2]
    assert far[:3].min() > 220
    assert far[3] == pytest.approx(0.90 * 255, abs=4)
    assert near[:3].max() < far[:3].min() - 20
    assert near[3] == pytest.approx(0.73 * 255, abs=8)
    # And darker at its top than at its foot.
    upper = np.nonzero(places[64, : width // 2] > 128)[0].max()
    lower = np.nonzero(places[84, : width // 2] > 128)[0].max()
    assert tag[64, upper - 3, 0] < tag[84, lower - 3, 0] - 10


def test_primes_tag_lies_on_the_logo():
    # The Giants' logo is under it on the left.
    giants = {"away_name": CITY["giants"], "away_nickname": "giants"}
    width = _plate_width(PRIME)
    bare, tagged = (
        pixels(
            PRIME,
            dataclasses.replace(FULL, away_record=text, **giants),
            width,
            "modern",
        )[64:68, 119:145, :3]
        for text in ("", "10-3-1")
    )
    # Above the letters of the record, and far enough from the score.
    assert bare.min() < 100
    assert tagged.min() > 200


@pytest.mark.parametrize("art", ARTS)
@pytest.mark.parametrize("name", ["saints", "giants"])
def test_prime_writes_a_record_in_the_color_of_its_team(art, name):
    bar = BARS[PRIME]
    color = team_color(bar, find_team(CITY[name], name), art)
    assert record_color(bar, color) == color


def test_prime_has_no_tag_without_a_record():
    bar, width = BARS[PRIME], _plate_width(PRIME)
    plain = np.asarray(draw_bar(dataclasses.replace(bar, record_tag=None), FULL, width))
    assert (pixels(PRIME, FULL, width) == plain).all()
    # Nor behind the other team's.
    one = changed(PRIME, FULL, width, away_record="3-2")
    assert one[:, : width // 2].any() and not one[:, width // 2 :].any()


def test_the_leagues_own_version_of_prime_has_its_records_too():
    bar, league = BARS[PRIME], BARS[PRIME_PNFL]
    for name in ("away", "home", "record_tag", "record_ink", "logo_size"):
        assert getattr(league, name) == getattr(bar, name)


def with_and_without(
    team: str, text: str, art: str = "helmet", **names
) -> tuple[np.ndarray, np.ndarray]:
    """Return ESPN's bar without a record and with it, both from the team's outer end."""
    plain = dataclasses.replace(FULL, away_name="Toledo", home_name="Boise")
    plain = dataclasses.replace(plain, **names)
    both = (
        pixels(
            "espn",
            dataclasses.replace(plain, **{f"{team}_record": each}),
            _plate_width("espn"),
            art,
        )[..., :3]
        for each in ("", text)
    )
    before, after = (each[:, ::-1] if team == "home" else each for each in both)
    return before, after


def strip_share(team: str, text: str) -> np.ndarray:
    """Return how much light is left behind a record, by the distance to the outer end.

    Inside the rectangle, above the letters.
    """
    before, after = with_and_without(team, text)
    return after[80].sum(axis=1) / before[80].sum(axis=1)


@pytest.mark.parametrize("team", ["away", "home"])
def test_espn_darkens_the_corner_under_a_record_and_fades_out(team):
    share = strip_share(team, "8-5")
    # Lighter than on the network, so that it does not distract from a logo.
    assert share[10] == pytest.approx(0.46, abs=0.08)
    assert share[20] < share[60] < share[95] < 1
    assert share[106] == pytest.approx(1, abs=0.02)
    # It starts a little inside the bar, and ends above its lower edge.
    assert share[5] == 1
    before, after = with_and_without(team, "8-5")
    assert (after[70:75] == before[70:75]).all()
    assert (after[100:] == before[100:]).all()


@pytest.mark.parametrize("team", ["away", "home"])
def test_espns_rectangle_is_as_long_for_every_record(team):
    assert (strip_share(team, "8-5") == strip_share(team, "10-3-1")).all()


@pytest.mark.parametrize("team", ["away", "home"])
def test_espn_has_a_line_in_the_teams_color_on_the_rectangle(team):
    before, after = with_and_without(team, "8-5", **{f"{team}_name": "Green Bay"})
    # Outside the helmet.
    row, column = 76, 30
    assert after[row, column, 1] - before[row, column, 1] > 20
    assert after[row, column, 1] > after[row, column, 0]
    # It gets weaker from 40 on.
    plain, lined = with_and_without(team, "8-5")
    light = (lined - plain)[row].sum(axis=1)
    assert light[39] > light[70] > light[100] > 0
    assert light[107] == light[5] == 0


@pytest.mark.parametrize("team", ["away", "home"])
@pytest.mark.parametrize(("name", "goes_on"), [("bengals", False), ("patriots", True)])
def test_the_line_on_espn_ends_sooner_on_a_logo(name, goes_on, team):
    # The Bengals' logo is there on this row, and the Patriots' is above it.
    row, beyond = 76, slice(83, 104)
    logo = logo_shape("espn", name, team, _plate_width("espn"))
    logo = logo[:, ::-1] if team == "home" else logo
    assert (logo[row, beyond] != goes_on).all()
    names = {f"{team}_name": CITY[name], f"{team}_nickname": name}
    before, after = with_and_without(team, "8-5", "modern", **names)
    light = (after - before)[row, beyond].sum(axis=1)
    assert ((light > 0) == goes_on).all()


def test_espn_has_no_rectangle_and_no_line_without_a_record():
    bar, width = BARS["espn"], _plate_width("espn")
    plain = dataclasses.replace(bar, record_strip=None)
    assert (
        pixels("espn", FULL, width) == np.asarray(draw_bar(plain, FULL, width))
    ).all()


def test_espn_takes_the_dash_of_a_record_from_a_font_with_a_shorter_one():
    canvas = empty_canvas("espn", 4 * _plate_width("espn"))
    words = BARS["espn"].away.record
    assert words is not None
    canvas.write(words, ("8-5", "big"))
    solid = np.asarray(canvas.image)[..., 3] > 128
    # Between the two digits, on the row of the dash.
    edges = np.flatnonzero(np.diff(solid.any(axis=0).astype(int)))
    (_, _), (start, end), (_, _) = edges.reshape(-1, 2)
    short, long = (
        last - first
        for font in (FLEX, WIDE)
        for first, last in [bars._ink(_font(font, 4 * words.height), "-")]
    )
    assert end - start == pytest.approx(short, abs=1.5)
    assert end - start < long - 4
