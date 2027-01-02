"""What the networks' flags share: when each part of one came, and how it is drawn.

Places are in pixels of the bar's plate, as everywhere; above the bar they are negative.
"""

from collections.abc import Callable
from dataclasses import dataclass
from functools import cache, cached_property, lru_cache
from importlib.resources import files
from io import BytesIO
from math import ceil, floor
from typing import Protocol

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from athc.scorebug.bars import FONTS, Bar, Layers, SideLook, bar_rows, find_scale
from athc.scorebug.display import Display, Penalty
from athc.scorebug.teams import Color

# Every shape and letter is drawn this many times as large at first, for smooth edges.
FINER = 4
# What of Roboto Flex is the same in all of its letters here.
FLEX_REST = (96, 79, 712, 514, 750, -203, 738)
BLACK: Color = (0, 0, 0)

type Point = tuple[float, float]


@dataclass(frozen=True)
class Times:
    """For how many seconds each part of a flag has been there; None if it is not."""

    flag: float
    name: float | None = None
    team: float | None = None
    player: float | None = None
    # Since all of it began to go away.
    leaves: float | None = None


@dataclass(frozen=True)
class Stage:
    """All that a network's flag is painted with."""

    bar: Bar
    width: int
    art: str
    # The score under the flag, and what is known of the penalty.
    display: Display
    penalty: Penalty
    # The bar under the flag, in layers: with the next down while the flag goes away.
    layers: Layers
    # That bar with the teams in the colors that a flag gives them, if the network does.
    tinted: np.ndarray | None
    times: Times

    @property
    def scale(self) -> float:
        """How many pixels one of the plate has."""
        return find_scale(self.bar, self.width)


@dataclass(frozen=True)
class Flag:
    """How a network shows a flag and a penalty. Lengths are in seconds."""

    # Paints them on the bar as it is now, which has empty rows above it.
    paint: Callable[[np.ndarray, Stage], np.ndarray]
    # How far anything of it rises above the bar.
    rise: float
    # How long each part takes to come, and all of it to go away.
    flag: float
    name: float
    team: float
    player: float
    leaves: float
    # How long after the name the team and the player come, if they are known by then.
    team_after: float = 0
    player_after: float = 0
    # The looks of the guilty team and of the other one, if they change.
    guilty: SideLook | None = None
    other: SideLook | None = None
    # Whether the team has to be known for the name to be there.
    needs_team: bool = False
    # Tells whether the flag moves by itself right now. It does so again and again until
    # the penalty has a name.
    repeats: Callable[[Times], bool] | None = None
    # How long the box for the next down, where it moves with the ball, stays closed
    # once the flag goes, as they would lie on each other.
    down_after: float = 0


@dataclass(frozen=True)
class Letters:
    """What a text is written in."""

    # Of a capital.
    height: float
    # Settings of Roboto Flex. The last one is how open its letters are.
    weight: float = 700
    width: float = 100
    slant: float = 0
    size: float = 40
    open: float = 468
    # How much further apart the letters are than the font has them, of their height.
    gap: float = 0
    # A font of Windows instead.
    font: str | None = None


@dataclass(frozen=True)
class Patch:
    """A small picture and the pixel of the bar where it starts."""

    pixels: np.ndarray
    left: int
    top: int

    @cached_property
    def strong(self) -> np.ndarray:
        """The same with each color only as strong as it is solid."""
        strong = self.pixels.astype(np.float32)
        strong[..., :3] *= strong[..., 3:] / 255
        return strong


@cache
def _read_flex() -> bytes:
    """Return the file of Roboto Flex, which all of its fonts then share."""
    file = files("athc.scorebug").joinpath("fonts", "RobotoFlex.ttf")
    return file.read_bytes()


@lru_cache(maxsize=64)
def _load(letters: Letters, height: float) -> ImageFont.FreeTypeFont:
    """Return a font whose capitals are this many pixels high."""
    if letters.font is None:
        font = ImageFont.truetype(BytesIO(_read_flex()), 100)
        rest = FLEX_REST
        axes = [letters.size, letters.weight, 0, letters.width, letters.slant]
        axes += [*rest[:2], letters.open, *rest[2:]]
        font.set_variation_by_axes(axes)
    else:
        axes = None
        font = ImageFont.truetype(FONTS / letters.font, 100)
    _, top, _, foot = font.getbbox("H", anchor="ls")
    sized = font.font_variant(size=max(height * 100 / (foot - top), 4))
    if axes is not None:
        sized.set_variation_by_axes(axes)
    return sized


def _places(font: ImageFont.FreeTypeFont, text: str, gap: float) -> list[float]:
    """Return where each letter starts, and where the text ends."""
    places = [font.getlength(text[:end]) + end * gap for end in range(len(text))]
    return [*places, font.getlength(text) + max(len(text) - 1, 0) * gap]


def text_width(text: str, letters: Letters) -> float:
    """Return how wide a text is, in pixels of the plate."""
    font = _load(letters, letters.height * FINER)
    return _places(font, text, letters.gap * letters.height * FINER)[-1] / FINER


@lru_cache(maxsize=128)
def write(
    scale: float,
    text: str,
    letters: Letters,
    place: Point,
    color: Color,
    before: float = 0.5,
    room: float | None = None,
) -> Patch:
    """Return a text as `write_once` does, and keep it for the next time."""
    return write_once(scale, text, letters, place, color, before, room)


def write_once(
    scale: float,
    text: str,
    letters: Letters,
    place: Point,
    color: Color,
    before: float = 0.5,
    room: float | None = None,
) -> Patch:
    """Return a text whose foot is at this place.

    So much of it is left of the place: all of it if it ends there. One that is wider
    than its room is written smaller, around the same middle height.
    """
    height, (x, foot) = letters.height, place
    if room is not None:
        wide = text_width(text, letters)
        if wide > room:
            foot -= height * (1 - room / wide) / 2
            height *= room / wide
    large = scale * FINER
    font = _load(letters, round(max(height * large, 1), 1))
    places = _places(font, text, letters.gap * height * large)
    start = x * large - places[-1] * before
    around = height * large * 0.5
    left = floor((start - around) / FINER)
    top = floor((foot * large - height * large - around) / FINER)
    right = ceil((start + places[-1] + around) / FINER)
    bottom = ceil((foot * large + around) / FINER)
    shape = Image.new("L", ((right - left) * FINER, (bottom - top) * FINER))
    draw = ImageDraw.Draw(shape)
    for letter, at in zip(text, places, strict=False):
        spot = start + at - left * FINER, foot * large - top * FINER
        draw.text(spot, letter, font=font, fill=255, anchor="ls")
    return Patch(_colored(shape.reduce(FINER), color), left, top)


def _colored(shape: Image.Image, color: Color) -> np.ndarray:
    """Return a shape in a color."""
    solid = np.asarray(shape, np.float32)[..., None]
    return np.concatenate([np.full((*solid.shape[:2], 3), color, np.float32), solid], 2)


@lru_cache(maxsize=128)
def fill(
    scale: float,
    corners: tuple[Point, ...],
    color: Color,
    foot_color: Color | None = None,
    radius: float = 0,
    opacity: float = 1,
) -> Patch:
    """Return a shape with these corners in a color, or from one to another downward.

    A radius makes the corners of an upright rectangle round, which is given by its
    upper left and its lower right one.
    """
    large = scale * FINER
    across, down = zip(*corners, strict=True)
    left, top = floor(min(across) * scale), floor(min(down) * scale)
    right, bottom = ceil(max(across) * scale), ceil(max(down) * scale)
    size = max(right - left, 1), max(bottom - top, 1)
    shape = Image.new("L", (size[0] * FINER, size[1] * FINER))
    draw = ImageDraw.Draw(shape)
    places = [(x * large - left * FINER, y * large - top * FINER) for x, y in corners]
    if len(places) == 2:
        # The last pixel is drawn as well.
        (x0, y0), (x1, y1) = places
        box = x0, y0, max(x1 - 1, x0), max(y1 - 1, y0)
        most = max(min(x1 - x0, y1 - y0) / 2 - 1, 0)
        draw.rounded_rectangle(box, min(radius * large, most), fill=255)
    else:
        draw.polygon(places, fill=255)
    pixels = _colored(shape.reduce(FINER), color)
    if foot_color is not None:
        share = np.linspace(0, 1, size[1], dtype=np.float32)[:, None, None]
        ends = np.array(color, np.float32), np.array(foot_color, np.float32)
        pixels[..., :3] = ends[0] * (1 - share) + ends[1] * share
    pixels[..., 3] *= opacity
    return Patch(pixels, left, top)


class Frame(Protocol):
    """What a board has to know of the bar on it."""

    @property
    def bar(self) -> Bar: ...

    @property
    def width(self) -> int: ...

    @property
    def scale(self) -> float: ...


class Board:
    """The bar with the rows above it, on which a flag is painted."""

    # How many columns of pixels are left of the bar.
    before = 0

    def __init__(self, picture: np.ndarray, stage: Frame) -> None:
        self.picture = picture.astype(np.float32)
        self.scale = stage.scale
        # The rows above the bar itself, whatever else is there.
        self.above = len(picture) - bar_rows(stage.bar, stage.width)
        self.size = self.picture.shape[:2]

    def part(
        self, left: float, top: float, right: float, foot: float
    ) -> tuple[slice, slice]:
        """Return the rows and columns between these places on the plate."""
        rows, columns = self.size
        x0, x1 = (
            min(max(round(each * self.scale) + self.before, 0), columns)
            for each in (left, right)
        )
        y0, y1 = (
            min(max(round(each * self.scale) + self.above, 0), rows)
            for each in (top, foot)
        )
        return slice(y0, y1), slice(x0, x1)

    def lay(
        self,
        patch: Patch,
        *,
        right: float = 0,
        down: float = 0,
        size: float = 1,
        opacity: float = 1,
        inside: tuple[float, float, float, float] | None = None,
        mask: np.ndarray | None = None,
    ) -> None:
        """Lay a patch on the bar.

        It can be moved, and get another size around its own middle. It only shows
        inside a rectangle of the plate, and as much as a mask as large as the whole
        picture has it.
        """
        if opacity <= 0 or size <= 0:
            return
        high, wide = patch.pixels.shape[:2]
        x = patch.left + self.before + right * self.scale + wide * (1 - size) / 2
        y = patch.top + self.above + down * self.scale + high * (1 - size) / 2
        rows, columns = self.size
        box = slice(0, rows), slice(0, columns)
        if inside is not None:
            box = self.part(*inside)
        y0, y1 = max(floor(y), box[0].start), min(ceil(y + high * size), box[0].stop)
        x0, x1 = (
            max(floor(x), box[1].start),
            min(ceil(x + wide * size), box[1].stop),
        )
        if y0 >= y1 or x0 >= x1:
            return
        if size == 1 and x == int(x) and y == int(y):
            # Nothing is between two pixels.
            top, left = y0 - int(y), x0 - int(x)
            layer = patch.strong[top : top + y1 - y0, left : left + x1 - x0]
        else:
            way = np.array([[size, 0, x - x0], [0, size, y - y0]], np.float32)
            layer = cv2.warpAffine(
                patch.strong, way, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR
            )
        if opacity != 1:
            layer = layer * np.float32(opacity)
        if mask is not None:
            layer = layer * mask[y0:y1, x0:x1, None].astype(np.float32)
        self._over((slice(y0, y1), slice(x0, x1)), layer)

    def show(self, other: np.ndarray, share: np.ndarray | float) -> None:
        """Go over to another picture of the same bar, as far as the share tells."""
        other = self.fit(other)
        if isinstance(share, np.ndarray):
            share = share[..., None]
        solid = self.picture[..., 3:] * (1 - share) + other[..., 3:] * share
        colors = self.picture[..., :3] * self.picture[..., 3:] * (1 - share)
        colors = colors + other[..., :3] * other[..., 3:] * share
        self.picture[..., :3] = colors / np.maximum(solid, 1e-3)
        self.picture[..., 3:] = solid

    def fit(self, other: np.ndarray) -> np.ndarray:
        """Return a picture of the bar with as many rows above it as this one has."""
        missing = self.size[0] - len(other)
        if missing < 0:
            other = other[-missing:]
        elif missing:
            other = np.pad(other, ((missing, 0), (0, 0), (0, 0)))
        return other.astype(np.float32)

    def _over(self, place: tuple[slice, slice], layer: np.ndarray) -> None:
        """Lay colors, already as strong as they are solid, on a part of the picture."""
        below = self.picture[place]
        left = 1 - layer[..., 3:] * np.float32(1 / 255)
        if below[..., 3].min(initial=255) >= 255:
            # Most of a bar is solid, and then it stays so.
            below *= left
            below += layer
            return
        under = below[..., 3:] * np.float32(1 / 255) * left
        mixed = below[..., :3] * under + layer[..., :3]
        solid = layer[..., 3:] + under * 255
        below[..., :3] = mixed * 255 / np.maximum(solid, 0.255)
        below[..., 3:] = solid

    def done(self) -> np.ndarray:
        """Return the picture."""
        # This rounds and cuts off as well, and is much faster than numpy.
        return cv2.convertScaleAbs(self.picture.clip(0))
