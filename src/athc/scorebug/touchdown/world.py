"""The world feed's touchdown graphic.

A band as wide as the picture opens over the bar. TOUCHDOWN grows on it in the team's
second color, then the second color opens as well, with the word in the first one. The
logo follows, much larger than the band, then the nickname beside the logo in both
colors, and the band closes. No player is named.

Times are in pictures of the broadcast, of 30 a second, since the last one with only the
bar. Sizes are in pixels of a 1080p broadcast, and places start in the middle of the
band: on TV it is 1920 pixels wide and the bar 1475, but here the bar is almost as wide
as the picture. So all of it is smaller beside the bar, and looks on the whole picture
as it does on TV.
"""

from dataclasses import dataclass
from functools import lru_cache
from math import ceil, floor

import cv2
import numpy as np

from athc.scorebug.bars import _soften, bar_rows
from athc.scorebug.changes import Table, along, at
from athc.scorebug.colors import BLACK, to_lab
from athc.scorebug.penalty.parts import Letters, write_once
from athc.scorebug.teams import Color
from athc.scorebug.touchdown.parts import Graphic, Scene

WHITE: Color = (255, 255, 255)

# How large a pixel of TV is on the plate: as the game's picture, of 1482 pixels of the
# plate, is to one of 1920.
UNIT = 1482 / 1920
# The band, and where its foot is on the plate: as far below the bar as there is room.
HIGH = 215
FOOT = 77
MIDDLE = FOOT - HIGH / 2 * UNIT

# How much lighter than the team's color each place of its ground is, from the top of
# the band to its foot: the same for the Panthers and the Eagles.
SHADES: Table = (
    (0, 29),
    (0.03, 27),
    (0.06, 21),
    (0.1, 12),
    (0.15, 3),
    (0.19, -6),
    (0.22, -8),
    (0.3, -3),
    (0.4, 5),
    (0.49, 14),
    (0.5, 12),
    (0.52, -32),
    (0.56, -35),
    (0.7, -40),
    (0.85, -46),
    (0.94, -51),
    (1, -57),
)


def _by_picture(*values: float, first: float = 0) -> Table:
    """Return a table with a value for each picture of the broadcast."""
    return tuple((first + index, value) for index, value in enumerate(values))


# How much of its height the band has when it opens and when it closes.
OPENS = _by_picture(0, 0.27, 0.55, 0.755, 0.865, 0.94, 0.977, 0.995, 1)
CLOSES = _by_picture(
    *(1, 0.995, 0.986, 0.977, 0.967, 0.958, 0.93, 0.905, 0.884, 0.865, 0.845, 0.81),
    *(0.765, 0.715, 0.66, 0.605, 0.544, 0.474, 0.386, 0.307, 0.214, 0.1, 0),
    first=126,
)
# It is see-through just before the end.
THINS = _by_picture(1, 0.6, 0, first=146)
# The bar behind the band goes before the band covers all of it, and is back before the
# band is gone: here it reaches further down than on TV, where the band hides it.
BAR_GOES = _by_picture(1, 1, 0.6, 0.2, 0)
BAR_IS_BACK = _by_picture(0, 0.25, 0.5, 0.75, 1, first=137)
# The same for the second color, which opens over the first one.
SECOND_OPENS = _by_picture(0, 0.65, 0.8, 0.907, 0.96, 0.985, 1, first=11)
SECOND_COMES = _by_picture(0, 0.82, 1, first=11)

# How wide the first TOUCHDOWN is, and the second one, which grows evenly.
FIRST_GROWS = _by_picture(
    *(0, 184, 430, 645, 826, 988, 1132, 1251, 1358, 1446, 1510, 1555, 1592, 1620)
)
SECOND_GROWS: Table = ((12, 625), (36, 1965))
# How much wider than each word the faint copy behind it is, and how solid.
WORD_COPY, WORD_COPY_SOLID = 1.29, 0.115
NAME_COPY: Table = ((74, 1.455), (75, 1.5), (77, 1.535))
NAME_COPY_SOLID = 0.165

# One ground goes over to the next: how solid it is, with the logo on the first one.
LOGO_COMES = _by_picture(0, 0.36, 0.84, 0.99, 1, first=31)
NAME_GROUND_COMES = _by_picture(0, 0.3, 0.65, 0.88, 1, first=55)
NAME_COMES = _by_picture(0, 0.4, 0.84, 1, first=58)
OTHER_NAME_GOES = _by_picture(1, 0.5, 0, first=73)
FIRST_IS_BACK = _by_picture(0, 0.4, 0.8, 1, first=73)
INK_COMES = _by_picture(0, 0.7, 1, first=74)

# How large the logo is, of what it is at the left end of the band.
LOGO_GROWS: Table = ((31, 1.14), (59, 2.14))
LOGO_SHRINKS = _by_picture(
    *(1, 0.988, 0.976, 0.945, 0.927, 0.895, 0.845, 0.79, 0.73, 0.644, 0.55, 0.447),
    *(0.316, 0.189, 0),
    first=125,
)
LOGO_GOES = _by_picture(1, 0.85, 0.45, 0, first=136)
# There it is this wide, unless it gets higher than that. The middle of it is so far
# from the end of the band. A helmet is further in, as what is on it would be cut off.
LOGO_WIDE, LOGO_HIGH = 456, 340
LOGO_IN, HELMET_IN = 65, 150

# How large the nickname is, of what it is in the end.
NAME_GROWS: Table = (
    (58, 0.72),
    (59, 0.744),
    (60, 0.769),
    (61, 0.791),
    (62, 0.811),
    (64, 0.847),
    (66, 0.876),
    (68, 0.906),
    (70, 0.926),
    (72, 0.947),
    (74, 0.96),
    (76, 0.97),
    (80, 0.988),
    (84, 0.995),
    (96, 1),
)
NAME_SHRINKS = _by_picture(
    *(1, 0.943, 0.875, 0.811, 0.741, 0.673, 0.607, 0.54, 0.473, 0.405, 0.339, 0.271),
    *(0.205, 0.14, 0.07, 0),
    first=133,
)

# The word, as wide as it ever gets, and the nickname. Each team's own letters would be
# a font for each of them: here all have the same ones, about as wide as the mean of the
# Panthers' and the Eagles'.
WORD = Letters(150, font="segoeuiz.ttf", gap=0.295)
NAME = Letters(130, weight=850, width=80, slant=-10, gap=0.03)
# The logo at the left end does not reach into this.
NAME_ROOM = 1300

# Without a logo its part of the graphic is left out, and the nickname stays longer.
LOGO_TAKES = 24
SHRINKS_AT = 126

# How far apart two colors have to be in lightness, of 100, so that a word in the one
# can be read on the other; and for a second color that is the darker one, as the
# team's own gets dark toward the foot, and for the nickname on that. Else the word is
# in white or black.
READABLE, CLEAR = 30, 45
# From this lightness on black is easier to read on a color than white.
LIGHT = 60
# On a ground darker than this the faint copies are white.
DARK = 12


@dataclass(frozen=True)
class _Shape:
    """A word or a logo around the middle of the band."""

    # How solid it is at its full size and at smaller ones, each half the one before.
    solid: tuple[np.ndarray, ...]
    # A logo's colors in the same sizes. A word has one color, given where it is laid.
    colors: tuple[np.ndarray, ...] | None
    # How wide the full one is, in pixels of TV, without what is empty around it.
    wide: float


@dataclass(frozen=True)
class _Parts:
    """All that is slow to draw or to find, for one touchdown."""

    color: Color
    other: Color
    # What the nickname is written in on the team's color, and the faint copies.
    ink: Color
    copy: Color
    word: _Shape
    name: _Shape
    logo: _Shape | None
    # How far the middle of the logo is from the end of the band.
    logo_in: float


class _Band:
    """The band at its full height, as wide as the picture and solid everywhere.

    Places and sizes are in pixels of TV, from its middle.
    """

    def __init__(self, scale: float, columns: int) -> None:
        self.scale = scale
        self.half = HIGH / 2 * scale
        # Its middle is between two rows of pixels.
        self.middle = ceil(self.half)
        self.size = 2 * self.middle, columns
        self.picture = np.full((*self.size, 4), 255, np.uint8)

    def find_rows(self, share: float) -> np.ndarray:
        """Return how much of each row is in this share of the band's height."""
        rows = np.arange(self.size[0]) - self.middle
        half = self.half * share
        return (np.minimum(rows + 1, half) - np.maximum(rows, -half)).clip(0, 1)

    def fill(
        self, color: Color, share: float, opacity: float = 1, *, shaded: bool = False
    ) -> None:
        """Lay a color over this share of the band's height."""
        if share <= 0 or opacity <= 0:
            return
        inside = self.find_rows(share) * opacity
        rows = np.flatnonzero(inside)
        colors = np.tile(np.array([*color, 255], np.float32), (len(inside), 1))
        if shaded:
            places = (np.arange(len(inside)) + 0.5 - self.middle) / self.half / share
            colors[:, :3] += along(SHADES, places / 2 + 0.5)[:, None]
        place = slice(rows[0], rows[-1] + 1)
        part, colors = self.picture[place], colors.clip(0, 255)[place, None]
        solid = inside[place]
        if solid.min() >= 1:
            part[:] = colors.round()
            return
        layer = np.broadcast_to(colors.round().astype(np.uint8), part.shape)
        _blend(part, layer, np.repeat(solid[:, None], self.size[1], axis=1))

    def put(
        self,
        shape: _Shape,
        wide: float,
        color: Color = WHITE,
        opacity: float = 1,
        *,
        right: float = 0,
        share: float = 1,
    ) -> None:
        """Lay a word or a logo on it, this wide, and cut off by the band.

        The band can be open only by a share of its height.
        """
        size, level = wide / shape.wide, 0
        if size <= 0 or opacity <= 0:
            return
        while size <= 0.5 and level < len(shape.solid) - 1:
            size, level = size * 2, level + 1
        solid = shape.solid[level]
        rows, columns = self.size
        high, wide = solid.shape[0] * size, solid.shape[1] * size
        x = columns / 2 + right * self.scale - wide / 2
        y = self.middle - high / 2
        most = self.half * share
        y0 = max(floor(max(y, self.middle - most)), 0)
        y1 = min(ceil(min(y + high, self.middle + most)), rows)
        x0, x1 = max(floor(x), 0), min(ceil(x + wide), columns)
        if y0 >= y1 or x0 >= x1:
            return
        # Places are those of the middles of the pixels.
        off = (size - 1) / 2
        way = np.array([[size, 0, x - x0 + off], [0, size, y - y0 + off]], np.float32)
        box = x1 - x0, y1 - y0
        solid = cv2.warpAffine(solid, way, box).astype(np.float32)
        part = self.picture[y0:y1, x0:x1]
        if shape.colors is None:
            layer = np.full_like(part, (*color, 255))
        else:
            edge = cv2.BORDER_REPLICATE
            layer = cv2.warpAffine(shape.colors[level], way, box, borderMode=edge)
        _blend(part, layer, solid * np.float32(opacity / 255))


def _blend(part: np.ndarray, layer: np.ndarray, share: np.ndarray) -> None:
    """Go over to other colors in a part of the band, as far as the share tells."""
    share = share.astype(np.float32)
    part[:] = cv2.blendLinear(part, layer, 1 - share, share)


def paint(scene: Scene) -> np.ndarray:
    """Return the picture at this moment."""
    parts = _find_parts(scene)
    now = scene.seconds * 30
    picture = _lay_bar(scene, now)
    if not 0 < now < LASTS:
        return picture
    band = _Band(scene.scale * UNIT, scene.room.columns)
    if parts.logo is None and now >= LOGO_COMES[0][0]:
        # The word goes on as it is while the nickname comes on the same ground.
        later = max(min(now + LOGO_TAKES, SHRINKS_AT), now)
    else:
        later = now
    if at(NAME_GROUND_COMES, later) < 1:
        _show_word(band, parts, now)
        _show_logo(band, parts, now)
    _show_name(band, parts, later)
    share = at(OPENS, now) * at(CLOSES, now)
    _lay_band(picture, band, scene, share, at(THINS, now))
    return picture


def _lay_bar(scene: Scene, now: float) -> np.ndarray:
    """Return the picture with only the old or the new bar, which the band hides."""
    room = scene.room
    picture = np.zeros((room.rows, room.columns, 4), np.uint8)
    bar, opacity = scene.old, at(BAR_GOES, now)
    if now > LASTS / 2:
        bar, opacity = scene.new, at(BAR_IS_BACK, now)
    if opacity <= 0:
        return picture
    top = room.top + bar_rows(scene.bar, scene.width) - len(bar)
    bar = bar[max(-top, 0) :]
    top = max(top, 0)
    place = picture[top : top + len(bar), room.left : room.left + bar.shape[1]]
    place[:] = bar
    if opacity < 1:
        place[..., 3] = (place[..., 3] * opacity).round()
    return picture


def _lay_band(
    picture: np.ndarray, band: _Band, scene: Scene, share: float, opacity: float
) -> None:
    """Lay the band over the bar, as far as it is open."""
    top = scene.room.top + round(MIDDLE * scene.scale) - band.middle
    inside = band.find_rows(share) * opacity
    for row in np.flatnonzero(inside):
        if not 0 <= top + row < len(picture):
            continue
        below, above = picture[top + row], band.picture[row]
        if inside[row] >= 1:
            below[:] = above
            continue
        under = below[:, 3:] / 255 * (1 - inside[row])
        solid = inside[row] + under
        below[:, :3] = (above[:, :3] * inside[row] + below[:, :3] * under) / solid
        below[:, 3:] = solid * 255


def _show_word(band: _Band, parts: _Parts, now: float) -> None:
    """Write TOUCHDOWN on the team's color, and then on the other one."""
    if at(LOGO_COMES, now) >= 1 and parts.logo is not None:
        return
    opens, comes = at(SECOND_OPENS, now), at(SECOND_COMES, now)
    if opens < 1:
        share, wide = at(OPENS, now), at(FIRST_GROWS, now)
        band.fill(parts.color, share, shaded=True)
        solid = WORD_COPY_SOLID
        band.put(parts.word, wide * WORD_COPY, parts.copy, solid, share=share)
        band.put(parts.word, wide, parts.other, share=share)
    if opens > 0:
        band.fill(parts.other, opens, comes)
        wide = at(SECOND_GROWS, now)
        band.put(parts.word, wide, parts.color, comes, share=opens)


def _show_logo(band: _Band, parts: _Parts, now: float) -> None:
    """Show the logo in the middle, much higher than the band."""
    comes = at(LOGO_COMES, now)
    if parts.logo is None or comes <= 0:
        return
    band.fill(parts.color, 1, comes, shaded=True)
    band.put(parts.logo, LOGO_WIDE * at(LOGO_GROWS, now), opacity=comes)


def _show_name(band: _Band, parts: _Parts, now: float) -> None:
    """Show the nickname beside the logo in both colors, and close the band."""
    comes, back = at(NAME_COMES, now), at(FIRST_IS_BACK, now)
    share = at(CLOSES, now)
    wide = parts.name.wide * at(NAME_GROWS, now) * at(NAME_SHRINKS, now)
    if back < 1:
        band.fill(parts.other, 1, at(NAME_GROUND_COMES, now))
        solid = comes * at(OTHER_NAME_GOES, now)
        band.put(parts.name, wide, parts.color, solid)
    if back > 0:
        band.fill(parts.color, share, back, shaded=True)
        solid = back * NAME_COPY_SOLID
        copy = wide * at(NAME_COPY, now)
        band.put(parts.name, copy, parts.copy, solid, share=share)
        band.put(parts.name, wide, parts.ink, at(INK_COMES, now), share=share)
    if parts.logo is not None:
        right = parts.logo_in - band.size[1] / 2 / band.scale
        opacity = comes * at(LOGO_GOES, now)
        wide = LOGO_WIDE * at(LOGO_SHRINKS, now)
        band.put(parts.logo, wide, opacity=opacity, right=right, share=share)


def _find_parts(scene: Scene) -> _Parts:
    """Return what is drawn for this touchdown."""
    display = scene.display
    city = display.away_name if scene.touchdown.by_away else display.home_name
    name = (scene.team.name or city).upper()
    color, other = scene.paint.color, _find_other(scene)
    return _draw_parts(scene.scale * UNIT, name, scene.emblem, color, other)


def _find_other(scene: Scene) -> Color:
    """Return the team's second color, or white or black if it cannot be read."""
    color, pair = scene.paint.color, scene.pair
    # Some networks have a team in its second color, which then goes with the first.
    for other in (pair.alternate, pair.primary):
        darker = to_lab(other)[0] < to_lab(color)[0]
        if _find_contrast(color, other) >= (CLEAR if darker else READABLE):
            return other
    return _find_plain(color)


def _find_contrast(one: Color, other: Color) -> float:
    """Return how much lighter one of two colors is than the other, of 100."""
    return abs(float(to_lab(one)[0] - to_lab(other)[0]))


def _find_plain(color: Color) -> Color:
    """Return white or black, whichever is easier to read on a color."""
    return BLACK if to_lab(color)[0] >= LIGHT else WHITE


@lru_cache(maxsize=4)
def _draw_parts(
    scale: float, nickname: str, emblem: str | None, color: Color, other: Color
) -> _Parts:
    """Return all that is slow to draw, which is done in the first picture."""
    clear = _find_contrast(color, other) >= CLEAR
    return _Parts(
        color,
        other,
        ink=other if clear else _find_plain(color),
        copy=WHITE if to_lab(color)[0] < DARK else BLACK,
        word=_draw_text(scale, "TOUCHDOWN", WORD),
        name=_draw_text(scale, nickname, NAME, NAME_ROOM),
        logo=_draw_logo(scale, emblem) if emblem else None,
        logo_in=HELMET_IN if (emblem or "").startswith("helmets/") else LOGO_IN,
    )


def _draw_text(
    scale: float, text: str, letters: Letters, room: float | None = None
) -> _Shape:
    """Return a text."""
    patch = write_once(scale, text, letters, (0, letters.height / 2), WHITE, room=room)
    solid = patch.pixels[..., 3].round().astype(np.uint8)
    columns = np.flatnonzero(solid.max(axis=0) > 127)
    wide = columns[-1] + 1 - columns[0] if len(columns) else 1
    return _Shape(_halve(solid), None, wide / scale)


def _draw_logo(scale: float, name: str) -> _Shape:
    """Return a logo as large as it ever gets. Ours are small, so it is soft there.

    A high one is smaller, but counts as just as wide, so that all grow alike.
    """
    logo = np.asarray(_soften(name)).astype(np.float32)
    high, wide = logo.shape[:2]
    size = min(LOGO_WIDE / wide, LOGO_HIGH / high) * LOGO_GROWS[-1][1] * scale
    solid = logo[..., 3:] / 255
    # What is see-through gets the colors beside it, or the edges would be dark.
    around = cv2.GaussianBlur(logo[..., :3] * solid, (0, 0), 2)
    near = cv2.GaussianBlur(solid, (0, 0), 2)[..., None]
    colors = logo[..., :3] * solid + around / np.maximum(near, 1e-3) * (1 - solid)
    logo = np.concatenate([colors, logo[..., 3:]], axis=2)
    pixels = max(round(wide * size), 1), max(round(high * size), 1)
    logo = cv2.resize(logo, pixels, interpolation=cv2.INTER_CUBIC)
    logo = logo.clip(0, 255).round().astype(np.uint8)
    solid = cv2.copyMakeBorder(logo[..., 3], 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0)
    logo = cv2.copyMakeBorder(logo, 1, 1, 1, 1, cv2.BORDER_REPLICATE)
    logo[..., 3] = 255
    return _Shape(_halve(solid), _halve(logo), LOGO_WIDE * LOGO_GROWS[-1][1])


def _halve(picture: np.ndarray) -> tuple[np.ndarray, ...]:
    """Return a picture and smaller ones, each half as large as the one before."""
    sizes = [picture]
    for _ in range(4):
        rows, columns = sizes[-1].shape[:2]
        size = max(columns // 2, 1), max(rows // 2, 1)
        sizes.append(cv2.resize(sizes[-1], size, interpolation=cv2.INTER_AREA))
    return tuple(sizes)


LASTS = 148
GRAPHIC = Graphic(paint, lasts=LASTS / 30, rise=HIGH * UNIT - FOOT + 1, sink=4)
