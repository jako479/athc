"""The play categories a coaching profile can call, and which of them each side
can use.

This is the one list: every tool that needs to know whether a category is valid
for a side takes it from here. The file format itself allows any category in
any profile (docs/formats/prf.md section 2.3.2), so the reader and
`Profile.validate()` do not apply these sets.
"""

from __future__ import annotations

from enum import IntEnum
from typing import Final


class ProfileCategory(IntEnum):
    """A profile's play category. Its value is the ID the file stores."""

    GOAL_LINE_RUN = 0x00
    RAZZLE_DAZZLE_RUN = 0x01
    RUN_LEFT = 0x02
    RUN_MIDDLE = 0x03
    RUN_RIGHT = 0x04
    GOAL_LINE_PASS = 0x05
    RAZZLE_DAZZLE_PASS = 0x06
    PASS_LONG_LEFT = 0x07
    PASS_LONG_MIDDLE = 0x08
    PASS_LONG_RIGHT = 0x09
    PASS_MEDIUM_LEFT = 0x0A
    PASS_MEDIUM_MIDDLE = 0x0B
    PASS_MEDIUM_RIGHT = 0x0C
    PASS_SHORT_LEFT = 0x0D
    PASS_SHORT_MIDDLE = 0x0E
    PASS_SHORT_RIGHT = 0x0F
    FIELD_GOAL_PAT = 0x10
    FAKE_FIELD_GOAL_RUN = 0x11
    FAKE_FIELD_GOAL_PASS = 0x12
    PUNT = 0x13
    FAKE_PUNT_RUN = 0x14
    FAKE_PUNT_PASS = 0x15
    RUN_CLOCK = 0x16
    RUN_RANDOM = 0x17
    PASS_LONG_RANDOM = 0x18
    PASS_MEDIUM_RANDOM = 0x19
    PASS_SHORT_RANDOM = 0x1A


_C = ProfileCategory

OFFENSE_CATEGORIES: Final[frozenset[ProfileCategory]] = frozenset(ProfileCategory)
"""What an offensive situation can call: every category."""

# A defensive pass has no direction: each depth is its Left category, which the
# defense calls Pass Long, Pass Medium and Pass Short. Defense has no Run Clock
# and no random categories.
DEFENSE_CATEGORIES: Final[frozenset[ProfileCategory]] = frozenset(
    {
        _C.GOAL_LINE_RUN,
        _C.RAZZLE_DAZZLE_RUN,
        _C.RUN_LEFT,
        _C.RUN_MIDDLE,
        _C.RUN_RIGHT,
        _C.GOAL_LINE_PASS,
        _C.RAZZLE_DAZZLE_PASS,
        _C.PASS_LONG_LEFT,
        _C.PASS_MEDIUM_LEFT,
        _C.PASS_SHORT_LEFT,
        _C.FIELD_GOAL_PAT,
        _C.FAKE_FIELD_GOAL_RUN,
        _C.FAKE_FIELD_GOAL_PASS,
        _C.PUNT,
        _C.FAKE_PUNT_RUN,
        _C.FAKE_PUNT_PASS,
    }
)
"""What a defensive situation can call."""

# Punt, the fake punts and Run Clock are not valid for a PAT.
_NOT_FOR_A_PAT: Final = frozenset(
    {_C.PUNT, _C.FAKE_PUNT_RUN, _C.FAKE_PUNT_PASS, _C.RUN_CLOCK}
)

OFFENSE_PAT_CATEGORIES: Final[frozenset[ProfileCategory]] = (
    OFFENSE_CATEGORIES - _NOT_FOR_A_PAT
)
"""What an offensive PAT situation can call."""

DEFENSE_PAT_CATEGORIES: Final[frozenset[ProfileCategory]] = (
    DEFENSE_CATEGORIES - _NOT_FOR_A_PAT
)
"""What a defensive PAT situation can call."""

__all__ = [
    "DEFENSE_CATEGORIES",
    "DEFENSE_PAT_CATEGORIES",
    "OFFENSE_CATEGORIES",
    "OFFENSE_PAT_CATEGORIES",
    "ProfileCategory",
]
