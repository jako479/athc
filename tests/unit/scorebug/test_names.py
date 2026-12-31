"""Settling on the team names."""

import sys
from types import SimpleNamespace

import numpy as np
import pytest

from athc.scorebug.picture import Picture
from athc.scorebug.video import names
from athc.scorebug.video.names import (
    READS_TO_BE_SURE,
    SAME_PICTURE,
    NameTracker,
    TextReader,
    keep_reader_loaded,
    read_text,
)
from athc.scorebug.video.scoreboard import cut_names, cut_strip

NO_IMAGE = np.zeros((1, 1), np.uint8)


def tracker_reading(*texts: str) -> NameTracker:
    reads = iter(texts)
    return NameTracker(lambda _: next(reads))


def test_windows_reads_real_names(frame):
    strip = cut_strip(frame("final_18_21"), Picture(0, 0, 1))
    teams = ["New York", "Jacksonville"]
    assert [read_text(image) for image in cut_names(strip)] == teams


def test_blank_image_reads_as_nothing():
    assert read_text(np.zeros((16, 106), np.uint8)) == ""


def test_slightly_misread_city_is_corrected():
    tracker = tracker_reading("Minnesola")
    assert tracker.update(NO_IMAGE)
    assert tracker.name == "Minnesota"


def test_unlisted_name_needs_the_same_read_several_times():
    tracker = tracker_reading("Toledo", "", *["Toledo"] * READS_TO_BE_SURE)
    for _ in range(1 + READS_TO_BE_SURE):
        assert not tracker.update(NO_IMAGE)
        assert tracker.name is None
    assert tracker.update(NO_IMAGE)
    assert tracker.name == "Toledo"


def test_nothing_read_never_becomes_a_name():
    tracker = tracker_reading(*[""] * 10)
    assert not any(tracker.update(NO_IMAGE) for _ in range(10))


def test_settled_name_survives_misreads():
    tracker = tracker_reading("Denver", *["Dcmvor"] * 5, "Miami", "Miami", "Denver")
    assert tracker.update(NO_IMAGE)
    assert not any(tracker.update(NO_IMAGE) for _ in range(8))
    assert tracker.name == "Denver"


def test_another_city_takes_over_once_sure():
    tracker = tracker_reading("New York", *["Denver"] * READS_TO_BE_SURE)
    tracker.update(NO_IMAGE)
    for _ in range(READS_TO_BE_SURE - 1):
        assert not tracker.update(NO_IMAGE)
    assert tracker.update(NO_IMAGE)
    assert tracker.name == "Denver"


def test_reads_a_picture_once_and_a_new_one_again(frame):
    strip = cut_strip(frame("final_28_14"), Picture(0, 0, 1))
    away, home = cut_names(strip)
    reads = []

    def read(image):
        reads.append(image)
        return read_text(image)

    reader = TextReader(read)
    smeared = np.clip(away.astype(int) + SAME_PICTURE - 1, 0, 255).astype(np.uint8)
    assert [reader(away), reader(away), reader(smeared)] == ["Denver"] * 3
    assert len(reads) == 1
    assert reader(home) == "Minnesota"
    assert len(reads) == 2


@pytest.mark.parametrize(
    ("change", "reads"), [(SAME_PICTURE, 1), (SAME_PICTURE + 1, 2)]
)
def test_how_much_a_picture_may_change(change, reads):
    seen = []
    reader = TextReader(lambda image: str(seen.append(image)))
    plain = np.full((16, 106), 100, np.uint8)
    reader(plain)
    reader(plain + change)
    assert len(seen) == reads


def test_reads_nothing_if_windows_has_no_reader(monkeypatch):
    engine = SimpleNamespace(try_create_from_user_profile_languages=lambda: None)
    reader = SimpleNamespace(OcrEngine=engine)
    monkeypatch.setitem(sys.modules, "winrt.windows.media.ocr", reader)
    assert read_text(np.zeros((16, 106), np.uint8)) == ""


def test_tells_windows_once_to_keep_its_reader_loaded(monkeypatch):
    asked = []
    windows = SimpleNamespace(CoIncrementMTAUsage=asked.append)
    monkeypatch.setattr(names, "combase", windows)
    keep_reader_loaded.cache_clear()
    try:
        for _ in range(2):
            read_text(np.zeros((16, 106), np.uint8))
    finally:
        # The next read outside this test tells the real Windows again.
        keep_reader_loaded.cache_clear()
    assert len(asked) == 1


def test_a_name_from_another_screen_settles_at_once():
    tracker = NameTracker(lambda _: "")
    assert tracker.settle("Washington")
    assert tracker.name == "Washington"
    assert not tracker.settle("Washington")
    # Nothing read changes nothing.
    assert not tracker.settle("")
    assert tracker.name == "Washington"
    assert tracker.settle("Denver")
    assert tracker.name == "Denver"


def test_a_settled_name_starts_the_count_of_other_reads_anew():
    tracker = tracker_reading(*["Miami"] * READS_TO_BE_SURE)
    tracker.settle("Denver")
    for _ in range(READS_TO_BE_SURE - 1):
        assert not tracker.update(NO_IMAGE)
    assert tracker.settle("Washington")
    # One more read of Miami would have been enough before.
    assert not tracker.update(NO_IMAGE)
    assert tracker.name == "Washington"
