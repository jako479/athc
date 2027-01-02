"""Which windows can show a game."""

import pytest

from athc.scorebug import windows
from athc.scorebug.sources import (
    DISCORD,
    GAME,
    find_season,
    find_sources,
    find_week,
    short_link,
    video_title,
    whats_on,
)


@pytest.fixture
def opened(monkeypatch):
    """Windows by number: their titles and programs."""
    opened: dict[int, tuple[str, str]] = {}
    monkeypatch.setattr(windows, "list_windows", lambda: list(opened))
    monkeypatch.setattr(windows, "get_title", lambda handle: opened[handle][0])
    monkeypatch.setattr(windows, "get_program", lambda handle: opened[handle][1])
    return opened


@pytest.mark.parametrize(
    ("title", "program", "expected"),
    [
        ("(2) 48W1 Broncos - YouTube - Google Chrome", "chrome.exe", "48W1 Broncos"),
        ("Somebody's stream", "DiscordPTB.exe", DISCORD),
        ("Front Page Sports Football Pro '98", "game.exe", GAME),
        # Only about the game, about YouTube, or about nothing at all.
        ("Front Page Sports Football Pro '98 - Wikipedia", "chrome.exe", None),
        ("Score overlay for YouTube games", "notepad.exe", None),
        ("", "Discord.exe", None),
        ("uv run athc scorebug - YouTube", "cmd.exe", None),
        # Our own window, which is always on the screen.
        ("ATHC Scorebug", "Discord.exe", None),
    ],
)
def test_knows_what_can_show_a_game(opened, title, program, expected):
    opened[1] = title, program
    assert whats_on(1) == expected
    assert find_sources() == ([] if expected is None else [1])


def test_finds_all_of_them_the_one_used_last_first(opened):
    opened[7] = "Mail", "outlook.exe"
    opened[5] = "Chat", "Discord.exe"
    opened[9] = "Game - YouTube", "chrome.exe"
    assert find_sources() == [5, 9]


@pytest.mark.parametrize(
    ("address", "link"),
    [
        ("https://www.youtube.com/watch?v=DAGKVt3Gq0s", "https://youtu.be/DAGKVt3Gq0s"),
        ("https://www.youtube.com/watch?list=A&v=a-_9&t=5s", "https://youtu.be/a-_9"),
        ("https://www.youtube.com/live/a-_9?feature=share", "https://youtu.be/a-_9"),
        ("https://www.youtube.com/@PNFLnetwork", ""),
        ("", ""),
    ],
)
def test_the_short_address_of_a_video(address, link):
    assert short_link(address) == link


def test_video_title_ignores_browser_and_notifications():
    assert video_title("(99+) 48W1 Broncos - YouTube") == "48W1 Broncos"


@pytest.mark.parametrize(
    ("video", "week"),
    [
        ("49W16 Dolphins@Chargers", 16),
        ("48W1 Broncos @ Vikings", 1),
        ("Broncos @ Vikings", None),
        ("49W123 Broncos", None),
    ],
)
def test_finds_the_week_in_the_title(video, week):
    assert find_week(video) == week


@pytest.mark.parametrize(
    ("video", "season"),
    [
        ("48W19-Dolphins@Cardinals", 48),
        # A title can have the season and no week.
        ("45W Vikings@Cardinals", 45),
        ("49W123 Broncos", None),
        (GAME, None),
    ],
)
def test_finds_the_season_in_the_title(video, season):
    assert find_season(video) == season
