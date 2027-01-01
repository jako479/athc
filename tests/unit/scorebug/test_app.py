"""When the overlay shows and hides."""

import dataclasses
import re
from collections.abc import Iterator
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

from athc.errors import AthcError, ConfigFileError, LeagueError
from athc.log import log_path
from athc.scorebug import app, bar_overlay, keys, messages, scorebug, windows
from athc.scorebug.bar_overlay import BarOverlay
from athc.scorebug.bars import draw_layers
from athc.scorebug.display import INJURY_LEFT, Cover, Display, Record
from athc.scorebug.league import LeagueRecords, TeamName
from athc.scorebug.look import STYLES, Look, load_look
from athc.scorebug.notice import Notice
from athc.scorebug.overlay import Overlay
from athc.scorebug.picture import ABOVE, ON, UNDER, Picture
from athc.scorebug.scorebug import (
    FADE_FOR,
    NOTICE_FOR,
    Scorebug,
    is_leagues_turn,
)
from athc.scorebug.sheet import NOTICE as NOTICE_LAYER
from athc.scorebug.sheet import SCORE as SCORE_LAYER
from athc.scorebug.sheet import find_area
from athc.scorebug.sources import GAME
from athc.scorebug.video.own_window import PROGRAM
from athc.scorebug.video.watcher import Watcher
from athc.scorebug.windows import Rect
from tests.conftest import athc_toml
from tests.unit.scorebug.conftest import (
    CLIP_FRAME,
    CLIP_PLACES,
    KnownPlaces,
    start_window,
)

SCORE = Display("Denver", 7, "Minnesota", 0)
LGE_DATA = Path(__file__).parents[1] / "fbpro98_lge" / "data"
# The real one, which the tests do not use otherwise.
OPEN_ROOT = app.open_root


@pytest.fixture(autouse=True)
def no_other_scorebug(monkeypatch):
    """Never mind one that the user runs right now."""
    monkeypatch.setattr(windows, "claim", lambda _: True)


# Seconds that a third down stands alone on the overlay of these tests: other than on any
# real one.
ALONE_FOR = 0.93


class FakeOverlay:
    visible = False
    middle = 330, 448
    cut_at = None
    opacity = None
    is_closed = False
    handle = 7001
    alone_for = ALONE_FOR
    # Whether the animation of a new down runs.
    is_changing = False
    # What it last showed, and the rectangle it says that this takes.
    display = None
    rectangle = Rect(10, 420, 640, 56)
    # Where it is, and where it was each time it was shown.
    edge = ON

    def __init__(self, *choice, sheet=None):
        self.choices = [choice]
        self.sheet = sheet
        self.measured = []
        self.places = []

    def change(self, *choice):
        self.choices.append(choice)
        self.edge = choice[-1]

    def move_to(self, edge):
        self.edge = edge

    def needs(self, window, picture, edge):
        """Return 300 x 50 pixels right beside the picture."""
        line = round(window.top + picture.find_edge(edge))
        return Rect(100, line - 50 if edge == ABOVE else line, 300, 50)

    def body_area(self, *how):
        self.measured.append(how)
        return self.rectangle

    def show(self, display, _window, _picture, cut_at=None, opacity=1.0):
        self.visible = True
        self.display = display
        self.cut_at = cut_at
        self.opacity = opacity
        self.places.append(self.edge)

    def hide(self):
        self.visible = False

    def close(self):
        self.visible = False
        self.is_closed = True


class FakeSheet:
    """In place of the one window that everything is drawn in."""

    handle = 7000

    def __init__(self, parent=None, on_put=None):
        self.parent = parent
        self.area = None
        # How often it was painted.
        self.painted = 0
        self.is_closed = False
        self.on_put = on_put
        # What each layer was last told to show, None for nothing, and every picture
        # that any of them was told to show, in order.
        self.drawn = {}
        self.draws = []

    def put(self, area):
        if area == self.area:
            return
        self.area = area
        if self.on_put is not None:
            self.on_put(area)

    def draw(self, layer, picture, left=0, top=0, opacity=1.0):
        self.drawn[layer] = None if picture is None else (picture, left, top, opacity)
        self.draws.append((layer, picture))

    def paint(self):
        self.painted += 1

    def close(self):
        self.is_closed = True


class FakeNotice:
    visible = False
    handle = 7002

    def __init__(self, sheet=None):
        self.sheet = sheet
        self.shown = []

    def show(self, *call):
        self.visible = True
        self.shown.append(call)

    def hide(self):
        self.visible = False

    def close(self):
        self.visible = False


class FakeGame:
    """A game, with only what the league file said of it."""

    league_asked = None
    league_records = None


class FakeWatcher:
    def __init__(self):
        self.closed = SimpleNamespace(is_set=lambda: self.is_closed)
        self.is_closed = False
        self.picture = Picture(0, 0, 1)
        self.display = SCORE
        self.paused = False
        self.lost = False
        self.in_the_way = False
        # Which score screen is up, if any.
        self.scoreboard = Cover.NOTHING
        # Whether halftime, the results or a coin toss is up.
        self.may_be_old = False
        self.after_snap = False
        self.report_up = False
        self.injury_up = False
        self.has_record = False
        self.new_games = 0
        self.game = FakeGame()
        self.in_front = None
        # In how many seconds something changes by itself.
        self.due = None

    def next_change(self):
        return self.due

    @property
    def cover(self):
        return Cover.SCREEN if self.in_the_way else self.scoreboard

    def set_in_front(self, in_front):
        self.in_front = in_front

    def start(self, handle):
        pass

    def stop(self):
        pass

    def new_game(self, game=None):
        self.new_games += 1
        self.game = game or FakeGame()


class FakeOwnWatcher(FakeWatcher):
    """In place of the watcher of the game's own window, whose place the window tells."""

    def __init__(self, handle, find_window):
        super().__init__()
        self.handle, self.find_window = handle, find_window
        # Not in full screen, and not on the small screen.
        self.beside_allowed = True
        self.looked_at = []

    def look_at_window(self, always=False):
        self.looked_at.append(always)


@pytest.fixture
def desktop(monkeypatch, tmp_path):
    """One YouTube window, whose state each test changes."""
    desktop = SimpleNamespace(
        title="Game - YouTube", rect=Rect(0, 0, 800, 600), uncovered=True
    )
    # The windows, the one used last first. Only the first one's title changes.
    desktop.windows = [1]
    desktop.front = 1
    desktop.titles = {}
    # The window in front of a covered one, and whether Windows or its program hides
    # ours.
    desktop.over = 5
    desktop.programs = {5: "chrome.exe"}
    desktop.cloaked = False
    desktop.visible = True
    # Those of single windows, where they are not as for all.
    desktop.rects = {}
    desktop.covered = set()
    monkeypatch.setattr(app, "open_root", SimpleNamespace)
    monkeypatch.setattr(windows, "on_terminal_closed", lambda _: None)
    monkeypatch.setattr(scorebug, "Overlay", FakeOverlay)
    monkeypatch.setattr(scorebug, "BarOverlay", FakeOverlay)
    monkeypatch.setattr(scorebug, "Notice", FakeNotice)
    monkeypatch.setattr(scorebug, "Sheet", FakeSheet)
    # Whatever hides or shows does so at once, but for the tests of just that.
    monkeypatch.setattr(scorebug, "FADE_FOR", 0)
    # Never the user's own.
    monkeypatch.setattr(app, "folder", lambda: tmp_path)
    desktop.settings_file = tmp_path / app.FILE_NAME
    monkeypatch.setattr(scorebug, "Watcher", FakeWatcher)
    monkeypatch.setattr(scorebug, "OwnWindowWatcher", FakeOwnWatcher)
    monkeypatch.setattr(windows, "list_windows", lambda: list(desktop.windows))
    monkeypatch.setattr(
        windows, "get_title", lambda handle: desktop.titles.get(handle, desktop.title)
    )
    monkeypatch.setattr(
        windows, "get_program", lambda handle: desktop.programs.get(handle, "")
    )
    # Where each window is comes from Windows' events, and is never asked for.
    monkeypatch.setattr(
        app,
        "WindowEvents",
        lambda: KnownPlaces(lambda handle: desktop.rects.get(handle, desktop.rect)),
    )

    def never(_):
        raise AssertionError("asked Windows where a window is")

    monkeypatch.setattr(windows, "get_rect", never)
    # Two windows of one browser have the same process.
    monkeypatch.setattr(windows, "get_process", lambda _: 35988)
    monkeypatch.setattr(windows, "is_open", lambda handle: handle in desktop.windows)

    def is_clear(handle, *_):
        return desktop.uncovered and handle not in desktop.covered

    monkeypatch.setattr(windows, "is_uncovered", is_clear)
    monkeypatch.setattr(windows, "is_clear", is_clear)
    monkeypatch.setattr(windows, "is_free", is_clear)
    monkeypatch.setattr(windows, "find_window_over", lambda *_: desktop.over)
    monkeypatch.setattr(windows, "is_cloaked", lambda _: desktop.cloaked)
    monkeypatch.setattr(windows, "is_visible", lambda _: desktop.visible)
    # The screens without their taskbars. There is room on every side, unless a test
    # says otherwise.
    desktop.screens = [Rect(-1000, -1000, 4000, 4000)]
    monkeypatch.setattr(windows, "list_work_areas", lambda: desktop.screens)
    # Which of our windows had to be above which other one.
    desktop.kept_above = []
    monkeypatch.setattr(
        windows, "keep_above", lambda *both: desktop.kept_above.append(both)
    )
    monkeypatch.setattr(windows, "is_in_front", lambda handle: handle == desktop.front)
    monkeypatch.setattr(windows, "is_active", lambda handle: handle == desktop.front)
    return desktop


def one(running, handle=1) -> Any:
    """Return the scorebug of a window, whose parts are stand-ins."""
    return running.scorebugs[handle]


def told(said) -> str:
    """Return all that was said as one text: a line each, as the run log has them."""
    return "".join(f"{line}\n" for line in said.lines)


class FakeRoot:
    """In place of Tk: the timers that are set, which only go off when a test says so."""

    # What a test has happen in them.
    mainloop: Any = None
    quit: Any = None

    def __init__(self):
        # What each one calls and after how many milliseconds, by its name.
        self.timers = {}
        self.count = 0
        self.bound = []

    def after(self, delay, do):
        self.count += 1
        name = f"after#{self.count}"
        self.timers[name] = delay, do
        return name

    def after_cancel(self, name):
        self.timers.pop(name, None)

    def bind(self, event, _):
        self.bound.append(event)

    def winfo_id(self):
        return 1

    @property
    def planned(self) -> dict:
        """After how many milliseconds each method is called."""
        found = {do.__name__: delay for delay, do in self.timers.values()}
        assert len(found) == len(self.timers), "two timers for the same"
        return found

    def go_off(self, method):
        """Let the timer go off that calls this method."""
        [name] = [name for name, (_, do) in self.timers.items() if do == method]
        del self.timers[name]
        method()


class FakeWakeups:
    """In place of what wakes the app: how many steps come each second, 0 for none."""

    def __init__(self):
        self.rate = 0

    def wake(self):
        pass

    def run_steps(self, rate):
        self.rate = rate

    def stop_steps(self):
        self.rate = 0


def with_timers(running) -> FakeRoot:
    """Let the app set its timers and run its steps, which a test lets go off."""
    running.root, running.wakeups = FakeRoot(), FakeWakeups()
    return running.root


@pytest.fixture
def running(desktop):
    running = app.App()
    running._follow()
    running._follow()
    assert one(running).overlay.visible
    return running


@pytest.mark.parametrize(
    ("title", "teams"),
    [
        ("Game - YouTube", ("redskins", "eagles")),
        ("49W16 Dolphins@Chargers - YouTube", ("dolphins", "chargers")),
    ],
)
def test_teams_of_the_stadium_screen_show_where_the_title_names_none(
    desktop, running, monkeypatch, title, teams
):
    shown = []
    monkeypatch.setattr(
        one(running).overlay, "show", lambda *call: shown.append(call[0])
    )
    one(running).watcher.display = dataclasses.replace(
        SCORE, away_nickname="redskins", home_nickname="eagles"
    )
    desktop.title = title
    running._follow()
    assert (shown[0].away_nickname, shown[0].home_nickname) == teams


@pytest.mark.parametrize(
    ("now", "league"),
    [(3.99, True), (4, False), (7.99, False), (8, True)],
)
def test_the_league_and_the_week_take_turns_of_four_seconds(now, league):
    assert is_leagues_turn(now) is league


def test_overlay_gets_whose_turn_it_is(desktop, running, monkeypatch, clock):
    shown = []
    monkeypatch.setattr(
        one(running).overlay, "show", lambda *call: shown.append(call[0])
    )
    desktop.title = "49W16 Dolphins@Chargers - YouTube"
    for now in (1000.0, 1004.0):
        clock.now = now
        running._follow()
    assert [each.shows_league for each in shown] == [True, False]
    assert [each.week for each in shown] == [16, 16]


def press(running, monkeypatch, *actions):
    pressed = SimpleNamespace(pressed=lambda: list(actions))
    monkeypatch.setattr(running, "shortcuts", pressed)
    running._obey_shortcuts()
    running._follow()


def test_shortcuts_switch_the_style(desktop, running, monkeypatch):
    text = one(running).overlay
    press(running, monkeypatch, keys.NEXT_STYLE)
    bar = one(running).overlay
    assert one(running).look.style == "cbs"
    assert bar is not text
    assert bar.visible
    assert not text.visible
    # The next bar is shown in the same window.
    press(running, monkeypatch, keys.NEXT_STYLE)
    assert one(running).overlay is bar
    assert bar.choices[-1] == ("fox", "helmet", 1.0, ON)
    assert load_look(desktop.settings_file).style == "fox"


def test_shortcuts_hide_the_score_after_the_last_style(running, monkeypatch):
    one(running).look.style = STYLES[-1]
    press(running, monkeypatch, keys.NEXT_STYLE)
    assert not one(running).overlay.visible
    # The size stays as it is while there is nothing to see.
    press(running, monkeypatch, keys.SMALLER)
    assert not one(running).overlay.visible
    assert one(running).look.size == 100
    press(running, monkeypatch, keys.NEXT_STYLE)
    assert one(running).overlay.visible
    assert one(running).look.style == STYLES[0]


def test_shortcuts_change_the_size(desktop, running, monkeypatch):
    press(running, monkeypatch, keys.SMALLER, keys.SMALLER, keys.BIGGER)
    # Down to a quarter at 0.
    assert one(running).overlay.choices[-1] == (pytest.approx(0.985), ON)
    assert load_look(desktop.settings_file).size == 98
    press(running, monkeypatch, keys.NORMAL)
    assert one(running).overlay.choices[-1] == (1.0, ON)


def test_the_score_goes_where_the_shortcut_says(running, monkeypatch):
    text = one(running).overlay
    for place in (UNDER, ABOVE, ON, UNDER):
        press(running, monkeypatch, keys.POSITION)
        assert text.places[-1] == place
    # The next style is there too.
    press(running, monkeypatch, keys.NEXT_STYLE)
    bar = one(running).overlay
    assert bar is not text
    assert bar.places == [UNDER]
    press(running, monkeypatch, keys.SMALLER)
    assert bar.places == [UNDER, UNDER]
    press(running, monkeypatch, keys.NORMAL)
    assert bar.places[-1] == ON


# Where the window is for the tests of the room beside the picture, which then starts
# at 121 on the screen and ends at 580. The score bug is 300 x 50 there, from the
# column 100 on.
ROOMY = Rect(0, 100, 800, 600)
# The screens without their taskbars: one row short of the room for it under the
# picture.
WITHOUT_ROOM = [Rect(0, 0, 1920, 629)]


@pytest.mark.parametrize(
    ("place", "screen", "expected"),
    [
        # With room to the pixel, and with one pixel less.
        (UNDER, Rect(0, 300, 1920, 330), UNDER),
        (UNDER, Rect(0, 0, 1920, 629), ON),
    ],
)
def test_without_enough_room_it_is_on_the_picture(
    desktop, running, place, screen, expected
):
    desktop.rect = ROOMY
    one(running).look.edge = place
    running._follow()
    assert one(running).overlay.edge == place
    desktop.screens = [screen]
    running._follow()
    assert one(running).overlay.visible
    assert one(running).overlay.places[-1] == expected
    # The choice stays, and counts again as soon as there is room.
    assert one(running).look.edge == place
    desktop.screens = [Rect(0, 0, 1920, 1080)]
    running._follow()
    assert one(running).overlay.places[-1] == place


NO_ROOM_ABOVE, NO_ROOM_UNDER = "No room above the picture", "No room under the picture"


@pytest.mark.parametrize(
    ("presses", "place", "said", "then"),
    [(1, UNDER, NO_ROOM_UNDER, NO_ROOM_ABOVE)],
)
def test_a_press_without_room_says_so_for_a_second(
    desktop, running, monkeypatch, clock, presses, place, said, then
):
    desktop.rect, desktop.screens = ROOMY, [Rect(0, 100, 1920, 500)]
    press(running, monkeypatch, *[keys.POSITION] * presses)
    assert says(running) == said
    assert one(running).overlay.places[-1] == ON
    assert load_look(desktop.settings_file).edge == place
    clock.now += 0.99
    running._follow()
    assert says(running) == said
    clock.now += 0.01
    running._follow()
    assert says(running) == ""
    # The next press goes by the next place.
    press(running, monkeypatch, keys.POSITION)
    assert says(running) == then


@pytest.mark.parametrize("presses", [1])
def test_says_nothing_of_the_room_with_room_or_without_a_press(
    desktop, running, monkeypatch, clock, presses
):
    desktop.rect = ROOMY
    press(running, monkeypatch, *[keys.POSITION] * presses)
    assert says(running) == ""
    desktop.screens = [Rect(0, 100, 1920, 500)]
    running._follow()
    assert one(running).overlay.places[-1] == ON
    assert says(running) == ""
    # Nor does another key, and nor does the way back to the picture.
    press(running, monkeypatch, keys.BIGGER)
    press(running, monkeypatch, *[keys.POSITION] * (3 - presses))
    assert one(running).look.edge == ON
    assert says(running) == ""


def test_a_press_goes_by_the_room_of_the_new_style_and_size(
    desktop, running, monkeypatch, clock
):
    desktop.rect, desktop.screens = ROOMY, WITHOUT_ROOM
    # Only this one needs less.
    monkeypatch.setattr(
        scorebug,
        "BarOverlay",
        type("Flat", (FakeOverlay,), {"needs": lambda *_: Rect(100, 580, 300, 49)}),
    )
    press(running, monkeypatch, keys.POSITION, keys.NEXT_STYLE)
    assert says(running) == ""
    assert one(running).overlay.places[-1] == UNDER


def test_shortcuts_change_the_logos(desktop, running, monkeypatch):
    # Plain text has none.
    press(running, monkeypatch, keys.NEXT_LOGO)
    assert one(running).look.logos == "helmet"
    press(running, monkeypatch, keys.NEXT_STYLE, keys.NEXT_LOGO)
    assert one(running).overlay.choices[-1] == ("cbs", "classic", 1.0, ON)
    assert load_look(desktop.settings_file).logos == "classic"


def test_shortcuts_turn_hiding_at_the_snap_on_and_off(desktop, running, monkeypatch):
    one(running).watcher.after_snap = True
    running._follow()
    assert one(running).overlay.visible
    press(running, monkeypatch, keys.HIDE_AT_SNAP)
    assert not one(running).overlay.visible
    assert load_look(desktop.settings_file).hide_at_snap
    one(running).watcher.after_snap = False
    running._follow()
    assert one(running).overlay.visible
    one(running).watcher.after_snap = True
    press(running, monkeypatch, keys.HIDE_AT_SNAP)
    assert one(running).overlay.visible
    assert not load_look(desktop.settings_file).hide_at_snap


def test_tells_what_the_shortcuts_are(desktop, running, said):
    text = '[shortcuts]\nnext_style = "Ctrl+Alt+F9"\n'
    desktop.settings_file.write_text(text, encoding="utf-8")
    running._start_shortcuts()
    running.shortcuts.stop()
    told = "".join(f"{line}\n" for line in said.of("INFO"))
    assert "Ctrl+Alt+F9" in told
    assert all(text in told for text in keys.WHAT_THEY_DO.values())
    assert "  Ctrl+Alt+V        Cycle through vertical positions\n" in told
    assert "  Ctrl+Alt+T        Set transparency over the scoreboard\n" in told
    assert "Press Ctrl+C in this window to stop." in told
    assert str(desktop.settings_file) in told


def test_a_bad_settings_file_ends_the_start(desktop, running, said):
    text = '[shortcuts]\nlouder = "Ctrl+L"\nbigger = "abc"\n'
    desktop.settings_file.write_text(text, encoding="utf-8")
    with pytest.raises(ConfigFileError) as caught:
        running._start_shortcuts()
    assert str(caught.value) == (
        f"{desktop.settings_file}: Unknown key 'louder' in section 'shortcuts'.\n"
        f"{desktop.settings_file}: Invalid 'bigger=abc' in section 'shortcuts'."
    )
    assert running.shortcuts is None
    assert said.lines == []


def test_warns_once_that_the_look_is_not_saved(desktop, running, monkeypatch, said):
    # The user may be in the middle of changing the file.
    desktop.settings_file.write_text("[shortcuts", encoding="utf-8")
    for _ in range(3):
        press(running, monkeypatch, keys.SMALLER)
    (warned,) = said.of("WARNING")
    start = f"Failed to save size: {desktop.settings_file}: Invalid TOML: "
    assert warned.startswith(start)
    # The reason ends the line.
    assert "saved" not in warned
    # It counts all the same, and the next one that can be saved is.
    assert one(running).look.size == 94
    desktop.settings_file.write_text("[shortcuts]\n", encoding="utf-8")
    press(running, monkeypatch, keys.SMALLER)
    assert load_look(desktop.settings_file).size == 92
    desktop.settings_file.write_text("[shortcuts", encoding="utf-8")
    press(running, monkeypatch, keys.SMALLER)
    assert len(said.of("WARNING")) == 2


@pytest.mark.parametrize(
    ("actions", "what"),
    [
        # Pressed in the same moment.
        ([keys.NEXT_STYLE, keys.BIGGER], "style and size"),
        ([keys.BIGGER, keys.BIGGER], "size"),
        ([keys.NEXT_STYLE, keys.BIGGER, keys.POSITION], "style, size and position"),
    ],
)
def test_the_warning_names_what_was_being_changed(
    desktop, running, monkeypatch, said, actions, what
):
    look = one(running).look
    # So that each shortcut changes something: a bar has logos, and this is no usual size.
    look.style, look.size = "cbs", 94
    desktop.settings_file.write_text("[shortcuts", encoding="utf-8")
    press(running, monkeypatch, *actions)
    (warned,) = said.of("WARNING")
    start = f"Failed to save {what}: {desktop.settings_file}: Invalid TOML: "
    assert warned.startswith(start)


def test_tells_which_shortcuts_another_program_has(running, monkeypatch, said):
    shortcuts = SimpleNamespace(start=lambda: None, taken=["Ctrl+Alt+S"])
    monkeypatch.setattr(app.keys, "Shortcuts", lambda _: shortcuts)
    running._start_shortcuts()
    assert said.of("WARNING") == [
        "Failed to register shortcut Ctrl+Alt+S: It is already in use."
    ]


def test_is_cut_off_at_an_injury_message_only_on_the_picture(running, monkeypatch):
    assert one(running).overlay.cut_at is None
    one(running).watcher.injury_up = True
    running._follow()
    assert one(running).overlay.visible
    assert one(running).overlay.cut_at == INJURY_LEFT
    for _ in (UNDER, ABOVE):
        press(running, monkeypatch, keys.POSITION)
        assert one(running).overlay.visible
        assert one(running).overlay.cut_at is None
    press(running, monkeypatch, keys.POSITION)
    assert one(running).overlay.cut_at == INJURY_LEFT
    # No timer: it is whole again as soon as the message is gone.
    one(running).watcher.injury_up = False
    running._follow()
    assert one(running).overlay.visible
    assert one(running).overlay.cut_at is None


@pytest.fixture
def clock(monkeypatch):
    """The time, which only goes on when a test says so."""
    clock = SimpleNamespace(now=1000.0)
    for module in (app, scorebug):
        monkeypatch.setattr(
            module, "time", SimpleNamespace(monotonic=lambda: clock.now)
        )
    return clock


@pytest.mark.parametrize(
    ("key", "texts"),
    [
        (
            keys.HIDE_AT_SNAP,
            ["Hidden during gameplay", "Visible during gameplay"],
        ),
    ],
)
def test_says_what_changed_over_the_game(
    desktop, running, monkeypatch, clock, key, texts
):
    for text in texts:
        press(running, monkeypatch, key)
        assert one(running).notice.visible
        said = (text, desktop.rect, one(running).watcher.picture)
        assert one(running).notice.shown[-1] == said


@pytest.mark.parametrize("change", [{"rect": None}], ids=["minimized"])
def test_a_notice_hides_while_the_video_is_out_of_sight(
    desktop, running, monkeypatch, clock, change
):
    press(running, monkeypatch, keys.HIDE_AT_SNAP)
    notice = one(running).notice
    vars(desktop).update(change)
    running._follow()
    assert not notice.visible


def test_a_notice_hides_without_the_picture(running, monkeypatch, clock):
    press(running, monkeypatch, keys.HIDE_AT_SNAP)
    one(running).watcher.lost = True
    running._follow()
    assert not one(running).notice.visible
    # It is back with the picture, for the rest of its time.
    one(running).watcher.lost = False
    running._follow()
    assert one(running).notice.visible


def seen(running, *covers) -> list[float]:
    """Show each of these for a tick; return how solid the score was, 0 if hidden."""
    percents = []
    for cover in covers:
        one(running).watcher.scoreboard = cover
        running._follow()
        overlay = one(running).overlay
        percents.append(round(100 * overlay.opacity) if overlay.visible else 0)
    return percents


FIELD, BOARD = Cover.NOTHING, Cover.SCOREBOARD


def test_a_scoreboard_read_in_between_never_shows_it_solid(running, monkeypatch):
    # The scoreboard is read on another thread, right after the first question here.
    asked = []

    class Reading(FakeWatcher):
        def __getattribute__(self, name):
            if name not in ("after_snap", "cover"):
                return super().__getattribute__(name)
            asked.append(name)
            is_read = len(asked) > 1
            if name == "cover":
                return BOARD if is_read else FIELD
            return not is_read

    one(running).look.transparency = 40
    one(running).look.hide_at_snap = True
    monkeypatch.setattr(one(running), "watcher", Reading())
    one(running).watcher.video = "Game"
    asked.clear()
    running._follow()
    assert not one(running).overlay.visible
    running._follow()
    assert one(running).overlay.opacity == pytest.approx(0.6)


def test_the_transparency_shows_on_the_field_while_its_message_is_up(
    running, monkeypatch, clock
):
    press(running, monkeypatch, keys.TRANSPARENCY)
    assert one(running).overlay.opacity == pytest.approx(0.99)
    assert one(running).notice.shown[-1][0] == "Transparency: 1%"
    clock.now += NOTICE_FOR - 0.01
    assert seen(running, FIELD) == [99]
    assert one(running).notice.visible
    clock.now += 0.01
    assert seen(running, FIELD) == [100]
    assert not one(running).notice.visible


def test_held_down_the_number_changes_along(running, monkeypatch, clock):
    press(running, monkeypatch, *[keys.TRANSPARENCY] * 3)
    assert one(running).overlay.opacity == pytest.approx(0.97)
    assert one(running).notice.shown[-1][0] == "Transparency: 3%"
    clock.now += NOTICE_FOR * 0.75
    press(running, monkeypatch, keys.TRANSPARENCY)
    assert one(running).notice.shown[-1][0] == "Transparency: 4%"
    # The time starts again.
    clock.now += NOTICE_FOR * 0.75
    assert seen(running, FIELD) == [96]


class RealWatcher(Watcher):
    """The real one, whose frames the test hands over."""

    def start(self, handle):
        pass


def play_clip(monkeypatch, frames, place, look) -> dict[int, tuple[int, int | None]]:
    """Play a clip in the window; return how solid the score was on every frame, in
    percent, and the play clock on it."""
    now, displays = [0.0], []
    monkeypatch.setattr(scorebug, "Watcher", RealWatcher)
    monkeypatch.setattr(app.time, "monotonic", lambda: now[0])
    running = app.App(look)
    running._follow()
    watcher = one(running).watcher
    assert watcher is not None
    watcher.take(np.zeros_like(next(iter(frames.values()))))
    watcher.picture = place
    show = one(running).overlay.show
    monkeypatch.setattr(
        one(running).overlay,
        "show",
        lambda display, *how: (displays.append(display), show(display, *how)),
    )
    seen = {}
    for number, frame in frames.items():
        now[0] = number * CLIP_FRAME
        watcher.take(frame)
        running._follow()
        overlay = one(running).overlay
        assert isinstance(overlay, FakeOverlay)
        solid = round(100 * (overlay.opacity or 0)) if overlay.visible else 0
        seen[number] = solid, displays[-1].play_clock if solid else None
    return seen


def stretches(seen: dict[int, tuple[int, int | None]]) -> list[tuple[int, int]]:
    """Return each frame from which the score was as solid, and how solid."""
    found: list[tuple[int, int]] = []
    for number, (solid, _) in seen.items():
        if not found or found[-1][1] != solid:
            found.append((number, solid))
    return found


# What shows on each frame of the clips is in `tests/unit/scorebug/data/clips/README.md`.
def test_shows_through_a_real_time_out(desktop, monkeypatch, clip):
    frames = {n: f for n, f in clip("time_out").items() if 32900 <= n < 33060}
    look = Look(transparency=40)
    seen = play_clip(monkeypatch, frames, CLIP_PLACES["time_out"], look)
    assert stretches(seen) == [
        (32900, 0),
        # The first score screen of the game: it was hidden before.
        (32912, 60),
        # The referee.
        (32954, 100),
        # The second score screen is up for 32 frames.
        (32997, 60),
        (33029, 100),
    ]
    assert [seen[n][1] for n in (32912, 32960, 32997, 33017)] == [40, 40, 90, 90]
    assert [seen[n][1] for n in (33018, 33028, 33029, 33050)] == [89, 89, 40, 39]


@pytest.mark.parametrize(
    ("hides", "expected"),
    [
        (False, [(36120, 0), (36127, 60), (36129, 100)]),
        # It is back with the report, although no score screen follows.
        (True, [(36120, 0), (36127, 60), (36129, 100), (36306, 0), (36395, 100)]),
    ],
)
def test_shows_where_a_real_score_screen_is_missing(
    desktop, monkeypatch, clip, hides, expected
):
    frames = {n: f for n, f in clip("no_scoreboard").items() if 36120 <= n < 36440}
    look = Look(transparency=40, hide_at_snap=hides)
    seen = play_clip(monkeypatch, frames, CLIP_PLACES["no_scoreboard"], look)
    assert stretches(seen) == expected
    if not hides:
        # The report, the black frames, and the field from its first frame on, whose
        # clock says 34.
        wanted = {36400: 40, 36416: 40, 36417: 34, 36427: 34, 36428: 34, 36438: 33}
        assert {number: seen[number][1] for number in wanted} == wanted


def test_the_message_can_end_in_the_middle_of_a_scoreboard(running, monkeypatch, clock):
    press(running, monkeypatch, *[keys.TRANSPARENCY] * 100)
    assert seen(running, FIELD, BOARD) == [0, 0]
    clock.now += NOTICE_FOR
    assert seen(running, BOARD, FIELD) == [0, 100]


def test_another_message_ends_the_try_at_once(running, monkeypatch, clock):
    press(running, monkeypatch, keys.TRANSPARENCY)
    assert one(running).overlay.opacity == pytest.approx(0.99)
    press(running, monkeypatch, keys.HIDE_AT_SNAP)
    assert one(running).overlay.opacity == 1.0
    assert one(running).notice.visible
    assert one(running).notice.shown[-1][0] == "Hidden during gameplay"


@pytest.mark.parametrize("state", [{"in_the_way": True}], ids=["halftime"])
def test_only_the_message_shows_where_the_score_is_hidden(
    running, monkeypatch, clock, state
):
    vars(one(running).watcher).update(state)
    press(running, monkeypatch, keys.TRANSPARENCY)
    assert not one(running).overlay.visible
    assert one(running).notice.visible
    assert one(running).notice.shown[-1][0] == "Transparency: 1%"


def test_the_transparency_is_kept_at_every_press(desktop, running, monkeypatch):
    for percent in (1, 2, 3):
        press(running, monkeypatch, keys.TRANSPARENCY)
        assert load_look(desktop.settings_file).transparency == percent
    again = app.App(load_look(desktop.settings_file))
    again._follow()
    assert seen(again, FIELD, BOARD) == [100, 97]


def test_run_starts_with_the_look_used_last(monkeypatch, tmp_path):
    file = tmp_path / app.FILE_NAME
    monkeypatch.setattr(app, "folder", lambda: tmp_path)
    started = []
    monkeypatch.setattr(windows, "use_real_pixels", lambda: None)
    monkeypatch.setattr(windows, "on_terminal_closed", lambda _: None)
    monkeypatch.setattr(app.App, "__init__", lambda self, *a: started.append(a))
    monkeypatch.setattr(app.App, "run", lambda self: None)
    app.run()
    # The last look comes back.
    last = Look("fox", 90, logos="classic")
    last.save(file)
    app.run()
    assert started == [(Look(),), (last,)]


@pytest.fixture
def run_only(monkeypatch, tmp_path):
    """The tool's start, without a window or the user's own files."""
    monkeypatch.setattr(app, "folder", lambda: tmp_path)
    monkeypatch.setattr(windows, "use_real_pixels", lambda: None)
    monkeypatch.setattr(app.App, "__init__", lambda self, *_: None)
    monkeypatch.setattr(windows, "on_terminal_closed", lambda _: None)


def test_run_says_that_the_terminal_was_closed(run_only, monkeypatch, said):
    told = []
    monkeypatch.setattr(windows, "on_terminal_closed", told.append)
    monkeypatch.setattr(app.App, "run", lambda _: told[0]())
    app.run(**said.callbacks)
    assert said.lines == ["INFO Its terminal was closed."]
    assert said.shown == []


def test_a_second_one_does_not_start(run_only, monkeypatch, said):
    taken = set()

    def claim(name):
        is_free = name not in taken
        taken.add(name)
        return is_free

    monkeypatch.setattr(windows, "claim", claim)
    ran = []
    monkeypatch.setattr(app.App, "run", lambda self: ran.append(self))
    app.run(**said.callbacks)
    assert len(ran) == 1
    with pytest.raises(AthcError) as caught:
        app.run(**said.callbacks)
    # Whoever runs it says so, and ends with athc's code for it.
    assert str(caught.value) == "Failed to start: athc scorebug is already running."
    assert len(ran) == 1
    assert said.lines == []
    # It is the standalone scorebug's name too, so the two never run together.
    assert taken == {"scorebug"}


def test_the_league_file_that_is_named_reaches_the_app(run_only, monkeypatch):
    ran = []
    monkeypatch.setattr(app.App, "run", lambda self: ran.append(self.league))
    file = LGE_DATA / "PNFL-after-super-bowl.lge"
    app.run(league_file=file)
    app.run()
    assert [each and each.file for each in ran] == [file, None]


@pytest.mark.parametrize("named", [{"league_file": Path("no.lge")}])
def test_a_league_that_cannot_be_read_ends_the_start(
    run_only, monkeypatch, said, named
):
    """First of all, so nothing was claimed or shown by then."""
    claimed = []
    monkeypatch.setattr(windows, "claim", claimed.append)
    with pytest.raises((FileNotFoundError, LeagueError)):
        app.run(**named, **said.callbacks)
    assert claimed == []
    assert said.lines == []


@pytest.mark.parametrize("ends", [RuntimeError("no screen")])
def test_nothing_is_said_once_run_has_ended(run_only, monkeypatch, said, ends):
    def run(_):
        messages.progress("Watching: Game")
        raise ends

    monkeypatch.setattr(app.App, "run", run)
    with pytest.raises(type(ends)):
        app.run(**said.callbacks)
    # A watcher's thread may still be at it.
    messages.progress("Score: Denver 7, Minnesota 0")
    messages.warn("Too late.")
    assert said.lines == ["INFO Watching: Game"]


def test_stops_everything_at_the_end(running, monkeypatch):
    done, planned, handlers = [], [], []

    def mainloop():
        done.append("ran")
        planned.append(running.root.planned)
        # The windows are followed for as long as it runs.
        assert running.events.is_running
        raise RuntimeError

    running.root = FakeRoot()
    running.root.mainloop, running.root.quit = mainloop, lambda: done.append("quit")
    running.wakeups = SimpleNamespace(
        start=lambda: done.append("wakeups start"),
        wake=lambda: None,
        stop=lambda: done.append("wakeups stop"),
    )
    shortcuts = SimpleNamespace(stop=lambda: done.append("shortcuts"))
    monkeypatch.setattr(
        running, "_start_shortcuts", lambda: setattr(running, "shortcuts", shortcuts)
    )
    monkeypatch.setattr(one(running).watcher, "stop", lambda: done.append("watcher"))
    monkeypatch.setattr(app.signal, "signal", lambda *call: handlers.append(call))
    with pytest.raises(RuntimeError):
        running.run()
    assert planned == [{"_back_up": 0}]
    # The news ends first, as it would find windows that are closed.
    assert done == ["wakeups start", "ran", "wakeups stop", "shortcuts", "watcher"]
    assert not running.events.is_running
    # Ctrl+C ends the main loop.
    (number, handler), *_ = handlers
    assert number == app.signal.SIGINT
    handler(number, None)
    assert done[-1] == "quit"


def test_ctrl_c_says_so_before_it_ends_the_main_loop(running, said):
    done = []
    running.root = SimpleNamespace(quit=lambda: done.append(list(said.lines)))
    running._stop(app.signal.SIGINT, None)
    assert done == [["INFO Ctrl+C pressed."]]


def test_all_news_wakes_the_app(running, monkeypatch):
    woken = []
    running.root = FakeRoot()
    running.root.mainloop = lambda: None
    running.wakeups = SimpleNamespace(
        start=lambda: None, wake=lambda: woken.append(1), stop=lambda: None
    )
    running.videos = SimpleNamespace(start=lambda: None, stop=lambda: None)

    class Shortcuts:
        taken = ()
        on_news: Any = None

        def __init__(self, _):
            pass

        def start(self):
            # One can be pressed from here on.
            self.on_news()

        def stop(self):
            pass

    monkeypatch.setattr(keys, "Shortcuts", Shortcuts)
    monkeypatch.setattr(app.signal, "signal", lambda *_: None)
    running.run()
    assert len(woken) == 1
    running.videos.on_news()
    running.events.on_news()
    assert len(woken) == 3


def test_a_new_watcher_wakes_the_app_from_its_start_on(desktop, monkeypatch):
    heard = []
    monkeypatch.setattr(
        FakeWatcher, "start", lambda self, _: heard.append(self.on_news)
    )
    started = app.App()
    started._follow()
    # Also one that takes the place of another.
    one(started).watcher.is_closed = True
    started._follow()
    assert heard == [started.wakeups.wake] * 2


@pytest.mark.parametrize("open_windows", [[1]])
def test_looks_at_everything_every_half_second(desktop, running, open_windows):
    root = with_timers(running)
    desktop.windows = open_windows
    looks = running.events.looks
    running._back_up()
    assert app.LOOK_EVERY == 500
    assert root.planned["_back_up"] == 500
    root.go_off(running._back_up)
    assert running.events.looks == looks + 2
    assert root.planned["_back_up"] == 500


def test_an_error_in_the_backup_leaves_the_next_one(running, monkeypatch, said):
    root = with_timers(running)

    def fail():
        raise OSError("no windows")

    monkeypatch.setattr(running, "_follow", fail)
    running._back_up()
    assert root.planned["_back_up"] == 500
    [line] = said.of("WARNING")
    assert line.endswith("Retrying in half a second.")


def test_news_reads_only_the_titles_that_are_new(desktop, running, monkeypatch):
    with_timers(running)
    looks = running.events.looks
    desktop.title = "Mail"
    running._on_news()
    assert one(running).overlay.visible
    # One of them closed by now.
    running.events.renamed = {1, 99}
    running._on_news()
    assert not one(running).overlay.visible
    # Everything is only looked at by the backup.
    assert running.events.looks == looks


@pytest.mark.parametrize(
    ("due", "delay"),
    [(0.6001, 601), (0.0, 1), (1.1, 1100)],
)
def test_the_next_change_has_a_timer(running, clock, due, delay):
    root = with_timers(running)
    clock.now = 1000.0
    one(running).watcher.due = due
    running._on_news()
    # Rounded up, as nothing would have changed yet before.
    assert root.planned["_on_news"] == delay


def test_the_timer_is_for_the_first_change_of_all(two_windows, running, clock):
    look_around(running)
    root = with_timers(running)
    one(running).watcher.due, one(running, 2).watcher.due = 2.0, 0.7
    running._on_news()
    assert root.planned["_on_news"] == 700
    # Set anew at the next news, and it is always only one.
    one(running, 2).watcher.due = None
    running._on_news()
    assert root.planned["_on_news"] == 2000
    # When it goes off, all is updated and the next one is set.
    one(running).watcher.display = Display("Denver", 14, "Minnesota", 0)
    one(running).watcher.due = 0.7
    clock.now += 2
    root.go_off(running._on_news)
    assert one(running).overlay.display.away_points == 14
    assert root.planned["_on_news"] == 700


def test_with_nothing_due_there_is_no_timer(running, clock):
    root = with_timers(running)
    one(running).watcher.due = 0.7
    running._on_news()
    assert "_on_news" in root.planned
    one(running).watcher.display = None
    running._on_news()
    assert "_on_news" not in root.planned


def test_looks_for_covering_windows_only_with_a_game(running, clock):
    root = with_timers(running)
    running._on_news()
    assert app.COVER_EVERY == 100
    assert root.planned["_look_over"] == 100
    # It is not put off by news in the meantime.
    timer = running._cover_timer
    running._on_news()
    assert running._cover_timer == timer
    root.go_off(running._look_over)
    assert root.planned["_look_over"] == 100
    one(running).watcher.picture = None
    running._on_news()
    assert "_look_over" not in root.planned
    one(running).watcher.picture = Picture(0, 0, 1)
    running._on_news()
    assert root.planned["_look_over"] == 100


def test_a_window_in_front_hides_only_its_own(two_windows, running, clock):
    look_around(running)
    root = with_timers(running)
    running._on_news()
    painted = one(running).sheet.painted, one(running, 2).sheet.painted
    two_windows.covered.add(2)
    root.go_off(running._look_over)
    assert one(running).overlay.visible
    assert not one(running, 2).overlay.visible
    # The other one was not even updated.
    now = one(running).sheet.painted, one(running, 2).sheet.painted
    assert now == (painted[0], painted[1] + 1)
    two_windows.covered.clear()
    root.go_off(running._look_over)
    assert one(running, 2).overlay.visible


def test_steps_run_as_long_as_something_fades(fading, monkeypatch, clock):
    monkeypatch.setattr(windows, "get_refresh_rate", lambda *_: 144)
    with_timers(fading)
    fading._on_news()
    assert fading.wakeups.rate == 0
    one(fading).watcher.in_the_way = True
    fading._on_news()
    assert fading.wakeups.rate == 144
    start, seen = clock.now, []
    while fading.wakeups.rate:
        clock.now += 1 / 144
        fading._on_step()
        seen.append(one(fading).overlay.opacity)
    assert clock.now - start == pytest.approx(FADE_FOR, abs=1 / 144)
    # A little less of it at each one.
    assert len(seen) == 36
    assert seen == sorted(seen, reverse=True)
    assert not one(fading).overlay.visible


def test_the_end_of_the_steps_brings_an_update(fading, monkeypatch, clock):
    # As a third down then starts to stand alone.
    root = with_timers(fading)
    watcher = one(fading).watcher
    see = partial(downs, one(fading), fading._on_news, watcher)
    see(down=2, to_go=7)
    watcher.in_the_way = True
    fades(fading, clock, 0, 1)
    watcher.in_the_way = False
    clock.now = 1000.5
    assert see(down=3, to_go=5) == "3rd Down"
    assert "_on_news" not in root.planned
    clock.now += FADE_FOR
    fading._on_step()
    assert fading.wakeups.rate == 0
    assert root.planned["_on_news"] == round(1000 * ALONE_FOR)


def test_steps_come_at_the_speed_of_the_fastest_monitor(
    two_windows, fading, monkeypatch, clock
):
    speeds, asked = iter([60, 144, 75]), []

    def tell(*point):
        asked.append(point)
        return next(speeds)

    monkeypatch.setattr(windows, "get_refresh_rate", tell)
    look_around(fading)
    first, second = one(fading), one(fading, 2)
    with_timers(fading)
    clock.now += 1
    fading._follow()
    clock.now += 1
    fading._on_news()
    assert fading.wakeups.rate == 0
    first.watcher.in_the_way = True
    fading._on_news()
    assert fading.wakeups.rate == 60
    clock.now += FADE_FOR / 2
    second.watcher.in_the_way = True
    fading._on_news()
    assert fading.wakeups.rate == 144
    # Asked once for each.
    fading._on_news()
    assert len(asked) == 2
    # The first one ends, and the other goes on.
    clock.now += FADE_FOR / 2
    fading._on_step()
    assert not first.overlay.visible
    assert second.overlay.visible
    assert fading.wakeups.rate == 144
    # A new one is asked about again, as its window may be on another monitor now.
    first.watcher.in_the_way = False
    clock.now += FADE_FOR / 2
    fading._on_step()
    assert fading.wakeups.rate == 0
    fading._on_news()
    assert fading.wakeups.rate == 75


def test_a_window_that_closes_while_it_moves_ends_the_steps(
    desktop, fading, clock, said
):
    with_timers(fading)
    one(fading).watcher.in_the_way = True
    fading._on_news()
    bug = fading.scorebugs.pop(1)
    bug.close()
    clock.now += 0.01
    fading._on_step()
    assert fading.wakeups.rate == 0
    # One more can still be on its way.
    fading._on_step()
    assert said.of("WARNING") == []


def test_a_step_that_fails_waits_for_the_next_update(
    two_windows, fading, monkeypatch, clock, log
):
    look_around(fading)
    clock.now += 1
    look_around(fading)
    with_timers(fading)
    first, second = one(fading), one(fading, 2)
    for each in (first, second):
        each.watcher.in_the_way = True
    fading._on_news()

    def fail():
        raise OSError("no step")

    monkeypatch.setattr(first, "step", fail)
    clock.now += FADE_FOR / 2
    fading._on_step()
    # The other one goes on.
    assert second.overlay.opacity == pytest.approx(0.5)
    assert fading.wakeups.rate == 60
    monkeypatch.setattr(first, "step", lambda: steps_done.append(1))
    steps_done = []
    fading._on_step()
    assert steps_done == []
    fading._on_news()
    fading._on_step()
    assert steps_done == [1]
    assert warnings(log) == ["[1, process 35988]"]


def test_an_error_in_a_look_leaves_the_others(two_windows, running, monkeypatch, log):
    look_around(running)
    root = with_timers(running)
    running._on_news()

    def fail(*_):
        raise OSError("no answer")

    monkeypatch.setattr(one(running), "look_over", fail)
    two_windows.covered.add(2)
    root.go_off(running._look_over)
    assert not one(running, 2).overlay.visible
    assert root.planned["_look_over"] == 100
    # And one that cannot tell when it changes next.
    monkeypatch.setattr(one(running), "next_change", fail)
    two_windows.covered.clear()
    one(running, 2).watcher.due = 0.7
    root.go_off(running._look_over)
    assert root.planned["_on_news"] == 700
    assert warnings(log) == ["[1, process 35988]"]


def test_tells_the_same_error_only_once(desktop, running, monkeypatch, said):
    with_timers(running)
    for text in ("one", "one", "two", ""):

        def fail(*_, text=text):
            raise OSError(text)

        monkeypatch.setattr(KnownPlaces, "find_rect", fail)
        running._back_up()
    end = f"See {log_path()} for details. Retrying in half a second."
    # Each says which window it is about, as every line about one does.
    assert said.of("WARNING") == [
        f"[1, process 35988] Unexpected OSError: one. {end}",
        f"[1, process 35988] Unexpected OSError: two. {end}",
        f"[1, process 35988] Unexpected OSError. {end}",
    ]
    # Each came while its error was handled, so the run log has its traceback.
    assert said.traced == said.of("WARNING")


def test_a_game_forgotten_on_the_main_menu_does_not_come_back(running):
    left = one(running).watcher.game
    one(running).watcher.is_closed = True
    running._follow()
    assert one(running).watcher.game is left
    # What the main menu does, and then the capture breaks off once more.
    vars(one(running).watcher).update(game=object(), display=None, is_closed=True)
    running._follow()
    assert one(running).watcher.game is not left


def test_a_window_that_cannot_be_watched_again_keeps_its_game(running, monkeypatch):
    def refuse(*_):
        raise OSError("no capture")

    left = one(running).watcher.game
    one(running).watcher.is_closed = True
    monkeypatch.setattr(FakeWatcher, "start", refuse)
    running._follow()
    assert running.games["Game"] is left


def test_going_back_to_a_video_brings_its_game_back(desktop, running):
    first = one(running).watcher.game
    desktop.title = "Next game - YouTube"
    running._follow()
    second = one(running).watcher.game
    assert second is not first
    desktop.title = "Game - YouTube"
    running._follow()
    assert one(running).watcher.game is first
    desktop.title = "Next game - YouTube"
    running._follow()
    assert one(running).watcher.game is second


def test_a_game_with_a_record_and_no_score_is_kept_too(desktop, running):
    """As between the stadium screen and the coin toss."""
    watcher = one(running).watcher
    first = watcher.game
    watcher.display, watcher.has_record = None, True
    desktop.title = "Next game - YouTube"
    running._follow()
    second = watcher.game
    assert second is not first
    # That one had neither, so there is nothing to keep of it.
    watcher.has_record = False
    desktop.title = "Game - YouTube"
    running._follow()
    assert watcher.game is first
    assert "Next game" not in running.games


# What the league file says, the same as the display has it, and what the stadium screen
# said.
IN_LEAGUE = Record(9, 2), Record(6, 5)
LEAGUES = "9-2", "6-5"
ON_SCREEN = "8-3", "5-6"


class FakeLeague:
    """In place of the league file: its answer, and what it was asked."""

    def __init__(self, answer=IN_LEAGUE):
        self.answer = answer
        self.asked = []

    def find_records(self, *about):
        self.asked.append(about)
        return self.answer


@pytest.fixture
def with_league(desktop):
    """Start the scorebug with a league, None for none, on a game whose stadium screen
    had other records."""

    def start(league, title="48W12 Cardinals@49ers - YouTube", on_screen=ON_SCREEN):
        desktop.title = title
        started = app.App()
        started.league = league
        started._follow()
        one(started).watcher.display = dataclasses.replace(
            SCORE, away_record=on_screen[0], home_record=on_screen[1]
        )
        started._follow()
        return started

    return start


def shown_records(running, handle=1) -> tuple[str, str]:
    display = one(running, handle).overlay.display
    return display.away_record, display.home_record


@pytest.mark.parametrize(
    ("league", "records"),
    [
        (FakeLeague(), LEAGUES),
        (FakeLeague(None), ON_SCREEN),
        (None, ON_SCREEN),
    ],
    ids=["the league's", "the league has no answer", "no league"],
)
def test_the_leagues_records_come_before_the_screens(with_league, league, records):
    assert shown_records(with_league(league)) == records


def test_the_league_gets_both_teams_and_what_the_title_tells(with_league):
    league = FakeLeague()
    with_league(league)
    away, home = TeamName("Denver", "cardinals"), TeamName("Minnesota", "49ers")
    assert league.asked == [(away, home, 48, 12)]


def test_the_league_is_asked_again_for_another_game(desktop, with_league):
    league = FakeLeague()
    started = with_league(league, "Game - YouTube")
    assert len(league.asked) == 1
    # Another game in the same window, as after the main menu.
    one(started).watcher.game = FakeGame()
    started._follow()
    assert len(league.asked) == 2
    # Another video.
    desktop.title = "Next game - YouTube"
    started._follow()
    assert len(league.asked) == 3
    # The stadium screen tells a nickname.
    watcher = one(started).watcher
    watcher.display = dataclasses.replace(watcher.display, away_nickname="broncos")
    started._follow()
    started._follow()
    assert len(league.asked) == 4
    assert league.asked[-1][0] == TeamName("Denver", "broncos")


def test_the_records_stay_when_the_league_file_gets_the_result(with_league):
    league = FakeLeague()
    started = with_league(league)
    league.answer = Record(10, 2), Record(6, 6)
    # Also while the score and everything else of the game goes on.
    one(started).watcher.display = Display("Denver", 14, "Minnesota", 0)
    started._follow()
    assert shown_records(started) == LEAGUES


SHORTCUTS_TOLD = "Press Ctrl+C in this window to stop."


@pytest.mark.parametrize("settings", ["a league", "no league", "named"])
def test_says_at_the_start_where_the_records_come_from(
    desktop, monkeypatch, said, tmp_path, write_config, make_league, settings
):
    line = "INFO Running without league file."
    if settings != "no league":
        write_config(athc_toml("PNFL"))
        make_league("PNFL", f"[league]\npath = '{tmp_path}'\n")
        line = f"INFO Using league file: {tmp_path / 'PNFL.lge'}"
    named = None
    if settings == "named":
        # It comes before the one in the settings, which are not read.
        named = LeagueRecords(tmp_path / "47" / "PNFL.lge")
        line = f"INFO Using league file: {named.file}"

    class Root(FakeRoot):
        def mainloop(self):
            self.timers.popitem()[1][1]()

    monkeypatch.setattr(app, "open_root", Root)
    monkeypatch.setattr(
        app.App, "_start_shortcuts", lambda _: messages.progress(SHORTCUTS_TOLD)
    )
    monkeypatch.setattr(app.signal, "signal", lambda *_: None)
    started = app.App()
    started.league = named
    started.run()
    assert said.lines[:2] == [f"INFO {SHORTCUTS_TOLD}", line]
    assert (started.league is not None) is (settings in ("a league", "named"))
    assert named is None or started.league is named
    # It runs all the same, and its scorebugs know the league.
    assert one(started).league is started.league
    assert "INFO [1, process 35988] Watching: Game" in said.lines


def look_around(running):
    running._follow()


@pytest.fixture
def two_windows(desktop, running):
    """Another YouTube window, which was used last."""
    desktop.titles[2] = "Next game - YouTube"
    desktop.windows = [2, 1]
    return desktop


@pytest.mark.parametrize("more", [0, 1])
def test_searches_only_a_few_windows_at_once(desktop, monkeypatch, more):
    monkeypatch.setattr(
        FakeWatcher, "start", lambda self, _: setattr(self, "picture", None)
    )
    desktop.windows = list(range(1, app.MOST_SEARCHED + 1 + more))
    started = app.App()
    started._follow()
    # The frontmost ones.
    assert list(started.scorebugs) == [1, 2, 3, 4]


def test_a_game_does_not_count_toward_the_windows_searched(game_desktop, monkeypatch):
    class Picky(FakeWatcher):
        def start(self, handle):
            if handle in (3, 4, 5, 6):
                self.picture = None

    monkeypatch.setattr(scorebug, "Watcher", Picky)
    game_desktop.titles = {n: f"Video {n} - YouTube" for n in range(2, 7)}
    game_desktop.windows = [2]
    started = app.App()
    started._follow()
    # Four without a game come up in front of it, and the game itself behind it.
    game_desktop.windows = [3, 4, 5, 6, 2, 1]
    look_around(started)
    assert sorted(started.scorebugs) == [1, 2, 3, 4, 5, 6]
    assert one(started).overlay.visible
    video = one(started, 2)
    assert video.overlay.visible
    assert not video.watcher.paused
    # One that loses its game is the fifth to search, and has to wait.
    video.watcher.lost = True
    look_around(started)
    assert video.watcher.paused
    assert not any(one(started, n).watcher.paused for n in (3, 4, 5, 6))
    game_desktop.windows = [3, 4, 5, 2, 1]
    look_around(started)
    assert not video.watcher.paused
    video.watcher.lost = False
    look_around(started)
    assert video.overlay.visible


def test_goes_on_without_a_window_that_cannot_be_watched(desktop, monkeypatch):
    tried = []

    class Refused(FakeWatcher):
        def start(self, handle):
            tried.append(handle)
            if handle == 2:
                raise OSError("no capture")

    monkeypatch.setattr(scorebug, "Watcher", Refused)
    desktop.windows = [2, 1]
    started = app.App()
    for _ in range(3):
        look_around(started)
    assert list(started.scorebugs) == [1]
    assert tried == [2, 1]


def test_two_windows_never_share_a_game(desktop, running):
    # Both the same video, seen before.
    running.games["Game"] = one(running).watcher.game
    desktop.windows = [2, 1]
    look_around(running)
    assert one(running, 2).watcher.game is not one(running).watcher.game


def test_closed_window_with_another_video_starts_over(desktop, running):
    old = one(running).watcher
    old.is_closed = True
    desktop.title = "Next game - YouTube"
    assert running._follow()
    assert one(running).watcher.game is not old.game


def test_logs_a_video_only_once_there_is_a_game_in_it(desktop, running, capsys, said):
    capsys.readouterr()
    # A channel's page, for example.
    desktop.title = "PNFL Network - YouTube"
    one(running).watcher.display = None
    running._follow()
    running._follow()
    assert "PNFL Network" not in told(said)
    desktop.title = "49W16 Jets@Dolphins - YouTube"
    running._follow()
    one(running).watcher.display = SCORE
    running._follow()
    running._follow()
    # Nothing is printed: these lines are only for the log.
    assert capsys.readouterr() == ("", "")
    text = told(said)
    assert text.count("Watching: 49W16 Jets@Dolphins\n") == 1
    assert text.index("Watching: 49W16") < text.index("Score: Denver 7")


def test_logs_each_score_once(desktop, running, said):
    one(running).watcher.display = Display("Denver", 14, "Minnesota", 0)
    running._follow()
    # The clock running is no news.
    one(running).watcher.display = Display("Denver", 14, "Minnesota", 0, 1, 500)
    running._follow()
    assert told(said).count("Denver 14") == 1


def test_tells_whether_the_games_window_is_in_front(desktop, running):
    # The game stands still while it is not.
    desktop.title = GAME
    running._follow()
    running._follow()
    assert one(running).watcher.in_front
    desktop.front = 99
    running._follow()
    assert not one(running).watcher.in_front
    # Also while its window is minimized, and so nowhere to be seen.
    desktop.front = 1
    running._follow()
    desktop.rect, desktop.front = None, 99
    running._follow()
    assert not one(running).watcher.in_front


def test_a_video_plays_on_behind_other_windows(desktop, running):
    desktop.front = 99
    running._follow()
    assert one(running).watcher.in_front


@pytest.fixture
def game_desktop(desktop):
    """The game itself, in the only window."""
    desktop.title = GAME
    desktop.programs[1] = PROGRAM
    return desktop


@pytest.fixture
def playing(game_desktop):
    playing = app.App()
    playing._follow()
    playing._follow()
    assert one(playing).overlay.visible
    return playing


def downs(scorebug, follow, source, **down) -> str:
    """Return what the overlay says of the down, once the source has this one."""
    if down:
        source.display = dataclasses.replace(source.display, **down)
    follow()
    return scorebug.overlay.display.down_text


def test_a_new_third_down_comes_alone_for_a_moment(playing, clock):
    see = partial(downs, one(playing), playing._follow, one(playing).watcher)
    assert see(down=2, to_go=7) == "2nd & 7"
    assert see(down=3, to_go=5) == "3rd Down"
    # The time starts with the new down, and the overlay tells how long it is.
    clock.now += ALONE_FOR - 0.01
    assert see() == "3rd Down"
    clock.now += 0.02
    assert see() == "3rd & 5"
    # The clocks change nothing.
    assert see(seconds_left=100, play_clock=30) == "3rd & 5"
    # With goal to go it is the same, and so it is for a third down played again.
    assert see(down=3, to_go=0) == "3rd Down"
    clock.now += ALONE_FOR + 0.01
    assert see() == "3rd & Goal"


@pytest.mark.parametrize(
    ("before", "after", "text"),
    [((1, 10), (2, 7), "2nd & 7")],
)
def test_every_other_down_comes_with_its_distance(playing, clock, before, after, text):
    see = partial(downs, one(playing), playing._follow, one(playing).watcher)
    see(down=before[0], to_go=before[1])
    assert see(down=after[0], to_go=after[1]) == text


def test_a_third_down_comes_alone_after_a_penalty_too(playing, clock):
    see = partial(downs, one(playing), playing._follow, one(playing).watcher)
    assert see(down=2, to_go=7) == "2nd & 7"
    # The down does not count while the flag is up.
    assert see(down=3, to_go=5, flag=True) == "FLAG"
    clock.now += 5
    assert see(flag=False) == "3rd Down"
    clock.now += ALONE_FOR + 0.01
    assert see() == "3rd & 5"


@pytest.fixture
def real_bar(playing, clock, monkeypatch) -> Iterator[BarOverlay]:
    """The real bar in place of the usual one, but nothing of it is painted."""
    monkeypatch.setattr(bar_overlay, "time", scorebug.time)
    bar = BarOverlay("cbs", "helmet", sheet=one(playing).sheet)
    one(playing).overlay = bar
    yield bar
    bar.close()


class Behind:
    """A worker that takes as long as a real one, on the clock of a test."""

    def __init__(self, clock) -> None:
        self.clock, self.free = clock, 0.0

    def submit(self, do, *how):
        now = self.clock.now
        result = do(*how)
        self.free = max(self.free, now) + self.clock.now - now
        self.clock.now = now
        return SimpleNamespace(
            done=partial(self.is_done, self.free),
            result=partial(self.wait, self.free, result),
            cancel=lambda: False,
        )

    def is_done(self, ready: float) -> bool:
        return self.clock.now >= ready

    def wait(self, ready: float, result):
        self.clock.now = max(self.clock.now, ready)
        return result


@pytest.mark.parametrize(
    ("style", "keeps_ball", "takes"),
    [
        ("cbs", True, 0),
        ("cbs", True, 0.04),
        ("fox", True, 0.04),
        ("nbc", True, 0.04),
        ("prime", True, 0.04),
        ("espn", True, 0.04),
        ("netflix", True, 0.04),
        ("world", True, 0.04),
        # Only these two have a box that goes over with the ball.
        ("fox", False, 0.04),
        ("nbc", False, 0.04),
    ],
)
def test_the_distance_can_be_read_within_a_second_and_a_half(
    playing, clock, real_bar, monkeypatch, style, keeps_ball, takes
):
    real_bar.change(style, "helmet", 1)
    real_bar.worker = Behind(clock)
    watcher = one(playing).watcher

    def draw(*how):
        clock.now += takes
        return draw_layers(*how)

    monkeypatch.setattr(bar_overlay, "draw_layers", draw)

    def follow(**down) -> bar_overlay._Run | None:
        """Go on by one step; return the change that is under way."""
        watcher.display = dataclasses.replace(watcher.display, **down)
        clock.now += 0.015
        playing._follow()
        return real_bar._run

    follow(down=2, to_go=7, away_has_ball=True)
    for _ in range(100):
        follow()
    first = follow(down=3, to_go=5, away_has_ball=keeps_ball)
    assert first is not None
    began, read = first.since, {}
    while clock.now < began + 4:
        run = follow(seconds_left=round(clock.now - 900))
        if run is not None and clock.now - run.since >= run.change.readable:
            read.setdefault(run.scene.after.down_text, clock.now - began)
    assert list(read) == ["3rd Down", "3rd & 5"]
    # Nor does it come sooner than it has to.
    # FOX's box takes a moment longer when it goes over to the other team.
    latest = 1.55 if style == "fox" and not keeps_ball else 1.53
    assert 1.45 < read["3rd & 5"] <= latest
    assert real_bar._run is None


def test_a_third_down_that_came_while_it_was_hidden_is_not_new(playing, clock):
    watcher = one(playing).watcher
    see = partial(downs, one(playing), playing._follow, watcher)
    see(down=2, to_go=7)
    watcher.in_the_way = True
    see(down=3, to_go=5)
    clock.now += 1
    watcher.in_the_way = False
    assert see() == "3rd & 5"


@pytest.fixture
def fading(running, monkeypatch, clock):
    """A scorebug that is there, and fades as it does for the user."""
    running._follow()
    monkeypatch.setattr(scorebug, "FADE_FOR", FADE_FOR)
    return running


def fades(running, clock, *times) -> list[float]:
    """Return how solid the score is this long after now, None once it is hidden."""
    start, solid = clock.now, []
    for each in times:
        clock.now = start + each
        running._follow()
        overlay = one(running).overlay
        solid.append(round(overlay.opacity, 2) if overlay.visible else None)
    return solid


# From the start to right before and right after the end.
STEPS = 0, FADE_FOR / 2, FADE_FOR - 0.0001, FADE_FOR + 0.0001


def test_held_down_the_transparency_shows_at_once(fading, monkeypatch, clock):
    """Each update brings a new number, long before a fade to the last one is over."""
    for number in range(20, 100, 20):
        clock.now += 0.05
        press(fading, monkeypatch, *[keys.TRANSPARENCY] * 20)
        assert one(fading).overlay.opacity == pytest.approx(1 - number / 100)
    # Let go, it stays so until the message is gone, and then fades back.
    clock.now += NOTICE_FOR
    assert fades(fading, clock, *STEPS) == [0.2, 0.6, 1, 1]


@pytest.mark.parametrize(
    "change",
    [
        {"in_the_way": True},
        {"lost": True},
        {"picture": None},
        {"display": None},
        {"rect": None},
        {"uncovered": False},
    ],
    ids=["screen", "lost", "no picture", "no score", "minimized", "covered"],
)
def test_fades_away_as_it_was_and_back(desktop, fading, clock, change):
    ((name, value),) = change.items()
    part = desktop if hasattr(desktop, name) else one(fading).watcher
    before = getattr(part, name)
    setattr(part, name, value)
    assert fades(fading, clock, *STEPS) == [1, 0.5, 0, None]
    setattr(part, name, before)
    assert fades(fading, clock, *STEPS) == [0, 0.5, 1, 1]


@pytest.mark.parametrize("place", [ON])
def test_on_another_tab_it_is_gone_at_once_and_fades_back_in(
    desktop, fading, monkeypatch, clock, place
):
    bug = one(fading)
    bug.look.edge = place
    press(fading, monkeypatch, keys.HIDE_AT_SNAP)
    assert bug.notice.visible
    game = bug.watcher.game
    desktop.title = "Mail"
    bug.read_title()
    assert not bug.overlay.visible
    assert not bug.notice.visible
    assert not bug.is_animating
    assert fades(fading, clock, *STEPS) == [None] * 4
    desktop.title = "Game - YouTube"
    clock.now += 1
    assert fades(fading, clock, *STEPS) == [0, 0.5, 1, 1]
    assert (bug.watcher.game, bug.watcher.new_games) == (game, 0)
    # What was to be said is not said any more.
    assert not bug.notice.visible


@pytest.mark.parametrize("place", [ON])
def test_at_another_video_it_is_gone_at_once_and_all_starts_over(
    desktop, fading, monkeypatch, clock, place
):
    bug = one(fading)
    bug.look.edge = place
    press(fading, monkeypatch, keys.HIDE_AT_SNAP)
    before = bug.watcher.game
    # Nothing was read of the new one yet.
    desktop.title, bug.watcher.display = "Next game - YouTube", None
    bug.read_title()
    assert not bug.overlay.visible
    assert not bug.notice.visible
    assert not bug.is_animating
    assert (bug.watcher.video, bug.watcher.new_games) == ("Next game", 1)
    assert bug.watcher.game is not before
    assert fades(fading, clock, *STEPS) == [None] * 4


def test_the_downs_of_the_last_video_do_not_count(desktop, running, clock):
    bug = one(running)
    see = partial(downs, bug, running._follow, bug.watcher)
    assert see(down=2, to_go=7) == "2nd & 7"
    assert see(down=3, to_go=5) == "3rd Down"
    desktop.title = "Next game - YouTube"
    # The first down that is seen is no new one.
    assert see() == "3rd & 5"


def steps(bug, clock, *times) -> list[float | None]:
    """Return how solid the score is at a step this long after now, None once it is
    hidden."""
    start, solid = clock.now, []
    for each in times:
        clock.now = start + each
        bug.step()
        overlay = bug.overlay
        solid.append(round(overlay.opacity, 2) if overlay.visible else None)
    return solid


@pytest.mark.parametrize("change", [{"in_the_way": True}])
def test_steps_fade_as_updates_do(fading, clock, change):
    bug = one(fading)
    ((name, value),) = change.items()
    before = getattr(bug.watcher, name)
    for state, expected in (
        (value, [1, 0.5, 0, None]),
        (before, [0, 0.5, 1, 1]),
    ):
        setattr(bug.watcher, name, state)
        bug.update(clock.now)
        assert bug.is_animating
        assert steps(bug, clock, *STEPS) == expected


def test_a_fade_whose_time_is_over_is_still_to_be_drawn(fading, clock):
    # As the first drawing of a style can take longer than the whole fade.
    bug = one(fading)
    bug.watcher.in_the_way = True
    bug.update(clock.now)
    clock.now += 10 * FADE_FOR
    assert bug.is_animating
    assert steps(bug, clock, 0) == [None]
    assert not bug.is_animating


def test_it_is_animating_while_a_new_down_comes(playing, clock, real_bar):
    bug, watcher = one(playing), one(playing).watcher
    watcher.display = dataclasses.replace(SCORE, down=1, to_go=10)
    playing._follow()
    assert not bug.is_animating
    watcher.display = dataclasses.replace(SCORE, down=2, to_go=7)
    playing._follow()
    run = real_bar._run
    assert run is not None
    for clock.now in (run.since, run.since + run.change.lasts - 0.0001):
        bug.step()
        assert bug.is_animating
    clock.now = run.since + run.change.lasts + 0.0001
    bug.step()
    assert not bug.is_animating


def test_a_step_asks_nothing_and_paints(desktop, fading, monkeypatch, clock):
    bug = one(fading)
    bug.watcher.in_the_way = True
    bug.update(clock.now)

    def never(*_):
        raise AssertionError("asked for something")

    for name in ("get_title", "is_clear", "is_in_front", "keep_above", "is_open"):
        monkeypatch.setattr(windows, name, never)
    monkeypatch.setattr(KnownPlaces, "find_rect", never)
    bug.watcher = None
    painted = bug.sheet.painted
    assert steps(bug, clock, *STEPS) == [1, 0.5, 0, None]
    assert bug.sheet.painted == painted + 4


def test_looking_over_tells_only_of_another_window_in_front(desktop, running):
    bug = one(running)
    desktop.kept_above.clear()
    assert not bug.look_over()
    # A click in a full-screen game can put it on top of ours at any time.
    assert desktop.kept_above == [(FakeSheet.handle, 1)]
    painted = bug.sheet.painted
    desktop.uncovered = False
    assert bug.look_over()
    # It only tells, until the next update.
    assert bug.look_over()
    assert bug.overlay.visible
    assert bug.sheet.painted == painted
    bug.update(1000.0)
    assert not bug.overlay.visible
    desktop.kept_above.clear()
    assert not bug.look_over()
    assert desktop.kept_above == []
    desktop.uncovered = True
    assert bug.look_over()


def test_looking_over_tells_whether_the_game_itself_is_in_front(game_desktop, playing):
    bug = one(playing)
    assert not bug.look_over()
    game_desktop.front = 99
    assert bug.look_over()
    bug.update(1000.0)
    assert not bug.look_over()
    # Also while its score is away, as its clocks stand still meanwhile.
    bug.watcher.in_the_way = True
    bug.update(1000.0)
    game_desktop.front = 1
    assert bug.look_over()


@pytest.mark.parametrize(
    ("title", "down", "due"),
    [
        ("49W16 Dolphins@Chargers - YouTube", {}, 3),
        # Without a week, and with a down in its place, nothing takes turns.
        ("Dolphins@Chargers - YouTube", {}, None),
        ("49W16 Dolphins@Chargers - YouTube", {"down": 1, "to_go": 10}, None),
    ],
)
def test_the_next_turn_is_due_only_where_the_week_shows(
    desktop, running, clock, title, down, due
):
    desktop.title = title
    one(running).watcher.display = dataclasses.replace(SCORE, **down)
    running._follow()
    assert one(running).next_change(1001.0) == due


def test_the_earliest_of_all_is_due(desktop, running, clock):
    desktop.title = "49W16 Dolphins@Chargers - YouTube"
    running._follow()
    one(running).watcher.due = 3.5
    assert one(running).next_change(1001.0) == 3
    one(running).watcher.due = 2.5
    assert one(running).next_change(1001.0) == 2.5


def test_the_next_turn_is_due_while_a_score_shows(desktop, running, clock):
    desktop.title = "49W16 Dolphins@Chargers - YouTube"
    running._follow()
    bug = one(running)
    clock.now = 1001.5
    bug.update(clock.now)
    due = bug.next_change(clock.now)
    assert due == 2.5
    assert bug.overlay.display.shows_league
    bug.update(clock.now + due - 0.001)
    assert bug.overlay.display.shows_league
    bug.update(clock.now + due)
    assert not bug.overlay.display.shows_league
    assert bug.next_change(1004.0) == 4


def test_the_end_of_a_notice_is_due(running, monkeypatch, clock):
    bug = one(running)
    clock.now = 1000.25
    press(running, monkeypatch, keys.HIDE_AT_SNAP)
    due = bug.next_change(clock.now)
    assert due == NOTICE_FOR
    bug.update(clock.now + due - 0.001)
    assert bug.notice.visible
    bug.update(clock.now + due)
    assert not bug.notice.visible
    # Without a score too, which has no turns.
    bug.watcher.display = None
    press(running, monkeypatch, keys.HIDE_AT_SNAP)
    assert bug.next_change(clock.now + 0.25) == NOTICE_FOR - 0.25
    bug.update(clock.now + NOTICE_FOR)
    assert bug.next_change(clock.now + NOTICE_FOR) is None


@pytest.mark.parametrize("then", [{"down": None, "to_go": None}], ids=["kickoff"])
def test_a_third_down_that_is_gone_has_no_distance_to_wait_for(running, clock, then):
    # As after a skip to a kickoff, within the second that it stands alone.
    bug = one(running)
    see = partial(downs, bug, running._follow, bug.watcher)
    see(down=2, to_go=7)
    assert see(down=3, to_go=5) == "3rd Down"
    clock.now += ALONE_FOR / 2
    see(**then)
    for _ in range(3):
        assert bug.next_change(clock.now) is None
        clock.now += ALONE_FOR
        running._follow()


def test_it_moves_at_the_speed_of_the_monitor_that_it_is_on(running, monkeypatch):
    asked = []

    def tell(*point):
        asked.append(point)
        return 144

    monkeypatch.setattr(windows, "get_refresh_rate", tell)
    assert one(running).refresh_rate == 144
    # The middle of the score.
    assert asked == [(10 + 320, 420 + 28)]


def test_fades_to_the_transparency_over_the_scoreboard_and_back(fading, clock):
    one(fading).look.transparency = 80
    one(fading).watcher.scoreboard = BOARD
    assert fades(fading, clock, *STEPS) == [1, 0.6, 0.2, 0.2]
    one(fading).watcher.scoreboard = FIELD
    assert fades(fading, clock, *STEPS) == [0.2, 0.6, 1, 1]


def test_turns_around_from_wherever_it_is(fading, clock):
    one(fading).watcher.in_the_way = True
    assert fades(fading, clock, 0, FADE_FOR * 0.6) == [1, 0.4]
    one(fading).watcher.in_the_way = False
    assert fades(fading, clock, *STEPS) == [0.4, 0.7, 1, 1]


BESIDE = pytest.mark.parametrize("place", [UNDER])


@pytest.mark.parametrize(
    ("place", "change"),
    [
        # Halftime, the results or a coin toss.
        (ABOVE, {"may_be_old": True}),
    ],
    ids=["halftime"],
)
def test_beside_the_picture_it_comes_and_goes_at_once(
    desktop, fading, clock, place, change
):
    one(fading).look.edge = place
    fading._follow()
    ((name, value),) = change.items()
    part = desktop if hasattr(desktop, name) else one(fading).watcher
    before = getattr(part, name)
    setattr(part, name, value)
    assert fades(fading, clock, 0) == [None]
    setattr(part, name, before)
    assert fades(fading, clock, 0) == [1]


@BESIDE
def test_back_on_the_picture_its_rules_count_and_it_fades_from_solid(
    desktop, fading, clock, place
):
    bug = one(fading)
    room, bug.look.edge = desktop.screens, place
    bug.look.transparency, bug.look.hide_at_snap = 80, True
    for state, steps in (
        ({"scoreboard": BOARD}, [1, 0.6, 0.2, 0.2]),
        ({"after_snap": True}, [1, 0.5, 0, None]),
        ({"in_the_way": True}, [1, 0.5, 0, None]),
        ({}, [1, 1, 1, 1]),
    ):
        usual = {name: getattr(FakeWatcher(), name) for name in state}
        vars(bug.watcher).update(state)
        assert fades(fading, clock, 0, 1) == [1, 1]
        # The window went where there is no room, and then back.
        desktop.screens = [Rect(0, 0, 1920, 100)]
        assert fades(fading, clock, *STEPS) == steps
        assert bug.overlay.edge == ON
        desktop.screens = room
        assert fades(fading, clock, 0) == [1]
        assert bug.overlay.places[-1] == place
        vars(bug.watcher).update(usual)


def test_what_it_said_stays_while_it_fades_away(fading, clock):
    watcher = one(fading).watcher
    before = one(fading).overlay.display
    watcher.in_the_way = True
    watcher.display = dataclasses.replace(SCORE, away_points=99)
    fades(fading, clock, 0, FADE_FOR / 2)
    assert one(fading).overlay.display == before


def test_a_third_down_waits_until_the_score_is_back(fading, clock):
    see = partial(downs, one(fading), fading._follow, one(fading).watcher)
    see(down=2, to_go=7)
    one(fading).watcher.in_the_way = True
    fades(fading, clock, 0, 1)
    one(fading).watcher.in_the_way = False
    assert see(down=3, to_go=5) == "3rd Down"
    fades(fading, clock, *STEPS)
    clock.now += ALONE_FOR - 0.01
    assert see() == "3rd Down"
    clock.now += 0.02
    assert see() == "3rd & 5"


@pytest.mark.parametrize(
    ("presses", "place", "said"),
    [(1, UNDER, NO_ROOM_UNDER)],
)
def test_the_game_in_full_screen_is_on_the_picture_and_the_key_says_so(
    game_desktop, playing, monkeypatch, clock, presses, place, said
):
    # There would be room beside the picture, as on a second screen under the game.
    game_desktop.rect, game_desktop.screens = ROOMY, [Rect(0, 0, 1920, 2160)]
    watcher = one(playing).watcher
    watcher.beside_allowed = False
    press(playing, monkeypatch, *[keys.POSITION] * presses)
    assert one(playing).look.edge == place
    assert one(playing).overlay.places[-1] == ON
    assert says(playing) == said
    # The choice stays, and counts again when the game is in a window.
    playing._follow()
    assert one(playing).overlay.places[-1] == ON
    watcher.beside_allowed = True
    playing._follow()
    assert one(playing).overlay.places[-1] == place


def test_the_games_window_is_asked_about_always_only_by_the_backup(playing):
    bug = one(playing)
    bug.watcher.looked_at.clear()
    bug.update(1000.0)
    bug.update(1000.0, is_backup=True)
    # Else only if it is at another place.
    assert bug.watcher.looked_at == [False, True]


def says(playing, handle=1) -> str:
    """Return what the notice of a window says, empty if it is away."""
    notice = one(playing, handle).notice
    return notice.shown[-1][0] if notice is not None and notice.visible else ""


def test_opens_one_hidden_window_for_all(desktop, monkeypatch):
    root = start_window(OPEN_ROOT)
    try:
        assert root.state() == "withdrawn"
    finally:
        root.destroy()
    started = app.App()
    started._follow()
    press(started, monkeypatch, keys.HIDE_AT_SNAP, keys.NEXT_STYLE)
    bug = one(started)
    assert bug.sheet.parent is started.root
    # Nothing else has a window: it is drawn in the one that is there.
    assert all(each.sheet is bug.sheet for each in (bug.text, bug.bar, bug.notice))


def styles(running) -> dict[int, str]:
    return {handle: each.look.style for handle, each in running.scorebugs.items()}


def test_a_message_box_of_the_game_leaves_it_the_shortcuts(
    game_desktop, playing, monkeypatch
):
    # The box is a window of its own, of the same program.
    monkeypatch.setattr(windows, "is_in_front", lambda _: True)
    monkeypatch.setattr(windows, "is_active", lambda _: False)
    press(playing, monkeypatch, keys.NEXT_STYLE)
    assert styles(playing) == {1: "cbs"}


def test_a_shortcut_does_nothing_without_an_active_window(
    two_windows, running, monkeypatch
):
    look_around(running)
    waiting = [keys.NEXT_STYLE]

    def pressed():
        taken = waiting.copy()
        waiting.clear()
        return taken

    monkeypatch.setattr(running, "shortcuts", SimpleNamespace(pressed=pressed))
    # The press does not count later either, once a scorebug is active.
    for two_windows.front in (99, 1):
        running._obey_shortcuts()
        running._follow()
        assert styles(running) == {1: "basic", 2: "basic"}
        assert running.look == Look()
        assert not two_windows.settings_file.exists()


@pytest.mark.parametrize("trouble", [{"lost": True}])
def test_a_shortcut_does_nothing_on_a_window_without_a_game(
    desktop, running, monkeypatch, trouble
):
    vars(one(running).watcher).update(trouble)
    press(running, monkeypatch, keys.NEXT_STYLE)
    assert styles(running) == {1: "basic"}
    assert not desktop.settings_file.exists()


def test_a_new_window_starts_with_the_look_changed_last(
    two_windows, running, monkeypatch
):
    look_around(running)
    two_windows.front = 2
    press(running, monkeypatch, keys.NEXT_STYLE)
    two_windows.front = 1
    press(running, monkeypatch, keys.SMALLER, keys.POSITION)
    two_windows.titles[3] = "Third game - YouTube"
    two_windows.windows = [3, 2, 1]
    look_around(running)
    first, third = one(running).look, one(running, 3).look
    assert third == first
    assert (third.style, third.size, third.edge) == ("basic", 98, UNDER)
    # From then on each goes its own way.
    two_windows.front = 3
    press(running, monkeypatch, keys.SMALLER, keys.POSITION)
    assert (third.size, third.edge) == (96, ABOVE)
    assert (first.size, first.edge) == (98, UNDER)


@pytest.mark.parametrize(
    ("is_hidden", "key"),
    [
        (False, keys.NORMAL),  # it is like that already
    ],
)
def test_a_key_that_changes_nothing_is_not_remembered(
    two_windows, running, monkeypatch, is_hidden, key
):
    look_around(running)
    two_windows.front = 2
    press(running, monkeypatch, keys.NEXT_STYLE)
    one(running).look.hidden = is_hidden
    two_windows.front = 1
    press(running, monkeypatch, key)
    assert load_look(two_windows.settings_file).style == "cbs"
    assert running.look.style == "cbs"


# One for each window, so that a mix-up shows.
SCORES = [
    Display("Baltimore", 21, "Washington", 20),
    Display("Chicago", 14, "Green Bay", 13),
    Display("Miami", 3, "Buffalo", 6),
    Display("Dallas", 35, "Oakland", 0),
]


def test_any_mix_of_games_and_videos(game_desktop, monkeypatch):
    # Two of each, which has every other mix in it.
    handles, in_browser = [1, 2, 3, 4], [3, 4]
    game_desktop.windows = list(handles)
    game_desktop.programs[2] = PROGRAM
    game_desktop.titles = {n: f"Video {n} - YouTube" for n in in_browser}
    game_desktop.rects = {n: Rect(100 * n, 50 * n, 800, 600) for n in handles}

    def is_in_front(handle):
        # All videos are in the same browser, and every game is on its own.
        front = game_desktop.front
        return handle == front or (handle in in_browser and front in in_browser)

    monkeypatch.setattr(windows, "is_in_front", is_in_front)
    started = app.App()
    started._follow()
    bugs = {n: one(started, n) for n in handles}
    for (n, bug), score in zip(bugs.items(), SCORES, strict=False):
        assert isinstance(bug.watcher, FakeOwnWatcher) == (n not in in_browser)
        bug.watcher.display = score

    def check(*still_open):
        """Every window shows its own score, in its own place."""
        started._follow()
        assert sorted(started.scorebugs) == sorted(still_open)
        for n in still_open:
            overlay = bugs[n].overlay
            assert overlay.visible
            assert not overlay.is_closed
            assert str(overlay.display) == str(SCORES[n - 1])
            assert overlay.measured[-1][1] == game_desktop.rects[n]

    check(*handles)
    # A shortcut on each of them, games and videos, one after the other.
    expected = dict.fromkeys(handles, "basic")
    for game_desktop.front in handles:
        press(started, monkeypatch, keys.NEXT_STYLE)
        expected[game_desktop.front] = "cbs"
        assert styles(started) == expected
        check(*handles)
    # Close them one by one, each time from the other end.
    while game_desktop.windows:
        closed = game_desktop.windows.pop(-(len(game_desktop.windows) % 2))
        check(*game_desktop.windows)
        assert bugs[closed].overlay.is_closed


def test_goes_by_the_rectangle_of_the_score_shown(desktop, running, monkeypatch, clock):
    asked = []

    def is_clear(*call):
        asked.append(call)
        return desktop.uncovered

    monkeypatch.setattr(windows, "is_clear", is_clear)
    bug = one(running)
    bug.watcher.injury_up = True
    press(running, monkeypatch, keys.HIDE_AT_SNAP)
    # With the place of its window, which is known and not asked for again.
    assert asked == [(1, FakeOverlay.rectangle, desktop.rect)]
    # As it is shown, with whose turn it is.
    how = bug.overlay.display, desktop.rect, bug.watcher.picture, INJURY_LEFT
    assert bug.overlay.display.shows_league
    assert bug.overlay.measured[-1] == how
    for desktop.uncovered in (False, True):
        running._follow()
        assert bug.overlay.visible is desktop.uncovered
        assert bug.notice.visible is desktop.uncovered


def test_a_message_without_a_score_goes_by_the_middle(
    desktop, running, monkeypatch, clock
):
    asked = []

    def is_uncovered(*call):
        asked.append(call)
        return desktop.uncovered

    monkeypatch.setattr(windows, "is_uncovered", is_uncovered)
    bug = one(running)
    vars(bug.watcher).update(display=None, picture=Picture(10, 20, 2))
    press(running, monkeypatch, keys.HIDE_AT_SNAP)
    assert asked == [(1, 10 + 330 * 2, 20 + 448 * 2)]
    for desktop.uncovered in (False, True):
        running._follow()
        assert bug.notice.visible is desktop.uncovered


@BESIDE
def test_only_a_window_in_front_hides_it_beside_the_picture(
    desktop, running, monkeypatch, clock, place
):
    asked = []

    def is_free(*call):
        asked.append(call)
        return desktop.is_free

    def never(*_):
        raise AssertionError("what is behind the window counts only on the picture")

    monkeypatch.setattr(windows, "is_free", is_free)
    monkeypatch.setattr(windows, "is_clear", never)
    monkeypatch.setattr(windows, "is_uncovered", never)
    desktop.is_free = True
    bug = one(running)
    bug.look.edge = place
    press(running, monkeypatch, keys.HIDE_AT_SNAP)
    # The rectangle of the score shown, wherever it reaches.
    assert asked == [(1, FakeOverlay.rectangle)]
    for desktop.is_free in (False, True):
        running._follow()
        assert bug.overlay.visible is desktop.is_free
        assert bug.notice.visible is desktop.is_free


@BESIDE
def test_a_message_without_a_score_goes_by_the_middle_beside_the_picture(
    desktop, running, monkeypatch, clock, place
):
    asked = []

    def is_free(*call):
        asked.append(call)
        return desktop.is_free

    monkeypatch.setattr(windows, "is_free", is_free)
    monkeypatch.setattr(windows, "is_uncovered", lambda *_: False)
    desktop.is_free, desktop.rect = True, ROOMY
    bug = one(running)
    bug.look.edge, bug.watcher.display = place, None
    press(running, monkeypatch, keys.HIDE_AT_SNAP)
    # Of the 300 x 50 pixels at 100, right beside the picture.
    assert asked == [(1, Rect(250, 605, 1, 1))]
    for desktop.is_free in (False, True):
        running._follow()
        assert not bug.overlay.visible
        assert bug.notice.visible is desktop.is_free


@pytest.fixture
def log(desktop, said):
    """Call it for the lines that were said, as the run log has them without the time."""
    return lambda: list(said.lines)


def test_all_that_shows_stays_above_its_window(desktop, running, monkeypatch, clock):
    sheet = FakeSheet.handle, 1
    # At every look, as a click in a full-screen game can put it on top at any time.
    for _ in range(2):
        desktop.kept_above.clear()
        running._follow()
        assert desktop.kept_above == [sheet]
    # Once, whatever shows in the one window: a notice without the score bug too.
    press(running, monkeypatch, keys.TRANSPARENCY)
    desktop.kept_above.clear()
    running._follow()
    assert desktop.kept_above == [sheet]
    one(running).watcher.display = None
    desktop.kept_above.clear()
    running._follow()
    assert says(running) == "Transparency: 1%"
    assert desktop.kept_above == [sheet]
    one(running).watcher.display = SCORE
    # What is hidden stays where it is.
    desktop.uncovered = False
    desktop.kept_above.clear()
    running._follow()
    assert desktop.kept_above == []


def test_the_sheet_is_painted_at_every_update(desktop, running, monkeypatch):
    sheet = one(running).sheet
    before = sheet.painted
    running._follow()
    assert sheet.painted == before + 1
    # Also when the score bug hides, which is then painted away.
    for change in ({"title": "Mail"}, {"rect": None}, {"uncovered": False}):
        vars(desktop).update(change)
        running._follow()
    assert sheet.painted == before + 4

    # And after an error, with whatever was drawn until then.
    def fail(*_):
        raise OSError("no title")

    monkeypatch.setattr(windows, "get_title", fail)
    running._follow()
    assert running.had_error
    assert sheet.painted == before + 5


@pytest.fixture
def drawing(desktop, monkeypatch, clock):
    """A scorebug whose styles and notices are the real ones, drawn in the stand-in for
    the window: started with the last network style."""
    monkeypatch.setattr(scorebug, "Overlay", Overlay)
    monkeypatch.setattr(scorebug, "BarOverlay", BarOverlay)
    monkeypatch.setattr(scorebug, "Notice", Notice)
    drawing = app.App(Look(STYLES[-1]))
    drawing._follow()
    drawing._follow()
    assert one(drawing).sheet.drawn[SCORE_LAYER] is not None
    return drawing


def test_a_new_style_leaves_nothing_of_the_old_one(drawing, monkeypatch, clock):
    bug = one(drawing)
    sheet, bar = bug.sheet, bug.bar
    assert bug.overlay is bar
    of_the_bar = sheet.drawn[SCORE_LAYER][0].shape
    # Switched off, it fades away. In the middle of that the next style comes.
    monkeypatch.setattr(scorebug, "FADE_FOR", FADE_FOR)
    press(drawing, monkeypatch, keys.NEXT_STYLE)
    clock.now += FADE_FOR / 2
    drawing._follow()
    assert sheet.drawn[SCORE_LAYER][3] == pytest.approx(0.5)
    sheet.draws.clear()
    press(drawing, monkeypatch, keys.NEXT_STYLE)
    assert bug.overlay is bug.text
    # The old one drew nothing, and then only the new one drew.
    (_, first), *later = sheet.draws
    assert first is None
    assert later
    assert all(picture is not None for _, picture in later)
    assert all(picture.shape != of_the_bar for _, picture in later)
    assert not bar.visible
    texts = [each.text for each in bug.text.drawn]
    assert texts[:4] == ["Denver", "7", "Minnesota", "0"]
    # Nor does the old one come back while the new one fades in.
    clock.now += FADE_FOR
    drawing._follow()
    assert sheet.drawn[SCORE_LAYER][0].shape != of_the_bar
    assert sheet.drawn[SCORE_LAYER][3] == 1


def test_a_notice_shows_while_the_score_bug_is_away(drawing, monkeypatch, clock):
    bug = one(drawing)
    bug.watcher.after_snap = True
    press(drawing, monkeypatch, keys.HIDE_AT_SNAP)
    assert bug.sheet.drawn[SCORE_LAYER] is None
    assert bug.sheet.drawn[NOTICE_LAYER] is not None
    assert [each.text for each in bug.notice.drawn] == ["Hidden during gameplay"]
    # Both in the one window, which stays.
    assert bug.overlay.handle == bug.notice.handle == bug.sheet.handle
    clock.now += NOTICE_FOR
    drawing._follow()
    assert bug.sheet.drawn == {SCORE_LAYER: None, NOTICE_LAYER: None}
    assert not bug.sheet.is_closed


def test_closing_ends_all_that_draws_and_the_window(drawing, monkeypatch):
    bug = one(drawing)
    press(drawing, monkeypatch, keys.NEXT_STYLE, keys.NEXT_STYLE, keys.TRANSPARENCY)
    assert None not in (bug.text, bug.bar, bug.notice)
    worker = bug.bar.worker
    bug.close()
    assert bug.sheet.is_closed
    assert not any(each.visible for each in (bug.text, bug.bar, bug.notice))
    with pytest.raises(RuntimeError):
        worker.submit(int)


def test_follows_its_window_from_the_start_to_its_end(two_windows, running):
    look_around(running)
    events = running.events
    assert events.followed == [1, 2]
    two_windows.windows = [2]
    look_around(running)
    assert events.followed == [2]
    assert list(events.attached) == [2]


def test_the_one_window_goes_with_its_window_by_the_events(desktop, running):
    bug, events = one(running), running.events
    area = find_area(desktop.rect, bug.watcher.picture)
    # Our window, and how far it is from the corner of the watched one.
    assert events.attached == {1: (FakeSheet.handle, area.left, area.top)}
    attached = []
    events.attach = lambda *call: attached.append(call)
    # The watched window moves: ours goes along by itself, and nothing is said again.
    desktop.rect = Rect(40, 30, 800, 600)
    running._follow()
    assert bug.sheet.area == find_area(desktop.rect, bug.watcher.picture)
    assert attached == []
    # Another place of the picture in its window, and another size, are said.
    bug.watcher.picture = Picture(10, 20, 1)
    running._follow()
    assert attached == [(1, FakeSheet.handle, area.left + 10, area.top + 20)]
    bug.watcher.picture = Picture(10, 20, 2)
    running._follow()
    larger = bug.sheet.area
    assert (larger.width, larger.height) != (area.width, area.height)
    assert attached[1:] == [(1, FakeSheet.handle, larger.left - 40, larger.top - 30)]


def test_the_log_tells_the_windows_apart(desktop, log):
    # The same video in two windows of one browser.
    desktop.windows = [1, 2]
    started = app.App()
    started._follow()
    one(started, 2).watcher.display = Display("Denver", 14, "Minnesota", 0)
    started._follow()
    lines = log()
    for line in (
        "INFO [1, process 35988] Watching: Game",
        "INFO [2, process 35988] Watching: Game",
        "INFO [1, process 35988] Score: Denver 7, Minnesota 0",
        "INFO [2, process 35988] Score: Denver 14, Minnesota 0",
    ):
        assert lines.count(line) == 1
    assert "INFO [1, process 35988] Score: Denver 14, Minnesota 0" not in lines


def test_the_log_says_when_a_window_closes(desktop, monkeypatch, said):
    class Picky(FakeWatcher):
        def start(self, handle):
            if handle == 2:
                self.picture = self.display = None

    class Root(FakeRoot):
        def mainloop(self):
            back_up = self.timers.popitem()[1][1]
            # The second has no game. The last one is still open at the end.
            for desktop.windows in ([1, 2], [1], [], [3]):
                back_up()
                back_up()

    monkeypatch.setattr(scorebug, "Watcher", Picky)
    monkeypatch.setattr(app, "open_root", Root)
    monkeypatch.setattr(app.App, "_start_shortcuts", lambda _: None)
    monkeypatch.setattr(app.signal, "signal", lambda *_: None)
    monkeypatch.setattr(windows, "use_real_pixels", lambda: None)
    app.run(**said.callbacks)
    lines = said.of("INFO")
    assert [line for line in lines if "picture" not in line] == [
        "Running without league file.",
        "[1, process 35988] Watching: Game",
        "[1, process 35988] Score: Denver 7, Minnesota 0",
        "[1, process 35988] Closed.",
        "[3, process 35988] Watching: Game",
        "[3, process 35988] Score: Denver 7, Minnesota 0",
    ]
    assert said.shown == ["INFO Running without league file."]


def test_a_capture_that_breaks_off_keeps_the_number(running, log):
    one(running).watcher.is_closed = True
    running._follow()
    one(running).watcher.display = Display("Denver", 14, "Minnesota", 0)
    running._follow()
    assert log() == ["INFO [1, process 35988] Score: Denver 14, Minnesota 0"]


def test_a_window_that_cannot_be_watched_is_logged_with_its_number(
    desktop, monkeypatch, log, said
):
    def refuse(*_):
        raise OSError("no capture")

    monkeypatch.setattr(FakeWatcher, "start", refuse)
    app.App()._follow()
    warned = [line for line in log() if line.startswith("WARNING")]
    assert warned == [
        "WARNING [1, process 35988] Failed to retrieve screenshot: no capture. "
        "Restart athc scorebug."
    ]
    assert said.shown == warned


def about_hiding(log) -> list[str]:
    """Return what the log says about a score that hides or is back."""
    found = (re.search(r"(Hidden:|Shown).*", line) for line in log())
    return [each[0] for each in found if each is not None]


def follow(running, looks=2):
    for _ in range(looks):
        running._follow()


COVERED = "Hidden: chrome.exe is in front."
MINIMIZED = "Hidden: its window is minimized."
SOMETHING_ELSE = "Hidden: its window shows something else."
SHOWN = "Shown again."
# What can happen to a window, and what the log says then.
HIDING = [
    ({"title": "Mail"}, SOMETHING_ELSE),
    ({"rect": None}, MINIMIZED),
    ({"uncovered": False}, COVERED),
    ({"uncovered": False, "over": 0}, "Hidden: another window is in front."),
    (
        {"uncovered": False, "cloaked": True},
        "Hidden: its window is on another desktop.",
    ),
]


@pytest.mark.parametrize(("change", "line"), HIDING)
def test_the_log_says_why_the_score_hides(desktop, running, log, said, change, line):
    before = {name: getattr(desktop, name) for name in change}
    vars(desktop).update(change)
    follow(running)
    assert about_hiding(log) == [line]
    vars(desktop).update(before)
    follow(running)
    assert about_hiding(log) == [line, SHOWN]
    assert said.shown == []


def test_the_log_says_that_the_picture_is_gone(running, log):
    line = "Hidden: the game's picture is not found."
    one(running).watcher.lost = True
    follow(running)
    assert about_hiding(log) == [line]
    one(running).watcher.lost = False
    follow(running)
    assert about_hiding(log) == [line, SHOWN]


def test_the_log_says_that_the_shortcut_hid_the_score(running, monkeypatch, log):
    while not one(running).look.hidden:
        assert about_hiding(log) == []
        press(running, monkeypatch, keys.NEXT_STYLE)
    follow(running)
    assert about_hiding(log) == ["Hidden: its shortcut was pressed."]
    press(running, monkeypatch, keys.NEXT_STYLE)
    assert about_hiding(log) == ["Hidden: its shortcut was pressed.", SHOWN]


def test_the_log_says_that_the_capture_is_gone(running, log):
    one(running).watcher = None
    for _ in range(2):
        one(running).update(1000.0)
    assert about_hiding(log) == ["Hidden: its window cannot be captured."]


def test_the_log_leaves_out_gameplay(running, log):
    bug = one(running)
    follow(running)
    assert bug.overlay.visible
    # One of the game's own screens.
    bug.watcher.in_the_way = True
    follow(running)
    assert not bug.overlay.visible
    bug.watcher.in_the_way = False
    follow(running)
    assert bug.overlay.visible
    assert about_hiding(log) == []


def test_the_log_waits_for_the_end_of_a_play(desktop, running, log):
    one(running).look.hide_at_snap = True
    watcher = one(running).watcher
    watcher.after_snap = True
    follow(running)
    desktop.uncovered = False
    follow(running)
    assert about_hiding(log) == []
    for watcher.after_snap in (False, True, False):
        follow(running)
        assert about_hiding(log) == [COVERED]
    desktop.uncovered = True
    follow(running)
    assert about_hiding(log) == [COVERED, SHOWN]


def test_the_log_names_only_the_first_app_in_front(desktop, running, log):
    desktop.programs[6] = "notepad.exe"
    desktop.uncovered = False
    for desktop.over in (5, 6, 0):
        follow(running)
    assert about_hiding(log) == [COVERED]


@pytest.mark.parametrize("place", [ON, UNDER])
def test_the_log_names_the_app_over_the_body_of_the_score(
    desktop, running, monkeypatch, log, place
):
    asked = []

    def find_window_over(*call):
        asked.append(call)
        return desktop.over

    monkeypatch.setattr(windows, "find_window_over", find_window_over)
    one(running).look.edge = place
    desktop.uncovered = False
    follow(running)
    assert about_hiding(log) == [COVERED]
    # Beside the picture, what is behind the window does not count.
    assert asked == [(1, FakeOverlay.rectangle, place != ON, desktop.rect)]


def test_the_log_blames_no_app_for_a_window_that_is_hidden(desktop, running, log):
    # As one in the tray: whatever was behind it is seen in its place.
    desktop.uncovered = desktop.visible = False
    follow(running)
    assert not one(running).overlay.visible
    assert about_hiding(log) == []
    desktop.visible = True
    follow(running)
    assert about_hiding(log) == [COVERED]


def test_the_log_leaves_out_the_message_boxes_of_the_game(
    game_desktop, playing, monkeypatch, log
):
    game_desktop.programs.update({5: PROGRAM, 6: "chrome.exe"})
    processes = {1: 35988, 5: 35988, 6: 40112}
    monkeypatch.setattr(windows, "get_process", lambda handle: processes[handle])
    game_desktop.uncovered = False
    follow(playing)
    assert not one(playing).overlay.visible
    assert about_hiding(log) == []
    game_desktop.over = 6
    follow(playing)
    assert about_hiding(log) == [COVERED]


def test_the_log_has_each_reason_in_a_row(desktop, running, log):
    desktop.uncovered = False
    follow(running)
    desktop.rect = None
    follow(running)
    desktop.uncovered, desktop.rect = True, Rect(0, 0, 800, 600)
    follow(running)
    assert about_hiding(log) == [COVERED, MINIMIZED, SHOWN]


def test_the_log_does_not_say_that_a_notice_is_covered(
    desktop, running, monkeypatch, clock, log
):
    one(running).look.hide_at_snap = True
    one(running).watcher.after_snap = True
    press(running, monkeypatch, keys.TRANSPARENCY)
    assert one(running).notice.visible
    desktop.uncovered = False
    follow(running)
    assert not one(running).notice.visible
    assert about_hiding(log) == []


def test_the_log_says_nothing_without_a_score(desktop, monkeypatch, log):
    class Blank(FakeWatcher):
        def start(self, handle):
            self.display = None

    monkeypatch.setattr(scorebug, "Watcher", Blank)
    started = app.App()
    follow(started)
    for change, _ in HIDING:
        before = {name: getattr(desktop, name) for name in change}
        vars(desktop).update(change)
        follow(started)
        vars(desktop).update(before)
        follow(started)
    assert about_hiding(log) == []


def test_the_log_tells_of_another_video(desktop, running, log):
    desktop.title = "Other - YouTube"
    one(running).watcher.display = None
    follow(running)
    assert about_hiding(log) == [SOMETHING_ELSE]
    desktop.rect = None
    follow(running)
    desktop.rect = Rect(0, 0, 800, 600)
    follow(running)
    assert about_hiding(log) == [SOMETHING_ELSE]
    one(running).watcher.display = SCORE
    follow(running)
    assert about_hiding(log) == [SOMETHING_ELSE, SHOWN]


def test_a_window_that_closes_while_hidden_only_closes(desktop, running, log):
    desktop.uncovered = False
    follow(running)
    # It can close at any time, also right before it is looked at.
    desktop.windows, desktop.rect = [], None
    for desktop.title in ("Game - YouTube", ""):
        one(running).update(1000.0)
    assert about_hiding(log) == [COVERED]
    running._follow()
    assert about_hiding(log) == [COVERED]
    assert log()[-1] == "INFO [1, process 35988] Closed."


def warnings(log) -> list[str]:
    """Return which windows the log has a warning about."""
    lines = [line for line in log() if line.startswith("WARNING")]
    return [
        line.split("Unexpected")[0].removeprefix("WARNING").strip() for line in lines
    ]


def fail_for(monkeypatch, *broken):
    """Make the place of these windows an error."""

    def find_rect(_, handle):
        if handle in broken:
            raise OSError("no place")
        return Rect(0, 0, 800, 600)

    monkeypatch.setattr(KnownPlaces, "find_rect", find_rect)


def test_an_error_in_one_window_leaves_the_others(
    two_windows, running, monkeypatch, log
):
    look_around(running)
    with_timers(running)
    fail_for(monkeypatch, 1)
    for number in (14, 21, 28):
        one(running, 2).watcher.display = Display("Denver", number, "Minnesota", 0)
        running._on_news()
        # In the same turn.
        assert one(running, 2).overlay.display.away_points == number
    # Once, however often it fails.
    assert warnings(log) == ["[1, process 35988]"]


def test_the_same_error_in_two_windows_is_logged_for_both(
    two_windows, running, monkeypatch, log
):
    look_around(running)
    with_timers(running)
    fail_for(monkeypatch, 1, 2)
    for _ in range(3):
        running._on_news()
    # Once for each, however often it fails.
    assert warnings(log) == ["[1, process 35988]", "[2, process 35988]"]


def test_a_window_that_cannot_be_closed_is_gone_all_the_same(
    two_windows, running, monkeypatch, log
):
    def fail():
        raise OSError("still running")

    look_around(running)
    with_timers(running)
    monkeypatch.setattr(one(running).watcher, "stop", fail)
    overlay = one(running).overlay
    two_windows.windows = [2]
    one(running, 2).watcher.display = Display("Denver", 14, "Minnesota", 0)
    running._on_news()
    assert list(running.scorebugs) == [2]
    assert overlay.is_closed
    assert one(running, 2).overlay.display.away_points == 14
    assert warnings(log) == ["[1, process 35988]"]


def test_an_error_after_a_shortcut_is_told_for_its_window(
    two_windows, running, monkeypatch, log
):
    def fail(*_, **__):
        raise OSError("no bar")

    look_around(running)
    with_timers(running)
    pressed = iter([[keys.NEXT_STYLE], []])
    shortcuts = SimpleNamespace(pressed=lambda: next(pressed))
    monkeypatch.setattr(running, "shortcuts", shortcuts)
    monkeypatch.setattr(scorebug, "BarOverlay", fail)
    one(running, 2).watcher.display = Display("Denver", 14, "Minnesota", 0)
    running._on_news()
    assert one(running, 2).overlay.display.away_points == 14
    assert warnings(log) == ["[1, process 35988]"]


def test_a_window_that_gets_no_scorebug_leaves_the_others(
    two_windows, running, monkeypatch, log
):
    class Picky(Scorebug):
        def __init__(self, handle, *how):
            if handle == 2:
                raise OSError("no window")
            super().__init__(handle, *how)

    with_timers(running)
    monkeypatch.setattr(app, "Scorebug", Picky)
    # One that has a scorebug already, and one behind it that gets its first.
    two_windows.titles[3] = "Third game - YouTube"
    two_windows.windows = [2, 1, 3]
    for number in (14, 21):
        one(running).watcher.display = Display("Denver", number, "Minnesota", 0)
        running._back_up()
        assert one(running).overlay.display.away_points == number
        assert one(running, 3).overlay.visible
    assert len(warnings(log)) == 1
    # The one that did not come about has used up no number.
    assert "INFO [2, process 35988] Watching: Third game" in log()


def test_one_that_cannot_be_closed_at_the_end_leaves_no_other_open(
    two_windows, running, monkeypatch, log
):
    def fail():
        raise OSError("still running")

    look_around(running)
    with_timers(running).mainloop = lambda: None
    running.wakeups.start = running.wakeups.stop = running.wakeups.wake = lambda: None
    monkeypatch.setattr(running, "_start_shortcuts", lambda: None)
    monkeypatch.setattr(app.signal, "signal", lambda *_: None)
    monkeypatch.setattr(one(running).watcher, "stop", fail)
    running.run()
    assert one(running, 2).overlay.is_closed
    assert warnings(log) == ["[1, process 35988]"]
    # There is no next time.
    assert "Retrying" not in "".join(log())
