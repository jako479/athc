"""Shared paths and builders for pdbtoexcel unit tests."""

from __future__ import annotations

import struct
from collections.abc import Iterable
from pathlib import Path

from athc.fbpro98_play import DefensiveCategory as D
from athc.fbpro98_play import DefensiveFront, PlayFile
from athc.fbpro98_play import OffensiveCategory as O
from athc.pdbtoexcel.config import CategoryOrder
from athc.pdbtoexcel.pdb import PLAY_DATA
from athc.playpool import (
    DefensivePlay,
    OffensivePlay,
    PassLogic,
    Play,
    PlayPool,
    SpecialPlay,
)

DATA = Path(__file__).resolve().parent / "data"
REAL_PDB = DATA / "2045-2047.pdb"

# The PNFL category order (what tests/conftest.py's CONVERT_PDB_TOML resolves to).
PNFL_ORDER: CategoryOrder = {
    PLAY_DATA.PLAY_TYPE.RUN: (O.RUN_LEFT, O.RUN_MIDDLE, O.RUN_RIGHT, O.GOAL_LINE_RUN),
    PLAY_DATA.PLAY_TYPE.PASS: (
        O.PASS_SHORT_LEFT,
        O.PASS_SHORT_MIDDLE,
        O.PASS_SHORT_RIGHT,
        O.PASS_MEDIUM_LEFT,
        O.PASS_MEDIUM_MIDDLE,
        O.PASS_MEDIUM_RIGHT,
        O.PASS_LONG_RIGHT,
        O.RAZZLE_DAZZLE_PASS,
        O.GOAL_LINE_PASS,
    ),
    PLAY_DATA.PLAY_TYPE.DEFENSE: (
        D.RUN_LEFT,
        D.RUN_MIDDLE,
        D.RUN_RIGHT,
        D.RAZZLE_DAZZLE_RUN,
        D.PASS_SHORT,
        D.PASS_MEDIUM,
        D.PASS_LONG,
        D.RAZZLE_DAZZLE_PASS,
        D.GOAL_LINE_RUN,
        D.GOAL_LINE_PASS,
    ),
}


# Synthetic .pdb records are packed here from docs/formats/pdb.md, never with
# the parser's own structs, so a layout mistake there cannot sit on both sides
# of a test.

# Names are in the Windows ANSI code page, as the game writes them.
CODE_PAGE = "mbcs"

# Play type codes (section 2).
RUN_TYPE = 0
PASS_TYPE = 1
DEFENSE_TYPE = 3

# Play record body, 256 bytes: play type, team name, play name, then the
# STAT_FIELDS in file order from 0xC4.
PLAY_FORMAT = "<I64s128si7I2i3I2i"
STAT_FIELDS = (
    "total_yards",
    "play_count",
    "completions",
    "sacks",
    "fumbles",
    "interceptions",
    "touchdowns_offense",
    "touchdowns_defense",
    "unknown1",
    "unknown2",
    "points_scored",
    "run_plays_against",
    "pass_plays_against",
    "rush_yards_allowed",
    "pass_yards_allowed",
)
# Tendency record body, 192 bytes: team name, then 8 situations x 4 downs.
TENDENCY_FORMAT = "<64s32I"


def make_play_data(play_type: int, team: str, name: str, **stats: int) -> bytes:
    """One play record's body; any stat not given is 0."""
    unknown = stats.keys() - set(STAT_FIELDS)
    if unknown:
        raise TypeError(f"Unknown stat fields: {sorted(unknown)}")
    return struct.pack(
        PLAY_FORMAT,
        play_type,
        team.encode(CODE_PAGE),
        name.encode(CODE_PAGE),
        *(stats.get(field, 0) for field in STAT_FIELDS),
    )


def write_pdb(
    path: Path, plays: Iterable[bytes] = (), tendencies: Iterable[bytes] = ()
) -> Path:
    """Write a minimal .pdb: each play prefixed with a 0 byte, each tendency with 1."""
    with path.open("wb") as f:
        for play in plays:
            f.write(b"\x00" + play)  # tag 0x00 = play
        for tendency in tendencies:
            f.write(b"\x01" + tendency)  # tag 0x01 = tendency
    return path


def make_tendency(team: str) -> bytes:
    """One tendency record's body: the team name, every count 0."""
    return struct.pack(TENDENCY_FORMAT, team.encode(CODE_PAGE), *([0] * 32))


def make_record(
    name: str,
    *,
    play_category: int = 0x01,
    user_category: int = 0x03,
    special_category: int = 0,
    screen: bool = False,
    qb_run: bool = False,
    rollout: bool = False,
    pass_logic: PassLogic | None = None,
    defensive_front: DefensiveFront | None = None,
) -> Play:
    play_file = PlayFile(
        Path("root") / f"{name}.ply",  # in `make_pool`'s pool
        0,
        play_category,
        special_category,
        user_category,
        [],
        [],
    )
    if special_category:
        return SpecialPlay(name, play_file)
    if play_category % 2 == 1:  # odd → offense
        return OffensivePlay(
            name,
            play_file,
            screen=screen,
            qb_run=qb_run,
            rollout=rollout,
            pass_logic=pass_logic,
        )
    return DefensivePlay(name, play_file, defensive_front=defensive_front)


def make_pool(records) -> PlayPool:
    pool = PlayPool("root")
    for record in records:
        pool.add(record)
    return pool
