"""Reading both teams' records from the stadium screen."""

from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np
import pytest

from athc.scorebug.display import Record
from athc.scorebug.picture import Image, Picture
from athc.scorebug.video import records
from athc.scorebug.video.records import (
    LAST_PLAYOFF_WEEK,
    LAST_WEEK,
    MOST_GAMES,
    MOST_TIES,
    OVERRULES,
    PAIR_LEAD,
    SURE,
    WEEK_LEAD,
    read_records,
)
from athc.scorebug.video.template_matching import Font, assemble
from athc.scorebug.video.toss import cut_records

WHOLE = Picture(0, 0, 1)
NEITHER = (None, None)
# Real pictures of both places; the README there tells where each is from.
PICTURES = sorted((Path(__file__).parent / "data" / "records").glob("*.png"))
PLAYOFFS = "47W17__0-0__0-0__480p"
IN_SEASON = [path for path in PICTURES if path.stem != PLAYOFFS]

# The stadium screens of the tests: the week of each game, and both records.
STADIUMS = {
    "stadium": (2, (Record(1, 0), Record(0, 1))),
    "stadium_halftime": (2, (Record(1, 0), Record(0, 1))),
    "stadium_3com": (12, (Record(9, 2), Record(6, 5))),
    "stadium_ties": (15, (Record(8, 5, 1), Record(5, 8, 1))),
}


def load(path: Path) -> tuple[Image, Image]:
    """Load a picture of both places, the visitors' above the home team's."""
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    assert image is not None, path
    return image[:24], image[24:]


def named(path: Path) -> tuple[int, tuple[Record, Record]]:
    """Return the week and both records that a picture's name has."""
    game, away, home, _ = path.stem.split("__")
    away_record, home_record = (
        Record(*map(int, text.split("-"))) for text in (away, home)
    )
    return int(game.split("W")[1]), (away_record, home_record)


@pytest.mark.parametrize("path", IN_SEASON, ids=lambda path: path.stem)
def test_reads_real_records_with_the_week(path: Path):
    week, both = named(path)
    assert read_records(*load(path), week) == both


@pytest.mark.parametrize("path", IN_SEASON, ids=lambda path: path.stem)
def test_reads_real_records_without_the_week(path: Path):
    _, both = named(path)
    read = read_records(*load(path), None)
    if path.stem.endswith("__144p"):
        # Too small to be sure of each, but never another one.
        assert read in (both, NEITHER)
    else:
        assert read == both


@pytest.mark.parametrize(
    ("week", "read"),
    [
        (None, (Record(0, 0), Record(0, 0))),
        (0, (Record(0, 0), Record(0, 0))),
        (1, (Record(0, 0), Record(0, 0))),
        (17, NEITHER),
        (19, NEITHER),
        (20, (Record(0, 0), Record(0, 0))),
    ],
)
def test_0_0_is_a_record_but_not_in_the_playoffs(week: int | None, read):
    (path,) = (each for each in PICTURES if each.stem == PLAYOFFS)
    assert read_records(*load(path), week) == read


def test_the_weeks_of_a_season():
    assert (LAST_WEEK, LAST_PLAYOFF_WEEK) == (16, 19)


def test_nothing_is_compared_in_the_playoffs(monkeypatch: pytest.MonkeyPatch):
    def fail(*_: object) -> float:
        raise AssertionError

    monkeypatch.setattr(records, "likeness", fail)
    place = np.zeros((24, 88), np.uint8)
    for week in (17, 18, 19):
        assert read_records(place, place, week) == NEITHER


@pytest.mark.parametrize("has_week", [True, False])
@pytest.mark.parametrize("scale", [0.7, 1, 1.5, 2.25])
@pytest.mark.parametrize("name", STADIUMS)
def test_reads_the_stadium_screen_at_every_size(in_window, name, scale, has_week):
    week, both = STADIUMS[name]
    places = cut_records(in_window(name, scale, 100, 0), Picture(100, 0, scale))
    assert read_records(*places, week if has_week else None) == both


@pytest.mark.parametrize("name", STADIUMS)
def test_reads_the_stadium_screen_in_a_bad_stream(in_bad_stream, name):
    week, both = STADIUMS[name]
    places = cut_records(in_bad_stream(name), Picture(0, 0, 1.3))
    assert read_records(*places, week) == both


def test_a_wrong_week_in_the_title_is_overruled(frame):
    places = cut_records(frame("stadium_3com"), WHOLE)
    assert read_records(*places, 5) == (Record(9, 2), Record(6, 5))


@pytest.fixture
def photos(frame: Callable[[str], Image]) -> tuple[Image, Image]:
    """Both places on a real stadium screen, with only the photo in them."""

    def erase(image: Image) -> Image:
        digits = cv2.dilate((image > 110).astype(np.uint8), np.ones((5, 5), np.uint8))
        return cv2.inpaint(image, digits, 3, cv2.INPAINT_TELEA)

    away, home = cut_records(frame("stadium"), WHOLE)
    return erase(away), erase(home)


def write_record(photo: Image, record: Record) -> Image:
    """Return a place with this record in its middle, as sharp as the game draws it."""
    page, word = photo.astype(np.float32), assemble(Font.CITY, str(record), 4)
    left = (page.shape[1] - word.shape[1]) // 2
    part = page[5 : 5 + word.shape[0], left : left + word.shape[1]]
    part[:] = part * (1 - word) + 235 * word
    return page.astype(np.uint8)


def test_places_without_a_record_read_as_nothing(photos: tuple[Image, Image]):
    for week in (None, 1, 2, 16):
        assert read_records(*photos, week) == NEITHER


@pytest.mark.parametrize(
    ("away", "home"),
    [
        # Every digit at each place.
        *((Record(digit, 9 - digit), Record(9 - digit, digit)) for digit in range(10)),
        *(
            (Record(10 + digit, 5 - digit), Record(5 - digit, 10 + digit))
            for digit in range(6)
        ),
        (Record(7, 2, 1), Record(2, 7, 1)),
        (Record(12, 2), Record(7, 6, 1)),
        (Record(1, 11), Record(11, 1)),
        # As many games, and as many ties, as there can be.
        (Record(15, 0), Record(0, 15)),
        (Record(7, 6, 2), Record(6, 7, 2)),
    ],
    ids=str,
)
def test_reads_every_record_that_there_can_be(photos, away: Record, home: Record):
    places = write_record(photos[0], away), write_record(photos[1], home)
    games = away.wins + away.losses + away.ties
    assert read_records(*places, games + 1) == (away, home)
    assert read_records(*places, None) == (away, home)


def test_a_season_has_up_to_15_games_before_the_last_and_two_ties():
    assert (MOST_GAMES, MOST_TIES) == (15, 2)


@pytest.mark.parametrize("record", [Record(8, 8), Record(5, 5, 3)], ids=str)
@pytest.mark.parametrize("week", [None, 14, 16])
def test_a_record_that_there_cannot_be_is_not_read_as_itself(photos, record, week):
    places = write_record(photos[0], record), write_record(photos[1], record)
    read = read_records(*places, week)
    assert record not in read


@pytest.mark.parametrize(
    ("away", "home"),
    [(Record(9, 2), Record(6, 6)), (Record(8, 5, 1), Record(5, 8))],
    ids=str,
)
def test_records_of_a_different_number_of_games_are_no_pair(photos, away, home):
    places = write_record(photos[0], away), write_record(photos[1], home)
    read = read_records(*places, None)
    assert read != (away, home)


type Alike = Callable[[dict[Record, float], dict[Record, float]], None]
# In place of the two pictures: only which of them it is counts.
AWAY, HOME = np.zeros((24, 88), np.uint8), np.ones((24, 88), np.uint8)


@pytest.fixture
def alike(monkeypatch: pytest.MonkeyPatch) -> Alike:
    """Set how alike each team's picture and these records are. All others are not
    alike at all."""
    of_pages = {id(pages): each for each, pages in records._lay_out_records().items()}

    def set_alike(away: dict[Record, float], home: dict[Record, float]) -> None:
        def likeness(area: Image, pages: tuple[Image, ...]) -> float:
            return (home if area.any() else away).get(of_pages[id(pages)], 0.0)

        monkeypatch.setattr(records, "likeness", likeness)

    return set_alike


def test_two_records_are_read_together(alike: Alike):
    # The visitors' picture alone looks more like a record of 12 games.
    alike({Record(9, 3): 0.95, Record(9, 2): 0.9}, {Record(6, 5): 0.99})
    assert read_records(AWAY, HOME, None) == (Record(9, 2), Record(6, 5))


NINE_TWO, SIX_FIVE = Record(9, 2), Record(6, 5)


@pytest.mark.parametrize(
    ("match", "read"),
    [(SURE, (NINE_TWO, SIX_FIVE)), (SURE - 0.001, NEITHER)],
)
def test_both_of_a_pair_must_be_alike_enough(alike: Alike, match, read):
    assert SURE == 0.8
    alike({NINE_TWO: match}, {SIX_FIVE: 1.0})
    assert read_records(AWAY, HOME, None) == read
    alike({NINE_TWO: 1.0}, {SIX_FIVE: match})
    assert read_records(AWAY, HOME, None) == read


@pytest.mark.parametrize(
    ("lead", "read"),
    [(PAIR_LEAD, (NINE_TWO, SIX_FIVE)), (PAIR_LEAD - 0.001, NEITHER)],
)
def test_both_of_a_pair_must_be_ahead(alike: Alike, lead, read):
    assert PAIR_LEAD == 0.02
    alike({NINE_TWO: 1.0, Record(8, 3): 1 - lead}, {SIX_FIVE: 1.0})
    assert read_records(AWAY, HOME, None) == read
    alike({NINE_TWO: 1.0}, {SIX_FIVE: 1.0, Record(5, 6): 1 - lead})
    assert read_records(AWAY, HOME, None) == read


@pytest.mark.parametrize(
    ("match", "read"),
    [(SURE, (NINE_TWO, SIX_FIVE)), (SURE - 0.001, (None, SIX_FIVE))],
)
def test_with_the_week_each_record_must_be_alike_enough(alike: Alike, match, read):
    alike({NINE_TWO: match}, {SIX_FIVE: 1.0})
    assert read_records(AWAY, HOME, 12) == read


@pytest.mark.parametrize(
    ("lead", "read"),
    [(WEEK_LEAD, (NINE_TWO, SIX_FIVE)), (WEEK_LEAD - 0.001, (None, SIX_FIVE))],
)
def test_with_the_week_each_record_must_be_ahead(alike: Alike, lead, read):
    assert WEEK_LEAD == 0.01
    alike({NINE_TWO: 1.0, Record(8, 3): 1 - lead}, {SIX_FIVE: 1.0})
    assert read_records(AWAY, HOME, 12) == read


@pytest.mark.parametrize(
    ("lead", "read"),
    [
        (OVERRULES, (NINE_TWO, SIX_FIVE)),
        (OVERRULES - 0.001, (Record(9, 3), Record(6, 6))),
    ],
)
def test_a_pair_must_be_further_ahead_to_overrule_the_week(alike: Alike, lead, read):
    """Of week 13, whose records have 12 games."""
    assert OVERRULES == 0.03
    alike(
        {NINE_TWO: 1.0, Record(8, 3): 1 - lead, Record(9, 3): 0.85},
        {SIX_FIVE: 1.0, Record(6, 6): 0.85},
    )
    assert read_records(AWAY, HOME, 13) == read
    alike(
        {NINE_TWO: 1.0, Record(9, 3): 0.85},
        {SIX_FIVE: 1.0, Record(5, 6): 1 - lead, Record(6, 6): 0.85},
    )
    assert read_records(AWAY, HOME, 13) == read


def test_a_pair_that_is_not_sure_overrules_nothing(alike: Alike):
    alike({NINE_TWO: SURE - 0.001}, {SIX_FIVE: 1.0})
    assert read_records(AWAY, HOME, 13) == NEITHER


def test_in_the_last_week_a_team_has_15_games(alike: Alike):
    alike({Record(12, 3): 0.9, Record(12, 2): 0.9}, {Record(7, 8): 0.9})
    assert read_records(AWAY, HOME, 16) == (Record(12, 3), Record(7, 8))
