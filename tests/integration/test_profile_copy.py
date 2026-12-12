"""Integration tests for `athc profile copy`."""

from __future__ import annotations

import shutil
import struct
from collections.abc import Callable
from pathlib import Path

import pytest

from athc.cli import cli
from athc.cli.profile.copy import copy
from tests.conftest import FILE_NOT_FOUND, PATH_NOT_FOUND
from tests.integration.conftest import (
    DATA,
    DEF1,
    DENVER,
    DENVER_2049,
    HINT,
    OFF1,
    build_teams,
    location,
    profile_file,
)

Lg2League = Callable[..., Path]

# Profiles saved by the game, each differing from OFF1 / DEF1 in the setting a
# test copies (checked by eye at the offsets below).
OFF2 = DATA / "TST-OFF2.prf"  # stop clocks and goal-line situations
# Stop clocks: DEF1 has none set.
DEF2 = DATA.parents[1] / "unit" / "fbpro98_profile" / "data" / "TST-DEF2.prf"
DEN_OFF1 = DENVER_2049 / "DEN-OFF1.prf"  # PAT table; field-goal range 35

# File offsets from docs/formats/prf.md: F95 data starts at 0x08.
SUBSTITUTIONS = slice(0x08, 0x28)  # 16 u16 percentages
SITUATIONS = 0x28  # 2520 six-byte records; bit 7 of byte 1 is the stop clock
SITUATION_COUNT = 2520
FIELD_GOAL_RANGE = (0x3B38, 0x3CB0)  # F95's byte and its I95 mirror
PAT_TABLE = slice(0x3B39, 0x3B39 + 60 * 6)

# The test profiles all share one set of substitutions, so a substitutions
# source is OFF2 with these patched in; out / in per group: OL, QB, RB, WR, DL,
# LB, DB, K, every pair differing from the test profiles'.
NEW_SUBSTITUTIONS = struct.pack(
    "<16H", 94, 98, 74, 79, 93, 97, 92, 96, 81, 91, 82, 92, 83, 93, 84, 94
)

HELP = """\
Usage: athc profile copy [OPTIONS] SOURCE TARGET...

  Copy settings from one profile to others.

  Targets of the other side are skipped; run 'athc profile check' afterward.

Positional arguments:
  SOURCE  Profile to copy from: a .prf file or a profile keyword.
  TARGET  Profiles to copy into: .prf files, folders, wildcards or profile
          keywords.

Options:
  -r, --recursive     Include subfolders.
  --stop-clock        Copy the stop-clock setting of every situation.
  --substitutions     Copy the substitution percentages.
  --field-goal-range  Copy the field-goal range.
  --fourth-down       Copy every 4th-down situation.
  --goal-line         Copy every goal-line situation (inside the 5).
  --pat-logic         Copy the PAT table (60 situations).
  --team NAME         Team the profile keywords refer to (default: 'team' in
                      league.toml).
  --league NAME       League to use (default: the one set with 'athc config
                      set league').
  -h, --help          Show this message and exit.

  Profile keywords, for your team's profiles:
    off1  1st-half offense    def1  1st-half defense
    off2  2nd-half offense    def2  2nd-half defense

  Examples:

    athc profile copy off1 off2 --stop-clock --substitutions
    athc profile copy new.prf off1 off2 --substitutions
"""


@pytest.fixture
def denver(lg2_league: Lg2League, work: Path) -> Path:
    """Your team's league location, Denver's four profiles in it."""
    return location(build_teams(lg2_league, team="Denver"), DENVER)


def _key_file(folder: Path, key: str) -> Path:
    return profile_file(folder, DENVER, key)


def _copy_prf(src: Path, dest_dir: Path, *, name: str) -> Path:
    dest = dest_dir / name
    shutil.copy2(src, dest)
    return dest


def _source(folder: Path) -> Path:
    """A source whose stop clocks differ from OFF1's: a copy of OFF2."""
    return _copy_prf(OFF2, folder, name="source.prf")


def _with_stop_clocks(target: bytes, source: bytes) -> bytes:
    """`target` with each situation's stop-clock bit taken from `source`."""
    out = bytearray(target)
    for n in range(SITUATION_COUNT):
        at = SITUATIONS + 6 * n + 1
        out[at] = (target[at] & 0x7F) | (source[at] & 0x80)
    return bytes(out)


def _with_new_substitutions(target: bytes) -> bytes:
    """`target` with NEW_SUBSTITUTIONS written over its own."""
    out = bytearray(target)
    out[SUBSTITUTIONS] = NEW_SUBSTITUTIONS
    return bytes(out)


def _substitutions_source(folder: Path) -> Path:
    """OFF2 with NEW_SUBSTITUTIONS patched in."""
    source = folder / "source.prf"
    source.write_bytes(_with_new_substitutions(OFF2.read_bytes()))
    return source


def _with_spans(target: bytes, source: bytes, spans: list[slice]) -> bytes:
    """`target` with the bytes of `spans` taken from `source`."""
    out = bytearray(target)
    for span in spans:
        out[span] = source[span]
    return bytes(out)


def _records(keep: Callable[[int, int], bool]) -> list[slice]:
    """The situations whose down (1-4) and field position `keep` takes, in
    prf.md's order: minutes, down, yards to go, field position (<DEF 5 first,
    <OFF 5 last), point spread; the two longest yards-to-go groups have no
    <DEF 5 row."""
    records: list[slice] = []
    n = 0
    for _minutes in range(5):
        for down in range(1, 5):
            for yards in range(4):
                positions = range(5) if yards < 2 else range(1, 5)
                for position in positions:
                    for _spread in range(7):
                        if keep(down, position):
                            records.append(
                                slice(SITUATIONS + 6 * n, SITUATIONS + 6 * n + 6)
                            )
                        n += 1
    return records


def _goal_line_records() -> list[slice]:
    """The situations inside either 5."""
    return _records(lambda _down, position: position in (0, 4))


def _fourth_down_records() -> list[slice]:
    return _records(lambda down, _position: down == 4)


# ── usage / argument validation ───────────────────────────────────────────────


def test_cli_no_copy_flag_is_a_sentence(runner) -> None:
    result = runner.invoke(copy, [str(OFF1), "t.prf"])
    assert result.exit_code == 2
    assert result.stderr.endswith(
        "Error: At least one copy option is required (--stop-clock, "
        "--substitutions, --field-goal-range, --fourth-down, --goal-line, "
        "--pat-logic).\n"
    )


@pytest.mark.parametrize(
    ("targets", "error"),
    [(0, "Missing argument 'TARGET...'."), (1, None)],
    ids=["none", "one"],
)
def test_cli_takes_one_or_more_targets(
    runner, tmp_path: Path, targets: int, error: str | None
) -> None:
    target = _copy_prf(OFF1, tmp_path, name="target.prf")
    result = runner.invoke(copy, [str(OFF1), *[str(target)][:targets], "--stop-clock"])
    if error is None:
        assert result.exit_code == 0
        assert "1 file(s) processed, 1 updated" in result.stdout
    else:
        assert result.exit_code == 2
        assert result.stderr.endswith(f"Error: {error}\n")


def test_cli_missing_source_argument(runner) -> None:
    result = runner.invoke(copy, ["--stop-clock"])
    assert result.exit_code == 2
    assert result.stderr.endswith("Error: Missing argument 'SOURCE'.\n")


def test_cli_sub_percent_option_removed(runner, tmp_path: Path) -> None:
    target = _copy_prf(OFF1, tmp_path, name="target.prf")
    result = runner.invoke(copy, [str(OFF1), str(target), "--sub-percent"])
    assert result.exit_code == 2
    assert "Error: No such option '--sub-percent'" in result.stderr


def test_help_screen(runner) -> None:
    result = runner.invoke(
        cli, ["profile", "copy", "--help"], prog_name="athc", terminal_width=78
    )
    assert result.exit_code == 0
    assert result.stdout == HELP


# ── single-file flows ─────────────────────────────────────────────────────────


def test_cli_copies_stop_clock_offense(runner, tmp_path: Path) -> None:
    target = _copy_prf(OFF1, tmp_path, name="target.prf")
    expected = _with_stop_clocks(OFF1.read_bytes(), OFF2.read_bytes())
    assert expected != OFF1.read_bytes()
    result = runner.invoke(copy, [str(OFF2), str(target), "--stop-clock"])
    assert result.exit_code == 0
    assert target.read_bytes() == expected


def test_cli_copies_stop_clock_defense(runner, tmp_path: Path) -> None:
    target = _copy_prf(DEF1, tmp_path, name="target.prf")
    expected = _with_stop_clocks(DEF1.read_bytes(), DEF2.read_bytes())
    assert expected != DEF1.read_bytes()
    assert runner.invoke(copy, [str(DEF2), str(target), "--stop-clock"]).exit_code == 0
    assert target.read_bytes() == expected


def test_cli_copies_sub_percent(runner, tmp_path: Path) -> None:
    source = _substitutions_source(tmp_path)
    target = _copy_prf(OFF1, tmp_path, name="target.prf")
    expected = _with_new_substitutions(OFF1.read_bytes())
    assert expected != OFF1.read_bytes()
    result = runner.invoke(copy, [str(source), str(target), "--substitutions"])
    assert result.exit_code == 0
    assert f"OK   {target}: updated (substitutions)" in result.stdout
    assert target.read_bytes() == expected


def test_cli_copies_field_goal_range(runner, tmp_path: Path) -> None:
    target = _copy_prf(OFF1, tmp_path, name="target.prf")
    assert (
        runner.invoke(
            copy, [str(DEN_OFF1), str(target), "--field-goal-range"]
        ).exit_code
        == 0
    )
    expected = bytearray(OFF1.read_bytes())
    for at in FIELD_GOAL_RANGE:
        assert expected[at] == 36  # OFF1's range
        expected[at] = 35  # DEN-OFF1's
    assert target.read_bytes() == expected


def test_cli_updated_line_names_every_copy_in_order(runner, tmp_path: Path) -> None:
    """The copies are listed in the help's order, whatever order they are given."""
    source = _source(tmp_path)
    target = _copy_prf(OFF1, tmp_path, name="target.prf")
    flags = [
        "--pat-logic",
        "--goal-line",
        "--fourth-down",
        "--field-goal-range",
        "--substitutions",
        "--stop-clock",
    ]
    result = runner.invoke(copy, [str(source), str(target), *flags])
    assert result.exit_code == 0
    assert result.stdout == (
        f"OK   {target}: updated (stop-clock, substitutions, field-goal-range, "
        "fourth-down, goal-line, pat-logic)\n"
        "\n1 file(s) processed, 1 updated, 0 skipped, 0 failed\n"
    )


def test_cli_copies_goal_line_and_stop_clock_combined(runner, tmp_path: Path) -> None:
    """Every stop clock, and the whole of each goal-line situation; the OK line
    names them in the help's order, whatever order they were given in."""
    target = _copy_prf(OFF1, tmp_path, name="target.prf")
    run = runner.invoke(copy, [str(OFF2), str(target), "--goal-line", "--stop-clock"])
    assert run.exit_code == 0
    assert run.stdout.startswith(f"OK   {target}: updated (stop-clock, goal-line)\n")
    source = OFF2.read_bytes()
    stop_clocks = _with_stop_clocks(OFF1.read_bytes(), source)
    expected = _with_spans(stop_clocks, source, _goal_line_records())
    assert expected != stop_clocks
    assert target.read_bytes() == expected


def test_cli_copies_fourth_down(runner, tmp_path: Path) -> None:
    """OFF2 differs from OFF1 in situations on and off 4th down, so only the
    4th-down ones may arrive, whole."""
    target = _copy_prf(OFF1, tmp_path, name="target.prf")
    result = runner.invoke(copy, [str(OFF2), str(target), "--fourth-down"])
    assert result.exit_code == 0
    assert f"OK   {target}: updated (fourth-down)" in result.stdout
    off1, off2 = OFF1.read_bytes(), OFF2.read_bytes()
    every_situation = slice(SITUATIONS, SITUATIONS + 6 * SITUATION_COUNT)
    expected = _with_spans(off1, off2, _fourth_down_records())
    assert expected not in (off1, _with_spans(off1, off2, [every_situation]))
    assert target.read_bytes() == expected


# ── console output ────────────────────────────────────────────────────────────


def test_cli_copies_pat_logic(runner, tmp_path: Path) -> None:
    target = _copy_prf(OFF1, tmp_path, name="target.prf")
    result = runner.invoke(copy, [str(DEN_OFF1), str(target), "--pat-logic"])
    assert result.exit_code == 0
    assert f"{target}: updated (pat-logic)" in result.stdout
    expected = _with_spans(OFF1.read_bytes(), DEN_OFF1.read_bytes(), [PAT_TABLE])
    assert expected != OFF1.read_bytes()
    assert target.read_bytes() == expected


def test_cli_prints_updated_line_and_summary(runner, tmp_path: Path) -> None:
    source = _source(tmp_path)
    target = _copy_prf(OFF1, tmp_path, name="target.prf")
    result = runner.invoke(copy, [str(source), str(target), "--stop-clock"])
    assert result.exit_code == 0
    assert f"OK   {target}: updated (stop-clock)" in result.stdout
    assert "1 file(s) processed, 1 updated, 0 skipped, 0 failed" in result.stdout


def test_cli_wildcard_target(
    runner, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """athc expands the wildcard itself: the two matching profiles only."""
    source = _source(tmp_path)
    targets = tmp_path / "targets"
    targets.mkdir()
    for name in ("Off1.prf", "Off2.prf", "other.prf"):
        shutil.copy2(OFF1, targets / name)
    monkeypatch.chdir(targets)
    result = runner.invoke(copy, [str(source), "Off*.prf", "--stop-clock"])
    assert result.exit_code == 0
    assert "2 file(s) processed, 2 updated, 0 skipped, 0 failed" in result.stdout
    expected = _with_stop_clocks(OFF1.read_bytes(), OFF2.read_bytes())
    assert (targets / "Off1.prf").read_bytes() == expected
    assert (targets / "Off2.prf").read_bytes() == expected
    assert (targets / "other.prf").read_bytes() == OFF1.read_bytes()


# ── no backups ────────────────────────────────────────────────────────────────


def test_cli_writes_no_backup(runner, tmp_path: Path) -> None:
    source = _source(tmp_path)
    target = _copy_prf(OFF1, tmp_path, name="target.prf")
    result = runner.invoke(copy, [str(source), str(target), "--stop-clock"])
    assert result.exit_code == 0
    assert list(tmp_path.glob("*.bak")) == []
    assert "; backup " not in result.stdout


def test_cli_no_backup_option_removed(runner, tmp_path: Path) -> None:
    source = _source(tmp_path)
    target = _copy_prf(OFF1, tmp_path, name="target.prf")
    result = runner.invoke(
        copy, [str(source), str(target), "--stop-clock", "--no-backup"]
    )
    assert result.exit_code == 2
    assert "No such option" in result.stderr


# ── bulk: directory + side filter ─────────────────────────────────────────────


def test_cli_directory_top_level_only(runner, tmp_path: Path) -> None:
    source = _source(tmp_path)
    targets = tmp_path / "targets"
    targets.mkdir()
    shutil.copy2(OFF1, targets / "a.prf")
    shutil.copy2(OFF1, targets / "b.prf")
    (targets / "sub").mkdir()
    shutil.copy2(OFF1, targets / "sub" / "deep.prf")
    result = runner.invoke(copy, [str(source), str(targets), "--stop-clock"])
    assert result.exit_code == 0
    assert "2 file(s) processed" in result.stdout and "2 updated" in result.stdout


def test_cli_directory_recursive(runner, tmp_path: Path) -> None:
    source = _source(tmp_path)
    targets = tmp_path / "targets"
    targets.mkdir()
    shutil.copy2(OFF1, targets / "top.prf")
    (targets / "sub").mkdir()
    shutil.copy2(OFF1, targets / "sub" / "deep.prf")
    result = runner.invoke(copy, [str(source), str(targets), "--stop-clock", "-r"])
    assert result.exit_code == 0
    assert "2 file(s) processed" in result.stdout


def test_cli_offense_source_skips_defense_targets(runner, tmp_path: Path) -> None:
    source = _source(tmp_path)
    targets = tmp_path / "targets"
    targets.mkdir()
    shutil.copy2(OFF1, targets / "off.prf")
    shutil.copy2(DEF1, targets / "def.prf")
    pre_def = (targets / "def.prf").read_bytes()
    result = runner.invoke(copy, [str(source), str(targets), "--stop-clock"])
    assert result.exit_code == 0
    assert f"SKIP {targets / 'def.prf'}: defense profile" in result.stdout
    assert "2 file(s) processed, 1 updated, 1 skipped, 0 failed" in result.stdout
    assert (targets / "def.prf").read_bytes() == pre_def


def test_cli_single_wrong_side_target_skipped(runner, tmp_path: Path) -> None:
    source = _copy_prf(OFF1, tmp_path, name="source.prf")
    target = _copy_prf(DEF1, tmp_path, name="target.prf")
    pre = target.read_bytes()
    result = runner.invoke(copy, [str(source), str(target), "--stop-clock"])
    assert result.exit_code == 0
    assert f"SKIP {target}: defense profile" in result.stdout
    assert "1 file(s) processed, 0 updated, 1 skipped, 0 failed" in result.stdout
    assert target.read_bytes() == pre


def test_cli_defense_source_skips_offense_target(runner, tmp_path: Path) -> None:
    source = _copy_prf(DEF1, tmp_path, name="source.prf")
    target = _copy_prf(OFF1, tmp_path, name="target.prf")
    pre = target.read_bytes()
    result = runner.invoke(copy, [str(source), str(target), "--stop-clock"])
    assert result.exit_code == 0
    assert f"SKIP {target}: offense profile" in result.stdout
    assert "1 file(s) processed, 0 updated, 1 skipped, 0 failed" in result.stdout
    assert target.read_bytes() == pre


# ── failures ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "source,size,reason",
    [
        (OFF1, 15543, "Trailer length 0 != expected 1 for OFFENSE profile."),
        (OFF1, 15545, "Trailer length 2 != expected 1 for OFFENSE profile."),
        (DEF1, 15544, "Trailer length 1 != expected 2 for DEFENSE profile."),
        (DEF1, 15546, "Trailer length 3 != expected 2 for DEFENSE profile."),
    ],
)
def test_cli_target_of_the_wrong_size_fails(
    runner, tmp_path: Path, source: Path, size: int, reason: str
) -> None:
    """A profile is 15544 bytes (offense) or 15545 (defense). A copy of the
    source one byte short or long fails, never skipped as the other side,
    though one past offense is the defense size."""
    src = _copy_prf(source, tmp_path, name="source.prf")
    target = tmp_path / "target.prf"
    target.write_bytes(source.read_bytes()[:size].ljust(size, b"\x00"))
    pre = target.read_bytes()
    result = runner.invoke(copy, [str(src), str(target), "--stop-clock"])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {target}: {reason}\n"
    assert "1 file(s) processed, 0 updated, 0 skipped, 1 failed" in result.stdout
    assert target.read_bytes() == pre


def test_cli_continues_past_failed_file(runner, tmp_path: Path) -> None:
    source = _source(tmp_path)
    targets = tmp_path / "targets"
    targets.mkdir()
    good = targets / "good.prf"
    shutil.copy2(OFF1, good)
    bad = targets / "bad.prf"
    bad.write_bytes(b"\x00" * OFF1.stat().st_size)  # the offense size, but malformed
    result = runner.invoke(copy, [str(source), str(targets), "--stop-clock"])
    assert result.exit_code == 2
    assert f"OK   {good}: updated" in result.stdout
    assert result.stderr == f"FAIL {bad}: Invalid header '\x00\x00\x00\x00' at 0x0.\n"
    assert "2 file(s) processed, 1 updated, 0 skipped, 1 failed" in result.stdout


def test_cli_bug_in_one_file_keeps_the_batch_going(
    runner, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, log_dir: Path
) -> None:
    """A bug on one target is reported as unexpected and leaves it as it was;
    the other is still updated, and the run still exits 2."""
    source = _source(tmp_path)
    doomed = _copy_prf(OFF1, tmp_path, name="doomed.prf")
    good = _copy_prf(OFF1, tmp_path, name="good.prf")
    from athc.cli.profile import copy as copy_module

    real_write = copy_module.write_profile

    def write(profile, path: str) -> None:
        if Path(path) == doomed:
            raise RuntimeError("kaboom")
        real_write(profile, path)

    monkeypatch.setattr(copy_module, "write_profile", write)
    result = runner.invoke(copy, [str(source), str(doomed), str(good), "--stop-clock"])
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {doomed}: Unexpected error. See {log_dir / 'athc.log'} for details.\n"
    )
    assert result.stdout == (
        f"OK   {good}: updated (stop-clock)\n"
        "\n2 file(s) processed, 1 updated, 0 skipped, 1 failed\n"
    )
    assert doomed.read_bytes() == OFF1.read_bytes()
    assert good.read_bytes() == _with_stop_clocks(OFF1.read_bytes(), OFF2.read_bytes())


def test_cli_malformed_source_touches_nothing(runner, tmp_path: Path) -> None:
    source = tmp_path / "broken.prf"
    source.write_bytes(b"\x00\x01\x02")
    target = _copy_prf(OFF1, tmp_path, name="target.prf")
    pre = target.read_bytes()
    result = runner.invoke(copy, [str(source), str(target), "--stop-clock"])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {source}: File too small to contain F95 block.\n"
    assert result.stdout == ""
    assert target.read_bytes() == pre


def test_cli_missing_source_exit_2(runner, tmp_path: Path) -> None:
    target = _copy_prf(OFF1, tmp_path, name="target.prf")
    pre = target.read_bytes()
    result = runner.invoke(
        copy, [str(tmp_path / "nope.prf"), str(target), "--stop-clock"]
    )
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {tmp_path / 'nope.prf'}: {FILE_NOT_FOUND}\n"
    assert target.read_bytes() == pre  # untouched when source can't be read


def test_cli_file_onto_itself_exit_2(
    runner, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same file however it is spelled; the line names the target as given."""
    source = _copy_prf(OFF1, tmp_path, name="source.prf")
    before = source.read_bytes()
    monkeypatch.chdir(tmp_path)
    result = runner.invoke(copy, [str(source), "source.prf", "--stop-clock"])
    assert result.exit_code == 2
    assert result.stderr == "FAIL source.prf: The file cannot be copied onto itself.\n"
    assert result.stdout == ""
    assert source.read_bytes() == before


def test_cli_folder_holding_source_skips_it(runner, tmp_path: Path) -> None:
    """One TARGET, but a folder: the source in it is only skipped."""
    folder = tmp_path / "drafts"
    folder.mkdir()
    source = _source(folder)
    other = _copy_prf(OFF1, folder, name="other.prf")
    result = runner.invoke(copy, [str(source), str(folder), "--stop-clock"])
    assert result.exit_code == 0
    assert result.stdout == (
        f"OK   {other}: updated (stop-clock)\n"
        f"SKIP {source}: the source profile\n"
        "\n2 file(s) processed, 1 updated, 1 skipped, 0 failed\n"
    )


def test_cli_missing_target_exit_2(runner, tmp_path: Path) -> None:
    source = _copy_prf(OFF1, tmp_path, name="source.prf")
    target = tmp_path / "nope.prf"
    result = runner.invoke(copy, [str(source), str(target), "--stop-clock"])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {target}: {FILE_NOT_FOUND}\n"
    assert result.stdout == "\n0 file(s) processed, 0 updated, 0 skipped, 1 failed\n"


def test_cli_missing_target_folder_not_created_exit_2(runner, tmp_path: Path) -> None:
    source = _copy_prf(OFF1, tmp_path, name="source.prf")
    target = tmp_path / "missing" / "target.prf"
    result = runner.invoke(copy, [str(source), str(target), "--stop-clock"])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {target}: {PATH_NOT_FOUND}\n"
    assert not target.parent.exists()


# ── profile keys ──────────────────────────────────────────────────────────────


def test_cli_key_to_key(runner, denver: Path) -> None:
    """1st half to 2nd half."""
    off1, off2 = _key_file(denver, "off1"), _key_file(denver, "off2")
    expected = _with_stop_clocks(off2.read_bytes(), off1.read_bytes())
    assert expected != off2.read_bytes()
    result = runner.invoke(copy, ["off1", "off2", "--stop-clock"])
    assert result.exit_code == 0
    assert result.stdout == (
        f"OK   {off2}: updated (stop-clock)\n"
        "\n1 file(s) processed, 1 updated, 0 skipped, 0 failed\n"
    )
    assert off2.read_bytes() == expected


def test_cli_file_to_two_keys(runner, denver: Path, tmp_path: Path) -> None:
    source = _substitutions_source(tmp_path)
    off1, off2 = _key_file(denver, "off1"), _key_file(denver, "off2")
    before = [off1.read_bytes(), off2.read_bytes()]
    expected = [_with_new_substitutions(b) for b in before]
    assert all(e != b for e, b in zip(expected, before, strict=True))
    result = runner.invoke(copy, [str(source), "off1", "off2", "--substitutions"])
    assert result.exit_code == 0
    assert result.stdout == (
        f"OK   {off1}: updated (substitutions)\n"
        f"OK   {off2}: updated (substitutions)\n"
        "\n2 file(s) processed, 2 updated, 0 skipped, 0 failed\n"
    )
    assert [off1.read_bytes(), off2.read_bytes()] == expected


@pytest.mark.parametrize("keys", [["def1"], ["def1", "def2"]], ids=["one", "two"])
def test_cli_offense_key_to_defense_keys(runner, denver: Path, keys: list[str]) -> None:
    """One SKIP per target of the other side, and still 0."""
    before = {key: _key_file(denver, key).read_bytes() for key in keys}
    result = runner.invoke(copy, ["off1", *keys, "--stop-clock"])
    assert result.exit_code == 0
    skips = "".join(f"SKIP {_key_file(denver, key)}: defense profile\n" for key in keys)
    assert result.stdout == (
        f"{skips}\n{len(keys)} file(s) processed, 0 updated, {len(keys)} skipped, "
        "0 failed\n"
    )
    assert {key: _key_file(denver, key).read_bytes() for key in keys} == before


def test_cli_key_onto_itself(runner, denver: Path) -> None:
    """The source as the only target is refused, as Windows' copy does."""
    off1 = _key_file(denver, "off1")
    before = off1.read_bytes()
    result = runner.invoke(copy, ["off1", "off1", "--stop-clock"])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {off1}: The file cannot be copied onto itself.\n"
    assert result.stdout == ""
    assert off1.read_bytes() == before


def test_cli_key_onto_itself_and_another(runner, denver: Path) -> None:
    """With a second target the source is only skipped."""
    off1, off2 = _key_file(denver, "off1"), _key_file(denver, "off2")
    result = runner.invoke(copy, ["off1", "off1", "off2", "--stop-clock"])
    assert result.exit_code == 0
    assert result.stdout == (
        f"SKIP {off1}: the source profile\n"
        f"OK   {off2}: updated (stop-clock)\n"
        "\n2 file(s) processed, 1 updated, 1 skipped, 0 failed\n"
    )


def test_cli_folder_and_key(runner, denver: Path, tmp_path: Path) -> None:
    """Targets in TARGET order, a folder's files sorted."""
    source = _source(tmp_path)
    folder = tmp_path / "drafts"
    folder.mkdir()
    for name in ("b.prf", "a.prf"):
        shutil.copy2(OFF1, folder / name)
    result = runner.invoke(copy, [str(source), str(folder), "off2", "--stop-clock"])
    assert result.exit_code == 0
    updated = [folder / "a.prf", folder / "b.prf", _key_file(denver, "off2")]
    assert result.stdout == (
        "".join(f"OK   {path}: updated (stop-clock)\n" for path in updated)
        + "\n3 file(s) processed, 3 updated, 0 skipped, 0 failed\n"
    )


def test_cli_key_repeated_once(runner, denver: Path, tmp_path: Path) -> None:
    source = _source(tmp_path)
    result = runner.invoke(copy, [str(source), "off2", "OFF2", "--stop-clock"])
    assert result.exit_code == 0
    assert result.stdout == (
        f"OK   {_key_file(denver, 'off2')}: updated (stop-clock)\n"
        "\n1 file(s) processed, 1 updated, 0 skipped, 0 failed\n"
    )


def test_cli_missing_key_target_counts_failed(
    runner, denver: Path, tmp_path: Path
) -> None:
    """The other targets are still updated; the run ends with 2."""
    source = _source(tmp_path)
    missing = _key_file(denver, "off2")
    missing.unlink()
    result = runner.invoke(copy, [str(source), "off2", "off1", "--stop-clock"])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {missing}: {FILE_NOT_FOUND} {HINT}\n"
    assert f"OK   {_key_file(denver, 'off1')}: updated (stop-clock)" in result.stdout
    assert "1 file(s) processed, 1 updated, 0 skipped, 1 failed" in result.stdout


def test_cli_missing_key_source_touches_nothing(runner, denver: Path) -> None:
    missing = _key_file(denver, "off1")
    missing.unlink()
    target = _key_file(denver, "off2")
    before = target.read_bytes()
    result = runner.invoke(copy, ["off1", "off2", "--stop-clock"])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {missing}: {FILE_NOT_FOUND} {HINT}\n"
    assert result.stdout == ""
    assert target.read_bytes() == before
