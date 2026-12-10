"""Integration tests for `athc gameplan set-specials`."""

from __future__ import annotations

import shutil
import struct
from collections.abc import Callable
from pathlib import Path

import pytest

from athc.cli.gameplan.set_specials import set_specials
from athc.fbpro98_gameplan import GamePlan, read_gameplan
from tests.conftest import (
    FILE_NOT_FOUND,
    LEAGUE,
    PATH_NOT_FOUND,
    athc_toml,
    league_not_found,
    league_toml,
)
from tests.integration.conftest import (
    GP_DEFENSE,
    GP_OFFENSE,
    PLAYS,
    TEAM_NAMES,
    lge,
    set_league,
    team,
)

SPECIAL = "LIONKICK"  # offense Kickoff, special_category 2 -> custom slot index 1
NORMAL = "OR45RL01"  # a normal offense play (not special)
MakeLeague = Callable[..., Path]
WriteConfig = Callable[..., Path]


@pytest.fixture(autouse=True)
def league(make_league: MakeLeague, write_config: WriteConfig) -> Path:
    """The selected league: the curated test pool."""
    folder = make_league(LEAGUE, league_toml(PLAYS))
    write_config(athc_toml())
    return folder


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


# Kickoff's custom slot is 66 (pln.md 3.1). The record set-specials writes
# there for LIONKICK: stock flag 0, the play file's category bytes (0x1E-0x20),
# the path and a NUL. The path starts with the pool folder's name, `plays`,
# where offense.pln's starts with `PNFL`, so setting the play it holds shows.
KICKOFF_SLOT = 66
LIONKICK = b"\x00\x01\x02\x01" + rb"plays\Special\LIONKICK.ply" + b"\x00"
# The same slot holds Kick Return on defense (pln.md 3.2); CIN-KR's record, as
# defense.pln's but for the path.
CIN_KR = b"\x00\x00\x02\x00" + rb"plays\Special\CIN-KR.ply" + b"\x00"


def _with_lionkick(path: Path) -> list[bytes | None]:
    """`path`'s records with LIONKICK's in the kickoff slot."""
    found = _records(path)
    found[KICKOFF_SLOT] = LIONKICK
    return found


def _copy(tmp_path: Path, name: str = "offense.pln", src: Path = GP_OFFENSE) -> Path:
    dst = tmp_path / name
    shutil.copy2(src, dst)
    return dst


def _input(tmp_path: Path, text: str) -> Path:
    p = tmp_path / "spec.txt"
    p.write_text(text, encoding="utf-8")
    return p


def _plans(tmp_path: Path) -> Path:
    """A folder for bulk runs, apart from the input file and the config dir."""
    folder = tmp_path / "plans"
    folder.mkdir()
    return folder


# ── usage ─────────────────────────────────────────────────────────────────────


def test_requires_input_file(runner) -> None:
    result = runner.invoke(set_specials, [])
    assert result.exit_code == 2
    assert result.stderr.endswith("Error: Missing argument 'INPUT_FILE'.\n")


def test_play_list_not_text(runner, tmp_path: Path) -> None:
    """A game plan given as the list, its only argument: one FAIL line naming
    the list, the game plan untouched."""
    p = _copy(tmp_path)
    original = p.read_bytes()
    result = runner.invoke(set_specials, [str(p)])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {p}: Not a valid play list.\n"
    assert p.read_bytes() == original


def test_no_quiet_option(runner, tmp_path: Path) -> None:
    p = _copy(tmp_path)
    original = p.read_bytes()
    result = runner.invoke(
        set_specials, ["--path", str(p), str(_input(tmp_path, SPECIAL + "\n")), "-q"]
    )
    assert result.exit_code == 2
    assert result.stderr.endswith("Error: No such option '-q'.\n")
    assert p.read_bytes() == original


def test_league_that_does_not_exist_fails_first(
    runner, config_dir: Path, tmp_path: Path
) -> None:
    """Before the list, which is missing too."""
    result = runner.invoke(
        set_specials, [str(tmp_path / "nope.txt"), "--league", "NOPE"]
    )
    assert result.exit_code == 2
    assert result.stderr == league_not_found(config_dir, "NOPE", LEAGUE)


@pytest.mark.parametrize(
    "extra",
    [
        ["--stdin"],
        ["--no-backup"],
        ["--play-path", "plays"],
        ["--playpool-rules", "rules.toml"],
    ],
)
def test_removed_options_rejected(runner, tmp_path: Path, extra: list[str]) -> None:
    p = _copy(tmp_path)
    inp = _input(tmp_path, SPECIAL + "\n")
    result = runner.invoke(set_specials, ["--path", str(p), str(inp), *extra])
    assert result.exit_code == 2
    assert "No such option" in result.stderr


# ── single file ───────────────────────────────────────────────────────────────


def test_writes_special_from_file(runner, tmp_path: Path) -> None:
    p = _copy(tmp_path)
    result = runner.invoke(
        set_specials, ["--path", str(p), str(_input(tmp_path, SPECIAL + "\n"))]
    )
    assert result.exit_code == 0
    assert _records(p)[KICKOFF_SLOT] == LIONKICK
    # The same plays in the same slots: J95 and S98 as offense.pln has them.
    assert _tail(p) in (_tail(GP_OFFENSE), _tail(GP_OFFENSE) + b"\x00")
    assert p.stat().st_size % 2 == 0  # even: an offense game plan


def test_a_list_saved_with_a_bom_reads_its_first_play(runner, tmp_path: Path) -> None:
    """Notepad's "UTF-8 with BOM" puts a mark before the first play name."""
    p = _copy(tmp_path)
    inp = tmp_path / "spec.txt"
    inp.write_text(SPECIAL + "\n", encoding="utf-8-sig")
    result = runner.invoke(set_specials, ["--path", str(p), str(inp)])
    assert result.exit_code == 0
    assert _records(p)[KICKOFF_SLOT] == LIONKICK


def test_merge_preserves_other_categories(runner, tmp_path: Path) -> None:
    """Every other slot, normal or special, keeps offense.pln's record."""
    p = _copy(tmp_path)
    result = runner.invoke(
        set_specials, ["--path", str(p), str(_input(tmp_path, SPECIAL + "\n"))]
    )
    assert result.exit_code == 0
    assert _records(p) == _with_lionkick(GP_OFFENSE)


def test_writes_no_backup(runner, tmp_path: Path) -> None:
    p = _copy(tmp_path)
    result = runner.invoke(
        set_specials, ["--path", str(p), str(_input(tmp_path, SPECIAL + "\n"))]
    )
    assert result.exit_code == 0
    assert list(tmp_path.glob("*.bak")) == []
    assert "; backup " not in result.stdout  # the old "(N special play(s); backup X)"


def test_skips_and_strips_comments(runner, tmp_path: Path) -> None:
    p = _copy(tmp_path)
    inp = _input(tmp_path, f":: header\n{SPECIAL} :: kickoff\n")
    result = runner.invoke(set_specials, ["--path", str(p), str(inp)])
    assert result.exit_code == 0
    assert _records(p) == _with_lionkick(GP_OFFENSE)


def test_blank_lines_are_skipped(runner, tmp_path: Path) -> None:
    """Each special play goes to its own category, so a blank line means
    nothing; two of them are not a duplicate."""
    p = _copy(tmp_path)
    inp = _input(tmp_path, f"\n\n{SPECIAL}\n\n")
    result = runner.invoke(set_specials, ["--path", str(p), str(inp)])
    assert result.exit_code == 0
    assert _records(p) == _with_lionkick(GP_OFFENSE)


def test_dash_reads_from_console(runner, tmp_path: Path) -> None:
    p = _copy(tmp_path)
    result = runner.invoke(set_specials, ["--path", str(p), "-"], input=SPECIAL + "\n")
    assert result.exit_code == 0
    assert _records(p) == _with_lionkick(GP_OFFENSE)


def test_dash_input_errors_name_no_file(runner, tmp_path: Path) -> None:
    p = _copy(tmp_path)
    result = runner.invoke(set_specials, ["--path", str(p), "-"], input=NORMAL + "\n")
    assert result.exit_code == 2
    assert (
        f"FAIL line 1: '{NORMAL}' is not a special play. Run 'athc gameplan set-normals'.\n"
        in result.stderr
    )
    assert "FAIL - " not in result.stderr


def test_gameplan_problem_names_the_gameplan_and_the_list_line(
    runner, tmp_path: Path
) -> None:
    """A play the pool lacks fails per gameplan; the list line comes last, so
    it never reads as a line of the .pln."""
    p = _copy(tmp_path)
    inp = _input(tmp_path, ":: header\n\nNOPEPLAY\n")
    result = runner.invoke(set_specials, ["--path", str(p), str(inp)])
    assert result.exit_code == 2
    assert (
        f"FAIL {p}: 'NOPEPLAY' is not in the play pool ({inp} line 3).\n"
        in result.stderr
    )


def test_gameplan_problem_from_the_console(runner, tmp_path: Path) -> None:
    p = _copy(tmp_path)
    result = runner.invoke(set_specials, ["--path", str(p), "-"], input="NOPEPLAY\n")
    assert result.exit_code == 2
    assert (
        f"FAIL {p}: 'NOPEPLAY' is not in the play pool (play list line 1).\n"
        in result.stderr
    )


# ── validation (no file written) ──────────────────────────────────────────────


def test_rejects_normal_play(runner, tmp_path: Path) -> None:
    p = _copy(tmp_path)
    original = p.read_bytes()
    result = runner.invoke(
        set_specials, ["--path", str(p), str(_input(tmp_path, NORMAL + "\n"))]
    )
    assert result.exit_code == 2
    assert result.stderr.splitlines()[-1].startswith("FAIL ")  # after the WARN lines
    assert (
        "not a special play" in result.stderr
        and "athc gameplan set-normals" in result.stderr
    )
    assert p.read_bytes() == original


def test_rejects_duplicate_play(runner, tmp_path: Path) -> None:
    p = _copy(tmp_path)
    inp = _input(tmp_path, f"{SPECIAL}\n\n{SPECIAL}\n")
    result = runner.invoke(set_specials, ["--path", str(p), str(inp)])
    assert result.exit_code == 2
    assert result.stderr.splitlines()[-1] == (
        f"FAIL {inp}: line 3: Duplicate play '{SPECIAL}' (already on line 1)."
    )


def test_rejects_two_plays_for_one_category(runner, tmp_path: Path) -> None:
    """LIONKICK and CIN-KR are both special category 2 (Kickoff, Kick Return)."""
    p = _copy(tmp_path)
    original = p.read_bytes()
    inp = _input(tmp_path, f"{SPECIAL}\nCIN-KR\n")
    result = runner.invoke(set_specials, ["--path", str(p), str(inp)])
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {inp}: line 2: 'CIN-KR' targets special category 2, already "
        f"filled by '{SPECIAL}'.\n"
    )
    assert p.read_bytes() == original


def test_other_side_play_fails_the_game_plan(runner, tmp_path: Path) -> None:
    """The first play makes the list offense; the defense play SKINPRW6 then
    fails each offense game plan, naming its list line, and nothing is written."""
    p = _copy(tmp_path)
    original = p.read_bytes()
    inp = _input(tmp_path, f"{SPECIAL}\nSKINPRW6\n")
    result = runner.invoke(set_specials, ["--path", str(p), str(inp)])
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {p}: 'SKINPRW6' is a defensive special play, but the game plan is "
        f"offensive ({inp} line 2).\n"
    )
    assert result.stdout == "\n1 file(s) processed, 0 updated, 0 skipped, 1 failed\n"
    assert p.read_bytes() == original


def test_as_many_plays_as_slots_pass_the_count(runner, tmp_path: Path) -> None:
    """Ten plays are within the limit: the run gets past the count check (here
    to the duplicate check, since the pool has one play to repeat)."""
    p = _copy(tmp_path)
    inp = _input(tmp_path, (SPECIAL + "\n") * 10)
    result = runner.invoke(set_specials, ["--path", str(p), str(inp)])
    assert result.exit_code == 2
    assert result.stderr == "".join(
        f"FAIL {inp}: line {n}: Duplicate play '{SPECIAL}' (already on line 1).\n"
        for n in range(2, 11)
    )


def test_blank_lines_do_not_count_toward_the_limit(runner, tmp_path: Path) -> None:
    """Ten plays with a blank line between each pass the count."""
    p = _copy(tmp_path)
    inp = _input(tmp_path, (SPECIAL + "\n\n") * 10)
    result = runner.invoke(set_specials, ["--path", str(p), str(inp)])
    assert result.exit_code == 2
    assert result.stderr == "".join(
        f"FAIL {inp}: line {n}: Duplicate play '{SPECIAL}' (already on line 1).\n"
        for n in range(3, 20, 2)
    )


def test_eleven_plays_between_blank_lines_rejected(runner, tmp_path: Path) -> None:
    p = _copy(tmp_path)
    inp = _input(tmp_path, (SPECIAL + "\n\n") * 11)
    result = runner.invoke(set_specials, ["--path", str(p), str(inp)])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {inp}: Too many plays (11). The most is 10.\n"


def test_too_many_plays_rejected(runner, tmp_path: Path) -> None:
    p = _copy(tmp_path)
    inp = _input(tmp_path, (SPECIAL + "\n") * 11)
    result = runner.invoke(set_specials, ["--path", str(p), str(inp)])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {inp}: Too many plays (11). The most is 10.\n"


def test_missing_target(runner, tmp_path: Path) -> None:
    inp = _input(tmp_path, SPECIAL + "\n")
    missing = tmp_path / "nope.pln"
    result = runner.invoke(set_specials, ["--path", str(missing), str(inp)])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {missing}: {FILE_NOT_FOUND}\n"
    assert result.stdout == "\n0 file(s) processed, 0 updated, 0 skipped, 1 failed\n"


def test_missing_play_list(runner, tmp_path: Path) -> None:
    plans = _plans(tmp_path)
    result = runner.invoke(
        set_specials, ["--path", str(plans), str(tmp_path / "nope.txt")]
    )
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {tmp_path / 'nope.txt'}: {FILE_NOT_FOUND}\n"


def test_invalid_play_path(runner, league: Path, tmp_path: Path) -> None:
    (league / "league.toml").write_text(
        league_toml(tmp_path / "missing"), encoding="utf-8"
    )
    p = _copy(tmp_path)
    result = runner.invoke(
        set_specials, ["--path", str(p), str(_input(tmp_path, SPECIAL + "\n"))]
    )
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {tmp_path / 'missing'}: {PATH_NOT_FOUND} "
        "Run 'athc config set play_path FOLDER'.\n"
    )


# ── bulk: directory / tree / side-skip / per-file failure ─────────────────────


def test_directory_top_level_only(runner, tmp_path: Path) -> None:
    plans = _plans(tmp_path)
    _copy(plans, "a.pln")
    _copy(plans, "b.pln")
    sub = plans / "sub"
    sub.mkdir()
    deep = _copy(sub, "deep.pln")
    deep_pre = deep.read_bytes()
    result = runner.invoke(
        set_specials, ["--path", str(plans), str(_input(tmp_path, SPECIAL + "\n"))]
    )
    assert result.exit_code == 0
    assert "2 file(s) processed" in result.stdout and "2 updated" in result.stdout
    assert deep.read_bytes() == deep_pre


def test_directory_recursive(runner, tmp_path: Path) -> None:
    plans = _plans(tmp_path)
    _copy(plans, "top.pln")
    sub = plans / "sub"
    sub.mkdir()
    _copy(sub, "deep.pln")
    result = runner.invoke(
        set_specials,
        ["--path", str(plans), str(_input(tmp_path, SPECIAL + "\n")), "-r"],
    )
    assert result.exit_code == 0
    assert "2 file(s) processed" in result.stdout


def test_offense_input_skips_defense_files(runner, tmp_path: Path) -> None:
    plans = _plans(tmp_path)
    _copy(plans, "off.pln")
    deff = _copy(plans, "def.pln", src=GP_DEFENSE)
    def_pre = deff.read_bytes()
    result = runner.invoke(
        set_specials, ["--path", str(plans), str(_input(tmp_path, SPECIAL + "\n"))]
    )
    assert result.exit_code == 0
    assert f"SKIP {deff}: defense game plan" in result.stdout
    assert "2 file(s) processed, 1 updated, 1 skipped, 0 failed" in result.stdout
    assert deff.read_bytes() == def_pre


def test_defense_input_skips_offense_files(runner, tmp_path: Path) -> None:
    plans = _plans(tmp_path)
    off = _copy(plans, "off.pln")
    off_pre = off.read_bytes()
    deff = _copy(plans, "def.pln", src=GP_DEFENSE)
    result = runner.invoke(
        set_specials, ["--path", str(plans), str(_input(tmp_path, "CIN-KR\n"))]
    )
    assert result.exit_code == 0
    assert result.stdout == (
        f"OK   {deff}: updated (9 special play(s))\n"
        f"SKIP {off}: offense game plan\n"
        "\n"
        "2 file(s) processed, 1 updated, 1 skipped, 0 failed\n"
    )
    # Every other slot keeps defense.pln's record.
    expected = _records(GP_DEFENSE)
    expected[KICKOFF_SLOT] = CIN_KR
    assert _records(deff) == expected
    assert off.read_bytes() == off_pre


def test_bug_in_one_file_keeps_the_batch_going(
    runner, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, log_dir: Path
) -> None:
    """A bug on one file is reported as unexpected and leaves it as it was;
    the other file is still updated, and the run exits 2."""
    plans = _plans(tmp_path)
    doomed = _copy(plans, "doomed.pln")
    good = _copy(plans, "good.pln")
    original = doomed.read_bytes()

    def read(path: str) -> GamePlan:
        if Path(path) == doomed:
            raise RuntimeError("kaboom")
        return read_gameplan(path)

    monkeypatch.setattr("athc.cli.gameplan.set_specials.read_gameplan", read)
    result = runner.invoke(
        set_specials, ["--path", str(plans), str(_input(tmp_path, SPECIAL + "\n"))]
    )
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {doomed}: Unexpected error. See {log_dir / 'athc.log'} for details.\n"
    )
    assert result.stdout == (
        f"OK   {good}: updated (6 special play(s))\n"
        "\n"
        "2 file(s) processed, 1 updated, 0 skipped, 1 failed\n"
    )
    assert doomed.read_bytes() == original


def test_continues_past_failed_file(runner, tmp_path: Path) -> None:
    plans = _plans(tmp_path)
    good = _copy(plans, "good.pln")
    bad = plans / "bad.pln"
    bad.write_bytes(b"\x00" * 2636)  # even size so it isn't side-skipped, but malformed
    result = runner.invoke(
        set_specials, ["--path", str(plans), str(_input(tmp_path, SPECIAL + "\n"))]
    )
    assert result.exit_code == 2
    assert f"OK   {good}: updated" in result.stdout
    assert f"FAIL {bad}: Invalid header" in result.stderr
    assert result.stderr.count(str(bad)) == 1
    assert "2 file(s) processed, 1 updated, 0 skipped, 1 failed" in result.stdout


def test_wildcard_path(runner, tmp_path: Path) -> None:
    """athc expands the wildcard itself: the matching game plans only."""
    plans = _plans(tmp_path)
    off = _copy(plans, "Off1.pln")
    other = _copy(plans, "other.pln")
    other_pre = other.read_bytes()
    result = runner.invoke(
        set_specials,
        ["--path", str(plans / "Off*.pln"), str(_input(tmp_path, SPECIAL + "\n"))],
    )
    assert result.exit_code == 0
    assert result.stdout == (
        f"OK   {off}: updated (6 special play(s))\n"
        "\n"
        "1 file(s) processed, 1 updated, 0 skipped, 0 failed\n"
    )
    assert other.read_bytes() == other_pre


def test_too_many_plays_fail_before_the_league(
    runner, write_config: WriteConfig, tmp_path: Path
) -> None:
    """The list is read and counted before any league read: here no league is
    selected at all."""
    write_config("[athc]\n")
    inp = _input(tmp_path, (SPECIAL + "\n") * 11)
    result = runner.invoke(set_specials, [str(inp)])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {inp}: Too many plays (11). The most is 10.\n"


# ── your team's game plans ────────────────────────────────────────────────────

# Denver's four game plans, named after their keys, in .lg2 order.
TEAM_PLANS = ("OFF1.pln", "DEF1.pln", "OFF2.pln", "DEF2.pln")


def team_league(
    league: Path, tmp_path: Path, names: tuple[str, ...] = TEAM_PLANS, **settings
) -> Path:
    """The league's .lg2 and .lge in `tmp_path/lg2`, Denver's four game plans
    named `names` and there (copies of the test game plans), `path` and
    `settings` set; returns Denver's league folder."""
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
    for name in dict.fromkeys(names):
        _copy(folder, name, GP_OFFENSE if name.startswith("OFF") else GP_DEFENSE)
    return folder


@pytest.mark.parametrize(
    ("names", "tally"),
    [
        (TEAM_PLANS, "4 file(s) processed, 2 updated, 2 skipped, 0 failed"),
        (
            ("OFF.pln", "DEF.pln", "OFF.pln", "DEF.pln"),
            "2 file(s) processed, 1 updated, 1 skipped, 0 failed",
        ),
    ],
    ids=["four game plans", "one per side"],
)
def test_default_scope_is_your_teams_game_plans(
    runner, league: Path, tmp_path: Path, names: tuple[str, ...], tally: str
) -> None:
    """An offense list updates the offense game plans and skips the defense
    ones, in .lg2 order, then the tally."""
    folder = team_league(league, tmp_path, names, team="Denver")
    result = runner.invoke(set_specials, [str(_input(tmp_path, SPECIAL + "\n"))])
    assert result.exit_code == 0
    lines = []
    for name in dict.fromkeys(names):
        if name.startswith("OFF"):
            lines.append(f"OK   {folder / name}: updated (6 special play(s))")
            assert _records(folder / name) == _with_lionkick(GP_OFFENSE)
        else:
            lines.append(f"SKIP {folder / name}: defense game plan")
            assert (folder / name).read_bytes() == GP_DEFENSE.read_bytes()
    assert result.stdout == "\n".join(lines) + f"\n\n{tally}\n"


def test_key_keeps_its_tally(runner, league: Path, tmp_path: Path) -> None:
    folder = team_league(league, tmp_path, team="Denver")
    result = runner.invoke(
        set_specials, [str(_input(tmp_path, SPECIAL + "\n")), "--path", "off2"]
    )
    assert result.exit_code == 0
    assert result.stdout == (
        f"OK   {folder / 'OFF2.pln'}: updated (6 special play(s))\n"
        "\n"
        "1 file(s) processed, 1 updated, 0 skipped, 0 failed\n"
    )


def test_ppp_path_with_no_game_plans(runner, league: Path, tmp_path: Path) -> None:
    """The one scope line, a WARN: nothing failed, so exit 0."""
    mine = tmp_path / "mine"
    mine.mkdir()
    team_league(league, tmp_path, team="Denver", ppp_path=mine)
    result = runner.invoke(set_specials, [str(_input(tmp_path, SPECIAL + "\n"))])
    assert result.exit_code == 0
    assert result.stderr.endswith(
        f"WARN {mine}: No Denver game plans. The league file names "
        f"{', '.join(TEAM_PLANS)}.\n"
    )
    assert result.stdout == "\n0 file(s) processed, 0 updated, 0 skipped, 0 failed\n"


def test_league_location_missing_game_plan_counts_as_failed(
    runner, league: Path, tmp_path: Path
) -> None:
    folder = team_league(league, tmp_path, team="Denver")
    (folder / "DEF2.pln").unlink()
    result = runner.invoke(set_specials, [str(_input(tmp_path, SPECIAL + "\n"))])
    assert result.exit_code == 2
    assert result.stderr.endswith(f"FAIL {folder / 'DEF2.pln'}: {FILE_NOT_FOUND}\n")
    assert result.stdout.endswith(
        "\n3 file(s) processed, 2 updated, 1 skipped, 1 failed\n"
    )


def test_team_with_a_path_is_a_usage_error(runner, tmp_path: Path) -> None:
    p = _copy(tmp_path)
    inp = _input(tmp_path, SPECIAL + "\n")
    result = runner.invoke(
        set_specials, [str(inp), "--path", str(p), "--team", "Denver"]
    )
    assert result.exit_code == 2
    assert result.stderr.endswith(
        "Error: --team requires --path to be a game plan key (off1, def1, off2 or "
        "def2) or left out.\n"
    )
