"""Integration tests for `athc gameplan create`."""

from __future__ import annotations

import importlib
import shutil
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

from athc.cli.gameplan.create import create
from athc.fbpro98_gameplan import PlayRef, ProfileType, read_gameplan
from tests.conftest import (
    ACCESS_DENIED,
    ALREADY_EXISTS,
    FILE_NOT_FOUND,
    LEAGUE,
    athc_toml,
    league_not_found,
    league_toml,
)
from tests.integration.conftest import (
    GP_OFFENSE,
    PLAYS,
    TEAM_NAMES,
    lge,
    set_league,
    team,
)

NORMAL = "OR45RL01"  # a real normal offense play in the pool
DEFENSE = "NY31RL01"  # a real normal defense play in the pool
SPECIAL = "LIONKICK"  # offense Kickoff, special category 2
DEF_SPECIAL = "CIN-KR"  # defense Kick Return, special category 2
MakeLeague = Callable[..., Path]
WriteConfig = Callable[..., Path]


@pytest.fixture(autouse=True)
def league(make_league: MakeLeague, write_config: WriteConfig) -> Path:
    """The selected league: the curated test pool."""
    folder = make_league(LEAGUE, league_toml(PLAYS))
    write_config(athc_toml())
    return folder


def _lists(
    tmp_path: Path, normals: str = NORMAL + "\n", specials: str = SPECIAL + "\n"
) -> tuple[Path, Path]:
    """The normals and specials lists, written to `tmp_path`."""
    normals_file = tmp_path / "normals.txt"
    specials_file = tmp_path / "specials.txt"
    normals_file.write_text(normals, encoding="utf-8")
    specials_file.write_text(specials, encoding="utf-8")
    return normals_file, specials_file


def _names(plays: Sequence[PlayRef | None]) -> list[str | None]:
    return [None if play is None else play.name for play in plays]


def _existing(tmp_path: Path) -> Path:
    """An offense game plan already at the target."""
    out = tmp_path / "new.pln"
    shutil.copy2(GP_OFFENSE, out)
    return out


# ── usage ─────────────────────────────────────────────────────────────────────


def test_bare_is_missing_game_plan(runner) -> None:
    result = runner.invoke(create, [])
    assert result.exit_code == 2
    assert result.stderr.endswith("Error: Missing argument 'GAME_PLAN'.\n")


def test_requires_specials_file(runner, tmp_path: Path) -> None:
    normals, _ = _lists(tmp_path)
    result = runner.invoke(create, [str(tmp_path / "new.pln"), str(normals)])
    assert result.exit_code == 2
    assert result.stderr.endswith("Error: Missing argument 'SPECIALS_FILE'.\n")


def test_wrong_extension_is_a_usage_error(runner, tmp_path: Path) -> None:
    normals, specials = _lists(tmp_path)
    out = tmp_path / "new.txt"
    result = runner.invoke(create, [str(out), str(normals), str(specials)])
    assert result.exit_code == 2
    assert result.stderr.endswith(
        "Error: Invalid value for 'GAME_PLAN': must have a .pln extension.\n"
    )
    assert not out.exists()


@pytest.mark.parametrize("existing", [True, False], ids=["existing", "backslash"])
def test_folder_is_access_denied(runner, tmp_path: Path, existing: bool) -> None:
    normals, specials = _lists(tmp_path)
    folder = tmp_path / "new"
    if existing:
        folder.mkdir()
    raw = str(folder) if existing else str(folder) + "\\"
    result = runner.invoke(create, [raw, str(normals), str(specials)])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {folder}: {ACCESS_DENIED}\n"
    if existing:
        assert list(folder.iterdir()) == []
    else:
        assert not folder.exists()


def test_dash_game_plan_is_a_usage_error(runner, work: Path, tmp_path: Path) -> None:
    normals, specials = _lists(tmp_path)
    result = runner.invoke(create, ["-", str(normals), str(specials)])
    assert result.exit_code == 2
    assert result.stderr.endswith(
        "Error: Invalid value for 'GAME_PLAN': must be a file, not -.\n"
    )
    assert list(work.iterdir()) == []


def test_dash_is_a_file_name(runner, work: Path, tmp_path: Path) -> None:
    _, specials = _lists(tmp_path)
    out = tmp_path / "new.pln"
    result = runner.invoke(create, [str(out), "-", str(specials)])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL -: {FILE_NOT_FOUND}\n"
    assert not out.exists()


def test_team_with_a_path_is_a_usage_error(runner, tmp_path: Path) -> None:
    normals, specials = _lists(tmp_path)
    out = tmp_path / "new.pln"
    result = runner.invoke(
        create, [str(out), str(normals), str(specials), "--team", "Denver"]
    )
    assert result.exit_code == 2
    assert result.stderr.endswith(
        "Error: --team requires a game plan key (off1, def1, off2 or def2).\n"
    )
    assert not out.exists()


# ── creating ──────────────────────────────────────────────────────────────────


def test_creates_an_offense_game_plan(runner, tmp_path: Path) -> None:
    normals, specials = _lists(tmp_path)
    out = tmp_path / "new.pln"
    result = runner.invoke(create, [str(out), str(normals), str(specials)])
    assert result.exit_code == 0
    assert result.stdout == f"OK   {out}: created (1 normal play, 1 special play)\n"
    gp = read_gameplan(out)
    assert gp.profile_type == ProfileType.OFFENSE
    assert _names(gp.normal_plays) == [NORMAL] + [None] * 63
    assert _names(gp.custom_special_plays) == [None, SPECIAL] + [None] * 8
    assert [slot.stock for slot in gp.special_plays] == [
        slot.stock for slot in read_gameplan(GP_OFFENSE).special_plays
    ]


def test_creates_a_defense_game_plan(runner, tmp_path: Path) -> None:
    normals, specials = _lists(tmp_path, DEFENSE + "\n", DEF_SPECIAL + "\n")
    out = tmp_path / "new.pln"
    result = runner.invoke(create, [str(out), str(normals), str(specials)])
    assert result.exit_code == 0
    assert result.stdout == f"OK   {out}: created (1 normal play, 1 special play)\n"
    gp = read_gameplan(out)
    assert gp.profile_type == ProfileType.DEFENSE
    assert _names(gp.normal_plays) == [DEFENSE] + [None] * 63
    assert _names(gp.custom_special_plays) == [None, DEF_SPECIAL] + [None] * 8
    assert out.stat().st_size % 2 == 1


def test_no_extension_adds_pln(runner, tmp_path: Path) -> None:
    normals, specials = _lists(tmp_path)
    result = runner.invoke(create, [str(tmp_path / "new"), str(normals), str(specials)])
    assert result.exit_code == 0
    out = tmp_path / "new.pln"
    assert out.is_file()
    assert result.stdout == f"OK   {out}: created (1 normal play, 1 special play)\n"


def test_uppercase_extension_accepted(runner, tmp_path: Path) -> None:
    normals, specials = _lists(tmp_path)
    out = tmp_path / "NEW.PLN"
    result = runner.invoke(create, [str(out), str(normals), str(specials)])
    assert result.exit_code == 0
    assert [p.name for p in tmp_path.glob("*.*") if p.suffix.lower() == ".pln"] == [
        "NEW.PLN"
    ]


def test_missing_folders_are_created(runner, tmp_path: Path) -> None:
    normals, specials = _lists(tmp_path)
    out = tmp_path / "a" / "b" / "new.pln"
    result = runner.invoke(create, [str(out), str(normals), str(specials)])
    assert result.exit_code == 0
    assert out.is_file()


def test_blank_lines_leave_their_slots_empty(runner, tmp_path: Path) -> None:
    normals, specials = _lists(tmp_path, f"{NORMAL}\n\nDN28RM01\n")
    out = tmp_path / "new.pln"
    result = runner.invoke(create, [str(out), str(normals), str(specials)])
    assert result.exit_code == 0
    assert result.stdout == f"OK   {out}: created (2 normal plays, 1 special play)\n"
    assert (
        _names(read_gameplan(out).normal_plays)
        == [NORMAL, None, "DN28RM01"] + [None] * 61
    )


def test_side_from_the_specials_list(runner, tmp_path: Path) -> None:
    normals, specials = _lists(tmp_path, "", DEF_SPECIAL + "\n")
    out = tmp_path / "new.pln"
    result = runner.invoke(create, [str(out), str(normals), str(specials)])
    assert result.exit_code == 0
    assert result.stdout == f"OK   {out}: created (0 normal plays, 1 special play)\n"
    assert read_gameplan(out).profile_type == ProfileType.DEFENSE


def test_64_normals_accepted(runner, tmp_path: Path) -> None:
    normals, specials = _lists(tmp_path, (NORMAL + "\n") * 64)
    out = tmp_path / "new.pln"
    result = runner.invoke(create, [str(out), str(normals), str(specials)])
    assert result.exit_code == 0
    assert result.stdout == f"OK   {out}: created (64 normal plays, 1 special play)\n"


def test_65_normals_rejected(runner, tmp_path: Path) -> None:
    normals, specials = _lists(tmp_path, (NORMAL + "\n") * 65)
    out = tmp_path / "new.pln"
    result = runner.invoke(create, [str(out), str(normals), str(specials)])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {normals}: Too many plays (65). The most is 64.\n"
    assert not out.exists()


def test_10_specials_pass_the_count(runner, tmp_path: Path) -> None:
    """Ten pass the count; the nine repeats are each a line error."""
    normals, specials = _lists(tmp_path, specials=(SPECIAL + "\n") * 10)
    out = tmp_path / "new.pln"
    result = runner.invoke(create, [str(out), str(normals), str(specials)])
    assert result.exit_code == 2
    assert result.stderr == "".join(
        f"FAIL {specials}: line {n}: Duplicate play 'LIONKICK' (already on line 1).\n"
        for n in range(2, 11)
    )
    assert not out.exists()


def test_11_specials_rejected(runner, tmp_path: Path) -> None:
    normals, specials = _lists(tmp_path, specials=(SPECIAL + "\n") * 11)
    out = tmp_path / "new.pln"
    result = runner.invoke(create, [str(out), str(normals), str(specials)])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {specials}: Too many plays (11). The most is 10.\n"
    assert not out.exists()


def test_blank_lines_do_not_count_toward_the_special_limit(
    runner, tmp_path: Path
) -> None:
    """Ten plays with a blank line after each pass the count."""
    normals, specials = _lists(tmp_path, specials=(SPECIAL + "\n\n") * 10)
    out = tmp_path / "new.pln"
    result = runner.invoke(create, [str(out), str(normals), str(specials)])
    assert result.exit_code == 2
    assert result.stderr == "".join(
        f"FAIL {specials}: line {n}: Duplicate play 'LIONKICK' (already on line 1).\n"
        for n in range(3, 20, 2)
    )


def test_eleven_specials_between_blank_lines_rejected(runner, tmp_path: Path) -> None:
    normals, specials = _lists(tmp_path, specials=(SPECIAL + "\n\n") * 11)
    out = tmp_path / "new.pln"
    result = runner.invoke(create, [str(out), str(normals), str(specials)])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {specials}: Too many plays (11). The most is 10.\n"
    assert not out.exists()


def test_no_plays_in_either_list(runner, tmp_path: Path) -> None:
    normals, specials = _lists(tmp_path, "\n:: none\n\n", ":: none\n\n")
    out = tmp_path / "new.pln"
    result = runner.invoke(create, [str(out), str(normals), str(specials)])
    assert result.exit_code == 2
    assert result.stderr == "FAIL No plays in either list.\n"
    assert not out.exists()


# ── errors ────────────────────────────────────────────────────────────────────


def test_every_bad_play_in_both_lists_is_reported(runner, tmp_path: Path) -> None:
    normals, specials = _lists(
        tmp_path,
        f"NOTAREALPLAY\n{SPECIAL}\n{DEFENSE}\n",
        f"{NORMAL}\n{DEF_SPECIAL}\nNOPE\n",
    )
    out = tmp_path / "new.pln"
    result = runner.invoke(create, [str(out), str(normals), str(specials)])
    assert result.exit_code == 2
    assert result.stdout == ""
    assert result.stderr == (
        f"FAIL {normals}: line 1: 'NOTAREALPLAY' is not in the play pool "
        "(slot 1-1).\n"
        f"FAIL {normals}: line 2: 'LIONKICK' is a special play. Put it in the "
        "specials list.\n"
        f"FAIL {normals}: line 3: 'NY31RL01' is a defensive play, but the game "
        "plan is offensive.\n"
        f"FAIL {specials}: line 1: 'OR45RL01' is not a special play. Put it in the "
        "normals list.\n"
        f"FAIL {specials}: line 2: 'CIN-KR' is a defensive special play, but the "
        "game plan is offensive.\n"
        f"FAIL {specials}: line 3: 'NOPE' is not in the play pool.\n"
    )
    assert not out.exists()


def test_no_play_in_the_pool(runner, tmp_path: Path) -> None:
    """No play decides the side, and every line fails."""
    normals, specials = _lists(tmp_path, "NOPE1\n", "NOPE2\n")
    out = tmp_path / "new.pln"
    result = runner.invoke(create, [str(out), str(normals), str(specials)])
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {normals}: line 1: 'NOPE1' is not in the play pool (slot 1-1).\n"
        f"FAIL {specials}: line 1: 'NOPE2' is not in the play pool.\n"
    )
    assert not out.exists()


def test_offense_normals_with_defense_specials(runner, tmp_path: Path) -> None:
    normals, specials = _lists(tmp_path, NORMAL + "\n", DEF_SPECIAL + "\n")
    out = tmp_path / "new.pln"
    result = runner.invoke(create, [str(out), str(normals), str(specials)])
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {specials}: line 1: 'CIN-KR' is a defensive special play, but the "
        "game plan is offensive.\n"
    )
    assert not out.exists()


def test_duplicate_special_as_set_specials_says(runner, tmp_path: Path) -> None:
    normals, specials = _lists(tmp_path, specials=f"{SPECIAL}\n{SPECIAL}\n")
    out = tmp_path / "new.pln"
    result = runner.invoke(create, [str(out), str(normals), str(specials)])
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {specials}: line 2: Duplicate play 'LIONKICK' (already on line 1).\n"
    )
    assert not out.exists()


def test_bad_play_creates_no_folder(runner, tmp_path: Path) -> None:
    normals, specials = _lists(tmp_path, "NOTAREALPLAY\n")
    out = tmp_path / "new" / "x.pln"
    result = runner.invoke(create, [str(out), str(normals), str(specials)])
    assert result.exit_code == 2
    assert not (tmp_path / "new").exists()


def test_write_error_is_a_fail_line(runner, tmp_path: Path) -> None:
    """`new` gets `.pln`, and a folder of that name is there."""
    folder = tmp_path / "new.pln"
    folder.mkdir()
    normals, specials = _lists(tmp_path)
    result = runner.invoke(create, [str(tmp_path / "new"), str(normals), str(specials)])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {folder}: Access is denied.\n"
    assert result.stdout == ""
    assert list(folder.iterdir()) == []


def test_write_error_takes_away_the_new_folders(
    runner, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The folders made for the write go again; one that was there stays."""

    def fail(gp: object, path: Path) -> None:
        raise OSError(13, "Access is denied", str(path))

    module = importlib.import_module("athc.cli.gameplan.create")
    monkeypatch.setattr(module, "write_gameplan", fail)
    kept = tmp_path / "kept"
    kept.mkdir()
    normals, specials = _lists(tmp_path)
    out = kept / "a" / "b" / "new.pln"
    result = runner.invoke(create, [str(out), str(normals), str(specials)])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {out}: Access is denied.\n"
    assert list(kept.iterdir()) == []


def test_list_not_text(runner, tmp_path: Path) -> None:
    _, specials = _lists(tmp_path)
    out = tmp_path / "new.pln"
    result = runner.invoke(create, [str(out), str(GP_OFFENSE), str(specials)])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {GP_OFFENSE}: Not a valid play list.\n"
    assert not out.exists()


def test_missing_normals_list(runner, tmp_path: Path) -> None:
    _, specials = _lists(tmp_path)
    out = tmp_path / "new.pln"
    missing = tmp_path / "nope.txt"
    result = runner.invoke(create, [str(out), str(missing), str(specials)])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {missing}: {FILE_NOT_FOUND}\n"
    assert not out.exists()


def test_league_that_does_not_exist_fails_first(
    runner, config_dir: Path, tmp_path: Path
) -> None:
    """Before the lists, which are missing too."""
    result = runner.invoke(
        create,
        [
            str(tmp_path / "nope.pln"),
            str(tmp_path / "nope.txt"),
            str(tmp_path / "nope2.txt"),
            "--league",
            "NOPE",
        ],
    )
    assert result.exit_code == 2
    assert result.stderr == league_not_found(config_dir, "NOPE", LEAGUE)


# ── an existing game plan ─────────────────────────────────────────────────────


def test_existing_file_refused_without_force(runner, tmp_path: Path) -> None:
    out = _existing(tmp_path)
    normals, specials = _lists(tmp_path)
    result = runner.invoke(create, [str(out), str(normals), str(specials)])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {out}: {ALREADY_EXISTS} Use --force to replace it.\n"
    assert out.read_bytes() == GP_OFFENSE.read_bytes()


def test_existing_file_checked_before_the_lists(runner, tmp_path: Path) -> None:
    out = _existing(tmp_path)
    result = runner.invoke(
        create, [str(out), str(tmp_path / "nope.txt"), str(tmp_path / "nope2.txt")]
    )
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {out}: {ALREADY_EXISTS} Use --force to replace it.\n"


@pytest.mark.parametrize("flag", ["--force", "-f"])
def test_force_replaces(runner, tmp_path: Path, flag: str) -> None:
    out = _existing(tmp_path)
    normals, specials = _lists(tmp_path)
    result = runner.invoke(create, [str(out), str(normals), str(specials), flag])
    assert result.exit_code == 0
    assert result.stdout == f"OK   {out}: created (1 normal play, 1 special play)\n"
    assert _names(read_gameplan(out).normal_plays) == [NORMAL] + [None] * 63


def test_force_with_a_bad_play_leaves_the_file(runner, tmp_path: Path) -> None:
    out = _existing(tmp_path)
    normals, specials = _lists(tmp_path, "NOTAREALPLAY\n")
    result = runner.invoke(create, [str(out), str(normals), str(specials), "--force"])
    assert result.exit_code == 2
    assert out.read_bytes() == GP_OFFENSE.read_bytes()


# ── a game plan key ───────────────────────────────────────────────────────────


def team_league(league: Path, tmp_path: Path, **settings: str | Path) -> Path:
    """The league's .lg2 and .lge in `tmp_path/lg2`, Denver's four game plans
    named after their keys, `path` and `settings` set; returns Denver's league
    folder, which is not made here."""
    lg2_dir = tmp_path / "lg2"
    lg2_dir.mkdir()
    record = team(
        ("o1.prf", "OFF1.pln"),
        ("d1.prf", "DEF1.pln"),
        ("o2.prf", "OFF2.pln"),
        ("d2.prf", "DEF2.pln"),
    )
    (lg2_dir / f"{LEAGUE}.lg2").write_bytes(record)
    (lg2_dir / f"{LEAGUE}.lge").write_bytes(lge(TEAM_NAMES[0]))
    set_league(league, path=lg2_dir, **settings)
    return lg2_dir / "PNFL" / "2049" / "Plans" / "Team"


def test_key_creates_your_game_plan(runner, league: Path, tmp_path: Path) -> None:
    folder = team_league(league, tmp_path, team="Denver")
    normals, specials = _lists(tmp_path)
    result = runner.invoke(create, ["off2", str(normals), str(specials)])
    assert result.exit_code == 0
    assert result.stdout == (
        f"OK   {folder / 'OFF2.pln'}: created (1 normal play, 1 special play)\n"
    )
    assert (folder / "OFF2.pln").is_file()


def test_key_existing_needs_force(runner, league: Path, tmp_path: Path) -> None:
    folder = team_league(league, tmp_path, team="Denver")
    folder.mkdir(parents=True)
    shutil.copy2(GP_OFFENSE, folder / "OFF1.pln")
    normals, specials = _lists(tmp_path)
    result = runner.invoke(create, ["off1", str(normals), str(specials)])
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {folder / 'OFF1.pln'}: {ALREADY_EXISTS} Use --force to replace it.\n"
    )
    assert (folder / "OFF1.pln").read_bytes() == GP_OFFENSE.read_bytes()


def test_def_key_rejects_offense_plays(runner, league: Path, tmp_path: Path) -> None:
    folder = team_league(league, tmp_path, team="Denver")
    normals, specials = _lists(tmp_path)
    result = runner.invoke(create, ["def1", str(normals), str(specials)])
    assert result.exit_code == 2
    assert result.stderr == (
        f"FAIL {normals}: line 1: 'OR45RL01' is an offensive play, but the game "
        "plan is defensive.\n"
        f"FAIL {specials}: line 1: 'LIONKICK' is an offensive special play, but "
        "the game plan is defensive.\n"
    )
    assert not folder.exists()


def test_key_with_ppp_path_writes_there(runner, league: Path, tmp_path: Path) -> None:
    mine = tmp_path / "mine"
    mine.mkdir()
    folder = team_league(league, tmp_path, team="Denver", ppp_path=mine)
    normals, specials = _lists(tmp_path)
    result = runner.invoke(create, ["off2", str(normals), str(specials)])
    assert result.exit_code == 0
    assert result.stdout == (
        f"OK   {mine / 'OFF2.pln'}: created (1 normal play, 1 special play)\n"
    )
    assert (mine / "OFF2.pln").is_file()
    assert not (folder / "OFF2.pln").exists()


def test_key_with_team_writes_at_the_league_location(
    runner, league: Path, tmp_path: Path
) -> None:
    """`ppp_path` is for your team alone: `--team` writes where the league
    file says."""
    mine = tmp_path / "mine"
    mine.mkdir()
    folder = team_league(league, tmp_path, ppp_path=mine)
    normals, specials = _lists(tmp_path)
    result = runner.invoke(
        create, ["off2", str(normals), str(specials), "--team", "Denver"]
    )
    assert result.exit_code == 0
    assert result.stdout == (
        f"OK   {folder / 'OFF2.pln'}: created (1 normal play, 1 special play)\n"
    )
    assert (folder / "OFF2.pln").is_file()
    assert list(mine.iterdir()) == []
