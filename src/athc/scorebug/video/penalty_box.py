"""Read a penalty off the box below the referee.

The box has two lines, such as "Defensive holding, #2 Jaylin Smith" and "5 yards and
first down". Below it the other team is asked: "Jacksonville please choose:". All of it
is white, in the middle of the picture, and in the same letters as the results of a
play. So it is read as they are, and everything here is in the game's own pixels too.
"""

import csv
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, replace
from functools import cache
from importlib.resources import files

from athc.scorebug.display import Penalty
from athc.scorebug.picture import Image, Picture, best_match, load_image, to_gray
from athc.scorebug.video.play_results import (
    FIRST_STEP,
    LAST_STEP,
    MIN_SCALE,
    SAME,
    SETS,
    closeness,
    is_away,
    load_letters,
    move,
)

# Every penalty that the game knows, as it writes it, and as the networks do. They leave
# out the side, as the guilty team is highlighted.
NAMES = {
    "Personal foul": "Personal Foul",
    "Offensive holding": "Holding",
    "Defensive holding": "Holding",
    "Offensive pass interference": "Pass Interference",
    "Defensive pass interference": "Pass Interference",
    "Delay of game": "Delay of Game",
    "False start": "False Start",
    "Encroachment": "Encroachment",
    "Offsides": "Offside",
    "Illegal Block": "Illegal Block",
    "Illegal formation": "Illegal Formation",
    "Intentional grounding": "Intentional Grounding",
    "Ineligible receiver downfield": "Ineligible Downfield",
    "Fair catch interference": "Fair Catch Interference",
    "More than one forward pass": "Illegal Forward Pass",
    "Forward pass beyond line": "Illegal Forward Pass",
    "Forward pass after ball crossed line": "Illegal Forward Pass",
}
# The ones that name no player.
NAMELESS = "Delay of Game", "Illegal Formation"
# How close what was read must be to one of them.
MIN_NAME_CLOSENESS = 0.7
# Capitals that are read for one another where names are compared: the round ones, and
# those with a stroke at the left, which can look like two l.
CAPITALS = str.maketrans(dict.fromkeys("BDGOQ08", "0") | dict.fromkeys("HKRV", "11"))
# How close it must be to the name of a player, and how much closer than to any other.
# Only a name that is in one of the lists counts. At 0.75 a player in no list was often
# taken for another one.
MIN_PLAYER_CLOSENESS, MIN_PLAYER_LEAD = 0.85, 0.04

# Where "please choose:" can be, x, y, width and height. It is further left or right by
# the name of the team before it.
WORDS_AREA = 200, 300, 260, 50
# How much further right and down the text is than these words say. Measured on
# penalties of 42 videos of all sizes.
WORDS_TO_TEXT = -0.2, 0.2
# The area around the three lines, from this column on and this wide, and where each
# one's letters start: so many rows below the words.
BOX_LEFT, BOX_WIDTH = 20, 600
LINES = -34, -22, 2
ABOVE, BELOW = 40, 16
# How often one penalty is read at most. Each look takes the next set of letters, and is
# only taken while something is missing.
MOST_READS = 6


@dataclass(frozen=True)
class _Player:
    """A player in one of the lists."""

    name: str
    position: str
    # Empty for the players of the reference site, who are only listed by short names.
    team: str = ""


@cache
def _load_players() -> tuple[_Player, ...]:
    """Load the players of both lists, the league's first: each once for every team and
    position he had."""
    players = []
    for name in ("players-league.csv", "players-reference.csv"):
        path = files("athc.scorebug").joinpath("data", name)
        players += [
            _Player(row["Name"], row["Position"], row.get("Team", ""))
            for row in csv.DictReader(path.read_text(encoding="utf-8").splitlines())
        ]
    return tuple(dict.fromkeys(players))


@cache
def _find_team(city: str) -> tuple[_Player, ...]:
    """Return everybody who played for a team of this city."""
    return tuple(each for each in _load_players() if each.team.startswith(f"{city} "))


def _fold(name: str) -> str:
    """Return a name with one letter for all that look alike."""
    return name.translate(CAPITALS).translate(SAME)


@cache
def _sort_by_word() -> dict[str, list[_Player]]:
    """Return the players by each word of their names, as they are compared."""
    players: dict[str, list[_Player]] = {}
    for each in _load_players():
        for word in set(_fold(each.name).split()):
            players.setdefault(word, []).append(each)
    return players


def find_penalty(line: str) -> str:
    """Return the penalty in the first line as the networks write it, empty if it is not
    clear."""
    # It ends at the comma or at the player's number. A letter of it can look like a #.
    parts = line.split(" #")[0].split(",")
    # What shows through the box at its left edge can look like a letter or two.
    read = max(parts, key=len).strip(" .").split()
    ends = [" ".join(read[start:]) for start in range(len(read))]
    close = {
        name: max((closeness(end, name) for end in ends), default=0) for name in NAMES
    }
    best = max(close, key=close.__getitem__)
    return NAMES[best] if close[best] >= MIN_NAME_CLOSENESS else ""


def find_player(first: str, second: str) -> tuple[int | None, str]:
    """Return the number and the name of the guilty player as they were read: after the
    penalty, or in the second line. None and empty without one."""
    for line in (first, second):
        # In some recordings a space looks like a dash.
        words = line.replace("-", " ").split()
        for place, word in enumerate(words[:-1]):
            if word[0] == "#" and len(word) in (2, 3):
                digits = word[1:].translate(SAME)
                is_clear = digits.isascii() and digits.isdigit() and int(digits) > 0
                name = " ".join(words[place + 1 :]).split(",")[0]
                return int(digits) if is_clear else None, name.rstrip(" .")
    return None, ""


def _find_closest(
    read: str, players: Sequence[_Player]
) -> tuple[_Player | None, float]:
    """Return the player whose name is clearly the closest, and how close it is; None
    and 0 if there is none."""
    close = {each.name: closeness(read, _fold(each.name)) for each in players}
    if not close:
        return None, 0
    name = max(close, key=close.__getitem__)
    best = close.pop(name)
    lead = round(best - max(close.values(), default=0), 9)
    if best < MIN_PLAYER_CLOSENESS or lead < MIN_PLAYER_LEAD:
        return None, 0
    return next(each for each in players if each.name == name), best


def know_player(read: str, city: str) -> _Player | None:
    """Return the player whose name was read: one of his team, or one of all who have a
    word of the name, if that is clearly closer. None if it is not clear."""
    read = _fold(read)
    everyone = [each for word in read.split() for each in _sort_by_word().get(word, [])]
    own, own_close = _find_closest(read, _find_team(city) if city else ())
    other, other_close = _find_closest(read, everyone)
    if own is not None and round(other_close - own_close, 9) < MIN_PLAYER_LEAD:
        return own
    return other


def split_name(name: str) -> tuple[str, str]:
    """Return a player's first and last name: "C. J." and "Stroud"."""
    words = name.split()
    count = 1
    while count < len(words) - 1 and words[count].endswith(".") and words[0][-1] == ".":
        count += 1
    return " ".join(words[:count]), " ".join(words[count:])


def _line_up(frame: Image, picture: Picture) -> tuple[Picture, int] | None:
    """Find the exact place of the text by the words below it, and the row where they
    start. None if the picture is too small."""
    if picture.scale < MIN_SCALE:
        return None
    words = load_image("penalty_line_up.png")
    height, width = words.shape
    place = picture.in_game_pixels()
    _, x, y = best_match(to_gray(place.cut_color(frame, *WORDS_AREA)), words)
    x, y = x + WORDS_AREA[0], y + WORDS_AREA[1]

    def fit(moved: Picture) -> float:
        return best_match(to_gray(moved.cut_color(frame, x, y, width, height)), words)[
            0
        ]

    best, step = fit(place), FIRST_STEP
    while step > LAST_STEP:
        has_moved = False
        for right, down in ((step, 0), (-step, 0), (0, step), (0, -step)):
            moved = move(place, right, down)
            match = fit(moved)
            if match > best + 1e-6:
                place, best, has_moved = moved, match, True
        if not has_moved:
            step /= 2
    return move(place, *WORDS_TO_TEXT), y


class PenaltyReader:
    """Reads one penalty, look by look, until nothing is missing.

    Looking takes a moment. Reading takes longer than several pictures are up, so it is
    for a thread of its own, and no look may come meanwhile.
    """

    def __init__(self) -> None:
        self.penalty = Penalty()
        self._reads = 0
        # Whether the player is known, or there is none.
        self._has_player = False
        # How often each number was read. One counts once two looks say the same.
        self._numbers: Counter[int] = Counter()

    @property
    def is_done(self) -> bool:
        """Tell whether another look would bring nothing more."""
        known = self.penalty.name and self.penalty.against_away is not None
        return bool(known and self._has_player) or self._reads >= MOST_READS

    def look(self, frame: Image, picture: Picture) -> Image | None:
        """Cut the box out to be read; None if nothing is missing any more, or the
        picture is too small."""
        found = None if self.is_done else _line_up(frame, picture)
        if found is None:
            return None
        place, row = found
        return place.cut_color(frame, BOX_LEFT, row - ABOVE, BOX_WIDTH, ABOVE + BELOW)

    def read(self, box: Image, away: str, home: str) -> Penalty:
        """Read a box; return what is known of the penalty by now.

        `away` and `home` are the cities of the two teams. What is not clear stays
        empty.
        """
        letters = load_letters(SETS[self._reads % len(SETS)])
        self._reads += 1
        lines = letters.read_centered(box, [ABOVE + line for line in LINES])
        if lines is not None:
            first, second, asked = lines
            self._take(first, second, asked, away, home)
        return self.penalty

    def _take(self, first: str, second: str, asked: str, away: str, home: str) -> None:
        """Fill in what the three lines say and was not known yet."""
        known = self.penalty
        if not known.name:
            known = replace(known, name=find_penalty(first))
        if known.against_away is None:
            # The team that is asked is the other one.
            chooses = is_away(" ".join(asked.split()[:-2]), away, home)
            against = None if chooses is None else not chooses
            known = replace(known, against_away=against)
        if not self._has_player:
            number, name = find_player(first, second)
            if number is not None:
                self._numbers[number] += 1
                if self._numbers[number] < 2:
                    number = None
            if number is not None and known.last_name:
                known = replace(known, number=number)
            city = {True: away, False: home, None: ""}[known.against_away]
            player = know_player(name, city) if name else None
            if player is not None:
                own, last = split_name(player.name)
                known = replace(
                    known,
                    first_name=own,
                    last_name=last,
                    position=player.position,
                    number=known.number or number,
                )
            is_known = bool(known.last_name) and known.number is not None
            self._has_player = is_known or known.name in NAMELESS
        self.penalty = known
