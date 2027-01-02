"""Which windows can show a game, and what plays in them."""

import re
from urllib.parse import parse_qs, urlsplit

from athc.scorebug import windows

YOUTUBE = " - YouTube"
# Discord's titles do not say so, but its programs do: Discord.exe, DiscordPTB.exe.
DISCORD = "Discord"
CHROME = "chrome.exe"
# The game's own window. Other titles may mention it too, so nothing may follow.
GAME = "Front Page Sports Football Pro '98"
# Our own window, which is always on the screen. By this name a recorder finds it.
OUR_WINDOW = "ATHC Scorebug"


def video_title(window_title: str) -> str:
    """Return the part of a window title that names the video."""
    name = window_title.split(YOUTUBE)[0]
    # A count of unread notifications, such as "(3) ", comes and goes.
    return re.sub(r"^\(\d+\+?\) ", "", name)


def short_link(address: str) -> str:
    """Return the short address of the YouTube video on a page, empty without one."""
    page = urlsplit(address)
    video = parse_qs(page.query).get("v", [""])[0]
    if not video and page.path.startswith("/live/"):
        video = page.path.split("/")[2]
    return f"https://youtu.be/{video}" if video else ""


def find_week(video: str) -> int | None:
    """Return the week in a title such as "49W16 Dolphins@Chargers"."""
    week = re.search(r"\d+W(\d{1,2})\b", video)
    return int(week[1]) if week else None


def find_season(video: str) -> int | None:
    """Return the season in a title such as "49W16 Dolphins@Chargers", also without a
    week: 49 for the league's year 2049."""
    season = re.search(r"(\d+)W(?:\d{1,2})?\b", video)
    return int(season[1]) if season else None


def whats_on(handle: int) -> str | None:
    """Return what a window shows, such as a video's name; None if it is no source."""
    title = windows.get_title(handle)
    # A console shows the command it runs in its title.
    if not title or title == OUR_WINDOW or "scorebug" in title.lower():
        return None
    if YOUTUBE in title:
        return video_title(title)
    if title == GAME:
        return GAME
    if windows.get_program(handle).lower().startswith(DISCORD.lower()):
        # Its title changes with every channel, whatever the stream shows.
        return DISCORD
    return None


def is_youtube_in_chrome(handle: int) -> bool:
    """Tell whether a window shows YouTube in Chrome, which tells where the video is."""
    return (
        whats_on(handle) is not None
        and YOUTUBE in windows.get_title(handle)
        and windows.get_program(handle).lower() == CHROME
    )


def find_sources() -> list[int]:
    """Return the windows that may show a game, the one used last first."""
    return [each for each in windows.list_windows() if whats_on(each) is not None]
