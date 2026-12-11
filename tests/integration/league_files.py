"""League files for the scheduler's golden cases.

The divisional case is the PNFL's real 2047 final and 2048 opening files, the
final with the `.dat` the game kept beside it. The conference case has no game
file, so its pair is built here from the conference test league's tables with
the lge test builders: a previous season whose results give exactly that
league's standings, and an upcoming season with no game; its previous
season's `.dat` is built with no records. `--snapshot-update` writes the pair
into `data/`; a test keeps the committed files in step with the builder.
"""

from __future__ import annotations

import shutil
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from athc.scheduler.config import load_scheduler_config
from athc.scheduler.domain.league import League
from athc.scheduler.league_files import load_league
from tests.integration.conftest import DATA, EXPECTED
from tests.integration.schedule_validation import Divisions, Expected, metro_pairs
from tests.unit.fbpro98_lge.conftest import (
    ID_C03,
    ID_D03,
    ID_L03,
    ID_R03,
    ID_S03,
    ID_T03,
    build_chunk,
    build_conference_data,
    build_division_data,
    build_game,
    build_league_data,
    build_roster_data,
    build_schedule_data,
    build_team_data,
)
from tests.unit.fbpro98_stats.conftest import build_dat
from tests.unit.scheduler.conftest import (
    CONFERENCES_EAST,
    CONFERENCES_EAST_RANKED,
    CONFERENCES_ODD_EXPECTED,
    CONFERENCES_OVERALL,
    CONFERENCES_WEST,
    CONFERENCES_WEST_RANKED,
    DIVISIONS_EXPECTED,
    DIVISIONS_RULES,
)

STATS_DATA = Path(__file__).resolve().parents[1] / "unit" / "fbpro98_stats" / "data"

# The PNFL's 2048 league as the league published it (git dade898^,
# config/release/leagues/PNFL/standings/2048.league.ini): the 2047 overall
# finish and division finishes. The conference orders and the same-place pairs
# are worked out by hand from them.
OVERALL_2048 = (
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
)
DIVISION_FINISH_2048 = (
    ("Miami", "New England", "Jacksonville", "Buffalo"),
    ("Los Angeles", "Denver", "Las Vegas", "Cincinnati", "Pittsburgh"),
    ("Washington", "Atlanta", "New York", "Philadelphia"),
    ("Chicago", "Minnesota", "Green Bay", "San Francisco", "Seattle"),
)
CONFERENCES_2048 = (
    (
        "Miami",
        "Los Angeles",
        "Denver",
        "Las Vegas",
        "New England",
        "Cincinnati",
        "Jacksonville",
        "Pittsburgh",
        "Buffalo",
    ),
    (
        "Minnesota",
        "Chicago",
        "Washington",
        "Atlanta",
        "Green Bay",
        "New York",
        "San Francisco",
        "Philadelphia",
        "Seattle",
    ),
)
SAME_PLACE_PAIRS_2048 = metro_pairs(
    [
        ("Miami", "Washington"),
        ("Miami", "Chicago"),
        ("New England", "Atlanta"),
        ("New England", "Minnesota"),
        ("Jacksonville", "New York"),
        ("Jacksonville", "Green Bay"),
        ("Buffalo", "Philadelphia"),
        ("Buffalo", "San Francisco"),
        ("Los Angeles", "Washington"),
        ("Los Angeles", "Chicago"),
        ("Denver", "Atlanta"),
        ("Denver", "Minnesota"),
        ("Las Vegas", "New York"),
        ("Las Vegas", "Green Bay"),
        ("Cincinnati", "Philadelphia"),
        ("Cincinnati", "San Francisco"),
        ("Pittsburgh", "Seattle"),
    ]
)
# The unit divisional leagues' teams, divisions and amounts (data/
# divisions.scheduler.toml sets the same), with the 2048 finishes.
EXPECTED_2048 = replace(
    DIVISIONS_EXPECTED,
    divisions=Divisions(
        finish=DIVISION_FINISH_2048,
        same_place_pairs=SAME_PLACE_PAIRS_2048,
        final_week_games=8,  # two per division; a 5-team division strands one
        rules=DIVISIONS_RULES,
    ),
)


@dataclass(frozen=True)
class GoldenCase:
    """A test league: committed, test-owned inputs (the previous and upcoming
    league files, a frozen rules file with every output-affecting key set, the
    seed), what its schedule must hold and the standings its report shows,
    written by hand, and its golden set."""

    league: str
    season: int
    previous: str  # file name in data/: the previous season's final .lge
    upcoming: str  # file name in data/: the upcoming season's .lge
    expected: Expected
    overall: tuple[str, ...]  # the previous season's 1-18 finish
    conferences: tuple[tuple[str, ...], ...]  # each conference's 1-9 order
    seed: int = 0
    # The previous season's .dat; None: one built with no records.
    previous_dat: Path | None = None

    @property
    def rules(self) -> Path:
        return DATA / f"{self.league}.scheduler.toml"

    @property
    def golden_txt(self) -> Path:
        return EXPECTED / f"schedule_{self.season}.txt"

    @property
    def golden_html(self) -> Path:
        return EXPECTED / f"schedule_{self.season}.html"

    @property
    def golden_report(self) -> Path:
        return EXPECTED / f"schedule_{self.season}_report.html"


CASES = (
    GoldenCase(
        "divisions",
        2048,
        "PNFL-2047-after-super-bowl.lge",
        "PNFL-2048-after-week1.lge",
        expected=EXPECTED_2048,
        overall=OVERALL_2048,
        conferences=CONFERENCES_2048,
        previous_dat=STATS_DATA / "PNFL-after-super-bowl.dat",
    ),
    GoldenCase(
        "conferences",
        2029,
        "conferences-previous.lge",
        "conferences-upcoming.lge",
        expected=CONFERENCES_ODD_EXPECTED,  # rotation on: the second-listed host
        overall=CONFERENCES_OVERALL,
        conferences=(CONFERENCES_EAST_RANKED, CONFERENCES_WEST_RANKED),
    ),
)
CASE_BY_LEAGUE = {case.league: case for case in CASES}


def write_league_files(case: GoldenCase, root: Path) -> tuple[Path, Path]:
    """Copy the case's two files to `root/previous/<league>.lge` and
    `root/upcoming/<league>.lge`, the previous season's `.dat` beside its
    file; return the two `.lge` files."""
    files: list[Path] = []
    for kind, name in (("previous", case.previous), ("upcoming", case.upcoming)):
        folder = root / kind
        folder.mkdir(parents=True, exist_ok=True)
        files.append(Path(shutil.copy(DATA / name, folder / f"{case.league}.lge")))
    dat = files[0].with_suffix(".dat")
    if case.previous_dat is None:
        dat.write_bytes(build_dat())
    else:
        shutil.copy(case.previous_dat, dat)
    return files[0], files[1]


def no_warning(line: str) -> None:
    """A case's previous season is finished, so its League hears no warning."""
    raise AssertionError(f"unexpected warning: {line}")


def case_league(case: GoldenCase, root: Path) -> League:
    """The case's League, built the way `generate-schedule` builds it, with the
    case's seed for the coin toss. Input only: a written schedule's metros
    resolve against it; what the schedule must hold is the case's `expected`."""
    previous, upcoming = write_league_files(case, root)
    renames = load_scheduler_config(case.rules).renames.get(case.season, {})
    return load_league(
        previous,
        upcoming,
        renames,
        season=case.season,
        seed=case.seed,
        rules_path=case.rules,
        warn=no_warning,
    )


# --- the built conference league files ----------------------------------------

# Record order, best first. Every pair meets once and the better-placed team
# wins, so the conference finish orders and, with the playoffs below, the
# overall order of CONFERENCES_LEAGUE all follow from it.
RECORD_ORDER = (
    "Texas",
    "Ohio State",
    "Tennessee",
    "Notre Dame",
    "Boston College",
    "Arkansas",
    "LSU",
    "UCLA",
    "Washington",
    "Clemson",
    "Oklahoma",
    "Georgia",
    "Penn State",
    "USC",
    "Colorado",
    "Miami",
    "Oregon",
    "Michigan",
)
# (winner, loser) per round: Texas champion, Tennessee runner-up.
PLAYOFFS = (
    (
        ("Texas", "Ohio State"),
        ("Tennessee", "Boston College"),
        ("Notre Dame", "LSU"),
        ("Arkansas", "UCLA"),
    ),
    (("Texas", "Notre Dame"), ("Tennessee", "Arkansas")),
    (("Texas", "Tennessee"),),
)
WIN, LOSS = 20, 10
# Conference, division and members: team numbers run 1-18 in this order.
STRUCTURE = (
    ("EASTERN", "East", CONFERENCES_EAST),
    ("WESTERN", "West", CONFERENCES_WEST),
)


def conference_league_files() -> tuple[bytes, bytes]:
    """The (previous season, upcoming season) `.lge` bytes."""
    teams = [name for _, _, members in STRUCTURE for name in members]
    number = {name: index for index, name in enumerate(teams, 1)}
    place = {name: index for index, name in enumerate(RECORD_ORDER)}

    def game(first: str, second: str) -> bytes:
        winner, loser = sorted((first, second), key=lambda name: place[name])
        return build_game(number[winner], WIN, number[loser], LOSS)

    regular = [[game(a, b) for a, b in week] for week in _round_robin(teams)]
    playoffs = [
        [
            build_game(number[winner], WIN, number[loser], LOSS)
            for winner, loser in round_
        ]
        for round_ in PLAYOFFS
    ]
    return (
        _lge(number, build_schedule_data(regular, playoffs)),
        _lge(number, build_schedule_data()),
    )


def _round_robin(teams: Sequence[str]) -> list[list[tuple[str, str]]]:
    """Weeks in which every pair meets exactly once (the circle method)."""
    ids = list(teams)
    weeks: list[list[tuple[str, str]]] = []
    for _ in range(len(ids) - 1):
        weeks.append([(ids[i], ids[-1 - i]) for i in range(len(ids) // 2)])
        ids = [ids[0], ids[-1], *ids[1:-1]]
    return weeks


def _lge(number: dict[str, int], schedule: bytes) -> bytes:
    chunks = [build_chunk(ID_L03, build_league_data(len(STRUCTURE)))]
    for conference, division, members in STRUCTURE:
        chunks.append(
            build_chunk(ID_C03, build_conference_data(1, conference.encode()))
        )
        chunks.append(
            build_chunk(ID_D03, build_division_data(len(members), division.encode()))
        )
        for name in members:
            chunks.append(
                build_chunk(ID_T03, build_team_data(number[name], name.encode(), b""))
            )
            chunks.append(build_chunk(ID_R03, build_roster_data(number[name])))
    chunks.append(build_chunk(ID_S03, schedule))
    return b"".join(chunks)


def write_conference_league_files() -> tuple[Path, Path]:
    """Write the built pair into `data/`; returns the two paths."""
    case = CASE_BY_LEAGUE["conferences"]
    paths = (DATA / case.previous, DATA / case.upcoming)
    for path, content in zip(paths, conference_league_files(), strict=True):
        path.write_bytes(content)
    return paths
