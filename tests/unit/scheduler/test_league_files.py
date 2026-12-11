"""The scheduler's League from two league files: conferences, divisions and
names from the upcoming season's `.lge`, standings from the previous season's
`.lge` and the `.dat` beside it, ranked by the standings library; teams
matched by name with the season's renames, the last tiebreak a coin toss
drawn from the run's seed.

Real PNFL files (2046 to 2048) cover the standings against the league's own
published order, and the PCFL's against its games worked by hand; built
`LgeFile` objects cover the shapes and errors no real file holds.
"""

from __future__ import annotations

import random
import shutil
from collections.abc import Sequence
from pathlib import Path

import pytest

from athc.errors import ConfigFileError, FileFormatError
from athc.fbpro98_lge import Conference, Division, Game, LgeFile, Record, Team
from athc.fbpro98_standings import TeamTouchdownRecord
from athc.fbpro98_stats import InvalidStatsError
from athc.scheduler.domain.league import League
from athc.scheduler.league_files import league_from_files, load_league
from athc.scheduler.schedulers.errors import SchedulerError
from tests.unit.fbpro98_lge.conftest import build_empty_roster
from tests.unit.fbpro98_standings.test_rankings import DIVISIONS_PCFL, RANKINGS_PCFL
from tests.unit.fbpro98_stats.conftest import build_dat, build_record

UNIT = Path(__file__).resolve().parents[1]
DATA = UNIT.parent / "integration" / "data"
LGE_DATA = UNIT / "fbpro98_lge" / "data"
STATS_DATA = UNIT / "fbpro98_stats" / "data"
LEAGUE = "divisions"
PREVIOUS_2046 = "PNFL-2046-after-super-bowl"
UPCOMING_2047 = "PNFL-2047-after-week1"
PREVIOUS_2047 = "PNFL-2047-after-super-bowl"
UPCOMING_2048 = "PNFL-2048-after-week1"
# Each previous season's .dat, as the game kept it beside the .lge.
DATS = {
    PREVIOUS_2046: STATS_DATA / "PNFL-2046-after-super-bowl.dat",
    PREVIOUS_2047: STATS_DATA / "PNFL-after-super-bowl.dat",
}
RENAMES_2048 = {"Baltimore": "Los Angeles"}
RENAMES_2047 = {
    "Houston": "Miami",
    "New York A": "Cincinnati",
    "Indianapolis": "Baltimore",
    "New York N": "New York",
}
RULES = Path("scheduler.toml")
SEED = 0  # the run's seed: draws the coin toss

# The 2048 standings as the league published them (the former shipped
# 2048.league.ini): playoff finish, record, strength of schedule.
REAL_2048_OVERALL = [
    "Miami",
    "Minnesota",
    "Los Angeles",
    "Chicago",
    "Denver",
    "Washington",
    "Atlanta",
    "Las Vegas",
    "New England",
    "Green Bay",
    "Cincinnati",
    "New York",
    "San Francisco",
    "Jacksonville",
    "Philadelphia",
    "Pittsburgh",
    "Seattle",
    "Buffalo",
]
REAL_2048_FINISH = {
    "East1": ["Miami", "New England", "Jacksonville", "Buffalo"],
    "West1": ["Los Angeles", "Denver", "Las Vegas", "Cincinnati", "Pittsburgh"],
    "East2": ["Washington", "Atlanta", "New York", "Philadelphia"],
    "West2": ["Chicago", "Minnesota", "Green Bay", "San Francisco", "Seattle"],
}

# The 2047 standings as the league published them (git dade898^,
# config/release/leagues/PNFL/standings/2047.league.ini) in the 2047 names.
# That file's overall section was written with New York A as Baltimore and
# Indianapolis as Cincinnati; with the 2047 renames (New York A -> Cincinnati,
# Indianapolis -> Baltimore) they are fourth and ninth here. Its division
# finishes already use the 2047 names.
OVERALL_2047 = [
    "Pittsburgh",
    "Washington",
    "Minnesota",
    "Cincinnati",
    "Miami",
    "Buffalo",
    "Seattle",
    "San Francisco",
    "Baltimore",
    "Las Vegas",
    "Philadelphia",
    "Chicago",
    "Green Bay",
    "Denver",
    "Jacksonville",
    "Atlanta",
    "New York",
    "New England",
]
FINISH_2047 = {
    "East1": ["Miami", "Buffalo", "Jacksonville", "New England"],
    "West1": ["Pittsburgh", "Cincinnati", "Baltimore", "Las Vegas", "Denver"],
    "East2": ["Washington", "Philadelphia", "Atlanta", "New York"],
    "West2": ["Minnesota", "Seattle", "San Francisco", "Chicago", "Green Bay"],
}


def _files(
    tmp_path: Path, previous: str, upcoming: str, dat: bytes | None = None
) -> tuple[Path, Path]:
    """The two fixtures copied to `previous\\<LEAGUE>.lge` and
    `upcoming\\<LEAGUE>.lge`, with the previous season's `.dat` beside its
    file: its own, else `dat` (a built one with no records by default);
    returns the two `.lge` files."""
    files: list[Path] = []
    for kind, fixture in (("previous", previous), ("upcoming", upcoming)):
        folder = tmp_path / kind
        folder.mkdir()
        files.append(
            Path(shutil.copy(DATA / f"{fixture}.lge", folder / f"{LEAGUE}.lge"))
        )
    target = files[0].with_suffix(".dat")
    if previous in DATS and dat is None:
        shutil.copy(DATS[previous], target)
    else:
        target.write_bytes(build_dat() if dat is None else dat)
    return files[0], files[1]


def _no_warning(line: str) -> None:
    raise AssertionError(f"unexpected warning: {line}")


def _load(
    tmp_path: Path, previous: str, upcoming: str, renames: dict[str, str], season: int
) -> League:
    previous_file, upcoming_file = _files(tmp_path, previous, upcoming)
    return _load_files(previous_file, upcoming_file, renames, season)


def _load_files(
    previous: Path, upcoming: Path, renames: dict[str, str], season: int
) -> League:
    return load_league(
        previous,
        upcoming,
        renames,
        season=season,
        seed=SEED,
        rules_path=RULES,
        warn=_no_warning,
    )


def _coin_toss(names: Sequence[str], seed: int = SEED) -> list[str]:
    """The previous teams, in previous-file order, shuffled from `seed`."""
    tossed = list(names)
    random.Random(seed).shuffle(tossed)
    return tossed


def _finish(league: League) -> dict[str, list[str]]:
    return {
        f"{division.name}{division.conference.number}": [t.metro for t in order]
        for division, order in league.division_standings.items()
    }


def _overall(league: League) -> list[str]:
    return [team.metro for team in league.rankings.overall]


# --- real seasons --------------------------------------------------------------


def test_2048_league_matches_the_real_final_standings(tmp_path: Path) -> None:
    league = _load(tmp_path, PREVIOUS_2047, UPCOMING_2048, RENAMES_2048, 2048)
    assert _overall(league) == REAL_2048_OVERALL
    assert _finish(league) == REAL_2048_FINISH
    assert league.has_divisions
    assert [c.name for c in league.conferences] == ["", ""]
    assert [d.name for d in league.divisions] == ["East", "West", "East", "West"]
    assert [d.expected_size for d in league.divisions] == [4, 5, 4, 5]


def test_2047_league_follows_realignment_and_renames(tmp_path: Path) -> None:
    # 2046 -> 2047: Jacksonville moved to the East; the renamed Cincinnati and
    # Baltimore moved to the West. Finish orders use the 2046 records of the
    # teams now in each division; the overall order follows the 2046 playoffs.
    league = _load(tmp_path, PREVIOUS_2046, UPCOMING_2047, RENAMES_2047, 2047)
    teams = {team.metro: team for team in league.teams}
    assert teams["Jacksonville"].division is not None
    assert teams["Jacksonville"].division.number == 1
    assert {teams["Cincinnati"].division, teams["Baltimore"].division} == {
        teams["Denver"].division
    }
    assert _overall(league) == OVERALL_2047
    assert _finish(league) == FINISH_2047


def test_pcfl_league_from_one_file(tmp_path: Path) -> None:
    # The PCFL's file after its final gives both seasons: its own divisions,
    # and the standings worked out by hand from its games.
    folder = tmp_path / "PCFL"
    folder.mkdir()
    lge = Path(shutil.copy(LGE_DATA / "PCFL-after-super-bowl.lge", folder / "PCFL.lge"))
    shutil.copy(STATS_DATA / "PCFL-after-super-bowl.dat", folder / "PCFL.dat")
    league = _load_files(lge, lge, {}, 2030)
    assert [c.name for c in league.conferences] == ["Western", "Eastern"]
    assert _overall(league) == list(RANKINGS_PCFL)
    assert list(_finish(league).values()) == [list(order) for order in DIVISIONS_PCFL]


def test_unfinished_season_is_a_warning(tmp_path: Path) -> None:
    # The 2048 opening-week file gives the standings: the warning names it,
    # and the League is built from the games played.
    previous, upcoming = _files(tmp_path, UPCOMING_2048, UPCOMING_2048)
    said: list[str] = []
    league = load_league(
        previous,
        upcoming,
        {},
        season=2048,
        seed=SEED,
        rules_path=RULES,
        warn=said.append,
    )
    assert said == [f"{previous}: Season not finished. 142 game(s) not played."]
    assert len(league.teams) == 18


def test_missing_dat_names_it(tmp_path: Path) -> None:
    previous, upcoming = _files(tmp_path, PREVIOUS_2047, UPCOMING_2048)
    previous.with_suffix(".dat").unlink()
    with pytest.raises(FileNotFoundError) as exc:
        _load_files(previous, upcoming, RENAMES_2048, 2048)
    assert Path(str(exc.value.filename)) == previous.with_suffix(".dat")


def test_broken_dat_rejected(tmp_path: Path) -> None:
    previous, upcoming = _files(tmp_path, PREVIOUS_2047, UPCOMING_2048, dat=b"")
    with pytest.raises(InvalidStatsError) as exc:
        _load_files(previous, upcoming, RENAMES_2048, 2048)
    assert exc.value.path == previous.with_suffix(".dat")


def test_dat_of_another_league_rejected(tmp_path: Path) -> None:
    # One team-season rushing record (type 130 + 2) for team 19, with one
    # touchdown: a team the 18-team .lge does not have.
    dat = build_dat([build_record(132, 19, [0, 0, 0, 1])])
    previous, upcoming = _files(tmp_path, PREVIOUS_2047, UPCOMING_2048, dat=dat)
    with pytest.raises(FileFormatError) as exc:
        _load_files(previous, upcoming, RENAMES_2048, 2048)
    assert str(exc.value) == (
        f"{previous.with_suffix('.dat')}: Touchdown record for team 19: "
        "Not a team in the file (18 teams)."
    )


def test_unmatched_previous_team_names_the_renames_table(tmp_path: Path) -> None:
    previous, upcoming = _files(tmp_path, PREVIOUS_2047, UPCOMING_2048)
    with pytest.raises(SchedulerError) as exc:
        _load_files(previous, upcoming, {}, 2048)
    assert str(exc.value) == (
        f"{previous}: Team(s) not in {upcoming}: Baltimore. "
        f"List renamed teams under [renames.2048] in {RULES}."
    )


@pytest.mark.parametrize(
    ("renames", "line"),
    [
        (
            {"Nowhere": "Los Angeles"},
            "Invalid 'Nowhere=Los Angeles' in section 'renames.2048'.",
        ),
        (
            {"Baltimore": "Nowhere"},
            "Invalid 'Baltimore=Nowhere' in section 'renames.2048'.",
        ),
        (
            {"Baltimore": "Denver"},
            "Invalid 'Baltimore=Denver' in section 'renames.2048'.",
        ),
    ],
)
def test_rename_naming_an_unknown_or_taken_team(
    tmp_path: Path, renames: dict[str, str], line: str
) -> None:
    previous, upcoming = _files(tmp_path, PREVIOUS_2047, UPCOMING_2048)
    with pytest.raises(ConfigFileError) as exc:
        _load_files(previous, upcoming, renames, 2048)
    assert str(exc.value) == f"{RULES}: {line}"


def test_every_bad_rename_is_named(tmp_path: Path) -> None:
    previous, upcoming = _files(tmp_path, PREVIOUS_2047, UPCOMING_2048)
    with pytest.raises(ConfigFileError) as exc:
        _load_files(
            previous, upcoming, {"Nowhere": "Los Angeles", "Baltimore": "Nowhere"}, 2048
        )
    assert exc.value.errors == [
        f"{RULES}: Invalid 'Nowhere=Los Angeles' in section 'renames.2048'.",
        f"{RULES}: Invalid 'Baltimore=Nowhere' in section 'renames.2048'.",
    ]


def test_a_name_passed_along_a_chain_of_renames_is_accepted(tmp_path: Path) -> None:
    # Denver becomes Los Angeles and Baltimore takes the name Denver: the
    # 2047 Baltimore's standing (13-3, third overall) belongs to 2048's Denver.
    renames = {"Baltimore": "Denver", "Denver": "Los Angeles"}
    league = _load(tmp_path, PREVIOUS_2047, UPCOMING_2048, renames, 2048)
    assert _overall(league)[2] == "Denver"
    assert _overall(league)[4] == "Los Angeles"
    swap = {"Los Angeles": "Denver", "Denver": "Los Angeles"}
    assert _overall(league) == [swap.get(n, n) for n in REAL_2048_OVERALL]
    assert _finish(league) == {
        k: [swap.get(n, n) for n in v] for k, v in REAL_2048_FINISH.items()
    }


# --- built files -----------------------------------------------------------------

PREVIOUS = Path("previous") / "x.lge"
UPCOMING = Path("upcoming") / "x.lge"
NO_GAMES = Record(0, 0, 0, 0, 0)


def _team(name: str) -> Team:
    return Team(name=name, nickname="", record=NO_GAMES, roster=build_empty_roster())


def _conference(name: str, *divisions: tuple[str, Sequence[Team]]) -> Conference:
    return Conference(
        name=name,
        divisions=[
            Division(name=division, teams=list(teams)) for division, teams in divisions
        ],
    )


def _lge(
    *conferences: Conference,
    weeks: Sequence[Sequence[Game]] = (),
    playoffs: Sequence[Sequence[Game]] = (),
) -> LgeFile:
    return LgeFile(
        conferences=list(conferences),
        weeks=[list(week) for week in weeks],
        playoffs=[list(round_) for round_ in playoffs],
        unplayed_playoffs=[[] for _ in playoffs],
    )


def _nine(prefix: str) -> list[Team]:
    """Teams `<prefix>1` to `<prefix>9`."""
    return [_team(f"{prefix}{i}") for i in range(1, 10)]


def _two_conferences() -> LgeFile:
    """Two conferences of one nine-team division each: a league without
    divisions in the scheduler's terms."""
    return _lge(
        _conference("A", ("Only", _nine("A"))), _conference("B", ("Only", _nine("B")))
    )


def _two_divisions() -> LgeFile:
    """Two conferences of an East (4 teams) and a West (5): a league with
    divisions."""
    a, b = _nine("A"), _nine("B")
    return _lge(
        _conference("A", ("East", a[:4]), ("West", a[4:])),
        _conference("B", ("East", b[:4]), ("West", b[4:])),
    )


def _build(
    previous: LgeFile,
    upcoming: LgeFile | None = None,
    *,
    seed: int = SEED,
    touchdowns: Sequence[TeamTouchdownRecord] = (),
) -> League:
    return league_from_files(
        previous,
        upcoming or _two_conferences(),
        {},
        season=2048,
        seed=seed,
        previous_path=PREVIOUS,
        upcoming_path=UPCOMING,
        rules_path=RULES,
        warn=_no_warning,
        touchdowns=touchdowns,
    )


def _played(
    base: LgeFile,
    weeks: Sequence[Sequence[tuple[str, str, int]]] = (),
    playoffs: Sequence[Sequence[tuple[str, str, int]]] = (),
) -> LgeFile:
    """`base`'s teams with these games, each (winner, loser, margin), the
    winner at home scoring 10 plus the margin to the loser's 10."""
    teams = {team.name: team for team in base.teams}

    def games(rounds: Sequence[Sequence[tuple[str, str, int]]]) -> list[list[Game]]:
        return [
            [Game(teams[won], 10 + by, teams[lost], 10) for won, lost, by in round_]
            for round_ in rounds
        ]

    return _lge(*base.conferences, weeks=games(weeks), playoffs=games(playoffs))


# Every team of the built leagues, in previous-file order, and the two-division
# leagues' divisions.
EIGHTEEN = [f"A{i}" for i in range(1, 10)] + [f"B{i}" for i in range(1, 10)]
DIVISION_MEMBERS = {
    "East1": EIGHTEEN[:4],
    "West1": EIGHTEEN[4:9],
    "East2": EIGHTEEN[9:13],
    "West2": EIGHTEEN[13:],
}


def _tossed(names: Sequence[str]) -> list[str]:
    """`names` in the coin's order."""
    wanted = set(names)
    return [name for name in _coin_toss(EIGHTEEN) if name in wanted]


def test_one_division_per_conference_is_a_league_without_divisions() -> None:
    league = _build(_two_conferences())
    assert not league.has_divisions
    assert league.division_standings == {}
    assert [c.name for c in league.conferences] == ["A", "B"]
    # No game played: every team is level, and the coin orders them all.
    assert _overall(league) == _coin_toss(EIGHTEEN)


def test_coin_toss_orders_a_season_with_no_game_played() -> None:
    # Every team is level on every step, so the shuffle drawn from the seed
    # orders each division's finish and the whole league, with no division
    # place compared across divisions.
    previous = upcoming = _two_divisions()
    league = _build(previous, upcoming)
    assert _finish(league) == {
        key: _tossed(members) for key, members in DIVISION_MEMBERS.items()
    }
    assert _overall(league) == _coin_toss(EIGHTEEN)
    # The same seed gives the same order; another seed another one.
    assert _overall(_build(previous, upcoming)) == _overall(league)
    assert _overall(_build(previous, upcoming, seed=1)) == _coin_toss(EIGHTEEN, 1)


def test_playoff_finish_outranks_record() -> None:
    # A1 beat B9 in the season but B9 won the title over A1; every other team
    # is level and goes by the coin toss.
    previous = _played(
        _two_conferences(), weeks=[[("A1", "B9", 10)]], playoffs=[[("B9", "A1", 10)]]
    )
    rest = [name for name in EIGHTEEN if name not in ("A1", "B9")]
    assert _overall(_build(previous)) == ["B9", "A1", *_tossed(rest)]


def test_champion_then_runner_up_then_losers_by_round_and_record() -> None:
    # A1 beat B1 in the final; A2 (1-0) and B2 (0-1) went out in round 1.
    previous = _played(
        _two_conferences(),
        weeks=[[("A2", "B2", 10)]],
        playoffs=[[("A1", "A2", 10), ("B1", "B2", 10)], [("A1", "B1", 10)]],
    )
    assert _overall(_build(previous))[:4] == ["A1", "B1", "A2", "B2"]


def test_bye_team_ranks_by_the_round_it_went_out() -> None:
    # B1 sits out round 1, then beats A1 in round 2: champion.
    previous = _played(
        _two_conferences(), playoffs=[[("A1", "A2", 10)], [("B1", "A1", 10)]]
    )
    assert _overall(_build(previous))[:3] == ["B1", "A1", "A2"]


@pytest.mark.parametrize(("tough", "weak"), [("A1", "A2"), ("A2", "A1")])
def test_same_record_ranked_by_strength_of_schedule(tough: str, weak: str) -> None:
    # Both 1-1. `tough` beat A3 and lost to A4, who went 1-1 and 2-0: 3/4.
    # `weak` beat A5 and lost to A6, who went 0-2 and 1-1: 1/4.
    previous = _played(
        _two_conferences(),
        weeks=[
            [(tough, "A3", 10), (weak, "A5", 10)],
            [("A4", tough, 10), ("A6", weak, 10)],
            [("A3", "A7", 10), ("A4", "A8", 10), ("A9", "A5", 10), ("A9", "A6", 10)],
        ],
    )
    overall = _overall(_build(previous))
    assert overall.index(tough) < overall.index(weak)


@pytest.mark.parametrize(
    ("margin", "first"),
    [(1, "A5"), (40, "A1")],
    ids=["West runner-up by net points", "East winner by net points"],
)
def test_division_place_is_never_compared_across_divisions(
    margin: int, first: str
) -> None:
    # A1 (first in the East: beat A2, lost to B1) and A5 (second in the West
    # behind A7: beat A6 by 30, lost to A7 by 10) are both 1-1 against
    # opponents of 1-1 together. Of different divisions, they skip division
    # finish and net points decide: A1's +1 - 10 is below A5's +20, its
    # +40 - 10 above.
    previous = _played(
        _two_divisions(),
        weeks=[
            [("A1", "A2", margin), ("A5", "A6", 30)],
            [("B1", "A1", 10), ("A7", "A5", 10)],
        ],
    )
    league = _build(previous, _two_divisions())
    assert _finish(league)["East1"][0] == "A1"
    assert _finish(league)["West1"][:2] == ["A7", "A5"]
    overall = _overall(league)
    second = "A1" if first == "A5" else "A5"
    assert overall.index(first) < overall.index(second)


def test_a_team_that_moved_ranks_by_its_previous_division() -> None:
    # Last season's West: A7 beat A5, A5 beat A6 by 1; A6 beat B1 by 30, B3
    # beat A7, B1 beat B2. A5, A6, A7 and B1 are 1-1; A5 and A6 are level
    # through strength of schedule (1/2 each), and A5 finished above A6 in
    # the West, on head-to-head, although A6's net points (+29) beat A5's
    # (-9). A5 then moves to the East and A4 to the West: the previous
    # divisions still decide.
    previous = _played(
        _two_divisions(),
        weeks=[
            [("A5", "A6", 1), ("A6", "B1", 30)],
            [("A7", "A5", 10), ("B3", "A7", 10), ("B1", "B2", 10)],
        ],
    )
    a, b = _nine("A"), _nine("B")
    upcoming = _lge(
        _conference("A", ("East", [*a[:3], a[4]]), ("West", [a[3], *a[5:]])),
        _conference("B", ("East", b[:4]), ("West", b[4:])),
    )
    league = _build(previous, upcoming)
    # The upcoming East: A5 (1-1) above the three with no game. The upcoming
    # West: A7 above A6 on last season's division record (1-0 to 0-1), then
    # the three with no game, by the coin toss.
    assert _finish(league) == {
        "East1": ["A5", *_tossed(["A1", "A2", "A3"])],
        "West1": ["A7", "A6", *_tossed(["A4", "A8", "A9"])],
        # B3 1-0, B1 1-1, then B4 above B2 (0-1) on division net points.
        "East2": ["B3", "B1", "B4", "B2"],
        "West2": _tossed(DIVISION_MEMBERS["West2"]),
    }
    # B3 1-0; A7 (strength of schedule 2/3), A5 and A6 (1/2), B1 (1/3) 1-1;
    # B2, 0-1, above the teams with no game on strength of schedule; those
    # by the coin toss.
    played = ["B3", "A7", "A5", "A6", "B1", "B2"]
    assert _overall(league) == [
        *played,
        *_tossed([name for name in EIGHTEEN if name not in played]),
    ]


@pytest.mark.parametrize(
    ("touchdowns", "first"),
    [
        ((TeamTouchdownRecord(1, 3, 1), TeamTouchdownRecord(2, 1, 1)), "A1"),
        ((TeamTouchdownRecord(1, 1, 1), TeamTouchdownRecord(2, 3, 1)), "A2"),
    ],
    ids=["A1 up", "A2 up"],
)
def test_net_touchdowns_decide_a_division_finish(
    touchdowns: tuple[TeamTouchdownRecord, ...], first: str
) -> None:
    # A1 and A2 each beat A3 by 10: level through every step but net
    # touchdowns, which order the East and so the overall order. A1 is team
    # 1, A2 team 2.
    previous = _played(_two_divisions(), weeks=[[("A1", "A3", 10), ("A2", "A3", 10)]])
    league = _build(previous, _two_divisions(), touchdowns=touchdowns)
    pair = [first, "A2" if first == "A1" else "A1"]
    assert _finish(league)["East1"][:2] == pair
    assert _overall(league)[:2] == pair


def test_division_finish_ranks_the_upcoming_members_by_previous_season() -> None:
    # Two divisions per conference; the upcoming file swaps A4 and A5 between
    # the A divisions, and each finish ranks its new members on the previous
    # season's games: one round robin, the earlier in `strength` winning.
    strength = ["A5", "A9", "A1", "A2", "A3", "A4", "A6", "A7", "A8"]
    previous = _played(
        _two_divisions(),
        weeks=[
            [
                (winner, loser, 10)
                for i, winner in enumerate(strength)
                for loser in strength[i + 1 :]
            ]
        ],
    )
    a, b = _nine("A"), _nine("B")
    upcoming = _lge(
        _conference("A", ("East", [*a[:3], a[4]]), ("West", [a[3], *a[5:]])),
        _conference("B", ("East", b[:4]), ("West", b[4:])),
    )
    league = _build(previous, upcoming)
    assert league.has_divisions
    # The B teams played no game: the coin toss orders their divisions, and
    # A8 (0-8) stays above them on strength of schedule.
    assert _finish(league) == {
        "East1": ["A5", "A1", "A2", "A3"],
        "West1": ["A9", "A4", "A6", "A7", "A8"],
        "East2": _tossed(DIVISION_MEMBERS["East2"]),
        "West2": _tossed(DIVISION_MEMBERS["West2"]),
    }
    assert _overall(league) == [*strength, *_tossed(EIGHTEEN[9:])]


def test_level_division_members_go_by_the_coin_toss() -> None:
    # No game played, so every team is level; the upcoming file lists each
    # division's members in reverse, and the finish follows the coin toss,
    # neither file's order.
    a, b = _nine("A"), _nine("B")
    upcoming = _lge(
        _conference("A", ("East", a[3::-1]), ("West", a[:3:-1])),
        _conference("B", ("East", b[3::-1]), ("West", b[:3:-1])),
    )
    finish = _finish(_build(_two_divisions(), upcoming))
    assert finish["East1"] == _tossed(["A1", "A2", "A3", "A4"])
    assert finish["West1"] == _tossed(["A5", "A6", "A7", "A8", "A9"])


def test_tied_playoff_game_rejected() -> None:
    base = _two_conferences()
    teams = {team.name: team for team in base.teams}
    previous = _lge(
        *base.conferences, playoffs=[[Game(teams["A1"], 10, teams["A2"], 10)]]
    )
    with pytest.raises(SchedulerError) as exc:
        _build(previous)
    assert str(exc.value) == f"{PREVIOUS}: Playoff round 1: Tied game, A1 10, A2 10."


def test_touchdown_record_for_a_team_not_in_the_file_names_the_previous_file() -> None:
    # Without a .dat path, as built files have none, the previous file.
    with pytest.raises(FileFormatError) as exc:
        _build(_two_conferences(), touchdowns=[TeamTouchdownRecord(19, 1, 0)])
    assert str(exc.value) == (
        f"{PREVIOUS}: Touchdown record for team 19: Not a team in the file (18 teams)."
    )


def test_three_conferences_rejected() -> None:
    upcoming = _lge(
        _conference("A", ("Only", _nine("A"))),
        _conference("B", ("Only", _nine("B")[:5])),
        _conference("C", ("Only", _nine("B")[5:])),
    )
    with pytest.raises(SchedulerError) as exc:
        _build(_two_conferences(), upcoming)
    assert str(exc.value) == f"{UPCOMING}: Expected exactly 2 conferences, got 3."


def test_conference_of_eight_rejected() -> None:
    previous = _lge(
        _conference("A", ("Only", _nine("A"))),
        _conference("B", ("Only", _nine("B")[:8])),
    )
    upcoming = _lge(
        _conference("A", ("Only", _nine("A"))),
        _conference("B", ("Only", _nine("B")[:8])),
    )
    with pytest.raises(SchedulerError) as exc:
        _build(previous, upcoming)
    assert str(exc.value) == f"{UPCOMING}: B must have exactly 9 teams; got 8."


def test_team_name_repeated_in_a_file_rejected() -> None:
    twice = _nine("A")
    twice[8] = _team("A1")
    upcoming = _lge(
        _conference("A", ("Only", twice)), _conference("B", ("Only", _nine("B")))
    )
    with pytest.raises(SchedulerError) as exc:
        _build(_two_conferences(), upcoming)
    assert str(exc.value) == f"{UPCOMING}: Team name repeats: A1."


def test_team_only_in_the_upcoming_file_is_reported() -> None:
    previous = _lge(
        _conference("A", ("Only", _nine("A"))),
        _conference("B", ("Only", _nine("B")[:8])),
    )
    with pytest.raises(SchedulerError) as exc:
        _build(previous, _two_conferences())
    assert str(exc.value) == f"{UPCOMING}: Team(s) not in {PREVIOUS}: B9."
