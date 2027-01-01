"""Reading the team names, and settling on them."""

from pathlib import Path

import cv2
import numpy as np
import pytest

from athc.scorebug.picture import Image, Picture
from athc.scorebug.teams import load_teams, split_teams
from athc.scorebug.video import names
from athc.scorebug.video.names import (
    READS_TO_BE_SURE,
    SAME_PICTURE,
    SURE,
    NameTracker,
    TextReader,
    read_city,
    read_team,
)
from athc.scorebug.video.scoreboard import align, cut_names, cut_strip
from athc.scorebug.video.template_matching import Font, assemble
from athc.scorebug.video.toss import cut_teams

NO_IMAGE = np.zeros((1, 1), np.uint8)
WHOLE = Picture(0, 0, 1)
# Real pictures of names in bad videos; the README there tells where each is from.
PICTURES = sorted((Path(__file__).parent / "data" / "names").glob("*.png"))
# A frame of each of these games, and its teams.
SCOREBOARDS = {
    "final_18_21": ["New York", "Jacksonville"],
    "final_28_14": ["Denver", "Minnesota"],
    "overtime_1st_down": ["Washington", "Green Bay"],
}


def tracker_reading(*texts: str) -> NameTracker:
    reads = iter(texts)
    return NameTracker(lambda _: next(reads))


def load(path: Path) -> Image:
    """Load a picture of a name, as wide as it is cut from a frame."""
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    assert image is not None, path
    return image[:, :112]


def read_scoreboard(frame: Image, picture: Picture) -> list[str]:
    """Read both cities of a score screen, as the scorebug does."""
    aligned = align(cut_strip(frame, picture), picture)
    assert aligned is not None
    return [read_city(name) for name in cut_names(frame, aligned)]


@pytest.mark.parametrize("path", PICTURES, ids=lambda path: path.stem)
def test_reads_real_names_of_bad_videos(path):
    city = path.stem.split("__")[0].replace("_", " ")
    assert read_city(load(path)) == ("" if city == "unread" else city)


@pytest.mark.parametrize(("name", "teams"), SCOREBOARDS.items())
def test_reads_real_names(frame, name, teams):
    assert read_scoreboard(frame(name), WHOLE) == teams


@pytest.mark.parametrize(("name", "teams"), SCOREBOARDS.items())
@pytest.mark.parametrize("scale", [0.5, 0.7, 1.5, 2.25])
def test_reads_real_names_at_every_size(in_window, name, teams, scale):
    window = in_window(name, scale, 100, 0)
    assert read_scoreboard(window, Picture(100, 0, scale)) == teams


@pytest.mark.parametrize(("name", "teams"), SCOREBOARDS.items())
def test_reads_real_names_in_a_bad_stream(in_bad_stream, name, teams):
    assert read_scoreboard(in_bad_stream(name), Picture(0, 0, 1.3)) == teams


@pytest.fixture
def empty_name(frame) -> Image:
    """The place of a name on a real scoreboard, without the name."""
    name, _ = cut_names(frame("final_28_14"), WHOLE)
    letters = cv2.dilate((name > 110).astype(np.uint8), np.ones((3, 3), np.uint8))
    return cv2.inpaint(name, letters, 3, cv2.INPAINT_TELEA)


def write_name(empty: Image, city: str) -> Image:
    """Return the place of a name with this one in it, as sharp as the game draws it."""
    page, word = empty.astype(np.float32), assemble(Font.SCOREBOARD, city)
    part = page[6 : 6 + word.shape[0], 9 : 9 + word.shape[1]]
    word = word[:, : part.shape[1]]
    part[:] = part * (1 - word) + 235 * word
    return page.astype(np.uint8)


def test_a_scoreboard_without_a_name_reads_as_nothing(empty_name):
    assert read_city(empty_name) == ""


@pytest.mark.parametrize("city", sorted({city for city, _ in split_teams()}))
def test_reads_the_city_of_every_team(empty_name, city):
    assert read_city(write_name(empty_name, city)) == city


def test_blank_image_reads_as_nothing():
    assert read_city(np.zeros((24, 112), np.uint8)) == ""


@pytest.mark.parametrize(("match", "read"), [(SURE, "Denver"), (SURE - 0.01, "")])
def test_a_name_must_be_alike_enough(monkeypatch, match, read):
    assert SURE == 0.7
    monkeypatch.setattr(
        names, "split_teams", lambda: frozenset({("Denver", "Broncos")})
    )
    monkeypatch.setattr(names, "likeness", lambda *_: match)
    assert read_city(np.zeros((24, 112), np.uint8)) == read


def test_a_team_with_a_letter_that_has_no_template_is_left_out(monkeypatch, empty_name):
    teams = frozenset({("Montréal", "Alouettes"), ("Denver", "Broncos")})
    monkeypatch.setattr(names, "split_teams", lambda: teams)
    assert read_city(write_name(empty_name, "Denver")) == "Denver"


def test_a_nickname_does_not_tell_a_city_that_was_left_out(monkeypatch, photos):
    teams = frozenset({("Montréal", "Alouettes"), ("Denver", "Broncos")})
    monkeypatch.setattr(names, "split_teams", lambda: teams)
    assert read_team(*write_team(photos, "", "Alouettes")) == ("", "alouettes")


@pytest.mark.parametrize("city", ["Toledo", "Saskatchewan"])
def test_a_team_that_is_not_in_the_file_does_no_harm(empty_name, city):
    assert not any(team.startswith(city) for team in load_teams())
    # Nothing, or a team that looks alike.
    assert read_city(write_name(empty_name, city)) in {"", *dict(split_teams())}


# What the code does not need to know: the picture tells it where a nickname starts.
LONG_NICKNAMES = {"Crimson Tide", "Sun Devils", "Fighting Irish", "Nittany Lions"}


def split(team: str) -> tuple[str, str]:
    """Split a line of teams.txt where its nickname really starts."""
    words = team.split()
    count = 2 if " ".join(words[-2:]) in LONG_NICKNAMES else 1
    return " ".join(words[:-count]), " ".join(words[-count:])


@pytest.fixture
def photos(frame) -> tuple[Image, Image]:
    """The places of a city and of a nickname on a real stadium screen, with only the
    photo in them."""
    city, nickname, *_ = cut_teams(frame("stadium"), WHOLE)

    def erase(image: Image) -> Image:
        words = cv2.dilate((image > 135).astype(np.uint8), np.ones((5, 5), np.uint8))
        return cv2.inpaint(image, words, 3, cv2.INPAINT_TELEA)

    return erase(city), erase(nickname)


def write_word(photo: Image, font: Font, text: str, spacing: int, top: int) -> Image:
    """Return a photo with a word in its middle, in capitals as the game has it."""
    page, word = photo.astype(np.float32), assemble(font, text.upper(), spacing)
    left = (page.shape[1] - word.shape[1]) // 2
    part = page[top : top + word.shape[0], left : left + word.shape[1]]
    part[:] = part * (1 - word) + 235 * word
    return page.astype(np.uint8)


def write_team(photos: tuple[Image, Image], city: str, nickname: str) -> list[Image]:
    """Return both places with a team in them; an empty name leaves only the photo."""
    places = (
        (photos[0], Font.CITY, city, 4, 5),
        (photos[1], Font.NICKNAME, nickname, 2, 6),
    )
    return [write_word(*place) if place[2] else place[0] for place in places]


@pytest.mark.parametrize("team", load_teams())
def test_reads_every_team_on_the_stadium_screen(photos, team):
    city, nickname = split(team)
    assert read_team(*write_team(photos, city, nickname)) == (city, nickname.lower())


def test_a_stadium_screen_without_names_reads_as_nothing(photos):
    assert read_team(*photos) == ("", "")


@pytest.mark.parametrize(
    ("city", "nickname"),
    [("Denver", "Eagles"), ("Toledo", "Bears"), ("Miami", "Mules")],
)
def test_words_of_no_team_in_the_file_are_read_on_their_own(photos, city, nickname):
    cities, nicknames = zip(*split_teams(), strict=True)
    read_as = read_team(*write_team(photos, city, nickname))
    assert read_as[0] == city or city not in cities
    assert read_as[1] == nickname.lower() or nickname not in nicknames


@pytest.mark.parametrize(
    ("nickname", "team"),
    [
        ("Steelers", ("Pittsburgh", "steelers")),
        # Penn State's are the Nittany Lions.
        ("Lions", ("Detroit", "lions")),
        # Boston College has it too, but the NFL's team counts.
        ("Eagles", ("Philadelphia", "eagles")),
        ("Sooners", ("Oklahoma", "sooners")),
        # Two colleges have this one, and no NFL team.
        ("Tigers", ("", "tigers")),
        # The teams of several cities have this one.
        ("Raiders", ("", "raiders")),
        # The one city that has two ways to be written.
        ("Jets", ("New York", "jets")),
    ],
)
def test_a_nickname_alone_tells_the_city_if_only_one_has_it(photos, nickname, team):
    assert read_team(*write_team(photos, "", nickname)) == team


@pytest.mark.parametrize(
    ("city", "nickname", "team"),
    [
        (SURE, SURE, ("Denver", "broncos")),
        (SURE, SURE - 0.01, ("Denver", "")),
        # The nickname tells the city.
        (SURE - 0.01, SURE, ("Denver", "broncos")),
        (SURE - 0.01, SURE - 0.01, ("", "")),
    ],
)
def test_each_word_must_be_alike_enough(monkeypatch, photos, city, nickname, team):
    monkeypatch.setattr(
        names, "split_teams", lambda: frozenset({("Denver", "Broncos")})
    )
    match = {photos[0].shape: city, photos[1].shape: nickname}
    monkeypatch.setattr(names, "likeness", lambda area, _: match[area.shape])
    assert read_team(*photos) == team


def test_the_first_readable_picture_settles_the_name():
    pictures = {path.stem.split("__")[0]: load(path) for path in PICTURES}
    tracker = NameTracker()
    assert not tracker.update(pictures["unread"])
    assert tracker.name is None
    assert tracker.update(pictures["Philadelphia"])
    assert tracker.name == "Philadelphia"


def test_nothing_read_never_becomes_a_name():
    tracker = tracker_reading(*[""] * 10)
    assert not any(tracker.update(NO_IMAGE) for _ in range(10))


def test_settled_name_survives_misreads():
    tracker = tracker_reading("Denver", *[""] * 5, "Miami", "Miami", "Denver")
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
    away, home = cut_names(frame("final_28_14"), WHOLE)
    reads = []

    def read(image):
        reads.append(image)
        return read_city(image)

    reader = TextReader(read)
    smeared = np.clip(away.astype(int) + SAME_PICTURE, 0, 255).astype(np.uint8)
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


@pytest.mark.parametrize(
    ("before", "after"), [("Dallas", "Denver"), ("New York A", "New York N")]
)
def test_even_the_most_alike_names_are_two_pictures(empty_name, before, after):
    reader = TextReader(read_city)
    for city in (before, after):
        assert reader(write_name(empty_name, city)) == city


def test_reads_several_pictures_together_and_again_if_one_changes():
    reads = []

    def read(one, other):
        reads.append((one, other))
        return len(reads)

    reader = TextReader(read)
    dark, light = (np.full((30, 300), gray, np.uint8) for gray in (0, 100))
    assert [reader(dark, light), reader(dark, light)] == [1, 1]
    assert reader(dark, dark) == 2
    assert reader(light, dark) == 3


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
