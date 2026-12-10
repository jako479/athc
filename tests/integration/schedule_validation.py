"""Parse a written schedule and report and check them against every scheduler
rule.

One validator for every league: `validate_schedule` takes the schedule, the
League its metros resolve against and the case's `Expected` facts, and checks
every rule that applies -- structural rules always, divisional rules when the
league has divisions, and the toggled or configured rules when the case's rules
turn them on. Every amount and count is written by hand per case, never read
from athc's own league or rules code, so a bug there cannot pass for correct.
Used by the golden regression test and by the solved-schedule unit tests,
independently of the solver.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from html import unescape
from itertools import pairwise

from athc.scheduler.domain.league import Division, League, Team
from athc.scheduler.domain.schedule import Game, Schedule

# Must match HtmlScheduleWriter's week-by-week column width.
_HTML_COL_WIDTH = 42

GAMES_PER_WEEK = 9  # 18 teams, all playing every week

# --- A case's facts, written by hand ------------------------------------------


@dataclass(frozen=True)
class SixWeekHomeBalance:
    """`require_home_balance_per_six_weeks` on: its amounts."""

    min_home_per_six_weeks: int
    max_home_per_six_weeks: int


@dataclass(frozen=True)
class StreakCaps:
    """`require_home_away_streak_caps` on: its amounts."""

    max_three_game_home_away_streaks: int
    max_teams_with_home_streak: int
    max_teams_with_away_streak: int


@dataclass(frozen=True)
class HomeAwayRules:
    """Every league's amounts, copied by hand from the case's rules (the rules
    file's key names); None is a rule the rules turn off."""

    max_consecutive_home_or_away: int
    home_balance: SixWeekHomeBalance | None
    require_mixed_home_away_at_season_ends: bool
    streak_caps: StreakCaps | None
    max_consecutive_conference_home_or_away: int  # 0: off
    opening_nonconference_weeks: int  # 0: off


@dataclass(frozen=True)
class DivisionalRules:
    """A divisional league's amounts, copied by hand from the case's rules
    (the rules file's key names)."""

    max_consecutive_divisional: int
    max_three_game_divisional_streaks: int
    max_non_interleaved_divisional_opponents: int
    max_teams_divisional_weeks_1_and_2: int
    five_team_max_divisional_in_9: int
    four_team_max_divisional_in_7: int
    five_team_max_divisional_first_5: int
    five_team_max_divisional_first_6: int
    five_team_max_divisional_first_8: int
    five_team_max_divisional_first_10: int
    four_team_max_divisional_first_4: int
    four_team_max_divisional_first_8: int
    four_team_max_divisional_first_10: int
    four_team_max_teams_open_divisional_pair: int
    five_team_max_teams_open_divisional_pair: int
    max_teams_with_divisional_streak: int
    max_teams_with_two_bunched_rivals: int
    max_close_rematches: int
    require_final_week_divisional: bool
    require_divisional_in_final_two_weeks: bool


@dataclass(frozen=True)
class Divisions:
    """A divisional league's facts."""

    finish: tuple[tuple[str, ...], ...]  # each division's finish, best first
    same_place_pairs: frozenset[frozenset[str]]
    final_week_games: int  # divisional games the final week holds
    rules: DivisionalRules


@dataclass(frozen=True)
class Expected:
    """What a case's schedule must hold, written by hand."""

    weeks: int
    conferences: frozenset[frozenset[str]]  # each conference's members
    conference_games: Mapping[str, int]  # per team: its conference, not division
    nonconference_games: Mapping[str, int]  # per team
    rivalries: frozenset[frozenset[str]]  # the final week's pairs; empty: none
    rival_hosts: frozenset[str] | None  # None: either rival may host
    home_away: HomeAwayRules
    divisions: Divisions | None  # None: a league without divisions


def metro_pairs(pairs: Iterable[tuple[str, str]]) -> frozenset[frozenset[str]]:
    """Name pairs as unordered pairs, as the validator compares them."""
    return frozenset(frozenset(pair) for pair in pairs)


# --- Parsing ------------------------------------------------------------------


def parse_schedule_txt(text: str, league: League) -> Schedule:
    """Parse the `Week N` / `away#home` text format back into a `Schedule`.

    Metros are resolved against `league`, so an unknown or malformed line is a
    hard error rather than a silently dropped game.
    """
    by_metro = {team.metro: team for team in league.teams}
    games: list[Game] = []
    week: int | None = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("Week "):
            week = int(line.removeprefix("Week ").strip())
            continue
        if week is None:
            raise ValueError(f"Game line before any 'Week' header: {line!r}")
        away_metro, sep, home_metro = line.partition("#")
        if sep != "#":
            raise ValueError(f"Malformed game line (expected 'away#home'): {line!r}")
        games.append(
            Game(
                week=week,
                home=_resolve(by_metro, home_metro),
                away=_resolve(by_metro, away_metro),
            )
        )
    return Schedule(games=tuple(games))


def parse_schedule_html(html: str, league: League) -> Schedule:
    """Parse the HTML schedule's week-by-week section back into a `Schedule`.

    Confirms the HTML writer encodes the same games as the text writer. Reads
    only the week-by-week block (two columns, `away at home` per cell); the
    team-by-team block that follows is redundant.
    """
    by_metro = {team.metro: team for team in league.teams}
    pre = html.split("<body><pre>", 1)[1].split("</pre>", 1)[0]
    week_block = pre.split("League Schedule by team", 1)[0]  # drop team-by-team

    games: list[Game] = []
    left_week: int | None = None
    right_week: int | None = None
    for line in week_block.splitlines():
        headers = re.findall(r"<b>Week (\d+)</b>", line)
        if headers:  # e.g. "Week 3 ... Week 4" column pair
            left_week = int(headers[0])
            right_week = int(headers[1]) if len(headers) > 1 else None
            continue
        if "<" in line or " at " not in line:  # nav / title / blank
            continue
        left, right = line[:_HTML_COL_WIDTH].strip(), line[_HTML_COL_WIDTH:].strip()
        if left:
            games.append(_html_game(left, left_week, by_metro))
        if right:
            games.append(_html_game(right, right_week, by_metro))
    return Schedule(games=tuple(games))


def _html_game(cell: str, week: int | None, by_metro: dict[str, Team]) -> Game:
    if week is None:
        raise ValueError(f"Game cell {cell!r} with no week header")
    away, sep, home = cell.partition(" at ")
    if sep != " at ":
        raise ValueError(f"Malformed HTML game cell: {cell!r}")
    return Game(week=week, home=_resolve(by_metro, home), away=_resolve(by_metro, away))


def game_keys(schedule: Schedule) -> set[tuple[int, str, str]]:
    return {(g.week, g.home.metro, g.away.metro) for g in schedule.games}


def _resolve(by_metro: dict[str, Team], metro: str) -> Team:
    team = by_metro.get(metro.strip())
    if team is None:
        raise ValueError(f"Unknown team in schedule: {metro!r}")
    return team


# --- The report -----------------------------------------------------------------


# The report table's columns, in order.
REPORT_COLUMNS = (
    "Team",
    "Overall Rank (1-18)",
    "Sched Rank (1-18)",
    "Avg SOS (1-18)",
    "NC Rank (1-18)",
    "Avg NC SOS (1-18)",
    "Conf Rank (1-9)",
    "Avg NC SOS (1-9)",
    "NC Game Ranks (1-9)",
    "Non-Conference Opponents",
)


def validate_report_html(
    html: str,
    schedule: Schedule,
    overall: Sequence[str],
    conferences: Sequence[Sequence[str]],
) -> None:
    """Assert every row of a written report shows the ranks, orderings and SOS
    values worked out here from `schedule` and the case's standings, written by
    hand: `overall` the 1-18 finish and `conferences` each conference's 1-9
    order. Cells are compared as the report prints them (averages to two
    places)."""
    overall_rank = {metro: rank for rank, metro in enumerate(overall, 1)}
    conference_rank = {
        metro: rank for order in conferences for rank, metro in enumerate(order, 1)
    }
    conference_of = {
        metro: index for index, order in enumerate(conferences) for metro in order
    }
    opponents = {
        metro: [
            (g.away if g.home.metro == metro else g.home).metro
            for g in schedule.games
            if metro in (g.home.metro, g.away.metro)
        ]
        for metro in overall
    }
    nonconference = {
        metro: [o for o in opponents[metro] if conference_of[o] != conference_of[metro]]
        for metro in overall
    }
    # Both orderings rank by the opponents' conference ranks, lowest first,
    # ties by team name: Sched Rank by their total, NC Rank by the
    # non-conference average.
    sched_rank = _ranks(
        overall, lambda metro: sum(conference_rank[o] for o in opponents[metro])
    )
    nc_rank = _ranks(
        overall,
        lambda metro: _mean([conference_rank[o] for o in nonconference[metro]]),
    )

    headers, rows = _report_table(html)
    assert headers == list(REPORT_COLUMNS), "report columns differ"
    assert sorted(row[0] for row in rows) == sorted(overall), (
        "report rows are not every team once"
    )
    for row in rows:
        metro = row[0]
        unique_nc = sorted(set(nonconference[metro]))
        assert row == [
            metro,
            str(overall_rank[metro]),
            str(sched_rank[metro]),
            f"{_mean([overall_rank[o] for o in opponents[metro]]):.2f}",
            str(nc_rank[metro]),
            f"{_mean([overall_rank[o] for o in nonconference[metro]]):.2f}",
            str(conference_rank[metro]),
            f"{_mean([conference_rank[o] for o in nonconference[metro]]):.2f}",
            ",".join(
                str(rank) for rank in sorted(conference_rank[o] for o in unique_nc)
            ),
            ", ".join(unique_nc),
        ], metro


def _report_table(html: str) -> tuple[list[str], list[list[str]]]:
    """The report table's column headers and its rows' cells."""
    # `<th>` or `<th attrs>`, never `<thead>`.
    headers = [unescape(h) for h in re.findall(r"<th(?: [^>]*)?>(.*?)</th>", html)]
    rows = [
        [unescape(cell) for cell in re.findall(r"<td[^>]*>(.*?)</td>", row)]
        for row in re.findall(r'<tr data-index="\d+">(.*?)</tr>', html)
    ]
    return headers, rows


def _ranks(metros: Iterable[str], score: Callable[[str], float]) -> dict[str, int]:
    ordered = sorted(metros, key=lambda metro: (score(metro), metro))
    return {metro: rank for rank, metro in enumerate(ordered, 1)}


def _mean(values: Sequence[int]) -> float:
    return sum(values) / len(values)


# --- The schedule ---------------------------------------------------------------


def _pair(a: Team, b: Team) -> frozenset[str]:
    return frozenset((a.metro, b.metro))


def _games_for(schedule: Schedule, team: Team) -> list[Game]:
    return [g for g in schedule.games if team in (g.home, g.away)]


def _home_games_for(schedule: Schedule, team: Team) -> list[Game]:
    return [g for g in schedule.games if g.home == team]


def _opponent(game: Game, team: Team) -> Team:
    return game.away if game.home == team else game.home


def _same_division(a: Team, b: Team) -> bool:
    # Division-less teams never share one.
    return a.division is not None and a.division == b.division


def _home_pattern(schedule: Schedule, team: Team, weeks: int) -> list[bool]:
    pattern = [False] * weeks
    for game in _home_games_for(schedule, team):
        pattern[game.week - 1] = True
    return pattern


def _divisional_pattern(schedule: Schedule, team: Team, weeks: int) -> list[bool]:
    pattern = [False] * weeks
    for game in _games_for(schedule, team):
        if _same_division(_opponent(game, team), team):
            pattern[game.week - 1] = True
    return pattern


def _count_streaks_of(pattern: Sequence[bool], length: int) -> int:
    # Number of maximal runs of True with length >= `length`.
    count = 0
    run = 0
    for value in pattern:
        if value:
            run += 1
        else:
            if run >= length:
                count += 1
            run = 0
    if run >= length:
        count += 1
    return count


def _divisional_meeting_weeks(schedule: Schedule, team: Team) -> dict[Team, list[int]]:
    weeks: dict[Team, list[int]] = {}
    for game in _games_for(schedule, team):
        opponent = _opponent(game, team)
        if _same_division(opponent, team):
            weeks.setdefault(opponent, []).append(game.week)
    return weeks


def _non_interleaved_count(weeks_by_opp: dict[Team, list[int]]) -> int:
    non_interleaved = 0
    for opponent, weeks in weeks_by_opp.items():
        first, second = sorted(weeks)
        has_between = any(
            first < other < second
            for other_opp, other_weeks in weeks_by_opp.items()
            if other_opp != opponent
            for other in other_weeks
        )
        if not has_between:
            non_interleaved += 1
    return non_interleaved


def _opens_with_divisional_pair(schedule: Schedule, team: Team) -> bool:
    opening = sum(
        1
        for g in _games_for(schedule, team)
        if g.week in (1, 2) and _same_division(_opponent(g, team), team)
    )
    return opening == 2


def validate_schedule(schedule: Schedule, league: League, expected: Expected) -> None:
    """Assert `schedule` obeys every rule that applies to the case `expected`
    describes; `league` resolves its metros. Raises AssertionError on any
    violation."""
    weeks = expected.weeks
    teams = league.teams

    _validate_league(league, expected)
    _validate_structure(schedule, teams, weeks)
    _validate_inventory(schedule, teams, expected)
    _validate_home_balance(schedule, teams, expected)
    _validate_home_away_sequencing(schedule, teams, weeks, expected.home_away)
    _validate_opening_weeks(schedule, expected.home_away)
    _validate_conference_sequence(schedule, teams, expected.home_away)
    _validate_rivalry_week(schedule, weeks, expected)
    if expected.divisions is not None:
        divisions = expected.divisions
        size = {metro: len(order) for order in divisions.finish for metro in order}
        _validate_no_back_to_back(schedule)
        _validate_divisional_sequencing(schedule, teams, weeks, divisions.rules, size)
        _validate_divisional_league_caps(schedule, teams, weeks, divisions.rules)
        _validate_season_ending(schedule, teams, weeks, divisions)


def _validate_league(league: League, expected: Expected) -> None:
    # The checks below sort games by the teams' conferences and divisions, so
    # those must be the case's.
    conferences = {
        frozenset(t.metro for t in league.teams if t.conference == conference)
        for conference in league.conferences
    }
    assert conferences == expected.conferences, "the league's conferences differ"
    finish = expected.divisions.finish if expected.divisions is not None else ()
    members: dict[Division, set[str]] = {}
    for team in league.teams:
        if team.division is not None:
            members.setdefault(team.division, set()).add(team.metro)
    assert {frozenset(m) for m in members.values()} == {
        frozenset(order) for order in finish
    }, "the league's divisions differ"
    assert {
        tuple(t.metro for t in order) for order in league.division_standings.values()
    } == set(finish), "the league's division finishes differ"


def _validate_structure(
    schedule: Schedule, teams: tuple[Team, ...], weeks: int
) -> None:
    assert len(schedule.games) == weeks * GAMES_PER_WEEK, (
        f"expected {weeks * GAMES_PER_WEEK} games, got {len(schedule.games)}"
    )
    for week in range(1, weeks + 1):
        week_games = [g for g in schedule.games if g.week == week]
        assert len(week_games) == GAMES_PER_WEEK, (
            f"week {week}: expected {GAMES_PER_WEEK} games, got {len(week_games)}"
        )
    for game in schedule.games:
        assert game.home != game.away, f"team plays itself in week {game.week}"
    for team in teams:
        played = _games_for(schedule, team)
        assert len(played) == weeks, (
            f"{team.metro}: expected {weeks} games, got {len(played)}"
        )
        week_counts = Counter(g.week for g in played)
        for week in range(1, weeks + 1):
            assert week_counts[week] == 1, (
                f"{team.metro}: expected exactly 1 game in week {week}"
            )
        assert len(_home_games_for(schedule, team)) == weeks // 2, (
            f"{team.metro}: expected {weeks // 2} home games"
        )


def _validate_inventory(
    schedule: Schedule, teams: tuple[Team, ...], expected: Expected
) -> None:
    pair_counts = Counter(_pair(g.home, g.away) for g in schedule.games)

    for i, team_a in enumerate(teams):
        for team_b in teams[i + 1 :]:
            pair = _pair(team_a, team_b)
            if _same_division(team_a, team_b):
                meetings = [g for g in schedule.games if _pair(g.home, g.away) == pair]
                assert len(meetings) == 2, (
                    f"{team_a.metro}/{team_b.metro}: expected 2 divisional meetings"
                )
                assert sum(1 for g in meetings if g.home == team_a) == 1, (
                    f"{team_a.metro}/{team_b.metro}: {team_a.metro} must host once"
                )
            elif team_a.conference == team_b.conference:
                assert pair_counts[pair] == 1, (
                    f"{team_a.metro}/{team_b.metro}: expected 1 conference game"
                )
            else:
                assert pair_counts[pair] <= 1, (
                    f"{team_a.metro}/{team_b.metro}: non-conference pair met twice"
                )

    # The same-place rule: each division place meets the same place in every
    # other-conference division that has that place.
    if expected.divisions is not None:
        for pair in expected.divisions.same_place_pairs:
            assert pair_counts[pair] == 1, (
                f"{'/'.join(sorted(pair))}: same-place game missing"
            )

    for team in teams:
        nonconf = [
            g
            for g in _games_for(schedule, team)
            if g.home.conference != g.away.conference
        ]
        games = expected.nonconference_games[team.metro]
        assert len(nonconf) == games, (
            f"{team.metro}: expected {games} non-conference games, got {len(nonconf)}"
        )


def _validate_home_balance(
    schedule: Schedule, teams: tuple[Team, ...], expected: Expected
) -> None:
    # Each team hosts half its conference games and half its non-conference
    # games (the odd game either way).
    for team in teams:
        conference = expected.conference_games[team.metro]
        nonconference = expected.nonconference_games[team.metro]
        conf_home = sum(
            1
            for g in _home_games_for(schedule, team)
            if g.away.conference == team.conference and not _same_division(g.away, team)
        )
        nonconf_home = sum(
            1
            for g in _home_games_for(schedule, team)
            if g.away.conference != team.conference
        )
        assert conference // 2 <= conf_home <= (conference + 1) // 2, (
            f"{team.metro}: {conf_home} conference home games of {conference}"
        )
        assert nonconference // 2 <= nonconf_home <= (nonconference + 1) // 2, (
            f"{team.metro}: {nonconf_home} non-conference home games of {nonconference}"
        )


def _validate_home_away_sequencing(
    schedule: Schedule, teams: tuple[Team, ...], weeks: int, rules: HomeAwayRules
) -> None:
    cap = rules.max_consecutive_home_or_away
    balance = rules.home_balance
    caps = rules.streak_caps
    for team in teams:
        home = _home_pattern(schedule, team, weeks)
        away = [not h for h in home]

        for start in range(weeks - cap):
            window = slice(start, start + cap + 1)
            assert sum(home[window]) <= cap, (
                f"{team.metro}: >{cap} straight home from week {start + 1}"
            )
            assert sum(away[window]) <= cap, (
                f"{team.metro}: >{cap} straight away from week {start + 1}"
            )

        if balance is not None:
            for start in range(weeks - 5):
                window_home = sum(home[start : start + 6])
                assert (
                    balance.min_home_per_six_weeks
                    <= window_home
                    <= balance.max_home_per_six_weeks
                ), (
                    f"{team.metro} weeks {start + 1}-{start + 6}: {window_home} home "
                    f"games outside [{balance.min_home_per_six_weeks}, "
                    f"{balance.max_home_per_six_weeks}]"
                )

        if rules.require_mixed_home_away_at_season_ends:
            assert 1 <= sum(home[:3]) <= 2, (
                f"{team.metro}: 3-game home/away streak to start the season"
            )
            assert 1 <= sum(home[-3:]) <= 2, (
                f"{team.metro}: 3-game home/away streak to end the season"
            )

        if caps is not None:
            total_streaks = _count_streaks_of(home, 3) + _count_streaks_of(away, 3)
            assert total_streaks <= caps.max_three_game_home_away_streaks, (
                f"{team.metro}: {total_streaks} total 3-game home/away streaks"
            )

    if caps is not None:
        home_streak = away_streak = 0
        for team in teams:
            home = _home_pattern(schedule, team, weeks)
            home_streak += _count_streaks_of(home, 3) >= 1
            away_streak += _count_streaks_of([not h for h in home], 3) >= 1
        assert home_streak <= caps.max_teams_with_home_streak, (
            f"{home_streak} teams with a 3-game home streak"
        )
        assert away_streak <= caps.max_teams_with_away_streak, (
            f"{away_streak} teams with a 3-game away streak"
        )


def _validate_opening_weeks(schedule: Schedule, rules: HomeAwayRules) -> None:
    # Weeks 1..N hold no same-conference game.
    opening = rules.opening_nonconference_weeks
    for game in schedule.games:
        if game.week <= opening:
            assert game.home.conference != game.away.conference, (
                f"week {game.week}: same-conference game in the opening weeks"
            )


def _validate_conference_sequence(
    schedule: Schedule, teams: tuple[Team, ...], rules: HomeAwayRules
) -> None:
    # Along a team's conference games only: no cap + 1 straight home or away.
    cap = rules.max_consecutive_conference_home_or_away
    if cap == 0:
        return
    for team in teams:
        venues = [
            g.home == team
            for g in sorted(_games_for(schedule, team), key=lambda g: g.week)
            if g.home.conference == g.away.conference
        ]
        for start in range(len(venues) - cap):
            assert len(set(venues[start : start + cap + 1])) == 2, (
                f"{team.metro}: >{cap} straight conference games at the same venue"
            )


def _validate_rivalry_week(schedule: Schedule, weeks: int, expected: Expected) -> None:
    if not expected.rivalries:
        return
    final = [g for g in schedule.games if g.week == weeks]
    assert {_pair(g.home, g.away) for g in final} == expected.rivalries, (
        "the final week is not exactly the rivalry pairs"
    )
    if expected.rival_hosts is not None:
        assert {g.home.metro for g in final} == expected.rival_hosts, (
            "wrong rival hosts"
        )


def _validate_no_back_to_back(schedule: Schedule) -> None:
    pair_weeks: dict[frozenset[str], list[int]] = {}
    for game in schedule.games:
        pair_weeks.setdefault(_pair(game.home, game.away), []).append(game.week)
    for pair, pair_week_list in pair_weeks.items():
        ordered = sorted(pair_week_list)
        for first, second in pairwise(ordered):
            assert second - first > 1, (
                f"{'/'.join(sorted(pair))}: back-to-back weeks {first}, {second}"
            )


def _validate_divisional_sequencing(
    schedule: Schedule,
    teams: tuple[Team, ...],
    weeks: int,
    rules: DivisionalRules,
    size: Mapping[str, int],
) -> None:
    # `size`: each team's division size. The model's size split: 5-team
    # divisions take the five_team_* amounts, every other size the four_team_*
    # amounts.
    cap = rules.max_consecutive_divisional
    for team in teams:
        pattern = _divisional_pattern(schedule, team, weeks)

        for start in range(weeks - cap):
            assert sum(pattern[start : start + cap + 1]) <= cap, (
                f"{team.metro}: >{cap} straight divisional from week {start + 1}"
            )

        assert sum(pattern[:3]) <= 2, (
            f"{team.metro}: 3 straight divisional games to start the season"
        )
        assert sum(pattern[-3:]) <= 2, (
            f"{team.metro}: 3 straight divisional games to end the season"
        )

        assert (
            _count_streaks_of(pattern, 3) <= rules.max_three_game_divisional_streaks
        ), f"{team.metro}: too many 3-game divisional streaks"

        if size[team.metro] == 5:
            for start in range(weeks - 8):
                count = sum(pattern[start : start + 9])
                assert count <= rules.five_team_max_divisional_in_9, (
                    f"{team.metro} weeks {start + 1}-{start + 9}: {count} divisional "
                    f"in 9-game span"
                )
            windows = (
                (5, rules.five_team_max_divisional_first_5),
                (6, rules.five_team_max_divisional_first_6),
                (8, rules.five_team_max_divisional_first_8),
                (10, rules.five_team_max_divisional_first_10),
            )
        else:
            if size[team.metro] == 4:
                for start in range(weeks - 6):
                    count = sum(pattern[start : start + 7])
                    assert count <= rules.four_team_max_divisional_in_7, (
                        f"{team.metro} weeks {start + 1}-{start + 7}: {count} "
                        f"divisional in 7-game span"
                    )
            windows = (
                (4, rules.four_team_max_divisional_first_4),
                (8, rules.four_team_max_divisional_first_8),
                (10, rules.four_team_max_divisional_first_10),
            )
        for window, window_cap in windows:
            count = sum(pattern[:window])
            assert count <= window_cap, (
                f"{team.metro}: {count} divisional games in first {window} weeks "
                f"(cap {window_cap})"
            )

        non_interleaved = _non_interleaved_count(
            _divisional_meeting_weeks(schedule, team)
        )
        assert non_interleaved <= rules.max_non_interleaved_divisional_opponents, (
            f"{team.metro}: {non_interleaved} non-interleaved divisional opponents"
        )

    opening = [t for t in teams if _opens_with_divisional_pair(schedule, t)]
    assert len(opening) <= rules.max_teams_divisional_weeks_1_and_2, (
        f"{len(opening)} teams open weeks 1-2 both divisional"
    )
    five = sum(1 for t in opening if size[t.metro] == 5)
    four = len(opening) - five
    assert four <= rules.four_team_max_teams_open_divisional_pair, (
        f"{four} four-team teams open weeks 1-2 both divisional"
    )
    assert five <= rules.five_team_max_teams_open_divisional_pair, (
        f"{five} five-team teams open weeks 1-2 both divisional"
    )


def _validate_divisional_league_caps(
    schedule: Schedule, teams: tuple[Team, ...], weeks: int, rules: DivisionalRules
) -> None:
    div_streak = bunched = 0
    for team in teams:
        div_streak += (
            _count_streaks_of(_divisional_pattern(schedule, team, weeks), 3) >= 1
        )
        bunched += (
            _non_interleaved_count(_divisional_meeting_weeks(schedule, team)) >= 2
        )
    assert div_streak <= rules.max_teams_with_divisional_streak, (
        f"{div_streak} teams with a 3-game divisional streak"
    )
    assert bunched <= rules.max_teams_with_two_bunched_rivals, (
        f"{bunched} teams with 2 non-interleaved rivals"
    )

    meeting_weeks: dict[frozenset[str], list[int]] = {}
    for game in schedule.games:
        meeting_weeks.setdefault(_pair(game.home, game.away), []).append(game.week)
    close = sum(
        1 for w in meeting_weeks.values() if len(w) == 2 and abs(w[0] - w[1]) <= 2
    )
    assert close <= rules.max_close_rematches, f"{close} rematches within a 3-week span"


def _validate_season_ending(
    schedule: Schedule, teams: tuple[Team, ...], weeks: int, divisions: Divisions
) -> None:
    rules = divisions.rules
    if rules.require_final_week_divisional:
        final_divisional = sum(
            1
            for g in schedule.games
            if g.week == weeks and _same_division(g.home, g.away)
        )
        assert final_divisional == divisions.final_week_games, (
            f"week {weeks}: {final_divisional} divisional games, "
            f"expected {divisions.final_week_games}"
        )
    if rules.require_divisional_in_final_two_weeks:
        for team in teams:
            late = [
                g for g in _games_for(schedule, team) if g.week in (weeks - 1, weeks)
            ]
            assert any(_same_division(_opponent(g, team), team) for g in late), (
                f"{team.metro}: no divisional game in the final 2 weeks"
            )
