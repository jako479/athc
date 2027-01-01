"""The run log: the `athc` logger, where its file lives, and `setup_logging()`.

A log line is `time LEVEL message`: the level once, as `logging` names it
(`INFO`, `WARNING`, `ERROR`), then the console line without its `WARN` or
`FAIL` label; `OK` and `SKIP` lines keep theirs, since `INFO` alone would
not say which.

The console writes the log line of every line it prints. A tool writes a line
that is only for the log with `logger`.
"""

from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

from platformdirs import user_log_path

LOGGER_NAME = "athc"
LOG_FILE = "athc.log"
# The commands with a log of their own, `athc-<command>.log`. They run for hours,
# and Windows refuses to rename a file that is open: in `athc.log` they would keep
# every other athc from rotating it.
OWN_LOG = frozenset({"autocontinue", "scorebug"})
MAX_BYTES = 1_000_000
BACKUP_COUNT = 5
_FORMAT = "%(asctime)s %(levelname)s %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

logger = logging.getLogger(LOGGER_NAME)
# File only: nothing from `logging` reaches the console, and a run without
# `setup_logging()` (a command under CliRunner) never falls back to
# `logging.lastResort`, which would print the line a second time.
logger.propagate = False
logger.addHandler(logging.NullHandler())
logger.setLevel(logging.INFO)

_log_file = LOG_FILE  # of this run: `setup_logging()` picks it


def log_dir() -> Path:
    """`%LOCALAPPDATA%\\athc\\Logs`, or `ATHC_LOG_DIR` when set (tests, dev)."""
    if override := os.environ.get("ATHC_LOG_DIR"):
        return Path(override)
    return user_log_path("athc", appauthor=False)


def log_path() -> Path:
    """This run's log file, `athc.log` before any `setup_logging()`."""
    return log_dir() / _log_file


class _RunLogHandler(RotatingFileHandler):
    """A rotating handler that logs on when the rotation fails.

    Windows refuses to rename a file another process holds open, as with two
    runs of one tool. The stdlib handler would then print a traceback to stderr
    for every line; this one keeps writing to the current file and stops trying
    to rotate for the rest of the process.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._rotation_failed = False

    def shouldRollover(self, record: logging.LogRecord) -> int:
        if self._rotation_failed:
            return 0
        return super().shouldRollover(record)

    def doRollover(self) -> None:
        try:
            super().doRollover()
        except OSError:
            self._rotation_failed = True
            if self.stream is None:
                self.stream = self._open()


def setup_logging(command: str | None = None) -> Path:
    """Open the rotating run log of `command` and return its path; `main()`
    calls this once per run. A previous file handler is closed and replaced, so
    a test may call it again without stacking handlers."""
    global _log_file
    _log_file = f"athc-{command}.log" if command in OWN_LOG else LOG_FILE
    path = log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    for handler in list(logger.handlers):
        if isinstance(handler, RotatingFileHandler):
            logger.removeHandler(handler)
            handler.close()
    handler = _RunLogHandler(
        path, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter(_FORMAT, _DATE_FORMAT))
    logger.addHandler(handler)
    return path
