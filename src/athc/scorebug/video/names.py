"""Read the team names from the scoreboard with Windows' built-in text reader."""

import asyncio
import ctypes
from collections.abc import Callable
from difflib import get_close_matches
from functools import cache

import cv2
import numpy as np

from athc.scorebug.picture import Image
from athc.scorebug.teams import CITIES, CITY_LIKENESS

READS_TO_BE_SURE = 3
ENLARGE = 3
MARGIN = 30
# The average change per pixel, of 255, that still counts as the same picture. Another
# name changes it by far more; smearing by less.
SAME_PICTURE = 6

combase = ctypes.WinDLL("combase")


@cache
def keep_reader_loaded() -> None:
    """Tell Windows, once, to keep its text reader loaded while the program runs.

    Windows unloads the reader when nothing is signed up as using its components any
    more, and the package that reads for us then crashes on its next read. The package
    signs up itself only if nothing else has, and a window or a screen capture often
    has, for a while.
    """
    combase.CoIncrementMTAUsage(ctypes.byref(ctypes.c_void_p()))


def read_text(image: Image) -> str:
    """Read a line of text; empty if there is none or Windows has no reader."""
    from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter

    keep_reader_loaded()
    engine = OcrEngine.try_create_from_user_profile_languages()
    if engine is None:
        return ""
    big = cv2.resize(image, None, fx=ENLARGE, fy=ENLARGE, interpolation=cv2.INTER_CUBIC)
    big = np.pad(big, MARGIN, constant_values=int(np.median(big)))
    pixels = cv2.cvtColor(big, cv2.COLOR_GRAY2BGRA)
    writer = DataWriter()
    writer.write_bytes(pixels.tobytes())
    bitmap = SoftwareBitmap.create_copy_from_buffer(
        writer.detach_buffer(),
        BitmapPixelFormat.BGRA8,
        pixels.shape[1],
        pixels.shape[0],
    )

    async def recognize() -> str:
        return (await engine.recognize_async(bitmap)).text

    return asyncio.run(recognize()).strip()


class TextReader:
    """Reads text, but not again while the picture stays the same.

    Reading takes longer than everything else together, and the names never change.
    """

    def __init__(self, reader: Callable[[Image], str] = read_text) -> None:
        self._reader = reader
        self._image: Image | None = None
        self._text = ""

    def __call__(self, image: Image) -> str:
        """Return the text in the image."""
        last = self._image
        if (
            last is None
            or last.shape != image.shape
            or cv2.norm(last, image, cv2.NORM_L1) / image.size > SAME_PICTURE
        ):
            self._image, self._text = image.copy(), self._reader(image)
        return self._text


class NameTracker:
    """Settles on one team's name, and changes it only for good reason."""

    def __init__(self, reader: Callable[[Image], str] | None = None) -> None:
        self.name: str | None = None
        self._reader = reader or TextReader()
        self._last = ""
        self._repeats = 0

    def update(self, image: Image) -> bool:
        """Read the name; return True if the settled name changed.

        A listed city settles at once. Any other first name, or another city later
        on, must read the same several times in a row.
        """
        text = self._reader(image)
        city = get_close_matches(text, CITIES, n=1, cutoff=CITY_LIKENESS)
        read = city[0] if city else text
        self._repeats = self._repeats + 1 if read == self._last else 1
        self._last = read
        if not read or read == self.name or (self.name and not city):
            return False
        if self._repeats < READS_TO_BE_SURE and (self.name or not city):
            return False
        self.name = read
        return True

    def settle(self, name: str) -> bool:
        """Take a name that another screen has read; return True if it is a new one.

        It replaces whatever was settled, and reads of another name count anew.
        """
        if not name or name == self.name:
            return False
        self.name = name
        self._last, self._repeats = "", 0
        return True
