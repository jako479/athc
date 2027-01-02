"""Tests for `athc scorebug`, the command: its help, its lines and its exit codes.

The tool's entry, `athc.scorebug.app.run`, is stubbed, so no window is watched and
nothing is drawn. What the scorebug itself does is tested in `tests/unit/scorebug/`.
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest

from athc.cli import cli
from athc.cli.scorebug import scorebug
from athc.scorebug import messages
from tests.conftest import FILE_NOT_FOUND

RUN = "athc.scorebug.app.run"
HELP = """\
Usage: athc scorebug [OPTIONS] [FILE]

  Show a network-style score bug over the game.

  Works on the game itself and on a video of a game on YouTube or in Discord.
  Every change has a keyboard shortcut, listed when it starts and set in
  scorebug.toml. Press Ctrl+C to stop.

Positional arguments:
  FILE  League's .lge file, for the teams' records (default: the league's .lge
        in 'path' in league.toml).

Options:
  --league NAME  League to use (default: the one set with 'athc config set
                 league').
  -h, --help     Show this message and exit.

  Examples:

    athc scorebug
    athc scorebug E:\\PNFL\\2047\\PNFL.lge
"""


@pytest.fixture(autouse=True)
def never_the_real_scorebug(monkeypatch: pytest.MonkeyPatch) -> None:
    """Whatever a test leaves as it is, no scorebug starts on this PC: the real `run`
    finds the name taken and ends at once."""
    monkeypatch.setattr("athc.scorebug.windows.claim", lambda _: False)


def _log(log_dir: Path) -> str:
    return (log_dir / "athc-scorebug.log").read_text(encoding="utf-8")


# ── help and usage ────────────────────────────────────────────────────────────


@pytest.mark.parametrize("option", ["--help"])
def test_help_has_the_summary_the_description_and_the_examples(runner, option) -> None:
    result = runner.invoke(
        cli, ["scorebug", option], prog_name="athc", terminal_width=78
    )
    assert result.exit_code == 0
    assert result.stdout == HELP
    assert result.stderr == ""


@pytest.mark.parametrize(
    ("args", "reason"),
    [
        (
            ["PNFL.lge", "PCFL.lge"],
            "Error: Got unexpected extra argument (PCFL.lge).\n",
        ),
        (
            ["PNFL.lge", "--league", "PNFL"],
            "Error: --league cannot be used with FILE.\n",
        ),
    ],
)
def test_it_has_no_other_options_and_arguments(
    runner, monkeypatch: pytest.MonkeyPatch, args: list[str], reason: str
) -> None:
    """Click's own usage error."""
    ran: list[object] = []
    monkeypatch.setattr(RUN, lambda **options: ran.append(options))
    result = runner.invoke(scorebug, args)
    assert result.exit_code == 2
    assert result.stderr.startswith("Usage: scorebug [OPTIONS] [FILE]\n")
    assert result.stderr.endswith(reason)
    assert result.stdout == ""
    assert ran == []


# ── the league ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("args", "file", "league"),
    [
        (["2047\\PNFL.lge"], Path("2047/PNFL.lge"), None),
        (["--league", "PCFL"], None, "PCFL"),
    ],
)
def test_the_league_that_is_named_reaches_the_scorebug(
    runner,
    monkeypatch: pytest.MonkeyPatch,
    args: list[str],
    file: Path | None,
    league: str | None,
) -> None:
    ran: list[dict[str, object]] = []
    monkeypatch.setattr(RUN, lambda **options: ran.append(options))
    assert runner.invoke(scorebug, args).exit_code == 0
    (options,) = ran
    assert (options["league_file"], options["league"]) == (file, league)


def test_a_league_file_that_is_not_there_fails_first(runner, tmp_path: Path) -> None:
    """Not stubbed: also before it is seen that a scorebug runs already."""
    file = tmp_path / "PNFL.lge"
    result = runner.invoke(scorebug, [str(file)])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL {file}: {FILE_NOT_FOUND}\n"
    assert result.stdout == ""


# ── the run ───────────────────────────────────────────────────────────────────


def test_what_it_says_goes_through_the_console(
    runner, monkeypatch: pytest.MonkeyPatch, log_dir: Path
) -> None:
    def run(*, progress, warn, warn_traced, fail, **_: object) -> None:
        messages.log("Score: Denver 7, Minnesota 0")
        warn("Failed to register shortcut Ctrl+Alt+S: It is already in use.")
        fail("[1] Something does not work.")
        try:
            raise OSError("no title")
        except OSError:
            warn_traced("Unexpected OSError: no title. Retrying in 1 second.")
        progress("Ctrl+C pressed.")

    monkeypatch.setattr(RUN, run)
    result = runner.invoke(scorebug, [])
    assert result.exit_code == 0
    # The run's lines are on standard error, but for the one that is only for the log;
    # only the end is a result.
    assert result.stderr == (
        "WARN Failed to register shortcut Ctrl+Alt+S: It is already in use.\n"
        "FAIL [1] Something does not work.\n"
        "WARN Unexpected OSError: no title. Retrying in 1 second.\n"
        "Ctrl+C pressed.\n"
    )
    assert result.stdout == "Stopped.\n"
    log = _log(log_dir)
    for line in (
        "INFO Score: Denver 7, Minnesota 0\n",
        "WARNING Failed to register shortcut Ctrl+Alt+S: It is already in use.\n",
        "ERROR [1] Something does not work.\n",
        "WARNING Unexpected OSError: no title. Retrying in 1 second.\n",
        "INFO Ctrl+C pressed.\n",
        "INFO Stopped.\n",
        "INFO exit 0\n",
    ):
        assert line in log
    # Only the warning that came with its error has a traceback there.
    assert log.count("Traceback") == 1
    assert "OSError: no title" in log


def test_a_path_an_old_console_cannot_show_does_not_end_the_run(
    monkeypatch: pytest.MonkeyPatch, log_dir: Path
) -> None:
    """Standard error replaces what it cannot encode; standard output would not."""
    line = "Using league file: E:\\\u2605\\PNFL.lge"
    monkeypatch.setattr(RUN, lambda *, progress, **_: progress(line))
    out, err = io.BytesIO(), io.BytesIO()
    # As Python opens the two on a console that only knows Western European letters.
    for name, raw, errors in (
        ("stdout", out, "strict"),
        ("stderr", err, "backslashreplace"),
    ):
        stream = io.TextIOWrapper(
            raw, encoding="cp1252", errors=errors, newline="\n", write_through=True
        )
        monkeypatch.setattr(sys, name, stream)
    with pytest.raises(SystemExit) as end:
        scorebug(args=[], prog_name="athc scorebug")
    assert not end.value.code
    assert err.getvalue() == b"Using league file: E:\\\\u2605\\PNFL.lge\n"
    assert out.getvalue() == b"Stopped.\n"
    assert f"INFO {line}\n" in _log(log_dir)


# ── what ends the start ───────────────────────────────────────────────────────


def test_the_tool_itself_refuses_a_second_scorebug(
    runner, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Not stubbed: the real `run` finds the name taken before it starts anything."""
    from athc.scorebug import app, windows

    claimed: list[str] = []

    def claim(name: str) -> bool:
        claimed.append(name)
        return False

    def never(*_: object) -> None:
        raise AssertionError("started all the same")

    monkeypatch.setattr(windows, "claim", claim)
    monkeypatch.setattr(app, "App", never)
    result = runner.invoke(scorebug, [])
    assert result.exit_code == 2
    assert result.stderr == "FAIL Failed to start: athc scorebug is already running.\n"
    assert claimed == ["scorebug"]


@pytest.mark.parametrize(
    ("text", "reasons"),
    [
        (
            "[shortcuts]\nbigger = 5\nlouder = true\n",
            [
                "Unknown key 'louder' in section 'shortcuts'.",
                "Invalid 'bigger=5' in section 'shortcuts'.",
            ],
        ),
    ],
)
def test_the_tool_itself_refuses_a_wrong_settings_file(
    runner, monkeypatch: pytest.MonkeyPatch, write_config, text, reasons
) -> None:
    """Not stubbed down to the settings: `FAIL` lines and 2, never a traceback."""
    from athc.scorebug import app, windows

    toml = write_config(text, name="scorebug.toml")
    monkeypatch.setattr(windows, "claim", lambda _: True)
    monkeypatch.setattr(windows, "use_real_pixels", lambda: None)
    monkeypatch.setattr(windows, "on_terminal_closed", lambda _: None)
    monkeypatch.setattr(app, "open_root", lambda: None)
    monkeypatch.setattr(app, "ChromeVideos", lambda: None)
    result = runner.invoke(scorebug, [])
    assert result.exit_code == 2
    assert result.stderr == "".join(f"FAIL {toml}: {reason}\n" for reason in reasons)
    assert result.stdout == ""


@pytest.mark.parametrize("module", ["cv2"])
def test_a_missing_module_exits_2(
    runner, monkeypatch: pytest.MonkeyPatch, module: str
) -> None:
    # As on a broken install: the lazy import fails, and the line names the module.
    monkeypatch.delitem(sys.modules, "athc.scorebug.app", raising=False)
    monkeypatch.setitem(sys.modules, module, None)
    result = runner.invoke(scorebug, [])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL Missing {module}. Reinstall athc.\n"
    assert result.stdout == ""


@pytest.mark.parametrize(
    "module", ["comtypes", "windows_capture", "winrt.windows.media.control"]
)
def test_a_module_that_is_only_imported_later_is_missed_at_the_start(
    runner, monkeypatch: pytest.MonkeyPatch, module: str
) -> None:
    """The scorebug imports these when it first watches a window: too late to say."""
    ran: list[object] = []
    monkeypatch.setattr(RUN, lambda **options: ran.append(options))
    monkeypatch.setitem(sys.modules, module, None)
    result = runner.invoke(scorebug, [])
    assert result.exit_code == 2
    assert result.stderr == f"FAIL Missing {module}. Reinstall athc.\n"
    assert result.stdout == ""
    assert ran == []


def test_looking_for_the_later_modules_imports_none_of_them(
    runner, monkeypatch: pytest.MonkeyPatch
) -> None:
    """comtypes sets up the thread that imports it, which must be the scorebug's own."""
    later = {"comtypes", "windows_capture", "winrt.windows.media.control"}
    for name in [
        name
        for name in sys.modules
        if name in later or name.split(".")[0] == "comtypes"
    ]:
        monkeypatch.delitem(sys.modules, name)
    monkeypatch.setattr(RUN, lambda **_: None)
    result = runner.invoke(scorebug, [])
    assert result.exit_code == 0
    assert later.isdisjoint(sys.modules)
