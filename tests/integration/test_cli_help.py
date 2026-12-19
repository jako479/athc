"""The help every command and group shares: argument help lines, Windows
words, defaults written one way, quoted commands and settings, and the ranges
for the one-line summary (55 characters or fewer), the description (one to
four lines) and the examples (one to six)."""

from __future__ import annotations

import inspect
import re
from collections.abc import Iterator

import click
import pytest
from click.formatting import wrap_text

from athc.cli import cli

SUMMARY_MAX = 55  # fits the command list without Click cutting it off
DESCRIPTION_LINES = range(1, 5)
EXAMPLE_COUNT = range(1, 7)
# Click's help in an 80-column console: 78 wide, the text indented by 2.
TEXT_WIDTH = 76


def summary(help_text: str) -> str:
    """The one-line summary: the help's first paragraph, on one line."""
    first, _, _ = inspect.cleandoc(help_text).partition("\n\n")
    return " ".join(first.split())


def description_lines(help_text: str) -> int:
    """Lines the description takes on the help screen: the text after the
    summary, wrapped as Click wraps it in an 80-column console, blank lines
    left out."""
    _, _, body = inspect.cleandoc(help_text).partition("\n\n")
    wrapped = wrap_text(body, TEXT_WIDTH, preserve_paragraphs=True)
    return sum(1 for line in wrapped.splitlines() if line.strip())


def example_count(epilog: str | None) -> int:
    """The `athc ...` lines under the epilog's `Examples:` heading."""
    _, _, examples = inspect.cleandoc(epilog or "").partition("Examples:")
    return sum(1 for line in examples.splitlines() if line.strip().startswith("athc "))


def summary_fits(help_text: str) -> bool:
    return len(summary(help_text)) <= SUMMARY_MAX


def description_fits(help_text: str) -> bool:
    return description_lines(help_text) in DESCRIPTION_LINES


def examples_fit(epilog: str | None) -> bool:
    return example_count(epilog) in EXAMPLE_COUNT


def _commands(
    group: click.Group, ctx: click.Context, prefix: tuple[str, ...] = ()
) -> Iterator[tuple[tuple[str, ...], click.Command]]:
    """Every command under `group` with its path, subgroups included."""
    for name in group.list_commands(ctx):
        command = group.get_command(ctx, name)
        assert command is not None
        path = (*prefix, name)
        yield path, command
        if isinstance(command, click.Group):
            sub_ctx = click.Context(command, parent=ctx, info_name=name)
            yield from _commands(command, sub_ctx, path)


COMMANDS = [((), cli), *_commands(cli, click.Context(cli, info_name="athc"))]


def _id(path: tuple[str, ...]) -> str:
    return " ".join(path) or "athc"


# ── the three range checks ────────────────────────────────────────────────────


@pytest.mark.parametrize(("length", "fits"), [(55, True), (56, False)])
def test_summary_limit(length: int, fits: bool) -> None:
    text = "S" * (length - 1) + "."
    assert len(summary(f"{text}\n\nThe description.")) == length
    assert summary_fits(f"{text}\n\nThe description.") is fits


def _help_with(lines: int) -> str:
    """A help text whose description is `lines` short paragraphs."""
    body = "\n\n".join(f"Line {n}." for n in range(1, lines + 1))
    return f"The summary.\n\n{body}"


@pytest.mark.parametrize(
    ("lines", "fits"), [(0, False), (1, True), (4, True), (5, False)]
)
def test_description_range(lines: int, fits: bool) -> None:
    assert description_lines(_help_with(lines)) == lines
    assert description_fits(_help_with(lines)) is fits


def test_description_counts_wrapped_lines() -> None:
    """A paragraph longer than the console counts each line it wraps to."""
    assert description_lines("The summary.\n\n" + "word " * 30) == 2


def _epilog_with(count: int) -> str:
    examples = "\n".join(f"  athc gameplan check plans{n}" for n in range(count))
    return f"Examples:\n\n{examples}"


@pytest.mark.parametrize(
    ("count", "fits"), [(0, False), (1, True), (6, True), (7, False)]
)
def test_examples_range(count: int, fits: bool) -> None:
    assert example_count(_epilog_with(count)) == count
    assert examples_fit(_epilog_with(count)) is fits


def test_no_epilog_has_no_examples() -> None:
    assert example_count(None) == 0


@pytest.mark.parametrize(
    ("path", "command"), COMMANDS, ids=[_id(path) for path, _ in COMMANDS]
)
def test_summary_fits_the_command_list(
    path: tuple[str, ...], command: click.Command
) -> None:
    assert summary_fits(command.help or ""), summary(command.help or "")


# Leaf commands only: a group's agreed screen has no description or examples.
LEAF_COMMANDS = [
    (path, command)
    for path, command in COMMANDS
    if not isinstance(command, click.Group)
]


@pytest.mark.parametrize(
    ("path", "command"), LEAF_COMMANDS, ids=[_id(path) for path, _ in LEAF_COMMANDS]
)
def test_description_fits_the_range(
    path: tuple[str, ...], command: click.Command
) -> None:
    assert description_fits(command.help or ""), description_lines(command.help or "")


@pytest.mark.parametrize(
    ("path", "command"), LEAF_COMMANDS, ids=[_id(path) for path, _ in LEAF_COMMANDS]
)
def test_examples_fit_the_range(path: tuple[str, ...], command: click.Command) -> None:
    assert examples_fit(command.epilog), example_count(command.epilog)


# ── argument help ─────────────────────────────────────────────────────────────

ARGUMENT_HELP = [
    (("check-ppp",), "FOLDER", "A folder to search for your team's files."),
    (("check-ppp",), "FILE", "A .prf and a .pln, in either order."),
    (
        ("config", "get"),
        "KEY",
        "Setting to print: 'league', 'path', 'play_path', 'team' or 'ppp_path'.",
    ),
    (
        ("config", "set"),
        "KEY",
        "Setting to change: 'league', 'path', 'play_path', 'team' or 'ppp_path'.",
    ),
    (("config", "set"), "VALUE", "New value."),
    (("convert-pdb",), "PDB_FILE", "WinLogStats .pdb file."),
    (
        ("convert-pdb",),
        "OUTPUT",
        ".xlsx, or .xlsm to include sorting macros, or a folder (default: "
        "<name>.xlsm next to PDB_FILE).",
    ),
    (
        ("gameplan", "check"),
        "GAME_PLAN",
        ".pln files, folders, wildcards or game plan keywords (default: current folder).",
    ),
    (
        ("gameplan", "create"),
        "GAME_PLAN",
        "The new .pln file or a game plan keyword.",
    ),
    (("gameplan", "create"), "NORMALS_FILE", "Normal plays, one name per line."),
    (("gameplan", "create"), "SPECIALS_FILE", "Special plays, one name per line."),
    (("gameplan", "find-play"), "PLAY", "Plays to find (any case)."),
    (
        ("gameplan", "list-normals"),
        "GAME_PLAN",
        "A .pln file or a game plan keyword.",
    ),
    (
        ("gameplan", "list-normals"),
        "OUTPUT",
        "File or folder for the list (default: <name>.normals.txt next to "
        "GAME_PLAN; use '-' for stdout).",
    ),
    (
        ("gameplan", "list-specials"),
        "GAME_PLAN",
        "A .pln file or a game plan keyword.",
    ),
    (
        ("gameplan", "list-specials"),
        "OUTPUT",
        "File or folder for the list (default: <name>.specials.txt next to "
        "GAME_PLAN; use '-' for stdout).",
    ),
    (("gameplan", "replace-play"), "PLAY", "Play to replace (any case)."),
    (
        ("gameplan", "replace-play"),
        "REPLACEMENT",
        "Plays to put in its place, in order; each must be in the play pool.",
    ),
    (
        ("gameplan", "set-normals"),
        "GAME_PLAN",
        "A .pln file or a game plan keyword.",
    ),
    (
        ("gameplan", "set-normals"),
        "INPUT_FILE",
        "Play list, one name per line; use '-' for stdin.",
    ),
    (
        ("gameplan", "set-specials"),
        "INPUT_FILE",
        "Play list, one name per line; use '-' for stdin.",
    ),
    (
        ("playpool", "check"),
        "FOLDER",
        "Play pool folder (default: the league's 'play_path').",
    ),
    (
        ("profile", "check"),
        "PROFILE",
        ".prf files, folders, wildcards or profile keywords (default: current folder).",
    ),
    (
        ("profile", "copy"),
        "SOURCE",
        "Profile to copy from: a .prf file or a profile keyword.",
    ),
    (
        ("profile", "copy"),
        "TARGET",
        "Profiles to copy into: .prf files, folders, wildcards or profile keywords.",
    ),
    (("profile", "diff"), "PROFILE1", "A .prf file or a profile keyword."),
    (
        ("profile", "diff"),
        "PROFILE2",
        "The profile to compare it with, named the same way.",
    ),
    (
        ("standings",),
        "OUTPUT",
        ".html or .htm file, or a folder (default: standings.html; use '-' for "
        "stdout).",
    ),
    (
        ("fpi",),
        "OUTPUT",
        ".html or .htm file, or a folder (default: fpi.html).",
    ),
]


@pytest.mark.parametrize(
    ("path", "name", "text"),
    ARGUMENT_HELP,
    ids=[f"{_id(path)} {name}" for path, name, _ in ARGUMENT_HELP],
)
def test_argument_help_line(
    runner, path: tuple[str, ...], name: str, text: str
) -> None:
    """Each argument's help is its own line in the Positional arguments section,
    under its bare name."""
    result = runner.invoke(cli, [*path, "--help"])
    assert result.exit_code == 0
    section = result.stdout.split("Positional arguments:\n", 1)[1]
    section = section.split("\n\n", 1)[0]
    assert f"{name} {text}" in " ".join(section.split())  # the help may wrap
    assert any(line.split()[0] == name for line in section.splitlines())


# ── examples ──────────────────────────────────────────────────────────────────

EXAMPLES = [
    (("check-ppp",), ["athc check-ppp", "athc check-ppp handed-in"]),
    (
        ("gameplan", "create"),
        [
            "athc gameplan create off1 normals.txt specials.txt",
            r"athc gameplan create plans\NEW-O1 normals.txt specials.txt",
        ],
    ),
    (
        ("gameplan", "find-play"),
        [
            "athc gameplan find-play OR45RL01",
            "athc gameplan find-play OR45RL01 BCFGPAT --path plans -r",
        ],
    ),
    (
        ("gameplan", "list-normals"),
        [
            "athc gameplan list-normals off1",
            "athc gameplan list-normals DEN-OGP1.pln plays.txt --sort category",
        ],
    ),
    (
        ("gameplan", "list-specials"),
        [
            "athc gameplan list-specials def1 -",
            "athc gameplan list-specials DEN-DGP1.pln spec.txt",
        ],
    ),
    (
        ("gameplan", "replace-play"),
        [
            "athc gameplan replace-play OLDRUN NEWRUN",
            "athc gameplan replace-play OLDRUN NEWRUN BACKUP --path plans -r",
        ],
    ),
    (
        ("gameplan", "set-normals"),
        [
            "athc gameplan set-normals off1 plays.txt",
            "athc gameplan set-normals DEN-OGP1.pln -",
        ],
    ),
    (
        ("gameplan", "set-specials"),
        [
            "athc gameplan set-specials spec.txt",
            "athc gameplan set-specials spec.txt --path plans -r",
        ],
    ),
]


@pytest.mark.parametrize(
    ("path", "examples"), EXAMPLES, ids=[_id(path) for path, _ in EXAMPLES]
)
def test_examples_close_the_help(
    runner, path: tuple[str, ...], examples: list[str]
) -> None:
    """The examples end the help, under `Examples:`, one per line, and their
    count is in range."""
    result = runner.invoke(cli, [*path, "--help"])
    assert result.exit_code == 0
    block = "".join(f"    {example}\n" for example in examples)
    assert result.stdout.endswith(f"\n  Examples:\n\n{block}")
    assert examples_fit(dict(COMMANDS)[path].epilog)


# ── whole screens ─────────────────────────────────────────────────────────────

GAME_PLAN_KEYS = """\
  Game plan keywords, for your team's game plans:
    off1  1st-half offense    def1  1st-half defense
    off2  2nd-half offense    def2  2nd-half defense
"""
TEAM_OPTION = """\
  --team NAME      Team the game plan keywords refer to (default: 'team' in
                   league.toml).
  --league NAME    League to use (default: the one set with 'athc config set
                   league').
  -h, --help       Show this message and exit.
"""
# The same options beside `--path GAME_PLAN`, whose width moves the help over.
TEAM_OPTION_BESIDE_PATH = """\
  --team NAME       Team the game plan keywords refer to (default: 'team' in
                    league.toml).
  --league NAME     League to use (default: the one set with 'athc config set
                    league').
  -h, --help        Show this message and exit.
"""

SCREENS = {
    ("autocontinue",): """\
Usage: athc autocontinue [OPTIONS]

  Click the game's Continue button between plays.

  Clicks Return at halftime and stops at the end of the game.

Options:
  --continue-pause SECONDS  Seconds to wait before each Continue click.
                            Overrides 'continue_pause' in athc.toml.
  -n, --dry-run             Report what it finds each time; never move the
                            mouse or click.
  -h, --help                Show this message and exit.

  Examples:

    athc autocontinue
    athc autocontinue --continue-pause 3
    athc autocontinue --dry-run
""",
    ("check-ppp",): """\
Usage: athc check-ppp [OPTIONS] [FOLDER | FILE FILE]

  Check profiles against their game plans.

  With no folder or files given, checks your team's files at the paths in the
  league file.

Positional arguments:
  FOLDER  A folder to search for your team's files.
  FILE    A .prf and a .pln, in either order.

Options:
  -r, --recursive  Include subfolders.
  --team NAME      Team to check (default: 'team' in league.toml).
  -a, --all-teams  Check every team's profiles and game plans.
  --league NAME    League to use (default: the one set with 'athc config set
                   league').
  -h, --help       Show this message and exit.

  Examples:

    athc check-ppp
    athc check-ppp handed-in
""",
    ("gameplan",): """\
Usage: athc gameplan [OPTIONS] COMMAND [ARGS]...

  Check and edit game plans (.pln).

Options:
  -h, --help  Show this message and exit.

Commands:
  check          Check game plans against the league's rules.
  create         Create a game plan from two play lists.
  find-play      Find plays by name in game plans.
  list-normals   List the 64 normal plays in a game plan.
  list-specials  List the special plays in a game plan.
  replace-play   Replace one play with another in game plans.
  set-normals    Replace all 64 normal plays from a play list.
  set-specials   Replace only the listed special plays.
""",
    ("gameplan", "check"): f"""\
Usage: athc gameplan check [OPTIONS] [GAME_PLAN]...

  Check game plans against the league's rules.

  To check game plans with their profiles, run 'athc check-ppp'.

Positional arguments:
  GAME_PLAN  .pln files, folders, wildcards or game plan keywords (default:
             current folder).

Options:
  -r, --recursive  Include subfolders.
{TEAM_OPTION}
{GAME_PLAN_KEYS}
  Examples:

    athc gameplan check
    athc gameplan check off1
    athc gameplan check plans -r
""",
    ("gameplan", "find-play"): f"""\
Usage: athc gameplan find-play [OPTIONS] PLAY...

  Find plays by name in game plans.

  Lists each play's normal and special slots in each game plan.

Positional arguments:
  PLAY  Plays to find (any case).

Options:
  --path GAME_PLAN  Game plans to search: a .pln file, a folder, a wildcard or
                    a game plan keyword (default: your team's game plans).
  -r, --recursive   Include subfolders.
{TEAM_OPTION_BESIDE_PATH}
{GAME_PLAN_KEYS}
  Examples:

    athc gameplan find-play OR45RL01
    athc gameplan find-play OR45RL01 BCFGPAT --path plans -r
""",
    ("gameplan", "replace-play"): f"""\
Usage: athc gameplan replace-play [OPTIONS] PLAY REPLACEMENT...

  Replace one play with another in game plans.

  Each game plan gets the first REPLACEMENT not already in it with which it
  still passes 'athc gameplan check'; the others are backups, tried in order.

Positional arguments:
  PLAY         Play to replace (any case).
  REPLACEMENT  Plays to put in its place, in order; each must be in the play
               pool.

Options:
  --path GAME_PLAN  Game plans to edit: a .pln file, a folder, a wildcard or a
                    game plan keyword (default: your team's game plans).
  -r, --recursive   Include subfolders.
{TEAM_OPTION_BESIDE_PATH}
{GAME_PLAN_KEYS}
  Examples:

    athc gameplan replace-play OLDRUN NEWRUN
    athc gameplan replace-play OLDRUN NEWRUN BACKUP --path plans -r
""",
    ("gameplan", "set-specials"): f"""\
Usage: athc gameplan set-specials [OPTIONS] INPUT_FILE

  Replace only the listed special plays.

  Other-side game plans are skipped; unlisted categories keep their plays.

Positional arguments:
  INPUT_FILE  Play list, one name per line; use '-' for stdin.

Options:
  --path GAME_PLAN  Game plans to edit: a .pln file, a folder, a wildcard or a
                    game plan keyword (default: your team's game plans).
  -r, --recursive   Include subfolders.
{TEAM_OPTION_BESIDE_PATH}
{GAME_PLAN_KEYS}
  Examples:

    athc gameplan set-specials spec.txt
    athc gameplan set-specials spec.txt --path plans -r
""",
    ("gameplan", "list-normals"): f"""\
Usage: athc gameplan list-normals [OPTIONS] GAME_PLAN [OUTPUT]

  List the 64 normal plays in a game plan.

  An existing output file is replaced.

Positional arguments:
  GAME_PLAN  A .pln file or a game plan keyword.
  OUTPUT     File or folder for the list (default: <name>.normals.txt next to
             GAME_PLAN; use '-' for stdout).

Options:
  --sort [slot|name|category]  Sort the list (default: slot).
  --team NAME                  Team the game plan keywords refer to (default:
                               'team' in league.toml).
  --league NAME                League to use (default: the one set with 'athc
                               config set league').
  -h, --help                   Show this message and exit.

{GAME_PLAN_KEYS}
  Examples:

    athc gameplan list-normals off1
    athc gameplan list-normals DEN-OGP1.pln plays.txt --sort category
""",
    ("gameplan", "list-specials"): f"""\
Usage: athc gameplan list-specials [OPTIONS] GAME_PLAN [OUTPUT]

  List the special plays in a game plan.

  Lists them in game plan order; an existing output file is replaced.

Positional arguments:
  GAME_PLAN  A .pln file or a game plan keyword.
  OUTPUT     File or folder for the list (default: <name>.specials.txt next to
             GAME_PLAN; use '-' for stdout).

Options:
  --team NAME    Team the game plan keywords refer to (default: 'team' in
                 league.toml).
  --league NAME  League to use (default: the one set with 'athc config set
                 league').
  -h, --help     Show this message and exit.

{GAME_PLAN_KEYS}
  Examples:

    athc gameplan list-specials def1 -
    athc gameplan list-specials DEN-DGP1.pln spec.txt
""",
    ("gameplan", "set-normals"): f"""\
Usage: athc gameplan set-normals [OPTIONS] GAME_PLAN INPUT_FILE

  Replace all 64 normal plays from a play list.

  Every normal slot is cleared, then filled in list order; a blank line leaves
  its slot empty. Lines starting with :: are comments; run 'athc gameplan
  check' afterward.

Positional arguments:
  GAME_PLAN   A .pln file or a game plan keyword.
  INPUT_FILE  Play list, one name per line; use '-' for stdin.

Options:
  --team NAME    Team the game plan keywords refer to (default: 'team' in
                 league.toml).
  --league NAME  League to use (default: the one set with 'athc config set
                 league').
  -h, --help     Show this message and exit.

{GAME_PLAN_KEYS}
  Examples:

    athc gameplan set-normals off1 plays.txt
    athc gameplan set-normals DEN-OGP1.pln -
""",
    ("gameplan", "create"): f"""\
Usage: athc gameplan create [OPTIONS] GAME_PLAN NORMALS_FILE SPECIALS_FILE

  Create a game plan from two play lists.

  Any bad play stops it, and nothing is written.

Positional arguments:
  GAME_PLAN      The new .pln file or a game plan keyword.
  NORMALS_FILE   Normal plays, one name per line.
  SPECIALS_FILE  Special plays, one name per line.

Options:
  -f, --force    Replace an existing game plan.
  --team NAME    Team the game plan keywords refer to (default: 'team' in
                 league.toml).
  --league NAME  League to use (default: the one set with 'athc config set
                 league').
  -h, --help     Show this message and exit.

{GAME_PLAN_KEYS}
  Examples:

    athc gameplan create off1 normals.txt specials.txt
    athc gameplan create plans\\NEW-O1 normals.txt specials.txt
""",
    ("injuries",): """\
Usage: athc injuries [OPTIONS]

  Show a team's injured players, now and after healing.

  Reads the league's .lge and .pyr, and the game's injury.dat, from the folder
  'path' names in league.toml.

Options:
  --team NAME    Team to show (default: 'team' in league.toml).
  --league NAME  League to use (default: the one set with 'athc config set
                 league').
  -h, --help     Show this message and exit.

  Examples:

    athc injuries
    athc injuries --team Broncos
""",
    ("standings",): """\
Usage: athc standings [OPTIONS] [OUTPUT]

  Show the league's standings as played so far.

  Reads the league's .lge and .dat from the folder 'path' names in
  league.toml. Net touchdowns from the .dat are the last tie-breaker before
  the coin toss.

  The page opens in your browser; an existing one is replaced.

Positional arguments:
  OUTPUT  .html or .htm file, or a folder (default: standings.html; use '-'
          for stdout).

Options:
  --league NAME  League to use (default: the one set with 'athc config set
                 league').
  -h, --help     Show this message and exit.

  Examples:

    athc standings
    athc standings week15.html
    athc standings -
""",
    ("fpi",): """\
Usage: athc fpi [OPTIONS] [OUTPUT]

  Show the league's power index and playoff projections.

  Reads the league's .lge and .dat from the folder 'path' names in
  league.toml.

  The page opens in your browser; an existing one is replaced.

Positional arguments:
  OUTPUT  .html or .htm file, or a folder (default: fpi.html).

Options:
  --league NAME  League to use (default: the one set with 'athc config set
                 league').
  -h, --help     Show this message and exit.

  Examples:

    athc fpi
    athc fpi week15.html
""",
}


@pytest.mark.parametrize("path", list(SCREENS), ids=_id)
def test_help_screen(runner, path: tuple[str, ...]) -> None:
    """The whole help, as an 80-column console shows it."""
    result = runner.invoke(cli, [*path, "--help"], prog_name="athc", terminal_width=78)
    assert result.exit_code == 0
    assert result.stdout == SCREENS[path]


# ── Windows words ─────────────────────────────────────────────────────────────

NOT_WINDOWS_WORDS = (
    "directory",
    "directories",
    "glob",
    "config dir",
    "ctrl-c",
    "file manager",
)


@pytest.mark.parametrize("path", [path for path, _ in COMMANDS], ids=_id)
def test_help_uses_windows_words(runner, path: tuple[str, ...]) -> None:
    """Folder, wildcard, File Explorer and Ctrl+C, as Windows says them."""
    result = runner.invoke(cli, [*path, "--help"])
    assert result.exit_code == 0
    text = result.stdout.lower()
    for word in NOT_WINDOWS_WORDS:
        assert word not in text


# ── defaults, commands and settings ───────────────────────────────────────────

TOP_COMMANDS = [path[0] for path, _ in COMMANDS if len(path) == 1]
UNQUOTED_COMMAND = re.compile(
    rf"(?<!')\bathc (?:{'|'.join(map(re.escape, TOP_COMMANDS))})\b"
)
# Plain-word settings (team, path) read like any other word, so only the names
# with an underscore can be told apart.
BARE_SETTING = re.compile(r"(?<![\w'])[a-z][a-z0-9]*_[a-z0-9_]*(?![\w'])")


def prose(stdout: str) -> str:
    """The help after the usage line and before the examples, on one line:
    what a reader takes in, without the commands it shows as typed."""
    _, _, body = stdout.partition("\n\n")
    body, _, _ = body.partition("Examples:")
    return " ".join(body.split())


def test_unquoted_command_is_found() -> None:
    assert UNQUOTED_COMMAND.findall("run athc check-ppp afterward")
    assert not UNQUOTED_COMMAND.findall("run 'athc check-ppp'; athc settings")


def test_bare_setting_is_found() -> None:
    assert BARE_SETTING.findall("the league's play_path.")
    assert not BARE_SETTING.findall("the league's 'play_path'; GAME_PLAN")


@pytest.mark.parametrize("path", [path for path, _ in COMMANDS], ids=_id)
def test_help_writes_defaults_one_way(runner, path: tuple[str, ...]) -> None:
    """Every default reads `(default: ...)`, never Click's `[default: ...]` or
    "on by default"."""
    result = runner.invoke(cli, [*path, "--help"])
    assert result.exit_code == 0
    text = result.stdout.lower()
    assert "[default:" not in text
    assert "by default" not in text


@pytest.mark.parametrize("path", [path for path, _ in COMMANDS], ids=_id)
def test_help_quotes_commands(runner, path: tuple[str, ...]) -> None:
    """A command the help names reads 'athc check-ppp', quoted."""
    result = runner.invoke(cli, [*path, "--help"])
    assert result.exit_code == 0
    assert not UNQUOTED_COMMAND.findall(prose(result.stdout))


@pytest.mark.parametrize("path", [path for path, _ in COMMANDS], ids=_id)
def test_help_quotes_settings(runner, path: tuple[str, ...]) -> None:
    """A setting the help names reads 'play_path', quoted."""
    result = runner.invoke(cli, [*path, "--help"])
    assert result.exit_code == 0
    assert not BARE_SETTING.findall(prose(result.stdout))
