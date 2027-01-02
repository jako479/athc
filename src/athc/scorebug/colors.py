"""Which color each team has on a network's bar, and what is written on it."""

from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from athc.scorebug.teams import (
    CBS_ALTERNATES,
    CBS_DARK_AT_HOME,
    CBS_WHITE,
    ESPN_BOXES,
    NBC_GLOWS,
    NBC_WHITES,
    NETWORK_COLORS,
    PRIME_INKS,
    PRIME_PANELS,
    Color,
    Team,
    White,
)

BLACK: Color = (0, 0, 0)
# On CBS two colors are too alike if they are less far apart than the first, and one is
# not lighter than the other by the second: both in CIELAB, where equal distances look
# equally different. CBS itself changed a color in all 20 of its games of 2026 in which
# the two teams' usual ones were like that.
ALIKE = 45
AS_LIGHT = 22
# From this lightness on a color on CBS has the down in black: its white, and the gold
# and silver of some teams. CBS has it in white on its lightest other one, the Saints'.
LIGHT = 69
# NBC's texts are not plain white. Each has this white with a share of the team's color
# at its strongest: measured on 26 teams.
NBC_NAME_TINT = 244, 0.05
NBC_SCORE_TINT = 242, 0.07
NBC_DOWN_TINT = 251, 0.14
NBC_RECORD_TINT = 250, 0.26
# Prime's texts in a team's color are never lighter than this.
DARK_ENOUGH = 110
# From sRGB to XYZ, in shares of its white.
XYZ = np.array(
    [[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]]
) / [[0.9505], [1.0], [1.089]]


@dataclass(frozen=True)
class Paint:
    """How a team's side of a bar is painted."""

    color: Color
    # What the down, the name, the points and the record are written in, if not as the
    # bar has it for every team.
    down_ink: Color | None = None
    name_ink: Color | None = None
    score_ink: Color | None = None
    record_ink: Color | None = None
    # What is behind the logo and in the box for the down, if not the color itself.
    panel: Color | None = None
    box: Color | None = None
    # What the color turns into at the foot of NBC's bar, and all of NBC's white.
    glow: Color | None = None
    white: White | None = None
    # Whether the side is white, on which a team can have another logo.
    is_white: bool = False


def to_lab(color: Color) -> np.ndarray:
    """Return the color in CIELAB, where equal distances look equally different."""
    shares = np.array(color) / 255
    linear = np.where(
        shares <= 0.04045, shares / 12.92, ((shares + 0.055) / 1.055) ** 2.4
    )
    xyz = XYZ @ linear
    x, y, z = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.array([116 * y - 16, 500 * (x - y), 200 * (y - z)])


def are_alike(one: Color, other: Color) -> bool:
    """Tell whether two teams in these colors are hard to tell apart.

    Two that are alike but not as light, such as blue and light blue, are not.
    """
    here, there = to_lab(one), to_lab(other)
    near = float(np.linalg.norm(here - there)) < ALIKE
    return near and abs(float(here[0] - there[0])) < AS_LIGHT


def pick_art(team: Team, art: str) -> str:
    """Return the kind of logo that the team really has, asked for this one."""
    return "classic" if art == "modern" and not team.has_modern_logo else art


@lru_cache(maxsize=64)
def paint_teams(plate: str, away: Team, home: Team, art: str) -> tuple[Paint, Paint]:
    """Return how the visitors and the home team are painted on this network's bar.

    With the modern logos each network has its own colors. CBS then has some home teams
    in their dark color, and changes one of the two if they are too alike.
    """
    paints = _paint_team(plate, away, art), _paint_team(plate, home, art)
    if plate != "cbs" or art != "modern":
        return paints
    return _paint_on_cbs(away, home, *paints)


def _paint_team(plate: str, team: Team, art: str) -> Paint:
    """Return how a team is usually painted on this network's bar."""
    match pick_art(team, art):
        case "helmet":
            return Paint(team.pnfl.primary)
        case "classic":
            return Paint(team.classic.primary)
    if plate == "nbc" and team.name in NBC_WHITES:
        white = NBC_WHITES[team.name]
        ink, score = white.ink, _tint_white(NBC_SCORE_TINT, white.end)
        return Paint(white.top, ink, ink, score, ink, white=white, is_white=True)
    color = NETWORK_COLORS[plate].get(team.name, team.modern.primary)
    match plate:
        case "nbc":
            glow = NBC_GLOWS.get(team.name) or _find_glow(color)
            return Paint(
                color,
                down_ink=_tint_white(NBC_DOWN_TINT, glow),
                name_ink=_tint_white(NBC_NAME_TINT, glow),
                score_ink=_tint_white(NBC_SCORE_TINT, glow),
                record_ink=_tint_white(NBC_RECORD_TINT, glow),
                glow=glow,
            )
        case "prime":
            ink = PRIME_INKS.get(team.name) or _darken(color)
            panel = PRIME_PANELS.get(team.name)
            return Paint(color, down_ink=ink, record_ink=ink, panel=panel)
        case "espn":
            return Paint(color, box=ESPN_BOXES.get(team.name))
    return _paint(plate, color)


def _tint_white(tint: tuple[int, float], color: Color) -> Color:
    """Return a white with a share of this color in it, at the color's strongest."""
    white, share = tint
    most = max(*color, 1)
    red, green, blue = (
        round(white + (each * 255 / most - white) * share) for each in color
    )
    return red, green, blue


def _darken(color: Color) -> Color:
    """Return the color, or a darker one if it is too light to be read on white."""
    part = min(DARK_ENOUGH / max(*color, 1), 1)
    red, green, blue = (round(each * part) for each in color)
    return red, green, blue


def _find_glow(color: Color) -> Color:
    """Return what a color turns into at the foot of NBC's bar.

    Dark ones get much lighter there, and light ones hardly change: measured on 14
    teams.
    """
    most = max(*color, 1)
    red, green, blue = (round(each * (0.35 * most + 112) / most) for each in color)
    return red, green, blue


def _paint(plate: str, color: Color) -> Paint:
    """Return how a side in this color is painted."""
    if plate != "cbs":
        return Paint(color)
    ink = BLACK if to_lab(color)[0] >= LIGHT else None
    return Paint(color, ink, is_white=color == CBS_WHITE)


def _paint_on_cbs(
    away: Team, home: Team, here: Paint, there: Paint
) -> tuple[Paint, Paint]:
    """Return the two as CBS has them, with one in its alternate if they are too alike.

    CBS mostly changes the visitors. So they come first, then the home team, and only
    then the official second color of a team that CBS never changed.
    """
    alternate = _find_alternate(home)
    if alternate is not None and home.name in CBS_DARK_AT_HOME:
        # The two change places: now its usual color is the one to change to.
        alternate, there = there.color, _paint("cbs", alternate)
    if not are_alike(here.color, there.color):
        return here, there
    for own, theirs in (
        (_find_alternate(away), alternate),
        (_find_backup(away), _find_backup(home)),
    ):
        if own is not None and not are_alike(own, there.color):
            return _paint("cbs", own), there
        if theirs is not None and not are_alike(here.color, theirs):
            return here, _paint("cbs", theirs)
    return here, there


def _find_alternate(team: Team) -> Color | None:
    """Return the second color that CBS itself has for the team, if it has one."""
    return CBS_ALTERNATES.get(team.name) if team.has_modern_logo else None


def _find_backup(team: Team) -> Color | None:
    """Return the official second color of a team that CBS only has in one."""
    if not team.name or _find_alternate(team) is not None:
        return None
    return (team.modern if team.has_modern_logo else team.classic).alternate
