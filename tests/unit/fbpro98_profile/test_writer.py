"""Writer tests pinned against real game-produced fixtures.

A byte-identical round trip through every fixture is the writer's main check;
the rest writes what no fixture holds: a profile built from scratch, and an
edit to each field of a profile. Written files are checked byte by byte, at the
docs/formats/prf.md offsets below, against the fixtures' bytes and hand-written
values; nothing is read back with the library.
"""

from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from athc.fbpro98_profile import (
    CategoryWeights,
    PatSituation,
    Profile,
    ProfileType,
    Situation,
    SubstitutionPair,
    SubstitutionSettings,
    build_profile,
    read_profile,
    write_profile,
)

DATA = Path(__file__).resolve().parent / "data"
OFF1 = DATA / "TST-OFF1.prf"
ALL_FIXTURES = [
    OFF1,
    DATA / "TST-OFF2.prf",
    DATA / "TST-DEF1.prf",
    DATA / "TST-DEF2.prf",
    DATA / "TST-OFF1-AUD.prf",
    DATA / "TST-DEF1-AUD.prf",
]

# File offsets from prf.md sections 2 and 3: F95's header, the quarterbacks'
# substitution pair, the first 6-byte situation record, field goal range, the
# last PAT record and use audibles; then I95's header, field goal range and use
# audibles.
F95_HEADER = b"F95:\x9d\x3c\x00\x00"  # data size 0x3C9D
F95_QUARTERBACKS = 0x000C
F95_FIRST_SITUATION = 0x0028
F95_FIELD_GOAL_RANGE = 0x3B38
F95_LAST_PAT_SITUATION = 0x3C9B
F95_USE_AUDIBLES = 0x3CA1
I95_HEADER = b"I95:\x0a\x00\x00\x00"  # data size 0x0A
I95_FIELD_GOAL_RANGE = 0x3CB0
I95_USE_AUDIBLES = 0x3CB3
AUDIBLES_OFF = b"\x00\x00\x00\x00"


def _stem(path: Path) -> str:
    return path.stem


def _weights(
    play_category1: int,
    weight1: int,
    play_category2: int,
    weight2: int,
    play_category3: int,
    weight3: int,
) -> CategoryWeights:
    return CategoryWeights(
        play_category1=play_category1,
        weight1=weight1,
        play_category2=play_category2,
        weight2=weight2,
        play_category3=play_category3,
        weight3=weight3,
    )


def _with_changes(original: bytes, changes: dict[int, bytes]) -> bytes:
    """`original` with just these bytes changed."""
    expected = bytearray(original)
    for offset, value in changes.items():
        expected[offset : offset + len(value)] = value
    return bytes(expected)


def _profile_from_scratch(profile_type: ProfileType) -> Profile:
    return Profile(
        profile_type=profile_type,
        substitutions=SubstitutionSettings.default(),
        situations=[
            Situation(stop_clock=False, category_weights=_weights(0, 0, 0, 0, 0, 0))
            for _ in range(Profile.NUMBER_SITUATIONS)
        ],
        pat_situations=[
            PatSituation(category_weights=_weights(0, 0, 0, 0, 0, 0))
            for _ in range(Profile.NUMBER_PAT_SITUATIONS)
        ],
        field_goal_range=30,
        use_audibles=False,
    )


def _from_scratch_bytes(profile_type: int, trailer: bytes) -> bytes:
    """_profile_from_scratch's file, laid out by hand from prf.md: every pair at
    80/90, every record zero, field goal range 30, audibles off."""
    return (
        F95_HEADER
        + b"\x50\x00\x5a\x00" * 8
        + bytes(2520 * 6)
        + bytes([30])
        + bytes(60 * 6)
        + AUDIBLES_OFF
        + I95_HEADER
        + bytes([profile_type])
        + b"\x00\x00"  # specific-play count
        + bytes([30])
        + b"\x00\x00"  # plan flag: no game plan
        + AUDIBLES_OFF
        + trailer
    )


# ---------- byte-identical round trip ----------


@pytest.mark.parametrize("fixture_path", ALL_FIXTURES, ids=_stem)
def test_round_trip_byte_identity(tmp_path: Path, fixture_path: Path) -> None:
    prf_path = tmp_path / fixture_path.name
    shutil.copy2(fixture_path, prf_path)
    write_profile(read_profile(prf_path), prf_path)
    assert prf_path.read_bytes() == fixture_path.read_bytes()


def test_build_profile_reproduces_the_file() -> None:
    assert build_profile(read_profile(OFF1)) == OFF1.read_bytes()


def test_write_leaves_no_temp_file(tmp_path: Path) -> None:
    folder = tmp_path / "out"
    folder.mkdir()
    prf_path = folder / OFF1.name
    shutil.copy2(OFF1, prf_path)
    write_profile(read_profile(prf_path), prf_path)
    assert [p.name for p in folder.iterdir()] == [OFF1.name]


# ---------- validation before packing ----------


def test_build_refuses_an_invalid_profile() -> None:
    profile = read_profile(OFF1)
    profile.field_goal_range = 51
    with pytest.raises(ValueError, match=r"field_goal_range must be in \[5, 50\]"):
        build_profile(profile)


def test_write_refuses_an_invalid_profile_and_writes_nothing(tmp_path: Path) -> None:
    profile = read_profile(OFF1)
    profile.situations[0].category_weights.weight1 = 11
    target = tmp_path / "bad.prf"
    with pytest.raises(ValueError):
        write_profile(profile, target)
    assert not target.exists()


# ---------- a profile the fixtures do not hold ----------


# The I95 profile type byte: 1 offense, 0 defense.
@pytest.mark.parametrize(
    ("profile_type", "type_byte", "trailer"),
    [(ProfileType.OFFENSE, 1, b"\x00"), (ProfileType.DEFENSE, 0, b"\x00\x00")],
    ids=["offense", "defense"],
)
def test_write_new_profile_from_scratch(
    tmp_path: Path, profile_type: ProfileType, type_byte: int, trailer: bytes
) -> None:
    profile = _profile_from_scratch(profile_type)
    out_path = tmp_path / "new.prf"
    write_profile(profile, out_path)
    assert out_path.read_bytes() == _from_scratch_bytes(type_byte, trailer)


def _edit_field_goal_range(profile: Profile) -> None:
    profile.field_goal_range = 45


def _edit_use_audibles(profile: Profile) -> None:
    profile.use_audibles = True


def _edit_substitutions(profile: Profile) -> None:
    profile.substitutions.quarterbacks = SubstitutionPair(out_percent=60, in_percent=70)


def _edit_situation(profile: Profile) -> None:
    profile.situations[0] = Situation(
        stop_clock=True, category_weights=_weights(0x16, 10, 0x1A, 3, 0x00, 0)
    )


def _edit_pat_situation(profile: Profile) -> None:
    profile.pat_situations[-1] = PatSituation(
        category_weights=_weights(0x11, 4, 0x12, 2, 0x10, 1)
    )


# Each edit's bytes in TST-OFF1: both copies of the range and of audibles; the
# pair as two u16s; Stop Clock as bit 7 of weight 1 (10 | 0x80 = 0x8A).
@pytest.mark.parametrize(
    ("edit", "changes"),
    [
        pytest.param(
            _edit_field_goal_range,
            {F95_FIELD_GOAL_RANGE: bytes([45]), I95_FIELD_GOAL_RANGE: bytes([45])},
            id="field_goal_range",
        ),
        pytest.param(
            _edit_use_audibles,
            {F95_USE_AUDIBLES: b"\x01", I95_USE_AUDIBLES: b"\x01"},
            id="use_audibles",
        ),
        pytest.param(
            _edit_substitutions,
            {F95_QUARTERBACKS: bytes([60, 0, 70, 0])},
            id="substitutions",
        ),
        pytest.param(
            _edit_situation,
            {F95_FIRST_SITUATION: bytes([0x16, 0x8A, 0x1A, 3, 0x00, 0])},
            id="situations",
        ),
        pytest.param(
            _edit_pat_situation,
            {F95_LAST_PAT_SITUATION: bytes([0x11, 4, 0x12, 2, 0x10, 1])},
            id="pat_situations",
        ),
    ],
)
def test_write_edited_profile(
    tmp_path: Path, edit: Callable[[Profile], None], changes: dict[int, bytes]
) -> None:
    edited = read_profile(OFF1)
    edit(edited)
    assert edited != read_profile(OFF1)
    out_path = tmp_path / "edited.prf"
    write_profile(edited, out_path)
    assert out_path.read_bytes() == _with_changes(OFF1.read_bytes(), changes)
