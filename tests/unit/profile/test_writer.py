"""Unit tests for ProfileWriter — selective field copy between profiles.

Every case copies between the user's test profiles; a source is a test profile
with hand-written values patched in at the docs/formats/prf.md offsets. It
checks those literals, and the whole result against the files' own bytes,
decoded here per prf.md; which situations a copy takes comes from the prf.md
layout, worked out here too.
"""

from __future__ import annotations

import shutil
import struct
from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import Path

import pytest

from athc.fbpro98_profile import (
    CategoryWeights,
    Profile,
    SubstitutionPair,
    SubstitutionSettings,
)
from athc.profile.writer import ProfileTypeMismatchError, ProfileWriter
from tests.unit.profile.conftest import DATA, weights

# Targets.
OFF1 = DATA / "TST-OFF1.prf"
OFF1_AUD = DATA / "TST-OFF1-AUD.prf"  # TST-OFF1 with audibles on
DEF1 = DATA / "TST-DEF1.prf"
# Bases of the sources: the second-half test profiles, audibles off.
TST_OFF2 = DATA.parents[1] / "fbpro98_profile" / "data" / "TST-OFF2.prf"
TST_DEF2 = DATA.parents[1] / "fbpro98_profile" / "data" / "TST-DEF2.prf"


def _layout() -> list[tuple[int, int]]:
    """(down, field position) of every situation in file order, per prf.md
    section 2.3.4: 5 minutes buckets, then downs 1-4, then yards to go (0-1 and
    2-5 with all 5 field positions, 6-10 and >10 without <DEF 5), then field
    position (0 = <DEF 5 ... 4 = <OFF 5), then 7 point spreads."""
    cells: list[tuple[int, int]] = []
    for _minutes in range(5):
        for down in (1, 2, 3, 4):
            for fields in (range(5), range(5), range(1, 5), range(1, 5)):
                for field in fields:
                    cells += [(down, field)] * 7
    return cells


FOURTH_DOWN_SLOTS = frozenset(
    n for n, (down, _) in enumerate(_layout(), start=1) if down == 4
)
# The goal-line buckets: <DEF 5 and <OFF 5.
GOAL_LINE_SLOTS = frozenset(
    n for n, (_, field) in enumerate(_layout(), start=1) if field in (0, 4)
)


def _subs(*percents: int) -> SubstitutionSettings:
    """Out %, in % per group in file order: OL, QB, RB, WR, DL, LB, DB, K."""
    pairs = zip(percents[::2], percents[1::2], strict=True)
    return SubstitutionSettings(*(SubstitutionPair(o, i) for o, i in pairs))


# Each target's values, read from its bytes (prf.md section 2): substitutions,
# field goal range, (weights, stop clock) at named situations, and weights at
# named PAT situations. Stop clock is bit 7 of weight 1.
FOURTH_DOWN = 908  # >2-5 4th 0-1 OFF35-5 Bhd1-3
MIDFIELD = 1023  # >1-2 1st 0-1 DEF35-OFF35 Ahd8+
INSIDE_OFF_5 = 1041  # >1-2 1st 0-1 <OFF5 Bhd1-3
INSIDE_DEF_5 = 1513  # >:15-1 1st 0-1 <DEF5 Ahd8+
PAT_AHEAD_12 = 1  # >5 Ahd12+
PAT_AHEAD_1 = 7  # >5 Ahd1
PAT_BEHIND_13 = 60  # 0-1 Bhd13+

OFF1_SUBS = _subs(95, 98, 75, 80, 95, 98, 95, 98, 80, 90, 80, 90, 80, 90, 80, 90)
OFF1_FIELD_GOAL_RANGE = 36
OFF1_AT = {
    FOURTH_DOWN: (weights(0x13, 10, 0x13, 10, 0x13, 1), False),
    MIDFIELD: (weights(0x0B, 5, 0x09, 6, 0x0C, 5), True),
    INSIDE_OFF_5: (weights(0x02, 6, 0x03, 1, 0x0D, 1), False),
    INSIDE_DEF_5: (weights(0x02, 6, 0x0F, 3, 0x0D, 6), True),
}
OFF1_PAT = {
    PAT_AHEAD_12: weights(0x10, 1, 0x00, 0, 0x00, 0),
    PAT_AHEAD_1: weights(0x03, 1, 0x0D, 1, 0x0E, 1),
}

DEF_SECOND_DOWN = 1146  # >1-2 2nd 0-1 DEF5-35 Bhd1-3
DEF_FOURTH_DOWN = 1398  # >1-2 4th 0-1 DEF5-35 Bhd1-3
DEF1_AT = {
    DEF_SECOND_DOWN: (weights(0x0A, 6, 0x07, 3, 0x07, 1), False),
    DEF_FOURTH_DOWN: (weights(0x0A, 10, 0x07, 10, 0x0D, 0), False),
}
DEF1_PAT = {
    PAT_AHEAD_12: weights(0x10, 1, 0x00, 0, 0x00, 0),
    PAT_BEHIND_13: weights(0x10, 1, 0x00, 0, 0x00, 0),
}

# The values patched into the sources, each differing from its target's: every
# substitution pair, the field goal range, every PAT record (one record, with
# another at PAT 7 on offense) and the named situations.
OFF_SOURCE_PERCENTS = (94, 98, 74, 79, 93, 97, 92, 96, 81, 91, 82, 92, 83, 93, 84, 94)
OFF_SOURCE_SUBS = _subs(*OFF_SOURCE_PERCENTS)
OFF_SOURCE_FIELD_GOAL_RANGE = 31
OFF_SOURCE_AT = {
    FOURTH_DOWN: (weights(0x02, 7, 0x02, 1, 0x05, 2), True),
    MIDFIELD: (weights(0x02, 10, 0x03, 1, 0x04, 1), False),
    INSIDE_OFF_5: (weights(0x0D, 6, 0x0E, 6, 0x0F, 8), True),
    INSIDE_DEF_5: (weights(0x16, 1, 0x03, 1, 0x02, 10), False),
}
OFF_SOURCE_PAT = {
    PAT_AHEAD_12: weights(0x05, 0, 0x10, 10, 0x02, 0),
    PAT_AHEAD_1: weights(0x05, 7, 0x10, 0, 0x02, 2),
}

DEF_SOURCE_PERCENTS = (79, 89, 78, 88, 77, 87, 76, 86, 95, 97, 94, 97, 93, 97, 75, 85)
DEF_SOURCE_FIELD_GOAL_RANGE = 35
DEF_SOURCE_AT = {
    DEF_SECOND_DOWN: (weights(0x03, 4, 0x04, 8, 0x02, 8), True),
    DEF_FOURTH_DOWN: (weights(0x01, 3, 0x02, 3, 0x04, 4), True),
}
DEF_SOURCE_PAT = {
    PAT_AHEAD_12: weights(0x01, 2, 0x04, 2, 0x02, 4),
    PAT_BEHIND_13: weights(0x01, 2, 0x04, 2, 0x02, 4),
}


def _copy_prf(src: Path, tmp_path: Path, *, name: str) -> Path:
    dest = tmp_path / name
    shutil.copy2(src, dest)
    return dest


def _named(
    profile: Profile, numbers: Iterable[int]
) -> dict[int, tuple[CategoryWeights, bool]]:
    """(weights, stop clock) at each situation in `numbers`."""
    return {
        n: (
            profile.situations[n - 1].category_weights,
            profile.situations[n - 1].stop_clock,
        )
        for n in numbers
    }


def _pat(profile: Profile, numbers: Iterable[int]) -> dict[int, CategoryWeights]:
    """Weights at each PAT situation in `numbers`."""
    return {n: profile.pat_situations[n - 1].category_weights for n in numbers}


# ── a profile as its bytes hold it ────────────────────────────────────────────

# File offsets (prf.md sections 2 and 3: F95 data starts at 0x08, I95 data at
# 0x3CAD).
_SUBSTITUTIONS_AT = 0x08  # 16 u16: out %, in % per group
_SITUATIONS_AT = 0x28  # 2520 records x 6 bytes
_FIELD_GOAL_RANGE_AT = 0x3B38
_PAT_AT = 0x3B39  # 60 records x 6 bytes
_AUDIBLES_AT = 0x3CA1  # u32
_PROFILE_TYPE_AT = 0x3CAD
_I95_FIELD_GOAL_RANGE_AT = 0x3CB0  # mirrors F95's
_I95_AUDIBLES_AT = 0x3CB3  # u32, mirrors F95's

Record = tuple[int, ...]


@dataclass(frozen=True)
class Raw:
    """Every value a profile holds; weight 1 of a situation keeps its stop
    clock bit (0x80)."""

    profile_type: int
    substitutions: tuple[int, ...]
    situations: tuple[Record, ...]
    field_goal_range: int
    pat: tuple[Record, ...]
    audibles: int


def _records(data: bytes, at: int, count: int) -> tuple[Record, ...]:
    return tuple(struct.iter_unpack("<6B", data[at : at + 6 * count]))


def _raw_file(path: Path) -> Raw:
    data = path.read_bytes()
    (audibles,) = struct.unpack_from("<I", data, _AUDIBLES_AT)
    return Raw(
        profile_type=data[_PROFILE_TYPE_AT],
        substitutions=struct.unpack_from("<16H", data, _SUBSTITUTIONS_AT),
        situations=_records(data, _SITUATIONS_AT, 2520),
        field_goal_range=data[_FIELD_GOAL_RANGE_AT],
        pat=_records(data, _PAT_AT, 60),
        audibles=audibles,
    )


def _record(w: CategoryWeights, stop_clock: bool = False) -> Record:
    weight1 = (w.weight1 | 0x80) if stop_clock else w.weight1
    return (
        w.play_category1,
        weight1,
        w.play_category2,
        w.weight2,
        w.play_category3,
        w.weight3,
    )


def _raw_profile(profile: Profile) -> Raw:
    """`profile` in the file's terms, to compare with `_raw_file`."""
    subs = profile.substitutions
    pairs = (
        subs.offensive_linemen,
        subs.quarterbacks,
        subs.running_backs,
        subs.receivers,
        subs.defensive_linemen,
        subs.linebackers,
        subs.defensive_backs,
        subs.kickers,
    )
    return Raw(
        profile_type=int(profile.profile_type),
        substitutions=tuple(v for p in pairs for v in (p.out_percent, p.in_percent)),
        situations=tuple(
            _record(s.category_weights, s.stop_clock) for s in profile.situations
        ),
        field_goal_range=profile.field_goal_range,
        pat=tuple(_record(p.category_weights) for p in profile.pat_situations),
        audibles=int(profile.use_audibles),
    )


def _stop_clock_from(target: Raw, source: Raw) -> Raw:
    """`target` with `source`'s stop clock bit on every situation."""
    return replace(
        target,
        situations=tuple(
            (t[0], (t[1] & 0x7F) | (s[1] & 0x80), *t[2:])
            for t, s in zip(target.situations, source.situations, strict=True)
        ),
    )


def _situations_from(target: Raw, source: Raw, numbers: Iterable[int]) -> Raw:
    """`target` with `source`'s whole situation at each of `numbers`."""
    taken = set(numbers)
    return replace(
        target,
        situations=tuple(
            s if n in taken else t
            for n, (t, s) in enumerate(
                zip(target.situations, source.situations, strict=True), start=1
            )
        ),
    )


# ── sources: test profiles with hand-written values patched in ────────────────


def _patched_source(
    base: Path, target: Path, tmp_path: Path, patches: dict[int, bytes]
) -> Path:
    """`base` with `patches` (file offset -> bytes) written over it, then the
    stop clock flipped in every situation still equal to `target`'s, so a copy
    of any situation, or one it should not take, shows."""
    data = bytearray(base.read_bytes())
    for at, value in patches.items():
        data[at : at + len(value)] = value
    ref = target.read_bytes()
    for n in range(2520):
        at = _SITUATIONS_AT + 6 * n
        if data[at : at + 6] == ref[at : at + 6]:
            data[at + 1] ^= 0x80
    source = tmp_path / "source.prf"
    source.write_bytes(bytes(data))
    return source


def _situation_patches(
    named: dict[int, tuple[CategoryWeights, bool]],
) -> dict[int, bytes]:
    return {
        _SITUATIONS_AT + 6 * (n - 1): bytes(_record(w, stop))
        for n, (w, stop) in named.items()
    }


def _offense_source(tmp_path: Path) -> Path:
    """TST-OFF2 against OFF1 (OFF1-AUD has the same situations); its audibles
    are off, unlike OFF1-AUD's."""
    patches = {
        _SUBSTITUTIONS_AT: struct.pack("<16H", *OFF_SOURCE_PERCENTS),
        _FIELD_GOAL_RANGE_AT: bytes([OFF_SOURCE_FIELD_GOAL_RANGE]),
        _I95_FIELD_GOAL_RANGE_AT: bytes([OFF_SOURCE_FIELD_GOAL_RANGE]),
        _PAT_AT: bytes(_record(OFF_SOURCE_PAT[PAT_AHEAD_12])) * 60,
        _PAT_AT + 6 * (PAT_AHEAD_1 - 1): bytes(_record(OFF_SOURCE_PAT[PAT_AHEAD_1])),
        **_situation_patches(OFF_SOURCE_AT),
    }
    return _patched_source(TST_OFF2, OFF1, tmp_path, patches)


def _defense_source(tmp_path: Path) -> Path:
    """TST-DEF2 against DEF1, with audibles on as well."""
    patches = {
        _SUBSTITUTIONS_AT: struct.pack("<16H", *DEF_SOURCE_PERCENTS),
        _FIELD_GOAL_RANGE_AT: bytes([DEF_SOURCE_FIELD_GOAL_RANGE]),
        _I95_FIELD_GOAL_RANGE_AT: bytes([DEF_SOURCE_FIELD_GOAL_RANGE]),
        _AUDIBLES_AT: struct.pack("<I", 1),
        _I95_AUDIBLES_AT: struct.pack("<I", 1),
        _PAT_AT: bytes(_record(DEF_SOURCE_PAT[PAT_AHEAD_12])) * 60,
        **_situation_patches(DEF_SOURCE_AT),
    }
    return _patched_source(TST_DEF2, DEF1, tmp_path, patches)


# ── stop_clock ────────────────────────────────────────────────────────────────


def test_copy_stop_clock_replaces_every_situation(tmp_path: Path) -> None:
    source = _offense_source(tmp_path)
    target = _copy_prf(OFF1_AUD, tmp_path, name="target.prf")
    result = ProfileWriter(source, target).apply(copy_stop_clock=True)
    assert _named(result, OFF1_AT) == {
        n: (OFF1_AT[n][0], OFF_SOURCE_AT[n][1]) for n in OFF1_AT
    }
    assert _raw_profile(result) == _stop_clock_from(
        _raw_file(OFF1_AUD), _raw_file(source)
    )


def test_copy_stop_clock_idempotent_when_source_equals_target(tmp_path: Path) -> None:
    target = _copy_prf(OFF1, tmp_path, name="target.prf")
    source = _copy_prf(OFF1, tmp_path, name="source.prf")
    result = ProfileWriter(source, target).apply(copy_stop_clock=True)
    assert _named(result, OFF1_AT) == OFF1_AT
    assert _raw_profile(result) == _raw_file(OFF1)


def test_copy_no_flags_returns_target_unchanged(tmp_path: Path) -> None:
    source = _offense_source(tmp_path)
    target = _copy_prf(OFF1_AUD, tmp_path, name="target.prf")
    result = ProfileWriter(source, target).apply()
    assert _named(result, OFF1_AT) == OFF1_AT
    assert _raw_profile(result) == _raw_file(OFF1_AUD)


def test_copy_stop_clock_works_on_defense(tmp_path: Path) -> None:
    source = _defense_source(tmp_path)
    target = _copy_prf(DEF1, tmp_path, name="target.prf")
    result = ProfileWriter(source, target).apply(copy_stop_clock=True)
    assert _named(result, DEF1_AT) == {
        n: (DEF1_AT[n][0], DEF_SOURCE_AT[n][1]) for n in DEF1_AT
    }
    assert _raw_profile(result) == _stop_clock_from(_raw_file(DEF1), _raw_file(source))


# ── sub_percent ───────────────────────────────────────────────────────────────


def test_copy_sub_percent_replaces_only_substitutions(tmp_path: Path) -> None:
    source = _offense_source(tmp_path)
    target = _copy_prf(OFF1_AUD, tmp_path, name="target.prf")
    result = ProfileWriter(source, target).apply(copy_sub_percent=True)
    assert result.substitutions == OFF_SOURCE_SUBS
    assert _named(result, OFF1_AT) == OFF1_AT
    assert result.field_goal_range == OFF1_FIELD_GOAL_RANGE
    assert _pat(result, OFF1_PAT) == OFF1_PAT
    assert _raw_profile(result) == replace(
        _raw_file(OFF1_AUD), substitutions=OFF_SOURCE_PERCENTS
    )


def test_apply_writes_neither_file(tmp_path: Path) -> None:
    source = _offense_source(tmp_path)
    target = _copy_prf(OFF1_AUD, tmp_path, name="target.prf")
    before = source.read_bytes()
    ProfileWriter(source, target).apply(copy_stop_clock=True, copy_sub_percent=True)
    assert (source.read_bytes(), target.read_bytes()) == (
        before,
        OFF1_AUD.read_bytes(),
    )


# ── field_goal_range ──────────────────────────────────────────────────────────


def test_copy_field_goal_range_replaces_only_the_range(tmp_path: Path) -> None:
    source = _offense_source(tmp_path)
    target = _copy_prf(OFF1_AUD, tmp_path, name="target.prf")
    result = ProfileWriter(source, target).apply(copy_field_goal_range=True)
    assert result.field_goal_range == OFF_SOURCE_FIELD_GOAL_RANGE
    assert _named(result, OFF1_AT) == OFF1_AT
    assert _raw_profile(result) == replace(
        _raw_file(OFF1_AUD), field_goal_range=OFF_SOURCE_FIELD_GOAL_RANGE
    )


# ── fourth_down ───────────────────────────────────────────────────────────────


def test_copy_fourth_down_copies_only_fourth_down_situations(tmp_path: Path) -> None:
    source = _offense_source(tmp_path)
    target = _copy_prf(OFF1_AUD, tmp_path, name="target.prf")
    result = ProfileWriter(source, target).apply(copy_fourth_down=True)
    assert _named(result, OFF1_AT) == {
        **OFF1_AT,
        FOURTH_DOWN: OFF_SOURCE_AT[FOURTH_DOWN],
    }
    assert _raw_profile(result) == _situations_from(
        _raw_file(OFF1_AUD), _raw_file(source), FOURTH_DOWN_SLOTS
    )


def test_copy_fourth_down_works_on_defense(tmp_path: Path) -> None:
    source = _defense_source(tmp_path)
    target = _copy_prf(DEF1, tmp_path, name="target.prf")
    result = ProfileWriter(source, target).apply(copy_fourth_down=True)
    assert _named(result, DEF1_AT) == {
        **DEF1_AT,
        DEF_FOURTH_DOWN: DEF_SOURCE_AT[DEF_FOURTH_DOWN],
    }
    assert _raw_profile(result) == _situations_from(
        _raw_file(DEF1), _raw_file(source), FOURTH_DOWN_SLOTS
    )


# ── goal_line ─────────────────────────────────────────────────────────────────


def test_copy_goal_line_copies_only_goal_line_situations(tmp_path: Path) -> None:
    source = _offense_source(tmp_path)
    target = _copy_prf(OFF1_AUD, tmp_path, name="target.prf")
    result = ProfileWriter(source, target).apply(copy_goal_line=True)
    assert _named(result, OFF1_AT) == {
        **OFF1_AT,
        INSIDE_OFF_5: OFF_SOURCE_AT[INSIDE_OFF_5],
        INSIDE_DEF_5: OFF_SOURCE_AT[INSIDE_DEF_5],
    }
    assert _raw_profile(result) == _situations_from(
        _raw_file(OFF1_AUD), _raw_file(source), GOAL_LINE_SLOTS
    )


# Per docs/formats/prf.md 2.3.4, over the 20 (minutes, down) blocks of 126: 4th
# down is 5 blocks (630); the goal line is 14 cells inside the DEF 5 plus 28
# inside the OFF 5 per block (840); the two share 42 cells in each of the 5
# 4th-down blocks (210), so both flags copy 630 + 840 - 210.
@pytest.mark.parametrize(
    ("flags", "copied"),
    [
        (("copy_fourth_down",), 630),
        (("copy_goal_line",), 840),
        (("copy_fourth_down", "copy_goal_line"), 1260),
    ],
    ids=["fourth_down", "goal_line", "both"],
)
def test_copy_fourth_down_and_goal_line_slot_counts(
    tmp_path: Path, flags: tuple[str, ...], copied: int
) -> None:
    slots = {
        "copy_fourth_down": FOURTH_DOWN_SLOTS,
        "copy_goal_line": GOAL_LINE_SLOTS,
    }
    taken = frozenset().union(*(slots[flag] for flag in flags))
    assert len(taken) == copied
    source = _offense_source(tmp_path)
    target = _copy_prf(OFF1_AUD, tmp_path, name="target.prf")
    result = ProfileWriter(source, target).apply(**dict.fromkeys(flags, True))
    changed = sum(
        r != t
        for r, t in zip(
            _raw_profile(result).situations, _raw_file(OFF1_AUD).situations, strict=True
        )
    )
    assert changed == copied
    assert _raw_profile(result) == _situations_from(
        _raw_file(OFF1_AUD), _raw_file(source), taken
    )


# ── combinations ──────────────────────────────────────────────────────────────


def test_combined_flags_apply_each_independently(tmp_path: Path) -> None:
    source = _offense_source(tmp_path)
    target = _copy_prf(OFF1_AUD, tmp_path, name="target.prf")
    result = ProfileWriter(source, target).apply(
        copy_sub_percent=True, copy_field_goal_range=True, copy_fourth_down=True
    )
    assert result.substitutions == OFF_SOURCE_SUBS
    assert result.field_goal_range == OFF_SOURCE_FIELD_GOAL_RANGE
    assert _named(result, OFF1_AT) == {
        **OFF1_AT,
        FOURTH_DOWN: OFF_SOURCE_AT[FOURTH_DOWN],
    }
    assert _raw_profile(result) == replace(
        _situations_from(_raw_file(OFF1_AUD), _raw_file(source), FOURTH_DOWN_SLOTS),
        substitutions=OFF_SOURCE_PERCENTS,
        field_goal_range=OFF_SOURCE_FIELD_GOAL_RANGE,
    )


def test_fourth_down_and_stop_clock_combine_cleanly(tmp_path: Path) -> None:
    source = _offense_source(tmp_path)
    target = _copy_prf(OFF1_AUD, tmp_path, name="target.prf")
    result = ProfileWriter(source, target).apply(
        copy_stop_clock=True, copy_fourth_down=True
    )
    assert _named(result, OFF1_AT) == {
        **{n: (OFF1_AT[n][0], OFF_SOURCE_AT[n][1]) for n in OFF1_AT},
        FOURTH_DOWN: OFF_SOURCE_AT[FOURTH_DOWN],
    }
    raw_target, raw_source = _raw_file(OFF1_AUD), _raw_file(source)
    assert _raw_profile(result) == _situations_from(
        _stop_clock_from(raw_target, raw_source), raw_source, FOURTH_DOWN_SLOTS
    )


# ── pat_logic ─────────────────────────────────────────────────────────────────


def test_copy_pat_logic_replaces_only_the_pat_table(tmp_path: Path) -> None:
    source = _offense_source(tmp_path)
    target = _copy_prf(OFF1_AUD, tmp_path, name="target.prf")
    result = ProfileWriter(source, target).apply(copy_pat_logic=True)
    assert _pat(result, OFF1_PAT) == OFF_SOURCE_PAT
    assert _named(result, OFF1_AT) == OFF1_AT
    assert result.substitutions == OFF1_SUBS
    assert result.field_goal_range == OFF1_FIELD_GOAL_RANGE
    assert _raw_profile(result) == replace(
        _raw_file(OFF1_AUD), pat=_raw_file(source).pat
    )


def test_copy_pat_logic_works_on_defense(tmp_path: Path) -> None:
    source = _defense_source(tmp_path)
    target = _copy_prf(DEF1, tmp_path, name="target.prf")
    result = ProfileWriter(source, target).apply(copy_pat_logic=True)
    assert _pat(result, DEF1_PAT) == DEF_SOURCE_PAT
    assert _raw_profile(result) == replace(_raw_file(DEF1), pat=_raw_file(source).pat)


def test_copy_without_pat_logic_leaves_pat_situations_alone(tmp_path: Path) -> None:
    source = _offense_source(tmp_path)
    target = _copy_prf(OFF1_AUD, tmp_path, name="target.prf")
    result = ProfileWriter(source, target).apply(copy_stop_clock=True)
    assert _pat(result, OFF1_PAT) == OFF1_PAT
    assert _raw_profile(result) == _stop_clock_from(
        _raw_file(OFF1_AUD), _raw_file(source)
    )


# ── mismatched types ──────────────────────────────────────────────────────────


def test_mismatch_raises_before_any_copy(tmp_path: Path) -> None:
    """The side check comes first, so it raises even with no copy asked for."""
    source = _copy_prf(OFF1, tmp_path, name="source.prf")
    target = _copy_prf(DEF1, tmp_path, name="target.prf")
    with pytest.raises(ProfileTypeMismatchError) as exc_info:
        ProfileWriter(source, target).apply()
    assert exc_info.value.source_type.name == "OFFENSE"
    assert exc_info.value.target_type.name == "DEFENSE"
    assert str(exc_info.value) == (
        f"{target}: Cannot copy from {source} (offense) to a defense profile."
    )


def test_mismatch_onto_offense_says_an(tmp_path: Path) -> None:
    source = _copy_prf(DEF1, tmp_path, name="source.prf")
    target = _copy_prf(OFF1, tmp_path, name="target.prf")
    with pytest.raises(ProfileTypeMismatchError) as exc_info:
        ProfileWriter(source, target).apply(copy_stop_clock=True)
    assert str(exc_info.value) == (
        f"{target}: Cannot copy from {source} (defense) to an offense profile."
    )
