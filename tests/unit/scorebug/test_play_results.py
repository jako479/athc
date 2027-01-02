"""Reading the new down from the results of a play."""

from dataclasses import replace
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from athc.scorebug.display import GOAL
from athc.scorebug.picture import CLIENT_SCALE, Image, Picture
from athc.scorebug.video import play_results
from athc.scorebug.video.play_results import (
    AROUND_DIGIT,
    MIN_CITY_CLOSENESS,
    MIN_CITY_LEAD,
    MIN_DOWN_CLOSENESS,
    MIN_DOWN_LEAD,
    MIN_LINE_UP_MATCH,
    MIN_SCALE,
    MOST_COVERED,
    MOST_FAINT,
    MOST_MISFIT,
    MOST_READS,
    POINTER_ALIKE,
    SAME_SPOT,
    SETS,
    SURE,
    Kick,
    NewDown,
    ResultsReader,
    Touchdown,
    closeness,
    find_down,
    find_kick,
    find_touchdown,
    is_away,
    line_up,
    stops_clock_early,
)
from tests.unit.scorebug.conftest import WHOLE

type Told = NewDown | Kick | Touchdown

# What the results on each test frame say: the next down, a good kick or a touchdown.
RESULTS: dict[str, Told | None] = {
    "results_kickoff": NewDown(1, 10, "Denver"),
    "results_called_back": NewDown(4, 20),
    "results_goal": NewDown(1, GOAL, "New York"),
    "results_after_penalty": NewDown(1, 10, "Jacksonville"),
    "results_field_goal": Kick(3, "Minnesota"),
    "results_touchdown": Touchdown("Denver"),
    "play_report": NewDown(2, 3),
    "play_report_13_lines": NewDown(1, 10, "Jacksonville"),
}
SIZES = [0.75, 1, 2.25]
# One pixel of the game to each side, and where the frame is in the window.
OFF = [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)]
LEFT = 100


def look(
    image: Image, picture: Picture, reader: ResultsReader | None = None
) -> Told | None:
    """Look at one picture, and read its text if it is a new one."""
    reader = reader or ResultsReader()
    text = reader.look(image, picture)
    return None if text is None else reader.read(text)


def is_right(read: Told | None, wanted: Told | None) -> bool:
    """Tell whether a down or a kick and its team were read right. Letters of the city
    may be wrong."""
    if read is None or wanted is None:
        return read is wanted
    return (
        replace(read, city="") == replace(wanted, city="")
        and bool(read.city) is bool(wanted.city)
        and is_visitor(read) is is_visitor(wanted)
    )


def is_right_or_not_told(read: Told | None, wanted: Told | None) -> bool:
    """Tell whether nothing that was read is wrong. A down whose team cannot be told is
    not told either."""
    if read is None or (read.city and is_visitor(read) is None):
        return True
    return is_right(read, wanted)


def is_visitor(read: Told) -> bool | None:
    """Tell whether the city is that of the visitors, in the game that has it."""
    away, home = ("Denver", "Minnesota"), ("New York", "Jacksonville")
    teams = (is_away(read.city, *away), is_away(read.city, *home))
    return next((each for each in teams if each is not None), None)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "First down, Denver! First and 10 to go. That was A (1)",
            NewDown(1, 10, "Denver"),
        ),
        (
            "First down, Jacksonville, on the penalty. First and 10 to go.",
            NewDown(1, 10, "Jacksonville"),
        ),
        ("First down, St. Louis! First and 10 to go.", NewDown(1, 10, "St. Louis")),
        ("Second and 7 to go.", NewDown(2, 7)),
        ("Second and less than 7 to go.", NewDown(2, 7)),
        ("Third and just over 16 to go.", NewDown(3, 16)),
        ("Fourth and goal.", NewDown(4, GOAL)),
        # As really read.
        ("Fvurtlr and goal.", NewDown(4, GOAL)),
        ("First ani1 10 tv yu. That was", NewDown(1, 10)),
        # In some recordings a space looks like a dash.
        ("Third-and just-over-16 to-go.", NewDown(3, 16)),
        (
            "First down, New\nYork. on the pena1ty. First and\nyva1.",
            NewDown(1, GOAL, "New York"),
        ),
        (
            "First down,\nNew York1 First and 10 tu yu.",
            NewDown(1, 10, "New York"),
        ),
        # The mark after the city is not clear.
        ("First down, Chicagic First and 10 to go.", NewDown(1, 10, "Chicagic")),
        # A kickoff can have a down without naming the team.
        ("Patrick Queen. First and 10 to go.", NewDown(1, 10)),
        ("Second and IO to go.", NewDown(2, 10)),
        ("Second and 1 to go.", NewDown(2, 1)),
        ("Second and 99 to go.", NewDown(2, 99)),
        ("Second and 100 to go.", None),
        ("Second and 0 to go.", None),
        ("attempts a 31 yard field goal. The kick is good.", None),
        ("First down, Denver!", None),
        # Too little is left of the word for the down.
        ("xxx and less than 3 to go.", None),
        ("?ird and less than 3 to go.", None),
        # A number that is partly covered.
        ("Second and 1? to go.", None),
        ("First and go. That was", None),
        ("", None),
    ],
)
def test_finds_the_down(text, expected):
    assert find_down(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    # All letters of "Second and 7 to go." are right but the dot, and then eight or nine
    # wrong ones are in between.
    [
        ("Secxxxxond and 7 xxxxto go", NewDown(2, 7)),
        ("Secxxxxond and 7 xxxxxto go", None),
    ],
)
def test_the_wording_must_be_close_enough(text, expected):
    assert SURE == 0.8
    alike = closeness(text, "Second and 7 to go.")
    assert alike == SURE if expected else SURE - 0.02 < alike < SURE
    assert find_down(text) == expected


@pytest.mark.parametrize(
    ("first", "third", "expected"),
    [(0.7, 0.5, True), (0.69, 0.4, False), (0.9, 0.71, False)],
)
def test_the_word_for_the_down_must_be_clear(monkeypatch, first, third, expected):
    """It must be close enough to its own name, and closer than to the others."""
    assert (MIN_DOWN_CLOSENESS, MIN_DOWN_LEAD) == (0.7, 0.2)
    close = {"First": first, "Second": 0.1, "Third": third, "Fourth": 0.1}
    monkeypatch.setattr(play_results, "closeness", lambda _, name: close[name])
    assert (find_down("First and 7 to go.") == NewDown(1, 7)) is expected


@pytest.mark.parametrize(
    ("city", "away", "home", "expected"),
    [
        ("Denver", "Denver", "Minnesota", True),
        ("Denver", "Minnesota", "Denver", False),
        # As really read.
        ("Phnadeiekia", "Washington", "Philadelphia", False),
        ("cccccr", "Denver", "Minnesota", None),
        # Two teams of one city, and two cities that are much alike.
        ("New York", "New York", "New York", None),
        ("New Or1eans", "New York", "New Orleans", False),
    ],
)
def test_tells_the_team_by_its_city(city, away, home, expected):
    assert is_away(city, away, home) is expected


@pytest.mark.parametrize(
    ("away", "home", "expected"),
    [
        (0.6, 0.3, True),
        (0.59, 0.3, None),
        (0.9, 0.8, True),
        (0.9, 0.81, None),
    ],
)
def test_the_team_must_be_close_enough_and_closer(monkeypatch, away, home, expected):
    assert (MIN_CITY_CLOSENESS, MIN_CITY_LEAD) == (0.6, 0.1)
    close = {"Denver": away, "Minnesota": home}
    monkeypatch.setattr(play_results, "closeness", lambda _, city: close[city])
    assert is_away("any", "Denver", "Minnesota") is expected


@pytest.mark.parametrize("name", RESULTS)
@pytest.mark.parametrize("scale", SIZES)
def test_reads_the_down_off_the_picture(in_window, name, scale):
    """Also if the game is a pixel off the place that was handed in."""
    window = in_window(name, scale, LEFT, 0)
    for right, down in OFF:
        pixel = scale / CLIENT_SCALE
        picture = Picture(LEFT + right * pixel, down * pixel, scale)
        read = look(window, picture)
        assert is_right(read, RESULTS[name]), (right, down, read)


@pytest.mark.parametrize(
    ("name", "picture", "expected"),
    # Both are half a percent wider than they should be. Without that the 5 is read as a
    # 3, and the other down not at all.
    [
        ("results_608", Picture(0.75, 6.7, 0.9843), NewDown(2, 5)),
        ("results_604", Picture(0.73, 8.1, 0.9781), NewDown(3, 8)),
    ],
)
def test_reads_a_recording_that_is_too_wide(frame, name, picture, expected):
    assert look(frame(name), picture) == expected


def test_reads_a_recording_of_1080_lines(frame):
    """It leaves out the title bar of the game's window."""
    k = 2.25
    picture = Picture(0.75 - 2.968 * k, -21.694 * k, k * CLIENT_SCALE)
    read = look(frame("results_1080"), picture)
    assert read == NewDown(2, 15)


@pytest.mark.parametrize("size", [0.5, 0.65, 0.75])
@pytest.mark.parametrize("quality", [15, 60])
def test_in_a_blurry_video_nothing_wrong_is_told(frame, size, quality):
    """One of fewer lines than it is shown with, as when its quality drops."""
    for name, wanted in RESULTS.items():
        small = cv2.resize(
            frame(name), None, fx=size, fy=size, interpolation=cv2.INTER_AREA
        )
        _, squeezed = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, quality])
        seen = cv2.imdecode(squeezed, cv2.IMREAD_COLOR)
        assert seen is not None
        image = cv2.resize(seen, (801, 624), interpolation=cv2.INTER_LINEAR)
        read = look(image, Picture(0.15, 0.15, 1.3))
        assert is_right_or_not_told(read, wanted), (name, read)


@pytest.mark.parametrize(
    ("misfit", "faint", "is_read"),
    [(0.78, 62, True), (0.79, 62, False), (0.79, 61, True)],
)
def test_a_blurry_text_that_fits_poorly_is_not_read(
    monkeypatch, misfit, faint, is_read
):
    """The game's own sharp pixels fit poorly too, and read well."""
    assert (MOST_MISFIT, MOST_FAINT) == (0.78, 0.61)
    # 100 pixels of text, of which so many are half as bright as the rest.
    ink = np.zeros((30, 244, 5), np.float32)
    ink[..., 4] = 1
    ink[5, :100, 0] = 1
    ink[5, :faint, 0] = 0.5
    line = "Second and 7 to go.", [misfit]
    monkeypatch.setattr(play_results, "_find_ink", lambda _: ink)
    monkeypatch.setattr(play_results._Letters, "_read_line", lambda *_: line)
    text = play_results.load_letters(720).read(np.zeros((30, 244, 3), np.uint8))
    assert (text is not None) is is_read


def drawn(*lines: str) -> Image:
    """Return a text as the game itself draws it, with nothing smoothed."""
    font = play_results._load_font()
    area = np.full((play_results.LINE * (len(lines) + 1), 244, 3), 18, np.uint8)
    for row, line in enumerate(lines):
        top, left = play_results.FIRST_ROW + row * play_results.LINE, 4
        for letter in line:
            shape = font[letter] > 0
            right = left + shape.shape[1]
            area[top : top + play_results.ROWS, left:right][shape] = 222, 230, 222
            left = right
    return area


@pytest.mark.parametrize("lines", SETS)
def test_reads_the_games_own_sharp_pixels(lines):
    """As on the game's own window."""
    area = drawn("tack1ed by CB3 #24. Third and", "just over 16 to go. That was")
    text = play_results.load_letters(lines).read(area)
    assert text is not None and find_down(text) == NewDown(3, 16)


@pytest.mark.parametrize(
    ("covered", "expected"),
    # In "and 7 to" the a is in the columns from 4 on and the 7 in those from 34 to 41. Of
    # a letter 8 rows of 8 columns count: 25 pixels are 39 % and 26 are 41 %.
    [
        ((slice(4, 7), slice(4, 12)), "and 7 to"),
        ((slice(4, 8), slice(4, 12)), "?nd 7 to"),
        ((slice(3, 14), slice(28, 32)), "and 7 to"),
        ((slice(3, 14), slice(32, 33)), "and ? to"),
        ((slice(3, 14), slice(43, 44)), "and ? to"),
        ((slice(3, 14), slice(44, 45)), "and 7 to"),
    ],
)
def test_what_the_pointer_covers_is_unknown(monkeypatch, covered, expected):
    """A letter of which it covers two fifths, and a digit two columns away. A space stays
    one."""
    assert (MOST_COVERED, AROUND_DIGIT) == (0.4, 2)
    area = drawn("and 7 to")
    free = np.ones(area.shape[:2], bool)
    free[covered] = False
    monkeypatch.setattr(play_results, "_find_free", lambda _: free)
    assert play_results.load_letters(720).read(area) == expected


@pytest.mark.parametrize(("off", "is_found"), [(54, True), (56, False)])
def test_the_pointer_must_have_about_its_colors(off, is_found):
    assert POINTER_ALIKE == 55
    pointer = play_results._load_pointer()
    colors = pointer[..., :3].astype(int)
    colors = np.where(colors + off <= 255, colors + off, colors - off)
    area = np.full((60, 244, 3), 18, np.uint8)
    area[20:39, 50:64] = np.where(pointer[..., 3:] > 0, colors, 18)
    free = play_results._find_free(area)
    assert free.all() != is_found
    assert free[:, :49].all() and free[:, 65:].all()


@pytest.mark.parametrize(("change", "is_same"), [(15, True), (16, False)])
def test_how_much_of_a_text_may_change(change, is_same):
    """A spot as large as a letter tells, and not the whole text."""
    assert SAME_SPOT == 15
    before = np.full((60, 244, 3), 100, np.uint8)
    after = before.copy()
    after[20:29, 50:58] += change
    assert play_results._is_same(before, after) is is_same
    assert not play_results._is_same(before, after[:48])


def with_the_pointer(image: Image, x: int, y: int) -> Image:
    """Return a frame with the game's mouse pointer at one of the game's own pixels."""
    pointer = play_results._load_pointer()
    place = WHOLE.in_game_pixels()
    size = round(pointer.shape[1] * place.scale), round(pointer.shape[0] * place.scale)
    small = cv2.resize(pointer, size, interpolation=cv2.INTER_AREA).astype(np.float32)
    left, top = round(place.left + x * place.scale), round(place.top + y * place.scale)
    spot = image[top : top + size[1], left : left + size[0]]
    solid = small[..., 3:] / 255
    spot[:] = np.rint(solid * small[..., :3] + (1 - solid) * spot)
    return image


@pytest.mark.parametrize(
    ("name", "x", "y"),
    # Real places, in the game's own pixels, where a digit or the word for the down was read
    # wrong before what the pointer covers counted as unknown.
    [
        ("play_report", 402, 66),
        ("play_report", 264, 78),
        ("play_report", 264, 81),
        ("results_called_back", 232, 66),
        ("results_kickoff", 410, 78),
        ("results_kickoff", 411, 72),
        ("play_report", 222, 81),
        ("play_report", 231, 90),
    ],
)
def test_what_the_mouse_pointer_covers_is_not_guessed(frame, name, x, y):
    read = look(with_the_pointer(frame(name), x, y), WHOLE)
    assert is_right_or_not_told(read, RESULTS[name]), read


@pytest.mark.parametrize("part", [0])
@pytest.mark.parametrize(
    ("name", "rows"),
    # The rows of the two lines that say the down.
    [("results_after_penalty", (64, 88))],
)
def test_under_the_mouse_pointer_the_down_is_right_or_not_told(frame, name, rows, part):
    top, bottom = rows
    places = [(x, y) for y in range(top, bottom, 6) for x in range(200, 420, 9)]
    told = 0
    for x, y in places[part::4]:
        read = look(with_the_pointer(frame(name), x, y), WHOLE)
        assert is_right_or_not_told(read, RESULTS[name]), (x, y, read)
        told += read is not None
    # Most places do not matter.
    assert told > len(places[part::4]) / 2


def test_the_mouse_pointer_between_two_words_hides_nothing(frame):
    # Between "less" and "than".
    image = with_the_pointer(frame("play_report"), 226, 81)
    assert look(image, WHOLE) == RESULTS["play_report"]


@pytest.mark.parametrize("x", [240, 400])
def test_lines_up_with_the_mouse_pointer_on_a_button(frame, x):
    # The buttons of this frame start at row 133 of the game's pixels.
    image = with_the_pointer(frame("results_kickoff"), x, 135)
    read = look(image, WHOLE)
    assert is_right_or_not_told(read, RESULTS["results_kickoff"]), read


@pytest.mark.parametrize("scale", [1])
def test_under_the_players_controls_the_down_is_right_or_not_told(in_window, scale):
    window = in_window("controls_over_a_report", scale, LEFT, 0)
    read = look(window, Picture(LEFT, 0, scale))
    assert is_right_or_not_told(read, NewDown(1, 10, "Jacksonville")), read


@pytest.mark.parametrize("name", ["gameplay", "blank", "penalty_choice"])
def test_reads_nothing_without_the_buttons(frame, name):
    assert line_up(frame(name), WHOLE) is None
    assert look(frame(name), WHOLE) is None


@pytest.mark.parametrize(("scale", "is_read"), [(0.74, False), (0.75, True)])
def test_a_small_picture_is_not_read(in_window, scale, is_read):
    assert MIN_SCALE == 0.75
    window = in_window("results_kickoff", scale, LEFT, 0)
    read = look(window, Picture(LEFT, 0, scale))
    assert (read is not None) is is_read


@pytest.mark.parametrize(
    ("match", "is_found"),
    [(MIN_LINE_UP_MATCH, True), (MIN_LINE_UP_MATCH - 0.01, False)],
)
def test_lining_up_needs_a_good_match(monkeypatch, frame, match, is_found):
    monkeypatch.setattr(play_results, "best_match", lambda *_: (match, 0, 0))
    found = line_up(frame("results_kickoff"), WHOLE) is not None
    assert MIN_LINE_UP_MATCH == 0.72
    assert found is is_found


@pytest.mark.parametrize("stretch", [0.995])
def test_lines_up_the_width_too(frame, stretch):
    """Some recordings are half a percent wider than they should be."""
    image = frame("results_kickoff")
    found = line_up(image, WHOLE)
    wider = cv2.resize(
        image, (round(616 * 2 * stretch), 960), interpolation=cv2.INTER_LINEAR
    )
    found_wider = line_up(wider, Picture(0, 0, 2))
    assert found is not None and found_wider is not None
    before, after = found[0].stretch, found_wider[0].stretch
    assert after / before == pytest.approx(stretch, abs=0.001)
    read = look(wider, Picture(0, 0, 2))
    assert is_right(read, RESULTS["results_kickoff"])


class Letters:
    """In place of the three sets of letters, which were trained for videos of 480, 720
    and 1080 lines: a test decides what each one reads."""

    def __init__(self, monkeypatch) -> None:
        self.says: dict[int, str | None] = dict.fromkeys(SETS, "")
        # The sets that were asked, in order.
        self.asked: list[int] = []
        monkeypatch.setattr(play_results, "load_letters", self._load)

    def _load(self, lines: int) -> SimpleNamespace:
        def read(_: Image) -> str | None:
            self.asked.append(lines)
            return self.says[lines]

        return SimpleNamespace(read=read)


@pytest.fixture
def letters(monkeypatch) -> Letters:
    return Letters(monkeypatch)


def test_a_text_that_tells_no_down_is_tried_with_all_letters(letters, frame):
    """One look is enough: nothing waits for it."""
    letters.says[1080] = "Third and 7 to go."
    assert look(frame("results_kickoff"), WHOLE) == NewDown(3, 7)
    assert letters.asked == [720, 480, 1080]


def test_the_first_letters_that_tell_a_down_are_enough(letters, frame):
    letters.says |= {720: "Second and 7 to go.", 480: "Second and 1 to go."}
    assert look(frame("results_kickoff"), WHOLE) == NewDown(2, 7)
    assert letters.asked == [720]


@pytest.mark.parametrize("text", [None, "Second and ?? to go."])
def test_a_text_that_is_not_clear_is_not_tried_with_other_letters(letters, frame, text):
    """If it is too blurry, or under the mouse pointer, they would only guess."""
    letters.says |= {720: text, 480: "Second and 18 to go."}
    assert look(frame("results_kickoff"), WHOLE) is None
    assert letters.asked == [720]


@pytest.mark.parametrize(("number", "expected"), [(6, NewDown(2, 7)), (7, None)])
def test_reads_six_times_for_one_report_at_most(letters, frame, number, expected):
    """As when the mouse pointer moves over it."""
    assert MOST_READS == 6
    reader, letters.says[720] = ResultsReader(), None
    texts = [frame("results_kickoff"), frame("results_after_penalty")]
    for turn in range(number - 1):
        assert look(texts[turn % 2], WHOLE, reader) is None
    letters.says[720] = "Second and 7 to go."
    assert look(texts[(number - 1) % 2], WHOLE, reader) == expected
    assert len(letters.asked) == min(number, MOST_READS)


def test_the_last_read_is_the_sixth_in_the_middle_of_a_text_too(letters, frame):
    reader = ResultsReader()
    for name in ("results_kickoff", "results_after_penalty", "results_goal"):
        assert look(frame(name), WHOLE, reader) is None
    assert letters.asked == [720, 480, 1080] * 2


@pytest.mark.parametrize("to_go", ["10 to go.", "goal."])
def test_a_first_down_that_names_no_team_is_not_told(letters, frame, to_go):
    """A kickoff can have one, and so has a text that was read wrong."""
    image = frame("results_kickoff")
    letters.says = dict.fromkeys(SETS, f"Patrick Queen. First and {to_go}")
    assert look(image, WHOLE) is None
    # Other letters may still tell the team.
    letters.says[1080] = f"Patrick Queen. First down, Denver! First and {to_go}"
    read = look(image, WHOLE)
    assert read is not None and read.city == "Denver"


@pytest.mark.parametrize(
    ("to_go", "is_told"),
    [
        (5, True),
        (20, True),
        (4, False),
        (6, False),
        (18, False),
    ],
)
def test_a_first_down_again_after_a_penalty_names_no_team(
    letters, frame, to_go, is_told
):
    """Penalties are 5, 10 or 15 yards. In a bad stream a 10 can look like an 18."""
    text = f"The play is called back on the penalty. First and {to_go} to go."
    letters.says = dict.fromkeys(SETS, text)
    expected = NewDown(1, to_go) if is_told else None
    assert look(frame("results_kickoff"), WHOLE) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Trey Sermon runs for a gain of almost 6 yards. Touchdown, Denver!", True),
        ("Elam attempts a 49 yard field goal. The kick is good.", True),
        ("Elam attempts a 22 yard field goal. The kick is wide.", True),
        ("Elam attempts a 62 yard field goal. The kick is short.", True),
        ("The ball is down in the end zone for a touchback. Net punt", True),
        # As really read, with lines that break anywhere.
        ("The ba11 is d0wn\nin the end z0ne f0r a\nt0uchback.", True),
        # The clock does not run.
        ("Elam kicks for the extra point. The kick is good.", False),
        ("Elam kicks for the extra point. The kick is wide.", False),
        ("The pass from Stroud was incomplete. Fourth and 20 to go.", False),
        ("Crawshaw punts 51 yards to Spiller. First down, Denver!", False),
    ],
)
def test_knows_the_plays_whose_clock_stops_early(text, expected):
    assert stops_clock_early(text) is expected


@pytest.mark.parametrize(
    ("text", "city"),
    [
        ("runs for a gain of almost 6 yards. Touchdown, Denver! That was A", "Denver"),
        ("just over 42 yards. Touchdown,\nNew York! That was SF2XemTy", "New York"),
        ("returns the kick for 98 yards. Touchdown, St. Louis! That", "St. Louis"),
        # As really read.
        ("a gain 0f a1m0st 7 yards.\nT0uchd0wn, M1ami1 That was", "M1ami"),
        # No points.
        ("for a gain of almost 8 yards. First down, Denver! First and 10", None),
        ("Touchdown, Denver! The play is called back on the penalty", None),
    ],
)
def test_finds_whose_touchdown_it_was(text, city):
    assert find_touchdown(text) == (None if city is None else Touchdown(city))


GOOD = "attempts a 19 yard field goal. The kick is good. That was A (1) against B (2)."


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (f"Denver's K1 #3 Jason Elam {GOOD}", Kick(3, "Denver")),
        (f"New York's K1 #3 Younghoe Koo {GOOD}", Kick(3, "New York")),
        (f"St. Louis's K1 #3 Younghoe Koo {GOOD}", Kick(3, "St. Louis")),
        (
            "Miami's K1 #5 Will Reichard kicks for the extra point. The kick is good.",
            Kick(1, "Miami"),
        ),
        # As really read, with lines that break anywhere.
        (
            "M1ami's K1 #5 Wi11 Reichard kicks\nfor the extra point. The kick is\ngood.",
            Kick(1, "M1ami"),
        ),
        (
            "Cincinnati's K1 #3 Younghoe Koo\nattempts a 19 yard fie1d goa1.\nThe kick is"
            " good.",
            Kick(3, "Cincinnati"),
        ),
        # No points.
        (
            "Denver's K1 #3 Jason Elam kicks for the extra point. The kick is wide.",
            None,
        ),
        (
            "Denver's K1 #3 Jason Elam attempts a 52 yard field goal. The kick is wide.",
            None,
        ),
        (
            "Denver's K1 #3 Jason Elam attempts a 52 yard field goal. The kick is"
            " blocked by Koo.",
            None,
        ),
        (
            "Denver's K1 #3 Jason Elam kicks off to Miami's WR6 #88 Savion Williams.",
            None,
        ),
        # It does not count, or is kicked again. The down can be under the mouse pointer.
        (
            "Denver's K1 #3 Jason Elam kicks for the extra point. The kick is good."
            " The play is called back on the penalty against the offense.",
            None,
        ),
        (
            f"Denver's K1 #3 Jason Elam {GOOD} The p1ay is\nca11ed back on the"
            " pena1ty. Fourth and ?? to go.",
            None,
        ),
        # Whose kick it was is not clear.
        (f"#3 Jason Elam {GOOD}", None),
        # A good kick of no known kind.
        ("Denver's K1 #3 Jason Elam tries. The kick is good.", None),
        ("", None),
    ],
)
def test_finds_a_good_kick_in_a_text(text, expected):
    assert find_kick(text) == expected


def test_a_good_kick_is_told_by_the_first_letters(letters, frame):
    letters.says[720] = f"Denver's K1 #3 Jason Elam {GOOD}"
    assert look(frame("results_field_goal"), WHOLE) == Kick(3, "Denver")
    assert letters.asked == [720]


@pytest.mark.parametrize("down", ["First and 20", "Second and 10"])
def test_what_does_not_go_with_a_new_first_down_is_not_told(letters, frame, down):
    """It always has 10 yards or goal to go."""
    letters.says = dict.fromkeys(SETS, f"First down, Denver! {down} to go.")
    assert find_down(letters.says[720]) is not None
    assert look(frame("results_kickoff"), WHOLE) is None


def test_a_text_that_gets_clear_is_read_again(letters, frame):
    """One other digit changes the whole text by far less than another name does."""
    reader, image = ResultsReader(), frame("results_called_back")
    letters.says = dict.fromkeys(SETS, "Fourth and 28 to go.")
    assert look(image, WHOLE, reader) == NewDown(4, 28)
    # A spot as large as a digit, in the game's pixels at 300, 60.
    changed = image.copy()
    place = WHOLE.in_game_pixels()
    left, top = (
        round(place.left + 300 * place.scale),
        round(place.top + 60 * place.scale),
    )
    changed[top : top + 8, left : left + 7] ^= 64
    letters.says = dict.fromkeys(SETS, "Fourth and 20 to go.")
    assert look(changed, WHOLE, reader) == NewDown(4, 20)
    # A picture that is a bit brighter or darker all over is the same text.
    assert reader.look(np.minimum(changed, 245) + 5, WHOLE) is None
