"""The lines under a file in the check commands: subject, level, message."""

from __future__ import annotations

from dataclasses import dataclass

from athc.cli._findings import finding_lines


@dataclass(frozen=True, slots=True)
class F:
    subject: str
    message: str


def test_finding_lines_one_error() -> None:
    assert finding_lines([F("Audibles", "Must be unchecked.")]) == [
        "  Audibles  error    Must be unchecked."
    ]


def test_finding_lines_pads_to_widest_subject() -> None:
    lines = finding_lines(
        [
            F("Field Goal/PAT Defense", "No custom play in the game plan."),
            F("Run Left", "Required, but has no plays."),
        ]
    )
    assert lines == [
        "  Field Goal/PAT Defense  error    No custom play in the game plan.",
        "  Run Left                error    Required, but has no plays.",
    ]


def test_finding_lines_warning_after_errors() -> None:
    lines = finding_lines(
        [F("Field Goal/PAT", "No custom play in the game plan.")],
        [
            F(
                "Fake FG Run",
                "Custom play in the game plan, but the profile never calls it.",
            )
        ],
    )
    assert lines == [
        "  Field Goal/PAT  error    No custom play in the game plan.",
        "  Fake FG Run     warning  Custom play in the game plan, but the profile "
        "never calls it.",
    ]


def test_finding_lines_empty() -> None:
    assert finding_lines([]) == []
