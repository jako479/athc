"""Reading a penalty: its name, the guilty team and the player."""

from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pytest

from athc.scorebug.display import Penalty
from athc.scorebug.picture import CLIENT_LEFT, CLIENT_SCALE, CLIENT_TOP, Image, Picture
from athc.scorebug.video import penalty_box
from athc.scorebug.video.penalty_box import (
    MIN_NAME_CLOSENESS,
    MIN_PLAYER_CLOSENESS,
    MIN_PLAYER_LEAD,
    MOST_READS,
    NAMES,
    PenaltyReader,
    find_penalty,
    find_player,
    know_player,
    split_name,
)
from athc.scorebug.video.play_results import UNKNOWN
from tests.unit.scorebug.conftest import WHOLE

PENALTIES = Path(__file__).parent / "data" / "penalties"
# Where a saved box starts in the game's own pixels, and how wide it is there.
BOX_LEFT, BOX_TOP, BOX_WIDTH = 143, 256, 354

MOTLEY = Penalty("Holding", True, "Parnell", "Motley", "CB", 20)
SMITH = Penalty("Holding", True, "Jaylin", "Smith", "CB", 2)


def load_box(name: str) -> tuple[Image, Picture]:
    """Load a saved box, and where the whole picture would be around it."""
    image = cv2.imread(str(PENALTIES / f"{name}.png"))
    assert image is not None
    scale = image.shape[1] / BOX_WIDTH
    left, top = -(BOX_LEFT + CLIENT_LEFT) * scale, -(BOX_TOP + CLIENT_TOP) * scale
    return image, Picture(left, top, scale * CLIENT_SCALE)


def read_all(frame: Image, picture: Picture, away: str, home: str) -> Penalty:
    """Look until nothing more comes."""
    reader = PenaltyReader()
    while not reader.is_done:
        reader.read(frame, picture, away, home)
    return reader.penalty


@pytest.mark.parametrize(
    ("name", "expected"), [("penalty_choice", MOTLEY), ("referee", SMITH)]
)
@pytest.mark.parametrize("scale", [0.75, 1, 1.5, 2.25])
def test_reads_all_of_a_penalty(in_window, name, expected, scale):
    screen, picture = in_window(name, scale, 100, 0), Picture(100, 0, scale)
    assert read_all(screen, picture, "New York", "Jacksonville") == expected


@pytest.mark.parametrize("off", [(-0.9, 0), (0.9, 0), (0, -0.9), (0, 0.9)])
def test_reads_it_where_the_picture_is_nearly_a_pixel_off(frame, off):
    left, top = off
    picture = Picture(left, top, 1)
    read = read_all(frame("referee"), picture, "New York", "Jacksonville")
    assert read == SMITH


def test_a_penalty_without_a_player():
    read = read_all(*load_box("delay_of_game"), "Pittsburgh", "Chicago")
    assert read.name == "Delay of Game"
    assert read.against_away is not None
    assert (read.first_name, read.last_name, read.number) == ("", "", None)


def test_a_player_in_the_second_line():
    read = read_all(*load_box("pass_interference"), "Pittsburgh", "Chicago")
    assert read.name == "Pass Interference"
    assert (read.first_name, read.last_name, read.number) == ("Jamin", "Davis", 52)


def test_a_box_of_a_video_of_720_lines():
    read = read_all(*load_box("forward_pass_720"), "", "")
    assert read.name == "Illegal Forward Pass"
    assert (read.first_name, read.last_name, read.number) == ("Eric", "Barriere", 7)


def test_two_teams_of_one_city_leave_the_team_open(frame):
    read = read_all(frame("referee"), WHOLE, "New York", "New York")
    assert read == Penalty("Holding", None, "Jaylin", "Smith", "CB", 2)


@pytest.mark.parametrize(("scale", "is_read"), [(0.75, True), (0.74, False)])
def test_a_small_picture_is_not_read(in_window, scale, is_read):
    screen = in_window("referee", scale, 0, 0)
    read = PenaltyReader().read(
        screen, Picture(0, 0, scale), "New York", "Jacksonville"
    )
    assert bool(read.name) is is_read


@pytest.mark.parametrize("name", ["penalty_choice", "referee"])
def test_nothing_is_wrong_in_a_bad_stream(in_bad_stream, name):
    right = {"penalty_choice": MOTLEY, "referee": SMITH}[name]
    place = Picture(0.15, 0.15, 1.3)
    read = read_all(in_bad_stream(name), place, "New York", "Jacksonville")
    assert read.name in ("", right.name)
    assert read.against_away in (None, right.against_away)
    assert read.last_name in ("", right.last_name)


@pytest.mark.parametrize("name", NAMES)
def test_knows_every_penalty_of_the_game(name):
    assert find_penalty(f"{name}, #12 A. Player, offense") == NAMES[name]


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("Defensive bo1ding, #39 Jared Wi1son", "Holding"),
        ("Defensive ho1ding. #23 Tyson Campbe11", "Holding"),
        ("',R,  Defensive ho1ding, #2 Jay1in Smith", "Holding"),
        ("111ega1 B1ork, #80 0uentin Johnston, receiving team", "Illegal Block"),
        ("0ffsides, #99 Javon Kin1aw, defense", "Offside"),
        # A letter of it can look like a #.
        ("Defen#1ve ho1ding, #20 Parne11 Mot1ey", "Holding"),
        ("#1igib1e receiver downfie1d, #73 Sam 0erak, offens", "Ineligible Downfield"),
        ("  #53 Devin 11arper", ""),
        ("", ""),
    ],
)
def test_finds_the_penalty(line, expected):
    assert find_penalty(line) == expected


@pytest.mark.parametrize(
    ("close", "expected"),
    [(MIN_NAME_CLOSENESS, "Encroachment"), (MIN_NAME_CLOSENESS - 0.01, "")],
)
def test_a_penalty_must_be_close_enough(monkeypatch, close, expected):
    monkeypatch.setattr(
        penalty_box,
        "closeness",
        lambda _, name: close if name == "Encroachment" else 0,
    )
    assert find_penalty("Encr") == expected


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        ("Holding, #2 Jay1in Smith", "5 yards and first down", (2, "Jay1in Smith")),
        ("False start, #62 Ben C1ark, offense", "5 yards", (62, "Ben C1ark")),
        ("Pass interference", "#21 Patrick Surtain", (21, "Patrick Surtain")),
        ("Holding. #21 Eric Stokes", "5 yards-and first down", (21, "Eric Stokes")),
        ("Holding,-#1l Eric Stokes", "5 yards", (11, "Eric Stokes")),
        ("Holding, #99 Eric Stokes", "", (99, "Eric Stokes")),
        ("Holding, #1 Eric Stokes", "", (1, "Eric Stokes")),
        ("Holding, #0 Eric Stokes", "", (None, "Eric Stokes")),
        ("Holding, #3) Eric Stokes", "", (None, "Eric Stokes")),
        ("Holding, #100 Eric Stokes", "", (None, "")),
        ("Delay of game, offense", "5 yards and down over", (None, "")),
        ("", "", (None, "")),
    ],
)
def test_finds_the_player(first, second, expected):
    assert find_player(first, second) == expected


@pytest.mark.parametrize(
    ("read", "city", "expected"),
    [
        ("Jay1in Smith", "New York", ("Jaylin Smith", "CB")),
        ("Dy1an Darham", "Denver", ("Dylan Parham", "G")),
        # Capitals that look alike.
        ("0unnar 11e1m", "Jacksonville", ("Gunnar Helm", "TE")),
        ("Deandre Daker", "", ("Deandre Baker", "CB")),
        # Not in that team, but in the lists.
        ("Jay1in Smith", "Denver", ("Jaylin Smith", "CB")),
        ("Jay1in Smith", "", ("Jaylin Smith", "CB")),
        # A teammate is much alike, but not as much.
        ("Jay1in Smith", "Jacksonville", ("Jaylin Smith", "CB")),
    ],
)
def test_knows_a_player(read, city, expected):
    player = know_player(read, city)
    assert player is not None
    assert (player.name, player.position) == expected


@pytest.mark.parametrize("read", ["Zzyzx Qwerty", f"{UNKNOWN * 6} {UNKNOWN * 5}", ""])
def test_a_player_in_no_list_is_nobody(read):
    assert know_player(read, "New York") is None


@pytest.mark.parametrize(
    ("teammate", "other", "expected"),
    [(0.9, 0.94, "Other"), (0.9, 0.93, "Teammate"), (0.9, 0.9, "Teammate")],
)
def test_a_teammate_counts_unless_another_is_clearly_closer(
    monkeypatch, teammate, other, expected
):
    own, far = (
        penalty_box._Player("Teammate", "QB", "New York Giants"),
        penalty_box._Player("Other", "QB", "Denver Broncos"),
    )
    monkeypatch.setattr(penalty_box, "_find_team", lambda _: (own,))
    monkeypatch.setattr(penalty_box, "_sort_by_word", lambda: {"read": [far]})
    monkeypatch.setattr(penalty_box, "_fold", lambda name: name)
    close = {"Teammate": teammate, "Other": other}
    monkeypatch.setattr(penalty_box, "closeness", lambda _, name: close[name])
    player = know_player("read", "New York")
    assert player is not None and player.name == expected


@pytest.mark.parametrize(
    ("best", "other", "is_known"),
    [
        (MIN_PLAYER_CLOSENESS, 0, True),
        (MIN_PLAYER_CLOSENESS - 0.01, 0, False),
        (1, 1 - MIN_PLAYER_LEAD, True),
        (1, 1 - MIN_PLAYER_LEAD + 0.01, False),
    ],
)
def test_a_player_must_be_clear(monkeypatch, best, other, is_known):
    close = {"Jaylin Smith": best, "Parnell Motley": other}
    monkeypatch.setattr(penalty_box, "_fold", lambda name: name)
    monkeypatch.setattr(penalty_box, "closeness", lambda _, name: close.get(name, 0))
    assert (know_player("somebody", "New York") is not None) is is_known


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Jaylin Smith", ("Jaylin", "Smith")),
        ("C. J. Stroud", ("C. J.", "Stroud")),
        ("C.J. Henderson", ("C.J.", "Henderson")),
        ("Marvin Harrison Jr.", ("Marvin", "Harrison Jr.")),
        ("Pele", ("Pele", "")),
    ],
)
def test_splits_a_name(name, expected):
    assert split_name(name) == expected


class Lines:
    """In place of the letters: what each look reads."""

    def __init__(self, monkeypatch, *looks: list[str] | None) -> None:
        self.looks = list(looks)
        self.count = 0
        monkeypatch.setattr(penalty_box, "load_letters", lambda _: self)

    def read_centered(self, *_: object) -> list[str] | None:
        self.count += 1
        return self.looks[min(self.count, len(self.looks)) - 1]


def test_a_later_look_fills_in_what_is_missing(monkeypatch, frame):
    asked = "Jacksonville please choose:"
    Lines(
        monkeypatch,
        None,
        ["Defensive holding, #2) Zzz Qqq", "", ""],
        ["??", "", asked],
        ["Defensive holding, #2 Jaylin Smith", "", asked],
        ["Defensive holding, #3 Jaylin Smith", "", asked],
        ["Defensive holding, #2 Jaylin Smith", "", asked],
    )
    reader, image = PenaltyReader(), frame("referee")
    looks = [
        reader.read(image, WHOLE, "New York", "Jacksonville") for _ in range(MOST_READS)
    ]
    # The number only counts once two looks say the same.
    nameless, no_number = Penalty("Holding", True), replace(SMITH, number=None)
    assert looks == [
        Penalty(),
        Penalty("Holding"),
        nameless,
        no_number,
        no_number,
        SMITH,
    ]


def test_it_is_not_read_again_once_nothing_is_missing(monkeypatch, frame):
    text = ["Defensive holding, #2 Jaylin Smith", "", "Jacksonville please choose:"]
    lines, reader = Lines(monkeypatch, text), PenaltyReader()
    for _ in range(4):
        reader.read(frame("referee"), WHOLE, "New York", "Jacksonville")
    assert lines.count == 2
    assert reader.penalty == SMITH


@pytest.mark.parametrize(("away", "home"), [("New York", ""), ("", "Denver"), ("", "")])
def test_an_unread_city_is_nobody(monkeypatch, frame, away, home):
    Lines(monkeypatch, ["Defensive holding, #2 Jaylin Smith", "", "please choose:"])
    read = PenaltyReader().read(frame("referee"), WHOLE, away, home)
    assert read.against_away is None


def test_it_is_only_read_so_often(monkeypatch, frame):
    lines = Lines(monkeypatch, ["??", "", ""])
    reader = PenaltyReader()
    for look in range(MOST_READS + 1):
        assert reader.is_done is (look == MOST_READS)
        reader.read(frame("referee"), WHOLE, "New York", "Jacksonville")
    assert lines.count == MOST_READS
    assert reader.penalty == Penalty()


def test_a_black_picture_says_nothing():
    black = np.zeros((480, 616, 3), np.uint8)
    assert read_all(black, WHOLE, "New York", "Jacksonville") == Penalty()
