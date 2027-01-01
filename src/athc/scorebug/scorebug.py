"""The scorebug of one window: what tells the score, its look and its messages."""

import dataclasses
import time
import tkinter as tk
from collections.abc import Callable
from typing import Protocol

from athc.scorebug import keys, messages, windows
from athc.scorebug.bar_overlay import BarOverlay
from athc.scorebug.display import INJURY_LEFT, Cover, Display, Record
from athc.scorebug.league import LeagueRecords, TeamName
from athc.scorebug.look import BASIC, GONE, Look
from athc.scorebug.notice import Notice
from athc.scorebug.overlay import Overlay
from athc.scorebug.picture import ABOVE, ON, UNDER, Picture
from athc.scorebug.sheet import Sheet, find_area
from athc.scorebug.sources import (
    GAME,
    find_season,
    find_week,
    is_youtube_in_chrome,
    whats_on,
)
from athc.scorebug.teams import find_nicknames
from athc.scorebug.video.chrome import ChromeVideos, ChromeWatcher
from athc.scorebug.video.own_window import OwnWindowWatcher, is_game_itself
from athc.scorebug.video.reader import GameReader
from athc.scorebug.video.watcher import Watcher
from athc.scorebug.window_events import WindowEvents

# Seconds that a notice stays, and what it says about a change that may not show by
# itself: whether the score hides at the snap, and how well it shows over a scoreboard.
NOTICE_FOR = 1.0
AT_SNAP = {
    True: "Hidden during gameplay",
    False: "Visible during gameplay",
}
TRANSPARENCY = "Transparency: {}%"
# What it says if the score bug cannot go where a key sent it, and so is on the picture.
NO_ROOM: dict[str, str] = {
    ABOVE: "No room above the picture",
    UNDER: "No room under the picture",
}
# What the log says about a score that hides, but never for gameplay.
MINIMIZED = "its window is minimized"
SOMETHING_ELSE = "its window shows something else"
NOT_CAPTURED = "its window cannot be captured"
SWITCHED_OFF = "its shortcut was pressed"
NO_PICTURE = "the game's picture is not found"
SCROLLED_AWAY = "its video is scrolled out of sight"
PRECISE_SEEKING = "YouTube's precise seeking is open"
OTHER_DESKTOP = "its window is on another desktop"
IN_FRONT = " is in front"
# Where Windows does not name the app that is in front.
UNKNOWN_APP = "another window"
# The only down that first comes alone, without its distance.
DOWN_ALONE = 3
# How much of a solid score shows, in percent: as much as a transparent one can lose.
SOLID = GONE
# Seconds that the score takes to appear or go away, and to turn transparent or solid.
FADE_FOR = 0.25
# Seconds that the league's name and the week each stay, where they take turns.
TURN = 4


def is_leagues_turn(now: float) -> bool:
    """Tell whether the league's name has its turn where the week stands."""
    return int(now // TURN) % 2 == 0


def find_next_turn(now: float) -> float:
    """Return in how many seconds the league's name and the week change places."""
    return (now // TURN + 1) * TURN - now


# What a score is drawn with: what it says, where its window is, the picture in it, and
# where its end is cut off. Without a score there is only the place for one.
type _Where = tuple[Display | None, windows.Rect, Picture, float | None]


class Games(Protocol):
    """Keeps the games of videos that left their window."""

    def find_game(self, video: str) -> GameReader | None: ...
    def remember(self, video: str, game: GameReader) -> None: ...


class _Fade:
    """How solid the score is, from 0 to 1, which only changes little by little."""

    def __init__(self) -> None:
        self.solid = 0.0
        # Where it is on its way to, and from where and when it started.
        self.goal = 0.0
        self._start = 0.0
        self._since = 0.0

    @property
    def is_over(self) -> bool:
        """Tell whether it is at its goal, and was drawn there."""
        return self.solid == self.goal

    def go_to(self, goal: float, now: float, at_once: bool = False) -> float:
        """Go on, to a new goal from wherever it is; return how solid the score is."""
        if at_once:
            self.solid = self.goal = goal
        elif goal != self.goal:
            self._start, self.goal, self._since = self.solid, goal, now
        gone = now - self._since
        if gone >= FADE_FOR:
            self.solid = goal
        elif self.solid != goal:
            self.solid = self._start + (goal - self._start) * gone / FADE_FOR
        return self.solid


class Scorebug:
    """The scorebug of one window: what tells the score, its look and its messages."""

    def __init__(
        self,
        handle: int,
        number: int,
        look: Look,
        games: Games,
        parent: tk.Misc,
        events: WindowEvents,
        videos: ChromeVideos | None = None,
        on_news: Callable[[], None] = lambda: None,
        league: LeagueRecords | None = None,
    ) -> None:
        self.handle = handle
        # What its watcher calls when there is something new, on any thread.
        self._on_news = on_news
        # What knows where the window is, by Windows' events, and moves ours with it.
        self._events = events
        # Where the window is at this update, and how far from its corner and how
        # large our own window was last said to be.
        self._window: windows.Rect | None = None
        self._attached: tuple[int, int, int, int] | None = None
        # What tells where the videos are in Chrome. Without it, Chrome's windows are
        # searched like all others.
        self._videos = videos
        # What knows the teams' records from the league file, None without a league.
        self.league = league
        # What the log calls the window. Two windows of one browser have one process.
        self.tag = f"{number}, process {windows.get_process(handle)}"
        self.look = look
        self._games = games
        self.watcher: Watcher | None = None
        # The video in the window, None for another page, by its title when that was
        # last read.
        self._shows: str | None = None
        # Whether too many other windows are searched for a game right now.
        self.waits = False
        # The one window that everything is drawn in. It comes onto the screen when
        # the picture's place is first known, and stays until its window closes.
        self.sheet = Sheet(parent, self._attach)
        # Each is only made when its look is first used, and then kept.
        self.text: Overlay | None = None
        self.bar: BarOverlay | None = None
        # Where the score is: at the place that the look has, or on the picture as long
        # as there is no room for it.
        self.place = ON
        self.overlay = self._pick_overlay()
        self.fade = _Fade()
        # What the overlay last showed and where, for while it fades away.
        self.last: tuple[Display, windows.Rect, Picture, float | None] | None = None
        self.notice: Notice | None = None
        # What the notice says, and until when.
        self.news = ""
        self.news_until = 0.0
        # Whether it is about the transparency, which then counts on the field too.
        self.tries_transparency = False
        # The down, its distance and who has the ball; and since when a third down
        # stands there alone, if it does.
        self.last_down: tuple[str, bool | None] | None = None
        self.alone_since: float | None = None
        # What the last update asked about other windows, for when they are looked over,
        # with the answer: whether the place of the score is clear, and whether the
        # game's own window is in front. None if it did not ask.
        self._asked_clear: tuple[_Where, bool] | None = None
        self._asked_front: bool | None = None
        # Whether the score or its notice shows.
        self._is_shown = False
        # What the log has already: the picture's place, and the video and its score.
        self.located = False
        self.reported: tuple[str, str] | None = None
        # And why the score hides, empty while it shows.
        self.why_hidden = ""
        # Last, so that a window whose scorebug could not be made is not followed.
        events.follow(handle)

    @property
    def has_game(self) -> bool:
        """Tell whether there is a game in the window, also while its score hides."""
        source = self.watcher
        if isinstance(source, ChromeWatcher):
            return source.knows_game
        return source is not None and source.picture is not None and not source.lost

    @property
    def is_itself(self) -> bool:
        """Tell whether its window is the game's own, which tells where the picture
        is."""
        return isinstance(self.watcher, OwnWindowWatcher)

    @property
    def is_active(self) -> bool:
        """Tell whether the shortcuts are for this one."""
        if not self.has_game:
            return False
        # The game itself has message boxes, which are windows of their own. Of a
        # browser, another window can have another game.
        if self.is_itself:
            return windows.is_in_front(self.handle)
        return windows.is_active(self.handle)

    @property
    def capture_broke_off(self) -> bool:
        """Tell whether the window is not captured any more, though it should be."""
        return self.watcher is not None and self.watcher.closed.is_set()

    @property
    def is_animating(self) -> bool:
        """Tell whether a fade or the animation of a new down runs, until its end is
        drawn."""
        return not self.fade.is_over or self.overlay.is_changing

    @property
    def refresh_rate(self) -> int:
        """How many pictures each second the monitor shows that the score is on."""
        if self.last is None:
            return windows.USUAL_RATE
        area = self.overlay.body_area(*self.last)
        x, y = area.left + area.width // 2, area.top + area.height // 2
        return windows.get_refresh_rate(x, y)

    def read_title(self) -> None:
        """Read what the window shows. At another video or page, the score is gone at
        once: what it says has nothing to do with that."""
        before, self._shows = self._shows, whats_on(self.handle)
        video, source = self._shows, self.watcher
        if video != before:
            self._vanish()
        if source is None or video is None or video == source.video:
            return
        self._log_hidden(SOMETHING_ELSE, source.video)
        self._keep_game(source)
        source.video = video
        source.new_game(self._games.find_game(video))

    def _vanish(self) -> None:
        """Take the score, its notice and whatever moves away, without a fade."""
        self.fade.go_to(0, time.monotonic(), at_once=True)
        self.overlay.hide()
        self.news_until = 0.0
        if self.notice is not None:
            self.notice.hide()
        self._is_shown = False

    def watch(self) -> None:
        """Start watching the window; raise if Windows does not allow its capture."""
        self.read_title()
        if self._videos is not None and is_youtube_in_chrome(self.handle):
            watcher = ChromeWatcher(self.handle, self._videos)
        elif is_game_itself(self.handle):
            watcher = OwnWindowWatcher(self.handle, self._events.find_rect)
        else:
            watcher = Watcher()
        watcher.tag = self.tag
        watcher.on_news = self._on_news
        watcher.video = self._shows or ""
        game = self._games.find_game(watcher.video)
        if game is not None:
            watcher.new_game(game)
        try:
            watcher.start(self.handle)
        except Exception:
            if game is not None:  # it was handed out for nothing
                self._games.remember(watcher.video, game)
            raise
        self.watcher = watcher

    def let_go_of_capture(self) -> None:
        """Stop capturing the window. Everything else stays."""
        watcher, self.watcher = self.watcher, None
        if watcher is not None:
            self._keep_game(watcher)
            watcher.stop()

    def close(self) -> None:
        """Remove the scorebug for good."""
        self._events.forget(self.handle)
        for each in (self.text, self.bar, self.notice, self.sheet):
            if each is not None:
                each.close()
        # Last, as it is the one that may fail, and the score must not stay for that.
        self.let_go_of_capture()

    def _keep_game(self, watcher: Watcher) -> None:
        """Hand over a game for when its video is back, and forget its downs here."""
        self.last_down = self.alone_since = None
        # Between the stadium screen and the coin toss a game has no score yet.
        if watcher.display is not None or watcher.has_record:
            self._games.remember(watcher.video, watcher.game)

    def _attach(self, area: windows.Rect) -> None:
        """Have our window go with the watched one: where it lies over it, and not
        where it is on the screen, is what it keeps.

        Said again only when that is another place or size. A move of the watched
        window alone takes ours along by itself.
        """
        window = self._window
        if window is None:
            return
        left, top = area.left - window.left, area.top - window.top
        attached = left, top, area.width, area.height
        if attached != self._attached:
            self._attached = attached
            self._events.attach(self.handle, self.sheet.handle, left, top)

    def _pick_overlay(self) -> Overlay | BarOverlay:
        """Return the overlay for the look in use, in the right size."""
        style, art, size = self.look.style, self.look.logos, self.look.share
        if style == BASIC:
            self.text = self.text or Overlay(size, sheet=self.sheet)
            self.text.change(size, self.place)
            return self.text
        self.bar = self.bar or BarOverlay(style, art, size, sheet=self.sheet)
        self.bar.change(style, art, size, self.place)
        return self.bar

    def _pick_place(self, window: windows.Rect, picture: Picture) -> str:
        """Return where the score bug goes: to its chosen place, or on the picture if
        there is no room for it at that place."""
        place = self.look.edge
        if place != ON and self._has_room(place, window, picture):
            return place
        return ON

    def _has_room(self, place: str, window: windows.Rect, picture: Picture) -> bool:
        """Tell whether the whole score bug would be on the screens at this place,
        above the picture or under it.

        The game itself in full screen, or on the small screen, has none: a second
        screen beside it could have room, but that is not where the game is.
        """
        watcher = self.watcher
        if isinstance(watcher, OwnWindowWatcher) and not watcher.beside_allowed:
            return False
        return windows.is_on_screens(self.overlay.needs(window, picture, place))

    def obey(self, actions: list[str], now: float) -> None:
        """Change the look as asked from the keyboard."""
        is_moved = False
        for action in actions:
            match action:
                case keys.NEXT_STYLE:
                    self.look.next_style()
                case _ if self.look.hidden:
                    pass  # there is nothing to see the size of
                case keys.NEXT_LOGO:
                    if self.look.style != BASIC:  # which has no pictures
                        self.look.next_logo()
                case keys.BIGGER:
                    self.look.zoom(1)
                case keys.SMALLER:
                    self.look.zoom(-1)
                case keys.POSITION:
                    self.look.next_place()
                    is_moved = True
                case keys.NORMAL:
                    self.look.reset()
                case keys.HIDE_AT_SNAP:
                    self.look.hide_at_snap = not self.look.hide_at_snap
                    self._say(AT_SNAP[self.look.hide_at_snap], now)
                case keys.TRANSPARENCY:
                    self.look.fade()
                    self._say(TRANSPARENCY.format(self.look.transparency), now)
                    self.tries_transparency = True
        before = self.overlay
        self.overlay = self._pick_overlay()
        if self.overlay is not before:
            before.hide()
        # Last, as the room is that of the style and the size that it has now.
        if is_moved:
            self._say_no_room(now)

    def _say_no_room(self, now: float) -> None:
        """Say so if there is no room at the place that was just chosen."""
        window, source = self._events.find_rect(self.handle), self.watcher
        picture = None if source is None else source.picture
        if self.look.edge == ON or window is None or picture is None:
            return
        if self._pick_place(window, picture) == ON:
            self._say(NO_ROOM[self.look.edge], now)

    def _say(self, text: str, now: float, seconds: float = NOTICE_FOR) -> None:
        """Put a notice over the game for a moment."""
        self.news = text
        self.news_until = now + seconds
        self.tries_transparency = False

    def _hide(self) -> None:
        """Let the score fade away, and draw its notice no more."""
        self._fade_away()
        if self.notice is not None:
            self.notice.hide()

    def _fade_away(self) -> None:
        """Let the score fade away as it last was, whatever became of its window.

        Beside the picture it is gone at once.
        """
        solid = self.fade.go_to(0, time.monotonic(), self.place != ON)
        if solid and self.last is not None:
            self.overlay.show(*self.last, solid)
        else:
            self.overlay.hide()

    def update(self, now: float, is_backup: bool = False) -> None:
        """Show the score as it is now, or hide it.

        The backup also asks for what may have changed without any news.
        """
        self._asked_clear = self._asked_front = None
        self._is_shown = False
        try:
            self._follow(now, is_backup)
        finally:
            # Whichever way it ends: what hides is painted away as well.
            self.sheet.paint()

    def step(self) -> None:
        """Draw what was drawn last, as far as its fade and its animation are by now.

        It looks at nothing else: that is what an update does.
        """
        now = time.monotonic()
        if self.alone_since is not None and self.fade.solid < self.fade.goal:
            self.alone_since = now  # as in an update
        solid = self.fade.go_to(self.fade.goal, now)
        try:
            if self.last is not None and (solid or self.fade.goal):
                self.overlay.show(*self.last, solid)
            else:
                self.overlay.hide()
        finally:
            self.sheet.paint()

    def look_over(self) -> bool:
        """Ask again what the last update asked about other windows; return whether an
        answer is another one, so that an update is due.

        It draws nothing. What shows is put back on top of its window, as a click in a
        full-screen game can put the game there at any time.
        """
        is_new = (
            self._asked_front is not None
            and windows.is_in_front(self.handle) != self._asked_front
        )
        if self._asked_clear is not None:
            where, was_clear = self._asked_clear
            is_new = self._is_clear(*where) != was_clear or is_new
        if self._is_shown:
            windows.keep_above(self.sheet.handle, self.handle)
        return is_new

    def next_change(self, now: float) -> float | None:
        """Return in how many seconds what shows changes by itself, None if nothing
        does or nothing shows."""
        if not self._is_shown:
            return None
        changes = [None if self.watcher is None else self.watcher.next_change()]
        if now < self.news_until:
            changes.append(self.news_until - now)
        if self.last is not None and self.overlay.visible:
            display = self.last[0]
            if display.week is not None and not display.down_text:
                changes.append(find_next_turn(now))
            # While it fades in, that time has not started yet. Another display can have
            # come meanwhile, with no down at all.
            since = self.alone_since if display.down_alone else None
            if since is not None and self.fade.is_over:
                changes.append(since + self.overlay.alone_for - now)
        due = (max(each, 0.0) for each in changes if each is not None)
        return min(due, default=None)

    def _follow(self, now: float, is_backup: bool) -> None:
        """Look at the window and its game, and draw what is to show."""
        watcher = self.watcher
        if watcher is not None:
            # The game stands still while its window is not in front. A video plays on.
            if watcher.video == GAME:
                self._asked_front = windows.is_in_front(self.handle)
            watcher.set_in_front(self._asked_front is not False)
        if isinstance(watcher, OwnWindowWatcher):
            # Also while it is out of sight: its window tells where the picture is.
            watcher.look_at_window(is_backup)
        # Where the window is and its title come from Windows' events, and are not asked
        # for here.
        video, rect = self._shows, self._events.find_rect(self.handle)
        self._window = rect
        if watcher is not None:
            # Another tab may be in front in this browser window.
            watcher.paused = video is None or self.waits
        source = watcher
        if video is None or rect is None or source is None:
            # Nothing is forgotten, so the score is still there on return.
            if rect is None:
                reason = MINIMIZED
            else:
                reason = SOMETHING_ELSE if video is None else NOT_CAPTURED
            # On another tab it is still about the last video.
            before = "" if source is None else source.video
            self._log_hidden(reason, video or before)
            self._hide()
            return
        if isinstance(source, ChromeWatcher):
            source.follow(rect)
        self._report(source)
        self._show(source, rect, now)

    def _show(self, source: Watcher, window: windows.Rect, now: float) -> None:
        """Show the score and the notice over the window, as far as they are to show."""
        # Asked at every update, as a new down can come while the score is hidden.
        down_alone = self._is_down_alone(source.display, now)
        picture = source.picture
        if picture is not None:
            self.sheet.put(find_area(window, picture))
        if picture is None or self.look.hidden or source.lost:
            reason = SWITCHED_OFF if self.look.hidden else NO_PICTURE
            if isinstance(source, ChromeWatcher) and not self.look.hidden:
                if source.is_waiting:
                    self._hide()
                    return
                reason = source.why_no_picture or reason
            self._log_hidden(reason, source.video)
            self._hide()
            return
        # Asked at every update, as the window can move and the screen can change.
        self.place = self._pick_place(window, picture)
        self.overlay.move_to(self.place)
        is_beside = self.place != ON
        # A notice shows even while the score stays away.
        news = self.news if now < self.news_until else ""
        display = source.display
        shown = self._find_percent(source, display)
        if shown and news and self.tries_transparency:
            shown = SOLID - self.look.transparency
        if not shown and not news:
            self._hide()
            return
        # An injury message lies over the end of a score on the picture.
        cut_at = INJURY_LEFT if source.injury_up and not is_beside else None
        if display is not None:
            # The title names the teams; without one, the stadium screen did.
            away, home = find_nicknames(source.video)
            display = dataclasses.replace(
                display,
                week=find_week(source.video),
                away_nickname=away or display.away_nickname,
                home_nickname=home or display.home_nickname,
                shows_league=is_leagues_turn(now),
                down_alone=down_alone,
            )
            records = self._find_league_records(source, display)
            if records is not None:
                # They come before those of the stadium screen.
                display = dataclasses.replace(
                    display, away_record=str(records[0]), home_record=str(records[1])
                )
        if not is_beside and isinstance(source, ChromeWatcher) and source.has_strip:
            # The score would cover it.
            if display is not None and shown:
                self._log_hidden(PRECISE_SEEKING, source.video)
            self._hide()
            return
        if not self._is_on_page(display, window, picture, cut_at):
            if display is not None and shown:
                self._log_hidden(SCROLLED_AWAY, source.video)
            self._hide()
            return
        where = display, window, picture, cut_at
        is_clear = self._is_clear(*where)
        self._asked_clear = where, is_clear
        if not is_clear:
            if display is not None and shown:
                body = self.overlay.body_area(display, window, picture, cut_at)
                self._log_covered(body, window, source.video)
            self._hide()
            return
        if display is None or not shown:
            self._fade_away()
        else:
            # While the key is held, a fade would start over at every new number, and
            # nothing of it would show until the key is let go.
            at_once = is_beside or (bool(news) and self.tries_transparency)
            # Asked only now, as drawing it takes longer than a step of the fade.
            solid = self.fade.go_to(shown / SOLID, time.monotonic(), at_once)
            self.last = display, window, picture, cut_at
            self.overlay.show(*self.last, solid)
            self._log_shown()
        if news:
            self.notice = self.notice or Notice(sheet=self.sheet)
            self.notice.show(news, window, picture)
        elif self.notice is not None:
            self.notice.hide()
        if news or (display is not None and shown):
            self._is_shown = True
            windows.keep_above(self.sheet.handle, self.handle)

    def _find_league_records(
        self, source: Watcher, display: Display
    ) -> tuple[Record, Record] | None:
        """Return both teams' records from the league file, None if it has none.

        It is asked once for each game and its two teams, and the game keeps the answer:
        the file gets the game's result while its score still shows.
        """
        if self.league is None:
            return None
        about = (
            TeamName(display.away_name, display.away_nickname),
            TeamName(display.home_name, display.home_nickname),
            find_season(source.video),
            find_week(source.video),
        )
        game = source.game
        if game.league_asked != about:
            game.league_asked = about
            game.league_records = self.league.find_records(*about)
        return game.league_records

    def _is_on_page(
        self,
        display: Display | None,
        window: windows.Rect,
        picture: Picture,
        cut_at: float | None,
    ) -> bool:
        """Tell whether the scorebug would stay on the page in Chrome, which the user
        can scroll. In every other window it does.

        Above or under the picture it is off the page anyway, so there the picture's
        edge counts.
        """
        if not isinstance(self.watcher, ChromeWatcher):
            return True
        if display is not None:
            area = self.overlay.body_area(display, window, picture, cut_at)
        else:
            # Without a score it is not known how big it would be.
            x, y = self.overlay.middle
            x = round(window.left + picture.left + x * picture.scale)
            y = round(window.top + picture.top + y * picture.scale)
            area = windows.Rect(x, y, 1, 1)
        if self.place != ON:
            edge = round(window.top + picture.find_edge(self.place))
            area = windows.Rect(area.left, edge, area.width, 0)
        return self.watcher.is_on_page(area, window)

    def _is_clear(
        self,
        display: Display | None,
        window: windows.Rect,
        picture: Picture,
        cut_at: float | None,
    ) -> bool:
        """Tell whether no other window lies where the score is, or would be.

        Beside the picture, one behind the game's window may well lie there.
        """
        if display is not None:
            body = self.overlay.body_area(display, window, picture, cut_at)
            if self.place != ON:
                return windows.is_free(self.handle, body)
            return windows.is_clear(self.handle, body, window)
        # Without a score it is not known how wide it would be.
        if self.place != ON:
            needs = self.overlay.needs(window, picture, self.place)
            x, y = needs.left + needs.width // 2, needs.top + needs.height // 2
            return windows.is_free(self.handle, windows.Rect(x, y, 1, 1))
        x = round(window.left + picture.left + self.overlay.middle[0] * picture.scale)
        y = round(window.top + picture.top + self.overlay.middle[1] * picture.scale)
        return windows.is_uncovered(self.handle, x, y)

    def _is_down_alone(self, display: Display | None, now: float) -> bool:
        """Tell whether the down shows without its distance: a new third down does."""
        if display is None or display.flag or not display.down_text:
            return False
        before = self.last_down
        self.last_down = display.down_text, display.away_has_ball
        if before is not None and self.last_down != before:
            self.alone_since = now if display.down == DOWN_ALONE else None
        if self.alone_since is None:
            return False
        if self.fade.solid < self.fade.goal:
            self.alone_since = now  # its time starts once the score is all there
        elif now >= self.alone_since + self.overlay.alone_for:
            self.alone_since = None
        return self.alone_since is not None

    def _find_percent(self, source: Watcher, display: Display | None) -> int:
        """Return how well the score should show over what is on the screen now."""
        if display is None:
            return 0
        if self.place != ON:
            # It covers nothing there, so only a score that may be wrong is gone.
            return 0 if source.may_be_old else SOLID
        # The play is over once its report is up.
        if self.look.hide_at_snap and source.after_snap and not source.report_up:
            return 0
        # Asked last: a scoreboard that is read in between tells of a new down. Then the
        # score would be back in full, though it is to come back over the scoreboard.
        match source.cover:
            case Cover.SCREEN:
                return 0
            case Cover.NOTHING:
                return SOLID
            case Cover.SCOREBOARD:
                return SOLID - self.look.transparency

    def _report(self, source: Watcher) -> None:
        """Log what is new in the window."""
        if source.picture is not None and not self.located:
            self.located = True
            messages.progress(f"Found the game picture: {source.picture}")
        display = source.display
        if display is None:
            return  # without a score it is no game, but a channel or another video
        if self.reported is None or self.reported[0] != source.video:
            messages.progress(f"Watching: {source.video}")
        # The clock changes all the time, so only the score is worth a line.
        if self.reported != (source.video, str(display)):
            self.reported = source.video, str(display)
            messages.progress(f"Score: {display}")

    def _log_hidden(self, reason: str, video: str) -> None:
        """Log why the score of this video hides, if that is new.

        Without a score in the log there is nothing to hide, and a window that closes
        has its own line.
        """
        if reason == self.why_hidden:
            return
        if self.reported is None or self.reported[0] != video:
            return
        if windows.is_open(self.handle):
            self.why_hidden = reason
            messages.progress(f"Hidden: {reason}.")

    def _log_covered(
        self, body: windows.Rect, window: windows.Rect, video: str
    ) -> None:
        """Log that the score hides as another window lies over its place."""
        if not windows.is_visible(self.handle):
            return  # nothing is in front: what was behind it is seen in its place
        if windows.is_cloaked(self.handle):
            self._log_hidden(OTHER_DESKTOP, video)
            return
        if self.why_hidden.endswith(IN_FRONT):
            return  # only the first one is named: another one later is no news
        is_beside = self.place != ON
        over = windows.find_window_over(self.handle, body, is_beside, window)
        if self.is_itself and self._is_of_our_program(over):
            return  # a message box of the game belongs to the game
        app = windows.get_program(over) or UNKNOWN_APP
        self._log_hidden(app + IN_FRONT, video)

    def _is_of_our_program(self, handle: int) -> bool:
        """Tell whether another window belongs to the same running program."""
        return windows.get_process(handle) == windows.get_process(self.handle)

    def _log_shown(self) -> None:
        """Log that the score is back, if the log has why it was hidden."""
        if self.why_hidden:
            self.why_hidden = ""
            messages.progress("Shown again.")
