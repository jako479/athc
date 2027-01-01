"""Read both teams' records from the stadium screen by template matching."""

from functools import cache

from athc.scorebug.display import Record
from athc.scorebug.picture import Image
from athc.scorebug.video.names import CITY_SPACINGS
from athc.scorebug.video.template_matching import Font, assemble, lay_out, likeness

# A season has 16 games, so a team has played 15 at most before the next one. Two ties
# are one more than any team had in the league's seasons 2041 to 2049.
MOST_GAMES, MOST_TIES = 15, 2
# How alike a record and its picture must be, where 1 is the same picture. Measured on
# 52 real records of 8 games on YouTube: the right one is at 0.86 and up, at every
# quality from 144p to 1080p.
SURE = 0.8
# How far both records of a pair must be ahead of their next ones. The right pairs are
# by 0.06 and more from 360p up, and by 0.008 to 0.04 at 144p, where half are not read.
PAIR_LEAD = 0.02
# How far a record must be ahead where the week tells the number of games. The right one
# is by 0.07 and more from 360p up, and by 0.011 and more at 144p.
WEEK_LEAD = 0.01
# How far both records of a pair must be ahead to count against the week. Recordings of
# 5 games, made worse in 12 ways at 7 sizes, never had a right week overruled by this.
OVERRULES = 0.03
# How wide a record is matched, with the empty room beside it: 1-1 is in 1-11 too.
WIDTH = 76
# The regular season ends with this week, and the playoffs with that one.
LAST_WEEK, LAST_PLAYOFF_WEEK = 16, 19

type _Alike = dict[Record, float]


@cache
def _lay_out_records() -> dict[Record, tuple[Image, ...]]:
    """Return every record that a team can have, as the stadium screen shows it."""
    every = (
        Record(wins, games - ties - wins, ties)
        for games in range(MOST_GAMES + 1)
        for ties in range(min(games, MOST_TIES) + 1)
        for wins in range(games - ties + 1)
    )
    return {
        record: tuple(
            page
            for spacing in CITY_SPACINGS
            for page in lay_out(assemble(Font.CITY, str(record), spacing), WIDTH)
        )
        for record in every
    }


def _count_games(record: Record) -> int:
    return record.wins + record.losses + record.ties


def _pick(alike: _Alike) -> tuple[Record, float]:
    """Return the record with the highest number, and how far it is ahead of the next
    one; endlessly if there is no other."""
    best, *others = sorted(alike, key=alike.__getitem__, reverse=True)
    return best, alike[best] - alike[others[0]] if others else float("inf")


def _add_other_team(alike: _Alike, other: _Alike) -> _Alike:
    """Return each record's likeness with the best one that the other team has among
    the records with as many games."""
    best: dict[int, float] = {}
    for record, match in other.items():
        games = _count_games(record)
        best[games] = max(match, best.get(games, match))
    return {
        record: match + best[_count_games(record)] for record, match in alike.items()
    }


def read_records(
    away: Image, home: Image, week: int | None
) -> tuple[Record | None, Record | None]:
    """Read the visitors' and the home team's record from the pictures of their places;
    None for each that cannot be read for sure.

    There are no weeks off, so both teams have played as many games. In the week that
    the video's title has, that is one less than the week.
    """
    if week is not None and LAST_WEEK < week <= LAST_PLAYOFF_WEEK:
        # The game shows 0-0 for everyone then, whatever their season was.
        return None, None
    pages = _lay_out_records()
    of_away, of_home = (
        {record: likeness(place, each) for record, each in pages.items()}
        for place in (away, home)
    )
    best_away, away_lead = _pick(_add_other_team(of_away, of_home))
    best_home, home_lead = _pick(_add_other_team(of_home, of_away))
    lead = min(away_lead, home_lead)
    is_sure = min(of_away[best_away], of_home[best_home]) >= SURE and lead >= PAIR_LEAD
    pair = (best_away, best_home) if is_sure else (None, None)
    if week is None or not 1 <= week <= LAST_WEEK:
        return pair
    if is_sure and _count_games(best_away) != week - 1 and lead >= OVERRULES:
        return pair  # the title is wrong
    return _read_of_week(of_away, week), _read_of_week(of_home, week)


def _read_of_week(alike: _Alike, week: int) -> Record | None:
    """Return a team's record before this week's game, by its own picture alone."""
    left = {
        record: match
        for record, match in alike.items()
        if _count_games(record) == week - 1
    }
    best, lead = _pick(left)
    return best if left[best] >= SURE and lead >= WEEK_LEAD else None
