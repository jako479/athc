"""Integration tests for `athc gameplan replace-play`."""

from __future__ import annotations

import shutil
import struct
from collections.abc import Callable
from pathlib import Path

import pytest

from athc.cli.gameplan.replace_play import (
    Picked,
    Skipped,
    format_replacement_lines,
    pick_replacement,
    replace_in_gameplan,
    replace_play,
)
from athc.errors import AthcError
from athc.fbpro98_gameplan import (
    CustomPlayRef,
    GamePlan,
    ProfileType,
    read_gameplan,
)
from athc.gameplan import OffenseCategoryRule, Rules
from athc.gameplan.writer import build_custom_play
from athc.playpool import PlayPool, read_play_pool
from tests.conftest import (
    FILE_NOT_FOUND,
    LEAGUE,
    PATH_NOT_FOUND,
    PNFL_LABELS,
    athc_toml,
    league_not_found,
    league_toml,
    toml_error,
)
from tests.integration.conftest import (
    DATA,
    DENVER_2049,
    GP_DEFENSE,
    GP_OFFENSE,
    PLAYS,
    TEAM_NAMES,
    build_gameplan,
    defense_normal,
    defense_special,
    lge,
    offense_normal,
    offense_special,
    play_name,
    set_league,
    team,
)

MakeLeague = Callable[..., Path]
WriteConfig = Callable[..., Path]

# Real plays offense.pln and defense.pln lack, copied from a real pool: the
# command's league adds them to the curated pool, which holds only those two
# game plans' plays, so a swap into a copy of either has somewhere to go.
SWAP_PLAYS = DATA / "replace_play" / "plays"


@pytest.fixture(scope="module")
def swap_pool(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The curated pool with SWAP_PLAYS added, in a folder named `plays`."""
    pool = tmp_path_factory.mktemp("pool") / PLAYS.name
    shutil.copytree(PLAYS, pool)
    shutil.copytree(SWAP_PLAYS, pool, dirs_exist_ok=True)
    return pool


@pytest.fixture(autouse=True)
def league(make_league: MakeLeague, write_config: WriteConfig, swap_pool: Path) -> Path:
    """The selected league; its play_path is `swap_pool`."""
    write_config(athc_toml())
    return make_league(LEAGUE, league_toml(swap_pool))


# Real plays in the curated pool (and, for OR45RL01, in offense.pln slot 1-1).
NORMAL_TARGET = "OR45RL01"  # offense Run Left, present in offense.pln
NORMAL_REPL = "DN28RM01"  # a different offense Run Middle play in the pool
SPECIAL_REPL = "SFFGXPAT"  # offense Field Goal/PAT (special category 1) in the pool
KICKOFF_REPL = "LIONKICK"  # offense Kickoff (special category 2) in the pool
DEFENSE_REPL = "NY31RL01"  # a defense play in the pool
MISSING = "NOSUCHPLAYXX"

# The plays in SWAP_PLAYS.
RM_REPL = "AF23RM02"  # offense Run Middle
RL_REPL = "ATF25rlS"  # offense Run Left; DEN-OGP1.pln holds it at 1-3
PML_SWAP = "MN7Xloco"  # offense Pass Medium Left
PSL_ROLLOUT = "KC1AHwgR"  # offense Pass Short Left; the QB rolls out
PSL_POCKET = "JJ1AdrgZ"  # offense Pass Short Left; the QB stays in the pocket
KICKOFF_SWAP = "CIN-KO"  # offense Kickoff (special category 2)
PASS_LONG_DEFENSE = "KC31plR1"  # defense Pass Long


def _records(path: Path) -> list[bytes | None]:
    """Each of the 86 slots' play record, read where pln.md puts them: the u16
    offsets at 0x0C count from 0x0C (0 = empty); a custom record (stock flag 0)
    runs to its path's NUL, a stock one is 18 bytes."""
    data = path.read_bytes()
    found: list[bytes | None] = []
    for offset in struct.unpack_from("<86H", data, 0x0C):
        start = 0x0C + offset
        if not offset:
            found.append(None)
        elif data[start] == 0:
            found.append(data[start : data.index(b"\x00", start + 4) + 1])
        else:
            found.append(data[start : start + 18])
    return found


def _tail(path: Path) -> bytes:
    """What follows the G95 block (its size is the u32 at 0x04): J95, S98 and,
    when the file needs it for its parity, a NUL."""
    data = path.read_bytes()
    return data[8 + struct.unpack_from("<I", data, 4)[0] :]


def _custom(categories: str, path: str) -> bytes:
    """A custom play record as pln.md lays it out: stock flag 0, the play file's
    category bytes (its 0x1E-0x20), then the path in the pool and a NUL."""
    return b"\x00" + bytes.fromhex(categories) + path.encode("ascii") + b"\x00"


# The records replace-play writes for the swapped-in plays.
RM_REPL_RECORD = _custom("09 00 09", r"plays\Offense\RM\AF23RM02.ply")
RL_REPL_RECORD = _custom("09 00 05", r"plays\Offense\RL\ATF25rlS.ply")
PML_SWAP_RECORD = _custom("17 00 17", r"plays\Offense\PML\MN7Xloco.ply")
KICKOFF_SWAP_RECORD = _custom("01 02 01", r"plays\Special\CIN-KO.ply")

# offense.pln's slots, as pln.md 3.1 numbers them.
TARGET_SLOT = 0  # 1-1: OR45RL01
PSL_TARGET_SLOT = 19  # 5-4: AF1AwagR
KICKOFF_SLOT = 66  # Kickoff's custom slot: LIONKICK


def _offense_with(slot: int, record: bytes) -> list[bytes | None]:
    """offense.pln's records with `record` in `slot`: one swap, the rest kept."""
    found = _records(GP_OFFENSE)
    found[slot] = record
    return found


# ── constructed-gameplan helpers ──────────────────────────────────────────────


def _offense_gameplan(
    *,
    normals: dict[int, CustomPlayRef] | None = None,
    specials: dict[int, CustomPlayRef] | None = None,
) -> GamePlan:
    """Empty offense gameplan with the given normal slots (0-based) and custom
    special slots (1-based category) filled."""
    return build_gameplan(ProfileType.OFFENSE, normals, specials)


def _defense_gameplan(
    *,
    normals: dict[int, CustomPlayRef] | None = None,
    specials: dict[int, CustomPlayRef] | None = None,
) -> GamePlan:
    """Empty defense gameplan (no clock slots) with the given slots filled."""
    return build_gameplan(ProfileType.DEFENSE, normals, specials)


# ── pick_replacement (constructed gameplans) ──────────────────────────────────

RM_MAX_0 = Rules(offense_categories={"Run Middle": OffenseCategoryRule(max_count=0)})
OTHER_RM = "DN28RMX3"  # a second offense Run Middle play in the pool
OTHER_DEFENSE = "MN31RLD5"  # a second defense Run Left play in the pool


@pytest.fixture(scope="module")
def pool() -> PlayPool:
    return read_play_pool(PLAYS, labels=PNFL_LABELS)


def _entries(pool: PlayPool, *names: str) -> list[CustomPlayRef]:
    """The `.pln` entries for pool plays, in order."""
    entries: list[CustomPlayRef] = []
    for name in names:
        record = pool.find_by_name(name)
        assert record is not None
        entries.append(build_custom_play(record, pool.root_dir))
    return entries


def test_pick_skips_play_already_in_gameplan(pool: PlayPool) -> None:
    entries = _entries(pool, NORMAL_REPL, NORMAL_TARGET)
    gp = _offense_gameplan(normals={0: offense_normal("OLDRUN"), 1: entries[0]})
    picked = pick_replacement(gp, "OLDRUN", entries, Rules(), pool)
    assert picked.skipped == (Skipped(NORMAL_REPL, ("already in the game plan",)),)
    assert picked.entry is not None and picked.entry.name == NORMAL_TARGET
    assert picked.updated is not None
    assert play_name(picked.updated.normal_plays[0]) == NORMAL_TARGET
    assert picked.updated == _offense_gameplan(normals={0: entries[1], 1: entries[0]})


def test_pick_skips_play_breaking_a_rule(pool: PlayPool) -> None:
    gp = _offense_gameplan(normals={0: offense_normal("OLDRUN")})
    picked = pick_replacement(
        gp, "OLDRUN", _entries(pool, NORMAL_REPL, NORMAL_TARGET), RM_MAX_0, pool
    )
    assert picked.skipped == (
        Skipped(
            NORMAL_REPL,
            ("fails check: Run Middle: 1 play; allows at most 0.",),
        ),
    )
    assert picked.entry is not None and picked.entry.name == NORMAL_TARGET


def test_pick_none_fits(pool: PlayPool) -> None:
    (target,) = _entries(pool, NORMAL_TARGET)
    gp = _offense_gameplan(normals={0: offense_normal("OLDRUN"), 1: target})
    picked = pick_replacement(
        gp, "OLDRUN", _entries(pool, NORMAL_REPL, NORMAL_TARGET), RM_MAX_0, pool
    )
    assert picked.updated is None and picked.entry is None
    assert [i for i, _ in picked.normal_hits] == [0]
    assert [s.name for s in picked.skipped] == [NORMAL_REPL, NORMAL_TARGET]


def test_pick_game_plan_with_a_play_that_does_not_exist_is_not_replaced(
    pool: PlayPool,
) -> None:
    """GHOST, in slot 2, is not in the pool, so the game plan fails `check`
    with any replacement, as it did before the swap."""
    (target,) = _entries(pool, NORMAL_TARGET)
    gp = _offense_gameplan(normals={0: target, 1: offense_normal("GHOST")})
    picked = pick_replacement(
        gp, NORMAL_TARGET, _entries(pool, NORMAL_REPL), Rules(), pool
    )
    assert picked.updated is None and picked.entry is None
    assert picked.skipped == (
        Skipped(
            NORMAL_REPL,
            (
                "fails check: GHOST: In slot 2 (1-2), "
                "but plays\\GHOST.PLY does not exist.",
            ),
        ),
    )


def test_pick_no_hits(pool: PlayPool) -> None:
    gp = _offense_gameplan(normals={0: offense_normal("OLDRUN")})
    picked = pick_replacement(gp, MISSING, _entries(pool, NORMAL_REPL), Rules(), pool)
    assert picked == Picked(None, None, [], [], ())


def test_pick_plan_still_failing_check_is_not_replaced(pool: PlayPool) -> None:
    """Run Middle is over its cap before the swap and still is after it."""
    (run_middle,) = _entries(pool, NORMAL_REPL)
    gp = _offense_gameplan(normals={0: offense_normal("OLDRUN"), 1: run_middle})
    picked = pick_replacement(gp, "OLDRUN", _entries(pool, OTHER_RM), RM_MAX_0, pool)
    assert picked.updated is None and picked.entry is None
    assert picked.skipped == (
        Skipped(
            OTHER_RM,
            ("fails check: Run Middle: 2 plays; allows at most 0.",),
        ),
    )


def test_pick_swap_that_fixes_the_plan_is_used(pool: PlayPool) -> None:
    """The play being replaced puts Run Middle over its cap; swapping it fixes
    the plan, so the replacement is used."""
    gp = _offense_gameplan(normals={0: _entries(pool, NORMAL_REPL)[0]})
    picked = pick_replacement(
        gp, NORMAL_REPL, _entries(pool, NORMAL_TARGET), RM_MAX_0, pool
    )
    assert picked.entry is not None and picked.entry.name == NORMAL_TARGET
    assert picked.skipped == ()


def test_pick_play_replaced_by_itself(pool: PlayPool) -> None:
    """The play being replaced is not 'already in the game plan'."""
    gp = _offense_gameplan(normals={0: _entries(pool, NORMAL_TARGET)[0]})
    picked = pick_replacement(
        gp, NORMAL_TARGET, _entries(pool, NORMAL_TARGET), Rules(), pool
    )
    assert picked.entry is not None and picked.skipped == ()


def test_pick_model_refusal_keeps_the_text_for_one_replacement(
    pool: PlayPool,
) -> None:
    gp = _offense_gameplan(normals={0: offense_normal("OLDRUN")})
    picked = pick_replacement(
        gp, "OLDRUN", _entries(pool, SPECIAL_REPL), Rules(), pool, Path("x.pln")
    )
    assert picked.updated is None and picked.entry is None
    assert str(picked.refused).startswith(
        "x.pln: Normal slot 0 contains a special play"
    )


def test_pick_refused_later_replacement_named_and_skips_kept(
    pool: PlayPool,
) -> None:
    """With a list, the refusal names the replacement; earlier skips stay."""
    entries = _entries(pool, NORMAL_REPL, DEFENSE_REPL, NORMAL_TARGET)
    gp = _offense_gameplan(normals={0: offense_normal("OLDRUN"), 1: entries[0]})
    picked = pick_replacement(gp, "OLDRUN", entries, Rules(), pool, Path("x.pln"))
    assert picked.updated is None and picked.entry is None
    assert picked.skipped == (Skipped(NORMAL_REPL, ("already in the game plan",)),)
    assert str(picked.refused) == (
        f"x.pln: '{DEFENSE_REPL}' does not fit: Normal slot 0: play has "
        "defensive play_category=0x92, but profile_type is OFFENSE."
    )


def test_pick_defense_skips_play_already_in_gameplan(pool: PlayPool) -> None:
    entries = _entries(pool, DEFENSE_REPL, OTHER_DEFENSE)
    gp = _defense_gameplan(normals={0: defense_normal("OLDDEF"), 1: entries[0]})
    picked = pick_replacement(gp, "OLDDEF", entries, Rules(), pool)
    assert picked.skipped == (Skipped(DEFENSE_REPL, ("already in the game plan",)),)
    assert picked.entry is not None and picked.entry.name == OTHER_DEFENSE


# ── replace_in_gameplan (pure) ────────────────────────────────────────────────


def test_replace_no_match_unchanged() -> None:
    gp = _offense_gameplan(normals={0: offense_normal("OLDRUN")})
    normal_hits, special_hits = replace_in_gameplan(gp, MISSING, offense_normal("NEW"))
    assert not normal_hits and not special_hits
    assert gp == _offense_gameplan(normals={0: offense_normal("OLDRUN")})


def test_replace_offense_normal_multiple_slots() -> None:
    """Offense normal play in several slots: all swap; bystander preserved."""
    old = offense_normal("OLDRUN")
    gp = _offense_gameplan(
        normals={0: old, 5: old, 63: old, 1: offense_normal("KEEPME", 0x09)}
    )
    new = offense_normal("NEW", 0x09)
    normal_hits, special_hits = replace_in_gameplan(gp, "OLDRUN", new)
    assert [i for i, _ in normal_hits] == [0, 5, 63] and special_hits == []
    assert [play_name(gp.normal_plays[i]) for i in (0, 5, 63)] == ["NEW"] * 3
    assert play_name(gp.normal_plays[1]) == "KEEPME"  # bystander preserved
    assert gp == _offense_gameplan(
        normals={0: new, 5: new, 63: new, 1: offense_normal("KEEPME", 0x09)}
    )


def test_replace_defense_normal() -> None:
    gp = _defense_gameplan(
        normals={0: defense_normal("OLDDEF"), 1: defense_normal("KEEPDEF")}
    )
    normal_hits, special_hits = replace_in_gameplan(
        gp, "OLDDEF", defense_normal("NEWDEF")
    )
    assert [i for i, _ in normal_hits] == [0] and special_hits == []
    assert play_name(gp.normal_plays[0]) == "NEWDEF"
    assert play_name(gp.normal_plays[1]) == "KEEPDEF"  # bystander preserved
    assert gp == _defense_gameplan(
        normals={0: defense_normal("NEWDEF"), 1: defense_normal("KEEPDEF")}
    )


def test_replace_offense_special() -> None:
    gp = _offense_gameplan(
        specials={1: offense_special("OLDFG", 1), 2: offense_special("KEEPKICK", 2)}
    )
    normal_hits, special_hits = replace_in_gameplan(
        gp, "OLDFG", offense_special("NEWFG", 1)
    )
    assert normal_hits == [] and [n for n, _ in special_hits] == [1]
    assert play_name(gp.custom_special_plays[0]) == "NEWFG"
    assert (
        play_name(gp.custom_special_plays[1]) == "KEEPKICK"
    )  # other special preserved
    assert gp == _offense_gameplan(
        specials={1: offense_special("NEWFG", 1), 2: offense_special("KEEPKICK", 2)}
    )


def test_replace_defense_special() -> None:
    gp = _defense_gameplan(
        specials={2: defense_special("OLDKR", 2), 3: defense_special("KEEPPR", 3)}
    )
    normal_hits, special_hits = replace_in_gameplan(
        gp, "OLDKR", defense_special("NEWKR", 2)
    )
    assert normal_hits == [] and [n for n, _ in special_hits] == [2]
    assert play_name(gp.custom_special_plays[1]) == "NEWKR"  # category 2 → index 1
    assert play_name(gp.custom_special_plays[2]) == "KEEPPR"  # other special preserved
    assert gp == _defense_gameplan(
        specials={2: defense_special("NEWKR", 2), 3: defense_special("KEEPPR", 3)}
    )


def test_replace_case_insensitive_target() -> None:
    gp = _offense_gameplan(normals={7: offense_normal("MixedCase")})
    normal_hits, _ = replace_in_gameplan(gp, "mixedcase", offense_normal("NEW"))
    assert [i for i, _ in normal_hits] == [7] and play_name(gp.normal_plays[7]) == "NEW"
    assert gp == _offense_gameplan(normals={7: offense_normal("NEW")})


def test_replace_special_into_normal_raises() -> None:
    gp = _offense_gameplan(normals={0: offense_normal("OLDRUN")})
    with pytest.raises(AthcError):
        replace_in_gameplan(gp, "OLDRUN", offense_special("FG", 1))


def test_refused_entry_leaves_the_game_plan_unchanged() -> None:
    """A refused entry in a normal and a special slot: both put back."""
    old = offense_normal("OLDRUN")
    gp = _offense_gameplan(
        normals={0: old, 3: old}, specials={1: offense_special("OLDRUN", 1)}
    )
    with pytest.raises(AthcError):
        replace_in_gameplan(gp, "OLDRUN", defense_normal("DEFPLAY"))
    assert gp == _offense_gameplan(
        normals={0: old, 3: old}, specials={1: offense_special("OLDRUN", 1)}
    )


def test_second_entry_is_tried_on_the_original_game_plan(pool: PlayPool) -> None:
    """The first entry fails `check` after the swap; the second is tried on
    the game plan as it was, not on the one holding the first."""
    gp = _offense_gameplan(normals={0: offense_normal("OLDRUN")})
    entries = _entries(pool, NORMAL_REPL, NORMAL_TARGET)
    picked = pick_replacement(gp, "OLDRUN", entries, RM_MAX_0, pool)
    assert picked.entry is not None and picked.entry.name == NORMAL_TARGET
    assert picked.updated == _offense_gameplan(normals={0: entries[1]})
    assert gp == _offense_gameplan(normals={0: offense_normal("OLDRUN")})


def test_replace_wrong_special_category_raises() -> None:
    gp = _offense_gameplan(specials={1: offense_special("OLDFG", 1)})
    with pytest.raises(AthcError):
        replace_in_gameplan(gp, "OLDFG", offense_special("KICK", 2))


def test_replace_wrong_side_raises() -> None:
    gp = _offense_gameplan(normals={0: offense_normal("OLDRUN")})
    with pytest.raises(AthcError):
        replace_in_gameplan(gp, "OLDRUN", defense_normal("DEFPLAY"))


def test_replace_error_names_the_path_first() -> None:
    gp = _offense_gameplan(normals={0: offense_normal("OLDRUN")})
    with pytest.raises(AthcError) as exc:
        replace_in_gameplan(gp, "OLDRUN", offense_special("FG", 1), Path("x.pln"))
    assert str(exc.value).startswith("x.pln: Normal slot 0 contains a special")
    assert exc.value.path == Path("x.pln")


# ── format_replacement_lines (short category; normal vs special phrasing) ──────


def test_format_lines_normal_slot() -> None:
    line = format_replacement_lines(
        Path("OFF.pln"),
        [(0, offense_normal("OLDRUN"))],
        [],
        offense_normal("NEWRUN", 0x09),
        PNFL_LABELS,
    )
    assert line == ["OFF.pln: Replaced 'OLDRUN' (RL) with 'NEWRUN' (RM) in slot 1-1"]


def test_replace_one_normal_slot_says_slot() -> None:
    """One normal hit reads `in slot`, singular."""
    old = offense_normal("OLD", 0x09)
    line = format_replacement_lines(
        Path("OFF.pln"),
        [(2, old)],
        [],
        offense_normal("NEW", 0x09),
        PNFL_LABELS,
    )
    assert line == ["OFF.pln: Replaced 'OLD' (RM) with 'NEW' (RM) in slot 1-3"]


def test_format_lines_multiple_normal_slots() -> None:
    """Many normal hits collapse to one line, slots listed in order."""
    dup = offense_normal("DUP", 0x09)
    line = format_replacement_lines(
        Path("OFF.pln"),
        [(2, dup), (13, dup)],
        [],
        offense_normal("NEW", 0x09),
        PNFL_LABELS,
    )
    assert line == ["OFF.pln: Replaced 'DUP' (RM) with 'NEW' (RM) in slots 1-3, 4-2"]


def test_format_lines_special_slot() -> None:
    line = format_replacement_lines(
        Path("OFF.pln"),
        [],
        [(1, offense_special("OLDFG", 1))],
        offense_special("NEWFG", 1),
        PNFL_LABELS,
    )
    assert line == [
        "OFF.pln: Replaced 'OLDFG' (Field Goal/PAT) with 'NEWFG' (Field Goal/PAT) "
        "in special slot 1"
    ]


# ── command: usage / replacement resolution ───────────────────────────────────


def test_cli_bare_is_missing_play(runner) -> None:
    result = runner.invoke(replace_play, [])
    assert result.exit_code == 2
    assert result.stderr.endswith("Error: Missing argument 'PLAY'.\n")


def test_cli_one_name_is_usage_error(runner) -> None:
    result = runner.invoke(replace_play, [NORMAL_TARGET])
    assert result.exit_code == 2
    assert "Missing argument 'REPLACEMENT...'." in result.stderr


def test_cli_every_name_is_a_play(
    runner, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The location is `--path`: a name that is also a folder is still a
    replacement."""
    (tmp_path / RM_REPL).mkdir()
    p = _copy_offense(tmp_path)
    monkeypatch.chdir(tmp_path)
    result = runner.invoke(replace_play, [NORMAL_TARGET, RM_REPL, "--path", str(p)])
    assert result.exit_code == 0
    assert _records(p)[TARGET_SLOT] == RM_REPL_RECORD


def test_cli_repeated_replacement_tried_once(runner, tmp_path: Path) -> None:
    """A replacement listed again, in any case, is tried once, where it first
    stands."""
    p = _copy_offense(tmp_path)
    result = runner.invoke(
        replace_play,
        [NORMAL_TARGET, NORMAL_REPL, NORMAL_REPL.lower(), RL_REPL, "--path", str(p)],
    )
    assert result.exit_code == 0
    assert result.stdout == (  # one SKIP: the repeat is not tried again
        f"SKIP {p}: '{NORMAL_REPL}' already in the game plan\n"
        f"OK   {p}: Replaced '{NORMAL_TARGET}' (RL) with '{RL_REPL}' (RL) in slot 1-1\n"
    )


def test_cli_repeated_replacement_named_once_in_the_tally(
    runner, tmp_path: Path
) -> None:
    _copy_offense(tmp_path)
    result = runner.invoke(
        replace_play,
        [NORMAL_TARGET, RM_REPL, RM_REPL.lower(), "--path", str(tmp_path)],
    )
    assert result.stdout.endswith(
        f"\n'{NORMAL_TARGET}' -> '{RM_REPL}': replaced 1 instance in "
        "1 game plan, 0 failed, 0 not replaced\n"
    )


def test_cli_every_replacement_must_be_in_pool(runner, tmp_path: Path) -> None:
    p = _copy_offense(tmp_path)
    original = p.read_bytes()
    result = runner.invoke(
        replace_play, [NORMAL_TARGET, NORMAL_REPL, MISSING, "--path", str(p)]
    )
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL Replacement play '{MISSING}' is not in the play pool.\n"
    )
    assert p.read_bytes() == original


def test_cli_no_quiet_option(runner, tmp_path: Path) -> None:
    p = _copy_offense(tmp_path)
    original = p.read_bytes()
    result = runner.invoke(
        replace_play, [NORMAL_TARGET, NORMAL_REPL, "--path", str(p), "-q"]
    )
    assert result.exit_code == 2
    assert result.stderr.endswith("Error: No such option '-q'.\n")
    assert p.read_bytes() == original


def test_cli_league_that_does_not_exist_fails_first(
    runner, config_dir: Path, tmp_path: Path
) -> None:
    """Before the path, which is missing too."""
    missing = tmp_path / "nope.pln"
    result = runner.invoke(
        replace_play,
        ["OLDRUN", NORMAL_REPL, "--path", str(missing), "--league", "NOPE"],
    )
    assert result.exit_code == 2
    assert result.stderr == league_not_found(config_dir, "NOPE", LEAGUE)
    assert result.stdout == ""


def test_cli_replacement_not_in_pool_exit_2(runner, tmp_path: Path) -> None:
    p = _copy_offense(tmp_path)
    original = p.read_bytes()
    result = runner.invoke(replace_play, [NORMAL_TARGET, MISSING, "--path", str(p)])
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL Replacement play '{MISSING}' is not in the play pool.\n"
    )
    assert p.read_bytes() == original


def test_cli_replacement_case_insensitive(runner, tmp_path: Path) -> None:
    p = _copy_offense(tmp_path)
    result = runner.invoke(
        replace_play, [NORMAL_TARGET, RM_REPL.lower(), "--path", str(p)]
    )
    assert result.exit_code == 0
    assert _records(p)[TARGET_SLOT] == RM_REPL_RECORD


# ── command: single file ──────────────────────────────────────────────────────


def _copy_offense(tmp_path: Path, name: str = "offense.pln") -> Path:
    dst = tmp_path / name
    shutil.copy2(GP_OFFENSE, dst)
    return dst


def test_cli_single_file_replaces_normal(runner, tmp_path: Path) -> None:
    """Target in one slot: swapped; every other slot kept."""
    p = _copy_offense(tmp_path)
    result = runner.invoke(replace_play, [NORMAL_TARGET, RM_REPL, "--path", str(p)])
    assert result.exit_code == 0
    assert _records(p) == _offense_with(TARGET_SLOT, RM_REPL_RECORD)
    # The same counts of plays: J95 and S98 as offense.pln has them.
    assert _tail(p) in (_tail(GP_OFFENSE), _tail(GP_OFFENSE) + b"\x00")
    assert p.stat().st_size % 2 == 0  # even: an offense game plan
    assert result.stdout == (
        f"OK   {p}: Replaced '{NORMAL_TARGET}' (RL) with '{RM_REPL}' (RM) in slot 1-1\n"
    )


def test_cli_play_in_several_slots_not_replaced(runner, tmp_path: Path) -> None:
    """One replacement in several slots is a duplicate, which fails check.
    defense.pln, saved by the game, holds MN31PL02 at 11-4 and 12-4."""
    p = tmp_path / "defense.pln"
    shutil.copy2(GP_DEFENSE, p)
    result = runner.invoke(
        replace_play, ["MN31PL02", PASS_LONG_DEFENSE, "--path", str(p)]
    )
    assert result.exit_code == 1
    assert result.stdout == (
        f"SKIP {p}: '{PASS_LONG_DEFENSE}' fails check: {PASS_LONG_DEFENSE}: "
        "Duplicate in slot 48 (12-4); already in slot 44 (11-4).\n"
        f"{p}: 'MN31PL02' not replaced, no valid replacement\n"
    )
    assert p.read_bytes() == GP_DEFENSE.read_bytes()


def test_cli_output_uses_game_names_without_league_labels(
    runner, league: Path, swap_pool: Path, tmp_path: Path
) -> None:
    (league / "league.toml").write_text(
        league_toml(swap_pool, labels=False), encoding="utf-8"
    )
    p = _copy_offense(tmp_path)
    result = runner.invoke(replace_play, [NORMAL_TARGET, RM_REPL, "--path", str(p)])
    assert result.exit_code == 0
    assert result.stdout == (
        f"OK   {p}: Replaced '{NORMAL_TARGET}' (Run Left) with '{RM_REPL}' "
        "(Run Middle) in slot 1-1\n"
    )


def test_cli_single_file_replaces_special(runner, tmp_path: Path) -> None:
    """offense.pln's custom Kickoff, LIONKICK, swapped; every other slot kept."""
    p = _copy_offense(tmp_path)
    result = runner.invoke(replace_play, [KICKOFF_REPL, KICKOFF_SWAP, "--path", str(p)])
    assert result.exit_code == 0
    assert _records(p) == _offense_with(KICKOFF_SLOT, KICKOFF_SWAP_RECORD)
    assert result.stdout == (
        f"OK   {p}: Replaced '{KICKOFF_REPL}' (Kickoff) with '{KICKOFF_SWAP}' "
        "(Kickoff) in special slot 2\n"
    )


def test_cli_single_file_target_case_insensitive(runner, tmp_path: Path) -> None:
    p = _copy_offense(tmp_path)
    result = runner.invoke(
        replace_play, [NORMAL_TARGET.lower(), RM_REPL, "--path", str(p)]
    )
    assert result.exit_code == 0
    assert _records(p)[TARGET_SLOT] == RM_REPL_RECORD


def test_cli_single_file_miss_exit_1(runner, tmp_path: Path) -> None:
    p = _copy_offense(tmp_path)
    original = p.read_bytes()
    result = runner.invoke(replace_play, [MISSING, NORMAL_REPL, "--path", str(p)])
    assert result.exit_code == 1
    assert result.stdout == f"{p}: '{MISSING}' not found\n"
    assert p.read_bytes() == original  # untouched


# ── command: backup replacements and league rules ─────────────────────────────


def test_cli_backup_used_when_first_already_in_plan(runner, tmp_path: Path) -> None:
    p = _copy_offense(tmp_path)
    result = runner.invoke(
        replace_play, [NORMAL_TARGET, NORMAL_REPL, RL_REPL, "--path", str(p)]
    )
    assert result.exit_code == 0
    assert result.stdout == (
        f"SKIP {p}: '{NORMAL_REPL}' already in the game plan\n"
        f"OK   {p}: Replaced '{NORMAL_TARGET}' (RL) with '{RL_REPL}' (RL) in slot 1-1\n"
    )
    assert _records(p)[TARGET_SLOT] == RL_REPL_RECORD


# offense.pln holds 10 Run Middle plays (3-1 to 5-2), by the user category of
# each play file: one more breaks this rule.
RM_MAX_10 = "[offense.RM]\nmax_count = 10\n"
RM_OVER = "fails check: Run Middle: 11 plays; allows at most 10.\n"


def test_cli_backup_used_when_first_breaks_rule(
    runner, league: Path, tmp_path: Path
) -> None:
    (league / "gameplan.toml").write_text(RM_MAX_10, "utf-8")
    p = _copy_offense(tmp_path)
    result = runner.invoke(
        replace_play, [NORMAL_TARGET, RM_REPL, RL_REPL, "--path", str(p)]
    )
    assert result.exit_code == 0
    assert result.stdout == (
        f"SKIP {p}: '{RM_REPL}' {RM_OVER}"
        f"OK   {p}: Replaced '{NORMAL_TARGET}' (RL) with '{RL_REPL}' (RL) in slot 1-1\n"
    )


def test_cli_rollout_cap_uses_the_play_file(
    runner, league: Path, tmp_path: Path
) -> None:
    """The rollout flag comes from the play file. Of offense.pln's 7 Pass Short
    Left plays, AF1AwagR's and PS1HwagR's QB rolls out (to some 700 units
    outside a tackle); KC1AHwgR's does too, JJ1AdrgZ's stays in the pocket."""
    (league / "gameplan.toml").write_text(
        "[offense.PSL]\nmax_rollouts_count = 2\n", "utf-8"
    )
    p = _copy_offense(tmp_path)
    result = runner.invoke(
        replace_play, [NORMAL_TARGET, PSL_ROLLOUT, PSL_POCKET, "--path", str(p)]
    )
    assert result.exit_code == 0
    assert result.stdout == (
        f"SKIP {p}: '{PSL_ROLLOUT}' fails check: Pass Short Left: "
        "3 of 8 rollouts; allows at most 2.\n"
        f"OK   {p}: Replaced '{NORMAL_TARGET}' (RL) with '{PSL_POCKET}' (PSL) in slot 1-1\n"
    )


# A swap across categories moves one play from the losing category to the
# gaining one; both counts are checked against the rules afterwards. offense.pln
# holds 7 Pass Short Left plays (5-3 to 7-1) and 7 Pass Medium Left (10-1 to
# 11-3), by the user category of each play file.
PSL_TARGET = "AF1AwagR"  # offense Pass Short Left, at 5-4 of offense.pln


def test_cli_cross_category_swap_within_limits(
    runner, league: Path, tmp_path: Path
) -> None:
    """PSL -> PML lands the losing category on its min_count and the gaining one
    on its max_count, so the plan still passes check and the swap is made."""
    (league / "gameplan.toml").write_text(
        "[offense.PSL]\nmin_count = 6\n[offense.PML]\nmax_count = 8\n", "utf-8"
    )
    p = _copy_offense(tmp_path)
    result = runner.invoke(replace_play, [PSL_TARGET, PML_SWAP, "--path", str(p)])
    assert result.exit_code == 0
    assert result.stdout == (
        f"OK   {p}: Replaced '{PSL_TARGET}' (PSL) with '{PML_SWAP}' (PML) in slot 5-4\n"
    )
    assert _records(p) == _offense_with(PSL_TARGET_SLOT, PML_SWAP_RECORD)


def test_cli_cross_category_swap_leaves_losing_category_short(
    runner, league: Path, tmp_path: Path
) -> None:
    """PSL -> PML with PSL already at its min_count: the swap would leave PSL one
    short, so the plan fails check and nothing is replaced."""
    (league / "gameplan.toml").write_text(
        "[offense.PSL]\nmin_count = 7\n[offense.PML]\nmax_count = 8\n", "utf-8"
    )
    p = _copy_offense(tmp_path)
    result = runner.invoke(replace_play, [PSL_TARGET, PML_SWAP, "--path", str(p)])
    assert result.exit_code == 1
    assert result.stdout == (
        f"SKIP {p}: '{PML_SWAP}' fails check: Pass Short Left: "
        "6 plays; requires at least 7.\n"
        f"{p}: '{PSL_TARGET}' not replaced, no valid replacement\n"
    )
    assert p.read_bytes() == GP_OFFENSE.read_bytes()


def test_cli_no_valid_replacement_single_file(
    runner, league: Path, tmp_path: Path
) -> None:
    """The first breaks the rule; the second, SF35Hevy, is at 1-3 already."""
    (league / "gameplan.toml").write_text(RM_MAX_10, "utf-8")
    p = _copy_offense(tmp_path)
    result = runner.invoke(
        replace_play, [NORMAL_TARGET, RM_REPL, "SF35Hevy", "--path", str(p)]
    )
    assert result.exit_code == 1
    assert result.stdout == (
        f"SKIP {p}: '{RM_REPL}' {RM_OVER}"
        f"SKIP {p}: 'SF35Hevy' already in the game plan\n"
        f"{p}: '{NORMAL_TARGET}' not replaced, no valid replacement\n"
    )
    assert p.read_bytes() == GP_OFFENSE.read_bytes()


def test_cli_directory_counts_not_replaced(
    runner, league: Path, tmp_path: Path
) -> None:
    """a.pln takes the second replacement; b.pln, Denver's DEN-OGP1.pln, holds
    it already, and with the first fails check, so it is not replaced."""
    (league / "gameplan.toml").write_text(RM_MAX_10, "utf-8")
    a = _copy_offense(tmp_path, "a.pln")
    b = tmp_path / "b.pln"
    shutil.copy2(DENVER_2049 / "DEN-OGP1.pln", b)
    result = runner.invoke(
        replace_play, [NORMAL_TARGET, RM_REPL, RL_REPL, "--path", str(tmp_path)]
    )
    assert result.exit_code == 1
    assert result.stdout.endswith(
        f"\n'{NORMAL_TARGET}' -> '{RM_REPL}', '{RL_REPL}': replaced 1 instance "
        "in 1 game plan, 0 failed, 1 not replaced\n"
    )
    assert _records(a) == _offense_with(TARGET_SLOT, RL_REPL_RECORD)
    assert b.read_bytes() == (DENVER_2049 / "DEN-OGP1.pln").read_bytes()


def test_cli_refused_later_replacement_names_it(runner, tmp_path: Path) -> None:
    p = _copy_offense(tmp_path)
    result = runner.invoke(
        replace_play,
        [NORMAL_TARGET, NORMAL_REPL, DEFENSE_REPL, RL_REPL, "--path", str(p)],
    )
    assert result.exit_code == 2
    assert result.stdout == f"SKIP {p}: '{NORMAL_REPL}' already in the game plan\n"
    assert result.stderr == (
        f"FAIL {p}: '{DEFENSE_REPL}' does not fit: Normal slot 0: play has "
        "defensive play_category=0x92, but profile_type is OFFENSE.\n"
    )
    assert p.read_bytes() == GP_OFFENSE.read_bytes()


def test_cli_wildcard_path_works_like_a_folder(runner, tmp_path: Path) -> None:
    """A tally, and a matched plan without the play (defense.pln) stays silent."""
    a = _copy_offense(tmp_path, "a.pln")
    shutil.copy2(GP_DEFENSE, tmp_path / "b.pln")
    pattern = str(tmp_path / "*.pln")
    result = runner.invoke(replace_play, [NORMAL_TARGET, RM_REPL, "--path", pattern])
    assert result.exit_code == 0
    assert result.stdout == (
        f"OK   {a}: Replaced '{NORMAL_TARGET}' (RL) with '{RM_REPL}' (RM) in slot 1-1\n"
        "\n"
        f"'{NORMAL_TARGET}' -> '{RM_REPL}': replaced 1 instance in "
        "1 game plan, 0 failed, 0 not replaced\n"
    )


def test_cli_bad_rules_file_exit_2(runner, league: Path, tmp_path: Path) -> None:
    (league / "gameplan.toml").write_text("not = valid = toml", encoding="utf-8")
    p = _copy_offense(tmp_path)
    result = runner.invoke(replace_play, [NORMAL_TARGET, RM_REPL, "--path", str(p)])
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {league / 'gameplan.toml'}: {toml_error('not = valid = toml')}\n"
    )
    assert p.read_bytes() == GP_OFFENSE.read_bytes()


# ── command: no backups ───────────────────────────────────────────────────────


def test_writes_no_backup(runner, tmp_path: Path) -> None:
    p = _copy_offense(tmp_path)
    result = runner.invoke(replace_play, [NORMAL_TARGET, RM_REPL, "--path", str(p)])
    assert result.exit_code == 0
    assert list(tmp_path.glob("*.bak")) == []
    assert result.stdout == (  # no "<file>: backup <name>" line any more
        f"OK   {p}: Replaced '{NORMAL_TARGET}' (RL) with '{RM_REPL}' (RM) in slot 1-1\n"
    )


def test_no_backup_option_removed(runner, tmp_path: Path) -> None:
    p = _copy_offense(tmp_path)
    result = runner.invoke(
        replace_play, [NORMAL_TARGET, NORMAL_REPL, "--path", str(p), "--no-backup"]
    )
    assert result.exit_code == 2
    assert "No such option" in result.stderr


# ── command: directory / tree ─────────────────────────────────────────────────


def test_cli_directory_updates_matching_files(runner, tmp_path: Path) -> None:
    _copy_offense(tmp_path, "off1.pln")
    _copy_offense(tmp_path, "off2.pln")
    result = runner.invoke(
        replace_play, [NORMAL_TARGET, RM_REPL, "--path", str(tmp_path)]
    )
    assert result.exit_code == 0
    assert "replaced 2 instances in 2 game plans, 0 failed" in result.stdout
    for name in ("off1.pln", "off2.pln"):
        assert _records(tmp_path / name) == _offense_with(TARGET_SLOT, RM_REPL_RECORD)


def test_cli_directory_leaves_other_side_untouched(runner, tmp_path: Path) -> None:
    _copy_offense(tmp_path)
    def_pln = tmp_path / "defense.pln"
    shutil.copy2(GP_DEFENSE, def_pln)
    original_def = def_pln.read_bytes()
    result = runner.invoke(
        replace_play, [NORMAL_TARGET, RM_REPL, "--path", str(tmp_path)]
    )
    assert result.exit_code == 0
    assert "in 1 game plan, 0 failed" in result.stdout
    assert def_pln.read_bytes() == original_def  # no OR45RL01 there → untouched


def test_cli_directory_no_hits_exit_1(runner, tmp_path: Path) -> None:
    _copy_offense(tmp_path)
    result = runner.invoke(
        replace_play, [MISSING, NORMAL_REPL, "--path", str(tmp_path)]
    )
    assert result.exit_code == 1
    assert "replaced 0 instances in 0 game plans, 0 failed" in result.stdout


def test_cli_recursive_replaces_in_subdir(runner, tmp_path: Path) -> None:
    sub = tmp_path / "team_a"
    sub.mkdir()
    _copy_offense(sub)
    result = runner.invoke(
        replace_play, [NORMAL_TARGET, RM_REPL, "--path", str(tmp_path), "-r"]
    )
    assert result.exit_code == 0
    assert _records(sub / "offense.pln")[TARGET_SLOT] == RM_REPL_RECORD


# ── command: validation / errors (target left untouched) ──────────────────────


def test_cli_replacement_special_for_normal_fails(runner, tmp_path: Path) -> None:
    """A Kickoff offense.pln lacks; its own special plays are already in it."""
    p = _copy_offense(tmp_path)
    result = runner.invoke(
        replace_play, [NORMAL_TARGET, KICKOFF_SWAP, "--path", str(p)]
    )
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {p}: Normal slot 0 contains a special play "
        "(special_category=2); only non-special plays allowed in normal "
        "slots.\n"
    )
    assert list(tmp_path.glob("*.bak")) == []
    assert p.read_bytes() == GP_OFFENSE.read_bytes()


def test_cli_replacement_wrong_side_fails(runner, tmp_path: Path) -> None:
    p = _copy_offense(tmp_path)
    result = runner.invoke(
        replace_play, [NORMAL_TARGET, DEFENSE_REPL, "--path", str(p)]
    )
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {p}: Normal slot 0: play has defensive play_category=0x92, "
        "but profile_type is OFFENSE.\n"
    )
    assert list(tmp_path.glob("*.bak")) == []
    assert p.read_bytes() == GP_OFFENSE.read_bytes()


def test_cli_replacement_wrong_special_category_fails(runner, tmp_path: Path) -> None:
    """offense.pln's FG/PAT, SFFGXPAT, for a Kickoff."""
    p = _copy_offense(tmp_path)
    result = runner.invoke(replace_play, [SPECIAL_REPL, KICKOFF_SWAP, "--path", str(p)])
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {p}: Special category 1: custom play has special_category=2.\n"
    )
    assert list(tmp_path.glob("*.bak")) == []
    assert p.read_bytes() == GP_OFFENSE.read_bytes()


def test_cli_missing_path_exit_2(runner, tmp_path: Path) -> None:
    missing = tmp_path / "nope.pln"
    result = runner.invoke(
        replace_play, [NORMAL_TARGET, NORMAL_REPL, "--path", str(missing)]
    )
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {missing}: {FILE_NOT_FOUND}\n"
    assert result.stdout == ""  # a single path that failed: no tally


def test_cli_malformed_pln_exit_2(runner, tmp_path: Path) -> None:
    bad = tmp_path / "broken.pln"
    bad.write_bytes(b"\x00\x01\x02")
    result = runner.invoke(
        replace_play, [NORMAL_TARGET, NORMAL_REPL, "--path", str(bad)]
    )
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {bad}: File too small to contain PLN header and offsets table.\n"
    )


def test_cli_invalid_play_path_exit_2(runner, league: Path, tmp_path: Path) -> None:
    (league / "league.toml").write_text(
        league_toml(tmp_path / "missing"), encoding="utf-8"
    )
    p = _copy_offense(tmp_path)
    result = runner.invoke(replace_play, [NORMAL_TARGET, NORMAL_REPL, "--path", str(p)])
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {tmp_path / 'missing'}: {PATH_NOT_FOUND} "
        "Run 'athc config set play_path FOLDER'.\n"
    )


def test_cli_play_path_option_removed(runner, tmp_path: Path) -> None:
    p = _copy_offense(tmp_path)
    result = runner.invoke(
        replace_play,
        [NORMAL_TARGET, NORMAL_REPL, "--path", str(p), "--play-path", str(PLAYS)],
    )
    assert result.exit_code == 2
    assert "No such option" in result.stderr


def test_cli_continues_past_failed_file(runner, tmp_path: Path) -> None:
    _copy_offense(tmp_path)
    (tmp_path / "broken.pln").write_bytes(b"\x00\x01\x02")
    result = runner.invoke(
        replace_play, [NORMAL_TARGET, RM_REPL, "--path", str(tmp_path)]
    )
    assert result.exit_code == 2
    assert "replaced 1 instance in 1 game plan, 1 failed" in result.stdout


def test_cli_bug_in_one_file_keeps_the_batch_going(
    runner, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, log_dir: Path
) -> None:
    """A bug on one file is reported as unexpected and leaves it as it was;
    the other file is still edited, and the run exits 2."""
    doomed = _copy_offense(tmp_path, "doomed.pln")
    good = _copy_offense(tmp_path, "good.pln")

    def read(path: str) -> GamePlan:
        if Path(path) == doomed:
            raise RuntimeError("kaboom")
        return read_gameplan(path)

    monkeypatch.setattr("athc.cli.gameplan.replace_play.read_gameplan", read)
    result = runner.invoke(
        replace_play, [NORMAL_TARGET, RM_REPL, "--path", str(tmp_path)]
    )
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {doomed}: Unexpected error. See {log_dir / 'athc.log'} for details.\n"
    )
    assert result.stdout == (
        f"OK   {good}: Replaced '{NORMAL_TARGET}' (RL) with '{RM_REPL}' (RM) in slot 1-1\n"
        "\n"
        f"'{NORMAL_TARGET}' -> '{RM_REPL}': replaced 1 instance in "
        "1 game plan, 1 failed, 0 not replaced\n"
    )
    assert _records(good) == _offense_with(TARGET_SLOT, RM_REPL_RECORD)
    assert doomed.read_bytes() == GP_OFFENSE.read_bytes()


# ── your team's game plans ────────────────────────────────────────────────────

# Denver's four game plans, named after their keys, in .lg2 order.
TEAM_PLANS = ("OFF1.pln", "DEF1.pln", "OFF2.pln", "DEF2.pln")


def tally(repl: str, n: int, failed: int) -> str:
    """The summary line for `n` replacements of OR45RL01, one per game plan."""
    instances = "1 instance" if n == 1 else f"{n} instances"
    plans = "1 game plan" if n == 1 else f"{n} game plans"
    return (
        f"'OR45RL01' -> '{repl}': replaced {instances} in {plans}, "
        f"{failed} failed, 0 not replaced"
    )


def team_league(
    league: Path, tmp_path: Path, names: tuple[str, ...] = TEAM_PLANS, **settings
) -> Path:
    """The league's .lg2 and .lge in `tmp_path/lg2`, Denver's four game plans
    named `names`, `path` and `settings` set; returns Denver's league folder,
    made but empty."""
    lg2_dir = tmp_path / "lg2"
    lg2_dir.mkdir()
    off1, def1, off2, def2 = names
    record = team(
        ("o1.prf", off1), ("d1.prf", def1), ("o2.prf", off2), ("d2.prf", def2)
    )
    (lg2_dir / f"{LEAGUE}.lg2").write_bytes(record)
    (lg2_dir / f"{LEAGUE}.lge").write_bytes(lge(TEAM_NAMES[0]))
    set_league(league, path=lg2_dir, **settings)
    folder = lg2_dir / "PNFL" / "2049" / "Plans" / "Team"
    folder.mkdir(parents=True)
    return folder


def write_team_plans(folder: Path, names: tuple[str, ...] = TEAM_PLANS) -> None:
    """offense.pln, holding OR45RL01, as each offense game plan; defense.pln,
    which lacks it, as each defense one."""
    for name in dict.fromkeys(names):
        source = GP_OFFENSE if name.startswith("OFF") else GP_DEFENSE
        shutil.copy2(source, folder / name)


def replaced_line(path: Path) -> str:
    return f"OK   {path}: Replaced '{NORMAL_TARGET}' (RL) with '{RM_REPL}' (RM) in slot 1-1\n"


def test_cli_default_scope_is_your_teams_game_plans(
    runner, league: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No --path: your team's four in .lg2 order, misses silent, then the
    tally; a game plan in the current folder is not touched."""
    folder = team_league(league, tmp_path, team="Denver")
    write_team_plans(folder)
    here = tmp_path / "here"
    here.mkdir()
    draft = _copy_offense(here)
    monkeypatch.chdir(here)
    result = runner.invoke(replace_play, [NORMAL_TARGET, RM_REPL])
    assert result.exit_code == 0
    assert result.stdout == (
        replaced_line(folder / "OFF1.pln")
        + replaced_line(folder / "OFF2.pln")
        + "\n"
        + tally(RM_REPL, 2, 0)
        + "\n"
    )
    assert draft.read_bytes() == GP_OFFENSE.read_bytes()


def test_cli_shared_game_plan_once(runner, league: Path, tmp_path: Path) -> None:
    names = ("OFF.pln", "DEF.pln", "OFF.pln", "DEF.pln")
    folder = team_league(league, tmp_path, names, team="Denver")
    write_team_plans(folder, names)
    result = runner.invoke(replace_play, [NORMAL_TARGET, RM_REPL])
    assert result.exit_code == 0
    assert result.stdout == (
        replaced_line(folder / "OFF.pln") + "\n" + tally(RM_REPL, 1, 0) + "\n"
    )


@pytest.mark.parametrize(("key", "replaced"), [("off2", True), ("DEF1", False)])
def test_cli_key_is_one_file(
    runner, league: Path, tmp_path: Path, key: str, replaced: bool
) -> None:
    """A key is one game plan: its line, no tally."""
    folder = team_league(league, tmp_path, team="Denver")
    write_team_plans(folder)
    result = runner.invoke(replace_play, [NORMAL_TARGET, RM_REPL, "--path", key])
    if replaced:
        assert result.exit_code == 0
        assert result.stdout == replaced_line(folder / "OFF2.pln")
    else:
        assert result.exit_code == 1
        assert result.stdout == f"{folder / 'DEF1.pln'}: '{NORMAL_TARGET}' not found\n"
    assert (folder / "OFF1.pln").read_bytes() == GP_OFFENSE.read_bytes()


def test_cli_league_location_missing_game_plan_counts_as_failed(
    runner, league: Path, tmp_path: Path
) -> None:
    folder = team_league(league, tmp_path, team="Denver")
    write_team_plans(folder)
    (folder / "OFF2.pln").unlink()
    result = runner.invoke(replace_play, [NORMAL_TARGET, RM_REPL])
    assert result.exit_code == 2
    assert result.stderr.endswith(f"FAIL {folder / 'OFF2.pln'}: {FILE_NOT_FOUND}\n")
    assert result.stdout == (
        replaced_line(folder / "OFF1.pln") + "\n" + tally(RM_REPL, 1, 1) + "\n"
    )


def test_cli_ppp_path_with_no_game_plans(runner, league: Path, tmp_path: Path) -> None:
    """The one scope line, a WARN: nothing replaced, so exit 1."""
    mine = tmp_path / "mine"
    mine.mkdir()
    team_league(league, tmp_path, team="Denver", ppp_path=mine)
    result = runner.invoke(replace_play, [NORMAL_TARGET, RM_REPL])
    assert result.exit_code == 1
    assert result.stderr.endswith(
        f"WARN {mine}: No Denver game plans. The league file names "
        f"{', '.join(TEAM_PLANS)}.\n"
    )
    assert result.stdout == "\n" + tally(RM_REPL, 0, 0) + "\n"


def test_cli_team_typo_shows_before_the_pool(
    runner, league: Path, tmp_path: Path
) -> None:
    """The team is resolved before the pool is read: no pool WARN lines."""
    team_league(league, tmp_path, team="Denver")
    result = runner.invoke(replace_play, [NORMAL_TARGET, RM_REPL, "--team", "Denvr"])
    assert result.exit_code == 2
    assert "WARN " not in result.stderr
    assert result.stderr.endswith(
        "Error: Invalid value for '--team': no team named 'Denvr'.\n"
    )


def test_cli_team_with_a_path_is_a_usage_error(runner, tmp_path: Path) -> None:
    p = _copy_offense(tmp_path)
    result = runner.invoke(
        replace_play,
        [NORMAL_TARGET, NORMAL_REPL, "--path", str(p), "--team", "Denver"],
    )
    assert result.exit_code == 2
    assert result.stderr.endswith(
        "Error: --team requires --path to be a game plan key (off1, def1, off2 or "
        "def2) or left out.\n"
    )
