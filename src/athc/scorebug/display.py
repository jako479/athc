"""What a driver tells the display, whether it reads a video or the game itself."""

from dataclasses import dataclass, replace
from enum import Enum

# The play clock is set to this at the snap and at the end of a play. After a time-out
# it starts at 90, and is cut to this when the score screen goes away.
FULL_PLAY_CLOCK = 40
# In overtime none of the four has the box: the game draws it around the OT of the word
# TOTAL, right of the 4. That counts as a fifth quarter here.
OVERTIME = 5
# Yards to go when it says GOAL, near the end zone.
GOAL = 0
# The column where the box of an injury message starts, in game coordinates. It is as
# wide whatever the message says.
INJURY_LEFT = 375
# What of a score changes by itself, also while anything is animated.
CLOCKS = ("seconds_left", "play_clock", "play_clock_in_play")


class Play(Enum):
    """What the score screen announces."""

    NORMAL = "normal"
    KICKOFF = "kickoff"
    EXTRA_POINT = "extra point"
    # Announced like an extra point. Only the button of the play-calling screen tells
    # them apart, so the clock never hears of this one.
    TWO_POINT = "two-point play"


class Cover(Enum):
    """What a score on top would lie on."""

    # The field, and whatever else it may lie on.
    NOTHING = "nothing"
    SCOREBOARD = "scoreboard"
    # Statistics, the coin toss or one of the game's own screens.
    SCREEN = "screen"


def ordinal(number: int) -> str:
    """Return "1st", "2nd" and so on."""
    ending = {1: "st", 2: "nd", 3: "rd"}.get(number, "th")
    return f"{number}{ending}"


@dataclass(frozen=True, slots=True)
class Record:
    """How many games a team has won, lost and tied."""

    wins: int
    losses: int
    ties: int = 0

    def __str__(self) -> str:
        """Return it as the game writes it, such as "9-2", or "7-6-1" with a tie."""
        ties = f"-{self.ties}" if self.ties else ""
        return f"{self.wins}-{self.losses}{ties}"


@dataclass(frozen=True)
class Penalty:
    """What is known of a penalty. What is not known yet, or never will be, is empty."""

    # What it is, such as "Holding".
    name: str = ""
    # Whether the visitors are the guilty team.
    against_away: bool | None = None
    # The guilty player, who is only shown with a name.
    first_name: str = ""
    last_name: str = ""
    position: str = ""
    number: int | None = None


@dataclass(frozen=True)
class Touchdown:
    """What is known of a touchdown."""

    # Whether the visitors scored it.
    by_away: bool
    # Who scored it, if that is known.
    first_name: str = ""
    last_name: str = ""


@dataclass(frozen=True)
class FieldGoal:
    """What is known of a field goal that is about to be tried."""

    # Whether the visitors kick.
    by_away: bool
    # How far it is, if that is known.
    yards: int | None = None
    # Who kicks, if that is known.
    first_name: str = ""
    last_name: str = ""


@dataclass(frozen=True)
class Wind:
    """The wind in the stadium."""

    # In miles per hour.
    speed: int
    # Where it comes from, such as "SW"; empty if that is not known.
    direction: str = ""


@dataclass(frozen=True)
class Display:
    """What the overlay shows."""

    away_name: str
    away_points: int
    home_name: str
    home_points: int
    quarter: int | None = None
    seconds_left: int | None = None
    away_timeouts: int | None = None
    home_timeouts: int | None = None
    down: int | None = None
    # Yards to go; 0 stands for "goal".
    to_go: int | None = None
    play_clock: int | None = None
    away_has_ball: bool | None = None
    week: int | None = None
    # From the video title, for cities with more than one team.
    away_nickname: str = ""
    home_nickname: str = ""
    # What the last score screen announced. A kickoff, an extra point and a two-point
    # play have no down.
    play: Play = Play.NORMAL
    # Whether the league's name has its turn where the week stands.
    shows_league: bool = False
    # What most networks show for the play clock during a play, when there is none.
    play_clock_in_play: int | None = None
    # Whether the down shows without the distance.
    down_alone: bool = False
    # Whether FLAG shows in place of the down: a penalty was called.
    flag: bool = False
    # What is known of that penalty so far. Without a flag it does not count.
    penalty: Penalty | None = None
    # A touchdown that was just scored, while the points are already the new ones. Its
    # graphic runs once, when this is first there.
    touchdown: Touchdown | None = None
    # A field goal that is about to be tried, and the wind. Each is up as long as it is
    # there. But some networks never show the wind, and where the tab needs its place,
    # it is over once the tab comes.
    field_goal: FieldGoal | None = None
    wind: Wind | None = None
    # Each team's wins and losses, such as "11-2", or "5-6-1" with a tie; empty if there
    # is none to show.
    away_record: str = ""
    home_record: str = ""

    @property
    def points(self) -> tuple[int, int]:
        """Return the points of the visitors and the home team."""
        return self.away_points, self.home_points

    @property
    def down_text(self) -> str:
        """Return the down and distance, such as "1st & 10"; empty if not known."""
        if self.flag:
            return "FLAG"
        if self.down is None or self.to_go is None:
            return ""
        if self.down_alone:
            return f"{ordinal(self.down)} Down"
        return f"{ordinal(self.down)} & {self.to_go or 'Goal'}"

    def __str__(self) -> str:
        return (
            f"{self.away_name} {self.away_points}, {self.home_name} {self.home_points}"
        )


def clocks_of(display: Display) -> dict[str, int | None]:
    """Return what the clocks of a score show."""
    return {name: getattr(display, name) for name in CLOCKS}


def is_same_but_clocks(one: Display, other: Display) -> bool:
    """Tell whether two scores are the same but for their clocks."""
    return replace(one, **clocks_of(other)) == other
