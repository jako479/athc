"""Read the team names by template matching, and settle on them."""

from collections.abc import Callable
from functools import cache

import cv2

from athc.scorebug.picture import Image
from athc.scorebug.teams import CITIES, LETTERED_CITIES, split_teams
from athc.scorebug.video.template_matching import (
    Font,
    assemble,
    has_templates,
    lay_out,
    likeness,
)

# How alike a name and the picture must be, where 1 is the same picture. Of 1186 real
# pictures of 16 cities, from good recordings, from YouTube at 144p to 360p and from
# recordings squeezed like a bad stream, 1156 are at 0.7 or more with the right city and
# one, a blurry Denver, with another. In the other 29 the city is only blocks: 20 are at
# 0.64 and up with the right one, and 9 at 0.698 at most with another. On the stadium
# screen both words of every team in 12 recordings are at 0.82 and up.
SURE = 0.7
# The scoreboard's edge at the left of a name's picture, which is left out.
BOARD_EDGE = 4
# Every city starts at the same place, and is matched together with the empty room up to
# the first number.
BOARD_LEFT, BOARD_WIDTH = 3, 103
# How wide a word of the stadium screen is matched, with the empty room beside it.
STADIUM_WIDTH = 260
# How much further apart its letters are than they are wide, in the city and in the
# nickname. It is one or the other by the recording, so both are tried.
CITY_SPACINGS, NICKNAME_SPACINGS = (4, 2), (2, 1)
READS_TO_BE_SURE = 3
# The average change per pixel, of 255, that still counts as the same picture. While a
# scoreboard stands still, a name changes by 1 or less in 98 of 100 frames of the tests'
# recordings, and by 1.5 at most. Another name can change it by as little as 1.9, from
# one New York to the other, and 4.2, from Dallas to Denver. Another sentence at the
# coin toss changes its picture by 2.5 and more, and another team on the stadium screen
# by 6.
SAME_PICTURE = 1

type Templates = dict[str, tuple[Image, ...]]


@cache
def _lay_out_board(teams: frozenset[tuple[str, str]]) -> Templates:
    """Return every city as the scoreboard shows it, without those that have a letter
    with no template."""
    return {
        city: lay_out(assemble(Font.SCOREBOARD, city), BOARD_WIDTH, BOARD_LEFT)
        for city in sorted({city for city, _ in teams})
        if has_templates(Font.SCOREBOARD, city)
    }


@cache
def _lay_out_stadium(teams: frozenset[tuple[str, str]]) -> tuple[Templates, Templates]:
    """Return every city and every nickname as the stadium screen shows them, in
    capitals, without those that have a letter with no template."""

    def lay_out_all(
        font: Font, words: set[str], spacings: tuple[int, ...]
    ) -> Templates:
        return {
            word: tuple(
                page
                for spacing in spacings
                for page in lay_out(
                    assemble(font, word.upper(), spacing), STADIUM_WIDTH
                )
            )
            for word in sorted(words)
            if has_templates(font, word.upper())
        }

    return (
        lay_out_all(Font.CITY, {city for city, _ in teams}, CITY_SPACINGS),
        lay_out_all(Font.NICKNAME, {name for _, name in teams}, NICKNAME_SPACINGS),
    )


def _compare(area: Image, words: Templates) -> dict[str, float]:
    """Return how alike each word and the area are."""
    return {word: likeness(area, templates) for word, templates in words.items()}


def _pick(alike: dict[str, float]) -> str:
    """Return the word that is most alike; empty if it is not alike enough."""
    best = max(alike, key=alike.__getitem__)
    return best if alike[best] >= SURE else ""


def read_city(name: Image) -> str:
    """Read the city in a picture of a name on the scoreboard, as teams.txt writes it;
    empty if no city is alike enough."""
    return _pick(_compare(name[:, BOARD_EDGE:], _lay_out_board(split_teams())))


def read_team(city: Image, nickname: Image) -> tuple[str, str]:
    """Read a team from the pictures of its two words on the stadium screen.

    Return the city as teams.txt writes it and the nickname in small letters, each empty
    if it cannot be read. A nickname alone that only one city has gives that city.
    """
    teams = split_teams()
    city_words, nickname_words = _lay_out_stadium(teams)
    cities, nicknames = _compare(city, city_words), _compare(nickname, nickname_words)
    # The two together tell more than each alone, so the teams in the file come first.
    pairs = sorted(pair for pair in teams if pair[0] in cities and pair[1] in nicknames)
    its_city, its_nickname = max(
        pairs, key=lambda pair: cities[pair[0]] + nicknames[pair[1]]
    )
    if min(cities[its_city], nicknames[its_nickname]) < SURE:
        its_city, its_nickname = _pick(cities), _pick(nicknames)
    if its_nickname and not its_city:
        homes = {
            # Both ways to write New York are one city.
            LETTERED_CITIES.get(home, (home, ""))[0]
            for home, name in pairs
            if name == its_nickname
        }
        # Of several, the NFL's count: a line of teams.txt can also be split in the
        # wrong place, such as the Lions of Penn State Nittany.
        homes = homes & CITIES.keys() or homes
        if len(homes) == 1:
            its_city = homes.pop()
    return its_city, its_nickname.lower()


def _is_same(one: Image, other: Image) -> bool:
    """Tell whether two pictures show the same, give or take some smearing."""
    if one.shape != other.shape:
        return False
    return cv2.norm(one, other, cv2.NORM_L1) / one.size <= SAME_PICTURE


class TextReader[T]:
    """Reads a picture, or several that belong together, but not again while they stay
    the same.

    Reading takes longer than everything else together, and the names never change.
    """

    def __init__(self, read: Callable[..., T]) -> None:
        self._read = read
        self._last: tuple[tuple[Image, ...], T] | None = None

    def knows(self, *images: Image) -> bool:
        """Tell whether these pictures were read already."""
        return self._last is not None and all(map(_is_same, self._last[0], images))

    def __call__(self, *images: Image) -> T:
        """Return what the pictures say."""
        if self._last is None or not self.knows(*images):
            self._last = tuple(image.copy() for image in images), self._read(*images)
        return self._last[1]


class NameTracker:
    """Settles on one team's name, and changes it only for good reason."""

    def __init__(self, reader: Callable[[Image], str] | None = None) -> None:
        self.name: str | None = None
        self._reader = reader or TextReader(read_city)
        self._last = ""
        self._repeats = 0

    def update(self, image: Image) -> bool:
        """Read the name; return True if the settled name changed.

        The first name settles at once. Another one later on must read the same
        several times in a row.
        """
        read = self._reader(image)
        self._repeats = self._repeats + 1 if read == self._last else 1
        self._last = read
        if not read or read == self.name:
            return False
        if self.name and self._repeats < READS_TO_BE_SURE:
            return False
        self.name = read
        return True

    def settle(self, name: str) -> bool:
        """Take a name that another screen has read; return True if it is a new one.

        It replaces whatever was settled, and reads of another name count anew.
        """
        if not name or name == self.name:
            return False
        self.name = name
        self._last, self._repeats = "", 0
        return True
