"""Real frames, and a stand-in for the browser window that plays them."""

import time
from collections.abc import Callable, Iterator
from functools import cache, partial
from pathlib import Path
from tkinter import TclError

import cv2
import numpy as np
import pytest

from athc.scorebug import messages
from athc.scorebug.bar_overlay import BarOverlay
from athc.scorebug.bars import BARS, PRIME_PNFL, WORLD_PNFL
from athc.scorebug.notice import Notice
from athc.scorebug.overlay import Overlay
from athc.scorebug.picture import Image, Picture
from athc.scorebug.sheet import NOTICE, SCORE, Sheet
from athc.scorebug.video import scoreboard
from athc.scorebug.video.digits import draw_number, shrink
from athc.scorebug.video.reader import GameReader
from athc.scorebug.video.situation import BOARD_PLAY_CLOCK_PLACE, FIELD_CLOCK_AREA
from athc.scorebug.windows import Rect
from tests.conftest import hear_log

# The styles without the league's versions of two of them, which are the same bars with
# other words and another logo.
NETWORKS = [style for style in BARS if style not in (PRIME_PNFL, WORLD_PNFL)]

FRAMES = Path(__file__).parent / "data" / "frames"
CLIPS = Path(__file__).parent / "data" / "clips"
# Each clip's first frame, as its number in the recording, and the time a frame takes.
CLIP_STARTS = {
    "two_plays": 1080,
    "try": 8640,
    "two_minute_warning": 56880,
    "time_out": 32582,
    "no_scoreboard": 36002,
}
CLIP_FRAME = 1 / 30
# Where the game is in the clips of 48W1, and in those of 48W7, which are less wide.
WHOLE = Picture(0, 0, 1)
CLIP_PLACES: dict[str, Picture] = {
    "time_out": Picture(0.025, 3.205, 0.99036),
    "no_scoreboard": Picture(0.025, 3.205, 0.99036),
}


class Said:
    """In place of athc's console and its run log: every line that the scorebug says,
    as the run log has it, the level and then the text."""

    def __init__(self) -> None:
        self.lines: list[str] = []
        # Those of them that the console shows too.
        self.shown: list[str] = []
        # The warnings that came while their error was handled, for its traceback.
        self.traced: list[str] = []
        # What only the console shows.
        self.not_logged: list[str] = []

    @property
    def callbacks(self) -> dict[str, Callable[[str], None]]:
        """What `messages.connect` and `app.run` take, to say everything to here."""
        return {
            "progress": partial(self._hear, "INFO"),
            "warn": partial(self._hear, "WARNING"),
            "warn_traced": self._hear_traced,
            "fail": partial(self._hear, "ERROR"),
            "show": self.not_logged.append,
        }

    def hear_logged(self, level: str, text: str) -> None:
        """Take a line that is for the run log only."""
        self.lines += [f"{level} {line}" for line in text.splitlines()]

    def _hear(self, level: str, text: str) -> None:
        self.hear_logged(level, text)
        self.shown += [f"{level} {line}" for line in text.splitlines()]

    def _hear_traced(self, text: str) -> None:
        self.traced.append(text)
        self._hear("WARNING", text)

    def of(self, level: str) -> list[str]:
        """Return the lines of one level, without it."""
        start = f"{level} "
        return [
            line.removeprefix(start) for line in self.lines if line.startswith(start)
        ]


@pytest.fixture
def said() -> Iterator[Said]:
    """What the scorebug says from here on."""
    said = Said()
    messages.connect(**said.callbacks)
    with hear_log(said.hear_logged):
        yield said
    messages.disconnect()


@pytest.fixture
def frame() -> Callable[[str], Image]:
    """Load a real 616 x 480 frame by name."""

    def load(name: str) -> Image:
        image = cv2.imread(str(FRAMES / f"{name}.png"))
        assert image is not None, name
        return image

    return load


@pytest.fixture
def in_window(frame: Callable[[str], Image]) -> Callable[..., Image]:
    """Show a real frame in a 1920 x 1080 browser window, as captured (BGRA)."""

    def show(name: str, scale: float, left: float, top: float) -> Image:
        page = np.full((1080, 1920, 3), 15, np.uint8)
        # Pixel centers, not corners, keep their place when a picture is enlarged.
        half = 0.5 * scale - 0.5
        move = np.array([[scale, 0, left + half], [0, scale, top + half]], np.float32)
        cv2.warpAffine(
            frame(name),
            move,
            (1920, 1080),
            page,
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_TRANSPARENT,
        )
        return cv2.cvtColor(page, cv2.COLOR_BGR2BGRA)

    return show


@cache
def _read_clip(name: str) -> tuple[Image, ...]:
    video = cv2.VideoCapture(str(CLIPS / f"{name}.mp4"))
    frames = []
    while True:
        ok, image = video.read()
        if not ok:
            break
        frames.append(image)
    assert frames, name
    return tuple(frames)


@pytest.fixture
def clip() -> Callable[[str], dict[int, Image]]:
    """Load a real clip by name: its frames, by their number in the recording."""

    def load(name: str) -> dict[int, Image]:
        return dict(enumerate(_read_clip(name), CLIP_STARTS[name]))

    return load


def with_a_play_clock(board: Image, number: int) -> Image:
    """Return a score screen whose empty box has this number, drawn as the game does."""
    window = scoreboard._window("board play clock", *BOARD_PLAY_CLOCK_PLACE)
    drawing = draw_number(number, "to go")
    drawn = shrink(drawing[None], BOARD_PLAY_CLOCK_PLACE, window, (0.4, -0.4))[0]
    x, y, width, height = window
    board = board.astype(np.float32)
    # The digits are about this much brighter than their box.
    board[y : y + height, x : x + width] += 150 * drawn[..., None]
    return np.clip(board, 0, 255).astype(np.uint8)


def without_the_clock(image: Image) -> Image:
    """Return a picture of the field whose game clock is gone, as during a play."""
    x, y, width, height = FIELD_CLOCK_AREA
    image = image.copy()
    image[y : y + height, x : x + width] = np.median(image[y - 9 : y], axis=(0, 1))
    return image


# Where both totals are on a score screen, in game coordinates: rows, and then columns.
TOTALS = np.s_[224:241, 283:312], np.s_[257:273, 283:312]


def without_totals(image: Image, picture: Picture = WHOLE) -> Image:
    """Return a score screen whose score cannot be read. All the rest can."""
    image = image.copy()
    scale = picture.scale
    for rows, columns in TOTALS:
        top, bottom = (round(picture.top + y * scale) for y in (rows.start, rows.stop))
        left, right = (
            round(picture.left + x * scale) for x in (columns.start, columns.stop)
        )
        beside = image[top:bottom, left - 3 : left]
        image[top:bottom, left:right] = np.median(beside, axis=(0, 1))
    return image


def count_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let our clocks count by themselves, as if the field had its clocks no more."""

    def forget(game: GameReader, *_: object) -> None:
        game.clock.forget_field_clocks()

    monkeypatch.setattr(GameReader, "_see_field_clocks", forget)


def start_window[Window](make: Callable[[], Window]) -> Window:
    """Open a Tk window; Windows' Tk now and then fails to start right after another."""
    for _ in range(9):
        try:
            return make()
        except TclError:
            time.sleep(0.2)
    return make()


@pytest.fixture(scope="session")
def _only_sheet() -> Iterator[Sheet]:
    sheet = start_window(Sheet)
    yield sheet
    sheet.close()


@pytest.fixture
def sheet(_only_sheet: Sheet) -> Iterator[Sheet]:
    """The real window that everything is drawn in, empty."""
    yield _only_sheet
    for layer in (SCORE, NOTICE):
        _only_sheet.draw(layer, None)
    _only_sheet.paint()


class Drawing(Sheet):
    """In place of the one window: what one thing draws in it.

    Each time that it is another picture, place or opacity, as only that reaches the
    screen.
    """

    def __init__(self) -> None:
        # No window is opened.
        self.handle = 7000
        # What shows now, None for nothing, and every picture that came to show: each
        # with its left and its top edge on the screen and how solid it is.
        self.last: tuple[np.ndarray, int, int, float] | None = None
        self.draws: list[tuple[np.ndarray, int, int, float]] = []
        # The layers that were drawn in.
        self.layers: set[str] = set()

    def draw(
        self,
        layer: str,
        picture: np.ndarray | None,
        left: int = 0,
        top: int = 0,
        opacity: float = 1.0,
    ) -> None:
        self.layers.add(layer)
        before = self.last
        if picture is None:
            self.last = None
            return
        self.last = picture, left, top, opacity
        is_same = (
            before is not None
            and before[1:] == self.last[1:]
            and (before[0] is picture or np.array_equal(before[0], picture))
        )
        if not is_same:
            self.draws.append(self.last)

    @property
    def place(self) -> Rect:
        """Where it shows on the screen."""
        assert self.last is not None
        picture, left, top, _ = self.last
        return Rect(left, top, picture.shape[1], picture.shape[0])

    @property
    def picture(self) -> np.ndarray:
        """What it shows: red, green, blue and alpha of each pixel."""
        assert self.last is not None
        return self.last[0]


def drawing_of(drawn: Overlay | BarOverlay | Notice) -> Drawing:
    """Return the stand-in for the window that this is drawn in."""
    assert isinstance(drawn.sheet, Drawing)
    return drawn.sheet


class KnownPlaces:
    """In place of what follows the windows by Windows' events: it knows at once where
    a test has each window."""

    def __init__(self, find_rect: Callable[[int], Rect | None]) -> None:
        self._find_rect = find_rect
        # The windows that are followed, in order, what of ours is attached to each
        # and how far from its corner, and how often all were looked at again.
        self.followed: list[int] = []
        self.attached: dict[int, tuple[int, int, int]] = {}
        self.looks = 0
        self.is_running = False
        # The windows whose title is to count as new at the next question.
        self.renamed: set[int] = set()
        self.on_news: Callable[[], None] = lambda: None

    def start(self) -> None:
        self.is_running = True

    def stop(self) -> None:
        self.is_running = False

    def follow(self, handle: int) -> None:
        self.followed.append(handle)

    def forget(self, handle: int) -> None:
        self.followed.remove(handle)
        self.attached.pop(handle, None)

    def attach(self, handle: int, ours: int, left: int, top: int) -> None:
        self.attached[handle] = ours, left, top

    def find_rect(self, handle: int) -> Rect | None:
        return self._find_rect(handle)

    def look(self) -> None:
        self.looks += 1

    def take_renamed(self) -> set[int]:
        renamed, self.renamed = self.renamed, set()
        return renamed


@pytest.fixture
def overlay() -> Iterator[Overlay]:
    """The plain text style, which draws into a stand-in for the window."""
    overlay = Overlay(sheet=Drawing())
    yield overlay
    overlay.close()


@pytest.fixture
def notice() -> Iterator[Notice]:
    """A notice, which draws into a stand-in for the window."""
    notice = Notice(sheet=Drawing())
    yield notice
    notice.close()


@pytest.fixture
def in_bad_stream(frame: Callable[[str], Image]) -> Callable[[str], Image]:
    """Show a real frame as a bad stream does, enlarged to 1.3 times its size."""

    def show(name: str) -> Image:
        small = cv2.resize(
            frame(name), None, fx=0.65, fy=0.65, interpolation=cv2.INTER_AREA
        )
        _, squeezed = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 25])
        seen = cv2.imdecode(squeezed, cv2.IMREAD_COLOR)
        assert seen is not None
        return cv2.resize(seen, (801, 624), interpolation=cv2.INTER_LINEAR)

    return show
