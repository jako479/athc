"""Playoff scenarios: what each team still in the race needs to happen, as
sentences, from an exact race's results.

A goal (its division, a playoff berth, a first-round bye) holds in some
results of the games left. Its shortest description is found as a minimal
sum of products ("with any one of these") and a minimal product of sums
("if all of this happens"), both by Quine-McCluskey; the one naming fewer
results is written, the all-of-this form on a tie.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass
from fractions import Fraction

from athc.fbpro98_lge import Conference, LgeFile, ScheduledGame, Team
from athc.fbpro98_standings import Chances, Standings
from athc.standings.race import ConferenceRace, Picture, percent_text
from athc.standings.records import rows_of
from athc.standings.views import conference_names, record

MAX_LINES = 8
"""The most lines a condition lists; past it, only its share is given."""

Term = tuple[int, int]
"""A product or sum of game results as (care mask, value mask): game i is in
it when bit i of the care mask is set, and its result is the home team's win
when bit i of the value mask is set."""


@dataclass(frozen=True, slots=True)
class Condition:
    """One goal's condition: an introductory sentence, then the lines it
    lists (none when the sentence says it all)."""

    intro: str
    items: tuple[str, ...]
    numbered: bool
    """The lines are ways, any one of which will do; else all must happen."""


@dataclass(frozen=True, slots=True)
class Scenario:
    """What one team still in the race needs."""

    team: Team
    heading: str
    """`Baltimore Ravens (6-8)`."""

    conditions: tuple[Condition, ...]


class Names:
    """Team names in sentences: the team name, or the official name when two
    teams of the league share the team name."""

    def __init__(self, lge: LgeFile) -> None:
        shared = Counter(team.name for team in lge.teams)
        self._names = {
            id(team): team.official_name if shared[team.name] > 1 else team.name
            for team in lge.teams
        }
        self._order = {id(team): index for index, team in enumerate(lge.teams)}

    def of(self, team: Team) -> str:
        return self._names[id(team)]

    def order(self, team: Team) -> int:
        """The team's place in the file."""
        return self._order[id(team)]


def two_weeks_left(lge: LgeFile) -> bool:
    """At most two weeks of the regular season are left: its third-from-last
    week has no game left (a season of fewer weeks always)."""
    weeks = lge.unplayed_weeks
    return len(weeks) < 3 or not weeks[-3]


def scenarios_of(
    picture: Picture, lge: LgeFile, standings: Standings
) -> tuple[tuple[Scenario, ...], ...]:
    """Each conference's scenarios, its teams in conference standings order;
    none for a team with every goal settled, and none at all before two
    weeks are left, outside exact mode or after the regular season."""
    names = Names(lge)
    rows = rows_of(lge)
    found: list[tuple[Scenario, ...]] = []
    left = two_weeks_left(lge)
    for label, race in zip(conference_names(lge), picture.conferences, strict=True):
        results = race.results
        if results is None or picture.regular_season_over or not left:
            found.append(())
            continue
        scenarios: list[Scenario] = []
        for team in standings.conference(race.conference):
            goals = _goals(team, race.conference, label, picture.bracket.byes > 0)
            conditions = tuple(
                condition
                for third, base, share in goals
                for condition in _goal(
                    team,
                    race,
                    names,
                    third,
                    base,
                    [share(c) for c in results[id(team)]],
                )
            )
            if conditions:
                heading = f"{team.official_name} ({record(rows[id(team)].overall)})"
                scenarios.append(Scenario(team, heading, conditions))
        found.append(tuple(scenarios))
    return tuple(found)


def describe(
    lead: str,
    true: frozenset[int],
    *,
    team: Team,
    race: ConferenceRace,
    names: Names,
) -> Condition:
    """`lead` (`Baltimore makes the playoffs`) and the condition that holds
    in exactly the results `true` of `race.games` (bit i of a result set
    when `games[i]`'s home team wins), from `team`'s side."""
    count = len(race.games)
    if len(true) == 1 << count:
        return Condition(
            f"{lead.removesuffix(',')}, whatever happens.", (), numbered=False
        )
    words = _Words(team, race, names)
    # A form past these many terms has more than MAX_LINES lines, so its
    # search stops there: the team's own single games share at most two lines,
    # every other term takes one.
    own = sum(1 for game in race.games if game.home is team or game.away is team)
    false = frozenset(range(1 << count)) - true
    forms: list[tuple[int, int, list[_Line]]] = []
    found = _minimal(false, count, MAX_LINES + own)
    if found is not None:
        clauses = _clauses(found)
        forms.append((_literals(clauses), 0, words.all_of_this(clauses)))
    terms = _minimal(true, count, MAX_LINES)
    if terms is not None:
        forms.append((_literals(terms), 1, words.any_one(terms)))
    forms.sort(key=lambda form: form[:2])
    for _, numbered, lines in forms:
        if len(lines) > MAX_LINES:
            continue
        if len(lines) == 1:
            return Condition(f"{lead} if {lines[0].inline}.", (), numbered=False)
        if numbered:
            return Condition(
                f"{lead} with any one of these:",
                tuple(line.listed for line in lines),
                numbered=True,
            )
        return Condition(
            f"{lead} if all of this happens:",
            tuple(f"{line.listed}." for line in lines),
            numbered=False,
        )
    share = percent_text(Fraction(len(true), 1 << count))
    return Condition(
        f"{lead} in {share} of the ways the games left can go; too many to list.",
        (),
        numbered=False,
    )


def minimal_dnf(true: frozenset[int], games: int) -> tuple[Term, ...]:
    """A minimal sum of products holding in exactly the results `true` of
    `games` games: Quine-McCluskey over the games the results depend on,
    the essential prime implicants first, then the prime covering most of
    what is left, fewer games, then the lowest masks."""
    return _minimal(true, games) or ()


def minimal_cnf(true: frozenset[int], games: int) -> tuple[Term, ...]:
    """A minimal product of sums holding in exactly the results `true`: each
    sum holds when some game in it has the result its value mask gives."""
    false = frozenset(range(1 << games)) - true
    return _clauses(_minimal(false, games) or ())


def _clauses(terms: Iterable[Term]) -> tuple[Term, ...]:
    """The sums that reject exactly what `terms` accept."""
    return tuple((care, care & ~value) for care, value in terms)


def _minimal(
    true: frozenset[int], games: int, limit: int | None = None
) -> tuple[Term, ...] | None:
    """`minimal_dnf`; None as soon as it needs more than `limit` terms."""
    depends = 0
    for bit in range(games):
        flag = 1 << bit
        if any((result ^ flag) not in true for result in true):
            depends |= flag
    minterms = frozenset(result & depends for result in true)
    return _cover(minterms, _primes(minterms, depends), depends, limit)


def _primes(minterms: frozenset[int], care: int) -> set[Term]:
    current = {(care, minterm) for minterm in minterms}
    primes: set[Term] = set()
    while current:
        merged: set[Term] = set()
        following: set[Term] = set()
        for mask, value in current:
            bits = mask
            while bits:
                low = bits & -bits
                bits ^= low
                if (mask, value ^ low) in current:
                    following.add((mask & ~low, value & ~low))
                    merged.add((mask, value))
        primes |= current - merged
        current = following
    return primes


def _cover(
    minterms: frozenset[int], primes: set[Term], depends: int, limit: int | None
) -> tuple[Term, ...] | None:
    covers = {prime: frozenset(_expanded(prime, depends)) for prime in primes}
    holders: dict[int, list[Term]] = {}
    for prime, covered in covers.items():
        for minterm in covered:
            holders.setdefault(minterm, []).append(prime)
    chosen = sorted({found[0] for found in holders.values() if len(found) == 1})
    left = set(minterms).difference(*(covers[prime] for prime in chosen))
    while left:
        if limit is not None and len(chosen) >= limit:
            return None
        best = min(
            (prime for prime in primes if prime not in chosen),
            key=lambda prime: (
                -len(covers[prime] & left),
                prime[0].bit_count(),
                prime,
            ),
        )
        chosen.append(best)
        left -= covers[best]
    if limit is not None and len(chosen) > limit:
        return None
    return tuple(chosen)


def _expanded(prime: Term, depends: int) -> Iterator[int]:
    """The results of the games in `depends` that `prime` holds in."""
    care, value = prime
    free = depends & ~care
    subset = free
    while True:
        yield value | subset
        if not subset:
            return
        subset = (subset - 1) & free


def _literals(terms: Iterable[Term]) -> int:
    return sum(care.bit_count() for care, _ in terms)


def _goals(
    team: Team, conference: Conference, label: str, byes: bool
) -> list[tuple[str, str, Callable[[Chances], Fraction]]]:
    """Each goal as (third person, base form, its share)."""
    (division,) = (
        each
        for each in conference.divisions
        if any(member is team for member in each.teams)
    )
    name = " ".join(part for part in (label, division.name) if part)
    goals: list[tuple[str, str, Callable[[Chances], Fraction]]] = [
        (f"wins the {name}", f"win the {name}", lambda chances: chances.division),
        ("makes the playoffs", "make the playoffs", lambda chances: chances.berth),
    ]
    if byes:
        goals.append(
            (
                "gets a first-round bye",
                "get a first-round bye",
                lambda chances: chances.bye,
            )
        )
    return goals


def _goal(
    team: Team,
    race: ConferenceRace,
    names: Names,
    third: str,
    base: str,
    shares: Sequence[Fraction],
) -> list[Condition]:
    """The goal's lines: what makes it sure, then what leaves it to a
    points tie-breaker or a coin toss; none when it is settled."""
    if all(share == 1 for share in shares) or all(share == 0 for share in shares):
        return []
    sure = frozenset(result for result, share in enumerate(shares) if share == 1)
    open_ = frozenset(result for result, share in enumerate(shares) if 0 < share < 1)
    name = names.of(team)
    found: list[Condition] = []
    if sure:
        found.append(
            describe(f"{name} {third}", sure, team=team, race=race, names=names)
        )
    if open_:
        can = "can also" if sure else "can"
        lead = f"{name} {can} {base}, on a points tie-breaker or a coin toss,"
        found.append(describe(lead, open_, team=team, race=race, names=names))
    return found


@dataclass(frozen=True, slots=True)
class _Line:
    """One line of a condition: as listed, and as read inline when it is the
    only one."""

    listed: str
    inline: str


# A game's result: its index in the race's games, and whether the home team
# wins.
_Result = tuple[int, bool]


class _Words:
    """Game results as words, from one team's side."""

    def __init__(self, team: Team, race: ConferenceRace, names: Names) -> None:
        self._team = team
        self._games = race.games
        self._weeks = race.weeks
        self._dated = len(set(race.weeks)) > 1
        self._names = names
        self._members = {
            id(member)
            for division in race.conference.divisions
            for member in division.teams
        }

    def all_of_this(self, clauses: Sequence[Term]) -> list[_Line]:
        """The team's own games grouped, then single results by week and
        file order, then the musts with a choice."""
        own: dict[bool, list[int]] = {True: [], False: []}
        singles: list[_Result] = []
        choices: list[tuple[Term, list[_Result]]] = []
        for clause in clauses:
            results = _results(clause)
            if len(results) > 1:
                choices.append((clause, results))
                continue
            ((index, home_wins),) = results
            game = self._games[index]
            if self._plays(game):
                own[self._winner(index, home_wins) is self._team].append(index)
            else:
                singles.append((index, home_wins))
        groups = sorted(
            (indexes[0], won, indexes) for won, indexes in own.items() if indexes
        )
        lines = [self._own(won, indexes) for _, won, indexes in groups]
        lines += [self._single(result) for result in sorted(singles)]
        choices.sort(key=lambda choice: self._choice_key(*choice))
        lines += [self._choice(results) for _, results in choices]
        return lines

    def any_one(self, terms: Sequence[Term]) -> list[_Line]:
        """One line per way, the team's own games first."""
        lines: list[_Line] = []
        for term in terms:
            text = " and ".join(self._text(result) for result in self._ordered(term))
            lines.append(_Line(text, text))
        return lines

    def _ordered(self, term: Term) -> list[_Result]:
        return sorted(
            _results(term),
            key=lambda result: (not self._plays(self._games[result[0]]), result[0]),
        )

    def _own(self, won: bool, indexes: list[int]) -> _Line:
        if len(indexes) == 1:
            index = indexes[0]
            game = self._games[index]
            home_wins = (game.home is self._team) == won
            return self._single((index, home_wins))
        count = "both" if len(indexes) == 2 else f"all {len(indexes)}"
        verb = "wins" if won else "loses"
        where = ", ".join(self._where(self._team, index) for index in indexes)
        text = f"{self._names.of(self._team)} {verb} {count}: {where}"
        return _Line(text, text)

    def _single(self, result: _Result) -> _Line:
        text = self._text(result)
        if not self._dated:
            return _Line(text, text)
        week = self._weeks[result[0]]
        return _Line(f"Week {week}: {text}", f"{text} in week {week}")

    def _choice(self, results: list[_Result]) -> _Line:
        subject = self._common(results)
        if subject is not None:
            wins = {self._winner(*result) is subject for result in results}
            if len(wins) == 1:
                count = "both" if len(results) == 2 else f"all {len(results)}"
                verb = "lose" if wins.pop() else "win"
                where = ", ".join(self._where(subject, index) for index, _ in results)
                text = f"{self._names.of(subject)} does not {verb} {count} ({where})"
                return _Line(text, text)
        ordered = sorted(
            results,
            key=lambda result: (not self._plays(self._games[result[0]]), result[0]),
        )
        text = ", or ".join(self._text(result) for result in ordered)
        return _Line(text, text)

    def _choice_key(
        self, clause: Term, results: list[_Result]
    ) -> tuple[int, int, int, Term]:
        """The team's own choices first, then the other choices of one team
        in file order, then the rest, each by its first game."""
        first = min(index for index, _ in results)
        subject = self._common(results)
        if subject is None:
            return (2, 0, first, clause)
        rank = 0 if subject is self._team else 1
        return (rank, self._names.order(subject), first, clause)

    def _common(self, results: list[_Result]) -> Team | None:
        """The team a choice is about: the one that plays in each of its
        games (the team itself, then a team of its conference, first when
        two do); None when no team does."""
        games = [self._games[index] for index, _ in results]
        common = [
            team
            for team in (games[0].home, games[0].away)
            if all(game.home is team or game.away is team for game in games)
        ]
        common.sort(
            key=lambda team: (team is not self._team, id(team) not in self._members)
        )
        return common[0] if common else None

    def _text(self, result: _Result) -> str:
        """`Denver beats Pittsburgh`, or from the subject's side `Miami loses
        to Chicago`."""
        winner = self._winner(*result)
        game = self._games[result[0]]
        loser = game.away if winner is game.home else game.home
        name = self._names.of
        if self._subject(*result) is winner:
            return f"{name(winner)} beats {name(loser)}"
        return f"{name(loser)} loses to {name(winner)}"

    def _where(self, subject: Team, index: int) -> str:
        """The game from the subject's side: `vs Las Vegas`, `at Chicago`."""
        game = self._games[index]
        if game.home is subject:
            return f"vs {self._names.of(game.away)}"
        return f"at {self._names.of(game.home)}"

    def _plays(self, game: ScheduledGame) -> bool:
        return game.home is self._team or game.away is self._team

    def _winner(self, index: int, home_wins: bool) -> Team:
        game = self._games[index]
        return game.home if home_wins else game.away

    def _subject(self, index: int, home_wins: bool) -> Team:
        """The team the result is about: the team itself in its own games;
        else the one team of its conference in the game; else the winner."""
        game = self._games[index]
        if self._plays(game):
            return self._team
        inside = [team for team in (game.home, game.away) if id(team) in self._members]
        if len(inside) == 1:
            return inside[0]
        return self._winner(index, home_wins)


def _results(term: Term) -> list[_Result]:
    care, value = term
    return [
        (index, bool(value >> index & 1))
        for index in range(care.bit_length())
        if care >> index & 1
    ]
