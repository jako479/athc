"""Shared fixtures for fbpro98_lge tests.

`build_chunks` builds a valid .lge as a list of chunks; replace, drop or add
one to get the malformed and edge buffers no real file holds, then join them
with `build_lge`. `mask` is the tests' own copy of the game's mask, and the
layout below is the tests' own, from docs/formats/lge.md.
"""

from __future__ import annotations

from collections.abc import Sequence
from struct import Struct

import pytest

from athc.fbpro98_lge import Roster

# Section 1: each chunk is a 4-byte id, a u32 data size, then the data.
CHUNK_HEADER = Struct("<4sI")
ID_L03 = b"L03:"
ID_C03 = b"C03:"
ID_D03 = b"D03:"
ID_T03 = b"T03:"
ID_R03 = b"R03:"
ID_S03 = b"S03:"

# Sections 2-4: L03, C03 and D03 are a fixed part plus one id byte per
# conference, division or team.
LEAGUE_BASE_SIZE = 89
LEAGUE_CONFERENCES_OFFSET = 0x01
CONFERENCE_BASE_SIZE = 29
CONFERENCE_DIVISIONS_OFFSET = 0x02
CONFERENCE_NAME_OFFSET = 0x04
DIVISION_BASE_SIZE = 29
DIVISION_TEAMS_OFFSET = 0x03
DIVISION_NAME_OFFSET = 0x04
NAME_SIZE = 25  # conference and division names

# Sections 5 and 6; the T03 offsets are into the 170 masked bytes.
TEAM_CHUNK_SIZE = 171
ROSTER_CHUNK_SIZE = 325
TEAM_NAME_OFFSET = 0x36
NICKNAME_OFFSET = 0x47
TEAM_TEXT_SIZE = 17

# Section 6: the R03 offsets are into the 323 masked bytes after the team
# number.
ROSTER_TEAM_SIZE = 2
ROSTER_ASSIGNED_SLOTS = 34
ROSTER_OPEN_ACTIVE_SLOTS = 12
ROSTER_OPEN_INACTIVE_SLOTS = 7
ROSTER_INJURED_RESERVE_SLOTS = 10
ROSTER_PLAYERS_OFFSET = 0x00
ROSTER_NUMBERS_OFFSET = 0x7E
ROSTER_STRATEGY_RANKS_OFFSET = 0xBD
ROSTER_STRATEGY_RANKS_SIZE = 10
ROSTER_CAMP_OFFSET = 0xC7
ROSTER_CAMP_ROWS = 8
ROSTER_CAMP_ROW = Struct("8B")  # one percentage per rating
ROSTER_RATING_WEIGHTS_OFFSET = 0x107
ROSTER_RATING_WEIGHTS_SIZE = 60

# Section 8: byte i is XORed with (0x69 * team + i) mod 256.
MASK_FACTOR = 0x69

# Section 7: home, home score, away, away score, overtime, status.
GAME = Struct("6B")
GAME_PLAYED = 0


def build_chunk(tag: bytes, data: bytes) -> bytes:
    """One chunk: tag, data size, data."""
    return CHUNK_HEADER.pack(tag, len(data)) + data


def build_league_data(conferences: int) -> bytes:
    """L03 data: the conference count; everything else zero."""
    data = bytearray(LEAGUE_BASE_SIZE + conferences)
    data[LEAGUE_CONFERENCES_OFFSET] = conferences
    return bytes(data)


def _counted(
    base_size: int, count_offset: int, name_offset: int, count: int, name: bytes
) -> bytes:
    # Ids 1..count fill the tail, as in real files, so a name that fills its
    # field has text right after it.
    data = bytearray(base_size) + bytes(range(1, count + 1))
    data[count_offset] = count
    data[name_offset : name_offset + len(name)] = name
    return bytes(data)


def build_conference_data(divisions: int, name: bytes = b"") -> bytes:
    """C03 data: division count and name."""
    return _counted(
        CONFERENCE_BASE_SIZE,
        CONFERENCE_DIVISIONS_OFFSET,
        CONFERENCE_NAME_OFFSET,
        divisions,
        name,
    )


def build_division_data(teams: int, name: bytes = b"") -> bytes:
    """D03 data: team count and name."""
    return _counted(
        DIVISION_BASE_SIZE, DIVISION_TEAMS_OFFSET, DIVISION_NAME_OFFSET, teams, name
    )


def mask(team: int, data: bytes) -> bytes:
    """The game's XOR mask; applying it twice gives the data back."""
    return bytes(
        byte ^ ((MASK_FACTOR * team + index) & 0xFF) for index, byte in enumerate(data)
    )


def build_team_data(
    number: int, name: bytes = b"Denver", nickname: bytes = b"Broncos"
) -> bytes:
    """T03 data: the clear team number, then the masked fields."""
    fields = bytearray(TEAM_CHUNK_SIZE - 1)
    fields[TEAM_NAME_OFFSET : TEAM_NAME_OFFSET + len(name)] = name
    fields[NICKNAME_OFFSET : NICKNAME_OFFSET + len(nickname)] = nickname
    return bytes([number]) + mask(number, bytes(fields))


def build_roster_data(
    number: int,
    ids: Sequence[int] = (),
    numbers: Sequence[int] = (),
    draft_strategy_ranks: bytes = bytes(ROSTER_STRATEGY_RANKS_SIZE),
    camp: Sequence[Sequence[int]] = (),
    rating_weights: bytes = bytes(ROSTER_RATING_WEIGHTS_SIZE),
) -> bytes:
    """R03 data: the clear team number (u16), then the masked fields. `ids`
    and `numbers` fill the first slots, `camp` rows the first groups (a short
    row its first ratings); everything not given is zero."""
    fields = bytearray(ROSTER_CHUNK_SIZE - ROSTER_TEAM_SIZE)
    players = b"".join(player_id.to_bytes(2, "little") for player_id in ids)
    fields[ROSTER_PLAYERS_OFFSET : ROSTER_PLAYERS_OFFSET + len(players)] = players
    fields[ROSTER_NUMBERS_OFFSET : ROSTER_NUMBERS_OFFSET + len(numbers)] = bytes(
        numbers
    )
    ranks_end = ROSTER_STRATEGY_RANKS_OFFSET + len(draft_strategy_ranks)
    fields[ROSTER_STRATEGY_RANKS_OFFSET:ranks_end] = draft_strategy_ranks
    for row_index, row in enumerate(camp):
        offset = ROSTER_CAMP_OFFSET + row_index * ROSTER_CAMP_ROW.size
        fields[offset : offset + len(row)] = bytes(row)
    weights_end = ROSTER_RATING_WEIGHTS_OFFSET + len(rating_weights)
    fields[ROSTER_RATING_WEIGHTS_OFFSET:weights_end] = rating_weights
    return number.to_bytes(2, "little") + mask(number, bytes(fields))


def build_empty_roster(number: int = 0) -> Roster:
    """The roster `build_roster_data(number)` reads back: every slot empty,
    nothing set up."""
    return Roster(
        team_number=number,
        assigned=[None] * ROSTER_ASSIGNED_SLOTS,
        open_active=[None] * ROSTER_OPEN_ACTIVE_SLOTS,
        open_inactive=[None] * ROSTER_OPEN_INACTIVE_SLOTS,
        injured_reserve=[None] * ROSTER_INJURED_RESERVE_SLOTS,
        draft_strategy_ranks=bytes(ROSTER_STRATEGY_RANKS_SIZE),
        training_camp=[[0] * ROSTER_CAMP_ROW.size for _ in range(ROSTER_CAMP_ROWS)],
        rating_weights=bytes(ROSTER_RATING_WEIGHTS_SIZE),
    )


def build_game(
    home: int,
    home_score: int,
    away: int,
    away_score: int,
    status: int = GAME_PLAYED,
    overtime: int = 0,
) -> bytes:
    """One S03 game."""
    return GAME.pack(home, home_score, away, away_score, overtime, status)


def build_schedule_data(
    regular: Sequence[Sequence[bytes]] = (), playoffs: Sequence[Sequence[bytes]] = ()
) -> bytes:
    """S03 data: the header, then each week's game count and games."""
    data = bytearray([len(regular), len(playoffs), 0])
    for games in [*regular, *playoffs]:
        data.append(len(games))
        data += b"".join(games)
    return bytes(data)


def build_chunks(
    shape: Sequence[Sequence[int]] = ((1,),), grouped: bool = False
) -> list[bytes]:
    """A valid file's chunks. `shape` lists, per conference, each division's
    team count. Conferences, divisions and teams are numbered from 1 in file
    order and named after it: `C1`, `D1`, team `T1` nicknamed `N1`.
    `grouped` writes every C03, then every D03, T03 and R03, as some stock
    leagues do, instead of nesting them."""
    conferences: list[bytes] = []
    divisions: list[bytes] = []
    teams: list[bytes] = []
    rosters: list[bytes] = []
    nested: list[bytes] = []
    for division_counts in shape:
        name = b"C%d" % (len(conferences) + 1)
        conference = build_chunk(
            ID_C03, build_conference_data(len(division_counts), name)
        )
        conferences.append(conference)
        nested.append(conference)
        for team_count in division_counts:
            name = b"D%d" % (len(divisions) + 1)
            division = build_chunk(ID_D03, build_division_data(team_count, name))
            divisions.append(division)
            nested.append(division)
            for _ in range(team_count):
                number = len(teams) + 1
                data = build_team_data(number, b"T%d" % number, b"N%d" % number)
                team = build_chunk(ID_T03, data)
                roster = build_chunk(ID_R03, build_roster_data(number))
                teams.append(team)
                rosters.append(roster)
                nested += [team, roster]
    body = conferences + divisions + teams + rosters if grouped else nested
    league = build_chunk(ID_L03, build_league_data(len(shape)))
    return [league, *body, build_chunk(ID_S03, build_schedule_data())]


def build_lge(chunks: Sequence[bytes] | None = None) -> bytes:
    """A whole file from its chunks (default: one team)."""
    return b"".join(build_chunks() if chunks is None else chunks)


@pytest.fixture
def make_chunk():
    """Factory that builds one chunk (see build_chunk)."""
    return build_chunk


@pytest.fixture
def make_chunks():
    """Factory that builds a valid file's chunks (see build_chunks)."""
    return build_chunks


@pytest.fixture
def make_lge():
    """Factory that joins chunks into a file (see build_lge)."""
    return build_lge


@pytest.fixture
def make_league_data():
    """Factory for L03 data (see build_league_data)."""
    return build_league_data


@pytest.fixture
def make_conference_data():
    """Factory for C03 data (see build_conference_data)."""
    return build_conference_data


@pytest.fixture
def make_division_data():
    """Factory for D03 data (see build_division_data)."""
    return build_division_data


@pytest.fixture
def make_team_data():
    """Factory for T03 data (see build_team_data)."""
    return build_team_data


@pytest.fixture
def make_roster_data():
    """Factory for R03 data (see build_roster_data)."""
    return build_roster_data


@pytest.fixture
def make_game():
    """Factory for one S03 game (see build_game)."""
    return build_game


@pytest.fixture
def make_schedule_data():
    """Factory for S03 data (see build_schedule_data)."""
    return build_schedule_data
