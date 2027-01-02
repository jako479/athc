"""The colors of the teams on each network's bar."""

import dataclasses
import math
from itertools import permutations

import numpy as np
import pytest

from athc.scorebug import bars, colors
from athc.scorebug.bars import BARS, draw_bar, draw_layers
from athc.scorebug.colors import BLACK, Paint, are_alike, paint_teams, to_lab
from athc.scorebug.display import Display, Penalty
from athc.scorebug.penalty.show import Show
from athc.scorebug.teams import (
    CBS_ALTERNATES,
    CBS_DARK_AT_HOME,
    CBS_WHITE,
    CITIES,
    NBC_WHITES,
    NETWORK_COLORS,
    NFL_CLASSIC_COLORS,
    NFL_MODERN_COLORS,
    PNFL_COLORS,
    PRIME_PANELS,
    UNKNOWN_COLOR,
    Team,
    find_team,
)

CITY = {name: city for city, (_, *names) in CITIES.items() for name in names}
# The modern logo of the Rams does not fit them in St. Louis.
CITY["rams"] = "Los Angeles"
# As wide as the plates, so that a pixel is a place on them.
WIDTH = {"cbs": 814, "nbc": 962}


def team(name: str) -> Team:
    return find_team(CITY[name], name)


def paint(plate: str, away: str, home: str, art: str = "modern") -> tuple[Paint, Paint]:
    return paint_teams(plate, team(away), team(home), art)


def score(away: str, home: str, **others) -> Display:
    """Return a score in which the visitors have the ball."""
    display = Display(CITY[away], 7, CITY[home], 10, 2, 500, 3, 3, 2, 8, 20, True)
    display = dataclasses.replace(display, away_nickname=away, home_nickname=home)
    return dataclasses.replace(display, **others)


def test_every_network_has_a_color_for_every_team_of_today():
    assert set(NETWORK_COLORS) == {bar.plate for bar in BARS.values()}
    for plate, colors_there in NETWORK_COLORS.items():
        whites = set(NBC_WHITES) if plate == "nbc" else set()
        assert not whites & set(colors_there)
        assert whites | set(colors_there) == set(NFL_MODERN_COLORS)
    assert set(CBS_ALTERNATES) <= set(NFL_MODERN_COLORS)
    assert set(CBS_ALTERNATES) >= CBS_DARK_AT_HOME


@pytest.mark.parametrize("plate", ["fox", "nbc"])
def test_only_cbs_changes_a_color(plate):
    here, there = paint(plate, "cardinals", "chiefs")
    assert here.color == NETWORK_COLORS[plate]["cardinals"]
    assert there.color == NETWORK_COLORS[plate]["chiefs"]
    assert not here.is_white and not there.is_white
    assert (here.glow is not None) == (plate == "nbc")


def test_a_team_that_is_gone_has_its_colors_of_1998():
    oilers, chiefs = paint("fox", "oilers", "chiefs")
    assert oilers.color == NFL_CLASSIC_COLORS["oilers"].primary
    assert chiefs.color == NETWORK_COLORS["fox"]["chiefs"]


def test_cbs_has_the_leagues_colors_with_helmets_and_those_of_1998_with_its_logos():
    # Both teams are in red there, and stay so.
    for art, pairs in (("helmet", PNFL_COLORS), ("classic", NFL_CLASSIC_COLORS)):
        here, there = paint("cbs", "cardinals", "redskins", art)
        assert here == Paint(pairs["cardinals"].primary)
        assert there == Paint(pairs["redskins"].primary)


@pytest.mark.parametrize(("away", "home"), [("jets", "dolphins")])
def test_cbs_keeps_two_colors_of_which_one_is_much_lighter(away, home):
    here, there = paint("cbs", away, home)
    assert here.color == NETWORK_COLORS["cbs"][away]
    assert there.color == NETWORK_COLORS["cbs"][home]


@pytest.mark.parametrize(
    ("away", "home", "own", "theirs"),
    [
        # The visitors change, to CBS's own second color for them.
        ("ravens", "cowboys", CBS_WHITE, None),
        # They have none, so the home team does.
        ("falcons", "broncos", None, CBS_ALTERNATES["broncos"]),
        # Neither has one: the visitors get their official one.
        ("packers", "eagles", NFL_MODERN_COLORS["packers"].alternate, None),
        # That of the visitors is too alike as well, and the home team has none.
        ("jets", "eagles", None, NFL_MODERN_COLORS["eagles"].alternate),
    ],
)
def test_cbs_changes_one_of_two_colors_that_are_too_alike(away, home, own, theirs):
    here, there = paint("cbs", away, home)
    assert here.color == (own or NETWORK_COLORS["cbs"][away])
    assert there.color == (theirs or NETWORK_COLORS["cbs"][home])


@pytest.mark.parametrize("name", ["bengals", "browns"])
def test_cbs_has_two_teams_in_their_dark_color_at_home(name):
    usual, dark = NETWORK_COLORS["cbs"][name], CBS_ALTERNATES[name]
    assert paint("cbs", "titans", name)[1].color == dark
    assert paint("cbs", name, "titans")[0].color == usual
    # Only on CBS, and only with the modern logos.
    assert paint("fox", "titans", name)[1].color == NETWORK_COLORS["fox"][name]
    assert paint("cbs", "titans", name, "helmet")[1] == Paint(team(name).pnfl.primary)


@pytest.mark.parametrize(
    ("away", "home", "own", "theirs"),
    [
        # The visitors change, as in every other game.
        ("raiders", "bengals", CBS_WHITE, CBS_ALTERNATES["bengals"]),
        # They have no other color that works, so the home team has its usual one.
        (
            "packers",
            "browns",
            NETWORK_COLORS["cbs"]["packers"],
            NETWORK_COLORS["cbs"]["browns"],
        ),
    ],
)
def test_a_dark_home_team_on_cbs_is_told_apart_too(away, home, own, theirs):
    here, there = paint("cbs", away, home)
    assert (here.color, there.color) == (own, theirs)


def test_no_two_teams_are_too_alike_on_cbs():
    gold = NFL_MODERN_COLORS["rams"].alternate
    for away, home in permutations(sorted(NFL_MODERN_COLORS), 2):
        here, there = paint("cbs", away, home)
        assert not are_alike(here.color, there.color), (away, home)
        # The Rams have a white of CBS's own, so never this.
        assert gold not in (here.color, there.color)


def test_teams_that_are_not_known_stay_as_they_are_on_cbs():
    unknown = find_team("Toledo")
    paints = paint_teams("cbs", unknown, unknown, "modern")
    assert [each.color for each in paints] == [UNKNOWN_COLOR, UNKNOWN_COLOR]


def test_two_colors_are_alike_right_below_both_limits(monkeypatch):
    one, other = (8, 31, 75), (64, 32, 143)
    here, there = to_lab(one), to_lab(other)
    apart = float(np.linalg.norm(here - there))
    lighter = abs(float(here[0] - there[0]))
    for name, limit in (("ALIKE", apart), ("AS_LIGHT", lighter)):
        assert are_alike(one, other)
        with monkeypatch.context() as patch:
            patch.setattr(colors, name, limit)
            assert not are_alike(one, other)
            patch.setattr(colors, name, math.nextafter(limit, math.inf))
            assert are_alike(one, other)


def test_the_down_on_cbs_is_black_from_a_lightness_on(monkeypatch):
    lightness = float(to_lab(CBS_WHITE)[0])
    monkeypatch.setattr(colors, "LIGHT", lightness)
    assert colors._paint("cbs", CBS_WHITE).down_ink == BLACK
    monkeypatch.setattr(colors, "LIGHT", math.nextafter(lightness, math.inf))
    assert colors._paint("cbs", CBS_WHITE).down_ink is None


def test_no_usual_color_on_cbs_has_the_down_in_black():
    # As on CBS, whose lightest are the Saints' and the Jaguars'.
    for color in NETWORK_COLORS["cbs"].values():
        assert colors._paint("cbs", color).down_ink is None
    # The gold and silver that CBS does not use has.
    for name in ("vikings", "packers", "commanders", "lions", "eagles", "jaguars"):
        gold = NFL_MODERN_COLORS[name].alternate
        assert colors._paint("cbs", gold).down_ink == BLACK


@pytest.mark.parametrize("away_has_ball", [True, False])
def test_cbs_writes_the_down_in_black_only_for_the_white_team(away_has_ball):
    display = score("cardinals", "chiefs", away_has_ball=away_has_ball)
    bar = BARS["cbs"]
    ink = BLACK if away_has_ball else bar.white
    assert bars.down_color(bar, display, "modern") == ink
    layers = draw_layers(bar, display, 2 * WIDTH["cbs"], "modern")
    written = layers.text[layers.text[..., 3] == 255][:, :3]
    assert len(written) and (written == ink).all(axis=1).mean() > 0.9


@pytest.mark.parametrize("name", sorted(NBC_WHITES))
def test_nbc_has_four_teams_in_white_with_dark_texts(name):
    for here in (paint("nbc", name, "broncos")[0], paint("nbc", "broncos", name)[1]):
        ink = NBC_WHITES[name].ink
        assert here.is_white
        assert here.name_ink == here.down_ink == ink
        assert max(ink) < 120 < min(here.color)
    # With the other logos they are like any team.
    assert not paint("nbc", name, "broncos", "helmet")[0].is_white
    assert not paint("nbc", name, "broncos", "classic")[0].is_white


def ground(away: str, home: str, away_has_ball: bool) -> np.ndarray:
    """Return how light NBC's bar is before anything lies on it."""
    display = score(away, home, away_has_ball=away_has_ball)
    layers = draw_layers(BARS["nbc"], display, WIDTH["nbc"], "modern")
    return layers.ground[..., :3].mean(axis=2)


@pytest.mark.parametrize("name", sorted(NBC_WHITES))
def test_nbcs_white_is_dark_beside_the_score(name):
    light = ground(name, "broncos", True)
    # Behind the name, and right and left of the points.
    assert light[42:48, 215:260].min() > 180
    assert light[42:48, 318:330].max() < 110
    assert light[42:48, 380:400].max() < 60
    # The box for the down is white for longer.
    assert light[112:128, 200:330].min() > 180
    # The home team's is the same, turned around.
    turned = ground("broncos", name, False)[:, ::-1]
    assert np.abs(turned - light)[40:128, 150:400].max() < 3


def test_nbcs_white_gets_bluer_toward_the_foot():
    layers = draw_layers(
        BARS["nbc"], score("cowboys", "broncos"), WIDTH["nbc"], "modern"
    )
    shown = layers.ground[:, 200:215, :3].astype(int).mean(axis=1)
    blue = shown[:, 2] - shown[:, 0]
    # A cool white: never yellow, and much bluer at the foot of each part.
    assert blue[40:132].min() >= 3
    assert blue[96] > blue[44] + 20
    assert blue[130] > blue[110] + 20


@pytest.mark.parametrize("name", ["broncos", "jaguars"])
def test_a_team_on_nbc_glows_at_the_foot_of_its_bar(name):
    bar, width = BARS["nbc"], WIDTH["nbc"]
    display = score(name, "cowboys")
    shown = draw_layers(bar, display, width, "modern").ground[..., :3].astype(int)
    here = paint("nbc", name, "cowboys")[0]
    assert here.glow is not None
    top, foot = shown[44, 200:215].mean(axis=0), shown[129, 200:330].mean(axis=0)
    # Each end is in its own color, but for the shading.
    for seen, color in ((top, here.color), (foot, here.glow)):
        parts = seen / np.array(color)
        strong = np.array(color) > 30
        assert parts[strong].max() / parts[strong].min() < 1.15
    assert foot.max() > top.max() + 20
    # Only the modern logos have it.
    assert paint("nbc", name, "cowboys", "helmet")[0].glow is None


def test_the_edge_of_the_box_on_nbc_has_some_of_the_glow():
    bar, width = BARS["nbc"], WIDTH["nbc"]
    shown, plain = (
        draw_layers(bar, score("jaguars", "broncos"), width, art).ground[..., :3]
        for art in ("modern", "helmet")
    )
    edge = shown[134:138, 100:330].astype(int).max(axis=0)
    gray = plain[134:138, 100:330].astype(int).max(axis=0)
    # Lighter and more in the color of the glow, which is teal, than with the helmets.
    teal, usual = (each[:, 1:].mean(axis=1) - each[:, 0] for each in (edge, gray))
    assert (teal - usual).min() > 15
    assert edge.max(axis=1).min() > gray.max(axis=1).max()
    # The circle in the middle keeps its own.
    middle = np.s_[128:, 460:502]
    assert np.abs(shown[middle].astype(int) - plain[middle]).max() < 12


def strong_channel(color: tuple[int, int, int]) -> int:
    return color.index(max(color))


@pytest.mark.parametrize("name", ["chiefs"])
def test_nbcs_texts_have_some_of_the_teams_color(name):
    here = paint("nbc", name, "cowboys")[0]
    assert here.glow is not None
    inks = here.name_ink, here.score_ink, here.down_ink, here.record_ink
    spread = []
    for ink in inks:
        assert ink is not None
        # Still a white, and the color of the team in it is that of its glow.
        assert min(ink) > 170
        assert ink[strong_channel(here.glow)] == max(ink)
        spread.append(max(ink) - min(ink))
    # Least in the name, then the points and the down, most in the record.
    assert spread == sorted(spread)
    assert spread[0] >= 4 and spread[-1] > 3 * spread[0]


def test_the_points_of_nbcs_white_teams_are_white():
    here = paint("nbc", "cowboys", "broncos")[0]
    assert here.score_ink is not None and min(here.score_ink) > 220
    assert here.record_ink == here.name_ink == NBC_WHITES["cowboys"].ink
    bar, width = BARS["nbc"], 2 * WIDTH["nbc"]
    display = score("cowboys", "broncos", away_record="5-4", home_record="6-3")
    shown = np.asarray(draw_bar(bar, display, width, "modern"))[..., :3].astype(int)
    points = shown[90:170, 670:750]
    name = shown[90:145, 350:540]
    assert (points == here.score_ink).all(axis=2).any()
    assert (name == here.name_ink).all(axis=2).any()


@pytest.mark.parametrize("name", ["lions", "packers"])
def test_prime_has_another_color_behind_some_logos(monkeypatch, name):
    monkeypatch.setattr(bars, "find_emblem", lambda *_: None)
    bar, width = BARS["prime"], 893
    shown = draw_layers(bar, score(name, "bears"), width, "modern").ground.astype(int)
    color = np.array(NETWORK_COLORS["prime"][name])
    behind = np.array(PRIME_PANELS.get(name, tuple(color)))
    for place, wanted in (((20, 90), behind), ((20, 210), color)):
        seen = shown[place][:3]
        # But for the shading, and a little of the gray of the bar.
        share = seen.sum() / wanted.sum()
        assert np.abs(seen - wanted * share).max() < 14
    # Only with the modern logos.
    assert paint("prime", name, "bears", "helmet")[0].panel is None


def test_primes_texts_are_dark_enough_to_be_read():
    for name in NFL_MODERN_COLORS:
        here = paint("prime", name, "bears")[0]
        assert here.down_ink is not None and here.down_ink == here.record_ink
        assert max(here.down_ink) <= 130
    # Right at the limit a color stays as it is, and one above it gets darker.
    limit = colors.DARK_ENOUGH
    assert colors._darken((0, 20, limit)) == (0, 20, limit)
    assert max(colors._darken((0, 20, limit + 1))) == limit


def test_the_steelers_have_a_gray_box_on_espn():
    bar, width = BARS["espn"], 984
    for name, is_gray in (("steelers", True), ("chiefs", False)):
        display = score(name, "jaguars")
        box = draw_layers(bar, display, width, "modern").ground[18:30, 430:560, :3]
        spread = np.ptp(box.astype(int).mean(axis=(0, 1)))
        assert (spread < 10) == is_gray
    assert paint("espn", "steelers", "jaguars")[0].color == (171, 129, 37)


@pytest.fixture
def logos(monkeypatch) -> list[str]:
    """Gather the modern logos that are drawn."""
    drawn: list[str] = []
    draw = bars._Canvas.modern_logo

    def spy(canvas, name, side):
        drawn.append(name)
        draw(canvas, name, side)

    monkeypatch.setattr(bars._Canvas, "modern_logo", spy)
    return drawn


YELLOW_LOGO, BLUE_LOGO = "logos/modern/rams.png", "logos/alternate/rams.png"


@pytest.mark.parametrize(
    ("style", "away", "home", "logo"),
    [
        # On NBC they are always white, on CBS when they have to change.
        ("nbc", "rams", "broncos", BLUE_LOGO),
        ("cbs", "rams", "colts", BLUE_LOGO),
        ("cbs", "rams", "cardinals", YELLOW_LOGO),
    ],
)
def test_the_rams_have_their_blue_logo_only_on_white(logos, style, away, home, logo):
    draw_bar(BARS[style], score(away, home), 400, "modern")
    assert [each for each in logos if "rams" in each] == [logo]


@pytest.mark.parametrize(("against_away", "is_dark"), [(True, True), (False, False)])
def test_cbs_writes_the_player_of_a_white_team_in_black(against_away, is_dark):
    bar, width = BARS["cbs"], WIDTH["cbs"]
    penalty = Penalty("Holding", against_away, "Joe", "Smith", "OT", 72)
    display = score("cardinals", "chiefs", flag=True, penalty=penalty)
    below = bars.under_flag(bar, display)
    layers = draw_layers(bar, below, width, "modern")
    show = Show(bar, display, 0.0, True)
    tinted = draw_layers(bar, below, width, "modern", show.looks).empty
    picture = show.paint(layers.whole, layers, tinted, "modern", 9.0)
    tab = picture[: len(picture) - len(layers.whole)]
    half = tab[:, : width // 4] if against_away else tab[:, -width // 4 :]
    letters = half[half[..., 3] == 255][:, :3].astype(int)
    assert (letters.max(axis=1) < 40).any() == is_dark
