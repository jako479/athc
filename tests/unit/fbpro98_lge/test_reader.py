"""Tests for athc.fbpro98_lge.reader.

Real fixtures in data/ (8, 10, 12, 18, 28 and 30 teams) cover whole-file
parsing; built bytes cover the limits and edge cases no real file holds.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from athc import gametext
from athc.fbpro98_lge import (
    Conference,
    Division,
    InvalidLgeError,
    LgeFile,
    Record,
    RosterPlayer,
    Team,
    parse_lge,
    read_lge,
)
from tests.unit.fbpro98_lge.conftest import (
    CHUNK_HEADER,
    DIVISION_BASE_SIZE,
    ID_C03,
    ID_D03,
    ID_L03,
    ID_R03,
    ID_S03,
    ID_T03,
    NAME_SIZE,
    TEAM_TEXT_SIZE,
    build_empty_roster,
)

FIXTURE_DIR = Path(__file__).resolve().parent / "data"
LEAGUE = "PNFL"
# The PNFL's 2047 season: before week 1, after week 16 (the regular season's
# last), after the Super Bowl.
BEFORE_WEEK1 = "PNFL-before-week1.lge"
WEEK16 = "PNFL-after-week16.lge"
SUPER_BOWL = "PNFL-after-super-bowl.lge"
# Every real file in data/.
REAL_FILES = (
    "08_TEAMS.lge",
    "10_TEAMS.LGE",
    "12_TEAMS.LGE",
    "PNFL.lge",
    "NFLPA94.lge",
    "NFLPI97R.LGE",
    "NFLPA93E.LGE",
    "_default.lge",
    BEFORE_WEEK1,
    WEEK16,
    SUPER_BOWL,
    "PNFL-2043-after-super-bowl.lge",
    "PNFL-2046-after-super-bowl.lge",
    "PNFL-2048-after-week16.lge",
    "PNFL-2049-after-week13.lge",
    "PNFL-2049-after-week14.lge",
    "PNFL-2049-after-week15.lge",
    "PNFL-after-round1.lge",
    "PNFL-after-round2.lge",
    "PCFL-after-super-bowl.lge",
)
NO_GAMES = Record(0, 0, 0, 0, 0)
NO_CAMP = [[0] * 8 for _ in range(8)]
# The rating weights of lge.md section 6.
SPEC_TABLE = bytes.fromhex(
    "11 22 53 42 23 21 12 54 23 21 14 25 "
    "23 21 14 52 23 31 15 14 23 22 13 52 "
    "32 22 12 53 15 22 12 52 33 22 11 44 "
    "25 22 11 52 22 21 23 44 43 31 22 14 "
    "22 31 24 24 11 16 12 71 11 16 12 71"
)

# Chunk positions in the default one-team built file.
L03, C03, D03, T03, R03, S03 = range(6)


def _parse_fixture(filename: str) -> LgeFile:
    # Parsed from bytes: the stock fixtures keep the game's upper-case names.
    return parse_lge((FIXTURE_DIR / filename).read_bytes())


def _shape(lge: LgeFile) -> tuple[tuple[int, ...], ...]:
    return tuple(
        tuple(len(division.teams) for division in conference.divisions)
        for conference in lge.conferences
    )


def _teams(lge: LgeFile) -> list[Team]:
    return [
        team
        for conference in lge.conferences
        for division in conference.divisions
        for team in division.teams
    ]


def _only_team(lge: LgeFile) -> Team:
    return lge.conferences[0].divisions[0].teams[0]


def _names(team: Team) -> tuple[str, str]:
    return team.name, team.nickname


# --- real files ---

# PNFL.lge's tree: conference name, then each division's name and teams
# (name, nickname, record) in file order (rosters are checked separately
# below).
PNFL_TREE = (
    (
        "",
        (
            (
                "East",
                (
                    ("Jacksonville", "Jaguars", Record(5, 1, 0, 164, 112)),
                    ("San Diego", "Chargers", Record(4, 2, 0, 145, 105)),
                    ("New England", "Patriots", Record(2, 4, 0, 114, 155)),
                    ("Miami", "Dolphins", Record(2, 4, 0, 144, 154)),
                ),
            ),
            (
                "West",
                (
                    ("Denver", "Broncos", Record(2, 4, 0, 131, 157)),
                    ("Las Vegas", "Raiders", Record(3, 3, 0, 132, 129)),
                    ("Cincinnati", "Bengals", Record(2, 4, 0, 138, 149)),
                    ("Baltimore", "Ravens", Record(4, 2, 0, 166, 137)),
                    ("Pittsburgh", "Steelers", Record(3, 3, 0, 137, 119)),
                ),
            ),
        ),
    ),
    (
        "",
        (
            (
                "East",
                (
                    ("Atlanta", "Falcons", Record(4, 2, 0, 130, 122)),
                    ("New York", "Giants", Record(1, 5, 0, 121, 164)),
                    ("Philadelphia", "Eagles", Record(3, 3, 0, 138, 149)),
                    ("Washington", "Redskins", Record(2, 4, 0, 92, 129)),
                ),
            ),
            (
                "West",
                (
                    ("Green Bay", "Packers", Record(2, 4, 0, 113, 137)),
                    ("Chicago", "Cardinals", Record(3, 3, 0, 179, 135)),
                    ("Detroit", "Lions", Record(2, 4, 0, 90, 129)),
                    ("Minnesota", "Vikings", Record(6, 0, 0, 156, 103)),
                    ("San Francisco", "49ers", Record(4, 2, 0, 159, 164)),
                ),
            ),
        ),
    ),
)


def _tree(lge: LgeFile):
    return tuple(
        (
            conference.name,
            tuple(
                (
                    division.name,
                    tuple(
                        (team.name, team.nickname, team.record)
                        for team in division.teams
                    ),
                )
                for division in conference.divisions
            ),
        )
        for conference in lge.conferences
    )


def test_custom_league():
    # Empty conference names and several team names carry leftover text after
    # the NUL. Records are from six played weeks, as on the game's Week Seven
    # standings screen. The games themselves are checked below.
    assert _tree(read_lge(LEAGUE, FIXTURE_DIR)) == PNFL_TREE


def test_teams_are_in_file_order():
    assert tuple(team.name for team in read_lge(LEAGUE, FIXTURE_DIR).teams) == (
        "Jacksonville",
        "San Diego",
        "New England",
        "Miami",
        "Denver",
        "Las Vegas",
        "Cincinnati",
        "Baltimore",
        "Pittsburgh",
        "Atlanta",
        "New York",
        "Philadelphia",
        "Washington",
        "Green Bay",
        "Chicago",
        "Detroit",
        "Minnesota",
        "San Francisco",
    )


@pytest.mark.parametrize(
    ("filename", "shape"),
    [
        ("08_TEAMS.lge", ((4, 4),)),
        ("10_TEAMS.LGE", ((3, 4, 3),)),
        ("12_TEAMS.LGE", ((4, 4, 4),)),
        ("PNFL.lge", ((4, 5), (4, 5))),
        ("NFLPA94.lge", ((5, 4, 5), (5, 5, 4))),
        ("NFLPI97R.LGE", ((5, 5, 5), (5, 5, 5))),
        # Grouped by chunk kind.
        ("NFLPA93E.LGE", ((5, 4, 5), (5, 5, 4))),
        ("_default.lge", ((5, 5, 5), (5, 5, 5))),
    ],
)
def test_league_shape(filename: str, shape: tuple[tuple[int, ...], ...]):
    assert _shape(_parse_fixture(filename)) == shape


@pytest.mark.parametrize(
    ("filename", "conferences", "divisions"),
    [
        ("08_TEAMS.lge", ("",), ("Eastern", "Western")),
        (
            "10_TEAMS.LGE",
            ("",),
            ("North America - West", "North America - East", "Europe"),
        ),
        ("12_TEAMS.LGE", ("",), ("Atlantic", "Central", "Pacific")),
        (
            "NFLPA94.lge",
            ("American", "National"),
            ("Eastern", "Central", "Western") * 2,
        ),
        # Conference names carry leftover text after the NUL.
        (
            "NFLPI97R.LGE",
            ("American", "National"),
            ("Eastern", "Central", "Western") * 2,
        ),
        (
            "_default.lge",
            ("American", "National"),
            ("Eastern", "Central", "Western") * 2,
        ),
    ],
)
def test_stock_league_names(
    filename: str, conferences: tuple[str, ...], divisions: tuple[str, ...]
):
    lge = _parse_fixture(filename)
    assert tuple(conference.name for conference in lge.conferences) == conferences
    assert (
        tuple(
            division.name
            for conference in lge.conferences
            for division in conference.divisions
        )
        == divisions
    )


@pytest.mark.parametrize(
    ("filename", "number", "official_name"),
    [
        ("08_TEAMS.lge", 5, "British Columbia Bobcats"),  # 16-character name
        ("10_TEAMS.LGE", 10, "London Kings"),
        ("12_TEAMS.LGE", 10, "Denver Gold"),
        ("NFLPA94.lge", 12, "Los Angeles (A) Raiders"),
        ("NFLPA93E.LGE", 12, "Los Angeles Raiders"),
        ("NFLPA93E.LGE", 28, "San Francisco 49ers"),
        ("_default.lge", 11, "Denver Stallions"),
        ("_default.lge", 26, "St. Louis Billy Goats"),
        ("NFLPI97R.LGE", 17, "Dallas Cowboys"),  # leftover text after the NUL
        ("NFLPI97R.LGE", 30, "St Louis Rams"),  # last team; leftover text
    ],
)
def test_stock_league_teams(filename: str, number: int, official_name: str):
    assert _parse_fixture(filename).teams[number - 1].official_name == official_name


def test_read_returns_lge_file_and_matches_parse():
    # Each side is checked against the hand-written tree, not against the other.
    lge = read_lge(LEAGUE, FIXTURE_DIR)
    assert isinstance(lge, LgeFile)
    assert _tree(lge) == PNFL_TREE
    assert _tree(_parse_fixture("PNFL.lge")) == PNFL_TREE


def test_read_accepts_str_league_dir():
    assert _tree(read_lge(LEAGUE, str(FIXTURE_DIR))) == PNFL_TREE


def test_missing_file_raises_oserror_for_built_path(tmp_path: Path):
    with pytest.raises(OSError) as info:
        read_lge("missing", tmp_path)
    assert Path(info.value.filename) == tmp_path / "missing.lge"


# --- built files ---


def test_built_file_parses(make_lge):
    # Every chunk at its exact size: the accepted side of each size limit.
    team = Team("T1", "N1", NO_GAMES, build_empty_roster(1))
    division = Division(name="D1", teams=[team])
    conference = Conference(name="C1", divisions=[division])
    assert parse_lge(make_lge()) == LgeFile(conferences=[conference])


def _built_team(number: int) -> Team:
    return Team(f"T{number}", f"N{number}", NO_GAMES, build_empty_roster(number))


def _built_division(number: int, *teams: int) -> Division:
    return Division(f"D{number}", [_built_team(team) for team in teams])


def _built_conference(number: int, *divisions: Division) -> Conference:
    return Conference(f"C{number}", list(divisions))


@pytest.mark.parametrize(
    ("shape", "expected"),
    [
        (((2,),), (_built_conference(1, _built_division(1, 1, 2)),)),
        (
            ((1,), (2,)),
            (
                _built_conference(1, _built_division(1, 1)),
                _built_conference(2, _built_division(2, 2, 3)),
            ),
        ),
        (
            ((2, 1), (1, 3)),
            (
                _built_conference(1, _built_division(1, 1, 2), _built_division(2, 3)),
                _built_conference(
                    2, _built_division(3, 4), _built_division(4, 5, 6, 7)
                ),
            ),
        ),
        (
            ((0, 2), (3,)),
            (
                _built_conference(1, _built_division(1), _built_division(2, 1, 2)),
                _built_conference(2, _built_division(3, 3, 4, 5)),
            ),
        ),
    ],
)
def test_grouped_order_reads_like_nested(
    make_chunks, make_lge, shape, expected: tuple[Conference, ...]
):
    # Every C03, then every D03, T03 and R03; the counts nest them. Both
    # orders read as the tree written out by hand, each roster with its team.
    grouped = parse_lge(make_lge(make_chunks(shape, grouped=True)))
    nested = parse_lge(make_lge(make_chunks(shape)))
    assert grouped == LgeFile(conferences=list(expected))
    assert nested == LgeFile(conferences=list(expected))


def test_grouped_order_missing_roster_rejected(make_chunks, make_lge):
    chunks = make_chunks(((2,),), grouped=True)
    del chunks[-2]
    with pytest.raises(InvalidLgeError, match=r"Expected R03 chunk at .*, found S03"):
        parse_lge(make_lge(chunks))


def test_names_read_up_to_nul(
    make_chunks,
    make_chunk,
    make_conference_data,
    make_division_data,
    make_team_data,
    make_lge,
):
    chunks = make_chunks()
    chunks[C03] = make_chunk(ID_C03, make_conference_data(1, b"AFC\x00old"))
    chunks[D03] = make_chunk(ID_D03, make_division_data(1, b"West\x00old"))
    chunks[T03] = make_chunk(ID_T03, make_team_data(1, b"Denver\x00x", b"Broncos\x00y"))
    lge = parse_lge(make_lge(chunks))
    assert lge.conferences[0].name == "AFC"
    assert lge.conferences[0].divisions[0].name == "West"
    assert _names(_only_team(lge)) == ("Denver", "Broncos")


def test_names_filling_their_field_read_whole(
    make_chunks,
    make_chunk,
    make_conference_data,
    make_division_data,
    make_team_data,
    make_lge,
):
    # No NUL: the name is the whole field and stops there, though the next
    # field's bytes follow at once.
    chunks = make_chunks()
    chunks[C03] = make_chunk(ID_C03, make_conference_data(1, b"C" * NAME_SIZE))
    chunks[D03] = make_chunk(ID_D03, make_division_data(1, b"D" * NAME_SIZE))
    team = make_team_data(1, b"N" * TEAM_TEXT_SIZE, b"K" * TEAM_TEXT_SIZE)
    chunks[T03] = make_chunk(ID_T03, team)
    lge = parse_lge(make_lge(chunks))
    assert lge.conferences[0].name == "C" * 25
    assert lge.conferences[0].divisions[0].name == "D" * 25
    assert _names(_only_team(lge)) == ("N" * 17, "K" * 17)


@pytest.mark.parametrize("number", [0, 1, 30, 255])
def test_team_number_in_chunk_keys_the_mask(
    make_chunks, make_chunk, make_team_data, make_lge, number: int
):
    chunks = make_chunks()
    chunks[T03] = make_chunk(ID_T03, make_team_data(number, b"Dallas", b"Cowboys"))
    assert _names(_only_team(parse_lge(make_lge(chunks)))) == ("Dallas", "Cowboys")


def test_accented_names_read(
    make_chunks,
    make_chunk,
    make_conference_data,
    make_division_data,
    make_team_data,
    make_lge,
):
    chunks = make_chunks()
    chunks[C03] = make_chunk(ID_C03, make_conference_data(1, "Élite".encode("mbcs")))
    chunks[D03] = make_chunk(ID_D03, make_division_data(1, "Été".encode("mbcs")))
    chunks[T03] = make_chunk(
        ID_T03, make_team_data(1, "Montréal".encode("mbcs"), "Équipe".encode("mbcs"))
    )
    lge = parse_lge(make_lge(chunks))
    conference = lge.conferences[0]
    assert (conference.name, conference.divisions[0].name) == ("Élite", "Été")
    assert _names(_only_team(lge)) == ("Montréal", "Équipe")


def test_byte_outside_the_code_page_rejected(
    make_chunks, make_chunk, make_team_data, make_lge, monkeypatch
):
    monkeypatch.setattr(gametext, "CODEC", "ascii")
    chunks = make_chunks()
    chunks[T03] = make_chunk(ID_T03, make_team_data(1, b"Montr\xe9al"))
    offset = len(b"".join(chunks[:T03]))
    with pytest.raises(InvalidLgeError) as exc:
        parse_lge(make_lge(chunks))
    assert str(exc.value) == (
        f"<buffer>: T03 chunk at {offset:#x}: team name byte 0xe9 is not in the "
        "Windows ANSI code page."
    )


# --- limits ---


def test_empty_file_rejected():
    with pytest.raises(InvalidLgeError, match="Empty file"):
        parse_lge(b"")


@pytest.mark.parametrize(
    ("index", "size", "expected"),
    [
        (L03, 89, 90),
        (L03, 91, 90),
        (C03, 29, 30),
        (C03, 31, 30),
        (D03, 29, 30),
        (D03, 31, 30),
        (T03, 170, 171),
        (T03, 172, 171),
        (R03, 324, 325),
        (R03, 326, 325),
    ],
)
def test_chunk_one_byte_off_its_size_rejected(
    make_chunks, make_chunk, make_lge, index: int, size: int, expected: int
):
    chunks = make_chunks()
    tag, _ = CHUNK_HEADER.unpack_from(chunks[index])
    data = chunks[index][CHUNK_HEADER.size :]
    chunks[index] = make_chunk(tag, data.ljust(size, b"\x00")[:size])
    with pytest.raises(
        InvalidLgeError, match=rf"is {size} bytes, expected {expected}\.$"
    ):
        parse_lge(make_lge(chunks))


def test_counted_chunk_shorter_than_its_fixed_part_rejected(
    make_chunks, make_chunk, make_lge
):
    chunks = make_chunks()
    chunks[D03] = make_chunk(ID_D03, bytes(DIVISION_BASE_SIZE - 1))
    with pytest.raises(InvalidLgeError, match=r"is 28 bytes, expected at least 29\.$"):
        parse_lge(make_lge(chunks))


def test_counted_chunk_of_just_its_fixed_part_accepted(
    make_chunks, make_chunk, make_division_data, make_lge
):
    # A division with no teams: its D03 chunk is the fixed part alone.
    chunks = make_chunks()
    chunks[D03 : R03 + 1] = [make_chunk(ID_D03, make_division_data(0))]
    assert parse_lge(make_lge(chunks)).conferences[0].divisions[0].teams == []


@pytest.mark.parametrize("length", [1, CHUNK_HEADER.size - 1])
def test_chunk_header_cut_short_rejected(make_chunks, make_lge, length: int):
    chunks = make_chunks()
    chunks[S03] = chunks[S03][:length]
    with pytest.raises(
        InvalidLgeError, match=r"Chunk header at 0x[0-9a-f]+ is cut short\.$"
    ):
        parse_lge(make_lge(chunks))


def test_bare_chunk_header_passes_framing(make_chunks, make_chunk, make_lge):
    # Eight bytes are a whole header: what fails is the S03 data size.
    chunks = make_chunks()
    chunks[S03] = make_chunk(ID_S03, b"")
    with pytest.raises(InvalidLgeError, match=r"is 0 bytes, expected at least 3\.$"):
        parse_lge(make_lge(chunks))


def test_chunk_running_past_end_rejected(make_chunks, make_lge):
    chunks = make_chunks()
    chunks[S03] = chunks[S03][:-1]
    with pytest.raises(
        InvalidLgeError,
        match=r"S03 chunk at 0x[0-9a-f]+ runs past the end of the file\.$",
    ):
        parse_lge(make_lge(chunks))


def test_huge_chunk_size_rejected():
    with pytest.raises(
        InvalidLgeError, match=r"L03 chunk at 0x0 runs past the end of the file\.$"
    ):
        parse_lge(CHUNK_HEADER.pack(ID_L03, 0xFFFF_FFFF))


def test_data_after_schedule_rejected(make_lge):
    with pytest.raises(
        InvalidLgeError, match=r"Unexpected data at 0x[0-9a-f]+ after the S03 chunk\.$"
    ):
        parse_lge(make_lge() + b"\x00")


# --- chunk order ---


@pytest.mark.parametrize(
    ("drop", "message"),
    [
        (L03, r"Expected L03 chunk at 0x0, found C03\.$"),
        (C03, r"Expected C03 chunk at 0x[0-9a-f]+, found D03\.$"),
        (D03, r"Expected D03 chunk at 0x[0-9a-f]+, found T03\.$"),
        (T03, r"Expected T03 chunk at 0x[0-9a-f]+, found R03\.$"),
        (R03, r"Expected R03 chunk at 0x[0-9a-f]+, found S03\.$"),
        (S03, r"Expected S03 chunk at 0x[0-9a-f]+, found the end of the file\.$"),
    ],
)
def test_missing_chunk_rejected(make_chunks, make_lge, drop: int, message: str):
    chunks = make_chunks()
    del chunks[drop]
    with pytest.raises(InvalidLgeError, match=message):
        parse_lge(make_lge(chunks))


def test_fewer_conferences_than_counted_rejected(
    make_chunks, make_chunk, make_league_data, make_lge
):
    chunks = make_chunks()
    chunks[L03] = make_chunk(ID_L03, make_league_data(2))
    with pytest.raises(
        InvalidLgeError, match=r"Expected C03 chunk at .*, found S03\.$"
    ):
        parse_lge(make_lge(chunks))


def test_more_conferences_than_counted_rejected(
    make_chunks, make_chunk, make_league_data, make_lge
):
    chunks = make_chunks(((1,), (1,)))
    chunks[L03] = make_chunk(ID_L03, make_league_data(1))
    with pytest.raises(
        InvalidLgeError, match=r"Expected S03 chunk at .*, found C03\.$"
    ):
        parse_lge(make_lge(chunks))


def test_fewer_teams_than_counted_rejected(
    make_chunks, make_chunk, make_division_data, make_lge
):
    chunks = make_chunks()
    chunks[D03] = make_chunk(ID_D03, make_division_data(2))
    with pytest.raises(
        InvalidLgeError, match=r"Expected T03 chunk at .*, found S03\.$"
    ):
        parse_lge(make_lge(chunks))


def test_more_teams_than_counted_rejected(
    make_chunks, make_chunk, make_division_data, make_lge
):
    # The second team is left over when the schedule is expected.
    chunks = make_chunks(((2,),))
    chunks[D03] = make_chunk(ID_D03, make_division_data(1))
    with pytest.raises(
        InvalidLgeError, match=r"Expected S03 chunk at .*, found T03\.$"
    ):
        parse_lge(make_lge(chunks))


def test_more_divisions_than_counted_rejected(
    make_chunks, make_chunk, make_conference_data, make_lge
):
    chunks = make_chunks(((1, 1),))
    chunks[C03] = make_chunk(ID_C03, make_conference_data(1))
    with pytest.raises(
        InvalidLgeError, match=r"Expected S03 chunk at .*, found D03\.$"
    ):
        parse_lge(make_lge(chunks))


@pytest.mark.parametrize(
    ("tag", "shown"),
    [(b"\x00\x01\x02\x03", "00 01 02 03"), (b"\xff\xff\xff\xff", "ff ff ff ff")],
)
def test_unprintable_or_non_ascii_tag_shown_as_hex(tag: bytes, shown: str):
    with pytest.raises(
        InvalidLgeError, match=rf"Expected L03 chunk at 0x0, found {shown}\.$"
    ):
        parse_lge(tag + bytes(4))


def test_error_names_the_path_first():
    with pytest.raises(InvalidLgeError, match=r"^league\.lge: ") as exc:
        parse_lge(b"", "league.lge")
    assert str(exc.value) == "league.lge: Empty file."
    assert exc.value.path == Path("league.lge")


def test_error_names_buffer_when_no_path_given():
    with pytest.raises(InvalidLgeError) as exc:
        parse_lge(b"")
    assert str(exc.value) == "<buffer>: Empty file."
    assert exc.value.path == Path("<buffer>")


# --- records ---


def test_final_regular_season_records():
    records = {team.name: team.record for team in _parse_fixture(WEEK16).teams}
    assert records["New England"] == Record(7, 8, 1, 351, 369)
    assert records["Denver"] == Record(9, 6, 1, 362, 323)
    assert records["Baltimore"] == Record(13, 3, 0, 371, 235)
    assert records["Cincinnati"] == Record(7, 9, 0, 359, 456)
    # 16 weeks of 9 games: every game is one win or two ties.
    wins = sum(record.wins for record in records.values())
    ties = sum(record.ties for record in records.values())
    assert wins + ties // 2 == 16 * 9


def test_grouped_league_season_matches_the_real_1993_results():
    # NFLPA93E holds the 1993 NFL season as played, in grouped chunk order and
    # with bye weeks.
    lge = _parse_fixture("NFLPA93E.LGE")
    records = {team.official_name: team.record for team in lge.teams}
    assert records["Dallas Cowboys"] == Record(12, 4, 0, 376, 229)
    assert records["Buffalo Bills"] == Record(12, 4, 0, 329, 242)
    assert records["Houston Oilers"] == Record(12, 4, 0, 368, 238)
    assert records["San Francisco 49ers"] == Record(10, 6, 0, 473, 295)
    assert records["Cincinnati Bengals"] == Record(3, 13, 0, 187, 319)


def test_playoff_games_do_not_count():
    final = [team.record for team in _parse_fixture(WEEK16).teams]
    after = [team.record for team in _parse_fixture(SUPER_BOWL).teams]
    assert after == final


def test_before_week_one_records_are_zero():
    lge = _parse_fixture(BEFORE_WEEK1)
    assert [team.record for team in lge.teams] == [NO_GAMES] * 18


def _with_schedule(make_chunks, make_chunk, data: bytes) -> list[bytes]:
    # Two teams in one division, with this S03 data.
    chunks = make_chunks(((2,),))
    chunks[-1] = make_chunk(ID_S03, data)
    return chunks


def test_record_counts_played_regular_season_games(
    make_chunks, make_chunk, make_schedule_data, make_game, make_lge
):
    regular = [[make_game(1, 21, 2, 14)], [make_game(2, 10, 1, 10, overtime=1)]]
    chunks = _with_schedule(make_chunks, make_chunk, make_schedule_data(regular))
    first, second = parse_lge(make_lge(chunks)).teams
    assert first.record == Record(1, 0, 1, 31, 24)
    assert second.record == Record(0, 1, 1, 24, 31)


def test_unplayed_games_skipped_and_counted(
    make_chunks, make_chunk, make_schedule_data, make_game, make_lge
):
    # Unplayed games carry 0xFF scores; a regular-season game names its teams.
    regular = [[make_game(2, 0xFF, 1, 0xFF, status=2)]]
    chunks = _with_schedule(make_chunks, make_chunk, make_schedule_data(regular))
    lge = parse_lge(make_lge(chunks))
    assert [team.record for team in lge.teams] == [NO_GAMES, NO_GAMES]
    assert lge.weeks == [[]]
    assert lge.unplayed_regular_games == 1
    assert lge.unplayed_playoffs == []
    assert lge.unplayed_games == 1


def _left(lge: LgeFile, week: int) -> list[tuple[str, str]]:
    # The week's games not played yet, as (home, away) team names.
    return [(game.home.name, game.away.name) for game in lge.unplayed_weeks[week - 1]]


def test_unplayed_weeks_after_week_15():
    lge = _parse_fixture("PNFL-2049-after-week15.lge")
    assert len(lge.unplayed_weeks) == 16
    assert lge.unplayed_weeks[:15] == [[] for _ in range(15)]
    left = _left(lge, 16)
    assert len(left) == 9
    assert left[0] == ("New York", "Atlanta")
    assert left[-1] == ("Philadelphia", "Washington")
    assert lge.unplayed_regular_games == 9


def test_unplayed_weeks_after_week_14():
    lge = _parse_fixture("PNFL-2049-after-week14.lge")
    assert lge.unplayed_weeks[:14] == [[] for _ in range(14)]
    assert _left(lge, 15)[:2] == [
        ("San Diego", "Atlanta"),
        ("New England", "Baltimore"),
    ]
    assert ("Pittsburgh", "Baltimore") in _left(lge, 16)
    assert ("Denver", "San Francisco") in _left(lge, 16)
    assert lge.unplayed_regular_games == 18


def test_unplayed_weeks_before_week_one():
    lge = _parse_fixture(BEFORE_WEEK1)
    assert [len(week) for week in lge.unplayed_weeks] == [9] * 16
    teams = lge.teams
    assert all(
        any(game.home is team for team in teams)
        and any(game.away is team for team in teams)
        for week in lge.unplayed_weeks
        for game in week
    )


def test_no_unplayed_weeks_after_the_super_bowl():
    assert _parse_fixture(SUPER_BOWL).unplayed_weeks == [[] for _ in range(16)]


# --- season, stadium type, overtime ---


@pytest.mark.parametrize(
    ("filename", "played", "season"),
    [
        (SUPER_BOWL, 49, 2047),
        ("PNFL-2048-after-week16.lge", 50, 2048),
        ("PNFL-2049-after-week15.lge", 51, 2049),
    ],
)
def test_season_of_real_files(filename: str, played: int, season: int):
    # L03 0x0A is 1998 (CE 07) in every PNFL file; 0x0C is 0x31, 0x32, 0x33.
    lge = _parse_fixture(filename)
    assert lge.base_year == 1998
    assert lge.seasons_played == played
    assert lge.season == season


def test_stadium_types():
    # T03 0x04, unmasked by hand: Jacksonville 0, San Diego 1, Atlanta 2.
    teams = {
        team.name: team for team in _parse_fixture("PNFL-2049-after-week15.lge").teams
    }
    assert teams["Jacksonville"].stadium_type == 0
    assert teams["San Diego"].stadium_type == 1
    assert teams["Atlanta"].stadium_type == 2


def test_overtime_games():
    # Nine S03 games carry overtime 1, the first in week 2: Denver 17,
    # Pittsburgh 20.
    lge = _parse_fixture("PNFL-2049-after-week15.lge")
    overtime = [game for games in lge.weeks for game in games if game.overtime]
    assert len(overtime) == 9
    first = overtime[0]
    assert (first.home.name, first.home_score, first.away.name, first.away_score) == (
        "Denver",
        17,
        "Pittsburgh",
        20,
    )
    assert first in lge.weeks[1]


@pytest.mark.parametrize(("home", "away"), [(1, 2), (2, 1)])
def test_unplayed_regular_game_with_first_and_last_team_kept(
    make_chunks, make_chunk, make_schedule_data, make_game, make_lge, home, away
):
    data = make_schedule_data([[make_game(home, 0xFF, away, 0xFF, status=2)]])
    chunks = _with_schedule(make_chunks, make_chunk, data)
    lge = parse_lge(make_lge(chunks))
    (game,) = lge.unplayed_weeks[0]
    assert game.home is lge.teams[home - 1]
    assert game.away is lge.teams[away - 1]


@pytest.mark.parametrize(("home", "away", "bad"), [(0, 2, 0), (1, 3, 3)])
def test_unplayed_regular_game_outside_the_teams_rejected(
    make_chunks, make_chunk, make_schedule_data, make_game, make_lge, home, away, bad
):
    data = make_schedule_data([[make_game(home, 0xFF, away, 0xFF, status=2)]])
    chunks = _with_schedule(make_chunks, make_chunk, data)
    with pytest.raises(InvalidLgeError) as caught:
        parse_lge(make_lge(chunks))
    assert re.fullmatch(
        rf"S03 chunk at 0x[0-9a-f]+, week 1: No team {bad} \(teams are 1-2\)\.",
        caught.value.reason,
    )


def test_week_with_no_games_read_as_empty(
    make_chunks, make_chunk, make_schedule_data, make_lge
):
    # A game count of 0: the week is there, with nothing in it.
    chunks = _with_schedule(make_chunks, make_chunk, make_schedule_data([[]]))
    lge = parse_lge(make_lge(chunks))
    assert lge.weeks == [[]]
    assert lge.unplayed_games == 0


def test_playoff_games_skipped(
    make_chunks, make_chunk, make_schedule_data, make_game, make_lge
):
    data = make_schedule_data(playoffs=[[make_game(1, 30, 2, 3)]])
    chunks = _with_schedule(make_chunks, make_chunk, data)
    lge = parse_lge(make_lge(chunks))
    assert [team.record for team in lge.teams] == [NO_GAMES, NO_GAMES]


@pytest.mark.parametrize(("home", "away"), [(1, 2), (2, 1)])
def test_played_game_with_first_and_last_team_accepted(
    make_chunks, make_chunk, make_schedule_data, make_game, make_lge, home, away
):
    data = make_schedule_data([[make_game(home, 7, away, 3)]])
    chunks = _with_schedule(make_chunks, make_chunk, data)
    assert parse_lge(make_lge(chunks)).teams[home - 1].record.wins == 1


@pytest.mark.parametrize(("home", "away", "bad"), [(0, 2, 0), (1, 3, 3)])
def test_played_game_with_unknown_team_rejected(
    make_chunks, make_chunk, make_schedule_data, make_game, make_lge, home, away, bad
):
    data = make_schedule_data([[make_game(home, 7, away, 3)]])
    chunks = _with_schedule(make_chunks, make_chunk, data)
    with pytest.raises(
        InvalidLgeError, match=rf"week 1: No team {bad} \(teams are 1-2\)\.$"
    ):
        parse_lge(make_lge(chunks))


def test_schedule_shorter_than_its_header_rejected(make_chunks, make_chunk, make_lge):
    # The 3-byte header alone, the default built schedule, is accepted.
    chunks = make_chunks()
    chunks[S03] = make_chunk(ID_S03, bytes(2))
    with pytest.raises(InvalidLgeError, match=r"is 2 bytes, expected at least 3\.$"):
        parse_lge(make_lge(chunks))


@pytest.mark.parametrize("cut", [1, 7])
def test_schedule_cut_short_in_a_week_rejected(
    make_chunks, make_chunk, make_schedule_data, make_game, make_lge, cut: int
):
    # 1: the game's last byte is missing; 7: the whole week is. With nothing
    # cut, the same schedule is accepted (test_played_game_with_first_...).
    data = make_schedule_data([[make_game(1, 7, 2, 3)]])[:-cut]
    chunks = _with_schedule(make_chunks, make_chunk, data)
    with pytest.raises(InvalidLgeError, match=r"is cut short in week 1\.$"):
        parse_lge(make_lge(chunks))


def test_schedule_with_data_after_the_last_week_rejected(
    make_chunks, make_chunk, make_schedule_data, make_game, make_lge
):
    data = make_schedule_data([[make_game(1, 7, 2, 3)]]) + b"\x00"
    chunks = _with_schedule(make_chunks, make_chunk, data)
    with pytest.raises(InvalidLgeError, match=r"has data after the last week\.$"):
        parse_lge(make_lge(chunks))


# --- games ---


def test_games_and_playoffs_after_the_super_bowl():
    lge = _parse_fixture(SUPER_BOWL)
    assert [len(week) for week in lge.weeks] == [9] * 16
    assert [len(round_) for round_ in lge.playoffs] == [4, 2, 1]
    final = lge.playoffs[-1][0]
    assert final.winner is not None and final.loser is not None
    assert (final.winner.name, final.loser.name) == ("Miami", "Minnesota")
    assert (final.home_score, final.away_score) == (14, 10)
    assert lge.unplayed_playoffs == [[], [], []]
    assert lge.unplayed_games == 0


def _name(team: Team | None) -> str | None:
    return None if team is None else team.name


def _pairings(lge: LgeFile) -> list[list[tuple[str | None, str | None]]]:
    return [
        [(_name(game.home), _name(game.away)) for game in round_]
        for round_ in lge.unplayed_playoffs
    ]


def test_no_playoff_game_before_the_playoffs():
    # Once the regular season is over the game sets round 1's teams; the later
    # rounds' wait for the round before them.
    lge = _parse_fixture(WEEK16)
    assert lge.playoffs == [[], [], []]
    assert _pairings(lge) == [
        [
            ("Baltimore", "Las Vegas"),
            ("Washington", "Minnesota"),
            ("Miami", "Denver"),
            ("Chicago", "Atlanta"),
        ],
        [(None, None), (None, None)],
        [(None, None)],
    ]
    assert lge.unplayed_regular_games == 0
    assert lge.unplayed_games == 7


def test_no_game_before_week_one():
    lge = _parse_fixture(BEFORE_WEEK1)
    assert lge.weeks == [[] for _ in range(16)]
    assert _pairings(lge) == [[(None, None)] * 4, [(None, None)] * 2, [(None, None)]]
    assert lge.unplayed_regular_games == 16 * 9
    assert lge.unplayed_games == 16 * 9 + 7


def test_games_reference_the_file_teams():
    lge = read_lge(LEAGUE, FIXTURE_DIR)
    teams = lge.teams
    games = [game for week in lge.weeks for game in week]
    assert len(games) == 54  # six weeks played
    assert all(
        any(game.home is team for team in teams)
        and any(game.away is team for team in teams)
        for game in games
    )
    assert sum(team.record.games for team in teams) == 2 * len(games)


def test_tied_game_has_no_winner_or_loser(
    make_chunks, make_chunk, make_schedule_data, make_game, make_lge
):
    data = make_schedule_data([[make_game(1, 10, 2, 10)]])
    chunks = _with_schedule(make_chunks, make_chunk, data)
    (game,) = parse_lge(make_lge(chunks)).weeks[0]
    assert game.winner is None
    assert game.loser is None


@pytest.mark.parametrize(("home", "away"), [(1, 2), (2, 1)])
def test_unplayed_playoff_game_keeps_its_first_and_last_team(
    make_chunks, make_chunk, make_schedule_data, make_game, make_lge, home, away
):
    # Teams may be known (0xFF scores) before the round is played.
    data = make_schedule_data(playoffs=[[make_game(home, 0xFF, away, 0xFF, status=2)]])
    chunks = _with_schedule(make_chunks, make_chunk, data)
    lge = parse_lge(make_lge(chunks))
    assert lge.playoffs == [[]]
    (game,) = lge.unplayed_playoffs[0]
    assert game.home is lge.teams[home - 1]
    assert game.away is lge.teams[away - 1]
    assert lge.unplayed_regular_games == 0
    assert lge.unplayed_games == 1


def test_unplayed_playoff_game_with_teams_not_set_yet(
    make_chunks, make_chunk, make_schedule_data, make_game, make_lge
):
    data = make_schedule_data(playoffs=[[make_game(0xFF, 0xFF, 2, 0xFF, status=2)], []])
    chunks = _with_schedule(make_chunks, make_chunk, data)
    lge = parse_lge(make_lge(chunks))
    (game,) = lge.unplayed_playoffs[0]
    assert game.home is None
    assert game.away is lge.teams[1]
    assert lge.unplayed_playoffs[1] == []


def test_half_played_playoff_round_splits_its_games(
    make_chunks, make_chunk, make_schedule_data, make_game, make_lge
):
    data = make_schedule_data(
        playoffs=[[make_game(1, 7, 2, 3), make_game(2, 0xFF, 1, 0xFF, status=2)]]
    )
    chunks = _with_schedule(make_chunks, make_chunk, data)
    lge = parse_lge(make_lge(chunks))
    (played,) = lge.playoffs[0]
    assert played.winner is lge.teams[0]
    (unplayed,) = lge.unplayed_playoffs[0]
    assert unplayed.home is lge.teams[1]
    assert unplayed.away is lge.teams[0]
    assert lge.unplayed_games == 1


@pytest.mark.parametrize(
    ("home", "away", "bad"), [(0, 2, 0), (1, 3, 3), (0xFE, 2, 0xFE)]
)
def test_unplayed_playoff_game_with_unknown_team_rejected(
    make_chunks, make_chunk, make_schedule_data, make_game, make_lge, home, away, bad
):
    # 0xFF is a team not set yet; any other number must be a team of the file.
    data = make_schedule_data(playoffs=[[make_game(home, 0xFF, away, 0xFF, status=2)]])
    chunks = _with_schedule(make_chunks, make_chunk, data)
    with pytest.raises(
        InvalidLgeError, match=rf"week 1: No team {bad} \(teams are 1-2\)\.$"
    ):
        parse_lge(make_lge(chunks))


@pytest.mark.parametrize(("home", "away"), [(1, 2), (2, 1)])
def test_played_playoff_game_with_first_and_last_team_read(
    make_chunks, make_chunk, make_schedule_data, make_game, make_lge, home, away
):
    data = make_schedule_data(playoffs=[[make_game(home, 7, away, 3)]])
    chunks = _with_schedule(make_chunks, make_chunk, data)
    lge = parse_lge(make_lge(chunks))
    (game,) = lge.playoffs[0]
    assert game.winner is lge.teams[home - 1]
    assert game.loser is lge.teams[away - 1]


@pytest.mark.parametrize(("home", "away", "bad"), [(0, 2, 0), (1, 3, 3)])
def test_played_playoff_game_with_unknown_team_rejected(
    make_chunks, make_chunk, make_schedule_data, make_game, make_lge, home, away, bad
):
    # Weeks are numbered on from the regular season: after one regular week,
    # the first playoff round is week 2.
    data = make_schedule_data(
        [[make_game(1, 7, 2, 3)]], playoffs=[[make_game(home, 7, away, 3)]]
    )
    chunks = _with_schedule(make_chunks, make_chunk, data)
    with pytest.raises(
        InvalidLgeError, match=rf"week 2: No team {bad} \(teams are 1-2\)\.$"
    ):
        parse_lge(make_lge(chunks))


# --- rosters ---


def test_custom_league_roster():
    # Denver, team 5: every slot filled; its first slot is the .pyr spec's
    # sample player (6283, C. J. Stroud); no training camp set up.
    roster = read_lge(LEAGUE, FIXTURE_DIR).teams[4].roster
    assert roster.team_number == 5
    assert roster.assigned[0] == RosterPlayer(6283, 6)
    assert roster.injured_reserve[9] == RosterPlayer(6404, 80)
    assert len(roster.players) == 63
    assert roster.draft_strategy_ranks == bytes([2, 6, 4, 8, 3, 7, 9, 5, 1, 0])
    assert roster.training_camp == NO_CAMP
    assert roster.rating_weights == SPEC_TABLE


def test_empty_slots_are_none_and_not_players():
    # Jacksonville, team 1: the last Open Inactive slot (slot 53) and the last
    # three IR slots (61-63) are empty.
    roster = read_lge(LEAGUE, FIXTURE_DIR).teams[0].roster
    assert None not in roster.assigned + roster.open_active
    assert None not in roster.open_inactive[:6]
    assert roster.open_inactive[6] is None
    assert None not in roster.injured_reserve[:7]
    assert roster.injured_reserve[7:] == [None] * 3
    assert len(roster.players) == 59
    assert roster.players[-1] == roster.injured_reserve[6] == RosterPlayer(7765, 64)


@pytest.mark.parametrize("filename", REAL_FILES)
def test_roster_team_numbers_run_in_file_order(filename: str):
    # Grouped files included: roster k pairs with team k.
    lge = _parse_fixture(filename)
    assert [team.roster.team_number for team in lge.teams] == list(
        range(1, len(lge.teams) + 1)
    )


@pytest.mark.parametrize("filename", REAL_FILES)
def test_no_real_file_has_a_training_camp_set_up(filename: str):
    lge = _parse_fixture(filename)
    assert all(team.roster.training_camp == NO_CAMP for team in lge.teams)


def test_team_of_rostered_and_unknown_ids():
    lge = read_lge(LEAGUE, FIXTURE_DIR)
    assert lge.team_of(6283) is lge.teams[4]  # Denver's assigned[0]
    assert lge.team_of(8928) is lge.teams[0]  # Jacksonville's open_inactive[0]
    assert lge.team_of(1) is None
    assert lge.team_of(0) is None


def _with_roster(make_chunks, make_chunk, data: bytes) -> list[bytes]:
    chunks = make_chunks()
    chunks[R03] = make_chunk(ID_R03, data)
    return chunks


def test_roster_fields_read_at_their_offsets(
    make_chunks, make_chunk, make_roster_data, make_lge
):
    camp = [[100], [12, 13, 14, 15, 16, 17, 10, 3]]
    data = make_roster_data(
        1,
        ids=[11, *[0] * 61, 65535],
        numbers=[99, *[0] * 61, 255],
        draft_strategy_ranks=bytes(range(10, 20)),
        camp=camp,
        rating_weights=bytes(range(60)),
    )
    roster = _only_team(
        parse_lge(make_lge(_with_roster(make_chunks, make_chunk, data)))
    ).roster
    assert roster.assigned[0] == RosterPlayer(11, 99)
    assert roster.assigned[1] is None
    assert roster.injured_reserve[9] == RosterPlayer(65535, 255)
    assert roster.players == [roster.assigned[0], roster.injured_reserve[9]]
    assert roster.draft_strategy_ranks == bytes(range(10, 20))
    assert roster.training_camp == [[100, 0, 0, 0, 0, 0, 0, 0], camp[1], *NO_CAMP[2:]]
    assert roster.rating_weights == bytes(range(60))


def test_slots_split_into_the_status_groups_at_their_boundaries(
    make_chunks, make_chunk, make_roster_data, make_lge
):
    # Each group's first and last slot holds a player whose id is the slot
    # number (slots 1, 34, 35, 46, 47, 53, 54 and 63).
    ids = [0] * 63
    for slot in (1, 34, 35, 46, 47, 53, 54, 63):
        ids[slot - 1] = slot
    roster = _only_team(
        parse_lge(
            make_lge(_with_roster(make_chunks, make_chunk, make_roster_data(1, ids)))
        )
    ).roster
    assert roster.assigned[0] == RosterPlayer(1, 0)
    assert roster.assigned[33] == RosterPlayer(34, 0)
    assert roster.open_active[0] == RosterPlayer(35, 0)
    assert roster.open_active[11] == RosterPlayer(46, 0)
    assert roster.open_inactive[0] == RosterPlayer(47, 0)
    assert roster.open_inactive[6] == RosterPlayer(53, 0)
    assert roster.injured_reserve[0] == RosterPlayer(54, 0)
    assert roster.injured_reserve[9] == RosterPlayer(63, 0)
    assert len(roster.players) == 8


def test_empty_slot_is_none_whatever_its_jersey_byte(
    make_chunks, make_chunk, make_roster_data, make_lge
):
    data = make_roster_data(1, ids=[11], numbers=[99, 7])
    roster = _only_team(
        parse_lge(make_lge(_with_roster(make_chunks, make_chunk, data)))
    ).roster
    assert roster.assigned[:2] == [RosterPlayer(11, 99), None]


@pytest.mark.parametrize("number", [0, 1, 255, 256, 65535])
def test_roster_team_number_in_chunk_keys_the_mask(
    make_chunks, make_chunk, make_roster_data, make_lge, number: int
):
    # The roster's own number keys its mask; it is not checked against the
    # team's.
    data = make_roster_data(number, ids=[4242])
    roster = _only_team(
        parse_lge(make_lge(_with_roster(make_chunks, make_chunk, data)))
    ).roster
    assert roster.team_number == number
    assert roster.assigned[0] == RosterPlayer(4242, 0)


@pytest.mark.parametrize(
    ("row", "rejected"),
    [([13] * 7 + [9], False), ([101], True), ([13] * 7 + [10], True)],
)
def test_camp_read_as_is_and_checked_only_by_validate(
    make_chunks, make_chunk, make_roster_data, make_lge, row, rejected: bool
):
    # The game reads a file whatever its camp bytes, so the reader does too;
    # the screen's limits are validate()'s, for an edit or a write (each rule
    # and its message is pinned in test_model.py).
    data = make_roster_data(1, camp=[row])
    lge = parse_lge(make_lge(_with_roster(make_chunks, make_chunk, data)))
    assert _only_team(lge).roster.training_camp[0] == row + [0] * (8 - len(row))
    if rejected:
        with pytest.raises(ValueError):
            lge.validate()
    else:
        lge.validate()
