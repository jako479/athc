"""The lines under a file in `profile check`, `gameplan check` and `check-ppp`.

Each line reads like a common checker's (eslint, gcc): what it is about, then
`error` or `warning`, then the message once. Within one file's lines the
subjects are padded to the longest, and the level to `warning`, so the columns
line up.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

_LEVEL_WIDTH = len("warning")


class Finding(Protocol):
    """A problem to print under a file: its subject and its message, apart."""

    @property
    def subject(self) -> str: ...

    @property
    def message(self) -> str: ...


def finding_lines(
    errors: Sequence[Finding], warnings: Sequence[Finding] = ()
) -> list[str]:
    """`  <subject>  <level>  <message>` for each finding, errors first."""
    findings = [("error", f) for f in errors] + [("warning", f) for f in warnings]
    width = max((len(f.subject) for _, f in findings), default=0)
    return [
        f"  {f.subject.ljust(width)}  {level.ljust(_LEVEL_WIDTH)}  {f.message}"
        for level, f in findings
    ]
